from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from src.config.settings import settings

# Setup SQLAlchemy engine (Synchronous)
engine = create_engine(settings.db_connection,
                       pool_pre_ping=True,
                       pool_recycle=1800
                       )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db_session():
    """Dependency or utility to get a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
