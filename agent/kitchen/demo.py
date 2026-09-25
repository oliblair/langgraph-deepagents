"""Scripted demo models (KITCHEN_DEMO=1).

Replays a realistic multi-agent session through the *real* graph, tools and server so the
web UI can be developed and demoed without an API key. Each model decides its next message
from the conversation so far, so it works for any number of threads.
"""

from __future__ import annotations

import itertools
import json
import time
from collections.abc import Callable, Iterator
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

Script = Callable[[list[BaseMessage]], AIMessage]
_ids = itertools.count()


def _say(text: str, *calls: tuple[str, dict[str, Any]]) -> AIMessage:
    return AIMessage(
        content=text,
        tool_calls=[
            {"name": n, "args": a, "id": f"demo_{next(_ids)}", "type": "tool_call"} for n, a in calls
        ],
    )


def _step(messages: list[BaseMessage]) -> int:
    """Number of AI turns since the latest human message."""
    last_human = max((i for i, m in enumerate(messages) if isinstance(m, HumanMessage)), default=-1)
    return sum(1 for m in messages[last_human + 1 :] if isinstance(m, AIMessage))


class ReplayModel(BaseChatModel):
    script: Script
    word_delay: float = 0.012

    @property
    def _llm_type(self) -> str:
        return "kitchen-demo"

    def bind_tools(self, tools: Any, **kwargs: Any) -> ReplayModel:
        return self

    def _generate(
        self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs: Any
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self.script(messages))])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop=None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        msg = self.script(messages)
        text = msg.content if isinstance(msg.content, str) else ""
        words = text.split(" ")
        for i, word in enumerate(words):
            piece = word if i == len(words) - 1 else word + " "
            chunk = ChatGenerationChunk(message=AIMessageChunk(content=piece))
            if run_manager:
                run_manager.on_llm_new_token(piece, chunk=chunk)
            yield chunk
            time.sleep(self.word_delay)
        if msg.tool_calls:
            yield ChatGenerationChunk(
                message=AIMessageChunk(
                    content="",
                    tool_call_chunks=[
                        {"name": tc["name"], "args": json.dumps(tc["args"]), "id": tc["id"], "index": i}
                        for i, tc in enumerate(msg.tool_calls)
                    ],
                )
            )


# --- the scripted session ----------------------------------------------------------

ROOM = {
    "width": 4200,
    "depth": 3800,
    "height": 2400,
    "openings": [
        {
            "id": "win1",
            "type": "window",
            "wall": "N",
            "offset": 1500,
            "width": 1200,
            "height": 1200,
            "sill_height": 1000,
        },
        {"id": "door1", "type": "door", "wall": "S", "offset": 3200, "width": 838, "swing": "in"},
    ],
    "services": {"water": {"wall": "N", "offset": 2100}, "extraction_wall": "W"},
}

TODOS = [
    "Capture the room and your requirements",
    "Write the design brief",
    "Choose appliances",
    "Lay out cabinets and island",
    "Quality-check the design",
    "Price it up",
    "Review with you",
]


def _todos(done: int) -> tuple[str, dict[str, Any]]:
    return (
        "write_todos",
        {
            "todos": [
                {
                    "content": c,
                    "status": "completed" if i < done else "in_progress" if i == done else "pending",
                }
                for i, c in enumerate(TODOS)
            ]
        },
    )


