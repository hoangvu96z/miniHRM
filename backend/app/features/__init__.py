"""HR feature packages. Each subpackage is discovered automatically:

app/features/<name>/
  models.py   SQLAlchemy models (imported by Alembic and the app)
  api.py      `router = APIRouter(prefix="/api/<name>")`  (included automatically)
  tasks.py    worker task handlers registered with @task("<type>")  (optional)
  jobs.py     daily scheduled jobs registered with @daily("<name>")  (optional)
  service.py  business logic; api.py stays thin

Only the foundation edits app/models.py, app/main.py, app/worker.py and app/api/deps.py.
"""

import importlib
import pkgutil
from collections.abc import Iterator
from types import ModuleType


def feature_names() -> list[str]:
    return sorted(m.name for m in pkgutil.iter_modules(__path__) if m.ispkg)


def import_feature_modules(submodule: str) -> Iterator[ModuleType]:
    """Yield `app.features.<name>.<submodule>` for every feature that has it."""
    for name in feature_names():
        full = f"{__name__}.{name}.{submodule}"
        try:
            yield importlib.import_module(full)
        except ModuleNotFoundError as exc:
            if exc.name != full:  # a real missing dependency inside the module
                raise
