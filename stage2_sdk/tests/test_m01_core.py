import pytest

from agentkit.errors import LLMError
from agentkit.llm import BaseLLM, OpenAICompatLLM
from agentkit.retry import RetryPolicy, is_retryable
from agentkit.types import Message, Response, ToolCall, Usage

pytestmark = pytest.mark.m1

OK = {
    "model": "m",
    "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "hello"}}],
    "usage": {"prompt_tokens": 3, "completion_tokens": 1},
}


class FakeTransport:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def __call__(self, url, headers, body, timeout):
        self.calls.append({"url": url, "headers": headers, "body": body, "timeout": timeout})
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


# ---------------------------------------------------------------- types
def test_toolcall_roundtrip():
    tc = ToolCall("c1", "add", {"a": 1})
    raw = tc.to_openai()
    assert raw == {"id": "c1", "type": "function", "function": {"name": "add", "arguments": '{"a": 1}'}}
    assert ToolCall.from_openai(raw) == tc


def test_toolcall_from_openai_variants():
    assert ToolCall.from_openai({"id": "x", "function": {"name": "f", "arguments": {"a": 1}}}).arguments == {"a": 1}
    tc = ToolCall.from_openai({"function": {"name": "f"}})
    assert tc.arguments == {} and tc.id == "call_f"


def test_message_to_openai_omits_empty_fields():
    assert Message.user("hi").to_openai() == {"role": "user", "content": "hi"}
    assert Message.assistant(None, [ToolCall("c1", "f", {})]).to_openai()["tool_calls"][0]["id"] == "c1"
    assert Message.tool("42", "c1").to_openai() == {"role": "tool", "content": "42", "tool_call_id": "c1"}


def test_usage_add_and_total():
    u = Usage(10, 5) + Usage(1, 2)
    assert (u.prompt_tokens, u.completion_tokens, u.total) == (11, 7, 18)


def test_response_to_message():
    m = Response(content="hi", tool_calls=[ToolCall("c", "f", {})]).to_message()
    assert m.role == "assistant" and m.content == "hi" and m.tool_calls[0].name == "f"


# ---------------------------------------------------------------- llm client (pure parts)
def test_build_body_merges_defaults_and_params():
    llm = OpenAICompatLLM("m", temperature=0.2, max_tokens=50)
    body = llm.build_body([Message.user("x")], temperature=0.9)
    assert body == {"model": "m", "messages": [{"role": "user", "content": "x"}], "temperature": 0.9, "max_tokens": 50}


def test_build_body_tools_and_think():
    assert "tools" not in OpenAICompatLLM("m").build_body([], tools=[])
    assert OpenAICompatLLM("m").build_body([], tools=[{"t": 1}])["tools"] == [{"t": 1}]
    assert OpenAICompatLLM("m", think=True).build_body([])["reasoning_effort"] == "medium"
    assert OpenAICompatLLM("m", think=False).build_body([])["reasoning_effort"] == "none"
    assert "reasoning_effort" not in OpenAICompatLLM("m").build_body([])


def test_parse_response_reads_all_tool_calls():
    data = {
        "model": "m",
        "choices": [{"finish_reason": "tool_calls", "message": {"content": None, "reasoning_content": "hmm", "tool_calls": [
            {"id": "a", "type": "function", "function": {"name": "f", "arguments": "{}"}},
            {"id": "b", "type": "function", "function": {"name": "g", "arguments": '{"x": 2}'}},
        ]}}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 2},
    }
    r = OpenAICompatLLM("m").parse_response(data)
    assert [t.name for t in r.tool_calls] == ["f", "g"] and r.tool_calls[1].arguments == {"x": 2}
    assert r.reasoning == "hmm" and r.usage.total == 7 and r.finish_reason == "tool_calls" and r.model == "m"


def test_parse_response_missing_usage():
    r = OpenAICompatLLM("m").parse_response({"choices": [{"message": {"content": "x"}}]})
    assert r.usage == Usage() and r.content == "x" and r.tool_calls == []


def test_sse_parsing():
    p = OpenAICompatLLM.parse_sse_line
    assert p('data: {"choices":[{"delta":{"content":"Hel"}}]}') == "Hel"
    assert p("data: [DONE]") is None and p("") is None and p(": keep-alive") is None
    assert p('data: {"choices":[{"delta":{}}]}') is None


# ---------------------------------------------------------------- llm client (I/O through transport)
def test_generate_uses_transport():
    t = FakeTransport([OK])
    llm = OpenAICompatLLM("m", base_url="http://h/v1/", api_key="k", timeout=5, transport=t)
    assert llm.generate([Message.user("hi")]).content == "hello"
    call = t.calls[0]
    assert call["url"] == "http://h/v1/chat/completions"
    assert call["headers"]["Authorization"] == "Bearer k" and call["timeout"] == 5
    assert call["body"]["messages"] == [{"role": "user", "content": "hi"}]


def test_satisfies_protocol():
    assert isinstance(OpenAICompatLLM("m"), BaseLLM)


def test_from_env(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "env-model")
    monkeypatch.setenv("LLM_BASE_URL", "http://e/v1")
    llm = OpenAICompatLLM.from_env()
    assert llm.model == "env-model" and llm.base_url == "http://e/v1"
    assert OpenAICompatLLM.from_env(model="o").model == "o"


# ---------------------------------------------------------------- retries
def test_is_retryable():
    assert is_retryable(LLMError("x", status=429)) and is_retryable(LLMError("x", status=503))
    assert is_retryable(LLMError("network down")) and is_retryable(TimeoutError())
    assert not is_retryable(LLMError("bad", status=400)) and not is_retryable(ValueError())


def test_retry_policy_backoff():
    sleeps, attempts = [], []

    def flaky():
        attempts.append(1)
        if len(attempts) < 3:
            raise LLMError("rate limited", status=429)
        return "ok"

    assert RetryPolicy(max_attempts=4, base_delay=1, jitter=0, sleep=sleeps.append).call(flaky) == "ok"
    assert sleeps == [1, 2]


def test_retry_policy_gives_up_and_skips_non_retryable():
    policy = RetryPolicy(max_attempts=3, base_delay=0, jitter=0, sleep=lambda s: None)
    n, m = [], []

    def always():
        n.append(1)
        raise LLMError("x", status=503)

    def unauthorized():
        m.append(1)
        raise LLMError("x", status=401)

    with pytest.raises(LLMError):
        policy.call(always)
    with pytest.raises(LLMError):
        policy.call(unauthorized)
    assert len(n) == 3 and len(m) == 1


def test_delay_caps_and_jitter():
    p = RetryPolicy(base_delay=1, max_delay=4, jitter=0.1)
    assert 4 <= p.delay(10) <= 4.4
    assert 2 <= p.delay(1) <= 2.2


def test_generate_retries_via_policy():
    t = FakeTransport([LLMError("rl", status=429), OK])
    llm = OpenAICompatLLM("m", transport=t, retry=RetryPolicy(base_delay=0, jitter=0, sleep=lambda s: None))
    assert llm.generate([Message.user("x")]).content == "hello" and len(t.calls) == 2
