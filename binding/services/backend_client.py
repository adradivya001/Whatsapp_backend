import os
import httpx
import time
from typing import Dict, Any, Optional
from binding.schemas.chat_schemas import ChatRequest, UserAnswersRequest
from binding.schemas.user_schemas import (
    RegisterRequest, 
    LoginRequest, 
    UpdateRelationRequest, 
    UpdatePreferredLanguageRequest
)

class BackendClient:
    def __init__(self, base_url: str = None):
        self.base_url = base_url or os.getenv("BACKEND_URL", "http://localhost:8000")
        self.timeout = float(os.getenv("SAKHI_API_TIMEOUT_MS", "60000")) / 1000.0
        self.client: Optional[httpx.AsyncClient] = None
        # Simple In-Memory Cache for Chat (10 minute TTL)
        self.chat_cache: Dict[str, Dict[str, Any]] = {}

    async def start(self):
        """Initialize the persistent persistent client."""
        if self.client is None:
            self.client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout,
                limits=httpx.Limits(max_connections=100, max_keepalive_connections=20)
            )

    async def stop(self):
        """Close the persistent client."""
        if self.client:
            await self.client.aclose()
            self.client = None

    async def _post(self, endpoint: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """Sends an optimized POST request using the shared client."""
        if self.client is None:
            await self.start()
        
        response = await self.client.post(endpoint, json=data)
        response.raise_for_status()
        return response.json()

    async def cache_get(self, key: str) -> Optional[Dict[str, Any]]:
        """Retrieve from cache if not expired."""
        if key in self.chat_cache:
            entry = self.chat_cache[key]
            if time.time() < entry["expiry"]:
                return entry["data"]
            del self.chat_cache[key]
        return None

    async def cache_set(self, key: str, data: Dict[str, Any], ttl: int = 600):
        """Store in cache with TTL."""
        self.chat_cache[key] = {
            "data": data,
            "expiry": time.time() + ttl
        }

    async def chat(self, req: ChatRequest) -> Dict[str, Any]:
        # Cache Key based on message and language (ignore user_id for generic cache)
        cache_key = f"{req.language}:{req.message.lower().strip()}"
        
        # Check cache first (Speed: < 1ms)
        cached_res = await self.cache_get(cache_key)
        if cached_res:
            return cached_res

        # Call backend if not cached (Speed: ~1000ms)
        data = req.dict(exclude_none=True)
        response = await self._post("/sakhi/chat", data)
        
        # Cache the response for 10 minutes
        await self.cache_set(cache_key, response)
        return response

    async def register(self, req: RegisterRequest) -> Dict[str, Any]:
        return await self._post("/user/register", req.dict(exclude_none=True))

    async def login(self, req: LoginRequest) -> Dict[str, Any]:
        return await self._post("/user/login", req.dict())

    async def save_answers(self, req: UserAnswersRequest) -> Dict[str, Any]:
        return await self._post("/user/answers", req.dict())

    async def update_relation(self, req: UpdateRelationRequest) -> Dict[str, Any]:
        return await self._post("/user/relation", req.dict())

    async def update_preferred_language(self, req: UpdatePreferredLanguageRequest) -> Dict[str, Any]:
        return await self._post("/user/preferred-language", req.dict())

_client = None

def get_backend_client() -> BackendClient:
    global _client
    if _client is None:
        _client = BackendClient()
    return _client
