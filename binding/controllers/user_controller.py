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
from modules.user_profile import (
    create_user,
    login_user,
    update_relation,
    update_preferred_language,
)

router = APIRouter()


# ──────────────────────────────────────────────
# POST /user/register
# ──────────────────────────────────────────────
@router.post("/user/register")
def register_user(req: RegisterRequest):
    try:
        user_row = create_user(
            name=req.name,
            email=req.email,
            phone_number=req.phone_number,
            password=req.password,
            role=req.role,
            preferred_language=req.preferred_language,
            relation=req.user_relation,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    user_id = user_row.get("user_id")
    return {"status": "success", "user_id": user_id, "user": user_row}


# ──────────────────────────────────────────────
# POST /user/login
# ──────────────────────────────────────────────
@router.post("/user/login")
def login(req: LoginRequest):
    """Authenticate user with email and password."""
    if not req.email or not req.password:
        raise HTTPException(status_code=400, detail="email and password are required")

    try:
        user = login_user(req.email, req.password)

        if user is None:
            raise HTTPException(status_code=401, detail="Invalid email or password")

        return {
            "status": "success",
            "user_id": user.get("user_id"),
            "user": user,
        }

    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ──────────────────────────────────────────────
# POST /user/relation
# ──────────────────────────────────────────────
@router.post("/user/relation")
def set_user_relation(req: UpdateRelationRequest):
    if not req.user_id or not req.relation:
        raise HTTPException(status_code=400, detail="user_id and relation are required")

    try:
        update_relation(req.user_id, req.relation)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"status": "success"}


# ──────────────────────────────────────────────
# POST /user/preferred-language
# ──────────────────────────────────────────────
@router.post("/user/preferred-language")
def set_user_preferred_language(req: UpdatePreferredLanguageRequest):
    if not req.user_id or not req.preferred_language:
        raise HTTPException(
            status_code=400, detail="user_id and preferred_language are required"
        )

    try:
        update_preferred_language(req.user_id, req.preferred_language)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"status": "success"}
