from dataclasses import dataclass
import time
from typing import Any, Callable


@dataclass(frozen=True)
class RegisteredTool:
    name: str
    description: str
    handler: Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class ToolDispatchResult:
    tool_name: str
    ok: bool
    output: dict[str, Any]
    error: str | None = None


class AgentToolRegistry:
    """Deterministic tool registry and dispatcher for task-agent workflows."""

    def __init__(self) -> None:
        self._tools: dict[str, RegisteredTool] = {}

    def register(
        self,
        name: str,
        description: str,
        handler: Callable[[dict[str, Any]], dict[str, Any]],
    ) -> None:
        if not name or name in self._tools:
            raise ValueError(f"Invalid or duplicate tool name: {name}")
        self._tools[name] = RegisteredTool(name=name, description=description, handler=handler)

    def list_tools(self) -> list[str]:
        return sorted(self._tools.keys())

    def dispatch(self, name: str, args: dict[str, Any]) -> ToolDispatchResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolDispatchResult(
                tool_name=name,
                ok=False,
                output={},
                error=f"Unknown tool: {name}",
            )
        try:
            out = tool.handler(args)
            return ToolDispatchResult(tool_name=name, ok=True, output=out)
        except Exception as exc:
            return ToolDispatchResult(tool_name=name, ok=False, output={}, error=str(exc))


@dataclass(frozen=True)
class AgentExecutionBudget:
    max_steps: int = 10
    max_seconds: float = 30.0
    allowed_tools: frozenset[str] | None = None


class AgentSession:
    """Bounded agent execution session enforcing allow-list, step, and time budgets."""

    def __init__(self, registry: AgentToolRegistry, budget: AgentExecutionBudget) -> None:
        self.registry = registry
        self.budget = budget
        self.steps_used = 0
        self._start_time = time.monotonic()

    def call_tool(self, name: str, args: dict[str, Any]) -> ToolDispatchResult:
        if self.budget.allowed_tools is not None and name not in self.budget.allowed_tools:
            return ToolDispatchResult(
                tool_name=name,
                ok=False,
                output={},
                error=f"Tool '{name}' not in allow-list",
            )
        if self.steps_used >= self.budget.max_steps:
            return ToolDispatchResult(
                tool_name=name,
                ok=False,
                output={},
                error=f"Step budget exceeded ({self.budget.max_steps})",
            )
        elapsed = time.monotonic() - self._start_time
        if elapsed > self.budget.max_seconds:
            return ToolDispatchResult(
                tool_name=name,
                ok=False,
                output={},
                error=f"Time budget exceeded ({self.budget.max_seconds}s)",
            )
        self.steps_used += 1
        return self.registry.dispatch(name, args)
