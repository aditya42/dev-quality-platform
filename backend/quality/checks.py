import os

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

base = os.environ["QA_FIXTURE"]


@pytest.fixture
def page():
    with sync_playwright() as browser_api:
        browser = browser_api.chromium.launch()
        try:
            tab = browser.new_page()
            tab.goto(base)
            yield tab
        finally:
            browser.close()


def test_checkout(page):
    page.get_by_role("button", name="Pay").click()
    expect(page.locator("#receipt")).to_have_text("Paid")


def test_cart(page):
    page.get_by_role("button", name="Add").click()
    expect(page.locator("#cart")).to_have_text("1 item")


def test_decline():
    response = httpx.post(base + "/pay?declined=true")
    assert response.status_code == 402 and response.json()["detail"] == "Declined"


def test_no_stock():
    response = httpx.post(base + "/pay?stock=0")
    assert response.status_code == 409 and response.json()["detail"] == "No stock"
