from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from company_agents.agents import (
    analyze_requirements,
    create_implementation_plan,
    prioritize_product_scope,
    run_qc,
    run_qa,
)
from company_agents.state import CompanyState

MAX_QA_REVISIONS = 1


def approve_scope(state: CompanyState) -> dict:
    decision = interrupt(
        {
            "gate": "scope",
            "prompt": "Review the BA brief and PM's MVP recommendation. Approve the scope before implementation?",
            "brief": state.get("brief"),
            "product_plan": state.get("product_plan"),
        }
    )
    approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
    return {
        "scope_approved": approved,
        "status": "scope_approved" if approved else "scope_rejected",
    }


def approve_release(state: CompanyState) -> dict:
    decision = interrupt(
        {
            "gate": "release",
            "prompt": "Review QA and QC results. Approve this sample release?",
            "qa_report": state.get("qa_report"),
            "qc_report": state.get("qc_report"),
        }
    )
    approved = bool(decision.get("approved")) if isinstance(decision, dict) else bool(decision)
    return {
        "release_approved": approved,
        "status": "release_approved" if approved else "release_rejected",
    }


def route_scope(state: CompanyState) -> str:
    return "developer" if state.get("scope_approved") else END


def route_qa(state: CompanyState) -> str:
    if state.get("qa_report") and state["qa_report"]["passed"]:
        return "qc"
    if state.get("revision_count", 0) <= MAX_QA_REVISIONS:
        return "developer"
    return END


def route_qc(state: CompanyState) -> str:
    return "release_gate" if state.get("qc_report") and state["qc_report"]["accepted"] else END


def build_workflow() -> Any:
    graph = StateGraph(CompanyState)
    graph.add_node("business_analyst", analyze_requirements)
    graph.add_node("product_manager", prioritize_product_scope)
    graph.add_node("scope_gate", approve_scope)
    graph.add_node("developer", create_implementation_plan)
    graph.add_node("qa", run_qa)
    graph.add_node("qc", run_qc)
    graph.add_node("release_gate", approve_release)

    graph.add_edge(START, "business_analyst")
    graph.add_edge("business_analyst", "product_manager")
    graph.add_edge("product_manager", "scope_gate")
    graph.add_conditional_edges("scope_gate", route_scope, ["developer", END])
    graph.add_edge("developer", "qa")
    graph.add_conditional_edges("qa", route_qa, ["developer", "qc", END])
    graph.add_conditional_edges("qc", route_qc, ["release_gate", END])
    graph.add_edge("release_gate", END)
    return graph.compile(checkpointer=InMemorySaver())
