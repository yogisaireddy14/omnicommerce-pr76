from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Any

app = FastAPI(title="fraud-detection-service", version="1.0.0")
SERVICE = "fraud-detection-service"

class Command(BaseModel):
    entity_id: str
    payload: dict[str, Any] = {}

@app.get("/health")
def health():
    return {"service": SERVICE, "status": "UP"}

@app.get("/api/v1/fraud-detection/{entity_id}")
def get_entity(entity_id: str):
    return {"service": SERVICE, "id": entity_id, "status": "FOUND"}

@app.post("/api/v1/fraud-detection")
def execute(command: Command):
    if "orderId" not in command.payload:
        raise HTTPException(status_code=422, detail="orderId is required")
    return {"service": SERVICE, "entityId": command.entity_id, "accepted": True, "result": command.payload}
