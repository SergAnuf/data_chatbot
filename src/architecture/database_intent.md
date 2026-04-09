# TrueNest DB Agent Requirements

## 1. Purpose

The DB Agent is a **specialized execution layer** responsible for answering
**database-backed real estate questions** using PostgreSQL + PostGIS.

It is **NOT** a general reasoning agent and must not perform arbitrary SQL execution.

The DB Agent:
- exposes a set of **bounded capabilities (MCP tools)**
- translates structured inputs into **safe SQL / PostGIS queries**
- returns **structured, validated outputs**

It is called by a **Supervisor/Orchestrator agent**, which:
- interprets user intent
- decomposes complex requests
- chains multiple tool calls if needed

---

## 2. Architecture Role

### Supervisor (outside this module)
Responsible for:
- understanding user requests
- deciding which tools to call
- chaining multiple tools
- combining results into final answer

### DB Agent (this module)
Responsible for:
- executing **one well-defined task per call**
- querying database safely
- using approved tables and joins
- returning structured outputs

### Database Layer
- PostgreSQL + PostGIS
- schemas:
  - `listings`
  - `geo`
  - `osm`

---

## 3. Core Design Principles

1. ❌ NO raw SQL execution exposed to agent
2. ✅ Only **predefined tool interfaces**
3. ✅ Strict input/output schemas (Pydantic)
4. ✅ Centralized SQL generation
5. ✅ Read-only database access
6. ✅ All queries must have:
   - LIMIT
   - timeout
   - bounded joins
7. ✅ Geospatial logic must be handled via controlled functions

---

## 4. Supported Question Taxonomy

| Question family         | MCP Tool                     | Description |
|-----------------------|----------------------------|------------|
| Listing search         | `search_listings`           | Filter-based property search |
| Spatial search         | `search_listings_by_area`   | Search within area / radius |
| Listing details        | `get_listing_details`       | Full property data |
| Nearby amenities       | `get_nearest_pois`          | Nearest POIs (metro, schools, etc.) |
| Location interpretation| `get_location_profile`      | Scored location quality |
| Area analytics         | `get_area_market_snapshot`  | Market statistics |
| Area comparison        | `compare_areas`             | Compare neighborhoods |
| Listing comparison     | `compare_listings`          | Compare properties |
| Similar listings       | `find_similar_listings`     | Recommendations |
| Valuation              | `estimate_listing_value`    | Price/rent estimate |
| Ranking                | `rank_listings_for_profile` | Rank by user profile |
| Flexible analytics     | `run_safe_analytics_query`  | Controlled aggregation queries |

---

## 5. MCP Tool Contracts

### 5.1 search_listings

**Purpose**
Search listings using structured filters.

**Tables**
- `listings.listing`

**Allowed Filters**
- price_min / price_max
- bedrooms / bathrooms
- sqm
- property_type
- listing_type
- features (parking, furnished, etc.)

**Constraints**
- MUST include LIMIT
- MUST use indexed columns
- NO joins except pre-approved feature tables

---

### 5.2 search_listings_by_area

**Purpose**
Search listings within:
- neighborhood
- polygon
- radius
- near POI

**Tables**
- `listings.listing`
- `geo.*` or `osm.*` for boundaries

**Geospatial Operations**
- ST_Within
- ST_DWithin
- KNN (`<->`) where applicable

---

### 5.3 get_listing_details

**Purpose**
Return full details for a single listing.

**Tables**
- `listings.listing`

**Constraints**
- Single row only

---

### 5.4 get_nearest_pois

**Purpose**
Return nearest POIs to a listing or coordinate.

**Tables**
- `geo.metro_stations`
- `geo.education_*`
- `geo.parks`
- `geo.coastlines_*`
- `osm.*`

**Constraints**
- Use KNN or indexed distance queries
- Limit results (top_k)

---

### 5.5 get_location_profile

**Purpose**
Compute location quality score.

**Inputs**
- listing_id or lat/lon
- profile type:
  - commuter
  - family
  - walkability

**Logic**
- combine:
  - distance to metro
  - distance to schools
  - distance to parks

---

### 5.6 get_area_market_snapshot

**Purpose**
Return aggregated statistics for an area.

**Metrics**
- median price
- median price per sqm
- listing count

**Constraints**
- aggregation only
- bounded dataset

---

### 5.7 compare_areas

**Purpose**
Compare multiple neighborhoods.

**Logic**
- run snapshot per area
- combine results

---

### 5.8 compare_listings

**Purpose**
Compare 2–5 listings.

**Constraints**
- max 5 listings

---

### 5.9 find_similar_listings

**Purpose**
Return similar properties.

**Similarity based on**
- price range
- sqm
- location
- bedrooms
- geo features

---

### 5.10 estimate_listing_value

**Purpose**
Estimate price or rent.

**Sources**
- comparable listings
- ML model (optional)

**Output**
- estimate
- confidence
- warning if low reliability

---

### 5.11 rank_listings_for_profile

**Purpose**
Rank listings for a user profile.

**Profiles**
- commuter
- family
- investor

---

### 5.12 run_safe_analytics_query

**Purpose**
Flexible analytics WITHOUT raw SQL.

**Input**
- metrics[]
- dimensions[]
- filters
- time range

**Constraints**
- ONLY approved metrics/dimensions
- NO arbitrary joins
- LIMIT enforced

---

## 6. Safety Constraints

- ❌ No:
  - DELETE / UPDATE / INSERT
  - schema changes
  - unrestricted joins
- ✅ Only:
  - SELECT queries
  - approved tables
  - bounded datasets

---

## 7. Data Sources

### Listings
- `listings.listing`

### Geo
- `geo.*`

### OSM
- `osm.*`

### Derived Features
- `listings.property_geo_features_v1`

---

## 8. Implementation Guidelines

- Use **service layer** (no SQL inside MCP handlers)
- Use **Pydantic schemas**
- Centralize:
  - SQL builder
  - geospatial helpers
- Add logging:
  - tool name
  - inputs
  - execution time
  - row count

---

## 9. Out of Scope

DB Agent must NOT:
- manage conversation
- interpret vague user intent
- perform multi-step orchestration
- expose raw SQL execution
- run ETL jobs

---

## 10. Key Principle

> The DB Agent answers **what is explicitly supported**,  
> not **what might be possible in SQL**.