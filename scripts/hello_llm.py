
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

# Provider configurations
PROVIDERS = {
    "gemini": (
    "https://generativelanguage.googleapis.com/v1beta/openai/",
    "GEMINI_API_KEY",
    "gemini-3.5-flash-lite"
   ),
    "groq": (
        "https://api.groq.com/openai/v1",
        "GROQ_API_KEY",
        "openai/gpt-oss-120b"
    ),
}

# Select provider from .env
name = os.getenv("LLM_PROVIDER", "gemini").lower()

if name not in PROVIDERS:
    raise ValueError(f"Unknown LLM_PROVIDER: {name}")

base_url, key_var, model = PROVIDERS[name]

api_key = os.getenv(key_var)

if not api_key:
    raise ValueError(f"Missing {key_var} in .env file")

client = OpenAI(
    base_url=base_url,
    api_key=api_key
)

print(f"Provider: {name}")
print(f"Model: {model}")

# Test 1: Plain chat
print("\n--- Test 1: Plain Chat ---")

resp = client.chat.completions.create(
    model=model,
    max_tokens=100,
    messages=[
        {
            "role": "user",
            "content": "Say hello in one sentence."
        }
    ],
)

print("Response:", resp.choices[0].message.content)
print("Usage:", resp.usage)


# Test 2: Tool calling
print("\n--- Test 2: Tool Calling ---")

tools = [
    {
        "type": "function",
        "function": {
            "name": "monthly_summary",
            "description": "Total income and spending for one month.",
            "parameters": {
                "type": "object",
                "properties": {
                    "month": {
                        "type": "string",
                        "description": "YYYY-MM"
                    }
                },
                "required": ["month"],
            },
        },
    }
]

resp = client.chat.completions.create(
    model=model,
    messages=[
        {
            "role": "user",
            "content": "How much did I spend in October 2026?"
        }
    ],
    tools=tools,
)

message = resp.choices[0].message

print("Tool calls:", message.tool_calls)
print("Response:", message.content)
