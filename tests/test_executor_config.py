"""C6: the EXECUTOR setting decides where every code run goes."""

from __future__ import annotations

import pytest

from app.assessment.executor import check_sandbox_packages, configure_executor
from app.config import Environment, Settings
from app.errors import ConfigurationError
from graders import get_executor, set_executor
from graders.executors.base import RunRequest, RunResult
from graders.executors.local import LocalExecutor
from graders.executors.piston import PistonExecutor


@pytest.fixture(autouse=True)
def _reset_executor():
    yield
    set_executor(None)


def test_local_is_the_default() -> None:
    configure_executor(Settings(_env_file=None))
    assert isinstance(get_executor(), LocalExecutor)


def test_piston_is_used_when_chosen() -> None:
    configure_executor(
        Settings(_env_file=None, executor="piston", piston_url="http://sandbox:2000")
    )
    executor = get_executor()
    assert isinstance(executor, PistonExecutor)
    assert "sandbox:2000" in repr(vars(executor))


def test_an_unknown_executor_is_rejected() -> None:
    with pytest.raises(ValueError):
        Settings(_env_file=None, executor="docker")


#: Production refuses the default auth secret (app/config.py), which is not under test here.
PRODUCTION_SECRET = "x" * 32
#: Production also needs its email settings (ADR-061), equally not under test here.
PRODUCTION_EMAIL = {"public_app_url": "https://trainer.example.edu", "email_backend": "console"}


def test_local_is_refused_in_production() -> None:
    with pytest.raises(ConfigurationError, match="EXECUTOR=local"):
        configure_executor(
            Settings(
                _env_file=None,
                environment="production",
                auth_secret_key=PRODUCTION_SECRET,
                **PRODUCTION_EMAIL,
                executor="local",
            )
        )


def test_piston_is_allowed_in_production() -> None:
    configure_executor(
        Settings(
            _env_file=None,
            environment="production",
            auth_secret_key=PRODUCTION_SECRET,
            **PRODUCTION_EMAIL,
            executor="piston",
            piston_url="http://sandbox:2000",
        )
    )
    assert isinstance(get_executor(), PistonExecutor)


@pytest.mark.parametrize("environment", [Environment.DEVELOPMENT, Environment.TEST])
def test_local_is_allowed_outside_production(environment: Environment) -> None:
    configure_executor(Settings(_env_file=None, environment=environment, executor="local"))
    assert isinstance(get_executor(), LocalExecutor)


class _FakeSandbox:
    """Answers every run with one fixed result, and records what it was asked to run."""

    def __init__(self, result: RunResult) -> None:
        self.result = result
        self.requests: list[RunRequest] = []

    def run(self, request: RunRequest) -> RunResult:
        self.requests.append(request)
        return self.result


def test_sandbox_package_check_reports_what_is_missing(caplog: pytest.LogCaptureFixture) -> None:
    sandbox = _FakeSandbox(
        RunResult(stdout="sklearn,PIL\n", stderr="", exit_code=0, timed_out=False)
    )
    missing = check_sandbox_packages(sandbox, ["numpy", "sklearn", "PIL"])
    assert missing == ["sklearn", "PIL"]
    assert "['numpy', 'sklearn', 'PIL']" in sandbox.requests[0].source
    assert "sklearn, PIL" in caplog.text and "install-packages.ps1" in caplog.text


def test_sandbox_package_check_passes_when_all_import() -> None:
    sandbox = _FakeSandbox(RunResult(stdout="\n", stderr="", exit_code=0, timed_out=False))
    assert check_sandbox_packages(sandbox, ["numpy"]) == []


def test_sandbox_package_check_survives_an_unreachable_sandbox(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sandbox = _FakeSandbox(
        RunResult(stdout="", stderr="", exit_code=None, timed_out=False, infra_error="refused")
    )
    assert check_sandbox_packages(sandbox, ["numpy"]) is None
    assert "Could not check EXECUTOR_PACKAGES" in caplog.text
