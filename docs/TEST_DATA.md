# Synthetic testing data
Stop both servers before resetting. Set ENVIRONMENT=testing, upgrade Alembic, then run `python -m scripts.reset_testing --confirm-reset --today` via uv. This deletes all application rows in testing.db in one transaction, including sessions and attachment metadata. After the seed transaction commits, the reset command removes generated attachment files only in data/uploads/testing, including orphaned files with 32 lowercase hexadecimal names. It skips unrelated filenames, links and directories, and refuses redirected storage roots. Review cleanup warnings if files are locked. Development and production uploads are outside the reset scope. Never run against development or production. No HTTP reset endpoint is exposed. Do not run concurrent resets or parallel tests against this shared database.

All four accounts use the synthetic password `JobTracker-test-2026!`: tester (1), other (2), admin (3), inactive (4). Emails are username@example.com. IDs 101–106 belong to tester; 201 belongs to other. 106 is soft deleted. 101 Saved, 102 Applied, 103 Technical Interview, 104 Rejected, 105 Accepted. 105 is withdrawn. 101 has two contracts, 102 one complete UoP range, 103 one incomplete B2B range. Events 301 completed, 302 scheduled, 303 cancelled, 304 belongs to other. No sessions are seeded; log in normally.

Default anchor is 2026-01-15 12:00 UTC for reproducible stored dates. --today uses current UTC date at noon for meaningful live expiration and upcoming-event displays. The application still uses real time; fixed-anchor records will age. Password hashes are salted and intentionally differ between resets. IDs and business data are repeatable, not database bytes. Future tests should control time explicitly where necessary. No automated tests included.

## Optional Batch H analytics profile

The default testing seed and IDs are unchanged. The existing offline reset command accepts an additional optional `--analytics` flag. This flag is only for a separately authorized testing reset while both servers are stopped. **The reset still deletes existing testing data and generated attachments.** Normal application startup and analytics require no reset.

When explicitly selected, the extension adds tester offers 701 through 707. Filter by location `Sample City` to isolate them. The original other-user offer 201 remains separate. Times are relative to the chosen seed anchor. Current-date attention indicators will age.

- Seven offers, six publication dates and five unique applications. Offer 702 goes from Applied back to Saved and then Applied again. Offer 705 starts at Accepted without an application. Offer 706 is highly rated and lacks a publication date.
- Three interviews, two recorded offers after application, one acceptance after application, one rejection and one withdrawal. Response and interview durations are 2, 4 and 2 days. Terminal intervals are 13, 7 and 7 days.
- B2B EUR net hourly has four complete midpoints (100, 120, 140, 160), a minimum-only contract, a maximum-only contract and one missing offer. UoP EUR gross monthly has a separate midpoint of 4,500. Offer 703 lacks experience. The hourly mean and median are 130, quartiles are 115 and 145, IQR is 30 and population deviation is approximately 22.3607.
- Four Testing and four Development memberships across seven offers. One offer belongs to both. One attractiveness value and one chance value are missing on different offers.


## Batch I authentication

Existing seed identities and passwords are unchanged. Apply migration 91dc120abef1 before starting the servers. No reset is required. Use separate disposable registrations for password and activation checks. See [AUTHENTICATION.md](AUTHENTICATION.md) for short lifetime overrides, login limits and the required header on direct API mutations.

## Batch J and isolated work

No seed identities, primary keys, profiles, upload cleanup rules or migration expectations changed. See [STAGE_II_READINESS.md](STAGE_II_READINESS.md) for optional reset commands and isolated startup. A new port in the same checkout still uses the same testing database. Prefer a disposable checkout, unique ports, a separate browser context and private settings for an independent run. Use fresh testing accounts for permission and mutation work. A normal startup does not require reseeding.
