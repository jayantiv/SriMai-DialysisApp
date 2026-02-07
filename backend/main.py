"""
FastAPI server for the Dialysis Application.
Endpoints: /ingest (audio or text), /patient/status for dashboard.
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase
from pydantic import BaseModel

from workflow import run_ingestion

# Neo4j connection (bolt://localhost:7687)
NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "dialysis-secret")

_driver = None


def get_neo4j_driver():
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    return _driver


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        get_neo4j_driver().verify_connectivity()
    except Exception:
        pass  # Neo4j optional at startup; endpoints will handle disconnect
    yield
    global _driver
    if _driver:
        _driver.close()
        _driver = None


app = FastAPI(
    title="Dialysis Application API",
    description="Ingest voice/text and run safety checks with LangGraph + LlamaIndex",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------- Request/Response models ---------------

class IngestResponse(BaseModel):
    risk_alert: str
    safety_passed: bool
    extracted_entities: dict


class PatientStatusResponse(BaseModel):
    patient_id: str
    status: str
    risk_alert: str
    last_session_summary: str | None


# --------------- Endpoints ---------------

@app.post("/ingest", response_model=IngestResponse)
async def ingest(audio: UploadFile | None = File(None), text: str | None = Form(None)):
    """
    Accept either an audio file (placeholder: not transcribed yet) or raw text.
    Runs LangGraph: ingest -> safety (rdflib + potassium check) -> alert.
    """
    input_text = ""

    if text and text.strip():
        input_text = text.strip()
    elif audio and audio.filename:
        # Placeholder: audio transcription not implemented; use placeholder for demo
        content = await audio.read()
        if len(content) > 0:
            input_text = "[Audio file received — transcription not implemented. Using placeholder text: Patient lab potassium 5.2.]"
        else:
            input_text = "No content in audio file."
    else:
        input_text = "No text or audio provided."

    result = run_ingestion(input_text)
    return IngestResponse(
        risk_alert=result["risk_alert"],
        safety_passed=result["safety_passed"],
        extracted_entities=result.get("extracted_entities", {}),
    )


@app.get("/patient/status", response_model=PatientStatusResponse)
async def get_patient_status(patient_id: str = "default"):
    """
    Returns patient status for the dashboard.
    Fetches from Neo4j if available; otherwise returns a mock status.
    """
    risk_alert = "Normal"
    last_session_summary = None

    try:
        driver = get_neo4j_driver()
        with driver.session() as session:
            # Example: fetch patient and recent risk from Neo4j if you have such data
            r = session.run(
                "MATCH (p:Patient {id: $id}) RETURN p.id AS id, p.riskAlert AS risk LIMIT 1",
                id=patient_id,
            )
            record = r.single()
            if record and record.get("risk"):
                risk_alert = record["risk"]
            # Optional: last session summary
            r2 = session.run(
                "MATCH (p:Patient {id: $id})-[:HAS_SESSION]->(s:DialysisSession) "
                "RETURN s.summary AS summary ORDER BY s.date DESC LIMIT 1",
                id=patient_id,
            )
            rec2 = r2.single()
            if rec2 and rec2.get("summary"):
                last_session_summary = rec2["summary"]
    except Exception:
        # No Neo4j or no data: return mock for dashboard
        risk_alert = "Normal"
        last_session_summary = "No sessions in database. Start ingestion to see results."

    return PatientStatusResponse(
        patient_id=patient_id,
        status="active",
        risk_alert=risk_alert,
        last_session_summary=last_session_summary,
    )


@app.get("/health")
async def health():
    return {"status": "ok"}
