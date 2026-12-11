from collections.abc import Awaitable, Callable
from typing import cast
from uuid import UUID


from psycopg.types.json import Jsonb
from .db import connection


class ReplayMismatchError(Exception):
    ""


class Context:
    def __init__(self, workflow_id: UUID) -> None:
        self.workflow_id = workflow_id
        self._seq = 0

    async def step[**P, T](
        self,
        name: str,
        fn: Callable[P, Awaitable[T]],
        /,
        *args: P.args,
        **kwargs: P.kwargs,
    ) -> T:
        seq = self._seq
        self._seq += 1

        async with connection() as conn:
            current = await conn.execute(
                "SELECT name, output FROM steps WHERE workflow_id = %s AND seq = %s",
                (self.workflow_id, seq),
            )
            saved = await current.fetchone()

        # protects against workflow changes during execution
        if saved is not None:
            if saved["name"] != name:
                raise ReplayMismatchError(
                    f"step {seq}: original run had '{saved['name']}', replay has '{name}'"
                )

            return cast(T, saved["output"])

        result = await fn(*args, **kwargs)
        async with connection() as conn:
            await conn.execute(
                "INSERT INTO steps (workflow_id, seq, name, output) VALUES (%s, %s, %s, %s)",
                (self.workflow_id, seq, name, Jsonb(result)),
            )
        return result
