"""
Bridge between Python tests and Playwright MCP server
Generates investigation prompts for AI agent (manual workflow)
Now enhanced with Pydantic AI Agent for automated fixes
"""

import os
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field
from pydantic_ai import Agent
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


# Pydantic models for structured outputs
class SelectorSuggestion(BaseModel):
    """A suggested selector with reasoning"""

    selector: str = Field(
        description="The actual selector code to use (e.g., page.get_by_role('button'))"
    )
    selector_type: str = Field(
        description="Type of selector: semantic, data-attribute, or css"
    )
    reasoning: str = Field(description="Why this selector is recommended")
    stability_score: int = Field(
        description="Stability rating from 1-10, where 10 is most stable"
    )


class SelectorInvestigation(BaseModel):
    """Complete investigation result with multiple selector suggestions"""

    original_selector: str = Field(description="The selector that failed")
    element_description: str = Field(description="What element we're looking for")
    suggestions: List[SelectorSuggestion] = Field(
        description="List of alternative selectors, ordered by stability"
    )
    page_analysis: str = Field(description="General analysis of the page state")
    console_errors: Optional[str] = Field(
        default=None, description="Any console errors found"
    )


class MCPBridge:
    """
    Interface to Playwright MCP server for AI-powered investigations

    Now supports two modes:
    1. Manual workflow: Generates prompts for copy-paste to Copilot
    2. Automated workflow: Pydantic AI Agent with OpenAI (Option 1)
    """

    def __init__(self):
        self.mcp_server_running = False
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.agent = None

        if self.openai_api_key:
            # Set the API key in environment for Pydantic AI
            os.environ["OPENAI_API_KEY"] = self.openai_api_key

            # Create Pydantic AI Agent with OpenAI model
            # output_type defines the structured response model
            self.agent = Agent(
                "openai:gpt-4o-mini",
                output_type=SelectorInvestigation,
                system_prompt="""You are a Playwright test automation expert.
You will investigate web pages and suggest better selectors for tests.
Always prefer semantic selectors (getByRole, getByText) over CSS selectors.
Analyze the page accessibility and structure to find stable, maintainable selectors.

For each selector suggestion, provide:
1. The actual Playwright selector code
2. The type: semantic, data-attribute, or css  
3. Clear reasoning why it's stable
4. A stability score from 1-10

Order suggestions by stability (best first).""",
            )

    def auto_investigate_with_mcp(
        self, page_url: str, failed_selector: str, element_description: str
    ) -> Optional[SelectorInvestigation]:
        """
        Automated investigation using Pydantic AI Agent

        This implements Approach 1 from AUTO_FIX_APPROACHES.md using Pydantic AI

        Args:
            page_url: The URL to investigate
            failed_selector: The selector that didn't work
            element_description: Human description of what element to find

        Returns:
            Structured investigation result with selector suggestions, or None if agent unavailable
        """
        if not self.agent:
            print("⚠️  OpenAI API key not configured, falling back to manual workflow")
            return None

        try:
            print("🤖 Starting automated investigation with Pydantic AI Agent...")
            print(f"   URL: {page_url}")
            print(f"   Failed selector: {failed_selector}")

            # Build user prompt for the agent
            user_prompt = f"""I need help fixing a Playwright test selector that's failing.

Navigate to: {page_url}
Failed selector: {failed_selector}
Element I'm looking for: {element_description}

Please:
1. Analyze the page structure at {page_url}
2. Find the element that matches: {element_description}
3. Suggest 3 alternative selectors in order of stability
4. For each suggestion, explain why it's stable and rate its stability (1-10)

Provide structured recommendations with the actual Playwright selector code."""

            # Run the agent synchronously
            result = self.agent.run_sync(user_prompt)
            investigation = result.output

            print(
                f"✅ Investigation complete! Found {len(investigation.suggestions)} suggestions"
            )
            return investigation

        except Exception as e:
            print(f"❌ Auto-investigation failed: {str(e)}")
            return None

    def investigate_page(self, url: str) -> Dict[str, Any]:
        """
        Generate prompt for AI to investigate a page

        Note: Screenshot NOT sent to MCP - AI will navigate to live page

        Args:
            url: The page URL where test failed

        Returns:
            Investigation prompt and metadata
        """
        prompt = f"""@playwright Please navigate to {url} and investigate.

Take a snapshot of the current page and help me understand:
1. What are all the interactive elements on this page?
2. List key elements with their recommended selectors (role, text, data-testid)
3. Are there any error messages or console errors visible?
4. What is the general state of the page?

Please provide specific selector recommendations for the main interactive elements.
"""

        return {
            "url": url,
            "investigation_prompt": prompt,
            "how_to_use": "Copy the prompt above and send to VS Code Copilot",
            "mcp_available": True,
        }

    def find_element_alternatives(
        self, failed_selector: str, element_description: str, page_url: str
    ) -> Dict[str, Any]:
        """
        Generate prompt for AI to find alternative selectors

        Args:
            failed_selector: The selector that didn't work
            element_description: Human description of element
            page_url: Page where element should exist

        Returns:
            Alternative selector investigation prompt
        """
        prompt = f"""@playwright Please help me find a better selector.

Navigate to: {page_url}

The selector that failed: {failed_selector}
Element I'm looking for: {element_description}

Please:
1. Take a snapshot of the page
2. Locate the element matching: {element_description}
3. Suggest 3 alternative selectors in order of stability:
   - Semantic selector (by role/label/text)
   - Data attribute selector (data-testid, data-test, etc)
   - CSS selector (as last resort)
4. For each suggestion, test if it works and explain why it's stable

Provide the exact selector code I can use in my test.
"""

        return {
            "failed_selector": failed_selector,
            "investigation_prompt": prompt,
            "page_url": page_url,
            "how_to_use": "Send this prompt to Copilot to get working selectors",
        }

    def analyze_error(
        self, error_message: str, test_code: str, page_url: str
    ) -> Dict[str, Any]:
        """
        Generate prompt for AI to analyze test error

        Args:
            error_message: The error from test failure
            test_code: The test code that failed
            page_url: Page where error occurred

        Returns:
            Error analysis investigation prompt
        """
        prompt = f"""@playwright Please help me debug this test failure.

Page URL: {page_url}

Test Error:
{error_message}

Test Code Snippet:
{test_code}

Please investigate:
1. Navigate to {page_url}
2. Try to understand why this error occurred
3. Determine if this is:
   - A selector issue (element not found or changed)
   - A timing issue (element not ready)
   - A real bug in the application
   - An incorrect test expectation
4. Suggest a fix with updated code

Provide specific recommendations to resolve this failure.
"""

        return {
            "error": error_message,
            "analysis_prompt": prompt,
            "page_url": page_url,
            "how_to_use": "Share this with Copilot for detailed failure analysis",
        }

    def investigate_timeout(
        self, page_url: str, action_description: str
    ) -> Dict[str, Any]:
        """
        Generate prompt for timeout investigation

        Args:
            page_url: Page where timeout occurred
            action_description: What action timed out

        Returns:
            Timeout investigation prompt
        """
        prompt = f"""@playwright Please investigate a timeout issue.

Navigate to: {page_url}
Action that timed out: {action_description}

Please check:
1. Does the page load completely?
2. Are there any loading spinners or async operations?
3. Check browser console for JavaScript errors
4. Check network tab for failed/slow requests
5. Is the element truly missing or just slow to appear?

Recommend:
- Appropriate wait strategies (waitForLoadState, waitForSelector, etc)
- Alternative selectors if element exists but isn't found
- Whether this is a real application issue

Provide code examples for proper waiting.
"""

        return {
            "investigation_prompt": prompt,
            "page_url": page_url,
            "how_to_use": "Use Copilot with MCP to diagnose timeout causes",
        }


# Singleton instance for easy import
mcp_bridge = MCPBridge()
