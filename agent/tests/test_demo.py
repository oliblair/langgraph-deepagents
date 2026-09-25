from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from kitchen.demo import demo_models
from kitchen.graph import build_agent


def test_demo_session_builds_a_complete_design():
    agent = build_agent(*demo_models(), checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "demo"}}
    first = agent.invoke({"messages": [{"role": "user", "content": "Hi, I'd like a new kitchen"}]}, config)
    assert first["__interrupt__"][0].value["type"] == "approval"
    design = first["design"]
    assert design["brief"]["layout_type"] == "l_shape_island"
    assert len(design["appliances"]) == 7
    assert any(i["kind"] == "island" for i in design["items"])
    assert design["qc"]["score"] >= 90 and not [
        i for i in design["qc"]["issues"] if i["severity"] == "blocker"
    ]
    assert 20000 < design["quote"]["total"] < 28000

    final = agent.invoke(Command(resume={"choice": "Looks great"}), config)
    assert all(t["status"] == "completed" for t in final["todos"])
    assert "saved the design" in final["messages"][-1].content
