# Real Estate Chatbot MCP Capabilities — Functional Breakdown

## Overview

Each MCP tool represents a **user-facing capability**.
The database should be designed **around these capabilities**, not abstract completeness.

For each tool, we define:

* what user question it answers
* why it matters
* what output it should return
* what data grain it requires
* its priority in development

---

## 1. Listing Search — `search_listings`

### What it does

Finds properties using structured filters.

### Example questions

* Show me 2-bedroom apartments in Glyfada under 400k
* Find renovated homes with parking in Kifisia
* Show furnished rentals in Athens Center

### Why it is needed

Core functionality. Without this, the chatbot cannot perform basic property search.

### Output

List of listings:

* id, area, price, sqm, rooms, key features

### Data grain

**Listing-level**

### Priority

**Highest (v1 core)**

---

## 2. Spatial Search — `search_listings_by_area`

### What it does

Finds properties using spatial logic.

### Example questions

* Listings within 1 km of this point
* Properties inside this neighborhood
* Homes near the coast

### Why it is needed

Users think spatially (maps, proximity), not just filters.

### Output

List of listings + optional distance/area context

### Data grain

**Listing-level with spatial predicates**

### Priority

**Very high**

---

## 3. Listing Details — `get_listing_details`

### What it does

Returns full information about a property.

### Example questions

* Tell me more about this listing
* Show full details

### Why it is needed

Search → evaluation step

### Output

Full listing object:

* all fields, description, condition, geo context

### Data grain

**Single listing**

### Priority

**Highest**

---

## 4. Nearby Amenities — `get_nearest_pois`

### What it does

Shows what is near a property.

### Example questions

* How far is the nearest school?
* Are there cafes nearby?

### Why it is needed

Location quality is critical in real estate decisions.

### Output

* nearest POIs
* counts within radius
* optional summary

### Data grain

**Listing-level + geo enrichment**

### Priority

**High**

---

## 5. Location Interpretation — `get_location_profile`

### What it does

Evaluates an area for a purpose.

### Example questions

* Is this area good for families?
* Good for investment?

### Why it is needed

Users want interpretation, not raw distances.

### Output

Area profile:

* convenience, lifestyle, transit, family suitability, etc.

### Data grain

**Area-level**

### Priority

**Medium-high**

---

## 6. Area Analytics — `get_area_market_snapshot`

### What it does

Describes the market in an area.

### Example questions

* What is price per sqm in Glyfada?
* What types of properties are common here?

### Why it is needed

Gives market understanding before browsing listings.

### Output

* listing count
* median price
* price per sqm
* size distribution
* property mix

### Data grain

**Area-level aggregate**

### Priority

**Medium-high**

---

## 7. Area Comparison — `compare_areas`

### What it does

Compares neighborhoods.

### Example questions

* Compare Glyfada vs Kifisia
* Which area is better for families?

### Why it is needed

Users often choose between areas.

### Output

Side-by-side comparison:

* price
* convenience
* lifestyle
* transport
* coastal access

### Data grain

**Area-level comparison**

### Priority

**Medium-high**

---

## 8. Listing Comparison — `compare_listings`

### What it does

Compares selected properties.

### Example questions

* Compare these 3 apartments
* Which is better value?

### Why it is needed

Helps decision-making after shortlist.

### Output

Comparison table:

* price, sqm, features, condition, location

### Data grain

**Multi-listing**

### Priority

**Medium**

---

## 9. Similar Listings — `find_similar_listings`

### What it does

Finds similar properties.

### Example questions

* Show more like this
* Similar but cheaper

### Why it is needed

Supports exploration and alternatives.

### Output

Ranked list of similar listings:

* similarity reasons (price, area, condition, semantics)

### Data grain

**Listing-level + similarity (structured + vector)**

### Priority

**Medium**

---

## 10. Valuation — `estimate_listing_value`

### What it does

Estimates whether a listing is overpriced.

### Example questions

* Is this overpriced?
* What should it cost?

### Why it is needed

Turns chatbot into decision-support system.

### Output

* estimated value range
* difference from asking price
* confidence
* comparable listings

### Data grain

**Listing-level + comps + model**

### Priority

**Medium-high (strategic), later implementation**

---

## Functional Grouping

### Retrieval tools

* search_listings
* search_listings_by_area
* get_listing_details

### Geo-context tools

* get_nearest_pois
* get_location_profile

### Market intelligence tools

* get_area_market_snapshot
* compare_areas

### Decision-support tools

* compare_listings
* find_similar_listings
* estimate_listing_value

---

## Recommended Development Order

1. search_listings
2. search_listings_by_area
3. get_listing_details
4. get_nearest_pois
5. get_area_market_snapshot
6. compare_areas
7. get_location_profile
8. compare_listings
9. find_similar_listings
10. estimate_listing_value

---

## Key Insight

The database should be built as:

* **listing-level foundation**
* **geo enrichment layer**
* **area aggregation layer**
* **semantic layer (LLM + embeddings)**

Each MCP tool then becomes a **thin layer over these data structures**.

---
