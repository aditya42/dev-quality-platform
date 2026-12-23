"""Exercise the browser workflow from a Linux CI runner with host networking."""
import os
from playwright.sync_api import expect, sync_playwright

with sync_playwright() as api:
    browser = api.chromium.launch()
    page = browser.new_page()
    page.goto("http://localhost:8080")
    page.get_by_placeholder("Live API token").fill(os.environ["QUALITY_TOKEN"])
    page.get_by_role("button", name="Connect", exact=True).click()
    expect(page.get_by_role("cell", name="Payments", exact=True)).to_be_visible()
    page.get_by_label("Changed files").fill("backend/quality/ShopTest.java")
    page.get_by_role("button", name="Run selected tests").click()
    output = page.locator(".console-panel pre")
    expect(output).to_contain_text('"gate": "PASS"', timeout=90000)
    expect(output).to_contain_text('"selected": 2')
    expect(output).to_contain_text('"AUTH-001"')
    expect(output).to_contain_text('"CAT-001"')
    browser.close()
