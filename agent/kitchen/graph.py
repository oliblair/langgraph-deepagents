"""Wires the kitchen designer deep agent and its specialist sub-agents."""

from __future__ import annotations

import os
from pathlib import Path

from deepagents import FilesystemPermission, SubAgent, create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from langchain.agents.middleware import TodoListMiddleware
from langchain_core.language_models import BaseChatModel

from . import prompts
from . import tools as t
from .state import KitchenState

SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"
SKILLS = ["/skills/"]

ORCHESTRATOR_MODEL = os.getenv("KITCHEN_ORCHESTRATOR_MODEL", "anthropic:claude-opus-5-5")
SPECIALIST_MODEL = os.getenv("KITCHEN_SPECIALIST_MODEL", "anthropic:claude-sonnet-5")
FAST_MODEL = os.getenv("KITCHEN_FAST_MODEL", "anthropic:claude-haiku-4-5-20251001")


def build_subagents(
    specialist_model: str | BaseChatModel = SPECIALIST_MODEL,
    fast_model: str | BaseChatModel = FAST_MODEL,
) -> list[SubAgent]:
    return [
        SubAgent(
            name="design_planner",
            description="Turns the homeowner's requirements into a structured design brief: layout type, zones, "
            "style, finishes and budget split. Use first for a new design.",
            system_prompt=prompts.DESIGN_PLANNER_PROMPT,
            tools=[t.get_design, t.update_brief, t.list_finishes],
            model=specialist_model,
            skills=SKILLS,
        ),
        SubAgent(
            name="appliance_expert",
            description="Chooses the appliance schedule (sink, tap, hob, ovens, extractor, fridge, dishwasher, "
            "extras) from the catalogue to fit the brief, budget and space. Also handles appliance swaps.",
            system_prompt=prompts.APPLIANCE_EXPERT_PROMPT,
            tools=[t.get_design, t.search_appliances, t.get_appliance, t.select_appliances],
            model=specialist_model,
        ),
        SubAgent(
            name="layout_designer",
            description="Places cabinet runs, wall units, extractor and island on the floor plan using the brief "
            "and selected appliances, and fixes layout issues raised by QC.",
            system_prompt=prompts.LAYOUT_DESIGNER_PROMPT,
            tools=[t.get_design, t.place_run, t.place_island, t.remove_items, t.get_appliance, t.run_qc],
            model=specialist_model,
            skills=SKILLS,
        ),
        SubAgent(
            name="design_checker",
            description="Quality-checks the design (clearances, work triangle, landing space, doors/windows, "
            "extraction, services, budget) and returns prioritised, specific fixes.",
            system_prompt=prompts.DESIGN_CHECKER_PROMPT,
            tools=[t.get_design, t.run_qc],
            model=specialist_model,
            skills=SKILLS,
        ),
        SubAgent(
            name="sales_pricing",
            description="Prices the design into an itemised quote, compares good/better/best tiers and suggests "
            "savings or upgrades against the budget.",
            system_prompt=prompts.SALES_PRICING_PROMPT,
            tools=[t.get_design, t.price_quote, t.compare_tiers, t.list_finishes, t.search_appliances],
            model=fast_model,
        ),
    ]


def build_agent(
    orchestrator_model: str | BaseChatModel = ORCHESTRATOR_MODEL,
    specialist_model: str | BaseChatModel = SPECIALIST_MODEL,
    fast_model: str | BaseChatModel = FAST_MODEL,
    checkpointer=None,
):
    backend = CompositeBackend(
        default=StateBackend(),
        routes={"/skills/": FilesystemBackend(root_dir=SKILLS_DIR, virtual_mode=True)},
    )
    return create_deep_agent(
        model=orchestrator_model,
        tools=[t.get_design, t.set_room, t.present_for_approval],
        system_prompt=prompts.ORCHESTRATOR_PROMPT,
        middleware=[TodoListMiddleware()],
        subagents=build_subagents(specialist_model, fast_model),
        skills=SKILLS,
        backend=backend,
        permissions=[FilesystemPermission(operations=["write"], paths=["/skills/**"], mode="deny")],
        state_schema=KitchenState,
        checkpointer=checkpointer,
        name="kitchen_designer",
    )


def make_graph():
    """Entry point for `langgraph dev` (see langgraph.json)."""
    if os.getenv("KITCHEN_DEMO", "").lower() in ("1", "true", "yes"):
        from .demo import demo_models

        return build_agent(*demo_models())
    return build_agent()
