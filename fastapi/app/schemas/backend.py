from typing import Any, Dict

from pydantic import BaseModel, Field


class BackendIncomingData(BaseModel):
    source: str = Field(default="backend")
    payload: Dict[str, Any]


class BackendOutgoingData(BaseModel):
    payload: Dict[str, Any]
    endpoint: str = Field(default="/api/data")
