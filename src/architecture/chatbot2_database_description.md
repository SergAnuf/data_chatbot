# `chatbot2` Database Description

## Scope

This document describes the `chatbot2` PostgreSQL database as observed from:

- JetBrains cached datasource metadata in `.idea/dataSources/e6563b82-62b6-462f-a8c4-a3363816c1b7.xml`
- datasource configuration in `.idea/dataSources.xml` and `.idea/dataSources.local.xml`
- SQL files in this repo that create, enrich, and query the database

This is intended for ETL agents and engineers who need to:

- understand the database purpose
- know which schemas and tables matter
- map the database into ORM models
- write safe, schema-qualified SQL

## Connection Facts

- Engine: PostgreSQL 16.9
- Database: `chatbot2`
- Host: `38.180.166.251`
- Port: `5432`
- Observed user in datasource config: `effici`
- SSL: enabled in JetBrains config
- SSH tunnel: enabled in JetBrains config

Credentials are not available in the repo, so this document is based on cached catalog metadata rather than a fresh live introspection query.

## What The Database Is

`chatbot2` is a real-estate and geospatial serving database centered on Athens / Greece property listings.

The database is organized into four practical layers:

1. Raw listing ingestion from external sources such as `spitogatos`
2. Canonical normalized property records
3. Geospatial reference data for metro, parks, schools, neighborhoods, coastlines, streets, and OSM imports
4. Read-oriented enrichment views for search, analytics, and embeddings

The main business entity is one property listing in `listings.listing`.

## Schema Overview

### Application Schemas

- `listings`: canonical listing data, ingest history, images, listing-level enrichments, serving views
- `geo`: curated geographic reference layers and point/polygon datasets used for distance and area logic
- `osm`: raw OpenStreetMap imports and routing/network support tables
- `utils`: helper/reference tables

### System / Metadata Schemas

- `public`: includes PostGIS metadata tables/views such as `spatial_ref_sys`, `geometry_columns`, `geography_columns`
- `information_schema`: standard PostgreSQL metadata views
- `pg_catalog`: PostgreSQL system catalog
- `auth`: present in cached schema list, no user tables were visible in the cached model snapshot
- `memory`: present in cached schema list, no user tables were visible in the cached model snapshot

For ETL and ORM work, focus on `listings`, `geo`, `osm`, and `utils`.

## Main Data Flow

The repo SQL shows a clear ETL direction:

1. Raw JSON payloads are inserted into `listings.raw_listing_ingest`
2. Parsed values are extracted from JSON into `listings.listing`
3. Listing images are stored in `listings.listing_image`
4. Listing proximity and count enrichments are stored in `listings.listing_geo_features`
5. Read-only views in `listings` and `geo` provide normalized presentation and embedding text

The raw-to-canonical transform is implemented in [`upsert_listings_data.sql`](/home/zcemg08/DataGripProjects/ai_agency/upsert_listings_data.sql).

## Canonical ORM Surface

If you are building ORM models, these are the primary managed entities:

- `listings.raw_listing_ingest`
- `listings.listing`
- `listings.listing_image`
- `listings.listing_geo_features`

These are the primary read-only ORM models or query models:

- `listings.property_profile_v1`
- `listings.property_geo_features_v1`
- `listings.property_embedding_text_v1`
- `listings.property_embedding_text_v2`
- `geo.education_access_points_v1`

These schemas/tables are better treated as read-only reference data, not write targets:

- most tables in `geo`
- all tables in `osm`
- `utils.el_gr_dictionary`

## `listings` Schema

This is the most important schema. It holds the listing pipeline end to end.

### `listings.raw_listing_ingest`

Purpose: append-style raw scrape storage, deduplication, and parse lineage.

Grain: one row per fetched source payload version.

Columns:

- `id bigint primary key`
- `source text not null`
- `source_item_id text not null`
- `url text`
- `scraped_at timestamptz not null default now()`
- `payload jsonb not null`
- `payload_sha256 text not null`
- `pipeline_version text`
- `is_parsed boolean not null default false`
- `parsed_at timestamptz`
- `parse_error text`

Constraints and indexes:

- primary key on `id`
- unique key on `(source, source_item_id, payload_sha256)`
- btree index on `scraped_at desc`
- gin index on `payload`

ETL meaning:

- this is the source-of-truth landing table
- preserve payloads exactly as received
- use it for replay, parser debugging, dedupe, and lineage
- do not overwrite rows in place unless there is a specific operational reason

ORM guidance:

- map `payload` as JSON/JSONB
- model as immutable or append-mostly
- expect multiple rows for the same listing identity over time

### `listings.listing`

Purpose: normalized canonical property table.

Grain: one current row per external listing identity.

