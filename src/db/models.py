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
    geo_features = relationship("ListingGeoFeatures", back_populates="listing", uselist=False)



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
    __table_args__ = {'schema': 'listings'}

    listing_id = Column(BigInteger, ForeignKey('listings.listing.id', ondelete='CASCADE'), primary_key=True)
    
    nearest_school_m = Column(Float)
    nearest_supermarket_m = Column(Float)
    nearest_cafe_m = Column(Float)
    # ... extensible ...

    updated_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    listing = relationship("Listing", back_populates="geo_features")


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
