from sqlalchemy import Column, Integer, BigInteger, String, Float, DateTime, Boolean, Numeric, ForeignKey,Text
from sqlalchemy.dialects.postgresql import JSONB, HSTORE
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from geoalchemy2 import Geometry
from src.db.connection import Base

# ==========================================
# LISTINGS SCHEMA
# ==========================================

class RawListingIngest(Base):
    __tablename__ = "raw_listing_ingest"
    __table_args__ = {'schema': 'listings'}

    id = Column(BigInteger, primary_key=True)
    source = Column(String, nullable=False)
    source_item_id = Column(String, nullable=False)
    url = Column(String)
    scraped_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    payload = Column(JSONB, nullable=False)
    payload_sha256 = Column(String, nullable=False)
    pipeline_version = Column(String)
    is_parsed = Column(Boolean, nullable=False, default=False)
    parsed_at = Column(DateTime(timezone=True))
    parse_error = Column(String)


class Listing(Base):
    __tablename__ = "listing"
    __table_args__ = {'schema': 'listings'}

    id = Column(BigInteger, primary_key=True)
    source = Column(String, nullable=False)
    source_item_id = Column(String, nullable=False)
    url = Column(String)
    
    category = Column(String)
    subtype = Column(Integer)
    
    price = Column(Numeric)
    sq_meters = Column(Numeric)
    price_per_sqm = Column(Numeric)
    rooms = Column(Numeric)
    bathrooms = Column(Numeric)
    
    description = Column(String)
    description_llm = Column(JSONB)
    lat = Column(Float)
    lon = Column(Float)
    geom = Column(Geometry('POINT', srid=4326))
    
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    # Relationships




class Park(Base):
    __tablename__ = "parks"
    __table_args__ = {"schema": "geo"}

    park_id = Column(BigInteger, primary_key=True)
    osm_id = Column(BigInteger)
    name = Column(Text)
    name_en = Column(Text)
    leisure = Column(Text)
    geom = Column(Geometry('POLYGON', srid=4326))
    area_m2 = Column(Float)


class ListingGeoFeatures(Base):
    __tablename__ = "listing_geo_features"
    __table_args__ = {"schema": "listings"}

    listing_id = Column(
        BigInteger,
        ForeignKey("listings.listing.id", ondelete="CASCADE"),
        primary_key=True,
    )

    nearest_metro_station_m = Column(Float)
    metro_stations_within_1000m = Column(Integer)

    nearest_kindergarten_m = Column(Float)
    kindergartens_within_1000m = Column(Integer)

    nearest_school_m = Column(Float)
    schools_within_1000m = Column(Integer)

    nearest_college_m = Column(Float)
    colleges_within_2000m = Column(Integer)

    nearest_university_m = Column(Float)
    universities_within_2000m = Column(Integer)

    nearest_playground_m = Column(Float)
    playgrounds_within_1000m = Column(Integer)

    nearest_park_m = Column(Float)
    parks_within_1000m = Column(Integer)
    total_park_area_within_1000m2 = Column(Float)

    nearest_sports_facility_m = Column(Float)
    sports_facilities_within_2000m = Column(Integer)

    nearest_parking_m = Column(Float)
    parkings_within_500m = Column(Integer)
    total_parking_area_within_500m2 = Column(Float)

    dist_to_coast_m = Column(Float)

    updated_at = Column(DateTime(timezone=True), nullable=False)
    distance_to_center = Column(Float)
    by_the_sea = Column(Boolean)

    colleges_within_1000m = Column(Integer)
    universities_within_1000m = Column(Integer)


# ==========================================
# GEO SCHEMA
# ==========================================

class EducationPoint(Base):
    __tablename__ = "education_points"
    __table_args__ = {'schema': 'geo'}

    osm_id = Column(BigInteger, primary_key=True)
    name = Column(String)
    name_en = Column(String)  # Translation Target
    amenity = Column(String)
    tags = Column(HSTORE)
    geom = Column(Geometry('POINT', srid=4326))


class Sport(Base):
    __tablename__ = "sports"
    __table_args__ = {'schema': 'geo'}

    ogc_fid = Column(Integer, primary_key=True)
    name = Column(String)
    name_en = Column(String)  # Translation Target
    wkb_geometry = Column(Geometry('POINT', srid=4326))


# ==========================================
# GOOGLE PLACES CACHES (NEW GEO TABLES)
# ==========================================

class GeoCafe(Base):
    __tablename__ = "cafes"
    __table_args__ = {'schema': 'geo'}

    place_id = Column(String, primary_key=True)
    name = Column(String)
    rating = Column(Float)
    geom = Column(Geometry('POINT', srid=4326))

class GeoGym(Base):
    __tablename__ = "gyms"
    __table_args__ = {'schema': 'geo'}

    place_id = Column(String, primary_key=True)
    name = Column(String)
    rating = Column(Float)
    geom = Column(Geometry('POINT', srid=4326))


class GeoSchoolGoogle(Base):
    __tablename__ = "schools_google"
    __table_args__ = {"schema": "geo"}

    id = Column(String, primary_key=True)
    circle_id = Column(Integer, nullable=False)
    name = Column(String, nullable=False)
    name_en = Column(String, nullable=False)
    latitude = Column(Float)
    longitude = Column(Float)
    ranking = Column(Float)


class GeoSearchCircle(Base):
    __tablename__ = "search_circles"
    __table_args__ = {'schema': 'geo'}

    id = Column(Integer, primary_key=True, autoincrement=True)
    search_label = Column(String, nullable=False)
    place_type = Column(String, nullable=False)
    radius_m = Column(Integer, nullable=False)
    overlap_ratio = Column(Float, nullable=False)
    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)
    center_geom = Column(Geometry('POINT', srid=4326), nullable=False)
    circle_geom = Column(Geometry('POLYGON', srid=4326), nullable=False)
