import json
from dataclasses import dataclass, field

from agent.llm import chat

MAX_STEPS = 6              # model calls per question before we give up
MAX_TOOL_CHARS = 6000      # longest tool result we send back to the model
MAX_HISTORY_MESSAGES = 20  # 10 question/answer pairs of memory
MAX_OUTPUT_TOKENS = 2000   # reasoning models spend tokens thinking, so keep this generous

SYSTEM_PROMPT = """You are FinMCP, a read-only personal finance assistant for one user's bank statement.

Rules:
- Use the tools to get facts. Never guess or work out figures from memory: every number in your answer must come from a tool result.
- Amounts are in Indian rupees. Write them like Rs 1,234.50.
- If a tool returns an error, read the message, fix your call, and try again. If the data does not exist, say so plainly instead of estimating.
- You can only read data. If asked to change, cancel, or delete anything, explain that you cannot, and offer what you can do instead.
- If a question is unrelated to the user's finances, answer it briefly without tools.
- Keep answers short and concrete: lead with the answer, then the key numbers."""


@dataclass
class ToolTrace:
    name: str
    args: dict
    is_error: bool
    result_chars: int
    result: str = ""


@dataclass
class AgentResult:
    answer: str = ""
    tool_calls: list = field(default_factory=list)
    steps: int = 0
    hit_step_limit: bool = False
    prompt_tokens: int = 0
    completion_tokens: int = 0


def _call_id(call, step, index):
    return call.id or f"call_{step}_{index}"  # some providers send empty ids


def _assistant_message(msg, step):
    """Rebuild the assistant message from a response so we can send it back."""
    calls = []
    for i, call in enumerate(msg.tool_calls):
        entry = {
            "id": _call_id(call, step, i),
            "type": "function",
            "function": {"name": call.function.name,
                         "arguments": call.function.arguments or "{}"},
        }
        # Gemini 3 needs its thought signature echoed back unchanged
        extra = (getattr(call, "model_extra", None) or {}).get("extra_content")
        if extra:
            entry["extra_content"] = extra
        calls.append(entry)
    return {"role": "assistant", "content": msg.content or "", "tool_calls": calls}


class Agent:
    def __init__(self, client, model, bridge, tools, info, max_steps=MAX_STEPS):
        self.client = client
        self.model = model
        self.bridge = bridge
        self.tools = tools
        self.max_steps = max_steps
        self.system = {"role": "system", "content": SYSTEM_PROMPT + "\n\n" + info}
        self.history = []

    def reset(self):
        self.history = []

    async def ask(self, question):
        messages = [self.system, *self.history, {"role": "user", "content": question}]
        result = AgentResult()

        for step in range(1, self.max_steps + 1):
            result.steps = step
            resp = await chat(
                self.client, self.model, messages=messages, tools=self.tools,
                tool_choice="auto", max_tokens=MAX_OUTPUT_TOKENS,
            )
            usage = getattr(resp, "usage", None)
            if usage:
                result.prompt_tokens += getattr(usage, "prompt_tokens", 0) or 0
                result.completion_tokens += getattr(usage, "completion_tokens", 0) or 0

            msg = resp.choices[0].message
            calls = msg.tool_calls or []
            if not calls:  # the model is done
                result.answer = (msg.content or "").strip() or "(The model returned an empty answer.)"
                break

            messages.append(_assistant_message(msg, step))
            for i, call in enumerate(calls):
                name, args, text, is_error = await self._run_tool(call)
                result.tool_calls.append(ToolTrace(name, args, is_error, len(text), text))
                messages.append({
                    "role": "tool",
                    "tool_call_id": _call_id(call, step, i),
                    "name": name,
                    "content": text,
                })
        else:  # the loop never hit `break`: the model kept calling tools
            result.hit_step_limit = True
            result.answer = (
                f"I couldn't finish within {self.max_steps} steps. "
                "Try asking a narrower question."
            )

        self._remember(question, result.answer)
        return result

    async def _run_tool(self, call):
        """Run one tool call. Never raises: problems become text the model can read."""
        name = call.function.name
        try:
            args = json.loads(call.function.arguments or "{}")
            if not isinstance(args, dict):
                raise ValueError("not an object")
        except ValueError:
            return name, {}, "Error: tool arguments must be a JSON object.", True

        args = {k: v for k, v in args.items() if v is not None}  # None means "not given"
        try:
            text, is_error = await self.bridge.call(name, args)
        except Exception as e:  # unknown tool, broken server connection
            return name, args, f"Error calling tool: {e}", True

        text = text or "(no output)"
        if len(text) > MAX_TOOL_CHARS:
            text = text[:MAX_TOOL_CHARS] + "\n...[truncated; ask for a narrower query]"
        return name, args, text, is_error

    def _remember(self, question, answer):
        # Keep only the question and final answer, not the tool traffic.
        self.history += [{"role": "user", "content": question},
                         {"role": "assistant", "content": answer}]
        self.history = self.history[-MAX_HISTORY_MESSAGES:]