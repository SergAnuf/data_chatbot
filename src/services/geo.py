import googlemaps
from src.config.settings import settings

class GeoService:
    def __init__(self):
        self.client = googlemaps.Client(key=settings.google_places_api_key)

    def fetch_places(self, location: str, radius: int, type: str):
        """
        Fetches places (amenities) from Google Places API.
        location: comma-separated string "lat,lng"
        radius: search radius in meters
        type: type of place (e.g., 'restaurant', 'school')
        """
        response = self.client.places_nearby(
            location=location,
            radius=radius,
            type=type
        )
        return response.get("results", [])
