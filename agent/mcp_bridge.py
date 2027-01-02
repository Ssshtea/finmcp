import sys
import os
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.stdio import get_default_environment
from pydantic import AnyUrl

SERVER = str(Path(__file__).resolve().parent.parent / "server.py")


def clean_schema(schema):
    """Flatten an MCP tool schema so stricter providers accept it."""
    if isinstance(schema, list):
        return [clean_schema(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    out = {}
    for key, value in schema.items():
        if key in ("title", "default"):
            continue
        if key == "properties":
            out[key] = {name: clean_schema(sub) for name, sub in value.items()}
        else:
            out[key] = clean_schema(value)
    options = out.get("anyOf")
    if options:
        non_null = [o for o in options if o.get("type") != "null"]
        if len(non_null) == 1:  # "optional string" -> plain string
            del out["anyOf"]
            out = {**non_null[0], **out}
    return out


def filter_args(args, allowed):
    """Drop arguments the tool doesn't declare (models sometimes invent them)."""
    if allowed is None:
        return args
    return {k: v for k, v in args.items() if k in allowed}


class MCPBridge:
    """Starts our MCP server as a subprocess and talks to it as a client."""

    def __init__(self, env=None):
        self.env = env  # extra environment variables for the server, e.g. FINMCP_DB

    async def __aenter__(self):
        self._stack = AsyncExitStack()
        self._allowed = {}
        extra = dict(self.env or {})
        if "FINMCP_DEFENSES" in os.environ:
            extra.setdefault("FINMCP_DEFENSES", os.environ["FINMCP_DEFENSES"])
        env = {**get_default_environment(), **extra} if extra else None
        params = StdioServerParameters(command=sys.executable, args=[SERVER], env=env)
        read, write = await self._stack.enter_async_context(stdio_client(params))
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    async def openai_tools(self):
        """MCP tool definitions converted to the OpenAI function-calling format."""
        listed = await self.session.list_tools()
        # CHANGE B: remember which arguments each tool really accepts
        self._allowed = {
            t.name: set(t.inputSchema.get("properties", {})) for t in listed.tools
        }
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description or "",
                    "parameters": clean_schema(t.inputSchema),
                },
            }
            for t in listed.tools
        ]

    async def call(self, name, args):
        """Run one tool. Returns (text, is_error)."""
        args = filter_args(args, self._allowed.get(name))  # CHANGE C: use the filter
        result = await self.session.call_tool(name, args)
        text = "\n".join(b.text for b in result.content if hasattr(b, "text"))
        return text, result.isError

    async def read_info(self):
        res = await self.session.read_resource(AnyUrl("finmcp://info"))
        return res.contents[0].text