from dataclasses import dataclass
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
