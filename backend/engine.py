"""Ish dvigateli: Menejer → Xodimlar → Analitik → Menejer sikli.

Loyiha bosqichlari (har bir ish siklida bitta bosqich bajariladi):
  planning  — menejer topshiriqni bo'lib, xodimlarga vazifa beradi
  working   — xodimlar vazifalarni bajaradi (har biri o'z stolida)
  review    — analitik har bir natijani sifat va normalar bo'yicha tekshiradi
  managing  — menejer qabul qiladi / qayta ishlashga qaytaradi / HR taklif qiladi / yakunlaydi
  done      — yakuniy hisobot egaga topshirildi
Loyiha 1 kun yoki 1 oy davom etsa ham, holat bazada saqlanadi va jadval bo'yicha davom etadi."""
import asyncio
import json
import random
import time

from . import bus, roster, store
from .config import FIRE_WARNING_STRIKES, MAX_REVISIONS, QUALITY_PASS_SCORE, resolve_mode
from .llm import run_agent, tool

_team_locks: dict[str, asyncio.Lock] = {}


def team_agents(team: str) -> list[dict]:
    return store.q("SELECT * FROM agents WHERE team=? AND employed=1", (team,))


def by_role(team: str, role: str) -> dict | None:
    return next((a for a in team_agents(team) if a["role"] == role), None)


def staff_table(team: str) -> str:
    rows = []
    for a in team_agents(team):
        if a["role"] in ("manager", "analyst"):
            continue
        load = store.one("SELECT COUNT(*) n FROM tasks WHERE agent_id=? AND status IN ('assigned','revision','delivered')", (a["id"],))["n"]
        rows.append(f"- {a['id']} | {a['name']} | {a['title']} {a['specialization'] or ''} | reyting {a['rating']:.0f} | ogohlantirish {a['strikes']} | ochiq vazifalar {load}")
    return "\n".join(rows) or "(xodim yo'q)"


def tasks_table(project_id: str) -> str:  # (bevosita buyruqlar alohida project_id da)
    rows = []
    for t in store.q("SELECT t.*, a.name FROM tasks t LEFT JOIN agents a ON a.id=t.agent_id WHERE project_id=? ORDER BY created_at", (project_id,)):
        rows.append(f"- {t['id']} | {t['title']} | ijrochi: {t['name'] or '—'} | holat: {t['status']} | baho: {t['score'] if t['score'] is not None else '—'} | qayta ishlash: {t['revisions']}")
    return "\n".join(rows) or "(vazifa yo'q)"


# ---------------------------------------------------------------- Menejer asboblari
MANAGER_TOOLS = [
    tool("assign_task", "Xodimga yangi vazifa berish. Xodimni mutaxassisligi, reytingi va yuklamasiga qarab tanlang.",
         {"agent_id": {"type": "string"}, "title": {"type": "string"},
          "instructions": {"type": "string", "description": "Batafsil texnik topshiriq, kutilgan natija formati"},
          "priority": {"type": "string", "enum": ["yuqori", "o'rta", "past"]}}),
    tool("accept_task", "Analitik tekshirgan vazifani qabul qilish.", {"task_id": {"type": "string"}}),
    tool("request_revision", "Vazifani aniq izoh bilan qayta ishlashga qaytarish.",
         {"task_id": {"type": "string"}, "feedback": {"type": "string"}}),
    tool("reassign_task", "Vazifani boshqa xodimga o'tkazish.",
         {"task_id": {"type": "string"}, "agent_id": {"type": "string"}, "feedback": {"type": "string"}}),
    tool("propose_hire", "Egaga yangi xodim olishni taklif qilish (ega tasdiqlaydi).",
         {"role": {"type": "string", "enum": [r for r in roster.ROLE_TEMPLATES if r != "manager"]},
          "specialization": {"type": "string"}, "reason": {"type": "string"}}),
    tool("propose_fire", "Egaga xodimni ishdan bo'shatishni taklif qilish (faqat ega ruxsati bilan).",
         {"agent_id": {"type": "string"}, "reason": {"type": "string"}}),
    tool("request_approval", "Tashqi harakat uchun egadan ruxsat so'rash: post joylash, mijozga taklif yuborish, xarajat. "
         "Hech qanday tashqi harakat egasiz bajarilmaydi.",
         {"kind": {"type": "string", "enum": ["publish", "offer", "spend", "message", "other"]},
          "channel": {"type": "string", "enum": ["instagram", "youtube", "telegram", "email", "boshqa"]},
          "title": {"type": "string"},
          "content": {"type": "string", "description": "Joylanadigan matn / taklif matni / xarajat tafsiloti"},
          "media_prompt": {"type": "string", "description": "Higgsfield uchun rasm/video prompti (bo'lmasa bo'sh)"},
          "cost": {"type": "string", "description": "Taxminiy xarajat (kredit yoki $), bo'lmasa '0'"},
          "expected": {"type": "string", "description": "Kutilgan natija: qamrov, lidlar, daromad — farazlari bilan"}}),
    tool("submit_final_report", "Barcha vazifalar qabul qilingach, egaga yakuniy hisobot topshirish.",
         {"report": {"type": "string", "description": "Yakuniy hisobot: xulosa, natijalar, xavflar, keyingi qadamlar"}}),
]

