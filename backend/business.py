"""Biznes qatlami: bo'lim daromad keltiradigan birlik sifatida.

Ikkita avtonom liniya har ish siklida o'zi ishlaydi, lekin tashqariga chiqishdan oldin egadan so'raydi:
  • Kontent liniyasi — marketolog har kuni post/Reels tayyorlaydi → analitik tekshiradi → "Qarorlar markazi"ga
    joylash uchun ruxsat so'rovi (kind=publish). Ega tasdiqlasa — publisher.py Instagram/YouTube'ga joylaydi.
  • Savdo liniyasi — yangi mijoz (lid) qo'shilganda sotuvchi tijoriy taklif tayyorlaydi → analitik tekshiradi →
    mijozga yuborish uchun ruxsat so'rovi (kind=offer).
Daromad va mijozlar voronkasi shu yerda hisoblanadi (maqsad: config.REVENUE_GOAL)."""
import json
import time
from datetime import timedelta

from . import bus, publisher, scheduler, store
from .config import MAX_REVISIONS, QUALITY_PASS_SCORE, REVENUE_GOAL, resolve_mode
from .llm import run_agent, tool

STAGES = ["new", "contacted", "proposal", "won", "lost"]
SOURCES = ["mijoz_loyihasi", "katalog", "konsultatsiya", "instagram", "youtube", "boshqa"]


def pipeline_project(team: str, kind: str) -> dict:
    if kind == "content":
        return {"id": f"content_{team}", "title": "Kontent liniyasi (Instagram · YouTube)",
                "brief": "Bo'limning ijtimoiy tarmoqlari uchun kundalik kontent. Maqsad — mijoz so'rovlari (lidlar). "
                         "Tekshiruv mezoni: foydali/qiziqarli, faktlar to'g'ri, yolg'on va'da yo'q, CTA aniq, platforma qoidalari, "
                         "AI-tasvir belgilangan."}
    return {"id": f"sales_{team}", "title": "Savdo liniyasi",
            "brief": "Yangi mijozlar uchun tijoriy takliflar. Tekshiruv mezoni: narx asoslangan, bosqichlar va muddatlar aniq, "
                     "kafolat va yolg'on va'da yo'q, keyingi qadam aniq."}


def _agent(team: str, *roles: str) -> dict | None:
    for r in roles:
        a = store.one("SELECT * FROM agents WHERE team=? AND role=? AND employed=1 ORDER BY rating DESC", (team, r))
        if a:
            return a
    return None


# ---------------------------------------------------------------- Qarorlar markazi (ega ruxsati)
def create_approval(team: str, agent_id: str | None, *, kind: str, channel: str, title: str, content: str,
                    media_prompt: str = "", cost: str = "0", expected: str = "", task_id: str | None = None,
                    lead_id: str | None = None) -> dict:
    row = {"id": store.new_id("ap"), "team": team, "agent_id": agent_id, "task_id": task_id, "lead_id": lead_id,
           "kind": kind, "channel": channel, "title": title, "content": content, "media_prompt": media_prompt,
           "media_url": "", "cost": cost, "expected": expected, "status": "pending", "created_at": time.time()}
    store.insert("approvals", row)
    bus.event(team, agent_id, "approval", f"🛎️ Ruxsat so'rovi: {title}")
    bus.publish({"type": "approvals_changed"})
    return row


