"""
Pytest configuration and hooks for self-healing tests
"""

import pytest
from datetime import datetime


@pytest.fixture(scope="session")
def browser_context_args():
    """
    Configure browser context settings for consistent test execution

    Returns:
        dict: Browser context configuration
    """
    return {
        "viewport": {"width": 1920, "height": 1080},
        "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    }


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Pytest hook that runs after each test to capture test results

    This hook intercepts test execution and stores failure information
    for later processing by the AI Test Doctor.

    Hook lifecycle:
    1. Test runs
    2. This hook is called with test result
    3. If test failed, we store failure details
    4. Later fixture reads this info and triggers investigation
    """
    outcome = yield
    report = outcome.get_result()

    # Only process failures in the call phase (actual test execution)
    # Ignore setup/teardown failures for now
    if report.when == "call" and report.failed:
        # Store failure info on the test item for later access
        if not hasattr(item, "failure_info"):
            item.failure_info = []

        item.failure_info.append(
            {
                "test_name": item.nodeid,
                "error": str(report.longrepr),
                "timestamp": datetime.now().isoformat(),
            }
        )


@pytest.fixture(autouse=True)
def handle_test_failure(request, page):
    """
    Auto-executed fixture that handles test failures

    This fixture runs after every test. If the test failed,
    it triggers the AI Test Doctor investigation workflow:
    1. Get page URL
    2. Analyze failure with Pydantic AI
    3. Log structured investigation results

    Args:
        request: Pytest request fixture
        page: Playwright page fixture
    """
    yield  # Run the test first

    # After test completes, check if it failed
    if hasattr(request.node, "failure_info"):
        from src.ai_doctor.failure_analyzer import investigate_failure

        for failure in request.node.failure_info:
            # Get page URL if available
            page_url = "unknown"
            try:
                if not page.is_closed():
                    page_url = page.url
            except Exception as e:
                print(f"Could not get page URL: {e}")

            # Trigger AI Test Doctor investigation
            investigate_failure(
                test_name=failure["test_name"],
                error_message=failure["error"],
                screenshot_path="",  # Not needed for automated investigation
                page_url=page_url,
            )
