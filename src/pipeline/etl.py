import argparse
import json
from sqlalchemy import MetaData, Table, select
from src.db.connection import SessionLocal
from src.db.connection import engine
from src.services.geo import GeoService
from src.services.translate import TranslateService
from src.db.models import Base, EducationPoint, Sport, GeoCafe, GeoSchoolGoogle, GeoSearchCircle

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


def parse_schema_table(table_name: str) -> tuple[str | None, str]:
    if "." not in table_name:
        return None, table_name
    schema, name = table_name.split(".", 1)
    return schema, name


def reflect_table(table_name: str) -> Table:
    schema, name = parse_schema_table(table_name)
    metadata = MetaData()
    return Table(name, metadata, schema=schema, autoload_with=engine)


def load_search_circles(
    session,
    all_circles: bool = False,
    circle_ids: list[int] | None = None,
    search_label: str | None = None,
) -> list[GeoSearchCircle]:
    query = session.query(GeoSearchCircle)
    if circle_ids:
        query = query.filter(GeoSearchCircle.id.in_(circle_ids))
    elif not all_circles:
        raise ValueError("Either all_circles must be True or circle_ids must be provided.")
    if search_label:
        query = query.filter(GeoSearchCircle.search_label == search_label)
    return query.order_by(GeoSearchCircle.id.asc()).all()


def extract_mapped_value(source_key: str, result: dict, circle: GeoSearchCircle):
    if source_key == "__circle_id__":
        return circle.id
    if source_key.startswith("circle."):
        return getattr(circle, source_key.split(".", 1)[1])

    current = result
    path = source_key.removeprefix("result.")
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
        if current is None:
            return None
    return current


def map_place_result_to_row(
    result: dict,
    circle: GeoSearchCircle,
    field_map: dict[str, str],
) -> dict:
    row = {}
    for source_key, target_column in field_map.items():
        row[target_column] = extract_mapped_value(source_key, result, circle)
    return row


def add_default_field_mappings(field_map: dict[str, str], table: Table) -> dict[str, str]:
    """
    Auto-map common Google Places fields when the destination table supports
    them and the caller did not already provide an explicit mapping.
    """
    resolved_field_map = dict(field_map)
    target_columns = {column.name for column in table.columns}
    mapped_targets = set(resolved_field_map.values())

    if "name" in target_columns and "name" not in mapped_targets:
        resolved_field_map["name"] = "name"

    return resolved_field_map


def sync_google_places_to_table(
    session,
    geo_service: GeoService,
    place_type: str,
    field_map: dict[str, str],
    target_table_name: str | None = None,
    *,
    all_circles: bool = False,
    circle_ids: list[int] | None = None,
    search_label: str | None = None,
    max_pages: int = 3,
    target_table: Table | None = None,
    circles: list[GeoSearchCircle] | None = None,
) -> dict[str, int]:
    """
    Generic Google Places sync driven by persisted geo.search_circles rows.

    `field_map` maps Google result paths or special keys to database columns.
    Supported special keys:
    - `__circle_id__`
    - `circle.<attribute>`
    - `result.<nested.path>` or just `<nested.path>`
    """
    if not field_map:
        raise ValueError("field_map is required.")

    table = target_table if target_table is not None else reflect_table(target_table_name or "")
    field_map = add_default_field_mappings(field_map, table)

    primary_keys = list(table.primary_key.columns)
    if len(primary_keys) != 1:
        raise ValueError("Target table must have exactly one primary key column.")

    primary_key_column = primary_keys[0]
    if primary_key_column.name not in field_map.values():
        raise ValueError(
            f"field_map must populate the target primary key column '{primary_key_column.name}'."
        )

    circles = circles if circles is not None else load_search_circles(
        session=session,
        all_circles=all_circles,
        circle_ids=circle_ids,
        search_label=search_label,
    )

    if not circles:
        raise ValueError("No geo.search_circles rows matched the requested selection.")

    known_place_ids = set()
    inserted_total = 0
    skipped_total = 0
    results_seen = 0

    for index, circle in enumerate(circles, start=1):
        print(
            "Processing circle "
            f"{index}/{len(circles)} "
            f"id={circle.id} center=({circle.center_lat}, {circle.center_lng}) "
            f"radius={circle.radius_m}m type={place_type}...",
            flush=True,
        )
        results = geo_service.fetch_places_for_circle(
            center_lat=circle.center_lat,
            center_lng=circle.center_lng,
            radius=circle.radius_m,
            type=place_type,
            max_pages=max_pages,
        )
        results_seen += len(results)
        print(
            f"Retrieved {len(results)} unique results for circle id={circle.id}.",
            flush=True,
        )

        for result in results:
            row = map_place_result_to_row(result=result, circle=circle, field_map=field_map)
            primary_key_value = row.get(primary_key_column.name)
            if primary_key_value is None or primary_key_value in known_place_ids:
                skipped_total += 1
                continue

            existing = session.execute(
                select(primary_key_column).where(primary_key_column == primary_key_value)
            ).scalar_one_or_none()
            if existing is not None:
                known_place_ids.add(primary_key_value)
                skipped_total += 1
                continue

            session.execute(table.insert().values(**row))
            known_place_ids.add(primary_key_value)
            inserted_total += 1

    return {
        "circles_processed": len(circles),
        "results_seen": results_seen,
        "inserted": inserted_total,
        "skipped": skipped_total,
    }

