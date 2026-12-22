from playwright.sync_api import Page, expect


def test_navigate_to_job_offers(authenticated_page: Page):
    navigation = authenticated_page.get_by_test_id("navigation")

    job_offers = navigation.get_by_test_id("job-offers")

    job_offers.get_by_role("button").click()

    expect(authenticated_page.get_by_test_id("page-job-offers")).to_be_visible()
