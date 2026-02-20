# interactive_latency_test.py
import httpx
import asyncio
import time
import sys

async def main():
    url = "http://localhost:8100/sakhi/chat"
    phone = "9999999999"
    lang = "English"

    print("\n" + "="*50)
    print("🚀 SAKHI MANUAL LATENCY TESTER")
    print("="*50)
    print(f"Target: {url}")
    print("Type 'exit' to stop the test.\n")

    # Use a persistent client for the session to mimic correct behavior
    async with httpx.AsyncClient(timeout=90.0) as client:
        while True:
            try:
                user_input = input("Enter message: ").strip()
                if not user_input:
                    continue
                if user_input.lower() in ['exit', 'quit']:
                    print("\nTest terminated.")
                    break

                print("\b" + "⏳ Waiting for response...", end="", flush=True)
                
                start_time = time.time()
                response = await client.post(url, json={
                    "message": user_input,
                    "phone_number": phone,
                    "language": lang
                })
                end_time = time.time()
                
                # Clear the "Waiting" line
                print("\r" + " " * 40 + "\r", end="", flush=True)

                latency_ms = (end_time - start_time) * 1000
                
                if response.status_code == 200:
                    data = response.json()
                    message = data.get("message", "N/A")
                    route = data.get("route", "N/A")
                    intent = data.get("intent", "N/A")
                    
                    print(f"✅ Response Received in {latency_ms:.2f}ms")
                    print(f"👉 Route: {route}")
                    print(f"👉 Intent: {intent}")
                    print(f"💬 Answer: {message}")
                else:
                    print(f"❌ Error {response.status_code}: {response.text}")
                
                print("-" * 50)

            except EOFError:
                break
            except KeyboardInterrupt:
                print("\nTest terminated.")
                break
            except Exception as e:
                print(f"\n❌ Client Error: {e}")
                print("-" * 50)

if __name__ == "__main__":
    asyncio.run(main())
