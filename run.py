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


_shutdown_requested = False


def request_shutdown(signum, frame) -> None:
    # Let Popen finish and register the child before unwinding startup.
    global _shutdown_requested
    _shutdown_requested = True


def check_shutdown() -> None:
    if _shutdown_requested:
        raise KeyboardInterrupt


def contain_windows_processes() -> None:
    """Bind the launcher and its future children to a private lifetime."""
    import ctypes
    from ctypes import wintypes

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [
            ("time_limits", ctypes.c_longlong * 2),
            ("flags", wintypes.DWORD),
            ("working_sets", ctypes.c_size_t * 2),
            ("active_limit", wintypes.DWORD),
            ("affinity", ctypes.c_size_t),
            ("priority", wintypes.DWORD),
            ("scheduling", wintypes.DWORD),
            ("io_counters", ctypes.c_ulonglong * 6),
            ("memory_limits", ctypes.c_size_t * 4),
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = wintypes.HANDLE
    kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    kernel.CreateJobObjectW.restype = handle
    kernel.SetInformationJobObject.argtypes = [
        handle,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    kernel.AssignProcessToJobObject.argtypes = [handle, handle]
    kernel.GetCurrentProcess.restype = handle
    limits = ExtendedLimits()
    limits.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    job = kernel.CreateJobObjectW(None, None)
    if (
        not job
        or not kernel.SetInformationJobObject(
            job,
            9,
            ctypes.byref(limits),
            ctypes.sizeof(limits),  # JobObjectExtendedLimitInformation
        )
        or not kernel.AssignProcessToJobObject(job, kernel.GetCurrentProcess())
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    # Only the launcher owns this non-inheritable handle. Windows closes it
    # at process exit, including a crash or forced termination.


def launch_python(
    arguments: list[str], *, isolated: bool = False, environment: str | None = None
) -> subprocess.Popen:
    env = os.environ.copy()
    if environment is not None:
        env["ENVIRONMENT"] = environment
    executable = sys.executable
    if os.name == "nt" and sys.prefix != sys.base_prefix:
        # Bypass the venv redirector so Popen tracks the actual interpreter.
        # CPython consumes this variable to locate the same virtual environment.
        env["__PYVENV_LAUNCHER__"] = executable
        executable = sys._base_executable
    return subprocess.Popen(
        [executable, *arguments],
        cwd=PROJECT_ROOT,
        env=env,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        start_new_session=isolated and os.name != "nt",
    )


def start_process(service_name: str, arguments: list[str]) -> subprocess.Popen:
    check_shutdown()
    process = launch_python(arguments)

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
            check_shutdown()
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

        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)

    logger.info("%s process stopped", service_name)


def monitor_processes(
    processes: dict[str, subprocess.Popen],
) -> None:
    while True:
        check_shutdown()
        for service_name, process in processes.items():
            return_code = process.poll()

            if return_code is not None:
                raise RuntimeError(f"{service_name} exited unexpectedly with code {return_code}")

        time.sleep(0.5)


def main() -> int:
    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)
    if os.name == "nt":
        signal.signal(signal.SIGBREAK, request_shutdown)
        contain_windows_processes()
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
        failures: list[Exception] = []
        for service_name, process in reversed(list(processes.items())):
            try:
                stop_process(service_name, process, settings.shutdown_timeout)
            except (OSError, subprocess.TimeoutExpired) as exc:
                logger.exception("Could not stop %s", service_name)
                failures.append(exc)
        if failures:
            raise ExceptionGroup("Service cleanup failed", failures)

        logger.info("Application stopped")


if __name__ == "__main__":
    sys.exit(main())
