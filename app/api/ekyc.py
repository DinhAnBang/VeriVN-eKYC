"""eKYC verification API router (implemented in Stage 1.5)."""

from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/ekyc", tags=["eKYC"])

# Endpoints to implement in Stage 1.5:
# - POST /api/v1/ekyc/verify
# - GET  /api/v1/ekyc/{session_id}
