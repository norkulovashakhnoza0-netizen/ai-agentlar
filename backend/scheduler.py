"""Kunlik rejim: ega belgilagan jadval bo'yicha ish sikllari va 'ofis hayoti'
(tushlik — oshxonada, sport — zalda, bo'sh vaqt — dam olish zonasi / PlayStation)."""
import asyncio
import os
import random
import time
from datetime import datetime, timedelta, timezone

from . import bus, engine, store
from .config import resolve_mode

_last_cycle: dict[str, float] = {}
_zone_until: dict[str, float] = {}


def local_now(s: dict) -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=s.get("timezone_offset_hours", 5))


def _in(now: datetime, span: list[str] | None) -> bool:
    if not span:
        return False
    hm = now.strftime("%H:%M")
    return span[0] <= hm < span[1]


def day_state(s: dict) -> str:
    """work | lunch | gym | off"""
    now = local_now(s)
    if s.get("always_on"):
        return "work"
    if now.isoweekday() not in s["work_days"] or not _in(now, [s["work_start"], s["work_end"]]):
        return "off"
    if _in(now, s.get("lunch")):
        return "lunch"
    if _in(now, s.get("gym")):
        return "gym"
    return "work"


def cycle_seconds(s: dict) -> float:
    override = os.getenv("AIK_CYCLE_SECONDS")
    if override:
        return float(override)
    if resolve_mode() == "sim":
        return 20.0
    return s.get("cycle_minutes", 30) * 60


IDLE_SPOTS = [("desk", "Hujjatlarni ko'zdan kechirmoqda", 40), ("kitchen", "Qahva ichmoqda ☕", 15),
              ("lounge", "Divanda dam olmoqda 🛋️", 15), ("playstation", "PlayStation o'ynamoqda 🎮", 15),
              ("gym", "Sport zalida 🏋️", 15)]


def ambient(team: str, state: str) -> None:
    now = time.time()
    for a in engine.team_agents(team):
        if a["status"] in ("working", "meeting", "reviewing"):
            continue
        if state == "off":
            if a["status"] != "home":
                bus.set_status(a["id"], "home", "Uyda dam olmoqda 🏠", "home")
            continue
        if state == "lunch":
            if a["zone"] != "kitchen":
                bus.set_status(a["id"], "break", "Tushlik qilmoqda 🍲", "kitchen")
            continue
        if state == "gym":
            if a["zone"] != "gym":
                bus.set_status(a["id"], "break", "Mashg'ulotda 💪", "gym")
            continue
        if now < _zone_until.get(a["id"], 0) and a["status"] != "home":
            continue
        zone, text, _ = random.choices(IDLE_SPOTS, weights=[w for *_, w in IDLE_SPOTS])[0]
        _zone_until[a["id"]] = now + random.uniform(25, 70)
        bus.set_status(a["id"], "idle" if zone == "desk" else "break", text, zone)


async def run_forever() -> None:
    while True:
        try:
            teams = [r["team"] for r in store.q("SELECT team FROM schedules")]
            for team in teams:
                s = store.get_schedule(team)
                state = day_state(s)
                ambient(team, state)
                if state == "work" and time.time() - _last_cycle.get(team, 0) >= cycle_seconds(s):
                    _last_cycle[team] = time.time()
                    asyncio.create_task(engine.cycle(team))
        except Exception as e:  # noqa: BLE001
            print("scheduler xato:", e)
        await asyncio.sleep(5)


def run_now(team: str) -> None:
    _last_cycle[team] = time.time()
    asyncio.create_task(engine.cycle(team))
