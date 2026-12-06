from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any

app = FastAPI(title="review-analysis-service", version="1.0.0")
SERVICE = "review-analysis-service"

class Command(BaseModel):
    entity_id: str
    payload: dict[str, Any] = {}

@app.get("/health")
def health():
    return {"service": SERVICE, "status": "UP"}

@app.get("/api/v1/review-analysis/{entity_id}")
def get_entity(entity_id: str):
    return {"service": SERVICE, "id": entity_id, "status": "FOUND"}

@app.post("/api/v1/review-analysis")
def execute(command: Command):
    return {"service": SERVICE, "entityId": command.entity_id, "accepted": True, "result": command.payload}
