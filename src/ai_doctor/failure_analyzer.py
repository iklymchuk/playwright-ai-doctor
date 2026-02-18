"""
Analyzes test failures and coordinates with AI agent
"""

import re
import json
from typing import Dict, Any
from datetime import datetime

from .mcp_bridge import mcp_bridge


def investigate_failure(
    test_name: str, error_message: str, screenshot_path: str, page_url: str
) -> None:
    """
    Main entry point for failure investigation

    Workflow:
    1. Analyzes the error message
    2. Determines investigation strategy
    3. Uses Pydantic AI to get automated selector suggestions
    4. Logs results as JSON

    Args:
        test_name: Full test identifier (e.g., tests/test_github.py::test_name)
        error_message: Error traceback from pytest
        screenshot_path: Path to failure screenshot (optional)
        page_url: URL where failure occurred
    """
    print(f"\n{'='*70}")
    print("AI TEST DOCTOR - Investigating Failure")
    print(f"{'='*70}")
    print(f"Test: {test_name}")
    print(f"URL: {page_url}")

    # Categorize failure type from error message
    failure_type = categorize_failure(error_message)
    print(f"Failure Type: {failure_type}")

    # Determine investigation strategy
    if failure_type == "selector_not_found":
        investigation = investigate_selector_issue(error_message, test_name, page_url)
    elif failure_type == "timeout":
        investigation = investigate_timeout_issue(error_message, test_name, page_url)
    elif failure_type == "assertion_failed":
        investigation = investigate_assertion_failure(
            error_message, test_name, page_url
        )
    else:
        investigation = investigate_generic_failure(error_message, test_name, page_url)

    # Log investigation results as JSON
    results = {
        "timestamp": datetime.now().isoformat(),
        "test_name": test_name,
        "page_url": page_url,
        "failure_type": failure_type,
        "investigation": investigation,
    }
    
    print(f"\n{'='*70}")
    print("INVESTIGATION RESULTS:")
    print(json.dumps(results, indent=2))
    print(f"{'='*70}\n")


def categorize_failure(error_message: str) -> str:
    """
    Determine type of failure from error message

    Args:
        error_message: Error traceback string

    Returns:
        Failure category: selector_not_found, timeout, assertion_failed, or unknown
    """
    error_lower = error_message.lower()

    if (
        "locator" in error_lower
        or "selector" in error_lower
        or "not found" in error_lower
    ):
        return "selector_not_found"
    elif "timeout" in error_lower:
        return "timeout"
    elif "expected" in error_lower or "assert" in error_lower:
        return "assertion_failed"
    else:
        return "unknown"


def investigate_selector_issue(
    error: str, test_name: str, page_url: str
) -> Dict[str, Any]:
    """
    Investigate when element selector fails

    Extracts the failed selector and uses OpenAI API to find alternatives.
    Falls back to manual prompt generation if API is unavailable.
    """
    # Try to extract failed selector from error message
    selector_match = re.search(r'locator\(["\'](.+?)["\']\)', error)
    if not selector_match:
        # Try alternative pattern
        selector_match = re.search(r'Selector ["\'](.+?)["\']', error)

    failed_selector = selector_match.group(1) if selector_match else "unknown selector"

    print(f"  Failed selector: {failed_selector}")

    # Try automated investigation first (Option 1 from AUTO_FIX_APPROACHES.md)
    print("  🤖 Attempting automated investigation with OpenAI API...")
    auto_investigation = mcp_bridge.auto_investigate_with_mcp(
        page_url=page_url,
        failed_selector=failed_selector,
        element_description="the target element that should be interacted with",
    )

    if auto_investigation:
        # Success! We have automated suggestions
        print("  ✅ Automated investigation successful!")
        print(
            f"  📋 Found {len(auto_investigation.suggestions)} alternative selectors:"
        )
        for i, suggestion in enumerate(auto_investigation.suggestions, 1):
            print(
                f"     {i}. {suggestion.selector} (stability: {suggestion.stability_score}/10)"
            )

        return {
            "category": "Selector Not Found",
            "failed_selector": failed_selector,
            "automated_investigation": auto_investigation.model_dump(),
            "best_suggestion": (
                auto_investigation.suggestions[0].selector
                if auto_investigation.suggestions
                else None
            ),
            "quick_tips": [
                (
                    f"✨ AI suggested: {auto_investigation.suggestions[0].selector}"
                    if auto_investigation.suggestions
                    else "No suggestions found"
                ),
                "Review all suggestions in the failure report",
                "Test each suggested selector before committing",
                "Consider using data-testid attributes for future stability",
            ],
        }
    else:
        # Fallback to manual workflow
        print("  ℹ️  Falling back to manual investigation workflow...")
        ai_analysis = mcp_bridge.find_element_alternatives(
            failed_selector=failed_selector,
            element_description="the target element",
            page_url=page_url,
        )

        return {
            "category": "Selector Not Found",
            "failed_selector": failed_selector,
            "ai_investigation": ai_analysis,
            "quick_tips": [
                "The element selector may have changed due to UI updates",
                "Try using semantic selectors (by role, label, text) instead of CSS",
                "Use the AI investigation prompt to find the current working selector",
                "Consider using data-testid attributes for more stable selectors",
            ],
        }


