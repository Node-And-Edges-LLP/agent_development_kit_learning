import pytest

from agentkit.memory import BufferMemory, Memory, SummaryMemory, TokenBudgetMemory, WindowMemory, estimate_tokens
from agentkit.rag import InMemoryVectorStore, chunk_text, cosine
from agentkit.testing import FakeEmbedder, ScriptedLLM
from agentkit.types import Message, ToolCall

pytestmark = pytest.mark.m2


def test_buffer_memory_returns_a_copy():
    m = BufferMemory()
    m.add(Message.user("a"))
    m.messages().append(Message.user("b"))
    assert len(m.messages()) == 1
    m.clear()
    assert m.messages() == []


def test_all_memories_satisfy_protocol():
    for mem in (BufferMemory(), WindowMemory(), TokenBudgetMemory(), SummaryMemory(ScriptedLLM([]))):
        assert isinstance(mem, Memory)


def test_window_keeps_system_and_recent():
    m = WindowMemory(max_messages=2)
    m.add(Message.system("S"))
    for i in range(5):
        m.add(Message.user(f"u{i}"))
    assert [x.content for x in m.messages()] == ["S", "u3", "u4"]


def test_window_never_starts_with_a_tool_message():
    m = WindowMemory(max_messages=3)
    m.add(Message.system("S"))
    m.add(Message.user("q"))
    m.add(Message.assistant(None, [ToolCall("c1", "f", {}), ToolCall("c2", "f", {})]))
    m.add(Message.tool("r1", "c1"))
    m.add(Message.tool("r2", "c2"))
    m.add(Message.assistant("done"))
    assert [(x.role, x.content) for x in m.messages()] == [("system", "S"), ("assistant", "done")]


def test_estimate_tokens():
    assert estimate_tokens(Message.user("x" * 40)) == 14
    assert estimate_tokens(Message.assistant(None, [ToolCall("c", "f", {})])) == 24


def test_token_budget_memory():
    m = TokenBudgetMemory(max_tokens=35)  # system "S" = 4, each user = 14
    m.add(Message.system("S"))
    for i in range(4):
        m.add(Message.user(str(i) * 40))
    assert [x.content[0] for x in m.messages()] == ["S", "2", "3"]


def test_summary_memory():
    llm = ScriptedLLM(["SUM1", "SUM2"])
    m = SummaryMemory(llm, keep_last=2, summarize_after=4)
    m.add(Message.system("S"))
    for c in ["u1", "a1", "u2", "a2"]:
        m.add(Message.user(c))
    assert llm.calls == []                                   # 4 messages: not exceeding yet
    m.add(Message.user("u3"))                                # 5 > 4 → summarise u1, a1, u2
    msgs = m.messages()
    assert [x.content for x in msgs] == ["S", "Summary of earlier conversation: SUM1", "a2", "u3"]
    assert "u1" in str(llm.calls[0]["messages"])
    for c in ["a3", "u4", "a4"]:
        m.add(Message.user(c))                               # 5 again → second summary replaces the first
    msgs = m.messages()
    assert [x.content for x in msgs] == ["S", "Summary of earlier conversation: SUM2", "u4", "a4"]
    assert "SUM1" in str(llm.calls[1]["messages"])


# ---------------------------------------------------------------- RAG
def test_cosine():
    assert cosine([1, 2, 3], [1, 2, 3]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([0, 0], [1, 1]) == 0.0


def test_chunk_text():
    assert chunk_text("abcdefghij", size=4, overlap=2) == ["abcd", "cdef", "efgh", "ghij"]
    assert chunk_text("abcde", size=4, overlap=1) == ["abcd", "de"]
    assert chunk_text("", size=4, overlap=1) == []
    with pytest.raises(ValueError):
        chunk_text("abc", size=2, overlap=2)


class CountingEmbedder(FakeEmbedder):
    def __init__(self):
        self.calls = 0

    def embed(self, texts):
        self.calls += 1
        return super().embed(texts)


def test_vector_store_add_and_search():
    emb = CountingEmbedder()
    store = InMemoryVectorStore(emb)
    ids = store.add(["zzzz zzz", "apple banana", "aaa bbb"], [{"src": "z"}, {"src": "fruit"}, {"src": "ab"}])
    assert len(ids) == 3 and len(set(ids)) == 3 and emb.calls == 1 and len(store) == 3
    hits = store.search("banana apple", k=2)
    assert hits[0].text == "apple banana" and hits[0].metadata == {"src": "fruit"} and len(hits) == 2
    assert hits[0].score >= hits[1].score


def test_vector_store_metadata_filter():
    store = InMemoryVectorStore(FakeEmbedder())
    store.add(["apple banana", "apple pie"], [{"lang": "en"}, {"lang": "fr"}])
    assert [h.text for h in store.search("apple banana", k=5, where={"lang": "fr"})] == ["apple pie"]
