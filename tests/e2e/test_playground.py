from playwright.sync_api import Page, expect


def test_delayed_element(page: Page):
    page.goto("/playground")

    delayed_element = page.locator("#delayed")

    expect(delayed_element).to_have_count(0)

    page.get_by_role("button", name="Add delayed element").click()

    expect(delayed_element).to_be_visible()
