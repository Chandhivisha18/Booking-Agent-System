from pathlib import Path

from backend.agent.tools import knowledge_search_tool
from backend.rag import ingest


KB = Path("data/knowledge_base")


def test_all_knowledge_base_documents_exist():
    expected = {
        "cancellation_policy.txt",
        "equipment_rental.txt",
        "membership.txt",
        "opening_hours.txt",
        "pricing_and_payment.txt",
        "waitlist_priority.txt"
    }

    assert expected.issubset({path.name for path in KB.glob("*.txt")})


def test_ingestion_includes_all_knowledge_areas():
    source = Path("backend/rag/ingest.py").read_text()

    for filename in (
        "cancellation_policy.txt",
        "equipment_rental.txt",
        "membership.txt",
        "opening_hours.txt",
        "pricing_and_payment.txt",
        "waitlist_priority.txt"
    ):
        assert filename in source


def test_knowledge_tool_returns_source_metadata(monkeypatch):
    monkeypatch.setattr(
        "backend.agent.tools.search_knowledge_base",
        lambda question, top_k: [{
            "text": "Non-marking shoes are mandatory.",
            "metadata": {
                "document_name": "opening_hours.txt"
            },
            "distance": 0.1
        }]
    )

    result = knowledge_search_tool({
        "question": "Are non-marking shoes required?",
        "top_k": 1
    })

    assert result[0]["metadata"]["document_name"] == (
        "opening_hours.txt"
    )
    assert "Non-marking shoes" in result[0]["text"]
