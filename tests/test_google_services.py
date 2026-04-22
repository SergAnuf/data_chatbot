import pytest
import os
from types import SimpleNamespace
import googlemaps
from google.cloud import translate_v2 as translate
from sqlalchemy import Column, Float, Integer, MetaData, String, Table, create_engine
from sqlalchemy.orm import Session
from src.config.settings import settings
from src.services.geo import GeoService
from src.pipeline.etl import (
    GREATER_ATHENS_BOUNDS,
    athens_exclusion_polygons,
    athens_inclusion_polygons,
    sync_google_places_to_table,
    sync_schools_google,
    sync_schools_google_for_circle,
)

def test_google_maps_connection():
    """
    Test connection to Google Maps API.
    Fails if the key is invalid. Skips if the key is not configured.
    """
    if not settings.google_places_api_key:
        pytest.skip("GOOGLE_PLACES_API_KEY not set in environment.")
    
    try:
        # Initialize Google Maps client
        gmaps = googlemaps.Client(key=settings.google_places_api_key)
        # Try a simple geocoding call to verify the key is valid
        result = gmaps.geocode('Athens, Greece')
        assert isinstance(result, list)
        print("\nGoogle Maps API connection successful. Geocode result for Athens found.")
    except Exception as e:
        pytest.fail(f"Google Maps API connection failed: {e}")

def test_google_translation_connection():
    """
    Test connection to Google Cloud Translation API.
    Fails if credentials are invalid. Skips if credentials are not configured.
    """
    if not settings.google_application_credentials:
        pytest.skip("GOOGLE_APPLICATION_CREDENTIALS not set in environment.")
    
    # Ensure the environment variable is set for the Google Cloud client library
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.google_application_credentials
    
    try:
        # Initialize Translation client
        translate_client = translate.Client()
        # Perform a simple translation (English to Greek) to verify credentials
        result = translate_client.translate('Hello world', target_language='el')
        assert 'translatedText' in result
        print(f"\nGoogle Translation API connection successful. 'Hello world' -> '{result['translatedText']}'")
    except Exception as e:
        pytest.fail(f"Google Cloud Translation API connection failed: {e}")


def test_google_places_finds_shops_in_athens():
    """
    Test that Google Places can find shop-related results in central Athens.
    Skips if the Places API key is not configured.
    """
    if not settings.google_places_api_key:
        pytest.skip("GOOGLE_PLACES_API_KEY not set in environment.")

    try:
        gmaps = googlemaps.Client(key=settings.google_places_api_key)
        result = gmaps.places_nearby(
            location=(37.9838, 23.7275),
            radius=3000,
            keyword="shop",
        )
        shops = result.get("results", [])
        assert len(shops) >= 3, "Expected at least 3 shop results in Athens."

        sample_names = [shop.get("name", "<unnamed>") for shop in shops[:5]]
        print(f"\nFound {len(shops)} shop results in Athens. Sample: {sample_names}")
    except Exception as e:
        pytest.fail(f"Google Places shop lookup in Athens failed: {e}")


def test_google_places_finds_schools_for_one_etl_circle():
    """
    Test one search circle produced by the ETL geometry and verify that Google
    Places returns school results for it.
    """
    if not settings.google_places_api_key:
        pytest.skip("GOOGLE_PLACES_API_KEY not set in environment.")

    try:
        service = GeoService(page_delay_seconds=0)
        circles = service.build_search_circles(
            bounds=GREATER_ATHENS_BOUNDS,
            radius=700,
            overlap_ratio=0.25,
            exclusion_polygons=athens_exclusion_polygons(),
            inclusion_polygons=athens_inclusion_polygons(),
        )
        assert circles, "Expected at least one ETL search circle."

        first_circle = circles[0]
        schools = service.fetch_places_for_circle(
            center_lat=first_circle["center_lat"],
            center_lng=first_circle["center_lng"],
            radius=700,
            type="school",
            max_pages=1,
        )
        assert schools, "Expected at least one school result for the ETL search circle."

        sample_names = [school.get("name", "<unnamed>") for school in schools[:5]]
        print(
            "\nFound "
            f"{len(schools)} school results for ETL circle centered at "
            f"({first_circle['center_lat']}, {first_circle['center_lng']}). "
            f"Sample: {sample_names}"
        )
    except Exception as e:
        pytest.fail(f"Google Places school lookup for one ETL circle failed: {e}")


class FakeSession:
    def __init__(self, existing=None):
        self.existing = existing or {}
        self.added = []

    def get(self, model, key):
        return self.existing.get(key)

    def add(self, obj):
        self.added.append(obj)
        self.existing[obj.id] = obj


class FakeSchoolGeoService:
    def fetch_places_for_circle(self, center_lat, center_lng, radius, type, max_pages):
        mapping = {
            (37.1, 23.1): [
                {
                    "place_id": "school-a",
                    "name": "School A",
                    "rating": 4.5,
                    "geometry": {"location": {"lat": 37.11, "lng": 23.11}},
                }
            ],
            (37.2, 23.2): [
                {
                    "place_id": "school-a",
                    "name": "School A Updated",
                    "rating": 4.8,
                    "geometry": {"location": {"lat": 37.22, "lng": 23.22}},
                },
                {
                    "place_id": "school-b",
                    "name": "School B",
                    "rating": 4.1,
                    "geometry": {"location": {"lat": 37.23, "lng": 23.23}},
                },
            ],
        }
        return mapping[(center_lat, center_lng)]


