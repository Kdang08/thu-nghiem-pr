from pydantic import BaseModel, Field


class UserStory(BaseModel):
    title: str
    description: str
    acceptance_criteria: list[str] = Field(min_length=1)


class BusinessBrief(BaseModel):
    problem: str
    goals: list[str]
    user_stories: list[UserStory]
    assumptions: list[str]
    open_questions: list[str]


class ProductPlan(BaseModel):
    mvp_scope: list[str] = Field(min_length=1)
    deferred_scope: list[str]
    prioritization_rationale: str
    risks: list[str]


class ImplementationPlan(BaseModel):
    summary: str
    tasks: list[str]
    files_or_components: list[str]
    qa_guidance: list[str]


class QAReport(BaseModel):
    passed: bool
    tests_run: list[str]
    defects: list[str]
    notes: str


class QCReport(BaseModel):
    accepted: bool
    findings: list[str]
    notes: str
