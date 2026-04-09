import argparse
import json
import logging
from pathlib import Path
from string import Formatter
from typing import Any, Type

from sqlalchemy import String, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from src.config.settings import settings
from src.db.connection import Base
from src.db.connection import SessionLocal
from src.db import models as _models  # noqa: F401
from src.services.llm import LLMService

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class SafeFormatDict(dict):
    def __missing__(self, key: str) -> str:
        return ""


class LLMColumnEnricher:
    def __init__(self, session: Session, llm_service: LLMService):
        self.session = session
        self.llm_service = llm_service

    def enrich_column(
        self,
        model: Type,
        source_col: str,
        target_col: str,
        prompt_path: str,
        batch_size: int = 20,
        force: bool = False,
        limit: int | None = None,
    ) -> int:
        self._validate_columns(model, source_col, target_col)

        source_attr = getattr(model, source_col)
        target_attr = getattr(model, target_col)
        prompt_template = self._load_prompt(prompt_path)

        stmt = select(model).where(source_attr.isnot(None), source_attr != "")
        if not force:
            stmt = stmt.where(self._build_empty_target_filter(model, target_col, target_attr))
        stmt = self._apply_stable_ordering(model, stmt)
        if limit is not None:
            stmt = stmt.limit(limit)

        records = self.session.execute(stmt).scalars().all()
        total_records = len(records)
        logger.info("Found %s records in %s requiring enrichment.", total_records, model.__tablename__)

        updated_count = 0
        for index in range(0, total_records, batch_size):
            batch = records[index:index + batch_size]
            batch_updated = 0
            for record in batch:
                try:
                    source_text = getattr(record, source_col)
                    prompt = self._render_prompt(prompt_template, record, source_text)
                    extracted = self.llm_service.extract_json(prompt)
                    setattr(record, target_col, self._serialize_for_column(model, target_col, extracted))
                    updated_count += 1
                    batch_updated += 1
                except Exception as exc:
                    logger.error("Failed to enrich record %s: %s", getattr(record, "id", "<unknown>"), exc)
            try:
                self.session.commit()
                logger.info(
                    "Processed batch %s, enriched %s/%s records so far.",
                    index // batch_size + 1,
                    updated_count,
                    total_records,
                )
            except Exception as exc:
                self.session.rollback()
                updated_count -= batch_updated
                logger.error("Failed to commit batch starting at index %s: %s", index, exc)
                raise

        logger.info("Finished enrichment. Successfully enriched %s records.", updated_count)
        return updated_count

    @staticmethod
    def _validate_columns(model: Type, source_col: str, target_col: str) -> None:
        if not hasattr(model, source_col):
            raise ValueError(f"Model {model.__name__} does not have source column {source_col}")
        if not hasattr(model, target_col):
            raise ValueError(f"Model {model.__name__} does not have target column {target_col}")

    @staticmethod
    def _load_prompt(prompt_path: str) -> str:
        return Path(prompt_path).read_text(encoding="utf-8")

    @staticmethod
    def _build_empty_target_filter(model: Type, target_col: str, target_attr: Any) -> Any:
        column_type = model.__table__.columns[target_col].type
        if isinstance(column_type, JSONB):
            return target_attr.is_(None)
        if isinstance(column_type, String):
            return or_(target_attr.is_(None), target_attr == "")
        return target_attr.is_(None)

    @staticmethod
    def _render_prompt(prompt_template: str, record: Any, source_text: str) -> str:
        row_context = {
            key: value
            for key, value in vars(record).items()
            if not key.startswith("_")
        }
        row_context["source_text"] = source_text

        required_fields = {
            field_name
            for _, field_name, _, _ in Formatter().parse(prompt_template)
            if field_name
        }
        safe_context = SafeFormatDict({key: row_context.get(key, "") for key in required_fields})
        return prompt_template.format_map(safe_context)

    @staticmethod
    def _serialize_for_column(model: Type, target_col: str, value: dict[str, Any]) -> Any:
        column_type = model.__table__.columns[target_col].type
        if isinstance(column_type, JSONB):
            return value
        return json.dumps(value, ensure_ascii=True)

    @staticmethod
    def _apply_stable_ordering(model: Type, stmt: Any) -> Any:
        primary_keys = list(model.__table__.primary_key.columns)
        if primary_keys:
            return stmt.order_by(*primary_keys)
        return stmt


def get_model_mapping() -> dict[str, Type]:
    return {
        mapper.class_.__name__: mapper.class_
        for mapper in Base.registry.mappers
        if hasattr(mapper.class_, "__tablename__")
    }


if __name__ == "__main__":
    model_mapping = get_model_mapping()
    parser = argparse.ArgumentParser(description="Enrich database columns using an OpenAI prompt file")
    parser.add_argument(
        "--model",
        type=str,
        choices=sorted(model_mapping.keys()),
        default="Listing",
        help="SQLAlchemy model class to enrich",
    )
    parser.add_argument("--source", type=str, default="description", help="Source column name")
    parser.add_argument("--target", type=str, default="description_llm", help="Target column name")
    parser.add_argument(
        "--prompt",
        type=str,
        default="prompts/listing_description_extract.txt",
        help="Path to the prompt template file",
    )
    parser.add_argument("--batch-size", type=int, default=settings.llm_batch_size, help="LLM batch size")
    parser.add_argument("--force", action="store_true", help="Reprocess rows even when target column is already filled")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of rows to process")
    args = parser.parse_args()
    selected_model = model_mapping[args.model]

    with SessionLocal() as session:
        enricher = LLMColumnEnricher(session, LLMService())
        enricher.enrich_column(
            model=selected_model,
            source_col=args.source,
            target_col=args.target,
            prompt_path=args.prompt,
            batch_size=args.batch_size,
            force=args.force,
            limit=args.limit,
        )
