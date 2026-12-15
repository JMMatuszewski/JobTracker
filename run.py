import logging
import os
import signal
import socket
import subprocess
import sys
import time

import httpx

from backend.core.config import PROJECT_ROOT, get_settings
from backend.core.logging import configure_logging

logger = logging.getLogger("launcher")


def start_process(
    service_name: str,
    arguments: list[str],
) -> subprocess.Popen:
    logger.info("Starting %s process", service_name)

    process = subprocess.Popen(
        [sys.executable, *arguments],
        cwd=PROJECT_ROOT,
        creationflags=(subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0),
    )

    logger.info(
        "%s process started with PID %s",
        service_name,
        process.pid,
    )

    return process


def ensure_port_available(host: str, port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind((host, port))
        except OSError as exc:
            raise RuntimeError(f"Address {host}:{port} is unavailable") from exc


def wait_for_service(
    service_name: str,
    url: str,
    process: subprocess.Popen,
    timeout: float,
) -> None:
    deadline = time.monotonic() + timeout

    logger.info("Waiting for %s readiness", service_name)

    with httpx.Client(timeout=1.0, trust_env=False) as client:
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f"{service_name} exited with code {process.returncode}")

            try:
                response = client.get(url)

                if response.status_code == 200:
                    logger.info("%s is ready", service_name)
                    return

            except httpx.RequestError:
                pass

            time.sleep(0.5)

    raise TimeoutError(f"{service_name} did not become ready within {timeout} seconds")


def stop_process(
    service_name: str,
    process: subprocess.Popen,
    timeout: float,
) -> None:
    if process.poll() is not None:
        return

    logger.info("Stopping %s process", service_name)

    try:
        if os.name == "nt":
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            process.send_signal(signal.SIGTERM)

        process.wait(timeout=timeout)

    except subprocess.TimeoutExpired, OSError:
        logger.warning(
            "Graceful shutdown failed for %s; forcing termination",
            service_name,
        )

        process.kill()
        process.wait()

    logger.info("%s process stopped", service_name)


def monitor_processes(
    processes: dict[str, subprocess.Popen],
) -> None:
    while True:
        for service_name, process in processes.items():
            return_code = process.poll()

            if return_code is not None:
                raise RuntimeError(f"{service_name} exited unexpectedly with code {return_code}")

        time.sleep(0.5)


def main() -> int:
    settings = get_settings()
    configure_logging("launcher")

    processes: dict[str, subprocess.Popen] = {}

    logger.info("Starting %s", settings.app_name)

    try:
        ensure_port_available(
            settings.backend_host,
            settings.backend_port,
        )

        ensure_port_available(
            settings.frontend_host,
            settings.frontend_port,
        )

        processes["backend"] = start_process(
            "backend",
            [
                "-m",
                "uvicorn",
                "backend.main:app",
                "--no-proxy-headers",
                "--no-access-log",
                "--host",
                settings.backend_host,
                "--port",
                str(settings.backend_port),
            ],
        )

        wait_for_service(
            service_name="backend",
            url=f"{settings.api_url}/ready",
            process=processes["backend"],
            timeout=settings.startup_timeout,
        )

        processes["frontend"] = start_process(
            "frontend",
            ["-m", "frontend.server"],
        )

        wait_for_service(
            service_name="frontend",
            url=f"{settings.frontend_url}/account/login",
            process=processes["frontend"],
            timeout=settings.startup_timeout,
        )

        logger.info("All services are running")
        logger.info("Frontend: %s", settings.frontend_url)
        logger.info("Backend: %s", settings.api_url)

        monitor_processes(processes)

    except KeyboardInterrupt:
        logger.info("Application shutdown requested")
        return 0

    except Exception:
        logger.exception("Application failure")
        return 1

    finally:
        for service_name, process in reversed(list(processes.items())):
            stop_process(
                service_name,
                process,
                settings.shutdown_timeout,
            )

        logger.info("Application stopped")


if __name__ == "__main__":
    sys.exit(main())