def decide_approval(ap_id: str, approve: bool, note: str = "", media_url: str = "", content: str | None = None) -> dict:
    ap = store.one("SELECT * FROM approvals WHERE id=?", (ap_id,))
    if not ap or ap["status"] != "pending":
        raise ValueError("So'rov topilmadi yoki allaqachon hal qilingan")
    team = ap["team"]
    upd = {"decided_at": time.time(), "owner_note": note, "media_url": media_url or ap["media_url"] or ""}
    if content is not None and content.strip():
        upd["content"] = content  # ega matnni o'zi tahrirlagan bo'lishi mumkin
    if not approve:
        upd["status"] = "rejected"
        store.update("approvals", ap_id, upd)
        bus.event(team, ap["agent_id"], "approval", f"Ega rad etdi: {ap['title']}" + (f" — {note}" if note else ""))
        # izoh bilan rad etilgan kontent/taklif — xodimga qayta tayyorlash uchun qaytadi
        if note and ap["task_id"]:
            t = store.one("SELECT * FROM tasks WHERE id=?", (ap["task_id"],))
            if t and t["revisions"] < MAX_REVISIONS:
                store.update("tasks", t["id"], {"status": "revision", "revisions": t["revisions"] + 1, "updated_at": time.time(),
                                                "instructions": t["instructions"] + f"\n\n[EGA IZOHI]: {note}"})
    else:
        ap = {**ap, **upd}
        if ap["kind"] == "publish":
            status, result = publisher.publish(ap)
        elif ap["kind"] == "offer":
            status, result = "approved", "Tasdiqlandi. Taklifni mijozga yuboring (matnni nusxa olish mumkin)."
            if ap["lead_id"]:
                store.update("leads", ap["lead_id"], {"stage": "proposal", "updated_at": time.time()})
        else:
            status, result = "approved", "Tasdiqlandi."
        upd.update({"status": status, "result": result})
        store.update("approvals", ap_id, upd)
        bus.event(team, ap["agent_id"], "approval", f"✅ Ega tasdiqladi: {ap['title']} — {result[:140]}")
    bus.publish({"type": "approvals_changed"})
    return store.one("SELECT * FROM approvals WHERE id=?", (ap_id,))


# ---------------------------------------------------------------- Mijozlar va daromad
def add_lead(team: str, name: str, channel: str, need: str, value: float = 0, note: str = "") -> dict:
    row = {"id": store.new_id("ld"), "team": team, "name": name, "channel": channel, "need": need, "value": value,
           "stage": "new", "note": note, "created_at": time.time(), "updated_at": time.time()}
    store.insert("leads", row)
    bus.event(team, None, "lead", f"Yangi mijoz: {name} ({channel}) — {need[:80]}")
    sales = _agent(team, "sales")
    if sales:  # sotuvchiga avtomatik vazifa: tijoriy taklif
        proj = pipeline_project(team, "sales")
        store.insert("tasks", {"id": store.new_id("t"), "project_id": proj["id"], "agent_id": sales["id"], "lead_id": row["id"],
                               "title": f"Tijoriy taklif: {name}",
                               "instructions": f"Mijoz: {name}\nKanal: {channel}\nEhtiyoji: {need}\nTaxminiy byudjet: {value or 'noma`lum'} $\n{note}\n\n"
                                               "Mijozga yuboriladigan qisqa, aniq tijoriy taklif yozing: salomlashish, tushunganimiz, "
                                               "taklif etilgan paket(lar), narx va asosi, muddat, keyingi qadam.",
                               "priority": "yuqori", "status": "assigned", "created_at": time.time(), "updated_at": time.time()})
        store.update("leads", row["id"], {"stage": "contacted"})
    bus.publish({"type": "business_changed"})
    return row


def update_lead(lead_id: str, stage: str | None = None, value: float | None = None, note: str | None = None) -> dict:
    ld = store.one("SELECT * FROM leads WHERE id=?", (lead_id,))
    if not ld:
        raise ValueError("Mijoz topilmadi")
    upd: dict = {"updated_at": time.time()}
    if value is not None:
        upd["value"] = value
    if note is not None:
        upd["note"] = note
    if stage:
        if stage not in STAGES:
            raise ValueError("Noto'g'ri bosqich")
        upd["stage"] = stage
    store.update("leads", lead_id, upd)
    ld = {**ld, **upd}
    if stage == "won" and ld["value"] and not store.one("SELECT id FROM revenue WHERE lead_id=?", (lead_id,)):
        add_revenue(ld["team"], "mijoz_loyihasi", float(ld["value"]), f"Shartnoma: {ld['name']}", lead_id)
    bus.publish({"type": "business_changed"})
    return ld


