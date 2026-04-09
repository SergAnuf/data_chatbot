# Real Estate Chatbot Data Pipeline

This repository contains the data ingestion, processing, and output pipeline for the Real Estate Chatbot.

## Setup

1. **Environment Initialization:**
   Ensure you have Python 3.9+ installed.
   ```bash
   python -m venv venv
   source venv/bin/activate  # Or `venv\Scripts\activate` on Windows
   ```

2. **Install Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configuration:**
   Copy `.env.example` to `.env` and fill in your actual credentials.
   ```bash
   cp .env.example .env
   ```
   Required variables for the LLM enricher:
   - `OPENAI_API_KEY`
   - `OPENAI_MODEL` (optional, default `gpt-4.1-mini`)
   - `LLM_BATCH_SIZE` (optional)
   - `LLM_TIMEOUT_SECONDS` (optional)
   - `LLM_MAX_RETRIES` (optional)

## Directory Structure
- `src/db/`: SQLAlchemy models and database connection logic.
- `src/services/`: External API integrations (Google Places, Translate).
- `src/processors/`: Data cleaning tasks using pandas and geopandas.
- `src/pipeline/`: Core ETL jobs.

## Utilities

### Table Translator
You can use `src/processors/table_translator.py` to translate database columns directly using the Google Translate API. The script translates batches for rows where the target column is empty.

To translate columns, use the following syntax:
```bash
python -m src.processors.table_translator --model <ModelName> --source <SourceColumn> --target <TargetColumn> --lang <LanguageCode>
```

**Example:**
```bash
python -m src.processors.table_translator --model EducationPoint --source name --target name_en --lang en
```
*Note: Make sure your new schema properties are defined correctly in `src/db/models.py` before running.*

### LLM Column Enricher
You can use `src/processors/llm_column_enricher.py` to extract structured JSON from a text column using an OpenAI prompt file. The script reads rows where the source column is not empty and the target column is still empty, sends the text to OpenAI, validates the JSON response, and writes the result back to the database.

Current example use case:
- source table: `listings.listing`
- source column: `description`
- target column: `description_llm`
- prompt file: `prompts/listing_description_extract.txt`

The default prompt extracts:
- `area_condition`
- `property_use`
- `property_condition`

Before using the enricher for listings, add the target column in PostgreSQL:
```bash
psql "$DB_CONNECTION" -f sql/add_listing_description_llm.sql
```

Run the first controlled test on 20 rows:
```bash
python -m src.processors.llm_column_enricher --model Listing --source description --target description_llm --prompt prompts/listing_description_extract.txt --batch-size 20 --limit 20
```

Run it without a row limit:
```bash
python -m src.processors.llm_column_enricher --model Listing --source description --target description_llm --prompt prompts/listing_description_extract.txt
```

Useful options:
- `--limit 20` processes only the first 20 matching rows
- `--force` reprocesses rows even if the target column is already filled
- `--batch-size 20` controls commit batch size

Example value stored in `description_llm`:
```json
{
  "property_use": "residential",
  "area_condition": "next to amenities",
  "property_condition": "excellent"
}
```

This processor is generic and can be reused for other models and text columns, as long as:
- the SQLAlchemy model is registered in `src/db/models.py`
- the target column already exists in PostgreSQL
- the prompt file is designed to return a strict JSON object