ANALYST_TOOLS = [
    tool("submit_review", "Vazifa bo'yicha xulosa berish.",
         {"score": {"type": "integer", "description": "0-100"},
          "passed": {"type": "boolean"},
          "issues": {"type": "string", "description": "Kamchiliklar ro'yxati"},
          "norms_check": {"type": "string", "description": "ShNQ/QMQ muvofiqligi bo'yicha xulosa"}}),
]


def make_manager_handler(team: str, project: dict, state: dict):
    async def handle(name: str, inp: dict) -> str:
        if name == "assign_task":
            ag = store.one("SELECT * FROM agents WHERE id=? AND team=? AND employed=1", (inp["agent_id"], team))
            if not ag:
                return "Bunday xodim yo'q. Xodimlar ro'yxatidagi ID dan foydalaning."
            tid = store.new_id("t")
            store.insert("tasks", {"id": tid, "project_id": project["id"], "agent_id": ag["id"],
                                   "title": inp["title"], "instructions": inp["instructions"],
                                   "priority": inp["priority"], "status": "assigned",
                                   "created_at": time.time(), "updated_at": time.time()})
            bus.event(team, ag["id"], "assign", f"Menejer → {ag['name']}: «{inp['title']}»")
            return f"Vazifa {tid} {ag['name']}ga berildi."
        if name in ("accept_task", "request_revision", "reassign_task"):
            t = store.one("SELECT * FROM tasks WHERE id=? AND project_id=?", (inp["task_id"], project["id"]))
            if not t:
                return "Vazifa topilmadi."
            if name == "accept_task":
                store.update("tasks", t["id"], {"status": "accepted", "updated_at": time.time()})
                store.ex("UPDATE agents SET tasks_done=tasks_done+1 WHERE id=?", (t["agent_id"],))
                bus.event(team, t["agent_id"], "accept", f"Qabul qilindi: «{t['title']}»")
                return "Qabul qilindi."
            if t["revisions"] >= MAX_REVISIONS and name == "request_revision":
                return f"Bu vazifa {MAX_REVISIONS} marta qaytarilgan. Boshqa xodimga o'tkazing (reassign_task)."
            row = {"status": "revision", "revisions": t["revisions"] + 1, "updated_at": time.time(),
                   "instructions": t["instructions"] + f"\n\n[MENEJER IZOHI #{t['revisions'] + 1}]: {inp['feedback']}"}
            if name == "reassign_task":
                if not store.one("SELECT id FROM agents WHERE id=? AND employed=1", (inp["agent_id"],)):
                    return "Bunday xodim yo'q."
                row["agent_id"] = inp["agent_id"]
                row["revisions"] = 0
            store.update("tasks", t["id"], row)
            bus.event(team, row.get("agent_id", t["agent_id"]), "revision", f"Qayta ishlashga: «{t['title']}»")
            return "Qayta ishlashga yuborildi."
        if name in ("propose_hire", "propose_fire"):
            store.insert("hr_requests", {"id": store.new_id("hr"), "team": team,
                                         "kind": "hire" if name == "propose_hire" else "fire",
                                         "agent_id": inp.get("agent_id"), "role": inp.get("role"),
                                         "specialization": inp.get("specialization", ""),
                                         "reason": inp["reason"], "created_at": time.time()})
            bus.event(team, None, "hr", f"HR taklifi egaga yuborildi: {name.replace('propose_', '')} — {inp['reason'][:120]}")
            bus.publish({"type": "hr_changed"})
            return "Taklif egaga yuborildi, uning qaroriga qadar kuting."
        if name == "request_approval":
            from . import business
            ap = business.create_approval(team, None, kind=inp["kind"], channel=inp["channel"], title=inp["title"],
                                          content=inp["content"], media_prompt=inp["media_prompt"],
                                          cost=inp["cost"], expected=inp["expected"])
            return f"So'rov {ap['id']} egaga yuborildi. Ega tasdiqlamaguncha hech narsa e'lon qilinmaydi."
        if name == "submit_final_report":
            open_ = store.one("SELECT COUNT(*) n FROM tasks WHERE project_id=? AND status!='accepted'", (project["id"],))["n"]
            if open_:
                return f"Hali {open_} ta vazifa qabul qilinmagan. Avval ularni yakunlang."
            state["final"] = inp["report"]
            return "Hisobot qabul qilindi."
        return "Noma'lum asbob."
    return handle


