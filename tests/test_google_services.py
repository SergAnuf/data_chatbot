import pytest
import os
import googlemaps
from google.cloud import translate_v2 as translate
from src.config.settings import settings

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
