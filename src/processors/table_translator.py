import logging
import argparse
import sys
from typing import Type
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from src.db.connection import Base
from src.db.connection import SessionLocal
from src.db import models as _models  # noqa: F401
from src.services.translate import TranslateService

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TableTranslator:
    def __init__(self, session: Session, translate_service: TranslateService):
        self.session = session
        self.translate_service = translate_service

    def translate_column(
        self,
        model: Type,
        source_col: str,
        target_col: str,
        target_lang: str = "en",
        batch_size: int = 50,
        limit: int | None = None,
        use_skip_locked: bool = False,
    ):
        """
        Translates a column in a given SQLAlchemy model and saves to a target column.
        Only translates rows where the target column is currently null and source is not null.
        """
        if not hasattr(model, source_col):
            raise ValueError(f"Model {model.__name__} does not have source column {source_col}")
        if not hasattr(model, target_col):
            raise ValueError(f"Model {model.__name__} does not have target column {target_col}")

        source_attr = getattr(model, source_col)
        target_attr = getattr(model, target_col)

        stmt = select(model).where(
            source_attr.isnot(None),
            source_attr != '',
            or_(target_attr.is_(None), target_attr == '')
        )
        stmt = self._apply_stable_ordering(model, stmt)
        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_records = self.session.execute(count_stmt).scalar_one()
        if limit is not None:
            total_records = min(total_records, limit)

        logger.info(f"Found {total_records} records in {model.__tablename__} requiring translation.")
        if total_records == 0:
            return

        updated_count = 0
        batch_number = 0
        while updated_count < total_records:
            remaining = total_records - updated_count
            current_batch_size = min(batch_size, remaining)
            batch_stmt = stmt.limit(current_batch_size)
            if use_skip_locked:
                batch_stmt = batch_stmt.with_for_update(skip_locked=True)

            batch = self.session.execute(batch_stmt).scalars().all()
            if not batch:
                break

            batch_number += 1

            # Extract texts
            texts_to_translate = [getattr(record, source_col) for record in batch]

            try:
                # Batch translate
                translated_texts = self.translate_service.translate_batch(texts_to_translate, target_language=target_lang)

                # Assign back
                for record, translated_text in zip(batch, translated_texts):
                    setattr(record, target_col, translated_text)
                    updated_count += 1

                self.session.commit()
                logger.info(f"Processed batch {batch_number}, translated {updated_count}/{total_records} records so far.")
            except Exception as e:
                self.session.rollback()
                logger.error(f"Failed to translate batch {batch_number}: {e}")
                # We can choose to continue or break, breaking here is safer
                break

        logger.info(f"Finished translation. Successfully translated {updated_count} records in {model.__tablename__}.")

    @staticmethod
    def _apply_stable_ordering(model: Type, stmt):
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

    parser = argparse.ArgumentParser(description="Translate database columns using Google Translate")
    parser.add_argument(
        "--model",
        type=str,
        choices=sorted(model_mapping.keys()),
        default="Sport",
        help="SQLAlchemy model class to translate",
    )
    parser.add_argument("--source", type=str, default="name", help="Source column name")
    parser.add_argument("--target", type=str, default="name_en", help="Target column name")
    parser.add_argument("--lang", type=str, default="en", help="Target language code")
    parser.add_argument("--batch-size", type=int, default=50, help="Translation batch size")
    parser.add_argument("--limit", type=int, default=None, help="Maximum number of rows to process")
    parser.add_argument(
        "--skip-locked",
        action="store_true",
        help="Claim rows with FOR UPDATE SKIP LOCKED so multiple workers can run safely in parallel",
    )
    
    args = parser.args() if hasattr(parser, 'args') else parser.parse_args()
    
    selected_model = model_mapping[args.model]

    try:
        with SessionLocal() as session:
            translate_service = TranslateService()
            translator = TableTranslator(session, translate_service)
            
            logger.info(f"Starting translation for {selected_model.__tablename__} table...")
            translator.translate_column(
                model=selected_model,
                source_col=args.source,
                target_col=args.target,
                target_lang=args.lang,
                batch_size=args.batch_size,
                limit=args.limit,
                use_skip_locked=args.skip_locked,
            )
    except Exception as e:
        logger.error(f"Translation execution failed: {e}")
        sys.exit(1)