def business_context(team: str) -> str:
    from . import business
    return business.context_for_manager(team)


# ---------------------------------------------------------------- Bosqichlar
async def phase_planning(team: str, project: dict) -> None:
    mgr = by_role(team, "manager")
    bus.set_status(mgr["id"], "meeting", f"Rejalashtirmoqda: {project['title']}", "meeting")
    if resolve_mode() == "sim":
        await sim_plan(team, project)
    else:
        prompt = (f"EGADAN YANGI TOPSHIRIQ\nNomi: {project['title']}\nByudjet: {project['budget'] or 'ko‘rsatilmagan'}\n"
                  f"Tavsif:\n{project['brief']}\n\nJamoangiz:\n{staff_table(team)}\n\n{business_context(team)}\n\n"
                  "Topshiriqni bosqichlarga bo'ling va assign_task orqali vazifalarni taqsimlang. "
                  "Kerakli mutaxassis bo'lmasa — propose_hire. Oxirida egaga qisqa reja yozing.")
        plan = await run_agent(mgr, prompt, MANAGER_TOOLS, make_manager_handler(team, project, {}))
        bus.event(team, mgr["id"], "plan", plan[:600] or "Reja tuzildi.")
    store.update("projects", project["id"], {"phase": "working"})
    bus.set_status(mgr["id"], "idle", "Jamoani kuzatmoqda", "desk")


async def run_worker(team: str, project: dict, task: dict) -> None:
    ag = store.one("SELECT * FROM agents WHERE id=?", (task["agent_id"],))
    bus.set_status(ag["id"], "working", f"Ishlamoqda: {task['title']}", "desk")
    if resolve_mode() == "sim":
        await asyncio.sleep(random.uniform(4, 9))
        out = sim_deliverable(ag, task)
    else:
        prev = f"\n\nOldingi natijangiz:\n{task['deliverable']}\n\nAnalitik xulosasi:\n{task['review']}" if task["deliverable"] else ""
        accepted = store.q("SELECT title, deliverable FROM tasks WHERE project_id=? AND status='accepted'", (project["id"],))
        ctx = "\n\n".join(f"### {a['title']}\n{a['deliverable'][:3000]}" for a in accepted)
        out = await run_agent(ag, f"LOYIHA: {project['title']}\n{project['brief']}\n\n"
                                  f"Jamoaning qabul qilingan natijalari:\n{ctx or '(hali yo`q)'}\n\n"
                                  f"SIZNING VAZIFANGIZ: {task['title']} (muhimlik: {task['priority']})\n"
                                  f"{task['instructions']}{prev}\n\nTo'liq natijani yozing.")
    store.update("tasks", task["id"], {"status": "delivered", "deliverable": out, "updated_at": time.time()})
    bus.event(team, ag["id"], "deliver", f"{ag['name']} topshirdi: «{task['title']}»")
    bus.set_status(ag["id"], "idle", "Navbatdagi vazifani kutmoqda", "desk")


