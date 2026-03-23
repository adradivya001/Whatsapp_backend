import traceback
import asyncio
from modules.slm_client import SLMClient

async def t():
  try:
    c = SLMClient()
    r = await c.generate_chat('Hi Sakhi', [], target_lang='en')
    print('OK:', r)
  except Exception:
    traceback.print_exc()

if __name__ == '__main__':
    asyncio.run(t())
