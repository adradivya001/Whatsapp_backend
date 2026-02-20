import httpx
import asyncio

async def test_chat():
    url = "http://localhost:8100/sakhi/chat"
    payload = {
        "message": "hello",
        "phone_number": "9999999999"
    }
    print(f"Testing {url} with payload {payload}")
    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            resp = await client.post(url, json=payload)
            print(f"Status: {resp.status_code}")
            print(f"Response: {resp.text}")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test_chat())