async def phase_working(team: str, project: dict) -> None:
    todo = store.q("SELECT * FROM tasks WHERE project_id=? AND status IN ('assigned','revision')", (project["id"],))
    per_agent: dict[str, dict] = {}
    for t in todo:                      # har bir xodim bir siklda bitta vazifa bajaradi
        per_agent.setdefault(t["agent_id"], t)
    await asyncio.gather(*(run_worker(team, project, t) for t in per_agent.values()))
    left = store.one("SELECT COUNT(*) n FROM tasks WHERE project_id=? AND status IN ('assigned','revision')", (project["id"],))["n"]
    if not left:
        store.update("projects", project["id"], {"phase": "review"})


async def review_one(team: str, project: dict, analyst: dict, task: dict) -> None:
    ag = store.one("SELECT * FROM agents WHERE id=?", (task["agent_id"],))
    result: dict = {}
    if resolve_mode() == "sim":
        await asyncio.sleep(random.uniform(2, 4))
        score = random.randint(60, 98)
        result = {"score": score, "passed": score >= QUALITY_PASS_SCORE,
                  "issues": "Kichik kamchiliklar yo'q." if score >= QUALITY_PASS_SCORE else "O'lchamlar asoslanmagan, ayrim bo'limlar to'liq emas.",
                  "norms_check": "Evakuatsiya yo'llari va yong'in xavfsizligi talablari (demo) tekshirildi."}
    else:
        async def handle(name: str, inp: dict) -> str:
            result.update(inp)
            return "Xulosa qabul qilindi."
        await run_agent(analyst, f"LOYIHA: {project['title']}\n{project['brief']}\n\nVAZIFA: {task['title']}\n"
                                 f"Topshiriq:\n{task['instructions']}\n\nIJROCHI: {ag['name']} ({ag['title']})\n"
                                 f"NATIJA:\n{task['deliverable']}\n\nTekshiring va submit_review orqali baho bering. "
                                 f"O'tish chegarasi: {QUALITY_PASS_SCORE}.", ANALYST_TOOLS, handle)
        if not result:
            result = {"score": 0, "passed": False, "issues": "Analitik xulosa bermadi", "norms_check": "—"}
    score = float(result["score"])
    review = f"Baho: {score:.0f}/100 — {'O`TDI' if result['passed'] else 'O`TMADI'}\nKamchiliklar: {result['issues']}\nNormalar: {result['norms_check']}"
    store.update("tasks", task["id"], {"status": "reviewed", "review": review, "score": score, "updated_at": time.time()})
    rating = ag["rating"] * 0.7 + score * 0.3
    strikes = ag["strikes"] + 1 if score < QUALITY_PASS_SCORE else 0
    store.update("agents", ag["id"], {"rating": rating, "strikes": strikes})
    bus.event(team, analyst["id"], "review", f"{ag['name']} — «{task['title']}»: {score:.0f}/100")


async def phase_review(team: str, project: dict) -> None:
    analyst = by_role(team, "analyst")
    tasks = store.q("SELECT * FROM tasks WHERE project_id=? AND status='delivered'", (project["id"],))
    for t in tasks:  # analitik bitta — vazifalarni navbat bilan tekshiradi
        bus.set_status(analyst["id"], "reviewing", f"Tekshirmoqda: {t['title']}", "desk")
        await review_one(team, project, analyst, t)
    bus.set_status(analyst["id"], "idle", "Navbatdagi ishni kutmoqda", "desk")
    store.update("projects", project["id"], {"phase": "managing"})


