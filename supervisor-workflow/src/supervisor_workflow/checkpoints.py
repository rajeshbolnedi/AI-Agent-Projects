"""Open the Postgres checkpointer used by the supervisor graph.

LangGraph writes one checkpoint after each node.
Stage 4 will load those rows to resume a crashed run.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver

from supervisor_workflow.config import get_settings


@contextmanager
def open_checkpointer() -> Iterator[PostgresSaver]:
    settings = get_settings()
    if not settings.database_url:
        raise ValueError("DATABASE_URL is missing. Add it to the local env file.")

    # from_conn_string() must be opened with `with`.
    # It sets autocommit and dict rows, which PostgresSaver needs.
    with PostgresSaver.from_conn_string(settings.database_url) as saver:
        # setup() creates the checkpoint tables the first time.
        # Calling it again is safe.
        saver.setup()
        yield saver