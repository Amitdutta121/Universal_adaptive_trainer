"""Choose where code runs, once, from settings (C6).

The graders take their executor from :func:`graders.set_executor`; this is the one place the app
makes that choice, so scoring and the authoring checks always agree on local vs. sandbox.

``EXECUTOR=local`` runs student code in a plain subprocess of the server, so it is refused when
``ENVIRONMENT=production`` (C9); development and test keep it as the default.
"""

from __future__ import annotations

import logging
import threading
from importlib.util import find_spec

from app.config import Environment, Settings
from app.errors import ConfigurationError
from graders import get_executor, set_executor
from graders.executors.base import Executor
from graders.python import run_python

logger = logging.getLogger(__name__)

_MISSING_PACKAGE_WARNING = (
    "EXECUTOR_PACKAGES lists %s but %s cannot import it; install it or remove it, or "
    "generated questions that use it will fail validation."
)


def configure_executor(settings: Settings) -> None:
    if settings.executor == "piston":
        from graders.executors.piston import PistonExecutor

        url = settings.piston_url
        set_executor(lambda: PistonExecutor(base_url=url))
        logger.info("Code runs in the Piston sandbox at %s.", url)
        if settings.executor_packages:
            # One sandbox round trip; off the startup path so a slow or absent Piston never
            # delays boot.
            threading.Thread(
                target=check_sandbox_packages,
                args=(get_executor(), list(settings.executor_packages)),
                name="piston-package-check",
                daemon=True,
            ).start()
    else:
        if settings.environment is Environment.PRODUCTION:
            raise ConfigurationError(
                "EXECUTOR=local runs student code unsandboxed on the server and is not allowed "
                "when ENVIRONMENT=production; set EXECUTOR=piston and PISTON_URL."
            )
        set_executor(None)
        logger.warning("Code runs in a local subprocess (EXECUTOR=local); this is not a sandbox.")
        # The local runner is this interpreter, so a package missing here is missing there --
        # and the generator would still be told it may import it.
        missing = [name for name in settings.executor_packages if find_spec(name) is None]
        if missing:
            logger.warning(_MISSING_PACKAGE_WARNING, ", ".join(missing), "this Python")


def check_sandbox_packages(executor: Executor, packages: list[str]) -> list[str] | None:
    """Warn about ``packages`` the sandbox cannot import; return them (``None``: not checked).

    Uses ``find_spec`` inside the sandbox, so nothing is imported and the run stays fast.
    """
    source = (
        "import importlib.util as u\n"
        f"print(','.join(p for p in {packages!r} if u.find_spec(p) is None))"
    )
    try:
        result = run_python(executor, source, "", 10)
    except Exception as error:  # an advisory check must never take its thread down
        logger.warning("Could not check EXECUTOR_PACKAGES in the Piston sandbox: %s", error)
        return None
    if result.exit_code != 0:
        logger.warning(
            "Could not check EXECUTOR_PACKAGES in the Piston sandbox: %s",
            result.stderr.strip() or f"exit code {result.exit_code}",
        )
        return None
    missing = [name for name in result.stdout.strip().split(",") if name]
    if missing:
        logger.warning(
            _MISSING_PACKAGE_WARNING + " See docker/piston/install-packages.ps1.",
            ", ".join(missing),
            "the Piston sandbox",
        )
    else:
        logger.info("All EXECUTOR_PACKAGES import in the Piston sandbox.")
    return missing