Columns:

- identity
  - `id bigint primary key`
  - `source text not null`
  - `source_item_id text not null`
  - `url text`
- classification
  - `category text`
  - `subtype integer`
- numeric/property facts
  - `price numeric`
  - `sq_meters numeric`
  - `price_per_sqm numeric`
  - `rooms numeric`
  - `bathrooms numeric`
  - `kitchens numeric`
  - `living_rooms numeric`
  - `levels integer`
  - `floor_level integer`
  - `year_built integer`
  - `lot_size_sqm numeric`
  - `common_expenses numeric`
- energy/heating
  - `energy_class smallint`
  - `heating_controller smallint`
  - `heating_medium smallint`
- amenity flags
  - `elevator boolean`
  - `ac boolean`
  - `fireplace boolean`
  - `storage boolean`
  - `garden boolean`
  - `garage boolean`
  - `pool boolean`
  - `furnished text`
  - `requires_renovation boolean`
  - `new_development boolean`
- sea/coast
  - `distance_sea_m integer`
  - `by_the_sea boolean`
  - `dist_to_coast_m integer`
- text/location
  - `description text`
  - `geo_l2_name text`
  - `geo_l4_name text`
  - `lat double precision`
  - `lon double precision`
  - `geom geometry(Point,4326)`
- dates/lineage
  - `first_publish_date date`
  - `modified_date date`
  - `availability_date date`
  - `raw_ingest_id bigint`
  - `created_at timestamptz not null default now()`
  - `updated_at timestamptz not null default now()`

Constraints and indexes:

- primary key on `id`
- unique key on `(source, source_item_id)`
- foreign key `raw_ingest_id -> listings.raw_listing_ingest(id)`
- btree indexes on `price`, `sq_meters`, `price_per_sqm`, `rooms`, `energy_class`, `distance_sea_m`, `dist_to_coast_m`
- GiST indexes on `geom`
- btree index on `modified_date desc`

ETL meaning:

- this is the canonical property table for serving and analytics
- every loader should schema-qualify it as `listings.listing`
- `source + source_item_id` is the natural business key
- `raw_ingest_id` links the canonical row back to the payload used to produce it

ORM guidance:

- make `(source, source_item_id)` a unique constraint in the ORM model
- use `Numeric/Decimal` for price and size fields, not float
- use a spatial column type for `geom`
- keep `lat/lon` and `geom` synchronized in ETL
- treat `furnished` as source text, not a strict boolean enum

### `listings.listing_image`

Purpose: listing media URLs.

Grain: one row per listing image position.

Columns:

- `id bigint primary key`
- `listing_id bigint not null`
- `position integer not null`
- `url text not null`

Constraints and indexes:

- foreign key `listing_id -> listings.listing(id)` with `on delete cascade`
- unique key on `(listing_id, position)`

ETL meaning:

- replace or upsert per listing and image position
- image order is meaningful

ORM guidance:

- model as one-to-many from `listing`
- cascade deletes from listing

### `listings.listing_geo_features`

Purpose: precomputed listing-centric proximity and amenity-density features.

Grain: one row per listing.

Columns:

- `listing_id bigint primary key`
- nearest distances
  - `nearest_school_m`
  - `nearest_supermarket_m`
  - `nearest_pharmacy_m`
  - `nearest_hospital_m`
  - `nearest_bus_stop_m`
  - `nearest_restaurant_m`
  - `nearest_cafe_m`
  - `nearest_playground_m`
  - `nearest_fitness_centre_m`
- counts in fixed radii
  - `schools_within_1000m`
  - `supermarkets_within_1000m`
  - `pharmacies_within_1000m`
  - `restaurants_within_500m`
  - `cafes_within_500m`
  - `bus_stops_within_500m`
  - `playgrounds_within_1000m`
- `updated_at timestamptz not null default now()`

Constraints:

- primary key on `listing_id`
- foreign key `listing_id -> listings.listing(id)` with `on delete cascade`

ETL meaning:

- this is a derived feature table, not a source table
- recompute after listing geo updates or POI dataset refreshes

ORM guidance:

- model as one-to-one with `listing`
- useful for search ranking and recommendation features

### `listings` Read-Only Views

#### `listings.property_profile_v1`

Purpose: normalized, presentation-ready listing profile.

It derives:

- cleaned category/location/text fields
- normalized boolean amenities
- size/room/age band labels
- condition labels
- `coast_distance_m`
- `amenity_tags text[]`

Use it for:

- serving APIs
- prompt context
- feature generation
- filtering without duplicating normalization logic

#### `listings.property_geo_features_v1`

Purpose: runtime spatial enrichment view built from nearest objects in `geo`.

It returns listing `id` with derived distances such as:

