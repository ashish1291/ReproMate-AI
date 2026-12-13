from pathlib import Path
import re

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from Backend.schemas import (
    BugAnalysisRequest,
    BugAnalysisResponse,
    TestRunRequest,
    TestRunResponse,
    FinalBugReportRequest,
    FinalBugReportResponse,
    TestHistoryResponse
)

from Backend.ai_service import analyze_bug_with_ai
from Backend.test_planner import generate_test_plan
from Backend.playwright_runner import run_website_check

from Backend.database import (
    initialize_database,
    save_test_history,
    get_test_history
)


# =====================================
# APPLICATION SETUP
# =====================================

app = FastAPI(
    title="ReproMate AI",
    description="AI-powered website debugging assistant",
    version="1.0.0"
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent

FRONTEND_DIR = PROJECT_ROOT / "frontend"
STATIC_DIR = FRONTEND_DIR / "static"
EVIDENCE_DIR = PROJECT_ROOT / "Backend" / "evidence"

STATIC_DIR.mkdir(parents=True, exist_ok=True)
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

initialize_database()

app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static"
)


# =====================================
# HELPER: ANALYZE TEST OUTPUT
# =====================================

def analyze_test_output(test_output):

    output = test_output or ""

    failed_step = None
    expected_vs_actual = None
    error_explanation = None
    suggested_fix = None

    # Initialize observed behavior values
    observed_expected_behavior = None
    observed_actual_behavior = None

    # Check browser monitoring errors first
    browser_errors = []

    if "JavaScript Runtime Errors:" in output:
        browser_errors.append("JavaScript runtime errors")

    if "Browser Console Errors:" in output:
        browser_errors.append("Browser console errors")

    if "Network Errors:" in output:
        browser_errors.append("Network errors")

    if browser_errors:

        failed_step = "Browser error monitoring"

        expected_vs_actual = (
            "Expected: No unexpected browser errors.\n"
            "Actual: " + ", ".join(browser_errors) + " detected."
        )

        error_explanation = (
            "The browser detected "
            + ", ".join(browser_errors)
            + ". Review the detailed error entries in the test output."
        )

        suggested_fix = (
            "Inspect JavaScript runtime and console errors. "
            "Resolve failed network requests. If these were intentional "
            "test errors, remove the test trigger before production."
        )

    # Check normal test execution failures
    elif "Test failed:" in output:

        error_line = output.split(
            "Test failed:", 1
        )[1].split(
            "Completed steps:", 1
        )[0].strip()

        error_explanation = error_line

        completed_section = ""

        if "Completed steps:" in output:

            completed_section = output.split(
                "Completed steps:", 1
            )[1].split(
                "Evidence:", 1
            )[0]

        completed_numbers = re.findall(
            r"Step\s+(\d+):",
            completed_section
        )

        next_step = (
            max(map(int, completed_numbers)) + 1
            if completed_numbers else 1
        )

        if "Expected text" in error_line:

            failed_step = (
                f"Step {next_step}: Expected text verification"
            )

            match = re.search(
                r"Expected text '(.+?)' was not found\. Actual text: '(.+?)'",
                error_line,
                re.DOTALL
            )

            if match:

                observed_expected_behavior = match.group(1).strip()
                observed_actual_behavior = match.group(2).strip()

                expected_vs_actual = (
                    f"Expected: {observed_expected_behavior}\n"
                    f"Actual: {observed_actual_behavior}"
                )

            suggested_fix = (
                "Compare the expected text with the actual page content. "
                "Verify the website workflow and its response handler."
            )

        elif (
            "Locator.click" in error_line
            or "click" in error_line.lower()
        ):

            failed_step = f"Step {next_step}: Button click"

            suggested_fix = (
                "Verify that the CSS selector matches the intended "
                "button and that the button is visible and enabled."
            )

        else:

            failed_step = (
                f"Step {next_step}: Browser test execution"
            )

            suggested_fix = (
                "Inspect the error details, reproduce the failing step, "
                "and correct the underlying website or test-plan issue."
            )

    elif "FAIL" in output.upper():

        failed_step = "Browser test execution"

        error_explanation = (
            "The browser test reported a failure."
        )

        suggested_fix = (
            "Review the complete test output and screenshot evidence "
            "to identify the failing action."
        )

    return {
        "failed_step": failed_step,
        "expected_vs_actual": expected_vs_actual,
        "error_explanation": error_explanation,
        "suggested_fix": suggested_fix,
        "observed_expected_behavior": observed_expected_behavior,
        "observed_actual_behavior": observed_actual_behavior
    }


# =====================================
# HOME
# =====================================

@app.get("/")
def home():

    return {
        "message": "Welcome to ReproMate AI",
        "status": "Backend is running"
    }


# =====================================
# HEALTH CHECK
# =====================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy"
    }


# =====================================
# FRONTEND DASHBOARD
# =====================================

@app.get("/app")
def serve_frontend():

    app_file = FRONTEND_DIR / "app.html"

    if not app_file.is_file():

        raise HTTPException(
            status_code=404,
            detail="Dashboard file frontend/app.html was not found."
        )

    return FileResponse(app_file)


# =====================================
# SAMPLE LOGIN TEST WEBSITE
# =====================================

