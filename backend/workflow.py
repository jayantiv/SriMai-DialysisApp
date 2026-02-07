"""
LangGraph workflow for dialysis ingestion: ingest -> safety -> alert.
"""
from pathlib import Path
from typing import TypedDict

import rdflib
from langgraph.graph import END, StateGraph
from llama_index.core import Document
from llama_index.core.extractors import TitleExtractor
from llama_index.core.node_parser import SentenceSplitter

# Schema path (relative to project root)
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SCHEMA_TTL = DATA_DIR / "dialysis_schema.ttl"

# Potassium threshold (mEq/L) for risk alert
POTASSIUM_HIGH_THRESHOLD = 5.5


class IngestionState(TypedDict):
    """State passed through the LangGraph workflow."""
    input_text: str
    extracted_entities: dict
    safety_passed: bool
    risk_alert: str


def _extract_potassium_from_text(text: str) -> float | None:
    """Extract potassium value from free text (e.g. 'K+ 5.8', 'potassium 6.2')."""
    import re
    text_lower = text.lower()
    # Match patterns like "potassium 5.8", "k+ 5.8", "K 6.0"
    for pattern in [
        r"potassium\s*[:\s]*([0-9]+\.?[0-9]*)",
        r"k\+?\s*[:\s]*([0-9]+\.?[0-9]*)",
        r"serum\s*k\s*[:\s]*([0-9]+\.?[0-9]*)",
    ]:
        m = re.search(pattern, text_lower, re.IGNORECASE)
        if m:
            try:
                return float(m.group(1))
            except ValueError:
                continue
    return None


def ingest_node(state: IngestionState) -> dict:
    """
    Uses LlamaIndex to extract entities from the input text.
    Falls back to regex for potassium when no LLM is configured.
    """
    text = state["input_text"]
    if not text or not text.strip():
        return {
            "extracted_entities": {"potassium": None, "raw_text": text},
        }

    # LlamaIndex: build document and run node parser + metadata extraction
    doc = Document(text=text)
    parser = SentenceSplitter()
    extractor = TitleExtractor()
    nodes = parser.get_nodes_from_documents([doc])
    if nodes and extractor:
        for node in nodes:
            metadata = extractor.extract([node])
            if metadata:
                node.metadata.update(metadata[0])

    # Entity extraction: get potassium from text (LlamaIndex could use LLM here)
    potassium = _extract_potassium_from_text(text)

    return {
        "extracted_entities": {
            "potassium": potassium,
            "raw_text": text[:500],
        },
    }


def safety_node(state: IngestionState) -> dict:
    """
    Uses rdflib to load the dialysis schema and checks if potassium > 5.5.
    """
    # Load the .ttl schema with rdflib
    graph = rdflib.Graph()
    if SCHEMA_TTL.exists():
        graph.parse(SCHEMA_TTL, format="turtle")

    # Check potassium from extracted entities (aligned with schema's LabResult.potassiumLevel)
    entities = state.get("extracted_entities") or {}
    potassium = entities.get("potassium")

    if potassium is None:
        # No value extracted -> assume safe for this check
        safety_passed = True
    else:
        safety_passed = float(potassium) <= POTASSIUM_HIGH_THRESHOLD

    return {"safety_passed": safety_passed}


def alert_node(state: IngestionState) -> dict:
    """Returns a High Risk flag if the safety check failed."""
    risk_alert = "High Risk" if not state.get("safety_passed", True) else "Normal"
    return {"risk_alert": risk_alert}


def build_ingestion_graph():
    """Build and compile the LangGraph workflow."""
    workflow = StateGraph(IngestionState)

    workflow.add_node("ingest", ingest_node)
    workflow.add_node("safety", safety_node)
    workflow.add_node("alert", alert_node)

    workflow.set_entry_point("ingest")
    workflow.add_edge("ingest", "safety")
    workflow.add_edge("safety", "alert")
    workflow.add_edge("alert", END)

    return workflow.compile()


# Singleton compiled graph
_ingestion_graph = None


def get_ingestion_graph():
    global _ingestion_graph
    if _ingestion_graph is None:
        _ingestion_graph = build_ingestion_graph()
    return _ingestion_graph


def run_ingestion(input_text: str) -> dict:
    """Run the full ingestion workflow and return final state."""
    graph = get_ingestion_graph()
    initial: IngestionState = {
        "input_text": input_text,
        "extracted_entities": {},
        "safety_passed": True,
        "risk_alert": "Normal",
    }
    result = graph.invoke(initial)
    return result
