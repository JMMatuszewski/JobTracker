# Testing strategy
Phase II.7 includes sequential unit, SQLite integration, FastAPI and Chromium tests. See [the README](../README.md#run-the-tests) for commands and the mandatory testing reset warning. CI and containerization remain planned for Stage III.

## Stage II review principles

The user owns representative pytest and Playwright implementations. Keep exercises separate from solutions. Begin with sequential cases in testing and make data ownership, initial state and cleanup explicit. Review assertions against observable results, including the absence of unauthorized changes. Include validation recovery, empty states, owner isolation, role boundaries and session invalidation.

Use [Stage II readiness](STAGE_II_READINESS.md) for startup and [UI locators](UI_LOCATORS.md) for rendered controls. Prefer observable completion and web-first assertions over time delays. Distinguish browser requests in the playground from server-side HTTPX traffic. Treat authentication artifacts and traces as sensitive. Browser contexts isolate cookies while separate working directories isolate database and attachment paths. Parallel execution requires additional design.
