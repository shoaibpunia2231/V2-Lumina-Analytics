from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    database: str
    environment: str
    version: str = "1.0.0"


class MessageResponse(BaseModel):
    message: str
    detail: str | None = None
