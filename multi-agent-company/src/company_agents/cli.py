import argparse
import json
import uuid

from dotenv import load_dotenv
from langgraph.types import Command

from company_agents.workflow import build_workflow


def _json_default(value):
    if hasattr(value, "model_dump"):
        return value.model_dump()
    raise TypeError(f"Cannot serialize {type(value).__name__}")


def _approval_from_console(payload: dict) -> dict:
    print(f"\n--- {payload['gate'].upper()} APPROVAL ---")
    print(payload["prompt"])
    if payload.get("brief"):
        print(json.dumps(payload["brief"], ensure_ascii=False, indent=2, default=_json_default))
    if payload.get("product_plan"):
        print(
            "PM MVP recommendation:",
            json.dumps(payload["product_plan"], ensure_ascii=False, indent=2, default=_json_default),
        )
    if payload.get("qa_report"):
        print("QA:", json.dumps(payload["qa_report"], ensure_ascii=False, default=_json_default))
        print("QC:", json.dumps(payload["qc_report"], ensure_ascii=False, default=_json_default))
    answer = input("Duyet? [y/N]: ").strip().lower()
    approved = answer in {"y", "yes", "co", "có"}
    feedback = "" if approved else input("Ghi chu (co the de trong): ").strip()
    return {"approved": approved, "feedback": feedback}


def run(idea: str) -> dict:
    workflow = build_workflow()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    result = workflow.invoke({"idea": idea, "revision_count": 0}, config=config)
    while result.get("__interrupt__"):
        interrupt_value = result["__interrupt__"][0].value
        result = workflow.invoke(
            Command(resume=_approval_from_console(interrupt_value)),
            config=config,
        )
    return result


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run the sample software-company agent workflow.")
    parser.add_argument("--idea", help="Product idea or feature request")
    args = parser.parse_args()
    idea = args.idea or input("Nhap yeu cau san pham: ").strip()
    if not idea:
        parser.error("A non-empty --idea is required.")

    result = run(idea)
    print("\n--- WORKFLOW RESULT ---")
    print(json.dumps(result, ensure_ascii=False, indent=2, default=_json_default))


if __name__ == "__main__":
    main()
