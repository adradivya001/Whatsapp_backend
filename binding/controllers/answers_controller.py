# binding/controllers/answers_controller.py
"""
Handles the user-answers endpoint:
  - POST /user/answers
"""

from fastapi import APIRouter, HTTPException
from binding.schemas.chat_schemas import UserAnswersRequest
from binding.services import get_backend_client

router = APIRouter()
backend_client = get_backend_client()


# ──────────────────────────────────────────────
# POST /user/answers
# ──────────────────────────────────────────────
@router.post("/user/answers")
async def save_user_answers(req: UserAnswersRequest):
    """Forward user answers to backend for storage."""
    try:
        response = await backend_client.save_answers(req)
        return response
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Backend communication error: {str(e)}"
        )
