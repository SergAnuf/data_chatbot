import pytest
from sqlalchemy import text
from src.db.connection import engine

def test_database_connection():
    """
    Test that we can connect to the PostgreSQL database.
    This will fail if the database isn't running or credentials in .env are bad.
    """
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))
            assert result.fetchone()[0] == 1
    except Exception as e:
        pytest.fail(f"Database connection failed: {e}")

def test_query_listings_table():
    """
    Test that we can query the listings.listing table.
    Prints the first 5 rows.
    """
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT * FROM listings.listing LIMIT 5"))
            rows = result.fetchall()
            print(f"\nFetched {len(rows)} rows from listings.listing:")
            for row in rows:
                print(row)
    except Exception as e:
        pytest.fail(f"Querying listings.listing failed: {e}")
