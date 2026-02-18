"""
Basic GitHub UI tests
These tests demonstrate the self-healing test suite with AI Test Doctor
"""

import re
from playwright.sync_api import Page, expect


def test_github_homepage_loads(page: Page):
    """Test that GitHub homepage loads successfully"""
    page.goto("https://github.com")
    # GitHub title includes marketing text, so use partial match
    expect(page).to_have_title(re.compile("GitHub"))


def test_github_search_visible(page: Page):
    """Test that search bar is visible on homepage"""
    page.goto("https://github.com")

    search_input = page.locator('[data-target="qbsearch-input.inputButton"]')
    expect(search_input).to_be_visible()


def test_github_signin_button(page: Page):
    """Test that Sign In button is accessible"""
    page.goto("https://github.com")

    # Using semantic selector (more stable)
    sign_in = page.get_by_role("link", name="Sign in")
    expect(sign_in).to_be_visible()


def test_github_pricing_navigation(page: Page):
    """Test navigation to pricing page"""
    page.goto("https://github.com")

    # Click pricing link - use first since there are multiple pricing links
    page.get_by_role("link", name="Pricing").first.click()

    # Verify we're on pricing page
    expect(page).to_have_url(re.compile(r"/pricing"))


def test_github_signup_button(page: Page):
    """Test that Sign Up button is visible"""
    page.goto("https://github.com")

    # Multiple sign up buttons may exist, find the prominent one
    signup = page.get_by_role("link", name="Sign up").first
    expect(signup).to_be_visible()
