# binding/api.py
"""
Central API router that aggregates all controller routers.
Import this into main.py and include it on the FastAPI app.
"""

from fastapi import APIRouter

from binding.controllers.user_controller import router as user_router
from binding.controllers.chat_controller import router as chat_router
from binding.controllers.answers_controller import router as answers_router

api_router = APIRouter()

# Include all feature routers
api_router.include_router(chat_router, tags=["Chat"])
api_router.include_router(user_router, tags=["User"])
api_router.include_router(answers_router, tags=["Answers"])
