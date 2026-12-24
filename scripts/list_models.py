import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402
from openai import OpenAI  # noqa: E402

from agent.llm import PROVIDERS  # noqa: E402

load_dotenv()
name = os.getenv("LLM_PROVIDER", "gemini")
base_url, key_var, _ = PROVIDERS[name]
client = OpenAI(base_url=base_url, api_key=os.environ[key_var])

print(f"Models for {name}:")
for m in sorted(client.models.list().data, key=lambda m: m.id):
    print(" ", m.id)