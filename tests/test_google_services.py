import pytest
import os
import googlemaps
from google.cloud import translate_v2 as translate
from src.config.settings import settings
from src.services.geo import GeoService
from src.pipeline.etl import (
    GREATER_ATHENS_BOUNDS,
    athens_exclusion_polygons,
    athens_inclusion_polygons,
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
