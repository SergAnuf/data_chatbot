# AI Context Rules: Chatbot2 Database Agent Pipeline

## Mandatory Initial Context Reading
Any AI coding assistant opening this repository **MUST** prioritize understanding the architectural constraints mapping out the `chatbot2` database before generating any Python database code.
Read these files first:
1. `DESIGN_SPEC.md`
2. `tech_task.md`
3. `src/architecture/database_intent.md`
4. `src/architecture/chatbot2_database_description.md`
5. `src/architecture/capability_search_listings.md`

Default implementation mode:
- work capability-by-capability
- start with `search_listings`
- audit the existing schema before adding columns or tables
- make the smallest schema/model changes that unlock the active capability

## 1. Scope & Rules of Engagement
- **Role:** This repository acts as specialized ETL/Processing architecture bridging external APIs (Google Translate, Google Places API) and a robust canonical database (`chatbot2`).
- **NO RAW SQL:** You must never generate dynamic raw SQL logic. You must construct queries using SQLAlchemy models.
- **ORM Restrictions:** You cannot push updates that modify `schema` parameters willy-nilly. `listings` vs `geo` separation must be actively maintained.
- **PostGIS Warning:** Do not build geometric coordinates as floats or JSON dicts when writing arrays. Always use `geoalchemy2.elements.WKTElement` or pure string representations formatted as `SRID=4326;POINT(lng lat)` to hit `geom geometry(Point,4326)` columns safely.

## 2. The Multi-Schema Architecture Details
- **`listings` Schema**: Contains the canonical truth for all property interactions. 
  - `listings.listing` (Canonical properties)
  - `listings.listing_image` (Property media links)
  - `listings.listing_geo_features` (Aggregated numerical features built from `geo` schema references)
- **`geo` Schema**: Contains reference shapes, access points natively ingested from OpenStreetMap or APIs.
  - Known instances you may mutate: `education_points`, `sports`, `cafes`, `gyms`.
  - Translations (e.g. `name` -> `name_en`) belong inside these tables unless otherwise specified.
- **`osm` Schema**: Exists but acts as purely unmanaged raw layers. We do not ORM map this.

## 3. Current ETL Capabilities
We maintain two dedicated ETL flows via `src.pipeline.etl`:
1. `translate`: Translates internal `name` elements within `geo` schema models into English `name_en` fields using `google.cloud.translate_v2`.
2. `places`: Ingests real-time API queries via `googlemaps.Client` to push amenities (like cafes) locally into tables managed under `geo`.