def add_revenue(team: str, source: str, amount: float, note: str = "", lead_id: str | None = None) -> dict:
    row = {"id": store.new_id("rv"), "team": team, "source": source if source in SOURCES else "boshqa",
           "amount": amount, "note": note, "lead_id": lead_id, "ts": time.time()}
    store.insert("revenue", row)
    bus.event(team, None, "revenue", f"💰 Daromad: +{amount:,.0f} $ ({row['source']}) {note}".strip())
    bus.publish({"type": "business_changed"})
    return row


def summary(team: str) -> dict:
    total = store.one("SELECT COALESCE(SUM(amount),0) s FROM revenue WHERE team=?", (team,))["s"]
    month_start = time.time() - 30 * 86400
    month = store.one("SELECT COALESCE(SUM(amount),0) s FROM revenue WHERE team=? AND ts>=?", (team, month_start))["s"]
    by_source = store.q("SELECT source, SUM(amount) amount FROM revenue WHERE team=? GROUP BY source ORDER BY amount DESC", (team,))
    funnel = {s: 0 for s in STAGES}
    for r in store.q("SELECT stage, COUNT(*) n FROM leads WHERE team=? GROUP BY stage", (team,)):
        funnel[r["stage"]] = r["n"]
    return {
        "goal": REVENUE_GOAL, "total": total, "last_30_days": month, "by_source": by_source, "funnel": funnel,
        "leads": store.q("SELECT * FROM leads WHERE team=? ORDER BY updated_at DESC LIMIT 50", (team,)),
        "revenue": store.q("SELECT * FROM revenue WHERE team=? ORDER BY ts DESC LIMIT 30", (team,)),
        "approvals": store.q("SELECT a.*, g.name agent_name FROM approvals a LEFT JOIN agents g ON g.id=a.agent_id "
                             "WHERE a.team=? ORDER BY (a.status='pending') DESC, a.created_at DESC LIMIT 40", (team,)),
        "channels": publisher.channels_status(),
    }


def context_for_manager(team: str) -> str:
    s = summary(team)
    rejected = store.q("SELECT title, owner_note FROM approvals WHERE team=? AND status='rejected' AND owner_note!='' "
                       "ORDER BY decided_at DESC LIMIT 5", (team,))
    pending = sum(1 for a in s["approvals"] if a["status"] == "pending")
    lines = [f"BIZNES HOLATI: daromad {s['total']:,.0f} $ / maqsad {s['goal']:,.0f} $ (so'nggi 30 kun: {s['last_30_days']:,.0f} $).",
             "Mijozlar voronkasi: " + ", ".join(f"{k}={v}" for k, v in s["funnel"].items()) + f". Egadan javob kutayotgan so'rovlar: {pending}."]
    if rejected:
        lines.append("Ega yaqinda rad etgan takliflar (izohlarini hisobga oling):\n" +
                     "\n".join(f"- {r['title']}: {r['owner_note']}" for r in rejected))
    return "\n".join(lines)


# ---------------------------------------------------------------- Avtonom liniyalar
POST_TOOLS = [
    tool("submit_post", "Tayyor postni topshirish (ega tasdig'iga boradi).",
         {"channel": {"type": "string", "enum": ["instagram", "youtube"]},
          "title": {"type": "string", "description": "Ichki nom / YouTube sarlavhasi"},
          "caption": {"type": "string", "description": "Post matni yoki video tavsifi, xeshteglar va CTA bilan"},
          "media_prompt": {"type": "string", "description": "Higgsfield uchun inglizcha kinematografik prompt"},
          "expected": {"type": "string", "description": "Kutilgan natija va farazlar"}}),
]
CONTENT_IDEAS = [
    ("Oldin/keyin: eski hovli → zamonaviy uy", "instagram"),
    ("6 sotixga 4 yotoqxonali uy: 3 ta reja varianti", "instagram"),
    ("Uy qurishda eng ko'p qilinadigan 5 xato (Shorts)", "youtube"),
    ("Interyer: kichik oshxonani kattaroq ko'rsatish usullari", "instagram"),
    ("Loyiha qanday tug'iladi: eskizdan renderga (Shorts)", "youtube"),
]


