# Real Estate Chatbot Data Pipeline

This repo is being evolved toward a capability-based database agent for the real
estate chatbot. The implementation order is intentional: start with one
capability, audit the database for that capability, fill the minimum schema
gaps, then move to the next capability.

Read these first before making agent or schema changes:

1. [`DESIGN_SPEC.md`](/home/zcemg08/PycharmProjects/data_chatbot/DESIGN_SPEC.md)
2. [`tech_task.md`](/home/zcemg08/PycharmProjects/data_chatbot/tech_task.md)
3. [`src/architecture/database_intent.md`](/home/zcemg08/PycharmProjects/data_chatbot/src/architecture/database_intent.md)
4. [`src/architecture/chatbot2_database_description.md`](/home/zcemg08/PycharmProjects/data_chatbot/src/architecture/chatbot2_database_description.md)
5. [`src/architecture/capability_search_listings.md`](/home/zcemg08/PycharmProjects/data_chatbot/src/architecture/capability_search_listings.md)

This repository contains the data ingestion, processing, and output pipeline for the Real Estate Chatbot.

## Setup

1. **Create the local environment and install dependencies:**
   Ensure you have Python 3.9+ and `uv` installed.
   ```bash
   uv sync
   source .venv/bin/activate  # Or `.venv\Scripts\activate` on Windows
   ```

2. **Configuration:**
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

## Project Structure

```text
.
├── DESIGN_SPEC.md          # Primary project contract for capability-first DB agent work
├── src/
│   ├── architecture/        # Database notes plus capability-level implementation guidance
│   ├── config/              # Runtime settings loaded from environment variables and .env
│   ├── db/                  # SQLAlchemy models and database session/connection setup
│   ├── pipeline/            # ETL entrypoints for translation and Google Places ingestion flows
│   ├── processors/          # Batch processors for cleaning, translation, and LLM enrichment
│   └── services/            # Integrations for geospatial lookup, translation, and LLM calls
├── prompts/                 # Prompt templates used by the LLM enrichment processor
├── scripts/                 # Helper scripts for running multiple background worker processes
├── sql/                     # One-off SQL utilities and schema update scripts
├── tests/                   # Unit tests for DB, service, and processor behavior
├── README.md                # Project setup and operational usage notes
├── requirements.txt         # Pip requirements for the project
├── pyproject.toml           # Project metadata and tool configuration
└── uv.lock                  # Locked dependency versions for uv-based installs
```

Key source modules:
- `src/config/settings.py`: Centralized application settings and environment loading.
- `src/db/connection.py`: Database engine and session factory configuration.
- `src/db/models.py`: ORM models for the project tables.
- `src/architecture/capability_search_listings.md`: Phase 1 capability contract and schema audit checklist.
- `src/processors/table_translator.py`: Batch translation utility for database columns.
- `src/processors/llm_column_enricher.py`: OpenAI-based structured enrichment for text columns.
- `src/processors/cleaner.py`: Data cleaning helpers used by processing workflows.
- `src/services/geo.py`: Google Places integration helpers.
- `src/services/translate.py`: Google Translate integration helpers.
- `src/services/llm.py`: Shared LLM client logic for enrichment workflows.
- `src/pipeline/etl.py`: Simple CLI entrypoint for the example ETL jobs.

## Utilities

### Google Places ETL
The Google Places ETL now uses persisted rows from `geo.search_circles` as the source of truth for where to search. For DB-backed runs, each search uses the stored `center_lat`, `center_lng`, and `radius_m` from those rows instead of regenerating circles in code.

There are two relevant commands:

1. `test-circle`
   Use this to inspect one stored search circle and print sample results. For `school`, it also writes new rows into `geo.schools_google`.

   Example:
   ```bash
   python -m src.pipeline.etl test-circle --place-type school --circle-index 1 --max-pages 1 --sample-size 10
   ```

   For `school`, this command:
   - loads circles from `geo.search_circles`, ordered by `id`
   - selects one circle by index
   - calls Google Places with that row's stored radius
   - prints sample results
   - inserts only new rows into `geo.schools_google`

2. `sync-places`
   Use this to run a generic Google Places sync into any reflected database table. The command accepts:
   - `--place-type`: Google Places type, such as `school` or `cafe`
   - either `--all-circles` or `--circle-ids ...`: which persisted `geo.search_circles` rows to search
   - `--target-table`: destination table name
   - `--field-map`: JSON object mapping scraped values into target columns

   Supported mapping keys:
   - plain Google result paths such as `place_id`, `rating`, `geometry.location.lat`
   - `result.<path>`
   - `__circle_id__`
   - `circle.<attribute>`

   Automatic destination mappings:
   - if the destination table has a `name` column and you do not map it explicitly,
     `sync-places` will fill it from the Google Places `name` field

   Generic example:
   ```bash
   python -m src.pipeline.etl sync-places \
     --place-type school \
     --all-circles \
     --target-table geo.schools_google \
     --field-map '{"place_id":"id","__circle_id__":"circle_id","geometry.location.lat":"latitude","geometry.location.lng":"longitude","rating":"ranking"}' \
     --max-pages 1
   ```

   Target specific circles:
   ```bash
   python -m src.pipeline.etl sync-places \
     --place-type school \
     --circle-ids 1 2 3 \
     --target-table geo.schools_google \
     --field-map '{"place_id":"id","__circle_id__":"circle_id","geometry.location.lat":"latitude","geometry.location.lng":"longitude","rating":"ranking"}'
   ```