async def phase_managing(team: str, project: dict) -> None:
    mgr = by_role(team, "manager")
    bus.set_status(mgr["id"], "meeting", f"Natijalarni tekshirmoqda: {project['title']}", "meeting")
    state: dict = {}
    handler = make_manager_handler(team, project, state)
    if resolve_mode() == "sim":
        await asyncio.sleep(3)
        for t in store.q("SELECT * FROM tasks WHERE project_id=? AND status='reviewed'", (project["id"],)):
            if (t["score"] or 0) >= QUALITY_PASS_SCORE or t["revisions"] >= MAX_REVISIONS:
                await handler("accept_task", {"task_id": t["id"]})
                ag = store.one("SELECT role FROM agents WHERE id=?", (t["agent_id"],)) or {}
                if ag.get("role") in ("marketer", "content"):
                    await handler("request_approval", {"kind": "publish", "channel": "instagram", "title": f"{project['title']}: loyiha posti",
                                  "content": f"Yangi loyiha: {project['title']} ✨\nKonsept, interyer va chizmalar — bir jamoada.\nLoyihangizni muhokama qilish uchun DM yozing 📩\n#arxitektura #uyloyiha #toshkent",
                                  "media_prompt": "Photoreal exterior of a modern two-story Uzbek family house, warm brick and walnut wood facade, golden hour, 35mm lens, soft shadows",
                                  "cost": "2 kredit (Banana Pro 2k)", "expected": "Faraz: 3–8 ming qamrov, 5–15 ta DM"})
                elif ag.get("role") == "sales":
                    await handler("request_approval", {"kind": "offer", "channel": "boshqa", "title": "Yangi xizmat paketlari va narxlar",
                                  "content": "Konsept — 900 $ · Standart (konsept+AR chizmalar) — 2 400 $ · To'liq (+interyer+smeta) — 4 800 $",
                                  "media_prompt": "", "cost": "0", "expected": "Narxlar sahifasi va DM javoblari uchun"})
            else:
                await handler("request_revision", {"task_id": t["id"], "feedback": "Analitik kamchiliklarini tuzating."})
        for a in team_agents(team):
            if a["strikes"] >= FIRE_WARNING_STRIKES and not store.one("SELECT id FROM hr_requests WHERE agent_id=? AND status='pending'", (a["id"],)):
                await handler("propose_fire", {"agent_id": a["id"], "reason": f"{a['name']} ketma-ket {a['strikes']} marta sifatsiz ish topshirdi."})
        if not store.one("SELECT COUNT(*) n FROM tasks WHERE project_id=? AND status!='accepted'", (project["id"],))["n"]:
            await handler("submit_final_report", {"report": sim_report(project)})
    else:
        details = "\n\n".join(
            f"## {t['id']} — {t['title']} (ijrochi {t['agent_id']}, qayta ishlash {t['revisions']})\n"
            f"NATIJA (qisqa):\n{(t['deliverable'] or '')[:2500]}\n\nANALITIK:\n{t['review']}"
            for t in store.q("SELECT * FROM tasks WHERE project_id=? AND status='reviewed'", (project["id"],)))
        unassigned = store.q("SELECT id, title FROM tasks WHERE project_id=? AND status='unassigned'", (project["id"],))
        await run_agent(mgr, f"LOYIHA: {project['title']}\n{project['brief']}\n\nVazifalar holati:\n{tasks_table(project['id'])}\n\n"
                             f"Tekshirilgan natijalar:\n{details or '(yo`q)'}\n\n"
                             f"Ijrochisiz qolgan vazifalar (reassign_task qiling): {unassigned or 'yo`q'}\n\n"
                             f"Jamoa:\n{staff_table(team)}\n\n"
                             f"{business_context(team)}\n\n"
                             "Har bir tekshirilgan vazifa bo'yicha qaror qabul qiling (accept_task / request_revision / reassign_task). "
                             "Qabul qilingan marketing/savdo natijasi tashqariga chiqishi kerak bo'lsa (post, taklif, xarajat) — "
                             "request_approval bilan egadan ruxsat so'rang; o'zingiz hech narsani e'lon qilmang. "
                             "Loyiha to'liq bo'lishi uchun yana vazifa kerak bo'lsa — assign_task. "
                             f"{FIRE_WARNING_STRIKES}+ ogohlantirishli xodim bo'lsa propose_fire ni ko'rib chiqing. "
                             "Hammasi qabul qilingan va loyiha to'liq bo'lsa — submit_final_report.",
                        MANAGER_TOOLS, handler)
    if state.get("final"):
        store.update("projects", project["id"], {"phase": "done", "final_report": state["final"], "finished_at": time.time()})
        bus.event(team, mgr["id"], "done", f"✅ Loyiha yakunlandi: {project['title']}")
    else:
        pending = store.one("SELECT COUNT(*) n FROM tasks WHERE project_id=? AND status IN ('assigned','revision','unassigned')", (project["id"],))["n"]
        store.update("projects", project["id"], {"phase": "working" if pending else "managing"})
    bus.set_status(mgr["id"], "idle", "Jamoani kuzatmoqda", "desk")
    bus.publish({"type": "projects_changed"})


