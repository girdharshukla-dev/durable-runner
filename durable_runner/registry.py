from collections.abc import Awaitable, Callable
from typing import Any

type WorkflowFn = Callable[..., Awaitable[Any]]
workflows_: dict[str, WorkflowFn] = {}


def workflow[F: WorkflowFn](fn: F) -> F:
    name = fn.__name__
    if name in workflows_:
        raise ValueError(f"workflow '{name}' is already registered")
    workflows_[name] = fn
    return fn


def get_workflow(name: str) -> WorkflowFn:
    try:
        return workflows_[name]
    except KeyError:
        raise LookupError(f"no workflow '{name}' is registered") from None
