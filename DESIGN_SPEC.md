# Real Estate DB Agent Design Spec

## Purpose

This repository supports a real-estate database agent that answers
database-backed property questions using PostgreSQL + PostGIS through
bounded ADK/MCP-style tools.

The implementation approach for this project is capability-first:

1. define one user-facing capability
2. map its required inputs/outputs to the current database
3. identify missing columns, tables, indexes, or enrichments
4. update schema/models only for that capability
5. verify the capability before moving to the next one

Do not attempt to design the full system in one pass.

## Primary Goal

Turn the existing ETL-oriented repository into a reliable foundation for
the chatbot's database execution layer.

The database agent must:
- use predefined tool interfaces only
- answer factual real-estate questions from database state
- avoid raw arbitrary SQL execution exposure to the model
- remain read-only at query time

## Source Of Truth

Use these files together:

1. `tech_task.md`
2. `src/architecture/database_intent.md`
3. `src/architecture/chatbot2_database_description.md`
4. `src/architecture/capability_search_listings.md`

`tech_task.md` defines the user-facing capabilities and their priority.
The architecture docs define the observed database shape and safety rules.

## Capability Roadmap

Implement and audit capabilities in this order:

1. `search_listings`
2. `search_listings_by_area`
3. `get_listing_details`
4. `get_nearest_pois`
5. `get_area_market_snapshot`
6. `compare_areas`
7. `get_location_profile`
8. `compare_listings`
9. `find_similar_listings`
10. `estimate_listing_value`

## Development Rules

- Start every schema analysis from the current database and ORM models.
- Prefer the smallest schema change that unlocks the current capability.
- Preserve existing ETL flows unless the capability work directly requires a change.
- Keep query-time access read-only.
- Prefer SQLAlchemy models and centralized query code over ad hoc SQL.
- Add geospatial logic only when the active capability needs it.
- Do not add later-capability columns "just in case" unless they are clearly intrinsic to the current table design.

## Current Phase

### Phase 1: `search_listings`

This is the foundation capability for the rest of the system.

It must support structured listing search questions such as:
- "Show me 2-bedroom apartments in Glyfada under 400k"
- "Find renovated homes with parking in Kifisia"
- "Show furnished rentals in Athens Center"

### Phase 1 Deliverables

For `search_listings`, each implementation pass should produce:

1. a capability contract
2. a gap report against the current schema
3. the minimal schema/model updates needed
4. query/service scaffolding for the capability
5. tests for filter handling and result shaping

### Phase 1 Minimum Data Requirements

At minimum, verify or add support for:
- listing identity: `id`
- listing status/type: sale or rent
- area reference or normalized area naming
- price
- sqm
- bedrooms/rooms
- bathrooms if available
- property type
- renovation/condition signal
- furnished signal
- parking/garage signal
- floor if useful for filtering
- short descriptive text
- active/current listing status

## Expected Working Pattern For Codex

When asked to work on the DB agent:

1. read this file first
2. identify the active capability
3. inspect the current schema/models/docs for that capability only
4. produce or update the capability gap analysis
5. make the smallest coherent code/schema/doc changes needed

If the user does not specify a capability, default to the next incomplete item in
the roadmap, starting with `search_listings`.
