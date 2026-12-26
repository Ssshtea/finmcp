import asyncio
from types import SimpleNamespace as NS

import httpx
import openai
import pytest

from agent import llm


class Flaky:
    def __init__(self, failures, make_error):
        self.failures, self.make_error, self.calls = failures, make_error, 0
        self.chat = NS(completions=NS(create=self._create))

    async def _create(self, **kwargs):
        self.calls += 1
        if self.calls <= self.failures:
            raise self.make_error()
        return "ok"


def conn_error():
    return openai.APIConnectionError(request=httpx.Request("POST", "http://x"))


def bad_request():
    resp = httpx.Response(400, request=httpx.Request("POST", "http://x"))
    return openai.BadRequestError("bad", response=resp, body=None)


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    async def fake_sleep(_):
        return None
    monkeypatch.setattr(llm.asyncio, "sleep", fake_sleep)


def test_retries_network_errors_then_succeeds():
    client = Flaky(2, conn_error)
    assert asyncio.run(llm.chat(client, "m", messages=[])) == "ok"
    assert client.calls == 3


def test_gives_up_after_four_attempts():
    client = Flaky(10, conn_error)
    with pytest.raises(openai.APIConnectionError):
        asyncio.run(llm.chat(client, "m", messages=[]))
    assert client.calls == 4


def test_does_not_retry_bad_requests():
    client = Flaky(10, bad_request)
    with pytest.raises(openai.BadRequestError):
        asyncio.run(llm.chat(client, "m", messages=[]))
    assert client.calls == 1