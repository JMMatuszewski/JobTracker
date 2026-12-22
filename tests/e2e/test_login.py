from playwright.sync_api import Page, expect


def test_login(page: Page):
    page.goto("/account/login")
    expect(page.get_by_test_id("login-username")).to_be_visible()
    expect(page.locator("input[type='password']")).to_be_visible()
    expect(page.get_by_test_id("login-submit")).to_be_enabled()
    expect(page.get_by_role("checkbox")).not_to_be_checked()


def test_login_form_controls(page: Page):
    page.goto("/account/login")
    login_form = page.get_by_test_id("page-login")
    username = login_form.get_by_test_id("login-username")
    password = login_form.get_by_test_id("login-password")
    expect(username).to_be_editable()
    expect(password).to_be_editable()
    submit_button = login_form.get_by_test_id("login-submit")
    expect(submit_button).to_have_count(1)


def test_successful_login(page: Page):
    username = "tester"
    password = "JobTracker-test-2026!"

    page.goto("/account/login")
    page.get_by_test_id("login-username").fill(username)
    page.get_by_test_id("login-password").fill(password)
    page.get_by_test_id("login-submit").click()

    expect(page.get_by_test_id("page-dashboard")).to_be_visible()
    expect(page.get_by_test_id("signed-in-user")).to_contain_text(username)


def test_invalid_credentials(page: Page):
    username = "tester"
    password = "IncorrectPassword123!"

    page.goto("/account/login")
    page.get_by_test_id("login-username").fill(username)
    page.get_by_test_id("login-password").fill(password)
    page.get_by_test_id("login-submit").click()

    expect(page.get_by_test_id("auth-error")).to_be_visible()
    expect(page.get_by_test_id("page-login")).to_be_visible()
    expect(page.get_by_test_id("page-dashboard")).not_to_be_visible()
