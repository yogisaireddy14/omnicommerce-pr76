from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any

app = FastAPI(title="recommendation-service", version="1.0.0")
SERVICE_NAME = "recommendation-service"

class Command(BaseModel):
    entity_id: str
    payload: dict[str, Any] = {}

@app.get("/health")
def health():
    return {"service": SERVICE_NAME, "status": "UP"}

@app.get("/api/v1/recommendation/{entity_id}")
def get_entity(entity_id: str):
    return {"service": SERVICE_NAME, "id": entity_id, "status": "FOUND"}

@app.post("/api/v1/recommendation")
def execute(command: Command):
    return {"service": SERVICE_NAME, "entityId": command.entity_id, "accepted": True, "result": command.payload}
