"""Pytest configuration: put the repository root on sys.path.

Lets tests import `ingestion` and `tools` without installing the project.

Also isolates dlt for every test in this tree: see
``isolated_dlt_run_context`` below. dlt pipeline objects are constructed
inside test functions when they import the load modules, so the run context
(pipeline state dir, settings/config providers and destination defaults)
must be redirected before the first test runs — hence a session-scoped
autouse fixture here, which pytest applies before any test function in this
directory executes.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from dlt.common.configuration.specs.pluggable_run_context import RunContextBase
from dlt.common.runtime.run_context import RunContext, switched_run_context


class IsolatedRunContext(RunContext):
    """A dlt ``RunContext`` whose global directory lives in a temp tree.

    dlt's stock ``RunContext`` always falls back to ``~/.dlt`` for global
    settings and data; this subclass redirects that fallback so tests can
    never observe developer-level dlt configuration, secrets or pipeline
    state, even on machines where ``~/.dlt`` exists with content.
    """

    def __init__(self, run_dir: str, global_dir: str) -> None:
        """Create an isolated context rooted at ``run_dir``/``global_dir``.

        Parameters
        ----------
        run_dir : str
            dlt project (run) directory; settings are read from
            ``<run_dir>/.dlt``.
        global_dir : str
            Replacement for ``~/.dlt``; also hosts pipeline working
            directories via ``data_dir``.
        """

        super().__init__(run_dir)
        self._isolated_global_dir = global_dir

    @property
    def global_dir(self) -> str:
        """Directory in which global settings and pipelines are stored."""

        return self._isolated_global_dir


@pytest.fixture(scope="session", autouse=True)
def isolated_dlt_run_context(
    tmp_path_factory: pytest.TempPathFactory,
) -> Iterator[RunContextBase]:
    """Point dlt at a temporary project/state tree for the whole session.

    The switch happens before any test imports the load modules, so the
    module-level ``dlt.pipeline(...)`` calls create their pipeline working
    directories, state and resolved configuration inside pytest-managed
    temporary directories. The repository ``.dlt/`` folder and the
    developer's ``~/.dlt`` are never consulted, and the default local
    duckdb destination (which derives its file path from ``local_dir``)
    can only ever resolve inside the temp tree. Temporary artifacts are
    cleaned up by pytest's ``tmp_path_factory`` (retention policy applies),
    and the previous run context is restored when the session ends.

    Parameters
    ----------
    tmp_path_factory : pytest.TempPathFactory
        Session-scoped temporary directory factory provided by pytest.

    Yields
    ------
    Iterator[RunContextBase]
        The active, isolated dlt run context.
    """

    from dlt.common.configuration.container import Container
    from dlt.common.configuration.specs.pluggable_run_context import PluggableRunContext

    root = tmp_path_factory.mktemp("dlt-test-isolation")
    project_dir = root / "project"
    global_dir = root / "global"
    project_dir.mkdir()
    global_dir.mkdir()

    # Non-sensitive dummy settings that the sources resolve at import time:
    # the API keys are already set as dummies by the test modules; the base
    # URLs normally come from the (now hidden) repository .dlt/config.toml.
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv(
        "SOURCES__TMDB__TMDB_CATALOGUE__BASE_URL", "https://example.invalid/3"
    )
    monkeypatch.setenv(
        "SOURCES__OMDB__BOX_OFFICE__BASE_URL", "http://www.example.invalid/"
    )
    # Keep tests offline: telemetry defaults to True when the repository
    # config is not consulted.
    monkeypatch.setenv("RUNTIME__DLTHUB_TELEMETRY", "False")
    # dlt reads these at context-property access time; a developer shell
    # must not be able to point the test context back at real directories.
    for path_env in (
        "DLT_PROJECT_DIR",
        "DLT_LOCAL_DIR",
        "DLT_DATA_DIR",
        "DLT_CONFIG_FOLDER",
    ):
        monkeypatch.delenv(path_env, raising=False)

    context = IsolatedRunContext(str(project_dir), str(global_dir))
    # Pre-install the isolated context so dlt's lazy container autodetection
    # (which would compute and read the developer's ~/.dlt global dir) never
    # runs in this process.
    container = Container()
    if PluggableRunContext not in container:
        container[PluggableRunContext] = PluggableRunContext(context)
    try:
        with switched_run_context(context) as active:
            # Fail fast if dlt changes context resolution and the switch
            # stops taking effect: every effective path must stay inside
            # the pytest temp tree, never the repo or the user home.
            assert Path(active.run_dir) == project_dir
            assert Path(active.settings_dir) == project_dir / ".dlt"
            assert Path(active.local_dir) == project_dir
            assert Path(active.data_dir) == global_dir
            assert Path(active.global_dir) == global_dir
            yield active
    finally:
        monkeypatch.undo()
