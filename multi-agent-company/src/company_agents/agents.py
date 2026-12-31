import json
import os
from pathlib import Path
import subprocess
import sys
from typing import TypeVar

from pydantic import BaseModel

from company_agents.schemas import (
    BusinessBrief,
    ImplementationPlan,
    ProductPlan,
    QAReport,
    QCReport,
    UserStory,
)
from company_agents.state import CompanyState

StructuredResult = TypeVar("StructuredResult", bound=BaseModel)


def _ask_model(
    schema: type[StructuredResult], role: str, instructions: str, context: dict
) -> StructuredResult:
    from langchain_openai import ChatOpenAI

    model = ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0,
    ).with_structured_output(schema)
    return model.invoke(
        [
            ("system", f"You are the {role} in a software product company. {instructions}"),
            ("human", json.dumps(context, ensure_ascii=False, default=str)),
        ]
    )


def analyze_requirements(state: CompanyState) -> dict:
    if os.getenv("LLM_MODE", "mock").lower() == "mock":
        brief = BusinessBrief(
            problem=f"Clarify and deliver this product request: {state['idea']}",
            goals=["Deliver the smallest useful version of the requested capability."],
            user_stories=[
                UserStory(
                    title="Use the requested capability",
                    description=f"As a user, I want {state['idea']} so that I can achieve my goal.",
                    acceptance_criteria=[
                        "The main user journey is documented and testable.",
                        "Invalid or incomplete input receives a clear response.",
                    ],
                )
            ],
            assumptions=["This is a learning prototype, not a production release."],
            open_questions=["Which user roles and platforms should the first release support?"],
        )
    else:
        brief = _ask_model(
            BusinessBrief,
            "Business Analyst",
            "Turn the request into a concise problem statement, goals, user stories, "
            "testable acceptance criteria, assumptions, and unresolved questions. "
            "Do not invent confirmed business facts.",
            {"idea": state["idea"]},
        )
    return {"brief": brief.model_dump(mode="json"), "status": "awaiting_scope_approval"}


def prioritize_product_scope(state: CompanyState) -> dict:
    brief = state["brief"]
    if os.getenv("LLM_MODE", "mock").lower() == "mock":
        story_titles = [story["title"] for story in brief["user_stories"]]
        plan = ProductPlan(
            mvp_scope=story_titles,
            deferred_scope=["Additional user roles and platform-specific enhancements"],
            prioritization_rationale=(
                "Start with the core user story; defer enhancements until user roles "
                "and target platforms are clarified."
            ),
            risks=[
                "The open questions may change the MVP scope.",
                "Acceptance criteria should be reviewed by a product owner.",
            ],
        )
    else:
        plan = _ask_model(
            ProductPlan,
            "Product Manager",
            "Prioritize a smallest useful MVP from the BA brief. Separate deferred "
            "work, explain the tradeoffs, and identify scope risks. Do not invent "
            "customer evidence or treat assumptions as confirmed facts.",
            {"request": state["idea"], "business_brief": brief},
        )
    return {"product_plan": plan.model_dump(mode="json"), "status": "awaiting_scope_approval"}


def create_implementation_plan(state: CompanyState) -> dict:
    qa_feedback = state.get("qa_report")
    context = {
        "request": state["idea"],
        "approved_brief": state.get("brief"),
        "approved_product_plan": state.get("product_plan"),
        "qa_feedback": qa_feedback,
    }
    if os.getenv("LLM_MODE", "mock").lower() == "mock":
        tasks = [
            "Implement the approved user story and its acceptance criteria.",
            "Add focused unit and integration tests.",
        ]
        if qa_feedback and qa_feedback.get("defects"):
            tasks.append("Address QA defects: " + "; ".join(qa_feedback["defects"]))
        plan = ImplementationPlan(
            summary="Implement the smallest testable slice of the approved scope.",
            tasks=tasks,
            files_or_components=["Application service", "User-facing interface", "Automated tests"],
            qa_guidance=["Cover the primary path and invalid input."],
        )
    else:
        plan = _ask_model(
            ImplementationPlan,
            "Developer",
            "Create an implementation plan only; do not claim to have changed files. "
            "Follow the approved MVP scope and use QA feedback to plan any requested rework.",
            context,
        )
    return {
        "implementation_plan": plan.model_dump(mode="json"),
        "status": "implementation_planned",
    }


