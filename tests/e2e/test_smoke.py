from playwright.sync_api import Page, expect


def test_application_is_accessible(page: Page):
    response = page.goto("/")
    assert response is not None
    assert response.status == 200


def test_authenticated_application_is_accessible(
    authenticated_page: Page,
):
    expect(authenticated_page.get_by_test_id("signed-in-user")).to_be_visible()