def orchestrator(messages: list[BaseMessage]) -> AIMessage:
    humans = sum(isinstance(m, HumanMessage) for m in messages)
    step = _step(messages)
    if humans > 1:
        return _say(
            "This is **demo mode**, which replays one scripted design session. Add an `ANTHROPIC_API_KEY` and "
            "restart without `KITCHEN_DEMO` to chat with the real agents. Start a new design to see the replay again."
        )
    script: list[AIMessage] = [
        _say(
            "Lovely, a 4.2 × 3.8 m room with a window on the north wall is a great canvas for an L-shape with an "
            "island. I'll set up the room and get the team started.",
            ("set_room", ROOM),
        ),
        _say("", _todos(1)),
        _say(
            "",
            (
                "task",
                {
                    "subagent_type": "design_planner",
                    "description": (
                        "Write the brief: family of four, two cooks who batch-cook at weekends, modern Shaker in sage green "
                        "with brass handles, £28k budget, must-haves: island seating for 3, induction, lots of drawer storage."
                    ),
                },
            ),
        ),
        _say("", _todos(2)),
        _say(
            "",
            (
                "task",
                {
                    "subagent_type": "appliance_expert",
                    "description": (
                        "Choose a mid-range appliance schedule for the brief: induction, built-under double oven, integrated "
                        "fridge freezer and dishwasher, undermount sink with pull-out tap, ducted chimney hood."
                    ),
                },
            ),
        ),
        _say("", _todos(3)),
        _say(
            "",
            (
                "task",
                {
                    "subagent_type": "layout_designer",
                    "description": (
                        "Lay out an L-shape (north + west walls) with an island, sink under the north window, hob on the west "
                        "wall with a hood above, fridge at the end of the west run, island with seating facing south."
                    ),
                },
            ),
        ),
        _say("", _todos(4)),
        _say(
            "", ("task", {"subagent_type": "design_checker", "description": "Full QC of the current design."})
        ),
        _say("", _todos(5)),
        _say(
            "",
            (
                "task",
                {
                    "subagent_type": "sales_pricing",
                    "description": (
                        "Price the design with the brief's finishes against the £28k budget and compare tiers."
                    ),
                },
            ),
        ),
        _say("", _todos(6)),
        _say(
            "Here's your first design:\n\n"
            "- **L-shape + island**: sink under the window, dishwasher next to it, induction hob on the west "
            "wall with a hood above\n"
            "- **Island** 1.6 m with seating for three, 1.2 m+ walkways\n"
            "- **Harlow Shaker** doors with **quartz** worktops\n"
            "- QC score **93/100**, with one note about the aisle width for two cooks\n"
            "- Total about **£23.9k inc VAT**, which is comfortably under budget",
            (
                "present_for_approval",
                {
                    "title": "Your L-shaped kitchen with island",
                    "summary": "Modern Shaker in sage, mid-range Nordhaus appliances, quartz worktops. About £23.9k inc VAT.",
                    "options": ["Looks great", "Make the island bigger", "Show cheaper options"],
                },
            ),
        ),
        _say("", ("write_todos", {"todos": [{"content": c, "status": "completed"} for c in TODOS]})),
        _say(
            "Brilliant. I've saved the design and quote. Next steps would be a site survey to confirm "
            "measurements, then samples of the Harlow Shaker sage doors and quartz. Anything else you'd like to "
            "tweak?"
        ),
    ]
    return script[min(step, len(script) - 1)]


U = dict


