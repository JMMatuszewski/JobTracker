# JobTracker analytics

## Scope and controls

Dashboard uses the signed-in user's non-deleted offers. Analytics starts with the same population. Choose filters and **Apply filters** to define a cohort, or **Clear filters** to return to the full population. The sample line identifies the last successful query. Tabs share that cohort. Changing a local chart selector uses the current response.

Date bounds are inclusive calendar days. Publication uses the stored publication date. Creation uses the UTC creation day. Application uses the UTC day of the earliest recorded Applied transition. With either bound set, offers missing the selected date cannot match. With no bounds they can still contribute to non-temporal summaries. There is no fallback to another date. Dates select offers, then the report uses their whole recorded history up through the query time. Application activity always uses first application dates.

Filters combine with AND. Company, category, seniority and technology match normalized names. Location is a substring search. The technology role applies when a name is supplied. Status and availability concern the current offer. Contract and arrangement match membership. Ratings are exact integers from 1 to 5. Selecting a B2B contract filters offers, so their additional UoP contracts still appear separately in the salary selector.

## Dashboard

| Indicator | Definition |
| --- | --- |
| All offers | Non-deleted offers for this account, including withdrawn and expired offers. |
| Active | Effective availability is Active. A past expiration date makes an offer Expired unless it is Withdrawn. |
| Currently saved | Current application status is Saved. |
| Applications sent | Distinct offers with at least one Applied record. |
| Awaiting response | Currently Applied with a recorded application and no subsequent recorded response. |
| Offers received and accepted | Distinct offers ever recorded at each stage. Includes direct entry. |
| Application to offer | Offers with Offer Received strictly after the first Applied timestamp, divided by recorded applications. The button opens the numerator. |
| Expiring in 3 days | Active with expiration from today through today plus three days, inclusive, in UTC. |
| No response in 14 days | Awaiting response with at least 14 elapsed days since first application. |
| Highly rated and unsent | Currently Saved, attractiveness 4 or 5 and no observed application. |
| Events in 7 days | Scheduled events starting from now through seven days ahead. Counts events, including multiple events on one offer. |

Recent activity shows the eight latest status entries. The upcoming list shows the first eight events. Times displayed in these lists use Europe/Warsaw. Clicking a metric opens the corresponding live selection. Data and time may have changed since the dashboard loaded.

## Market

For a value, share = 100 × distinct matching offers with that value / all matching offers. Blank or missing values add no observation. A zero experience requirement is a real observation. Repeated entries within an offer count once per dimension. Multiple technologies, categories, seniorities, arrangements and contracts can make percentages sum to more than 100%. Top N limits displayed rows only.

For technology comparisons choose required or optional demand and two categories or seniorities. The denominator for each series is the size of that group, including offers without the technology. An offer may belong to both groups. The combined count determines display order. Click a legend entry to hide or restore a series.

## Salary

A comparable group has exactly one contract type, currency, basis and period. No currency, tax or time conversions are made. Each offer can have at most one contract of each kind. An offer may appear in multiple groups. For the selected group the coverage table gives the following counts.

- Matching is the full cohort. Comparable means at least one bound in the selected unit.
- Count is the number of complete ranges. Minimum only and maximum only are reported separately.
- Missing equals matching minus comparable. This includes absent contracts, other units only, or a contract with both bounds absent.

Only complete ranges enter the midpoint distribution. Each observation is (minimum + maximum) / 2. Zero is valid. Midpoints and their overall arithmetic mean use Decimal. NumPy uses floats for population standard deviation (ddof 0), linear percentiles P10, Q1, median, Q3 and P90, and the histogram. For percentile fraction p, interpolate at position (n − 1) × p in the sorted sample. IQR = Q3 − Q1. Whiskers represent the smallest and largest midpoints. Outliers remain in the sample. The histogram uses up to 30 equal-width bins, with one bin for a constant sample. Bin intervals exclude the right edge except in the final bin.

A single observation has zero population deviation and equal quartiles. Empty groups have no midpoint statistics. A sparse group describes only its observations. Every complete range remains in the linked table. Only points with known experience appear on the scatter plot. Missing dates exclude observations only from monthly trends. Comparisons group complete ranges by each distinct category or seniority. Monthly bars use the selected date basis and show only observed months. Grouped means and medians use numerical midpoint values. Counts accompany each comparison. Rounding is for display.

## Recruitment performance

The funnel counts distinct offer IDs ever observed at each stage. Repeated transitions count once. Direct entry into an advanced stage contributes only recorded stages. Counts can increase between successive stages. A separate chart shows the latest stored application status.

All conversion denominators are unique offers with an Applied timestamp in the cohort. Each numerator counts unique offers with at least one qualifying record strictly after the first Applied timestamp. Responses, interviews and terminal outcomes use the earliest such record. Future history, missing dates and transitions at or before the application timestamp are ineligible for those intervals. A later reapplication does not restart the clock.

| Metric | Recorded transitions |
| --- | --- |
| Interview | HR Interview or Technical Interview |
| Offer | Offer Received |
| Acceptance | Accepted |
| Rejection | Rejected |
| Withdrawal | Withdrawn application status, independent of offer availability |
| Response | Either interview, Recruitment Task, Awaiting Decision, Offer Received, Accepted or Rejected |
| Terminal outcome | Accepted, Rejected or Withdrawn |

Response measures recorded recruitment progress. JobTracker cannot observe email or verify that contact occurred. Calendar events alone do not change stages. Withdrawal alone does not count as a response. Durations use elapsed seconds divided by 86,400 with means, medians, eligible and excluded counts. Unresolved intervals are excluded. Outcome rates need not sum to 100% because statuses can change repeatedly. A zero denominator produces a blank rate. Imported records have only the initial recorded status until further changes occur. A direct acceptance therefore need not imply a recorded application or offer.

Grouped success uses acceptances after application divided by applications in each group. Multi-value groups can overlap. Outcome tables also show matching offers, applications, interviews, offers received, acceptances, rejections and withdrawals.

## Ratings

Attractiveness and estimated chance distributions use their own available ratings. Each of the 25 rating combinations has a count. Circle size increases with frequency. Missing values are excluded only where needed and the excluded counts are shown. Chance is a subjective ordinal rating. It has no calibrated probability interpretation.

## Processing and limitations

SQLAlchemy applies ownership, soft deletion, Batch G filters and date bounds. A grouped status history query identifies first milestones. Conditional SQL counts drive dashboard metrics. Analytics fetches related collections in batches to avoid multiplying salaries by technology or history rows. Python counts distinct labels per offer. pandas explodes memberships, merges outcomes by offer ID and groups demand, outcomes and monthly salary summaries. NumPy calculates numerical distribution and duration statistics. The API returns JSON-compatible values. Bokeh renders the report using separate sources for unrelated aggregates and a shared source with stable offer IDs for salary records.

The report is descriptive, with no causal interpretation or correction for unequal follow-up time, missing data or sampling bias. It describes the user's own tracked opportunities. The backend holds the selected cohort in memory. Use narrower filters for large histories. See [TEST_DATA.md](TEST_DATA.md) for a reproducible optional sample.
