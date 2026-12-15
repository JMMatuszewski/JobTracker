# UI locators

Use labelled controls, headings, link names and button names where reliable. The identifiers below are literal data-testid values unless marked as HTML IDs. Hyphens and underscores are significant. Scope repeated actions to the active page, dialog, contract or frame. Numeric suffixes describe application data.

## Rendering and state

- Native account forms are ordinary HTML. Bokeh renders controls in open shadow roots. The test ID usually belongs to the outer host. Use the button, textbox, select or checkbox inside it for actions and disabled state. A Bokeh model name by itself has no DOM guarantee.
- The authenticated document stays at /. Identify navigation by its active host with aria-current=page, the document title and the page container. The container can precede data. Wait for the intended table, empty state or summary and completion of aria-busy on the page. An open WebSocket is normal.
- Select options by visible text. Browser values can differ from API enum keys. Autocomplete suggestions are transient. Prefer visible option text and the named input. Dates and times have separate controls.
- DataTable virtualizes rows. Scroll within the table and identify the record by its visible business data. Row positions, generated numbers, SlickGrid classes, Bokeh model IDs, shadow-root depth and calendar URL fragments are implementation details. XPath cannot cross a shadow boundary.
- Tab titles and chart canvas marks do not each have a test ID. Scope by the named plot or tabs, then use visible labels, accessible controls, sample summaries and linked data tables. Some plots only exist with eligible data. Tab content is built lazily.
- Confirmation panels in the main app are inline. The playground also includes native dialogs and a modal dialog. Reloading or replacing a view can detach elements and frames.

## Authentication and shell

| Area | Identifiers |
| --- | --- |
| Native forms | page-login, page-register, page-password, page-logout |
| Sign in | login-username, login-password, remember-me, login-submit, register |
| Registration | register-username, register-email, register-password, register-confirmation, register-submit, back-to-login |
| Feedback | auth-error, session-expired, registered, notification |
| Password and logout | password-current-password, password-password, password-confirmation, password-submit, logout, logout-submit, cancel |
| Shell | signed-in-user, navigation, dashboard, job-offers, recruitment, analytics, profile, administration, playground |
| Main views | page-dashboard, page-job-offers, page-recruitment, page-analytics, page-profile, page-administration |
| Profile and sessions | profile-username, profile-email, save-profile, change-password, manage-sessions, sessions-table, current-session, revoke-session, revoke-all-other-sessions, session-confirmation, confirm-revocation, back-to-profile |
| Admin | users-table, activate, deactivate, activation-confirmation, confirm-deactivation, technology-name, add-technology |

Administration requires the role. The playground link is excluded in production. Sessions stay in page-profile. A successful registration renders the login form with a status message.

## Dashboard and offers

Dashboard buttons include dashboard-total, dashboard-active, dashboard-saved, dashboard-applied, dashboard-awaiting, dashboard-offers_received, dashboard-accepted, dashboard-conversion, dashboard-expiring, dashboard-no_response, dashboard-high_rated and dashboard-upcoming. Counts vary. The two lists are recent-activity and upcoming-events.

| Operation | Identifiers |
| --- | --- |
| Offer filters | offer-filters, field-filter_q, field-filter_location, field-filter_category, field-filter_seniority, field-filter_technology, filter_status, filter_availability, filter_arrangement, filter_contract, dashboard_focus |
| Apply and order | search, clear-filters, show-deleted, offer_sort, page_size, previous, page-info, next |
| Results | job-offers-table, offers-empty, toggle-columns, offer-columns, select-page, clear-selection, selected-count |
| Single offer | add-offer, edit, duplicate, history, offer-history, back |
| Bulk controls | bulk_status, change-status, bulk_availability, change-availability, delete, restore, permanently-delete, bulk-confirmation, confirm-delete, cancel |
| CSV | export-all, export-all-deleted, export-filtered, export-selected, import-csv, import-mode, download-template, csv-frame, import-preview, import-errors, confirm-import, import-result, back-to-offers |

The CSV upload iframe contains csv-file and csv-preview. A preview makes no changes. Export triggers a browser download. Changing a filter, sort or page size clears the results until Search. Selection is page-local. At least one column stays visible.

## Editors, calendar and attachments

- offer-editor and event-editor contain save. Most field IDs start with field- and retain the API field's underscores, including field-title, field-company, field-url, field-required_technologies, field-offer_id, field-status and field-meeting_url. Tag actions include add-required_technologies. Existing tag removal controls are numbered and may change after edits.
- add-contract creates a contract-row with contract-kind, contract-currency, contract-basis, contract-period, contract-minimum, contract-maximum and remove-contract. Scope repeated controls to the relevant row.
- Calendar and Table use calendar and table buttons on page-recruitment. Other controls include add-event, refresh, show-all-events, recruitment-table, events-empty, edit-event, delete-event, delete-confirmation, confirm-delete and back-to-events.
- The calendar-frame iframe contains calendar, calendar-prev, calendar-next, calendar-today, calendar-dayGridMonth, calendar-timeGridWeek and calendar-timeGridDay. Event nodes use event-{event ID}. Segments of one multi-day event can repeat. The selected event carries aria-current=true. A reschedule reverts visually until the API saves and reloads the frame.
- Warsaw wall-clock controls are start_date, start_hour, start_minute, start_second and conditional start_fold, with the equivalent end_ controls. Conflicts expose overlap-warning, confirm-overlap and cancel-overlap.
- Event details include history, event-history, attachments and back-to-editor. The attachment-frame iframe contains attachment-file and attachment-upload. File actions use download-{attachment ID} and delete_attachment-{attachment ID}. Confirm with attachment-confirmation and confirm-attachment-deletion.

## Analytics

Global controls include analytics-date-basis, analytics-start-date, analytics-end-date, field-analytics_company, field-analytics_location, field-analytics_category, field-analytics_seniority, field-analytics_technology, analytics-contract, analytics-arrangement, analytics-status, analytics-availability, analytics-technology-role, analytics-attractiveness, analytics-chance, apply-filters and clear-filters. Check analytics-sample or analytics-empty.

Within analytics-tabs, use Market, Salary, Recruitment and Ratings. Examples include market-dimension, market-top, market-frequency, demand-dimension, demand-left, demand-right, technology-comparison, salary-group, salary-dimension, salary-histogram, salary-box, salary-experience, salary-offers, salary-selection, performance-split, conversions, durations, ratings-split, rating-scatter and rating-table.

## Playground

The standalone /playground page intentionally mixes conventions. Stable test IDs include choose-alpha, choose-beta and dynamic-id. The latter has a different HTML ID on each load. HTML IDs include delay, replace, dynamic, disabled, hidden, covered, mouse, keys, dialog, popup, fetch, retry, network, single, multiple, shadow, scroll, storage-value, start-clock and reset. The iframe titles are Outer frame and Inner frame. Browser storage exercises use only playground keys.
