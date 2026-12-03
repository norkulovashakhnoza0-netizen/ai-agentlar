"""Voqealar shinasi: agent holati o'zgarsa — animatsion ofisga (WebSocket) darhol yuboriladi."""
import asyncio
from typing import Any

from . import store

_subscribers: set[asyncio.Queue] = set()


def subscribe() -> asyncio.Queue:
    qu: asyncio.Queue = asyncio.Queue(maxsize=500)
    _subscribers.add(qu)
    return qu


def unsubscribe(qu: asyncio.Queue) -> None:
    _subscribers.discard(qu)


def publish(msg: dict[str, Any]) -> None:
    for qu in list(_subscribers):
        try:
            qu.put_nowait(msg)
        except asyncio.QueueFull:
            pass


def event(team: str, agent_id: str | None, kind: str, message: str) -> None:
    publish({"type": "event", **store.log_event(team, agent_id, kind, message)})


def set_status(agent_id: str, status: str, activity: str, zone: str | None = None) -> None:
    """status: idle | working | meeting | reviewing | break | home | fired"""
    row = {"status": status, "activity": activity}
    if zone:
        row["zone"] = zone
    store.update("agents", agent_id, row)
    agent = store.one("SELECT * FROM agents WHERE id=?", (agent_id,))
    publish({"type": "agent", "agent": public_agent(agent)})


def public_agent(a: dict) -> dict:
    keys = ("id", "team", "name", "role", "title", "specialization", "color", "rating",
            "strikes", "tasks_done", "employed", "status", "activity", "zone")
    return {k: a[k] for k in keys}