@app.get("/test-app")
def serve_test_app():

    app_file = FRONTEND_DIR / "index.html"

    if not app_file.is_file():

        raise HTTPException(
            status_code=404,
            detail="Test application frontend/index.html was not found."
        )

    return FileResponse(app_file)


# =====================================
# REDIRECT SECURITY TEST PAGE
# =====================================

@app.get("/redirect-test")
def serve_redirect_test():

    app_file = FRONTEND_DIR / "redirect-test.html"

    if not app_file.is_file():

        raise HTTPException(
            status_code=404,
            detail="Redirect test page was not found."
        )

    return FileResponse(app_file)
# =====================================
# JAVASCRIPT ERROR TEST PAGE
# =====================================

@app.get("/javascript-error-test")
def serve_javascript_error_test():

    app_file = FRONTEND_DIR / "javascript-error-test.html"

    if not app_file.is_file():
        raise HTTPException(
            status_code=404,
            detail="JavaScript error test page was not found."
        )

    return FileResponse(app_file)


# =====================================
# NETWORK ERROR TEST PAGE
# =====================================

@app.get("/network-error-test")
def serve_network_error_test():

    app_file = FRONTEND_DIR / "network-error-test.html"

    if not app_file.is_file():
        raise HTTPException(
            status_code=404,
            detail="Network error test page was not found."
        )

    return FileResponse(app_file)
# =====================================
# AI BUG ANALYSIS
# =====================================

@app.post(
    "/api/analyze",
    response_model=BugAnalysisResponse
)
def analyze_bug(request: BugAnalysisRequest):

    try:

        result = analyze_bug_with_ai(
            request.description,
            request.log_text
        )

        return BugAnalysisResponse(**result)

    except Exception as exc:

        print(f"AI ANALYSIS ERROR: {exc}")

        raise HTTPException(
            status_code=500,
            detail="AI bug analysis failed."
        ) from exc


# =====================================
# PLAYWRIGHT TEST
# =====================================

@app.post(
    "/api/run-test",
    response_model=TestRunResponse
)
def run_test(request: TestRunRequest):

    try:

        actions = generate_test_plan(
            str(request.website_url),
            request.workflow_instructions,
            request.expected_result
        )

        print("GENERATED TEST PLAN:", actions)

        result = run_website_check(
            str(request.website_url),
            actions
        )

        return TestRunResponse(
            status=result["status"],
            output=result["output"]
        )

    except Exception as exc:

        print(f"PLAYWRIGHT TEST ERROR: {exc}")

        raise HTTPException(
            status_code=502,
            detail="Website test execution failed."
        ) from exc


# =====================================
# FINAL BUG REPORT
# =====================================

@app.post(
    "/api/final-report",
    response_model=FinalBugReportResponse
)
def generate_final_report(request: FinalBugReportRequest):

    bug = request.bug_analysis
    test = request.test_result

    output = test.output or ""

    # Extract screenshot evidence
    evidence = []

    if "Evidence:" in output:

        evidence_section = output.split(
            "Evidence:", 1
        )[1]

        evidence = [
            line.strip()
            for line in evidence_section.splitlines()
            if line.strip()
        ]

    # Analyze test output
    details = analyze_test_output(output)

    # Create final report
    report = FinalBugReportResponse(

        bug_title=bug.bug_title,
        summary=bug.summary,
        severity=bug.severity,
        possible_cause=bug.possible_cause,

        # Prefer actual browser-observed behavior
        expected_behavior=(
            details["observed_expected_behavior"]
            or bug.expected_behavior
        ),

        actual_behavior=(
            details["observed_actual_behavior"]
            or bug.actual_behavior
        ),

        reproduction_steps=bug.reproduction_steps,

        test_status=test.status,
        test_output=test.output,

        evidence=evidence,

        failed_step=details["failed_step"],
        expected_vs_actual=details["expected_vs_actual"],
        error_explanation=details["error_explanation"],
        suggested_fix=details["suggested_fix"]
    )

    # Save report in database
    try:

        save_test_history(
            str(request.website_url),
            report.model_dump()
        )

    except Exception as exc:

        print(f"TEST HISTORY SAVE ERROR: {exc}")

    return report


# =====================================
# TEST HISTORY
# =====================================

@app.get(
    "/api/test-history",
    response_model=TestHistoryResponse
)
def retrieve_test_history():

    try:

        history = get_test_history()

        return TestHistoryResponse(
            total_records=len(history),
            history=history
        )

    except Exception as exc:

        print(f"TEST HISTORY ERROR: {exc}")

        raise HTTPException(
            status_code=500,
            detail="Could not load test history."
        ) from exc


# =====================================
# SCREENSHOT EVIDENCE
# =====================================

@app.get(
    "/api/evidence/{test_folder}/{filename}"
)
def get_evidence(test_folder: str, filename: str):

    # Validate generated test folder
    if not re.fullmatch(
        r"test_[a-f0-9]{8}",
        test_folder
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid test folder."
        )

    # Validate screenshot filename
    if not re.fullmatch(
        r"(?:step_[0-9]{2}_[a-z_]+|failure)\.png",
        filename
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid evidence filename."
        )

    file_path = EVIDENCE_DIR / test_folder / filename

    if not file_path.is_file():

        raise HTTPException(
            status_code=404,
            detail="Screenshot not found."
        )

    return FileResponse(
        path=file_path,
        media_type="image/png"
    )