# ---------------------------------------------------------------- Egadan bevosita buyruqlar
def direct_project(team: str) -> dict:
    return {"id": f"direct_{team}", "title": "Egadan bevosita buyruq",
            "brief": "Ega bu vazifani menejerni chetlab, to'g'ridan-to'g'ri sizga berdi. Natijani egasi o'zi tekshiradi."}


def give_direct_task(team: str, agent_id: str, title: str, instructions: str, priority: str = "yuqori") -> dict:
    ag = store.one("SELECT * FROM agents WHERE id=? AND team=? AND employed=1", (agent_id, team))
    if not ag:
        raise ValueError("Xodim topilmadi")
    tid = store.new_id("t")
    row = {"id": tid, "project_id": direct_project(team)["id"], "agent_id": agent_id, "title": title,
           "instructions": instructions, "priority": priority, "status": "assigned", "direct": 1,
           "created_at": time.time(), "updated_at": time.time()}
    store.insert("tasks", row)
    bus.event(team, agent_id, "assign", f"Ega → {ag['name']}: «{title}»")
    return row


def owner_decide_task(task_id: str, accept: bool, feedback: str = "") -> dict:
    t = store.one("SELECT t.*, a.team FROM tasks t JOIN agents a ON a.id=t.agent_id WHERE t.id=?", (task_id,))
    if not t:
        raise ValueError("Vazifa topilmadi")
    if t["status"] not in ("delivered", "reviewed"):
        raise ValueError("Bu vazifa hali tekshirishga tayyor emas")
    if accept:
        store.update("tasks", task_id, {"status": "accepted", "updated_at": time.time()})
        store.ex("UPDATE agents SET tasks_done=tasks_done+1 WHERE id=?", (t["agent_id"],))
        bus.event(t["team"], t["agent_id"], "accept", f"Ega qabul qildi: «{t['title']}»")
    else:
        store.update("tasks", task_id, {"status": "revision", "revisions": t["revisions"] + 1, "updated_at": time.time(),
                     "instructions": t["instructions"] + f"\n\n[EGA IZOHI #{t['revisions'] + 1}]: {feedback or 'Qayta ishlang.'}"})
        bus.event(t["team"], t["agent_id"], "revision", f"Ega qayta ishlashga qaytardi: «{t['title']}»")
    bus.publish({"type": "projects_changed"})
    return store.one("SELECT * FROM tasks WHERE id=?", (task_id,))