- `dist_to_metro_m`
- `dist_to_park_m`
- `dist_to_school_m`
- `dist_to_kindergarten_m`
- `dist_to_college_m`
- `dist_to_university_m`

Use it for:

- analytics
- search ranking
- QA validation of persisted enrichment tables

#### `listings.property_embedding_text_v1` / `v2`

Purpose: embedding-ready listing text.

`v2` clearly composes a short natural-language profile from:

- property type
- area
- rooms and bathrooms
- floor and year
- condition
- amenity tags
- location
- coast distance

Use it for:

- vector embedding generation
- semantic search
- retrieval-augmented prompt context

ORM guidance for views:

- map as read-only models
- no writes, deletes, or migrations against these objects

## `geo` Schema

This schema holds curated geographic datasets used for point-in-polygon logic, nearest-neighbor lookups, and map/reference enrichment.

### Core Reference Tables

#### `geo.metro_stations`

Purpose: curated Athens metro station points.

Important columns:

- `id bigint primary key`
- `source_id bigint unique`
- `name_gr text`
- `name_en text`
- `category text`
- `railway text`
- `public_transport text`
- `station_tag text`
- `subway_tag text`
- `geom geometry`

Use it for nearest transit features and map labeling.

#### `geo.parks`

Purpose: park polygons or geometries for nearest green-space features.

Important columns:

- `osm_id bigint`
- `name text`
- `leisure text`
- `geom geometry`
- `area_m2 double precision`

#### `geo.education_points`

Purpose: school and education POI points.

Important columns:

- `osm_id bigint`
- `name text`
- `amenity text`
- `tags hstore`
- `geom geometry`

#### `geo.education_polygons`

Purpose: school and education POI polygons.

Important columns:

- `osm_id bigint`
- `name text`
- `amenity text`
- `tags hstore`
- `geom_polygon geometry`
- `geom_point geometry`

#### `geo.neighbourhoods`

Purpose: named neighborhood polygons.

Important columns:

- `ogc_fid integer/bigint-style identifier`
- `name_gr text`
- `name_en text`
- `neighbourhood_group text`
- `geom geometry`

#### `geo.athens_neighborhood_points`

Purpose: neighborhood point reference layer.

Important columns:

- `osm_id bigint`
- `name text`
- `place text`
- `display_name_en text`
- `geom geometry`

#### `geo.streets`

Purpose: normalized street geometry aggregation.

Important columns:

- `id bigint primary key`
- `name text`
- `name_norm text`
- `segment_count bigint`
- `highway_types text[]`
- `length_m double precision`
- `geom geometry`

Use it for address matching, street proximity, and routing support.

### Additional Reference Tables

Other visible `geo` tables in cached metadata:

- `coastlines_athens`
- `coastlines_raw`
- `constantinopol`
- `greece-prefectures`
- `greek_coast`
- `parking`
- `parking_optimized`
- `playgrounds`
- `sports`
- `streets_athens_raw`

These are mostly imported spatial datasets or intermediate cleaned variants. Treat them as read-only reference layers unless a specific ETL task says otherwise.

### `geo.education_access_points_v1`

Purpose: de-duplicated education access points built from both polygons and points.

Logic:

- takes polygon records from `education_polygons`
- converts polygon surfaces to points
- takes point records from `education_points`
- removes point duplicates that match polygon names or intersect polygon geometry
- restricts to `kindergarten`, `school`, `college`, `university`

Use it as the canonical education POI source for nearest-distance calculations.

ORM guidance for `geo`:

- most tables are read-only
- support PostGIS geometry
- support `hstore` for `education_*` tables
- do not assume all geometry columns are points

## `osm` Schema

This schema contains raw OpenStreetMap imports.

Visible tables:

- `osm.osm_gr_line`
- `osm.osm_gr_nodes`
- `osm.osm_gr_point`
- `osm.osm_gr_polygon`
- `osm.osm_gr_rels`
- `osm.osm_gr_roads`
- `osm.osm_gr_ways`

Characteristics:

- very wide tables
- raw OSM tag columns
- some column names contain `:` characters such as `addr:housenumber`
- geometry stored in `way` columns in import tables
- suitable for raw spatial extraction, not ideal as direct application ORM models

Practical guidance:

- avoid full ORM mapping for these tables unless absolutely necessary
- prefer SQL views that project only the required fields into stable column names
- use them as raw source layers for derived `geo` objects or analytics

## `utils` Schema

Visible table:

- `utils.el_gr_dictionary`

The repo metadata does not provide enough business context to define its exact semantics, but the name suggests a Greek-language dictionary/reference mapping table. Treat it as a utility reference table.

## Extensions And Type Considerations

