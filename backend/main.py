"""AI Korxona — server. Ishga tushirish: uvicorn backend.main:app --reload"""
import asyncio
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import bus, business, engine, roster, scheduler, store
from .config import FRONTEND_DIR, resolve_mode


@asynccontextmanager
async def lifespan(app: FastAPI):
    roster.seed()
    store.ex("UPDATE agents SET status='idle' WHERE status IN ('working','meeting','reviewing')")
    task = asyncio.create_task(scheduler.run_forever())
    print(f"AI Korxona ishga tushdi. Rejim: {resolve_mode()}")
    yield
    task.cancel()


app = FastAPI(title="AI Korxona", lifespan=lifespan)


class Command(BaseModel):
    title: str
    brief: str
    budget: str = ""


class Question(BaseModel):
    question: str


class Decision(BaseModel):
    approve: bool


class DirectTask(BaseModel):
    title: str
    instructions: str
    priority: str = "yuqori"


class TaskDecision(BaseModel):
    accept: bool
    feedback: str = ""


class ApprovalDecision(BaseModel):
    approve: bool
    note: str = ""
    media_url: str = ""
    content: str | None = None


class Lead(BaseModel):
    name: str
    channel: str = "instagram"
    need: str
    value: float = 0
    note: str = ""


class LeadUpdate(BaseModel):
    stage: str | None = None
    value: float | None = None
    note: str | None = None


class Series(BaseModel):
    title: str
    premise: str
    format: str = "shorts"
    episodes: int = 10
    model: str = "magi_2"
    cadence_days: float = 1


class SeriesStatus(BaseModel):
    status: str


class Revenue(BaseModel):
    source: str
    amount: float
    note: str = ""


@app.get("/api/state")
def state(team: str = roster.TEAM_ID):
    return {
        "mode": resolve_mode(),
        "team": {"id": team, "name": roster.TEAM_NAME},
        "agents": [bus.public_agent(a) for a in store.q("SELECT * FROM agents WHERE team=? AND employed=1", (team,))],
        "projects": store.q("SELECT id,title,phase,cycles,created_at,finished_at,final_report FROM projects WHERE team=? ORDER BY created_at DESC", (team,)),
        "hr": store.q("SELECT * FROM hr_requests WHERE team=? AND status='pending'", (team,)),
        "schedule": store.get_schedule(team),
        "day_state": scheduler.day_state(store.get_schedule(team)),
        "events": store.q("SELECT * FROM events WHERE team=? ORDER BY id DESC LIMIT 60", (team,)),
        "business": business.summary(team),
    }


# ---------------------------------------------------------------- Biznes: qarorlar, mijozlar, daromad
@app.get("/api/teams/{team}/business")
def business_state(team: str):
    return business.summary(team)


@app.post("/api/approvals/{ap_id}")
def approval_decide(ap_id: str, d: ApprovalDecision):
    try:
        return business.decide_approval(ap_id, d.approve, d.note, d.media_url, d.content)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/teams/{team}/leads")
def lead_add(team: str, l: Lead):
    return business.add_lead(team, l.name, l.channel, l.need, l.value, l.note)


@app.patch("/api/leads/{lead_id}")
def lead_update(lead_id: str, u: LeadUpdate):
    try:
        return business.update_lead(lead_id, u.stage, u.value, u.note)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/teams/{team}/series")
def series_add(team: str, s: Series):
    return business.create_series(team, s.title, s.premise, s.format, s.episodes, s.model, s.cadence_days)


@app.patch("/api/series/{series_id}")
def series_status(series_id: str, s: SeriesStatus):
    try:
        return business.set_series_status(series_id, s.status)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/teams/{team}/revenue")
def revenue_add(team: str, r: Revenue):
    if r.amount <= 0:
        raise HTTPException(400, "Summa musbat bo'lishi kerak")
    return business.add_revenue(team, r.source, r.amount, r.note)


@app.post("/api/teams/{team}/command")
def command(team: str, c: Command):
    """Egadan menejerga yangi topshiriq."""
    pid = store.new_id("p")
    store.insert("projects", {"id": pid, "team": team, "title": c.title, "brief": c.brief,
                              "budget": c.budget, "phase": "planning", "created_at": time.time()})
    bus.event(team, None, "command", f"Egadan yangi topshiriq: {c.title}")
    bus.publish({"type": "projects_changed"})
    return {"id": pid}


@app.post("/api/teams/{team}/ask")
async def ask(team: str, q: Question):
    return {"answer": await engine.ask_manager(team, q.question)}


@app.post("/api/teams/{team}/run-now")
def run_now(team: str):
    scheduler.run_now(team)
    return {"ok": True}


@app.get("/api/projects/{pid}")
def project(pid: str):
    p = store.one("SELECT * FROM projects WHERE id=?", (pid,))
    if not p:
        raise HTTPException(404)
    p["tasks"] = store.q("SELECT t.*, a.name agent_name FROM tasks t LEFT JOIN agents a ON a.id=t.agent_id WHERE project_id=? ORDER BY created_at", (pid,))
    return p


@app.get("/api/agents/{agent_id}")
def agent_detail(agent_id: str):
    a = store.one("SELECT * FROM agents WHERE id=?", (agent_id,))
    if not a:
        raise HTTPException(404)
    tasks = store.q("""SELECT t.*, COALESCE(p.title, CASE WHEN t.project_id LIKE 'content_%' THEN 'Kontent liniyasi'
                       WHEN t.project_id LIKE 'sales_%' THEN 'Savdo liniyasi'
                       WHEN t.project_id LIKE 'series_%' THEN 'Video serial' ELSE 'Egadan bevosita buyruq' END) project_title FROM tasks t
                       LEFT JOIN projects p ON p.id=t.project_id WHERE t.agent_id=? ORDER BY t.created_at DESC LIMIT 30""", (agent_id,))
    return {"agent": bus.public_agent(a), "tasks": tasks}


@app.post("/api/agents/{agent_id}/task")
def agent_task(agent_id: str, d: DirectTask):
    a = store.one("SELECT team FROM agents WHERE id=?", (agent_id,))
    if not a:
        raise HTTPException(404)
    try:
        return engine.give_direct_task(a["team"], agent_id, d.title, d.instructions, d.priority)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/tasks/{task_id}/decision")
def task_decision(task_id: str, d: TaskDecision):
    try:
        return engine.owner_decide_task(task_id, d.accept, d.feedback)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/hr/{req_id}")
def hr(req_id: str, d: Decision):
    try:
        return engine.decide_hr(req_id, d.approve)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.put("/api/teams/{team}/schedule")
def put_schedule(team: str, s: dict):
    store.set_schedule(team, {**store.get_schedule(team), **s})
    return store.get_schedule(team)


@app.websocket("/ws")
async def ws(sock: WebSocket):
    await sock.accept()
    qu = bus.subscribe()
    try:
        while True:
            await sock.send_json(await qu.get())
    except WebSocketDisconnect:
        pass
    finally:
        bus.unsubscribe(qu)


@app.get("/", response_class=HTMLResponse)
def index():
    body = (FRONTEND_DIR / "office.html").read_text(encoding="utf-8")
    return ("<!doctype html><html lang=\"uz\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1,viewport-fit=cover\">"
            f"</head><body>{body}</body></html>")


app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
