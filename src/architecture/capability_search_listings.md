# Capability Spec: `search_listings`

## Purpose

`search_listings` is the first implementation target and the foundation for the
rest of the DB agent.

It answers structured property retrieval questions using listing-level filters.

## User Questions

Examples:

- "Show me 2-bedroom apartments in Glyfada under 400k"
- "Find renovated homes with parking in Kifisia"
- "Show furnished rentals in Athens Center"

## Tool Contract

### Inputs

Expected filter families:

- transaction/listing type: sale or rent
- area filters
- property type
- min/max price
- min/max sqm
- bedrooms
- bathrooms
- furnished
- renovated / condition
- parking / garage
- optional floor constraints
- pagination and sort

### Outputs

Each result row should be able to provide:

- `listing_id`
- area name
- price
- sqm
- rooms or bedrooms
- key features
- enough metadata for follow-up detail lookup

## Current Observed Schema Mapping

Based on the current ORM and architecture notes:

- identity:
  - `listings.listing.id`
- transaction/classification:
  - `listings.listing.category`
  - `listings.listing.subtype`
- numeric facts:
  - `price`
  - `sq_meters`
  - `rooms`
  - `bathrooms`
  - `price_per_sqm`
- amenity/condition candidates:
  - `garage`
  - `furnished`
  - `requires_renovation`
  - `new_development`
- descriptive fields:
  - `description`
- area/location candidates:
  - `geo_l2_name`
  - `geo_l4_name`
  - `lat`
  - `lon`
  - `geom`

## Initial Gap Analysis Template

Use this checklist during schema review.

### Must exist or be derivable

- listing identifier
- sale/rent classification
- area name suitable for user-facing filtering
- property type suitable for user-facing filtering
- price
- sqm
- bedrooms/rooms
- furnished signal
- renovation/condition signal
- parking signal
- current/active listing state

### Likely gaps to verify

- whether `category` cleanly maps to sale/rent
- whether `subtype` is interpretable enough for property type filtering
- whether `rooms` is sufficient or if bedrooms must be stored separately
- whether `furnished` should be normalized from free text
- whether `garage` is the correct user-facing parking filter
- whether area filtering should rely on `geo_l2_name`, `geo_l4_name`, or a dedicated area dimension
- whether there is an explicit active/current visibility field

## Recommended Minimal Additions

Only add these if the schema audit confirms they are missing:

- a normalized listing status field if `category` is not reliable
- a normalized property type field if `subtype` is not user-facing enough
- a dedicated active/current listing flag if absent
- a normalized area dimension or area reference if current area text is too inconsistent

## Done Criteria

`search_listings` is ready when:

- supported filters are documented
- filter-to-column mapping is explicit
- missing fields are either added or intentionally deferred
- a query layer can retrieve bounded result sets safely
- tests cover the main filter combinations
