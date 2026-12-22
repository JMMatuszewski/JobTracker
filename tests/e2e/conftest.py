import os
import signal
import subprocess
import time
from collections.abc import Iterator

import httpx
import pytest
from playwright.sync_api import BrowserContext, Page, expect

from backend.core.config import Environment, get_settings
from run import ensure_port_available, launch_python


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {
        "base_url": "http://127.0.0.1:5006",
        **browser_context_args,
        "viewport": {
            "width": 1920,
            "height": 1080,
        },
        "locale": "en-US",
        "timezone_id": "Europe/Warsaw",
    }


@pytest.fixture(scope="session", autouse=True)
def testing_environment():
    settings = get_settings()
    if settings.environment != Environment.TESTING:
        pytest.exit(
            f"E2E tests require the testing environment. "
            f"Current environment: {settings.environment.value}",
            returncode=1,
        )


@pytest.fixture(scope="function", autouse=True)
def configure_context_timeouts(context: BrowserContext):
    context.set_default_timeout(10_000)
    context.set_default_navigation_timeout(30_000)


@pytest.fixture(scope="session", autouse=True)
def configure_assertion_timeouts():
    expect.set_options(5_000)


@pytest.fixture(scope="session", autouse=True)
def application_server(prepare_testing_database) -> Iterator[None]:
    settings = get_settings()
    process = launch_python(
        ["run.py"],
        isolated=True,
        environment=Environment.TESTING.value,
    )
    try:
        # The launcher waits for two services sequentially.
        deadline = time.monotonic() + 2 * settings.startup_timeout + 10
        while time.monotonic() < deadline:
            exit_code = process.poll()
            if exit_code is not None:
                raise RuntimeError(f"Application terminated during startup. Exit code: {exit_code}")
            try:
                response_frontend = httpx.get(
                    f"{settings.frontend_url}/account/login",
                    timeout=1.0,
                    trust_env=False,
                    follow_redirects=True,
                )
                response_backend = httpx.get(
                    f"{settings.api_url}/ready",
                    timeout=1.0,
                    trust_env=False,
                )
                if response_frontend.status_code == 200 and response_backend.status_code == 200:
                    break

            except httpx.RequestError:
                pass

            time.sleep(0.5)
        else:
            raise RuntimeError("Application startup timed out")

        health_response = httpx.get(
            f"{settings.api_url}/health",
            timeout=5.0,
            trust_env=False,
        )
        health_response.raise_for_status()
        actual_environment = health_response.json().get("environment")
        if actual_environment != Environment.TESTING.value:
            raise RuntimeError(f"Expected testing environment, received: {actual_environment}")

        yield
    finally:
        stop_launcher(process, 2 * (settings.shutdown_timeout + 5) + 5)


def stop_launcher(process: subprocess.Popen, timeout: float) -> None:
    unexpected = process.poll() is not None
    try:
        if not unexpected:
            try:
                process.send_signal(signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGTERM)
                process.wait(timeout=timeout)
            except (OSError, subprocess.TimeoutExpired) as exc:
                # The Windows job is closed even when the launcher is killed.
                process.kill()
                process.wait(timeout=5)
                raise RuntimeError("Launcher required forced termination") from exc
    finally:
        if os.name != "nt":
            # The fixture started a private session. Its group survives a
            # launcher crash, so signal only that group, never port owners.
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            else:
                time.sleep(2)
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                else:
                    raise RuntimeError("Launcher descendants required forced termination")
    if unexpected or process.returncode:
        raise RuntimeError(f"Launcher exited unexpectedly with code {process.returncode}")


@pytest.fixture(scope="session")
def ensure_ports_available(testing_environment):
    settings = get_settings()

    ports = [
        ("backend", settings.backend_host, settings.backend_port),
        ("frontend", settings.frontend_host, settings.frontend_port),
    ]

    for name, host, port in ports:
        try:
            ensure_port_available(host, port)
        except RuntimeError as exc:
            pytest.exit(
                f"{name}: {exc}",
                returncode=1,
            )


@pytest.fixture(scope="session")
def prepare_testing_database(ensure_ports_available):
    process = launch_python(
        [
            "-m",
            "scripts.reset_testing",
            "--confirm-reset",
            "--today",
        ],
        environment=Environment.TESTING.value,
    )

    try:
        exit_code = process.wait(timeout=60)

    except subprocess.TimeoutExpired as exc:
        process.kill()
        process.wait(timeout=5)

        raise RuntimeError("Testing database preparation timed out") from exc

    if exit_code != 0:
        raise RuntimeError(f"Testing database preparation failed. Exit code: {exit_code}")


@pytest.fixture
def authenticated_page(page: Page) -> Page:
    page.goto("/account/login")

    page.get_by_test_id("login-username").fill("tester")
    page.get_by_test_id("login-password").fill("JobTracker-test-2026!")
    page.get_by_test_id("login-submit").click()

    expect(page.get_by_test_id("page-dashboard")).to_be_visible()

    return page
