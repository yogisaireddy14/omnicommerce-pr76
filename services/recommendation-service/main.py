from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any

app = FastAPI(title="recommendation-service", version="1.0.0")
SERVICE = "recommendation-service"

class Command(BaseModel):
    entity_id: str
    payload: dict[str, Any] = {}

@app.get("/health")
def health():
    return {"service": SERVICE, "status": "UP"}

@app.get("/api/v1/recommendation/{entity_id}")
def get_entity(entity_id: str):
    return {"service": SERVICE, "id": entity_id, "status": "FOUND"}

@app.post("/api/v1/recommendation")
def execute(command: Command):
    if "user_id" not in command.payload:
        raise HTTPException(status_code=400, detail="user_id missing")
    return {"service": SERVICE, "entityId": command.entity_id, "accepted": True, "result": command.payload}
