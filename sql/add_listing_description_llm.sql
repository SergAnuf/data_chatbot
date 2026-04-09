ALTER TABLE listings.listing
ADD COLUMN IF NOT EXISTS description_llm JSONB;
