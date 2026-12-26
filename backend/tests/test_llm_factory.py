import sys
from types import SimpleNamespace


def test_openai_chat_model_disables_reasoning_for_tool_calls(monkeypatch):
    from app.llm import factory

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    monkeypatch.setattr(factory.settings, "openai_api_key", "test-only-key")
    monkeypatch.setitem(sys.modules, "langchain_openai", SimpleNamespace(ChatOpenAI=FakeChatOpenAI))

    model = factory.create_chat_model("openai")

    assert model.kwargs["reasoning_effort"] == "none"
