"""Connects the three agents.

    calling_agent <-> (retry)
      |-- confirm / reschedule --> detail_agent <-> faq
      |-- anything else ---------> decision_agent <-- detail_agent
                                     |-- human --> human_handoff
"""

from uuid import uuid4

from langgraph.graph import END, START, StateGraph

from .calling import after_calling, calling_agent
from .decision import after_decision, decision_agent, human_handoff
from .detail import after_detail, detail_agent, faq
from .state import CallContext, CallState


def build_graph():
    graph = StateGraph(CallState, context_schema=CallContext)
    graph.add_node("calling_agent", calling_agent)
    graph.add_node("detail_agent", detail_agent)
    graph.add_node("faq", faq)
    graph.add_node("decision_agent", decision_agent)
    graph.add_node("human_handoff", human_handoff)

    graph.add_edge(START, "calling_agent")
    graph.add_conditional_edges("calling_agent", after_calling, ["calling_agent", "detail_agent", "decision_agent"])
    graph.add_conditional_edges("detail_agent", after_detail, ["detail_agent", "faq", "decision_agent"])
    graph.add_conditional_edges("faq", after_detail, ["detail_agent", "decision_agent"])
    graph.add_conditional_edges("decision_agent", after_decision, ["human_handoff", END])
    graph.add_edge("human_handoff", END)
    return graph.compile()


def run_call(graph, visit: dict, context: CallContext) -> CallState:
    call_id = f"{visit['id']}-{uuid4().hex[:8]}"
    return graph.invoke(
        {"call_id": call_id, "visit": visit, "transcript": []},
        context=context,
        config={"run_name": f"call {visit['id']}", "metadata": {"visit_id": visit["id"], "call_id": call_id}})
