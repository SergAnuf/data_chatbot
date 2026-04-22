from src.services.geo import GeoService


class FakePlacesClient:
    def __init__(self):
        self.calls = []

    def places_nearby(self, **kwargs):
        self.calls.append(kwargs)
        if kwargs.get("page_token") == "page-2":
            return {
                "results": [
                    {"place_id": "b", "name": "Second"},
                    {"place_id": "c", "name": "Third"},
                ]
            }

        return {
            "results": [
                {"place_id": "a", "name": "First"},
                {"place_id": "b", "name": "Second"},
            ],
            "next_page_token": "page-2",
        }


class RecordingGeoService(GeoService):
    def __init__(self):
        super().__init__(client=FakePlacesClient(), page_delay_seconds=0)
        self.fetch_calls = []

    def fetch_places(self, location: str, radius: int, type: str, max_pages: int = 3):
        self.fetch_calls.append(
            {
                "location": location,
                "radius": radius,
                "type": type,
                "max_pages": max_pages,
            }
        )
        return [
            {"place_id": f"{location}-1", "name": "One"},
            {"place_id": "shared", "name": "Shared"},
        ]


def test_fetch_places_follows_pagination_and_deduplicates():
    service = GeoService(client=FakePlacesClient(), page_delay_seconds=0)

    results = service.fetch_places("37.9838,23.7275", 1500, "cafe")

    assert [place["place_id"] for place in results] == ["a", "b", "c"]


def test_deduplicate_places_keeps_the_first_occurrence():
    results = GeoService._deduplicate_places(
        [
            {"place_id": "a", "name": "First name"},
            {"place_id": "a", "name": "Later name"},
            {"place_id": "b", "name": "Other"},
        ]
    )

    assert results == [
        {"place_id": "a", "name": "First name"},
        {"place_id": "b", "name": "Other"},
    ]


def test_fetch_places_in_bounds_aggregates_grid_results_without_duplicates():
    service = RecordingGeoService()

    results = service.fetch_places_in_bounds(
        bounds=(37.98, 23.72, 37.99, 23.73),
        radius=500,
        type="school",
    )

    assert len(service.fetch_calls) >= 1
    assert len(results) == len(service.fetch_calls) + 1
    assert any(place["place_id"] == "shared" for place in results)


def test_fetch_places_for_circle_formats_location_and_delegates():
    service = RecordingGeoService()

    results = service.fetch_places_for_circle(
        center_lat=37.9838,
        center_lng=23.7275,
        radius=700,
        type="school",
        max_pages=2,
    )

    assert results[0]["place_id"] == "37.9838,23.7275-1"
    assert service.fetch_calls == [
        {
            "location": "37.9838,23.7275",
            "radius": 700,
            "type": "school",
            "max_pages": 2,
        }
    ]


def test_build_search_circles_returns_center_and_polygon_wkts():
    service = GeoService(client=FakePlacesClient(), page_delay_seconds=0)

    circles = service.build_search_circles(
        bounds=(37.98, 23.72, 37.99, 23.73),
        radius=500,
    )

    assert len(circles) >= 1
    assert circles[0]["center_wkt"].startswith("SRID=4326;POINT(")
    assert circles[0]["circle_wkt"].startswith("SRID=4326;POLYGON((")


def test_build_grid_points_skips_points_inside_exclusion_polygon():
    service = GeoService(client=FakePlacesClient(), page_delay_seconds=0)

    points = list(
        service._build_grid_points(
            bounds=(37.84, 23.58, 37.86, 23.62),
            radius=500,
            overlap_ratio=0.25,
            exclusion_polygons=[[(37.84, 23.58), (37.86, 23.58), (37.84, 23.62)]],
        )
    )

    assert len(points) >= 1
    assert "37.84,23.58" not in points


def test_build_grid_points_inclusion_overrides_exclusion():
    service = GeoService(client=FakePlacesClient(), page_delay_seconds=0)

    points = list(
        service._build_grid_points(
            bounds=(37.84, 23.58, 37.86, 23.62),
            radius=500,
            overlap_ratio=0.25,
            exclusion_polygons=[[(37.84, 23.58), (37.86, 23.58), (37.86, 23.62), (37.84, 23.62)]],
            inclusion_polygons=[[(37.84, 23.58), (37.845, 23.58), (37.845, 23.585), (37.84, 23.585)]],
        )
    )

    assert "37.84,23.58" in points
