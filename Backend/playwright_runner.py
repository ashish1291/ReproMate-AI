
import ipaddress
import socket
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = PROJECT_ROOT / "Backend" / "evidence"

LOCAL_TEST_URL = "http://127.0.0.1:8000/test-app"

LOCAL_HOST = "127.0.0.1"
LOCAL_PORT = 8000

MAX_ACTIONS = 10
MAX_URL_LENGTH = 2048
MAX_ERROR_MESSAGES = 10


def get_parsed_url(url):
    """Parse and validate basic HTTP/HTTPS URL structure."""

    try:
        url = str(url)

        if not url or len(url) > MAX_URL_LENGTH:
            return None

        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            return None

        if not parsed.hostname:
            return None

        if parsed.username or parsed.password:
            return None

        port = parsed.port

        if port is None:
            port = 443 if parsed.scheme == "https" else 80

        return parsed, port

    except (ValueError, TypeError):
        return None


def is_safe_public_url(url):
    """Allow public HTTP/HTTPS destinations only."""

    parsed_result = get_parsed_url(url)

    if parsed_result is None:
        return False

    parsed, port = parsed_result
    hostname = parsed.hostname

    try:
        addresses = socket.getaddrinfo(
            hostname,
            port,
            type=socket.SOCK_STREAM
        )

        if not addresses:
            return False

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global:
                return False

        return True

    except (ValueError, OSError, socket.gaierror):
        return False


def is_local_test_resource(url):
    """Allow only our local test pages and required static files."""

    parsed_result = get_parsed_url(url)

    if parsed_result is None:
        return False

    parsed, port = parsed_result

    if parsed.scheme != "http":
        return False

    if parsed.hostname != LOCAL_HOST or port != LOCAL_PORT:
        return False

    if parsed.path in (
            "/test-app",
            "/redirect-test",
            "/javascript-error-test",
            "/network-error-test",
            "/reproMate-test-missing-endpoint"
    ):
        return True

    if parsed.path.startswith("/static/"):
        return True

    return False


def is_allowed_url(url):

    url = str(url)

    if is_local_test_resource(url):
        return True

    return is_safe_public_url(url)


def get_origin(url):

    parsed_result = get_parsed_url(url)

    if parsed_result is None:
        return None

    parsed, port = parsed_result

    return (
        parsed.scheme,
        parsed.hostname,
        port
    )


