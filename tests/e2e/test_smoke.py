from playwright.sync_api import Page

def test_application_is_accessible(page: Page):
    response = page.goto("/")
    assert response is not None
    assert response.status == 200
