"""Graph-level tests with scripted fake models (no API key needed).

These cover the Phase 0 spike questions: sub-agent tool updates to the custom `design`
state propagate back to the parent graph, and the approval interrupt round-trips.
"""

from __future__ import annotations

import itertools
from typing import Any

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from kitchen.graph import build_agent


class ScriptedModel(GenericFakeChatModel):
    """Fake chat model that returns scripted messages and accepts tool binding."""

    def bind_tools(self, tools: Any, **kwargs: Any) -> ScriptedModel:
        return self


def scripted(*messages: AIMessage) -> ScriptedModel:
    return ScriptedModel(messages=iter(messages))


_ids = itertools.count()


def call(name: str, **args: Any) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"call_{next(_ids)}"}])


ROOM = {
    "width": 3000,
    "depth": 2400,
    "openings": [
        {"id": "w1", "type": "window", "wall": "N", "offset": 1000, "width": 1000, "sill_height": 1000}
    ],
}
RUN = [
    {"kind": "base", "width": 400},
    {"kind": "sink_base", "width": 800, "appliances": ["SK-KV-SS10"]},
    {"kind": "appliance", "appliances": ["DW-KV-INT60"]},
    {"kind": "base", "width": 400},
    {"kind": "hob_base", "width": 600, "appliances": ["HB-KV-IND60"]},
]


def test_subagent_design_updates_reach_parent_state():
    orchestrator = scripted(
        call("set_room", **ROOM),
        call(
            "task", subagent_type="layout_designer", description="Place a single-wall run on the north wall."
        ),
        call("task", subagent_type="sales_pricing", description="Price it in the good tier."),
        AIMessage(content="All done."),
    )
    layout = scripted(
        call("place_run", wall="N", level="base", units=RUN), AIMessage(content="Placed 5 units.")
    )
    pricing = scripted(call("price_quote", tier="good"), AIMessage(content="Quote saved."))
    # Each sub-agent is compiled with its own model, so hand them scripted models in order of use.
    agent = build_agent(orchestrator_model=orchestrator, specialist_model=layout, fast_model=pricing)

    result = agent.invoke({"messages": [{"role": "user", "content": "Design me a kitchen"}]})
    design = result["design"]
    assert design["room"]["width"] == 3000
    assert [i["id"] for i in design["items"]] == ["Nb1", "Nb2", "Nb3", "Nb4", "Nb5"]
    assert design["quote"]["tier"] == "good" and design["quote"]["total"] > 0
    assert design["version"] >= 3
    assert result["messages"][-1].content == "All done."


def test_tool_errors_are_returned_to_the_model_not_raised():
    orchestrator = scripted(
        call("set_room", **ROOM),
        call("task", subagent_type="layout_designer", description="Place a run."),
        AIMessage(content="ok"),
    )
    too_long = [{"kind": "base", "width": 2000}, {"kind": "base", "width": 2000}]
    layout = scripted(
        call("place_run", wall="N", level="base", units=too_long), AIMessage(content="It didn't fit.")
    )
    agent = build_agent(orchestrator_model=orchestrator, specialist_model=layout, fast_model=layout)
    result = agent.invoke({"messages": [{"role": "user", "content": "go"}]})
    assert result["design"].get("items") == []
    task_result = next(m for m in result["messages"] if m.type == "tool" and m.name == "task")
    assert "didn't fit" in task_result.content


def test_approval_interrupt_round_trip():
    orchestrator = scripted(
        call(
            "present_for_approval", title="Your kitchen", summary="L-shape", options=["Looks great", "Tweak"]
        ),
        AIMessage(content="Great, I'll get that booked in."),
    )
    agent = build_agent(
        orchestrator_model=orchestrator,
        specialist_model=orchestrator,
        fast_model=orchestrator,
        checkpointer=InMemorySaver(),
    )
    config = {"configurable": {"thread_id": "t1"}}
    first = agent.invoke({"messages": [{"role": "user", "content": "show me"}]}, config)
    (intr,) = first["__interrupt__"]
    assert intr.value["type"] == "approval" and intr.value["options"] == ["Looks great", "Tweak"]

    final = agent.invoke(Command(resume={"choice": "Looks great"}), config)
    tool_msg = next(m for m in final["messages"] if m.type == "tool" and m.name == "present_for_approval")
    assert "Looks great" in tool_msg.content
    assert final["messages"][-1].content.startswith("Great")
