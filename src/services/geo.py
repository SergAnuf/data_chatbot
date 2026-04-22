import math
import time
from typing import Iterable

import googlemaps

from src.config.settings import settings

class GeoService:
    def __init__(self, client=None, page_delay_seconds: float = 2.0):
        self.client = client or googlemaps.Client(
            key=settings.google_places_api_key,
            requests_kwargs={"timeout": settings.google_places_timeout_seconds},
        )
        self.page_delay_seconds = page_delay_seconds

    def fetch_places(self, location: str, radius: int, type: str, max_pages: int = 3):
        """
        Fetches places (amenities) from Google Places API, following pagination
        up to the API's maximum page count for a single search.
        location: comma-separated string "lat,lng"
        radius: search radius in meters
        type: type of place (e.g., 'restaurant', 'school')
        """
        response = self.client.places_nearby(
            location=location,
            radius=radius,
            type=type
        )
        results = response.get("results", [])
        next_page_token = response.get("next_page_token")
        pages_fetched = 1

        while next_page_token and pages_fetched < max_pages:
            time.sleep(self.page_delay_seconds)
            response = self.client.places_nearby(page_token=next_page_token)
            results.extend(response.get("results", []))
            next_page_token = response.get("next_page_token")
            pages_fetched += 1

        return self._deduplicate_places(results)

    def fetch_places_for_circle(
        self,
        center_lat: float,
        center_lng: float,
        radius: int,
        type: str,
        max_pages: int = 3,
    ) -> list[dict]:
        return self.fetch_places(
            location=f"{center_lat},{center_lng}",
            radius=radius,
            type=type,
            max_pages=max_pages,
        )

    def fetch_places_in_bounds(
        self,
        bounds: tuple[float, float, float, float],
        radius: int,
        type: str,
        overlap_ratio: float = 0.25,
        max_pages: int = 3,
        exclusion_polygons: list[list[tuple[float, float]]] | None = None,
        inclusion_polygons: list[list[tuple[float, float]]] | None = None,
    ):
        """
        Fetches places across a bounding box by issuing overlapping nearby
        searches on a simple grid and deduplicating by place_id.

        bounds: (south_lat, west_lng, north_lat, east_lng)
        """
        aggregated_results = []

        for location in self._build_grid_points(
            bounds,
            radius,
            overlap_ratio,
            exclusion_polygons,
            inclusion_polygons,
        ):
            aggregated_results.extend(
                self.fetch_places(
                    location=location,
                    radius=radius,
                    type=type,
                    max_pages=max_pages,
                )
            )

        return self._deduplicate_places(aggregated_results)

    def build_search_circles(
        self,
        bounds: tuple[float, float, float, float],
        radius: int,
        overlap_ratio: float = 0.25,
        polygon_sides: int = 36,
        exclusion_polygons: list[list[tuple[float, float]]] | None = None,
        inclusion_polygons: list[list[tuple[float, float]]] | None = None,
    ) -> list[dict]:
        circles = []
        for idx, location in enumerate(
            self._build_grid_points(
                bounds,
                radius,
                overlap_ratio,
                exclusion_polygons,
                inclusion_polygons,
            ),
            start=1,
        ):
            lat_str, lng_str = location.split(",")
            center_lat = float(lat_str)
            center_lng = float(lng_str)
            circles.append(
                {
                    "grid_id": idx,
                    "center_lat": center_lat,
                    "center_lng": center_lng,
                    "center_wkt": f"SRID=4326;POINT({center_lng} {center_lat})",
                    "circle_wkt": self._build_circle_wkt(
                        center_lat=center_lat,
                        center_lng=center_lng,
                        radius_m=radius,
                        polygon_sides=polygon_sides,
                    ),
                }
            )
        return circles

    @staticmethod
    def _deduplicate_places(places: list[dict]) -> list[dict]:
        deduped = {}
        for place in places:
            place_id = place.get("place_id")
            if place_id and place_id not in deduped:
                deduped[place_id] = place
        return list(deduped.values())

    @staticmethod
    def _build_grid_points(
        bounds: tuple[float, float, float, float],
        radius: int,
        overlap_ratio: float,
        exclusion_polygons: list[list[tuple[float, float]]] | None = None,
        inclusion_polygons: list[list[tuple[float, float]]] | None = None,
    ) -> Iterable[str]:
        south_lat, west_lng, north_lat, east_lng = bounds
        if not 0 <= overlap_ratio < 1:
            raise ValueError("overlap_ratio must be between 0 and 1.")

        center_lat = (south_lat + north_lat) / 2
        lat_step = GeoService._meters_to_lat_degrees(radius * 2 * (1 - overlap_ratio))
        lng_step = GeoService._meters_to_lng_degrees(radius * 2 * (1 - overlap_ratio), center_lat)

        lat = south_lat
        while lat <= north_lat:
            lng = west_lng
            while lng <= east_lng:
                point = (lat, lng)
                is_included = GeoService._point_in_any_polygon(point, inclusion_polygons or [])
                is_excluded = GeoService._point_in_any_polygon(point, exclusion_polygons or [])
                if is_included or not is_excluded:
                    yield f"{lat},{lng}"
                lng += lng_step
            lat += lat_step

    @staticmethod
    def _meters_to_lat_degrees(meters: float) -> float:
        return meters / 111_320

    @staticmethod
    def _meters_to_lng_degrees(meters: float, latitude: float) -> float:
        cosine = max(math.cos(math.radians(latitude)), 0.01)
        return meters / (111_320 * cosine)

    @classmethod
    def _build_circle_wkt(
        cls,
        center_lat: float,
        center_lng: float,
        radius_m: int,
        polygon_sides: int = 36,
    ) -> str:
        points = []
        for step in range(polygon_sides):
            angle = (2 * math.pi * step) / polygon_sides
            lat_offset = cls._meters_to_lat_degrees(radius_m * math.sin(angle))
            lng_offset = cls._meters_to_lng_degrees(radius_m * math.cos(angle), center_lat)
            point_lat = center_lat + lat_offset
            point_lng = center_lng + lng_offset
            points.append(f"{point_lng} {point_lat}")

        points.append(points[0])
        return f"SRID=4326;POLYGON(({', '.join(points)}))"

    @staticmethod
    def _point_in_any_polygon(
        point: tuple[float, float],
        polygons: list[list[tuple[float, float]]],
    ) -> bool:
        return any(GeoService._point_in_polygon(point, polygon) for polygon in polygons)

    @staticmethod
    def _point_in_polygon(
        point: tuple[float, float],
        polygon: list[tuple[float, float]],
    ) -> bool:
        lat, lng = point
        inside = False
        j = len(polygon) - 1

        for i in range(len(polygon)):
            lat_i, lng_i = polygon[i]
            lat_j, lng_j = polygon[j]
            intersects = ((lng_i > lng) != (lng_j > lng)) and (
                lat < (lat_j - lat_i) * (lng - lng_i) / ((lng_j - lng_i) or 1e-12) + lat_i
            )
            if intersects:
                inside = not inside
            j = i

        return inside