def investigate_timeout_issue(
    error: str, test_name: str, page_url: str
) -> Dict[str, Any]:
    """
    Investigate timeout failures

    Timeouts can be caused by slow loading, missing elements,
    or incorrect wait strategies.
    """
    print("  Analyzing timeout issue...")

    # Try to extract what action timed out
    action_match = re.search(r"waiting for (.+?) to", error, re.IGNORECASE)
    action_description = action_match.group(1) if action_match else "element or action"

    ai_analysis = mcp_bridge.investigate_timeout(
        page_url=page_url, action_description=action_description
    )

    return {
        "category": "Timeout",
        "timeout_action": action_description,
        "ai_investigation": ai_analysis,
        "quick_tips": [
            "Element might be loading slowly - check network requests",
            "Consider using explicit waits: page.wait_for_selector()",
            "Verify the element exists at all on the current page",
            "Check browser console for JavaScript errors that might prevent rendering",
            "Use AI investigation to inspect page load state",
        ],
    }


def investigate_assertion_failure(
    error: str, test_name: str, page_url: str
) -> Dict[str, Any]:
    """
    Investigate assertion failures

    Assertions fail when expected != actual.
    This could be a real bug or outdated test expectations.
    """
    print("  Analyzing assertion failure...")

    # Try to extract expected vs actual
    expected_match = re.search(r'expected.+?["\'](.+?)["\']', error, re.IGNORECASE)
    actual_match = re.search(r'actual.+?["\'](.+?)["\']', error, re.IGNORECASE)

    expected = expected_match.group(1) if expected_match else "unknown"
    actual = actual_match.group(1) if actual_match else "unknown"

    ai_analysis = mcp_bridge.investigate_page(url=page_url)

    return {
        "category": "Assertion Failed",
        "expected_value": expected,
        "actual_value": actual,
        "ai_investigation": ai_analysis,
        "quick_tips": [
            "Verify if the application behavior changed intentionally",
            "Check if this is a real bug or outdated test expectation",
            "Use AI investigation to see current page state",
            "Review recent application changes that might affect this behavior",
            "Update test assertions if behavior change is intentional",
        ],
    }


def investigate_generic_failure(
    error: str, test_name: str, page_url: str
) -> Dict[str, Any]:
    """
    Generic failure investigation for unknown error types
    """
    print("Performing general investigation...")

    ai_analysis = mcp_bridge.investigate_page(url=page_url)

    return {
        "category": "Unknown Error",
        "ai_investigation": ai_analysis,
        "quick_tips": [
            "Review the full error message carefully",
            "Use AI agent to inspect current page state",
            "Check for recent application or test changes",
            "Verify test setup and preconditions",
            "Consider adding more specific error handling in the test",
        ],
    }
