"""AI Korxona — umumiy sozlamalar."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = Path(os.getenv("AIK_DB", DATA_DIR / "korxona.db"))
FRONTEND_DIR = ROOT / "frontend"

# Model: barcha agentlar uchun standart (har bir agentda alohida o'zgartirish mumkin)
DEFAULT_MODEL = os.getenv("AIK_MODEL", "claude-opus-5-5")

# Rejim: "live" — haqiqiy Claude API, "sim" — API kalitsiz demo, "auto" — avtomatik aniqlash
MODE = os.getenv("AIK_MODE", "auto")


def resolve_mode() -> str:
    if MODE in ("live", "sim"):
        return MODE
    if os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"):
        return "live"
    if (Path.home() / ".config" / "anthropic").exists():  # `ant auth login` profili
        return "live"
    return "sim"


# Sifat chegarasi: analitik bahosi shundan past bo'lsa — qayta ishlashga qaytariladi
QUALITY_PASS_SCORE = 75
# Ketma-ket shuncha marta past baho olgan xodim uchun menejer ishdan bo'shatishni taklif qila oladi
FIRE_WARNING_STRIKES = 3
# Bitta vazifa necha marta qayta ishlanishi mumkin
MAX_REVISIONS = 3

# Biznes maqsadi (AQSh dollari) — boshqaruv panelidagi progress shu songa nisbatan ko'rsatiladi
REVENUE_GOAL = float(os.getenv("AIK_REVENUE_GOAL", "1000000"))
