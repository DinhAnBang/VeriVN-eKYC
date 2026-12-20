from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response model for the service and database health check endpoint."""

    status: str
    app_name: str
    environment: str
    database: str
    pgvector: bool
