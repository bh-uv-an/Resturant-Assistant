import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ValidationError

from app.core.error import AppError
from app.models.documents import ToolExecutionLog, User
from app.repositories import logs as logs_repo

logger = logging.getLogger(__name__)
SENSITIVE_KEYS = {"phone", "delivery_address", "password", "email"}


@dataclass
class ToolContext:
    user: User
    session_id: str
    turn_id: str
    provider: str = ""
    user_message: str = ""


@dataclass
class ToolResult:
    ok: bool
    data: Any = None
    error: str | None = None
    ui: list[dict] = field(default_factory=list)

    def for_llm(self, max_chars: int = 6000) -> str:
        payload = {"ok": self.ok, "data": self.data} if self.ok else {"ok": False, "error": self.error}
        text = json.dumps(payload, default=str)
        return text if len(text) <= max_chars else text[:max_chars] + '..."(truncated)"}'


Handler = Callable[[ToolContext, BaseModel], Awaitable[ToolResult]]


@dataclass
class ToolSpec:
    name: str
    description: str
    args_model: type[BaseModel]
    handler: Handler
    roles: set[str]
    label: str
    timeout: float = 20.0


def _redact(args: dict) -> dict:
    return {k: ("***" if k in SENSITIVE_KEYS else v) for k, v in args.items()}


class ToolRegistry:
    def __init__(self):
        self._tools: dict[str, ToolSpec] = {}

    def register(self, name: str, description: str, args: type[BaseModel], roles: set[str], label: str,
                 timeout: float = 20.0):
        def decorator(fn: Handler) -> Handler:
            if name in self._tools:
                raise ValueError(f"Tool {name} already registered")
            self._tools[name] = ToolSpec(name, description, args, fn, roles, label, timeout)
            return fn
        return decorator

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def available_for(self, role: str) -> list[ToolSpec]:
        return [t for t in self._tools.values() if role in t.roles]

    def langchain_tools(self, ctx: ToolContext) -> list[StructuredTool]:
        def make_tool(spec: ToolSpec) -> StructuredTool:
            async def invoke_tool(**raw_args):
                result = await self.execute(spec.name, raw_args, ctx)
                artifact = {"ok": result.ok, "ui": result.ui, "error": result.error}
                return result.for_llm(), artifact

            return StructuredTool.from_function(
                name=spec.name,
                description=spec.description,
                args_schema=spec.args_model,
                coroutine=invoke_tool,
                response_format="content_and_artifact",
            )

        return [make_tool(spec) for spec in self.available_for(ctx.user.role)]

    async def execute(self, name: str, raw_args: dict, ctx: ToolContext) -> ToolResult:
        start = time.perf_counter()
        spec = self._tools.get(name)
        status, result = "success", None
        safe_args = _redact(raw_args if isinstance(raw_args, dict) else {})
        try:
            if not spec:
                status, result = "error", ToolResult(False, error=f"Unknown tool '{name}'")
            elif ctx.user.role not in spec.roles:
                status, result = "denied", ToolResult(False, error="You are not authorised to use this action.")
            else:
                args = spec.args_model.model_validate(raw_args or {})
                result = await asyncio.wait_for(spec.handler(ctx, args), timeout=spec.timeout)
                if not result.ok:
                    status = "error"
        except ValidationError as exc:
            status = "error"
            result = ToolResult(False, error="Invalid arguments: " + "; ".join(
                f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:5]))
        except AppError as exc:
            status, result = "error", ToolResult(False, error=exc.message)
        except asyncio.TimeoutError:
            status, result = "error", ToolResult(False, error="The action timed out, please try again.")
        except Exception as exc:
            logger.exception("tool %s crashed", name)
            status, result = "error", ToolResult(False, error="An internal error occurred while running this action.")
        latency = round((time.perf_counter() - start) * 1000, 1)
        summary = result.for_llm(400) if result.ok else (result.error or "")
        try:
            await logs_repo.add_tool_log(ToolExecutionLog(
                session_id=ctx.session_id, user_id=ctx.user.id, user_role=ctx.user.role, tool_name=name,
                arguments=safe_args, status=status, result_summary=summary[:400],
                error=None if result.ok else result.error, latency_ms=latency, provider=ctx.provider))
        except Exception as exc:
            logger.error("failed to write tool log: %s", exc)
        return result


registry = ToolRegistry()