def build_places_target_table():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    table = Table(
        "places_google",
        metadata,
        Column("id", String, primary_key=True),
        Column("circle_id", Integer, nullable=False),
        Column("latitude", Float),
        Column("longitude", Float),
        Column("ranking", Float),
    )
    metadata.create_all(engine)
    return engine, table


def build_places_target_table_with_name():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    table = Table(
        "places_google",
        metadata,
        Column("id", String, primary_key=True),
        Column("name", String),
        Column("circle_id", Integer, nullable=False),
        Column("latitude", Float),
        Column("longitude", Float),
        Column("ranking", Float),
    )
    metadata.create_all(engine)
    return engine, table


def test_sync_schools_google_for_circle_keeps_first_found_school():
    session = FakeSession(existing={"existing-school": object()})

    inserted, skipped = sync_schools_google_for_circle(
        session=session,
        circle_id=1,
        results=[
            {
                "place_id": "new-school",
                "name": "New School",
                "rating": 4.7,
                "geometry": {"location": {"lat": 37.1, "lng": 23.1}},
            },
            {
                "place_id": "new-school",
                "name": "New School Duplicate",
                "rating": 4.2,
                "geometry": {"location": {"lat": 38.0, "lng": 24.0}},
            },
            {
                "place_id": "existing-school",
                "name": "Existing School",
                "rating": 4.9,
                "geometry": {"location": {"lat": 37.2, "lng": 23.2}},
            },
        ],
    )

    assert inserted == 1
    assert skipped == 2
    assert len(session.added) == 1
    assert session.added[0].id == "new-school"
    assert session.added[0].circle_id == 1
    assert session.added[0].latitude == 37.1
    assert session.added[0].longitude == 23.1
    assert session.added[0].ranking == 4.7


def test_sync_schools_google_for_circle_persists_name_when_target_table_has_name_column():
    engine, table = build_places_target_table_with_name()
    session = Session(engine)

    inserted, skipped = sync_schools_google_for_circle(
        session=session,
        circle_id=3,
        target_table=table,
        results=[
            {
                "place_id": "named-school",
                "name": "Named School",
                "rating": 4.4,
                "geometry": {"location": {"lat": 37.5, "lng": 23.5}},
            },
        ],
    )
    row = session.execute(table.select()).one()

    assert inserted == 1
    assert skipped == 0
    assert row.id == "named-school"
    assert row.name == "Named School"
    assert row.circle_id == 3
    session.close()


def test_sync_schools_google_keeps_first_circle_id_across_overlapping_circles():
    engine, table = build_places_target_table()
    session = Session(engine)
    summary = sync_schools_google(
        session=session,
        geo_service=FakeSchoolGeoService(),
        max_pages=1,
        circles=[
            SimpleNamespace(id=1, center_lat=37.1, center_lng=23.1, radius_m=700),
            SimpleNamespace(id=2, center_lat=37.2, center_lng=23.2, radius_m=700),
        ],
        target_table=table,
    )
    rows = session.execute(table.select().order_by(table.c.id.asc())).all()

    assert summary == {
        "circles_processed": 2,
        "results_seen": 3,
        "inserted": 2,
        "skipped": 1,
    }
    assert len(rows) == 2
    assert rows[0].id == "school-a"
    assert rows[0].circle_id == 1
    assert rows[0].latitude == 37.11
    assert rows[0].longitude == 23.11
    assert rows[0].ranking == 4.5
    assert rows[1].id == "school-b"
    assert rows[1].circle_id == 2
    session.close()


def test_sync_google_places_to_table_supports_generic_field_mapping():
    engine, table = build_places_target_table()
    session = Session(engine)
    summary = sync_google_places_to_table(
        session=session,
        geo_service=FakeSchoolGeoService(),
        place_type="school",
        field_map={
            "place_id": "id",
            "__circle_id__": "circle_id",
            "geometry.location.lat": "latitude",
            "geometry.location.lng": "longitude",
            "rating": "ranking",
        },
        max_pages=1,
        circles=[
            SimpleNamespace(id=5, center_lat=37.1, center_lng=23.1, radius_m=700),
        ],
        target_table=table,
    )
    row = session.execute(table.select()).one()

    assert summary == {
        "circles_processed": 1,
        "results_seen": 1,
        "inserted": 1,
        "skipped": 0,
    }
    assert row.id == "school-a"
    assert row.circle_id == 5
    assert row.latitude == 37.11
    assert row.longitude == 23.11
    assert row.ranking == 4.5
    session.close()


def test_sync_google_places_to_table_auto_maps_name_when_target_table_supports_it():
    engine, table = build_places_target_table_with_name()
    session = Session(engine)
    summary = sync_google_places_to_table(
        session=session,
        geo_service=FakeSchoolGeoService(),
        place_type="school",
        field_map={
            "place_id": "id",
            "__circle_id__": "circle_id",
            "geometry.location.lat": "latitude",
            "geometry.location.lng": "longitude",
            "rating": "ranking",
        },
        max_pages=1,
        circles=[
            SimpleNamespace(id=5, center_lat=37.1, center_lng=23.1, radius_m=700),
        ],
        target_table=table,
    )
    row = session.execute(table.select()).one()

    assert summary == {
        "circles_processed": 1,
        "results_seen": 1,
        "inserted": 1,
        "skipped": 0,
    }
    assert row.id == "school-a"
    assert row.name == "School A"
    assert row.circle_id == 5
    session.close()
