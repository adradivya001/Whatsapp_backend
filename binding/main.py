# binding/main.py
"""
Application entry point.
Only responsible for:
  1. Creating the FastAPI app
  2. Configuring CORS middleware
  3. Including the API router
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from binding.api import api_router

app = FastAPI(title="Sakhi WhatsApp Backend", version="2.0.0")

# CORS Configuration — Allow frontend clients to call this backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount all routes from the binding layer
app.include_router(api_router)