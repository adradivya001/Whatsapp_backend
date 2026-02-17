# binding/controllers/answers_controller.py
"""
Handles the user-answers endpoint:
  - POST /user/answers
"""

from fastapi import APIRouter, HTTPException

from binding.schemas.chat_schemas import UserAnswersRequest
from modules.user_answers import save_bulk_answers

router = APIRouter()


# ──────────────────────────────────────────────
# POST /user/answers
# ──────────────────────────────────────────────
@router.post("/user/answers")
def save_user_answers(req: UserAnswersRequest):
    if not req.user_id:
        raise HTTPException(status_code=400, detail="user_id is required")
    if not req.answers:
        raise HTTPException(status_code=400, detail="answers cannot be empty")

    for ans in req.answers:
        if not ans.question_key:
            raise HTTPException(
                status_code=400, detail="question_key is required for each answer"
            )
        if not ans.selected_options:
            raise HTTPException(
                status_code=400,
                detail="selected_options must be non-empty for each answer",
            )

    try:
        saved_count, _ = save_bulk_answers(
            user_id=req.user_id,
            answers=[a.dict() for a in req.answers],
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {"status": "success", "saved": saved_count}
