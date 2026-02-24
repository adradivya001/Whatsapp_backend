# binding/controllers/chat_controller.py
"""
Handles:
  - GET  /           (health check)
  - POST /sakhi/chat (full chat flow: forwarding to backend)
"""

from fastapi import APIRouter, HTTPException
from binding.schemas.chat_schemas import ChatRequest
from binding.services import get_backend_client

router = APIRouter()
backend_client = get_backend_client()


# ──────────────────────────────────────────────
# GET / (Health Check)
# ──────────────────────────────────────────────
@router.get("/")
def home():
    return {"message": "Sakhi API working!"}


# ──────────────────────────────────────────────
# POST /sakhi/chat
# ──────────────────────────────────────────────
@router.post("/sakhi/chat")
async def sakhi_chat(req: ChatRequest):
    """
    1. Receive request from frontend
    2. Validate via ChatRequest (Pydantic)
    3. Forward to backend service
    4. Return backend response to frontend
    """
    try:
        response = await backend_client.chat(req)
        # Compatibility mapping for tester: Sakhi returns 'reply', tester expects 'message'
        if "reply" in response and "message" not in response:
            response["message"] = response["reply"]
        return response
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Backend communication error: {str(e)}"
        )
