import asyncio
import os

import openai
from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()

PROVIDERS = {
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/",
               "GEMINI_API_KEY", "gemini-2.5-flash-lite"),
    "groq": ("https://api.groq.com/openai/v1",
             "GROQ_API_KEY", "openai/gpt-oss-120b"),  # CHANGE 1: working default
}


def make_client():
    """Pick the provider from LLM_PROVIDER in .env. Returns (client, model, name)."""
    name = os.getenv("LLM_PROVIDER", "gemini")
    base_url, key_var, default_model = PROVIDERS[name]
    model = os.getenv(f"{name.upper()}_MODEL", default_model)  # CHANGE 2: per-provider
    return AsyncOpenAI(base_url=base_url, api_key=os.environ[key_var],
                       timeout=90.0, max_retries=1), model, name


RETRYABLE = (openai.RateLimitError, openai.APIConnectionError,
             openai.APITimeoutError, openai.InternalServerError)


async def chat(client, model, **kwargs):
    """One chat call that waits and retries on rate limits, network blips, and 5xx errors."""
    for attempt in range(4):
        try:
            return await client.chat.completions.create(model=model, **kwargs)
        except RETRYABLE as e:
            if attempt == 3:
                raise
            wait = 5 * 3 ** attempt  # 5s, 15s, 45s
            print(f"  {type(e).__name__}, waiting {wait}s...")
            await asyncio.sleep(wait)