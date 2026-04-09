import json

from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from src.processors.llm_column_enricher import LLMColumnEnricher
from src.services.llm import LLMService

Base = declarative_base()


class DemoListing(Base):
    __tablename__ = "demo_listing"

    id = Column(Integer, primary_key=True)
    description = Column(String)
    description_llm = Column(String)


class FakeLLMService:
    def extract_json(self, prompt: str) -> dict:
        assert "nice apartment" in prompt
        return {
            "area_condition": "urban",
            "property_use": "residential",
            "property_condition": "renovated",
        }


class DummyResponse:
    def __init__(self, payload: dict):
        self.payload = payload

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def test_llm_service_parses_json_response():
    payload = {
        "choices": [
            {
                "message": {
                    "content": json.dumps(
                        {
                            "area_condition": "urban",
                            "property_use": "residential",
                            "property_condition": "renovated",
                        }
                    )
                }
            }
        ]
    }

    def opener(req, timeout):
        assert req.full_url == "https://api.openai.com/v1/chat/completions"
        assert timeout == 5
        return DummyResponse(payload)

    service = LLMService(api_key="test-key", timeout_seconds=5, max_retries=1, opener=opener)
    result = service.extract_json("extract facts")

    assert result["property_use"] == "residential"


def test_llm_column_enricher_updates_only_empty_targets(tmp_path):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as session:
        session.add_all(
            [
                DemoListing(id=1, description="nice apartment in good area", description_llm=None),
                DemoListing(id=2, description="already processed", description_llm='{"done": true}'),
                DemoListing(id=3, description="", description_llm=None),
            ]
        )
        session.commit()

        prompt_path = tmp_path / "prompt.txt"
        prompt_path.write_text("Input:\n{source_text}\n", encoding="utf-8")

        enricher = LLMColumnEnricher(session, FakeLLMService())
        updated_count = enricher.enrich_column(
            model=DemoListing,
            source_col="description",
            target_col="description_llm",
            prompt_path=str(prompt_path),
            batch_size=10,
        )

        row1 = session.get(DemoListing, 1)
        row2 = session.get(DemoListing, 2)
        row3 = session.get(DemoListing, 3)

        assert updated_count == 1
        assert json.loads(row1.description_llm)["property_condition"] == "renovated"
        assert row2.description_llm == '{"done": true}'
        assert row3.description_llm is None


def test_llm_column_enricher_respects_limit(tmp_path):
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)

    with Session() as session:
        session.add_all(
            [
                DemoListing(id=1, description="nice apartment one", description_llm=None),
                DemoListing(id=2, description="nice apartment two", description_llm=None),
                DemoListing(id=3, description="nice apartment three", description_llm=None),
            ]
        )
        session.commit()

        prompt_path = tmp_path / "prompt.txt"
        prompt_path.write_text("Input:\n{source_text}\n", encoding="utf-8")

        enricher = LLMColumnEnricher(session, FakeLLMService())
        updated_count = enricher.enrich_column(
            model=DemoListing,
            source_col="description",
            target_col="description_llm",
            prompt_path=str(prompt_path),
            batch_size=10,
            limit=2,
        )

        row1 = session.get(DemoListing, 1)
        row2 = session.get(DemoListing, 2)
        row3 = session.get(DemoListing, 3)

        assert updated_count == 2
        assert row1.description_llm is not None
        assert row2.description_llm is not None
        assert row3.description_llm is None
