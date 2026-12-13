
from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional


class BugAnalysisRequest(BaseModel):
    description: str = Field(min_length=5)
    log_text: str = Field(default="")


class BugAnalysisResponse(BaseModel):
    bug_title: str
    summary: str
    severity: str
    possible_cause: str
    expected_behavior: str
    actual_behavior: str
    reproduction_steps: List[str]
    test_code: str


class TestRunRequest(BaseModel):
    website_url: HttpUrl

    workflow_instructions: str = Field(
        min_length=5,
        description="Describe the workflow that should be tested"
    )

    expected_result: str = Field(
        min_length=2,
        description="What should happen when the workflow is completed"
    )


class TestRunResponse(BaseModel):
    status: str
    output: str


# Final Consolidated Bug Report
class FinalBugReportResponse(BaseModel):
    bug_title: str
    summary: str
    severity: str
    possible_cause: str
    expected_behavior: str
    actual_behavior: str
    reproduction_steps: List[str]

    test_status: str
    test_output: str
    evidence: List[str]

    failed_step: Optional[str] = None
    expected_vs_actual: Optional[str] = None
    error_explanation: Optional[str] = None
    suggested_fix: Optional[str] = None


# Request for generating the final bug report
class FinalBugReportRequest(BaseModel):
    website_url: HttpUrl
    bug_analysis: BugAnalysisResponse
    test_result: TestRunResponse


# Individual test history record
class TestHistoryItem(BaseModel):
    id: int
    created_at: str
    website_url: str
    bug_title: str
    summary: str
    severity: str
    test_status: str
    test_output: str
    evidence: List[str]

    failed_step: Optional[str] = None
    expected_vs_actual: Optional[str] = None
    error_explanation: Optional[str] = None
    suggested_fix: Optional[str] = None


# Response containing all test history records
class TestHistoryResponse(BaseModel):
    total_records: int
    history: List[TestHistoryItem]
