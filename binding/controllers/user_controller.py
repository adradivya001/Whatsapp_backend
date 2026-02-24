# binding/controllers/user_controller.py
"""
Handles all user-related endpoints:
  - POST /user/register
  - POST /user/login
  - POST /user/relation
  - POST /user/preferred-language
"""

from fastapi import APIRouter, HTTPException
from binding.schemas.user_schemas import (
    RegisterRequest,
    LoginRequest,
    UpdateRelationRequest,
    UpdatePreferredLanguageRequest,
)
from binding.services import get_backend_client

router = APIRouter()
backend_client = get_backend_client()


# ──────────────────────────────────────────────
# POST /user/register
# ──────────────────────────────────────────────
@router.post("/user/register")
async def register_user(req: RegisterRequest):
    try:
        response = await backend_client.register(req)
        return response
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Backend communication error: {str(e)}"
        )


# ──────────────────────────────────────────────
# POST /user/login
# ──────────────────────────────────────────────
@router.post("/user/login")
async def login(req: LoginRequest):
    """Authenticate user with email and password via backend."""
    try:
        response = await backend_client.login(req)
        return response
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Backend communication error: {str(e)}"
        )


# ──────────────────────────────────────────────
# POST /user/relation
# ──────────────────────────────────────────────
@router.post("/user/relation")
async def set_user_relation(req: UpdateRelationRequest):
    try:
        response = await backend_client.update_relation(req)
        return response
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Backend communication error: {str(e)}"
        )


# ──────────────────────────────────────────────
# POST /user/preferred-language
# ──────────────────────────────────────────────
@router.post("/user/preferred-language")
async def set_user_preferred_language(req: UpdatePreferredLanguageRequest):
    try:
        response = await backend_client.update_preferred_language(req)
        return response
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Backend communication error: {str(e)}"
        )
