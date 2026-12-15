# Testing strategy
Stage I application implementation and basic smoke checks only. Stage II: user writes representative pytest and Playwright tests from assignments without solutions, AI reviews correctness, isolation, flakiness, fixtures, parametrization, locators, auto-waiting, web-first assertions, POM/components, parallel execution, traces and logs; compare reference implementations after user attempts. AI may generate repetitive tests only when requested. Stage III Docker/CI. Do not install test dependencies or populate tests yet.

## Starting Stage II

The user owns representative pytest and Playwright implementations. Keep exercises separate from solutions. Begin with sequential cases in testing and make data ownership, initial state and cleanup explicit. Review assertions against observable results, including the absence of unauthorized changes. Include validation recovery, empty states, owner isolation, role boundaries and session invalidation.

Use [Stage II readiness](STAGE_II_READINESS.md) for startup and [UI locators](UI_LOCATORS.md) for rendered controls. Prefer observable completion and web-first assertions over time delays. Distinguish browser requests in the playground from server-side HTTPX traffic. Treat authentication artifacts and traces as sensitive. Browser contexts isolate cookies while separate working directories isolate database and attachment paths. Parallel execution requires additional design.
