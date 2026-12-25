"""Health and AI provider configuration status endpoint (never exposes secrets)."""

from fastapi import APIRouter

from app.services.ai_provider import AIProviderClient

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/health")
async def health_check() -> dict:
    """Return backend health and AI provider readiness."""
    client = AIProviderClient()
    configured, message = client.check_configuration()
    return {
        "status": "ok",
        "ai_provider": client.provider_name,
        "ai_model": client.model_name,
        "ai_configured": configured,
        "ai_message": message,
    }