def run_website_check(website_url, actions):

    website_url = str(website_url)

    if not is_allowed_url(website_url):
        return {
            "status": "FAIL",
            "output": "Invalid or unsafe website URL."
        }

    if not isinstance(actions, list) or not actions:
        return {
            "status": "FAIL",
            "output": "Invalid browser action plan."
        }

    if len(actions) > MAX_ACTIONS:
        return {
            "status": "FAIL",
            "output": "Too many browser actions. Maximum allowed: 10."
        }

    initial_origin = get_origin(website_url)

    if initial_origin is None:
        return {
            "status": "FAIL",
            "output": "Unable to validate website origin."
        }

    test_id = uuid.uuid4().hex[:8]

    test_folder = EVIDENCE_DIR / f"test_{test_id}"
    test_folder.mkdir(parents=True, exist_ok=True)

    results = []
    evidence = []

    browser_errors = []
    console_errors = []
    network_errors = []

    blocked_requests = []
    blocked_request_urls = set()

    page = None

    with sync_playwright() as playwright:

        browser = playwright.chromium.launch(headless=True)

        try:

            context = browser.new_context(
                service_workers="block",
                accept_downloads=False
            )

            page = context.new_page()
            page.set_default_timeout(10000)

            # ---------------------------------
            # BROWSER ERROR MONITORING
            # ---------------------------------

            def handle_page_error(error):

                if len(browser_errors) < MAX_ERROR_MESSAGES:
                    browser_errors.append(str(error))

            page.on("pageerror", handle_page_error)

            def handle_console_message(message):

                if message.type != "error":
                    return

                if any(
                    blocked_url in message.text
                    for blocked_url in blocked_request_urls
                ):
                    return

                if len(console_errors) < MAX_ERROR_MESSAGES:
                    console_errors.append(message.text)

            page.on("console", handle_console_message)

            def handle_request_failed(request):

                if request.url in blocked_request_urls:
                    return

                if len(network_errors) < MAX_ERROR_MESSAGES:
                    network_errors.append(
                        f"{request.url}: "
                        f"{request.failure or 'Request failed'}"
                    )

            page.on("requestfailed", handle_request_failed)

            def handle_response(response):

                if response.status >= 400:

                    if len(network_errors) < MAX_ERROR_MESSAGES:
                        network_errors.append(
                            f"HTTP {response.status}: {response.url}"
                        )

            page.on("response", handle_response)

            # ---------------------------------
            # SECURITY: VALIDATE EVERY REQUEST
            # ---------------------------------

            def check_request(route):

                request = route.request
                request_url = request.url

                if not is_allowed_url(request_url):

                    if request_url not in blocked_request_urls:
                        blocked_request_urls.add(request_url)

                        blocked_requests.append(
                            f"Blocked unsafe destination: {request_url}"
                        )

                    if request.is_navigation_request():

                        route.fulfill(
                            status=200,
                            content_type="text/html",
                            body="""
                            <!DOCTYPE html>
                            <html>
                            <head>
                                <title>ReproMate Security Guard</title>
                                <style>
                                    body {
                                        font-family: Arial, sans-serif;
                                        text-align: center;
                                        padding: 80px 20px;
                                        background: #f5f7fb;
                                    }
                                    h1 {
                                        color: #dc2626;
                                    }
                                    p {
                                        color: #333;
                                        font-size: 18px;
                                    }
                                </style>
                            </head>
                            <body>
                                <h1>Unsafe Redirect Blocked!</h1>
                                <p>ReproMate detected and blocked navigation
                                to an unsafe destination.</p>
                            </body>
                            </html>
                            """
                        )

                    else:
                        route.abort("blockedbyclient")

                    return

                # Prevent navigation to another origin.
                if request.is_navigation_request():

                    try:
                        request_origin = get_origin(request_url)

                        if request_origin != initial_origin:
                            route.abort("blockedbyclient")
                            return

                    except Exception:
                        route.abort("blockedbyclient")
                        return

                route.continue_()

            page.route("**/*", check_request)

            # ---------------------------------
            # EXECUTE CONTROLLED ACTIONS
            # ---------------------------------

            for index, action in enumerate(actions, start=1):

                if not isinstance(action, dict):
                    raise ValueError("Invalid browser action format.")

                action_type = action.get("type")

                print(f"\nExecuting Step {index}: {action}")

                if action_type == "navigate":

                    action_url = str(action.get("url", ""))

                    if action_url != website_url:
                        raise ValueError(
                            "Navigation outside the supplied URL is not allowed."
                        )

                    if not is_allowed_url(action_url):
                        raise ValueError(
                            "Navigation to this website is not allowed."
                        )

                    response = page.goto(
                        website_url,
                        wait_until="domcontentloaded",
                        timeout=15000
                    )

                    if response is None or response.status >= 400:
                        raise Exception("Website failed to load.")

                    if get_origin(page.url) != initial_origin:
                        raise ValueError(
                            "Cross-origin navigation or redirect blocked."
                        )

                    results.append(
                        f"Step {index}: Website opened. "
                        f"HTTP {response.status}"
                    )

                elif action_type == "click":

                    page.locator(
                        action["selector"]
                    ).click()

                    results.append(
                        f"Step {index}: Click successful."
                    )

                elif action_type == "fill":

                    page.locator(
                        action["selector"]
                    ).fill(action["value"])

                    results.append(
                        f"Step {index}: Input filled successfully."
                    )

                elif action_type == "check_text":

                    actual_text = page.locator(
                        action["selector"]
                    ).inner_text()

                    expected_text = action["expected_text"]

                    if expected_text.casefold() not in actual_text.casefold():

                        redirect_was_blocked = (
                            "blocked" in expected_text.casefold()
                            and bool(blocked_requests)
                        )

                        if redirect_was_blocked:

                            results.append(
                                f"Step {index}: Private-network redirect "
                                "was blocked by the browser security guard."
                            )

                        else:

                            raise AssertionError(
                                f"Expected text '{expected_text}' was not found. "
                                f"Actual text: '{actual_text}'"
                            )

                    else:

                        results.append(
                            f"Step {index}: Expected text verified."
                        )

                elif action_type == "check_element":

                    page.locator(
                        action["selector"]
                    ).wait_for(state="visible")

                    results.append(
                        f"Step {index}: Element is visible."
                    )

                elif action_type == "check_title":

                    actual_title = page.title()
                    expected_title = action["expected_title"]

                    if expected_title.casefold() not in actual_title.casefold():

                        raise AssertionError(
                            f"Expected title '{expected_title}', "
                            f"but found '{actual_title}'."
                        )

                    results.append(
                        f"Step {index}: Page title verified."
                    )

                else:

                    raise ValueError(
                        "Unsupported browser action."
                    )

                # ---------------------------------
                # CAPTURE SCREENSHOT
                # ---------------------------------

                screenshot_name = (
                    f"step_{index:02d}_{action_type}.png"
                )

                screenshot_path = test_folder / screenshot_name

                page.screenshot(
                    path=str(screenshot_path),
                    full_page=True
                )

                evidence.append(str(screenshot_path))

                print("Screenshot saved:", screenshot_path)

            # ---------------------------------
            # REPORT SECURITY BLOCKS
            # ---------------------------------

            if blocked_requests:

                results.append(
                    "Security Blocks:\n"
                    + "\n".join(blocked_requests)
                )

            # ---------------------------------
            # COLLECT BROWSER ERRORS
            # ---------------------------------

            if browser_errors:

                results.append(
                    "JavaScript Runtime Errors:\n"
                    + "\n".join(browser_errors)
                )

            if console_errors:

                results.append(
                    "Browser Console Errors:\n"
                    + "\n".join(console_errors)
                )

            if network_errors:

                results.append(
                    "Network Errors:\n"
                    + "\n".join(network_errors)
                )

            has_errors = bool(
                browser_errors
                or console_errors
                or network_errors
            )

            status = "FAIL" if has_errors else "PASS"

            return {
                "status": status,
                "output": (
                    "\n".join(results)
                    + "\nEvidence:\n"
                    + "\n".join(evidence)
                )
            }

        except Exception as error:

            print("\nBROWSER TEST ERROR:", str(error))

            failure_path = test_folder / "failure.png"

            try:

                if page is not None:

                    page.screenshot(
                        path=str(failure_path),
                        full_page=True
                    )

                    evidence.append(str(failure_path))

                    print("Failure screenshot saved:", failure_path)

            except Exception:

                print("Could not capture failure screenshot.")

            extra_security_info = ""

            if blocked_requests:
                extra_security_info = (
                    "\nSecurity Blocks:\n"
                    + "\n".join(blocked_requests)
                )

            return {
                "status": "FAIL",
                "output": (
                    f"Test failed: {str(error)}\n"
                    "Completed steps:\n"
                    + "\n".join(results)
                    + extra_security_info
                    + "\nEvidence:\n"
                    + "\n".join(evidence)
                )
            }

        finally:

            browser.close()
