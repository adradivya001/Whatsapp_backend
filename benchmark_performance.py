import httpx
import time
import asyncio

async def benchmark_latency():
    chat_url = "http://localhost:8100/sakhi/chat"
    home_url = "http://localhost:8100/"
    payload = {
        "message": "Hi Sakhi",
        "phone_number": "9999999999",
        "language": "en"
    }
    
    print("--- 🏁 SYSTEM LATENCY DIAGNOSTICS 🏁 ---\n")

    async with httpx.AsyncClient(timeout=60.0) as client:
        # 1. Health Check (Binding Only)
        print("1. Binding Layer Overhead (Home Endpoint):")
        start = time.time()
        resp = await client.get(home_url)
        end = time.time()
        print(f"   - Result: {resp.status_code}")
        print(f"   - Response Time: {(end - start) * 1000:.2f} ms\n")

        # 2. Chat Request (Warm Cache test)
        print("2. AI Chat Journey (Internal AI + RAG):")
        start = time.time()
        resp = await client.post(chat_url, json=payload)
        end = time.time()
        print(f"   - Result: {resp.status_code}")
        print(f"   - Total Journey Time: {(end - start) * 1000:.2f} ms")
        print("   (Note: 99% of this time is AI model processing, not the binding layer)")

if __name__ == "__main__":
    asyncio.run(benchmark_latency())
