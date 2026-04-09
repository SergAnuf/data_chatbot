import logging
import argparse
import sys
from typing import Type
from sqlalchemy import select, or_
from sqlalchemy.orm import Session
from src.db.connection import SessionLocal
from src.services.translate import TranslateService

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class TableTranslator:
    def __init__(self, session: Session, translate_service: TranslateService):
        self.session = session
        self.translate_service = translate_service

    def translate_column(self, model: Type, source_col: str, target_col: str, target_lang: str = "en", batch_size: int = 50):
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
        
        # We need a primary key to fetch back or just update objects
        # We use SQLAlchemy ORM objects directly
        stmt = select(model).where(
            source_attr.isnot(None), 
            source_attr != '',
            or_(target_attr.is_(None), target_attr == '')
        )
        records = self.session.execute(stmt).scalars().all()
        
        total_records = len(records)
        logger.info(f"Found {total_records} records in {model.__tablename__} requiring translation.")
        if total_records == 0:
            return
        
        updated_count = 0
        for i in range(0, total_records, batch_size):
            batch = records[i:i + batch_size]
            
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
                logger.info(f"Processed batch {i // batch_size + 1}, translated {updated_count}/{total_records} records so far.")
            except Exception as e:
                self.session.rollback()
                logger.error(f"Failed to translate batch starting at index {i}: {e}")
                # We can choose to continue or break, breaking here is safer
                break
            
        logger.info(f"Finished translation. Successfully translated {updated_count} records in {model.__tablename__}.")

if __name__ == "__main__":
    from src.db.models import Sport, EducationPoint
    
    # Simple CLI to choose model
    parser = argparse.ArgumentParser(description="Translate database columns using Google Translate")
    parser.add_argument("--model", type=str, choices=["Sport", "EducationPoint"], default="Sport", help="SQLAlchemy model class to translate")
    parser.add_argument("--source", type=str, default="name", help="Source column name")
    parser.add_argument("--target", type=str, default="name_en", help="Target column name")
    parser.add_argument("--lang", type=str, default="en", help="Target language code")
    parser.add_argument("--batch-size", type=int, default=50, help="Translation batch size")
    
    args = parser.args() if hasattr(parser, 'args') else parser.parse_args()
    
    model_mapping = {
        "Sport": Sport,
        "EducationPoint": EducationPoint
    }
    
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
                batch_size=args.batch_size
            )
    except Exception as e:
        logger.error(f"Translation execution failed: {e}")
        sys.exit(1)