def fetch_amenities_from_google(
    place_type: str = "cafe",
    radius: int = 1500,
    overlap_ratio: float = 0.25,
    max_pages: int = 3,
    search_label: str | None = None,
):
    """ Fetches new amenities from Google Places API and saves them into corresponding geo tables. """
    print("Starting Google Places ETL...")
    session = SessionLocal()
    geo_service = GeoService()

    try:
        if place_type == "school":
            summary = sync_google_places_to_table(
                session=session,
                geo_service=geo_service,
                place_type="school",
                target_table_name="geo.schools_google",
                field_map={
                    "place_id": "id",
                    "__circle_id__": "circle_id",
                    "geometry.location.lat": "latitude",
                    "geometry.location.lng": "longitude",
                    "rating": "ranking",
                },
                all_circles=True,
                max_pages=max_pages,
                search_label=search_label,
            )
            session.commit()
            print(
                "Schools synced successfully. "
                f"Processed {summary['circles_processed']} circles, "
                f"saw {summary['results_seen']} results, "
                f"inserted {summary['inserted']} new schools, "
                f"skipped {summary['skipped']} existing_or_duplicate results."
            )
            return

        if place_type != "cafe":
            raise ValueError("Only 'cafe' and 'school' are supported by the current ETL.")

        results = geo_service.fetch_places_in_bounds(
            bounds=GREATER_ATHENS_BOUNDS,
            radius=radius,
            type=place_type,
            overlap_ratio=overlap_ratio,
            max_pages=max_pages,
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


def sync_schools_google_for_circle(
    session,
    results: list[dict],
    circle_id: int,
    target_table: Table | None = None,
) -> tuple[int, int]:
    """
    Inserts schools into geo.schools_google using the Google place_id as the row
    id. Existing rows are left untouched so the first discovered circle_id wins.
    """
    inserted = 0
    skipped = 0
    seen_place_ids = set()

    for result in results:
        place_id = result.get("place_id")
        if not place_id or place_id in seen_place_ids:
            skipped += 1
            continue

        seen_place_ids.add(place_id)
        existing_school = (
            session.execute(
                select(target_table.c.id).where(target_table.c.id == place_id)
            ).scalar_one_or_none()
            if target_table is not None
            else session.get(GeoSchoolGoogle, place_id)
        )
        if existing_school:
            skipped += 1
            continue

        location = result.get("geometry", {}).get("location", {})
        school_values = {
            "id": place_id,
            "circle_id": circle_id,
            "latitude": location.get("lat"),
            "longitude": location.get("lng"),
            "ranking": result.get("rating"),
            "name": result.get("name"),
        }
        if target_table is not None:
            insertable_values = {
                key: value
                for key, value in school_values.items()
                if key in target_table.c
            }
            session.execute(target_table.insert().values(**insertable_values))
        else:
            school_values.pop("name")
            session.add(GeoSchoolGoogle(**school_values))
        inserted += 1

    return inserted, skipped


def sync_schools_google(
    session,
    geo_service: GeoService,
    max_pages: int = 3,
    search_label: str | None = None,
    circles: list[GeoSearchCircle] | None = None,
    target_table: Table | None = None,
) -> dict[str, int]:
    return sync_google_places_to_table(
        session=session,
        geo_service=geo_service,
        place_type="school",
        target_table_name="geo.schools_google",
        field_map={
            "place_id": "id",
            "__circle_id__": "circle_id",
            "geometry.location.lat": "latitude",
            "geometry.location.lng": "longitude",
            "rating": "ranking",
        },
        all_circles=True,
        max_pages=max_pages,
        search_label=search_label,
        circles=circles,
        target_table=target_table,
    )


def test_google_places_single_circle(
    place_type: str = "school",
    radius: int = 700,
    overlap_ratio: float = 0.25,
    circle_index: int = 1,
    max_pages: int = 3,
    sample_size: int = 10,
    search_label: str | None = None,
):
    """
    Runs one Google Places nearby search using a single generated ETL search
    circle, prints the results, and for school searches syncs new rows into
    geo.schools_google.
    """
    print("Testing Google Places on one ETL search circle...")
    geo_service = GeoService()

    session = SessionLocal()
    try:
        if place_type == "school":
            circles = load_search_circles(
                session=session,
                all_circles=True,
                search_label=search_label,
            )
        else:
            circles = geo_service.build_search_circles(
                bounds=GREATER_ATHENS_BOUNDS,
                radius=radius,
                overlap_ratio=overlap_ratio,
                exclusion_polygons=athens_exclusion_polygons(),
                inclusion_polygons=athens_inclusion_polygons(),
            )

        if not circles:
            raise ValueError(f"No search circles found for place_type='{place_type}'.")

        if circle_index < 1 or circle_index > len(circles):
            raise ValueError(f"circle_index must be between 1 and {len(circles)}.")

        circle = circles[circle_index - 1]
        center_lat = circle.center_lat if place_type == "school" else circle["center_lat"]
        center_lng = circle.center_lng if place_type == "school" else circle["center_lng"]
        circle_radius = circle.radius_m if place_type == "school" else radius
        circle_id = circle.id if place_type == "school" else circle["grid_id"]

        results = geo_service.fetch_places_for_circle(
            center_lat=center_lat,
            center_lng=center_lng,
            radius=circle_radius,
            type=place_type,
            max_pages=max_pages,
        )

        print(
            "Circle "
            f"{circle_index}/{len(circles)} id={circle_id} "
            f"center=({center_lat}, {center_lng}) "
            f"radius={circle_radius}m type={place_type}"
        )
        print(f"Retrieved {len(results)} unique Google Places results.")

        if place_type == "school":
            school_table = reflect_table("geo.schools_google")
            inserted, skipped = sync_schools_google_for_circle(
                session=session,
                results=results,
                circle_id=circle_id,
                target_table=school_table,
            )
            session.commit()
            print(
                "Synced geo.schools_google "
                f"(inserted={inserted}, skipped_existing_or_duplicate={skipped})."
            )
        for idx, result in enumerate(results[:sample_size], start=1):
            location = result.get("geometry", {}).get("location", {})
            print(
                f"{idx}. {result.get('name', '<unnamed>')} "
                f"(place_id={result.get('place_id')}, "
                f"rating={result.get('rating')}, "
                f"lat={location.get('lat')}, lng={location.get('lng')})"
            )

        return results
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run ETL utilities for translation and Google Places.")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("translate", help="Translate geo names into English.")

    places_parser = subparsers.add_parser("places", help="Fetch Google Places amenities into the database.")
    places_parser.add_argument("--place-type", default="cafe")
    places_parser.add_argument("--radius", type=int, default=1500)
    places_parser.add_argument("--overlap-ratio", type=float, default=0.25)
    places_parser.add_argument("--max-pages", type=int, default=3)
    places_parser.add_argument("--search-label")

    sync_parser = subparsers.add_parser(
        "sync-places",
        help="Sync any Google Places type into any reflected database table using persisted search circles.",
    )
    sync_parser.add_argument("--place-type", required=True)
    sync_parser.add_argument("--target-table", required=True)
    sync_parser.add_argument("--field-map", required=True, help="JSON object mapping source keys to target columns.")
    sync_parser.add_argument("--all-circles", action="store_true")
    sync_parser.add_argument("--circle-ids", nargs="+", type=int)
    sync_parser.add_argument("--search-label")
    sync_parser.add_argument("--max-pages", type=int, default=3)

    circles_parser = subparsers.add_parser("search-circles", help="Materialize generated Google search circles.")
    circles_parser.add_argument("--place-type", default="cafe")
    circles_parser.add_argument("--radius", type=int, default=700)
    circles_parser.add_argument("--overlap-ratio", type=float, default=0.25)
    circles_parser.add_argument("--search-label", default="greater_athens")

    test_circle_parser = subparsers.add_parser(
        "test-circle",
        help="Run one Google Places nearby search using a single generated ETL circle and sync school rows.",
    )
    test_circle_parser.add_argument("--place-type", default="school")
    test_circle_parser.add_argument("--radius", type=int, default=700)
    test_circle_parser.add_argument("--overlap-ratio", type=float, default=0.25)
    test_circle_parser.add_argument("--circle-index", type=int, default=1)
    test_circle_parser.add_argument("--max-pages", type=int, default=3)
    test_circle_parser.add_argument("--sample-size", type=int, default=10)
    test_circle_parser.add_argument("--search-label")

    return parser

if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "translate":
        translate_geo_names()
    elif args.command == "places":
        fetch_amenities_from_google(
            place_type=args.place_type,
            radius=args.radius,
            overlap_ratio=args.overlap_ratio,
            max_pages=args.max_pages,
            search_label=args.search_label,
        )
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
            search_label=args.search_label,
        )
    elif args.command == "sync-places":
        session = SessionLocal()
        try:
            summary = sync_google_places_to_table(
                session=session,
                geo_service=GeoService(),
                place_type=args.place_type,
                target_table_name=args.target_table,
                field_map=json.loads(args.field_map),
                all_circles=args.all_circles,
                circle_ids=args.circle_ids,
                search_label=args.search_label,
                max_pages=args.max_pages,
            )
            session.commit()
            print(
                "Google Places sync completed. "
                f"Processed {summary['circles_processed']} circles, "
                f"saw {summary['results_seen']} results, "
                f"inserted {summary['inserted']} rows, "
                f"skipped {summary['skipped']} existing_or_duplicate results."
            )
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
    else:
        parser.print_help()