Operational behavior:
- the destination table must already exist in PostgreSQL
- the destination table must have exactly one primary key column
- the field map must populate that primary key column
- duplicate Google places are skipped by primary key, so overlapping circles keep the first circle where a place was found
- for `geo.schools_google`, the intended mapping is:
  - `id = place_id`
  - `name = name` when the table includes a `name` column
  - `circle_id = geo.search_circles.id`
  - `latitude = geometry.location.lat`
  - `longitude = geometry.location.lng`
  - `ranking = rating`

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

Run a bounded single-worker test:
```bash
python -m src.processors.table_translator --model Sport --source name --target name_en --lang en --batch-size 50 --limit 200
```

Run multiple translator workers safely in parallel with PostgreSQL row locking:
```bash
python -m src.processors.table_translator --model Sport --source name --target name_en --lang en --batch-size 50 --skip-locked
```

When `--skip-locked` is enabled, each worker claims the next available rows with `FOR UPDATE SKIP LOCKED`. This allows several identical worker processes to run at the same time without processing the same row twice.

For bounded parallel tests, `--limit` applies per worker, not globally. For example, 4 workers with `--limit 200 --skip-locked` can process about 800 rows total.

For convenience, you can launch multiple background translator workers with:
```bash
./scripts/run_table_translator_workers.sh 4 Sport en
```

This starts 4 workers with no per-worker limit and writes separate logs under `logs/table_translator/`.

For a bounded parallel test, set `PER_WORKER_LIMIT`:
```bash
PER_WORKER_LIMIT=200 ./scripts/run_table_translator_workers.sh 4 Sport en
```

This starts 4 workers, each with `--limit 200`, and writes separate logs under `logs/table_translator/`.

Useful options:
- `--limit 200` processes only the first 200 matching rows for that worker
- `--batch-size 50` controls translation batch size sent to Google Translate
- `--skip-locked` enables safe parallel workers coordinated through PostgreSQL row locks

Operational notes:
- Without `--skip-locked`, running multiple copies of the translator in parallel is not safe because workers can select the same empty rows.
- For full production runs across all remaining rows, omit `--limit`.
- The translator already sends a whole batch of texts in one Google API call, so scaling may differ from the OpenAI enricher.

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

Run a larger single-worker benchmark on 200 rows:
```bash
python -m src.processors.llm_column_enricher --model Listing --source description --target description_llm --prompt prompts/listing_description_extract4.txt --batch-size 20 --limit 200
```

Run it without a row limit:
```bash
python -m src.processors.llm_column_enricher --model Listing --source description --target description_llm --prompt prompts/listing_description_extract.txt
```

Run multiple workers safely in parallel with PostgreSQL row locking:
```bash
python -m src.processors.llm_column_enricher --model Listing --source description --target description_llm --prompt prompts/listing_description_extract4.txt --batch-size 20 --skip-locked
```

When `--skip-locked` is enabled, each worker claims the next available rows with `FOR UPDATE SKIP LOCKED`. This allows several identical worker processes to run at the same time without processing the same row twice.

For bounded parallel tests, `--limit` is still useful, but it applies per worker, not globally. For example, 4 workers with `--limit 200 --skip-locked` can process about 800 rows total.

For convenience, you can launch multiple background workers with:
```bash
./scripts/run_llm_enricher_workers.sh 4 prompts/listing_description_extract4.txt
```

This starts 4 workers with no per-worker limit and writes separate logs under `logs/llm_enricher/`.

For a bounded parallel test, set `PER_WORKER_LIMIT`:
```bash
PER_WORKER_LIMIT=200 ./scripts/run_llm_enricher_workers.sh 4 prompts/listing_description_extract4.txt
```

This starts 4 workers, each with `--limit 200`, and writes separate logs under `logs/llm_enricher/`.

Useful options:
- `--limit 20` processes only the first 20 matching rows
- `--force` reprocesses rows even if the target column is already filled
- `--batch-size 20` controls commit batch size
- `--skip-locked` enables safe parallel workers coordinated through PostgreSQL row locks

Operational notes:
- Without `--skip-locked`, running multiple copies of the enricher in parallel is not safe because workers can select the same empty rows.
- With `--skip-locked`, start with 2 to 4 workers first, then increase if the OpenAI API and database remain stable.
- For full production runs across all remaining rows, omit `--limit`.
- For short throughput experiments, use both `--skip-locked` and `--limit`.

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
