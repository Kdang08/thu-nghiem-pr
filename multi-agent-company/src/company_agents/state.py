from typing import Any, NotRequired, TypedDict


class CompanyState(TypedDict):
    idea: str
    brief: NotRequired[dict[str, Any]]
    product_plan: NotRequired[dict[str, Any]]
    scope_approved: NotRequired[bool]
    implementation_plan: NotRequired[dict[str, Any]]
    qa_report: NotRequired[dict[str, Any]]
    qc_report: NotRequired[dict[str, Any]]
    revision_count: NotRequired[int]
    release_approved: NotRequired[bool]
    status: NotRequired[str]
