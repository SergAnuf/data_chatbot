from src.db.connection import SessionLocal
from src.services.geo import GeoService
from src.services.translate import TranslateService
from src.db.models import EducationPoint, Sport, GeoCafe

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

def fetch_amenities_from_google():
    """ Fetches new amenities from Google Places API and saves them into corresponding geo tables. """
    print("Starting Google Places ETL...")
    session = SessionLocal()
    geo_service = GeoService()

    try:
        # Example logic for center of Athens
        results = geo_service.fetch_places("37.9838,23.7275", 5000, "cafe")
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
        print("Cafes synced successfully.")
    except Exception as e:
        session.rollback()
        print(f"Places fetch failed: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    if "translate" in args:
        translate_geo_names()
    elif "places" in args:
        fetch_amenities_from_google()
    else:
        print("Specify pipeline to run: 'python -m src.pipeline.etl translate' or 'python -m src.pipeline.etl places'")
