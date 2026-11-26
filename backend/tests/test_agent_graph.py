import os

os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ.setdefault("DB_NAME", "agent_tests")
os.environ.setdefault("JWT_SECRET", "test-only-secret")

import asyncio

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessageChunk
from langchain_core.outputs import ChatGenerationChunk
from pydantic import BaseModel

from app.agents.orchestrator import AgentOrchestrator
from app.agents.tool_registry import ToolContext, ToolRegistry, ToolResult, registry
from app.llm import factory
from app.models.documents import User


def test_factory_builds_all_supported_langchain_models(monkeypatch):
    monkeypatch.setattr(factory.settings, "gemini_api_key", "test-key")
    monkeypatch.setattr(factory.settings, "openai_api_key", "test-key")
    monkeypatch.setattr(factory.settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(factory.settings, "ollama_base_url", "http://localhost:11434")
    monkeypatch.setattr(factory.settings, "llm_model", None)

    models = {
        provider: factory.create_chat_model(provider)
        for provider in ("gemini", "openai", "anthropic", "ollama")
    }

    assert {provider: type(model).__name__ for provider, model in models.items()} == {
        "gemini": "ChatGoogleGenerativeAI",
        "openai": "ChatOpenAI",
        "anthropic": "ChatAnthropic",
        "ollama": "ChatOllama",
    }


def test_builtin_menu_tools_are_registered_for_customers():
    user = User(email="test@example.com", name="Test User", password_hash="unused")
    ctx = ToolContext(user=user, session_id="session-1", turn_id="turn-1")

    tool_names = {tool.name for tool in registry.langchain_tools(ctx)}

    assert {"get_complete_menu", "get_menu_by_category"} <= tool_names


class NoArgs(BaseModel):
    pass


class ScriptedChatModel(BaseChatModel):
    response_index: int = 0
    bound_tool_names: list[str] = []

    @property
    def _llm_type(self) -> str:
        return "scripted-test"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        raise NotImplementedError

    async def _astream(self, messages, stop=None, run_manager=None, **kwargs):
        responses = [
            [
                AIMessageChunk(content="Checking the menu."),
                AIMessageChunk(content="", tool_call_chunks=[
                    {"name": "lookup", "args": "{}", "id": "call-1", "index": 0}
                ]),
            ],
            [AIMessageChunk(content="Here is the result.")],
        ]
        index = self.response_index
        object.__setattr__(self, "response_index", index + 1)
        for chunk in responses[index]:
            yield ChatGenerationChunk(message=chunk)

    def bind_tools(self, tools, **kwargs):
        object.__setattr__(self, "bound_tool_names", [tool.name for tool in tools])
        return self


def test_langgraph_preserves_stream_and_tool_events(monkeypatch):
    async def discard_log(_entry):
        return None

    monkeypatch.setattr("app.agents.tool_registry.logs_repo.add_tool_log", discard_log, raising=False)
    tools = ToolRegistry()

    @tools.register("lookup", "Read a test value.", NoArgs, {"customer"}, "Looking up")
    async def lookup(_ctx, _args):
        return ToolResult(True, {"answer": "available"}, ui=[{"type": "dish", "id": "item-1"}])

    user = User(email="test@example.com", name="Test User", password_hash="unused")
    ctx = ToolContext(user=user, session_id="session-1", turn_id="turn-1")
    model = ScriptedChatModel()
    orchestrator = AgentOrchestrator(model, provider="test", tools=tools)

    async def collect():
        return [event async for event in orchestrator.run(ctx, [], "Is it available?")]

    events = asyncio.run(collect())

    assert model.bound_tool_names == ["lookup"]
    assert [event["type"] for event in events] == [
        "token", "tool_start", "tool_end", "ui", "token", "done"
    ]
    assert events[0]["text"] == "Checking the menu."
    assert events[2]["ok"] is True
    assert events[3]["block"]["type"] == "dish"
    assert events[4]["text"] == "Here is the result."