def _today_start(team: str) -> float:
    s = store.get_schedule(team) or {}
    now = scheduler.local_now(s)
    start_local = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return (start_local - timedelta(hours=s.get("timezone_offset_hours", 5))).timestamp()


def _maybe_create_content_task(team: str) -> None:
    sched = store.get_schedule(team) or {}
    per_day = int(sched.get("content_per_day", 1) or 0)
    mk = _agent(team, "marketer", "content")
    if not per_day or not mk:
        return
    pid = pipeline_project(team, "content")["id"]
    if store.one("SELECT id FROM tasks WHERE project_id=? AND status IN ('assigned','revision','delivered')", (pid,)):
        return
    made = store.one("SELECT COUNT(*) n FROM tasks WHERE project_id=? AND created_at>=?", (pid, _today_start(team)))["n"]
    if made >= per_day:
        return
    n_all = store.one("SELECT COUNT(*) n FROM tasks WHERE project_id=?", (pid,))["n"]
    idea, channel = CONTENT_IDEAS[n_all % len(CONTENT_IDEAS)]
    store.insert("tasks", {"id": store.new_id("t"), "project_id": pid, "agent_id": mk["id"], "title": f"Kunlik post: {idea}",
                           "instructions": f"Kanal: {channel}. Mavzu: {idea}.\nBo'limimiz ishlarini ko'rsatib, mijoz so'rovini (DM) "
                                           "oshiradigan post tayyorlang: kuchli birinchi qator, foydali mazmun, CTA, 5–10 xeshteg, "
                                           "Higgsfield uchun rasm/video prompti. AI-tasvirligini matnda belgilang.",
                           "priority": "o'rta", "status": "assigned", "created_at": time.time(), "updated_at": time.time()})
    bus.event(team, mk["id"], "assign", f"{mk['name']} kunlik kontent ustida ishlashni boshladi: «{idea}»")


async def _run_content(team: str, proj: dict, task: dict) -> None:
    from .engine import run_worker
    ag = store.one("SELECT * FROM agents WHERE id=?", (task["agent_id"],))
    if resolve_mode() == "sim":
        await run_worker(team, proj, task)
        idea = task["title"].replace("Kunlik post: ", "")
        payload = {"channel": "youtube" if "Shorts" in idea else "instagram", "title": idea,
                   "caption": f"{idea} 🏡\n\nBizning jamoa loyihadan tortib smetagacha hammasini bir joyda qiladi.\n"
                              "Uyingiz loyihasi haqida bepul maslahat uchun DM yozing 📩\n(Tasvir AI yordamida yaratilgan)\n"
                              "#arxitektura #uyloyiha #interyer #toshkent #dizayn",
                   "media_prompt": "Photoreal modern Uzbek courtyard house at golden hour, warm brick and walnut wood, "
                                   "soft long shadows, 35mm lens, shallow depth of field, cinematic grade",
                   "expected": "Faraz: 2–6 ming qamrov, 3–10 ta DM"}
    else:
        captured: dict = {}

        async def handle(name: str, inp: dict) -> str:
            captured.update(inp)
            return "Post qabul qilindi va tekshiruvga yuborildi."
        bus.set_status(ag["id"], "working", f"Kontent: {task['title'][:40]}", "desk")
        prev = f"\n\nOldingi variant va izohlar:\n{task['deliverable']}\n{task['review'] or ''}" if task["deliverable"] else ""
        await run_agent(ag, f"{proj['brief']}\n\nVAZIFA: {task['title']}\n{task['instructions']}{prev}\n\n"
                            "Postni submit_post orqali topshiring.", POST_TOOLS, handle)
        payload = captured or {"channel": "instagram", "title": task["title"], "caption": "", "media_prompt": "", "expected": ""}
        store.update("tasks", task["id"], {"status": "delivered", "updated_at": time.time(),
                                           "deliverable": f"[{payload['channel']}] {payload['title']}\n\n{payload['caption']}\n\n"
                                                          f"Media prompt: {payload['media_prompt']}\nKutilgan natija: {payload['expected']}"})
        bus.event(team, ag["id"], "deliver", f"{ag['name']} post tayyorladi: «{payload['title']}»")
        bus.set_status(ag["id"], "idle", "Navbatdagi vazifani kutmoqda", "desk")
    store.update("tasks", task["id"], {"payload": json.dumps(payload, ensure_ascii=False)})


