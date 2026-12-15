import json
import logging

import httpx
import pytest
from pydantic import BaseModel

from backend.llm import get_llm

KEYS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "LLM_MODEL")


class Answer(BaseModel):
    markdown: str
    score: int


ANSWER = {"markdown": "Hello", "score": 3}


@pytest.fixture
def env(monkeypatch):
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)
    return monkeypatch


def llm_with(response: httpx.Response):
    calls: list[httpx.Request] = []

    def handler(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        return response
    return get_llm(client=httpx.Client(transport=httpx.MockTransport(handler))), calls


def test_no_keys_means_no_llm(env):
    assert get_llm() is None


def test_anthropic_request_and_reply(env):
    env.setenv("ANTHROPIC_API_KEY", "sk-ant")
    llm, calls = llm_with(httpx.Response(200, json={"content": [{"type": "text", "text": json.dumps(ANSWER)}]}))
    assert llm("Be brief.", "Write it.", Answer) == Answer(**ANSWER)
    req = calls[0]
    body = json.loads(req.content)
    assert str(req.url) == "https://api.anthropic.com/v1/messages"
    assert (req.headers["x-api-key"], req.headers["anthropic-version"]) == ("sk-ant", "2023-06-01")
    assert body["model"] == "claude-sonnet-5-5" and body["max_tokens"] > 0
    assert body["messages"] == [{"role": "user", "content": "Write it."}]
    assert body["system"].startswith("Be brief.") and '"score"' in body["system"]


def test_openai_request_and_reply(env):
    env.setenv("OPENAI_API_KEY", "sk-oai")
    llm, calls = llm_with(httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(ANSWER)}}]}))
    assert llm("Be brief.", "Write it.", Answer) == Answer(**ANSWER)
    req = calls[0]
    body = json.loads(req.content)
    assert str(req.url) == "https://api.openai.com/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-oai"
    assert body["response_format"] == {"type": "json_object"}
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert '"score"' in body["messages"][0]["content"] and body["messages"][1]["content"] == "Write it."


def test_gemini_request_and_reply_keeps_key_out_of_url(env):
    env.setenv("GEMINI_API_KEY", "g-key")
    env.setenv("LLM_MODEL", "gemini-custom")
    reply = {"candidates": [{"content": {"parts": [{"text": json.dumps(ANSWER)}]}}]}
    llm, calls = llm_with(httpx.Response(200, json=reply))
    assert llm("Be brief.", "Write it.", Answer) == Answer(**ANSWER)
    req = calls[0]
    body = json.loads(req.content)
    assert str(req.url) == "https://generativelanguage.googleapis.com/v1beta/models/gemini-custom:generateContent"
    assert req.headers["x-goog-api-key"] == "g-key" and "g-key" not in str(req.url)
    assert body["generationConfig"] == {"responseMimeType": "application/json"}
    assert body["contents"] == [{"role": "user", "parts": [{"text": "Write it."}]}]
    assert '"score"' in body["systemInstruction"]["parts"][0]["text"]


def test_anthropic_wins_when_several_keys_are_set(env):
    env.setenv("GEMINI_API_KEY", "g-key")
    env.setenv("ANTHROPIC_API_KEY", "sk-ant")
    llm, calls = llm_with(httpx.Response(200, json={"content": [{"type": "text", "text": json.dumps(ANSWER)}]}))
    llm("s", "u", Answer)
    assert calls[0].url.host == "api.anthropic.com"


def test_json_wrapped_in_prose_and_fences_still_parses(env):
    env.setenv("ANTHROPIC_API_KEY", "sk-ant")
    text = f"Here you go:\n```json\n{json.dumps(ANSWER)}\n```\nDone."
    llm, _ = llm_with(httpx.Response(200, json={"content": [{"type": "text", "text": text}]}))
    assert llm("s", "u", Answer) == Answer(**ANSWER)


@pytest.mark.parametrize("response", [
    httpx.Response(500, json={"error": "boom"}),
    httpx.Response(401, json={"error": "bad key"}),
    httpx.Response(200, json={"choices": []}),
    httpx.Response(200, json={"choices": [{"message": {"content": "no json here"}}]}),
    httpx.Response(200, json={"choices": [{"message": {"content": '{"markdown": "x"}'}}]}),
    httpx.Response(200, text="not json at all"),
])
def test_failures_return_none_and_never_log_the_key(env, caplog, response):
    env.setenv("OPENAI_API_KEY", "sk-secret-123")
    llm, _ = llm_with(response)
    with caplog.at_level(logging.WARNING, logger="backend.llm"):
        assert llm("s", "u", Answer) is None
    assert caplog.records and "sk-secret-123" not in caplog.text


def test_network_error_returns_none(env):
    env.setenv("ANTHROPIC_API_KEY", "sk-ant")

    def handler(req):
        raise httpx.ConnectError("unreachable", request=req)
    llm = get_llm(client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert llm("s", "u", Answer) is None