async def phase_direct(team: str) -> None:
    """Har siklda: bevosita buyruqlarni bajarish va analitik tekshiruvi (qarorni ega qabul qiladi)."""
    proj = direct_project(team)
    todo = store.q("SELECT * FROM tasks WHERE direct=1 AND project_id=? AND status IN ('assigned','revision')", (proj["id"],))
    per_agent: dict[str, dict] = {}
    for t in todo:
        per_agent.setdefault(t["agent_id"], t)
    await asyncio.gather(*(run_worker(team, proj, t) for t in per_agent.values()))
    analyst = by_role(team, "analyst")
    for t in store.q("SELECT * FROM tasks WHERE direct=1 AND project_id=? AND status='delivered'", (proj["id"],)):
        if not analyst or t["agent_id"] == analyst["id"]:
            store.update("tasks", t["id"], {"status": "reviewed", "review": "Analitikning o'z ishi — egasi tekshiradi."})
            continue
        bus.set_status(analyst["id"], "reviewing", f"Tekshirmoqda: {t['title']}", "desk")
        await review_one(team, proj, analyst, t)
        bus.set_status(analyst["id"], "idle", "Navbatdagi ishni kutmoqda", "desk")


PHASES = {"planning": phase_planning, "working": phase_working, "review": phase_review, "managing": phase_managing}


async def cycle(team: str) -> None:
    """Bitta ish sikli: har bir faol loyiha bir bosqich oldinga siljiydi."""
    lock = _team_locks.setdefault(team, asyncio.Lock())
    if lock.locked():
        return
    async with lock:
        try:
            await phase_direct(team)
        except Exception as e:  # noqa: BLE001
            bus.event(team, None, "error", f"Xato (bevosita buyruqlar): {e}")
        try:
            from . import business
            await business.run_pipelines(team)
        except Exception as e:  # noqa: BLE001
            bus.event(team, None, "error", f"Xato (biznes liniyalari): {e}")
        for p in store.q("SELECT * FROM projects WHERE team=? AND phase!='done' ORDER BY created_at", (team,)):
            store.update("projects", p["id"], {"cycles": p["cycles"] + 1})
            try:
                await PHASES[p["phase"]](team, p)
            except Exception as e:  # noqa: BLE001
                bus.event(team, None, "error", f"Xato ({p['title']}, {p['phase']}): {e}")
            bus.publish({"type": "projects_changed"})


async def ask_manager(team: str, question: str) -> str:
    mgr = by_role(team, "manager")
    bus.set_status(mgr["id"], "meeting", "Egaga hisobot bermoqda", "meeting")
    projects = store.q("SELECT * FROM projects WHERE team=? ORDER BY created_at DESC LIMIT 5", (team,))
    ctx = "\n\n".join(f"# {p['title']} — bosqich: {p['phase']}, sikllar: {p['cycles']}\n{tasks_table(p['id'])}" for p in projects)
    try:
        if resolve_mode() == "sim":
            await asyncio.sleep(1.5)
            return f"(Demo rejim) Hurmatli rahbar, hozirgi holat:\n{ctx or 'Faol loyiha yo`q.'}"
        return await run_agent(mgr, f"Ega sizga savol berdi: {question}\n\nBo'lim holati:\n{ctx}\n\nJamoa:\n{staff_table(team)}\n\nQisqa va aniq javob bering.")
    finally:
        bus.set_status(mgr["id"], "idle", "Jamoani kuzatmoqda", "desk")


# ---------------------------------------------------------------- HR (ega qarori)
NEW_NAMES = ["Nodir", "Kamola", "Shoxrux", "Gulnoza", "Ulug'bek", "Madina", "Javohir", "Sevara", "Zarina", "Farrux"]


