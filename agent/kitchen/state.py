"""Graph state: deepagents' state plus the shared kitchen design."""

from __future__ import annotations

from typing import Annotated, Any, NotRequired

from deepagents import DeepAgentState


def merge_design(left: dict[str, Any] | None, right: dict[str, Any] | None) -> dict[str, Any]:
    """Shallow-merge design updates so tools only need to send the fields they changed.

    Every update bumps `version` past both sides, so a parent's copy is always newer than the
    sub-agent copy it merged in. The UI relies on this to pick the freshest design while streaming.
    """
    left = left or {}
    if not right:
        return left
    merged = {**left, **right}
    merged["version"] = max(int(left.get("version", 0)), int(right.get("version", 0))) + 1
    return merged


class KitchenState(DeepAgentState):
    design: NotRequired[Annotated[dict[str, Any], merge_design]]
