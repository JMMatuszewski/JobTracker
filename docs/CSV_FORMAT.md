# JobTracker offer CSV

Open **Job offers → Import CSV → Download template** for a header-only file. Choose a file, click **Validate and preview**, review the first 20 valid records and all row errors, select the mode and click **Confirm import**. Preview makes no changes. Confirmation validates the same bytes again against current data.

## File format

- UTF-8 with or without a byte order mark (BOM). Downloads include the BOM for Excel.
- Comma separator, double-quoted cells and doubled double quotes inside quoted cells. Quote commas, newlines and JSON containing quotes. Both LF and CRLF are accepted.
- The first record must contain unique, exact lower-case column names from the table below. Column order is arbitrary. Every record must have the header's column count. Record 1 is the header and record 2 is the first offer, even when cells span physical lines.
- Maximum import size is 5 MiB (5,242,880 bytes) and 1,000 data records. Split larger exports into files and repeat the header. Empty files, header-only files, invalid UTF-8, NUL bytes, malformed CSV, missing required headers, unsupported headers and duplicate headers prevent the whole import.
- Omit optional columns or leave cells empty for the normal offer defaults. Do not write the string `null` for blank scalar values. Use a period for decimal fractions, without grouping separators.

The [synthetic rejection fixture](../tests/data/fixtures/verification.csv) uses semicolons and an extra first record. Expect file-level rejection before individual validation of the invalid URL and missing title.

## Examples

Minimal file

```csv
title,company,url
Python Developer,Example Software,https://example.com/vacancies/45
```

Quoted fields, a multiline description and JSON cells

```csv
title,company,url,description,required_technologies,contracts
"Tester, QA",Example Software,https://example.com/vacancies/46,"Łódź, ""hybrid""
Two days on site","[""Python"",""SQL""]","[{""kind"":""B2B"",""minimum"":""90.50"",""maximum"":""120.00"",""period"":""hourly""}]"
```

## Columns and validation

| Column | Accepted values and defaults |
| --- | --- |
| `title`, `company` | Required nonblank strings, up to 200 characters each. |
| `url` | Required HTTP or HTTPS URL. The API normalizes URLs before duplicate checks. |
| `client_company` | Optional name up to 200 characters, distinct from company. |
| `company_type` | `unknown` (default), `direct employer`, `recruitment agency`, `outsourcing`. |
| `location`, `address`, `source`, `description`, `notes` | Text. Empty by default. |
| `publication_date`, `expiration_date` | ISO calendar dates such as `2026-12-01`. Expiration cannot precede publication. |
| `english` | Blank or A1, A2, B1, B2, C1, C2. |
| `experience_years` | Nonnegative decimal, up to five digits with at most two fractional digits. |
| `recruitment_mode` | `unknown` (default), `online`, `on-site`, `mixed`. |
| `attractiveness`, `chance` | Blank or integer ratings 1 through 5. |
| `availability` | Unknown (default), Active, Expired, Withdrawn. Filtering uses the calculated value. Export preserves the stored editable value, even when a past expiration date makes the table display Expired. |
| `status` | Saved (default), Applied, HR Interview, Technical Interview, Recruitment Task, Awaiting Decision, Offer Received, Accepted, Rejected, Withdrawn, Not Interested. |
| `categories`, `seniorities` | JSON arrays of nonblank strings. Custom values are allowed. |
| `required_technologies`, `optional_technologies` | JSON arrays of nonblank names. A technology cannot occur in both lists. |
| `work_arrangements` | JSON array containing on-site, hybrid or remote. |
| `employment_types` | JSON array containing full-time or part-time. |
| `contracts` | JSON array of contract objects described below. |

All arrays default to `[]`. Company and technology names collapse whitespace and reuse dictionary entries regardless of case. Repeated technology, category and seniority names within a list are deduplicated.

Each contract requires a unique `kind` from B2B, UoP, UZ, UoD or Other. Optional `minimum` and `maximum` are null or nonnegative decimal amounts with up to 14 digits and at most two fractional digits. Minimum cannot exceed maximum. Exports represent amounts as decimal strings. The other keys are `currency` (PLN by default, EUR, USD or GBP), `basis` (gross by default, net or net+VAT) and `period` (monthly by default, hourly, daily or annual). Unsupported contract keys are rejected.

## Import modes

- **Strict** is the default. Any invalid or duplicate row blocks the entire file. A database write failure rolls the transaction back.
- **Skip invalid rows** saves valid rows and reports skips. Each attempted write has a savepoint, so a failed row's dictionary entries and history roll back with that offer. A transaction-wide database failure still aborts the batch.
- The first valid occurrence of a new normalized URL wins. Later occurrences are duplicates. URLs already owned by the importing user count as duplicates even for deleted offers. There is no overwrite or restore on import.
- Summaries show total, valid, imported, invalid and duplicate counts. Invalid and duplicate counts are separate. A preview or a rejected strict import can have valid rows but zero imported rows.

## Spreadsheet safety and scope

An exported text cell starting with `=`, `+`, `-` or `@` (including full-width equivalents and after whitespace or control characters) receives a leading apostrophe. Initial tab, CR and LF also trigger escaping. A literal initial apostrophe is doubled. On import one apostrophe is removed only before a protected prefix or another apostrophe. For example, `=1+1` exports as `'=1+1` and returns to `=1+1`. Double the initial apostrophe in hand-written CSV to keep it literal. Keep the original file for transfer because spreadsheet applications may rewrite escaping, numeric formats or dates.

**Exports transfer editable offer data only.** They exclude IDs, authentication, user ownership, deletion state, recruitment events, attachments and prior history. Import creates new active-list offers and initial status history. To reimport into the same account, use unique URLs. CSV is not a database backup.