def _run_app_tests(app_dir: Path, notes: str) -> QAReport:
    defects = []
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", "-v", "--tb=short", "tests"],
            cwd=app_dir,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output = exc.stderr or exc.stdout or ""
        if isinstance(output, bytes):
            output = output.decode("utf-8", errors="replace")
        test_ids = []
        passed = False
        defects.append("pytest exceeded the 60-second timeout.")
        if output:
            defects.append(output[-4000:])
    else:
        output = "\n".join(part for part in (completed.stdout, completed.stderr) if part).strip()
        test_ids = [
            line.strip().split(" ", maxsplit=1)[0]
            for line in output.splitlines()
            if "::" in line and (" PASSED" in line or " FAILED" in line or " ERROR" in line)
        ]
        passed = completed.returncode == 0 and bool(test_ids)
        if completed.returncode != 0:
            defects.append(f"pytest exited with status {completed.returncode}.")
        if not test_ids:
            defects.append("pytest did not report any test cases.")
        if not passed and output:
            defects.append(output[-4000:])
    return QAReport(passed=passed, tests_run=test_ids, defects=defects, notes=notes)


def run_qa(state: CompanyState) -> dict:
    qa_mode = os.getenv("QA_MODE", "sample_app").lower()
    if qa_mode == "mock":
        fail_once = os.getenv("MOCK_QA_FAIL_ONCE", "false").lower() in {"1", "true", "yes"}
        failed_before = state.get("revision_count", 0) > 0
        report = QAReport(
            passed=not (fail_once and not failed_before),
            tests_run=["Acceptance criteria reviewed", "Primary path checked", "Invalid input considered"],
            defects=[] if not (fail_once and not failed_before) else ["Handle the invalid-input case."],
            notes="Mock QA report; no application code was executed.",
        )
    elif qa_mode == "sample_app":
        app_dir = Path(__file__).resolve().parents[2] / "examples" / "translation_web"
        report = _run_app_tests(
            app_dir,
            "Executed pytest against the bundled Vietnamese-English-Japanese translation web app. "
            "This result does not validate an unrelated requested feature.",
        )
    elif qa_mode == "crm_app":
        app_dir = Path(__file__).resolve().parents[2] / "examples" / "crm_app"
        report = _run_app_tests(
            app_dir,
            "Executed pytest against the bundled CRM web app.",
        )
    else:
        raise ValueError(
            f"Unsupported QA_MODE {qa_mode!r}; expected 'sample_app', 'crm_app', or 'mock'."
        )
    report_data = report.model_dump(mode="json")
    revisions = state.get("revision_count", 0) + (0 if report.passed else 1)
    return {
        "qa_report": report_data,
        "revision_count": revisions,
        "status": "qa_passed" if report.passed else "qa_failed",
    }


def run_qc(state: CompanyState) -> dict:
    if os.getenv("LLM_MODE", "mock").lower() == "mock":
        report = QCReport(
            accepted=True,
            findings=["Business acceptance criteria are present and traceable."],
            notes="Mock QC report; validate with a real user before production.",
        )
    else:
        report = _ask_model(
            QCReport,
            "QC / Business Validator",
            "Validate business fit and traceability against the approved brief and QA report. "
            "Do not mark accepted when a required criterion is unmet.",
            {
                "approved_brief": state.get("brief"),
                "qa_report": state.get("qa_report"),
                "implementation_plan": state.get("implementation_plan"),
            },
        )
    return {
        "qc_report": report.model_dump(mode="json"),
        "status": "awaiting_release_approval" if report.accepted else "qc_rejected",
    }
