import asyncio
import json
from types import SimpleNamespace as NS

from agent.agent import MAX_HISTORY_MESSAGES, Agent


def tool_call(name, args, cid="c1", extra=None):
    raw = args if isinstance(args, str) else json.dumps(args)
    return NS(id=cid, function=NS(name=name, arguments=raw), model_extra=extra or {})


def reply(content=None, calls=None):
    msg = NS(content=content, tool_calls=calls)
    return NS(choices=[NS(message=msg)], usage=NS(prompt_tokens=10, completion_tokens=5))


class FakeClient:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []
        self.chat = NS(completions=NS(create=self._create))

    async def _create(self, **kwargs):
        # copy the messages: the agent keeps appending to the same list
        self.requests.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.replies.pop(0)


class FakeBridge:
    def __init__(self, results=None):
        self.results = results or {}
        self.calls = []

    async def call(self, name, args):
        self.calls.append((name, args))
        return self.results.get(name, ("Error: unknown tool", True))


def make_agent(replies, results=None, max_steps=6):
    client, bridge = FakeClient(replies), FakeBridge(results)
    return Agent(client, "fake-model", bridge, [], "", max_steps), client, bridge


def ask(agent, question):
    return asyncio.run(agent.ask(question))


def test_plain_answer_without_tools():
    agent, _, bridge = make_agent([reply("Hello!")])
    res = ask(agent, "hi")
    assert res.answer == "Hello!"
    assert res.steps == 1 and res.tool_calls == [] and bridge.calls == []


def test_tool_then_answer():
    agent, client, bridge = make_agent(
        [reply(calls=[tool_call("monthly_summary", {"month": "2026-10"})]),
         reply("You spent Rs 59,085.75.")],
        {"monthly_summary": ('{"total_spend": 59085.75}', False)},
    )
    res = ask(agent, "October?")
    assert bridge.calls == [("monthly_summary", {"month": "2026-10"})]
    assert res.answer == "You spent Rs 59,085.75."
    assert res.steps == 2 and res.tool_calls[0].name == "monthly_summary"
    sent = client.requests[1]["messages"]
    assert sent[-1]["role"] == "tool" and sent[-1]["tool_call_id"] == "c1"
    assert "59085.75" in sent[-1]["content"]


def test_step_limit_stops_a_looping_model():
    loop = [reply(calls=[tool_call("find_anomalies", {}, cid=f"c{i}")]) for i in range(3)]
    agent, _, _ = make_agent(loop, {"find_anomalies": ("{}", False)}, max_steps=3)
    res = ask(agent, "loop forever")
    assert res.hit_step_limit and res.steps == 3
    assert "3 steps" in res.answer


def test_bad_json_arguments_become_a_tool_error():
    agent, client, bridge = make_agent(
        [reply(calls=[tool_call("monthly_summary", "not json")]), reply("Sorry.")]
    )
    res = ask(agent, "x")
    assert bridge.calls == []  # the tool was never run
    assert res.tool_calls[0].is_error
    assert client.requests[1]["messages"][-1]["content"].startswith("Error")


def test_tool_errors_are_passed_back_and_flagged():
    agent, client, _ = make_agent(
        [reply(calls=[tool_call("monthly_summary", {"month": "October"})]), reply("Retrying.")],
        {"monthly_summary": ("Error executing tool: month must look like 'YYYY-MM'", True)},
    )
    res = ask(agent, "x")
    assert res.tool_calls[0].is_error
    assert "YYYY-MM" in client.requests[1]["messages"][-1]["content"]


def test_none_arguments_are_dropped():
    agent, _, bridge = make_agent(
        [reply(calls=[tool_call("search_transactions", {"limit": None, "keyword": "x"})]),
         reply("done")],
        {"search_transactions": ("[]", False)},
    )
    ask(agent, "x")
    assert bridge.calls[0][1] == {"keyword": "x"}


def test_long_tool_output_is_truncated():
    agent, client, _ = make_agent(
        [reply(calls=[tool_call("search_transactions", {})]), reply("ok")],
        {"search_transactions": ("x" * 50000, False)},
    )
    ask(agent, "x")
    content = client.requests[1]["messages"][-1]["content"]
    assert len(content) < 7000 and "truncated" in content


def test_memory_keeps_answers_but_not_tool_traffic():
    agent, client, _ = make_agent(
        [reply(calls=[tool_call("find_anomalies", {})]), reply("Found one."), reply("Second.")],
        {"find_anomalies": ("{}", False)},
    )
    ask(agent, "first question")
    ask(agent, "follow up")
    roles = [m["role"] for m in client.requests[2]["messages"]]
    assert roles == ["system", "user", "assistant", "user"]
    assert client.requests[2]["messages"][2]["content"] == "Found one."


def test_memory_is_trimmed_and_reset_clears_it():
    agent, _, _ = make_agent([reply("a") for _ in range(15)])
    for i in range(15):
        ask(agent, f"q{i}")
    assert len(agent.history) == MAX_HISTORY_MESSAGES
    assert agent.history[0]["role"] == "user"
    agent.reset()
    assert agent.history == []


def test_gemini_thought_signature_is_echoed_back():
    extra = {"extra_content": {"google": {"thought_signature": "abc123"}}}
    agent, client, _ = make_agent(
        [reply(calls=[tool_call("find_anomalies", {}, extra=extra)]), reply("done")],
        {"find_anomalies": ("{}", False)},
    )
    ask(agent, "x")
    assistant = client.requests[1]["messages"][-2]
    assert assistant["tool_calls"][0]["extra_content"] == extra["extra_content"]


def test_missing_call_id_gets_a_matching_fallback():
    agent, client, _ = make_agent(
        [reply(calls=[tool_call("find_anomalies", {}, cid="")]), reply("done")],
        {"find_anomalies": ("{}", False)},
    )
    ask(agent, "x")
    msgs = client.requests[1]["messages"]
    call_id = msgs[-2]["tool_calls"][0]["id"]
    assert call_id and msgs[-1]["tool_call_id"] == call_id