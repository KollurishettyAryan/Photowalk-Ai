import logging

from database.local_store import connect

log = logging.getLogger("photowalk.agents")


def log_run(agent_name: str, task: str, input_summary: str, output_summary: str, ok: bool, user_id: int | None = None) -> None:
    """Persist an agent execution for the admin dashboard. Logging must never break the request."""
    try:
        with connect() as conn:
            conn.execute(
                "INSERT INTO agent_logs (user_id, agent_name, task, input_summary, output_summary, execution_status) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, agent_name, task, input_summary[:300], output_summary[:500], "success" if ok else "error"),
            )
    except Exception:
        log.exception("Could not write agent log")
