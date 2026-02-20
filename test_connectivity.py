import httpx
import asyncio

async def test_servers():
    async with httpx.AsyncClient(timeout=5.0) as client:
        print("--- Testing Backend (Port 8000) ---")
        try:
            # Backend might not have / but it should have /user/login or similar
            # Let's try to hit / just in case, or a known endpoint
            resp = await client.get("http://localhost:8000/")
            print(f"Backend Root: {resp.status_code}")
        except Exception as e:
            print(f"Backend Root Error: {e}")

        print("\n--- Testing Binding (Port 8100) ---")
        try:
            resp = await client.get("http://localhost:8100/")
            print(f"Binding Root: {resp.status_code}")
            if resp.status_code == 200:
                print(f"Response: {resp.json()}")
        except Exception as e:
            print(f"Binding Root Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_servers())
