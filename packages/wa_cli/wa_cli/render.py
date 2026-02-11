"""Terminal rendering helpers."""

from __future__ import annotations

import json
from typing import Any

from rich.console import Console
from rich.table import Table

console = Console()


def echo_json(payload: Any) -> None:
    console.print_json(json.dumps(payload, ensure_ascii=False))


def echo_success(message: str) -> None:
    console.print(f"[green]{message}[/green]")


def echo_error(message: str) -> None:
    console.print(f"[red]{message}[/red]")


def echo_table(title: str, columns: list[str], rows: list[list[str]]) -> None:
    table = Table(title=title)
    for column in columns:
        table.add_column(column)
    for row in rows:
        table.add_row(*row)
    console.print(table)


def format_event_line(item: dict[str, Any]) -> str:
    created_at = item.get("created_at") or "-"
    direction = item.get("direction") or "-"
    msg_type = item.get("type") or "-"
    preview = item.get("preview") or "-"
    wa_last4 = (item.get("contact") or {}).get("wa_id_last4") or "****"
    return f"{created_at} | {direction} | {msg_type} | wa:***{wa_last4} | {preview}"

