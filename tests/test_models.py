import pytest
from sqlalchemy.orm import Session
from src.db.connection import engine
from src.db.models import (
    RawListingIngest,
    Listing,
    ListingGeoFeatures,
    EducationPoint,
    Sport,
    Park
)

MODELS = [
    RawListingIngest,
    Listing,
    ListingGeoFeatures,
    EducationPoint,
    Sport,
    Park
]

@pytest.fixture(scope="function")
def db_session():
    """Create a new database session for a test."""
    session = Session(engine)
    yield session
    session.close()

@pytest.mark.parametrize("model", MODELS)
def test_model_validity(db_session, model):
    """
    Test that each model maps correctly to the database by attempting to query it.
    If the table doesn't exist, schema is wrong, or columns mismatch and cause issues
    on fetch, this will raise a SQLAlchemyError.
    """
    try:
        # A simple query that fetches at most one record to check table and column mappings
        result = db_session.query(model).limit(1).all()
        # Mappings are valid if we can query the table without raising exceptions
        assert isinstance(result, list)
    except Exception as e:
        pytest.fail(f"Querying model {model.__name__} failed: {e}")
