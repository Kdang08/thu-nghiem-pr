from company_agents.workflow import build_workflow
from langgraph.types import Command


def resume(workflow, config, result, decision):
    assert result.get("__interrupt__")
    return workflow.invoke(Command(resume=decision), config=config)


def test_scope_rejection_stops_before_development(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("QA_MODE", "mock")
    workflow = build_workflow()
    config = {"configurable": {"thread_id": "scope-rejection"}}

    result = workflow.invoke({"idea": "Add password reset", "revision_count": 0}, config=config)
    approval = result["__interrupt__"][0].value
    assert approval["gate"] == "scope"
    assert approval["product_plan"]["mvp_scope"]
    assert approval["product_plan"]["deferred_scope"]
    result = resume(workflow, config, result, {"approved": False})

    assert result["status"] == "scope_rejected"
    assert "implementation_plan" not in result


def test_qa_can_request_one_revision_before_release(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("QA_MODE", "mock")
    monkeypatch.setenv("MOCK_QA_FAIL_ONCE", "true")
    workflow = build_workflow()
    config = {"configurable": {"thread_id": "qa-revision"}}

    result = workflow.invoke({"idea": "Add password reset", "revision_count": 0}, config=config)
    result = resume(workflow, config, result, {"approved": True})

    assert result.get("__interrupt__")
    assert result["revision_count"] == 1
    assert result["qa_report"]["passed"]
    result = resume(workflow, config, result, {"approved": False})
    assert result["status"] == "release_rejected"


def test_qa_executes_sample_app_tests(monkeypatch):
    monkeypatch.setenv("QA_MODE", "sample_app")

    from company_agents.agents import run_qa

    result = run_qa({"idea": "Add password reset"})

    assert result["qa_report"]["passed"]
    assert len(result["qa_report"]["tests_run"]) >= 12
    assert any(
        "test_translation_supports_japanese_pairs" in test_id
        for test_id in result["qa_report"]["tests_run"]
    )
    assert "translation web app" in result["qa_report"]["notes"]
    assert "does not validate an unrelated" in result["qa_report"]["notes"]


def test_qa_reports_sample_app_test_failures(monkeypatch):
    import subprocess

    from company_agents import agents

    monkeypatch.setenv("QA_MODE", "sample_app")
    monkeypatch.setattr(
        agents.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args=args[0],
            returncode=1,
            stdout="tests/test_password_reset.py::test_example FAILED\n1 failed",
            stderr="",
        ),
    )

    result = agents.run_qa({"idea": "Add password reset"})

    assert not result["qa_report"]["passed"]
    assert result["qa_report"]["defects"]


def test_qa_executes_crm_app_tests(monkeypatch):
    monkeypatch.setenv("QA_MODE", "crm_app")

    from company_agents.agents import run_qa

    result = run_qa({"idea": "Build a CRM"})

    assert result["qa_report"]["passed"]
    assert any("test_customer_insert_and_report" in test_id for test_id in result["qa_report"]["tests_run"])


def test_qa_reports_sample_app_test_timeout(monkeypatch):
    import subprocess

    from company_agents import agents

    monkeypatch.setenv("QA_MODE", "sample_app")

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=60, stderr="pytest timed out")

    monkeypatch.setattr(agents.subprocess, "run", timeout)

    result = agents.run_qa({"idea": "Add password reset"})

    assert not result["qa_report"]["passed"]
    assert "pytest exceeded the 60-second timeout." in result["qa_report"]["defects"]
    assert "pytest timed out" in result["qa_report"]["defects"]