def _specialist(messages: list[BaseMessage]) -> AIMessage:
    system = next((m.content for m in messages if isinstance(m, SystemMessage)), "")
    system = system if isinstance(system, str) else json.dumps(system)
    step = _step(messages)
    if "You are the **design planner**" in system:
        script = [
            _say(
                "",
                (
                    "update_brief",
                    {
                        "brief": {
                            "household": "Family of four",
                            "cooks": 2,
                            "cooking_style": "Batch cooking at weekends, quick weekday meals",
                            "style": "Modern Shaker",
                            "palette": ["sage green", "warm white", "brushed brass"],
                            "layout_type": "l_shape_island",
                            "budget_gbp": 28000,
                            "door_range": "Harlow Shaker",
                            "worktop": "Quartz",
                            "must_haves": ["island seating for 3", "induction", "plenty of drawers"],
                            "zones": [
                                {"name": "clean", "location": "north wall under the window"},
                                {"name": "cook", "location": "west wall"},
                                {"name": "store", "location": "tall units at the run ends"},
                                {"name": "prep", "location": "island, working side facing north"},
                                {"name": "social", "location": "island seating on the south side"},
                            ],
                            "budget_split": {
                                "cabinets": 10500,
                                "worktops": 3000,
                                "appliances": 5000,
                                "labour": 6000,
                                "contingency": 3500,
                            },
                        }
                    },
                ),
            ),
            _say(
                "Brief saved: L-shape + island, Harlow Shaker in sage with quartz, and zones set so the sink sits "
                "under the window and the hob is on the solid west wall."
            ),
        ]
    elif "You are the **appliance expert**" in system:
        sel = [
            ("SK-NH-SS15", "sink"),
            ("TP-NH-PULL", "tap"),
            ("HB-NH-IND80", "hob"),
            ("OV-NH-DBLU60", "oven"),
            ("EX-NH-CH90", "extractor"),
            ("FF-NH-INT7030", "fridge freezer"),
            ("DW-NH-INT60", "dishwasher"),
        ]
        script = [
            _say("", ("search_appliances", {"category": "hob", "fuel": "electric"})),
            _say("", ("select_appliances", {"selections": [{"sku": s, "role": r} for s, r in sel]})),
            _say(
                "Selected 7 Nordhaus mid-range appliances (£3,973). The 80 cm induction hob and built-under "
                "double oven share one 800 hob base."
            ),
        ]
    elif "You are the **layout designer**" in system:
        script = [
            _say("", ("get_design", {})),
            _say(
                "",
                (
                    "place_run",
                    {
                        "wall": "N",
                        "level": "base",
                        "units": [
                            U(kind="corner_base", width=1000),
                            U(kind="drawer", width=500),
                            U(kind="sink_base", width=800, appliances=["SK-NH-SS15"]),
                            U(kind="appliance", appliances=["DW-NH-INT60"]),
                            U(kind="base", width=600),
                            U(kind="tall", width=600),
                        ],
                    },
                ),
            ),
            _say(
                "",
                (
                    "place_run",
                    {
                        "wall": "W",
                        "level": "base",
                        "units": [
                            U(kind="gap", width=600),
                            U(kind="drawer", width=600),
                            U(kind="hob_base", width=800, appliances=["HB-NH-IND80", "OV-NH-DBLU60"]),
                            U(kind="base", width=600),
                            U(kind="tall_housing", width=600, appliances=["FF-NH-INT7030"]),
                        ],
                    },
                ),
            ),
            _say(
                "",
                (
                    "place_run",
                    {
                        "wall": "N",
                        "level": "wall",
                        "units": [
                            U(kind="wall", width=1000),
                            U(kind="wall", width=500),
                            U(kind="gap", width=1400),
                            U(kind="wall", width=600),
                        ],
                    },
                ),
            ),
            _say(
                "",
                (
                    "place_run",
                    {
                        "wall": "W",
                        "level": "wall",
                        "units": [
                            U(kind="gap", width=350),
                            U(kind="wall", width=850),
                            U(kind="extractor", width=800, appliances=["EX-NH-CH90"]),
                            U(kind="wall", width=600),
                        ],
                    },
                ),
            ),
            _say(
                "",
                (
                    "place_island",
                    {
                        "x": 1600,
                        "y": 1800,
                        "length": 1600,
                        "depth": 1000,
                        "orientation": "EW",
                        "working_side_faces": "N",
                    },
                ),
            ),
            _say("", ("run_qc", {})),
            _say(
                "Layout placed: an L on the north and west walls plus a 1.6 m island. QC 93/100 with no blockers."
            ),
        ]
    elif "You are the **design checker**" in system:
        script = [
            _say("", ("run_qc", {})),
            _say(
                "Ready to price. No blockers. One warning: the 1000 mm aisle between the west run and the island is "
                "below the 1200 mm recommended for two cooks. Optional fix: shorten the island by 200 mm."
            ),
        ]
    else:  # sales & pricing
        script = [
            _say("", ("price_quote", {})),
            _say("", ("compare_tiers", {})),
            _say(
                "Quote saved: about £23.9k inc VAT on the 'better' tier, £4.1k under budget. Good tier is about "
                "£18.7k and best is about £30.9k. Upgrade idea: a boiling-water tap (+£970)."
            ),
        ]
    return script[min(step, len(script) - 1)]


def demo_models() -> tuple[ReplayModel, ReplayModel, ReplayModel]:
    return ReplayModel(script=orchestrator), ReplayModel(script=_specialist), ReplayModel(script=_specialist)
