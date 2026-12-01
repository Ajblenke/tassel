"""Where the agent keeps its class chats between runs (D43).

One local SQLite file per install holds the checkpoints: each class thread's
messages and state, so a chat goes on after the app is closed and opened again.
Joseph's memory tables (facts, edges, sources, approvals) are meant to share the same file (D43).
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver


def check_db_path(db_path: Path, sandbox: Path) -> Path:
    """Return the resolved database path, or raise ValueError if it is inside the sandbox.

    The main agent's file tools reach the whole sandbox, so a file inside it could be
    read (every class's history) or overwritten by the agent.
    Paths are resolved first, so a symlink into the sandbox is refused too.
    """
    db = db_path.resolve()
    box = sandbox.resolve()
    if db == box or box in db.parents:
        raise ValueError(f"The database {db} is inside the sandbox {box}; the agent could read or overwrite it.")
    return db


@contextmanager
def open_checkpointer(db_path: Path, sandbox: Path) -> Iterator[SqliteSaver]:
    """Open the SQLite checkpointer at `db_path`, and close it when the block ends.

    The file must be outside the sandbox (`check_db_path`).
    The tables are created on first use; SQLite also keeps "-wal" and "-shm" files next to it.
    """
    db = check_db_path(db_path, sandbox)
    db.parent.mkdir(parents=True, exist_ok=True)
    with SqliteSaver.from_conn_string(str(db)) as saver:
        yield saver
