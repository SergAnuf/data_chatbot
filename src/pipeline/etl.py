from src.db.connection import SessionLocal
from src.db.connection import engine
from src.services.geo import GeoService
from src.services.translate import TranslateService
from src.db.models import Base, EducationPoint, Sport, GeoCafe, GeoSearchCircle

GREATER_ATHENS_BOUNDS = (37.84, 23.58, 38.10, 23.93)
GREATER_ATHENS_SEA_EXCLUSION = [
    (37.84, 23.58),
    (37.955, 23.58),
    (37.94, 23.615),
    (37.915, 23.655),
    (37.89, 23.70),
    (37.865, 23.745),
    (37.84, 23.775),
]
GREATER_ATHENS_RECTANGLE_EXCLUSION = [
    (37.84, 23.74),
    (37.97, 23.74),
    (37.97, 23.86),
    (37.84, 23.86),
]
GREATER_ATHENS_WEST_EDGE_EXCLUSION = [
    (37.985, 23.58),
    (38.03, 23.58),
    (38.03, 23.605),
    (37.985, 23.605),
]
GREATER_ATHENS_NORTHEAST_EXCLUSION = [
    (38.07, 23.82),
    (38.10, 23.82),
    (38.10, 23.93),
    (38.07, 23.93),
]
GREATER_ATHENS_SOUTHWEST_EXCLUSION = [
    (37.775, 23.66),
    (37.81, 23.66),
    (37.81, 23.725),
    (37.775, 23.725),
]
GREATER_ATHENS_SOUTHEAST_EXCLUSION = [
    (37.84, 23.88),
    (37.89, 23.88),
    (37.89, 23.915),
    (37.84, 23.915),
]
GREATER_ATHENS_SOUTH_CENTRAL_INCLUSION = [
    (37.885, 23.705),
    (37.935, 23.705),
    (37.935, 23.745),
    (37.885, 23.745),
]


def athens_exclusion_polygons() -> list[list[tuple[float, float]]]:
    return [
        GREATER_ATHENS_SEA_EXCLUSION,
        GREATER_ATHENS_RECTANGLE_EXCLUSION,
        GREATER_ATHENS_WEST_EDGE_EXCLUSION,
        GREATER_ATHENS_NORTHEAST_EXCLUSION,
        GREATER_ATHENS_SOUTHWEST_EXCLUSION,
        GREATER_ATHENS_SOUTHEAST_EXCLUSION,
    ]


def athens_inclusion_polygons() -> list[list[tuple[float, float]]]:
    return [GREATER_ATHENS_SOUTH_CENTRAL_INCLUSION]


def translate_geo_names():
    """ Translates the Greek names in geo.education_points and geo.sports to English. """
    print("Starting translation ETL...")
    session = SessionLocal()
    translate_service = TranslateService()
    
    try:
        # Example: Fetch missing translations
        points = session.query(EducationPoint).filter(EducationPoint.name.isnot(None), EducationPoint.name_en.is_(None)).limit(50).all()
        for point in points:
            translated = translate_service.translate_text(point.name, 'en')
            point.name_en = translated
            print(f"Translated: {point.name} -> {translated}")
        
        session.commit()
    except Exception as e:
        session.rollback()
        print(f"Translation failed: {e}")
    finally:
        session.close()

def fetch_amenities_from_google(place_type: str = "cafe", radius: int = 1500):
    """ Fetches new amenities from Google Places API and saves them into corresponding geo tables. """
    print("Starting Google Places ETL...")
    session = SessionLocal()
    geo_service = GeoService()

    try:
        if place_type != "cafe":
            raise ValueError("Only 'cafe' is currently supported by the existing geo schema.")

        results = geo_service.fetch_places_in_bounds(
            bounds=GREATER_ATHENS_BOUNDS,
            radius=radius,
            type=place_type,
            exclusion_polygons=athens_exclusion_polygons(),
            inclusion_polygons=athens_inclusion_polygons(),
        )

        for res in results:
            cafe = session.query(GeoCafe).filter(GeoCafe.place_id == res.get("place_id")).first()
            if not cafe:
                loc = res.get("geometry", {}).get("location", {})
                new_cafe = GeoCafe(
                    place_id=res.get("place_id"),
                    name=res.get("name"),
                    rating=res.get("rating"),
                    geom=f"SRID=4326;POINT({loc.get('lng')} {loc.get('lat')})"
                )
                session.add(new_cafe)
        session.commit()
        print(f"Cafes synced successfully. Retrieved {len(results)} unique Google Places results.")
    except Exception as e:
        session.rollback()
        print(f"Places fetch failed: {e}")
    finally:
        session.close()


def materialize_search_circles(
    place_type: str = "cafe",
    radius: int = 700,
    overlap_ratio: float = 0.25,
    search_label: str = "greater_athens",
):
    """
    Materializes the generated search grid into geo.search_circles so it can be
    visualized in Carto or any GIS tool.
    """
    print("Materializing Google search circles...")
    Base.metadata.create_all(bind=engine, tables=[GeoSearchCircle.__table__])

    session = SessionLocal()
    geo_service = GeoService()

    try:
        circles = geo_service.build_search_circles(
            bounds=GREATER_ATHENS_BOUNDS,
            radius=radius,
            overlap_ratio=overlap_ratio,
            exclusion_polygons=athens_exclusion_polygons(),
            inclusion_polygons=athens_inclusion_polygons(),
        )

        session.query(GeoSearchCircle).filter(
            GeoSearchCircle.search_label == search_label,
            GeoSearchCircle.place_type == place_type,
            GeoSearchCircle.radius_m == radius,
        ).delete(synchronize_session=False)

        for circle in circles:
            session.add(
                GeoSearchCircle(
                    search_label=search_label,
                    place_type=place_type,
                    radius_m=radius,
                    overlap_ratio=overlap_ratio,
                    center_lat=circle["center_lat"],
                    center_lng=circle["center_lng"],
                    center_geom=circle["center_wkt"],
                    circle_geom=circle["circle_wkt"],
                )
            )

        session.commit()
        print(f"Created {len(circles)} search circles in geo.search_circles.")
    except Exception as e:
        session.rollback()
        print(f"Search circle materialization failed: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    if "translate" in args:
        translate_geo_names()
    elif "places" in args:
        fetch_amenities_from_google()
    elif "search-circles" in args:
        materialize_search_circles()
    else:
        print("Specify pipeline to run: 'python -m src.pipeline.etl translate', 'python -m src.pipeline.etl places', or 'python -m src.pipeline.etl search-circles'")