def decide_hr(req_id: str, approve: bool) -> dict:
    req = store.one("SELECT * FROM hr_requests WHERE id=?", (req_id,))
    if not req or req["status"] != "pending":
        raise ValueError("So'rov topilmadi yoki allaqachon hal qilingan")
    store.update("hr_requests", req_id, {"status": "approved" if approve else "rejected", "decided_at": time.time()})
    team = req["team"]
    if not approve:
        bus.event(team, req["agent_id"], "hr", "Ega HR taklifini rad etdi.")
    elif req["kind"] == "hire":
        used = {a["name"] for a in store.q("SELECT name FROM agents")}
        name = next((n for n in NEW_NAMES if n not in used), f"Xodim-{random.randint(100, 999)}")
        ag = roster.hire(team, name, req["role"], req["specialization"] or "")
        bus.event(team, ag["id"], "hire", f"🎉 Yangi xodim: {name} — {ag['title']}")
        bus.publish({"type": "agent", "agent": bus.public_agent(store.one("SELECT * FROM agents WHERE id=?", (ag["id"],)))})
    else:
        ag = store.one("SELECT * FROM agents WHERE id=?", (req["agent_id"],))
        store.update("agents", ag["id"], {"employed": 0, "fired_at": time.time()})
        store.ex("UPDATE tasks SET status='unassigned', agent_id=NULL WHERE agent_id=? AND status IN ('assigned','revision','delivered')", (ag["id"],))
        bus.set_status(ag["id"], "fired", "Ofisni tark etmoqda", "exit")
        bus.event(team, ag["id"], "fire", f"{ag['name']} ishdan bo'shatildi. Uning vazifalari menejerga qaytarildi.")
        p = store.q("SELECT DISTINCT project_id FROM tasks WHERE status='unassigned'")
        for row in p:
            store.ex("UPDATE projects SET phase='managing' WHERE id=? AND phase!='done'", (row["project_id"],))
    bus.publish({"type": "hr_changed"})
    return req


# ---------------------------------------------------------------- Demo (API kalitisiz) rejim
SIM_PLAN = {
    "architect": ("Hajmiy-rejaviy yechim va funksional zonalash", "Xonalar tarkibi, maydonlar balansi, konsept."),
    "interior": ("Interyer konsepsiyasi", "Uslub, rang palitrasi, materiallar va mebel joylashuvi."),
    "drafter": ("Qavat rejalari va kesimlar varag'i", "AR-1..AR-6 varaqlar tarkibi, o'qlar, o'lchamlar."),
    "structural": ("Konstruktiv sxema va poydevor", "Karkas turi, seysmiklik, poydevor dastlabki hisobi."),
    "estimator": ("Dastlabki smeta", "Ishlar hajmi qaydnomasi va jami qiymat."),
    "marketer": ("Loyiha bo'yicha Instagram/YouTube kontent rejasi", "3 ta post va 1 ta Reels: matn, xeshteg, Higgsfield prompti."),
    "sales": ("Shunga o'xshash loyihalar uchun xizmat paketlari va narxlar", "3 paket (Konsept / Standart / To'liq), narx asoslari."),
}


async def sim_plan(team: str, project: dict) -> None:
    await asyncio.sleep(3)
    handler = make_manager_handler(team, project, {})
    for a in team_agents(team):
        if a["role"] in SIM_PLAN:
            title, instr = SIM_PLAN[a["role"]]
            await handler("assign_task", {"agent_id": a["id"], "title": title, "instructions": instr, "priority": "yuqori"})
    bus.event(team, None, "plan", f"Menejer «{project['title']}» bo'yicha reja tuzdi va vazifalarni taqsimladi.")


def sim_deliverable(ag: dict, task: dict) -> str:
    return (f"# {task['title']}\nIjrochi: {ag['name']} ({ag['title']})\n\n"
            "(Demo rejim — haqiqiy natija uchun ANTHROPIC_API_KEY o'rnating yoki `ant auth login` bajaring.)\n\n"
            "| Band | Qiymat |\n|---|---|\n| Umumiy maydon | 180 m² |\n| Qavatlar | 2 |\n| Seysmiklik | 8 ball |\n")


def sim_report(project: dict) -> str:
    return (f"# Yakuniy hisobot: {project['title']}\n\nBarcha vazifalar analitik tekshiruvidan o'tdi va qabul qilindi.\n"
            "Keyingi qadam: litsenziyali arxitektor tomonidan ekspertiza va tasdiqlash.")