async def _review_and_route(team: str, proj: dict, kind: str) -> None:
    from .engine import by_role, review_one
    analyst = by_role(team, "analyst")
    for t in store.q("SELECT * FROM tasks WHERE project_id=? AND status='delivered'", (proj["id"],)):
        if analyst:
            bus.set_status(analyst["id"], "reviewing", f"Tekshirmoqda: {t['title'][:40]}", "desk")
            await review_one(team, proj, analyst, t)
            bus.set_status(analyst["id"], "idle", "Navbatdagi ishni kutmoqda", "desk")
        t = store.one("SELECT * FROM tasks WHERE id=?", (t["id"],))
        if analyst and (t["score"] or 0) < QUALITY_PASS_SCORE and t["revisions"] < MAX_REVISIONS:
            store.update("tasks", t["id"], {"status": "revision", "revisions": t["revisions"] + 1,
                                            "instructions": t["instructions"] + f"\n\n[ANALITIK]: {t['review']}"})
            continue
        store.update("tasks", t["id"], {"status": "accepted"})
        store.ex("UPDATE agents SET tasks_done=tasks_done+1 WHERE id=?", (t["agent_id"],))
        if kind == "content":
            p = json.loads(t["payload"] or "{}")
            create_approval(team, t["agent_id"], kind="publish", channel=p.get("channel", "instagram"),
                            title=p.get("title") or t["title"], content=p.get("caption") or t["deliverable"],
                            media_prompt=p.get("media_prompt", ""), cost="Rasm ~2 kredit · video ko'proq (Lola aniq narxni aytadi)",
                            expected=p.get("expected", "") + (f"\nAnalitik bahosi: {t['score']:.0f}/100" if t["score"] is not None else ""),
                            task_id=t["id"])
        else:
            ld = store.one("SELECT * FROM leads WHERE id=?", (t["lead_id"],)) if t["lead_id"] else None
            create_approval(team, t["agent_id"], kind="offer", channel=(ld or {}).get("channel", "boshqa"),
                            title=t["title"], content=t["deliverable"] or "", cost="0",
                            expected=f"Taxminiy shartnoma qiymati: {(ld or {}).get('value') or '—'} $"
                                     + (f" · Analitik bahosi: {t['score']:.0f}/100" if t["score"] is not None else ""),
                            task_id=t["id"], lead_id=t["lead_id"])


async def run_pipelines(team: str) -> None:
    """Har ish siklida: kontent va savdo liniyalarini bir qadam oldinga suradi."""
    from .engine import run_worker
    _maybe_create_content_task(team)
    for kind in ("content", "sales"):
        proj = pipeline_project(team, kind)
        todo = store.q("SELECT * FROM tasks WHERE project_id=? AND status IN ('assigned','revision') ORDER BY created_at", (proj["id"],))
        seen: set[str] = set()
        for t in todo:  # har bir xodim siklda bitta vazifa
            if t["agent_id"] in seen:
                continue
            seen.add(t["agent_id"])
            if kind == "content":
                await _run_content(team, proj, t)
            else:
                await run_worker(team, proj, t)
        await _review_and_route(team, proj, kind)
