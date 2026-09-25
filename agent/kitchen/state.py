"""Graph state: deepagents' state plus the shared kitchen design."""

from __future__ import annotations

from typing import Annotated, Any, NotRequired

from deepagents import DeepAgentState


def merge_design(left: dict[str, Any] | None, right: dict[str, Any] | None) -> dict[str, Any]:
    """Shallow-merge design updates so tools only need to send the fields they changed.

    Every update bumps `version`, which the UI uses to animate changes.
    """
    left = left or {}
    if not right:
        return left
    merged = {**left, **right}
    merged["version"] = int(left.get("version", 0)) + 1
    return merged


class KitchenState(DeepAgentState):
    design: NotRequired[Annotated[dict[str, Any], merge_design]]
