from src.db.connection import SessionLocal
from src.db.connection import engine
from src.services.geo import GeoService
from src.services.translate import TranslateService
from src.db.models import Base, EducationPoint, Sport, GeoCafe, GeoSearchCircle
import argparse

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
GREATER_ATHENS_SOUTH_CENTRAL_VERTICAL_INCLUSION = [
    (37.84, 23.74091),
    (37.93, 23.74091),
    (37.93, 23.75891),
    (37.84, 23.75891),
]
GREATER_ATHENS_SOUTH_CENTRAL_VERTICAL_INCLUSION_EAST = [
    (37.84, 23.75288),
    (37.93, 23.75288),
    (37.93, 23.77088),
    (37.84, 23.77088),
]
GREATER_ATHENS_SOUTH_CENTRAL_VERTICAL_INCLUSION_NORTH = [
    (37.89658, 23.74091),
    (37.98658, 23.74091),
    (37.98658, 23.75891),
    (37.89658, 23.75891),
]
GREATER_ATHENS_SOUTH_CENTRAL_VERTICAL_INCLUSION_NORTH_EAST = [
    (37.89658, 23.75288),
    (37.98658, 23.75288),
    (37.98658, 23.77088),
    (37.89658, 23.77088),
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
    return [
        GREATER_ATHENS_SOUTH_CENTRAL_INCLUSION,
        GREATER_ATHENS_SOUTH_CENTRAL_VERTICAL_INCLUSION,
        GREATER_ATHENS_SOUTH_CENTRAL_VERTICAL_INCLUSION_EAST,
        GREATER_ATHENS_SOUTH_CENTRAL_VERTICAL_INCLUSION_NORTH,
        GREATER_ATHENS_SOUTH_CENTRAL_VERTICAL_INCLUSION_NORTH_EAST,
    ]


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


def test_google_places_single_circle(
    place_type: str = "school",
    radius: int = 700,
    overlap_ratio: float = 0.25,
    circle_index: int = 1,
    max_pages: int = 3,
    sample_size: int = 10,
):
    """
    Runs one Google Places nearby search using a single generated ETL search
    circle and prints the results without writing to the database.
    """
    print("Testing Google Places on one ETL search circle...")
    geo_service = GeoService()

    circles = geo_service.build_search_circles(
        bounds=GREATER_ATHENS_BOUNDS,
        radius=radius,
        overlap_ratio=overlap_ratio,
        exclusion_polygons=athens_exclusion_polygons(),
        inclusion_polygons=athens_inclusion_polygons(),
    )

    if not circles:
        raise ValueError("No search circles were generated for the configured bounds.")

    if circle_index < 1 or circle_index > len(circles):
        raise ValueError(f"circle_index must be between 1 and {len(circles)}.")

    circle = circles[circle_index - 1]
    results = geo_service.fetch_places_for_circle(
        center_lat=circle["center_lat"],
        center_lng=circle["center_lng"],
        radius=radius,
        type=place_type,
        max_pages=max_pages,
    )

    print(
        "Circle "
        f"{circle_index}/{len(circles)} center=({circle['center_lat']}, {circle['center_lng']}) "
        f"radius={radius}m type={place_type}"
    )
    print(f"Retrieved {len(results)} unique Google Places results.")

    for idx, result in enumerate(results[:sample_size], start=1):
        location = result.get("geometry", {}).get("location", {})
        print(
            f"{idx}. {result.get('name', '<unnamed>')} "
            f"(place_id={result.get('place_id')}, "
            f"rating={result.get('rating')}, "
            f"lat={location.get('lat')}, lng={location.get('lng')})"
        )

    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run ETL utilities for translation and Google Places.")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("translate", help="Translate geo names into English.")

    places_parser = subparsers.add_parser("places", help="Fetch Google Places amenities into the database.")
    places_parser.add_argument("--place-type", default="cafe")
    places_parser.add_argument("--radius", type=int, default=1500)

    circles_parser = subparsers.add_parser("search-circles", help="Materialize generated Google search circles.")
    circles_parser.add_argument("--place-type", default="cafe")
    circles_parser.add_argument("--radius", type=int, default=700)
    circles_parser.add_argument("--overlap-ratio", type=float, default=0.25)
    circles_parser.add_argument("--search-label", default="greater_athens")

    test_circle_parser = subparsers.add_parser(
        "test-circle",
        help="Run one Google Places nearby search using a single generated ETL circle.",
    )
    test_circle_parser.add_argument("--place-type", default="school")
    test_circle_parser.add_argument("--radius", type=int, default=700)
    test_circle_parser.add_argument("--overlap-ratio", type=float, default=0.25)
    test_circle_parser.add_argument("--circle-index", type=int, default=1)
    test_circle_parser.add_argument("--max-pages", type=int, default=3)
    test_circle_parser.add_argument("--sample-size", type=int, default=10)

    return parser

if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "translate":
        translate_geo_names()
    elif args.command == "places":
        fetch_amenities_from_google(place_type=args.place_type, radius=args.radius)
    elif args.command == "search-circles":
        materialize_search_circles(
            place_type=args.place_type,
            radius=args.radius,
            overlap_ratio=args.overlap_ratio,
            search_label=args.search_label,
        )
    elif args.command == "test-circle":
        test_google_places_single_circle(
            place_type=args.place_type,
            radius=args.radius,
            overlap_ratio=args.overlap_ratio,
            circle_index=args.circle_index,
            max_pages=args.max_pages,
            sample_size=args.sample_size,
        )
    else:
        parser.print_help()
