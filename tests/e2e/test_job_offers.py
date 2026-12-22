from playwright.sync_api import Page, expect


def test_filter_offers_by_title(authenticated_page: Page):
    navigation = authenticated_page.get_by_test_id("navigation")
    job_offers = navigation.get_by_test_id("job-offers")
    job_offers.get_by_role("button").click()

    offers_page = authenticated_page.get_by_test_id("page-job-offers")
    search_input = offers_page.get_by_test_id("field-filter_q").locator("input")

    offers_table = offers_page.get_by_test_id("job-offers-table")
    expect(offers_table.get_by_text("Automation Tester", exact=True)).to_be_visible()
    expect(offers_table.get_by_text("Data Engineer", exact=True)).to_be_visible()

    search_input.fill("Python Developer")
    offers_page.get_by_test_id("search").get_by_role("button").click()

    expect(offers_table.get_by_text("Python Developer", exact=True)).to_be_visible()

    expect(offers_table.get_by_text("Automation Tester", exact=True)).to_have_count(0)

    expect(offers_table.get_by_text("Data Engineer", exact=True)).to_have_count(0)


def test_create_job_offer(authenticated_page: Page):
    title = "E2E Python Developer"
    company = "E2E Test Company"
    url = "https://example.com/jobs/e2e-python-developer"

    navigation = authenticated_page.get_by_test_id("navigation")
    navigation.get_by_test_id("job-offers").get_by_role("button").click()

    offers_page = authenticated_page.get_by_test_id("page-job-offers")
    table = offers_page.get_by_test_id("job-offers-table")
    row = table.locator(".slick-row").filter(has=authenticated_page.get_by_text(title, exact=True))
    expect(table).to_be_visible()
    expect(row).to_have_count(0)
    offers_page.get_by_test_id("add-offer").get_by_role("button").click()

    editor = authenticated_page.get_by_test_id("offer-editor")

    # Act — fill and submit the form
    editor.get_by_test_id("field-title").locator("input").fill(title)
    editor.get_by_test_id("field-company").locator("input").fill(company)
    editor.get_by_test_id("field-url").locator("input").fill(url)

    editor.get_by_test_id("save").get_by_role("button").click()

    expect(editor).to_be_hidden()
    expect(row.get_by_text(title, exact=True)).to_be_visible()
    expect(row.get_by_text(company, exact=True)).to_be_visible()

    navigation.get_by_test_id("dashboard").get_by_role("button").click()
    expect(authenticated_page.get_by_test_id("page-dashboard")).to_be_visible()
    navigation.get_by_test_id("job-offers").get_by_role("button").click()

    expect(row.get_by_text(title, exact=True)).to_be_visible()
    expect(row.get_by_text(company, exact=True)).to_be_visible()