The database clearly uses:

- PostGIS
- `hstore`
- `unaccent`
- `jsonb`

An ETL agent or ORM stack must support:

- schema-qualified tables
- `geometry` columns
- `jsonb`
- `hstore`
- arrays such as `text[]`

## ORM Modeling Recommendations

### Recommended Managed Models

Create first-class ORM models for:

- `listings.raw_listing_ingest`
- `listings.listing`
- `listings.listing_image`
- `listings.listing_geo_features`

### Recommended Read-Only Models

Map as unmanaged/read-only:

- `listings.property_profile_v1`
- `listings.property_geo_features_v1`
- `listings.property_embedding_text_v1`
- `listings.property_embedding_text_v2`
- `geo.education_access_points_v1`
- selected `geo` reference tables such as `metro_stations`, `parks`, `neighbourhoods`

### Avoid Direct ORM For

- the wide raw `osm.*` import tables
- system schemas
- PostGIS metadata tables in `public`

### Relationship Map

- `listings.raw_listing_ingest 1 -> many canonical parse attempts logically`
- `listings.listing many -> 1 listings.raw_listing_ingest` via `raw_ingest_id`
- `listings.listing 1 -> many listings.listing_image`
- `listings.listing 1 -> 1 listings.listing_geo_features`

### Naming And Schema Rules

- always schema-qualify table names
- do not rely on `search_path`
- use `listings.listing`, not bare `listing`
- use `geo.metro_stations`, not bare `metro_stations`

### Data Type Rules

- use decimal/numeric types for money and area values
- use integer/smallint exactly where defined
- preserve booleans as nullable booleans
- preserve source text fields even when normalization seems possible
- use a spatial ORM plugin or native geometry support for PostGIS

## ETL Recommendations

### Canonical Write Pattern

1. Insert raw source payloads into `listings.raw_listing_ingest`
2. Parse and upsert current-state records into `listings.listing`
3. Refresh `listings.listing_image`
4. Refresh listing-level enrichment tables such as `listings.listing_geo_features`
5. Read through views for serving and embedding generation

### Business Keys

- raw dedupe key: `(source, source_item_id, payload_sha256)`
- canonical listing key: `(source, source_item_id)`
- image key: `(listing_id, position)`

### Spatial Rules

- create `geom` from `lon/lat` using SRID 4326
- prefer `geom::geography` when calculating meters
- keep GiST indexes on geometry columns used for nearest-neighbor and containment queries

### Safety Rules

- do not write directly into serving views
- do not mutate `geo` reference layers unless the task is explicitly a data refresh
- prefer additive or idempotent upsert logic
- keep raw payloads intact for reproducibility

## Practical Summary For An ETL Coding Agent

If an agent needs the shortest correct mental model:

- `chatbot2` is a Postgres + PostGIS real-estate database
- `listings.raw_listing_ingest` is the landing table for source JSON payloads
- `listings.listing` is the canonical one-row-per-listing table
- `listings.listing_image` stores ordered image URLs
- `listings.listing_geo_features` stores persisted proximity/count features
- `listings.property_*` views are read-only serving/enrichment layers
- `geo.*` is curated reference geography and POI data
- `osm.*` is raw OSM import data and should usually be hidden behind views or SQL
- schema qualification and PostGIS-aware SQL are mandatory

## Source Files

- [`create_raw_table.sql`](/home/zcemg08/DataGripProjects/ai_agency/create_raw_table.sql)
- [`create_listings_table.sql`](/home/zcemg08/DataGripProjects/ai_agency/create_listings_table.sql)
- [`upsert_listings_data.sql`](/home/zcemg08/DataGripProjects/ai_agency/upsert_listings_data.sql)
- [`listings_features.sql`](/home/zcemg08/DataGripProjects/ai_agency/listings_features.sql)
- [`properties_geo_features.sql`](/home/zcemg08/DataGripProjects/ai_agency/properties_geo_features.sql)
- [`embeding_text_view.sql`](/home/zcemg08/DataGripProjects/ai_agency/embeding_text_view.sql)
- [`unified_education.sql`](/home/zcemg08/DataGripProjects/ai_agency/unified_education.sql)
- [`.idea/dataSources.xml`](/home/zcemg08/DataGripProjects/ai_agency/.idea/dataSources.xml)
- [`.idea/dataSources.local.xml`](/home/zcemg08/DataGripProjects/ai_agency/.idea/dataSources.local.xml)
- [`.idea/dataSources/e6563b82-62b6-462f-a8c4-a3363816c1b7.xml`](/home/zcemg08/DataGripProjects/ai_agency/.idea/dataSources/e6563b82-62b6-462f-a8c4-a3363816c1b7.xml)
