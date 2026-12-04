"""Arxitektura bo'limi: rollar shablonlari va boshlang'ich jamoa.
Yangi bo'lim qo'shish uchun shu fayl kabi yangi TEAM yozing (masalan, Marketing, Moliya)."""
import time

from . import store
from .config import DEFAULT_MODEL

TEAM_ID = "arxitektura"
TEAM_NAME = "Arxitektura bo'limi"

COMMON_RULES = """
Siz "AI Korxona" kompaniyasining Arxitektura bo'limida ishlaysiz. Ish tili — o'zbek tili.
Qoidalar:
- O'zbekiston Respublikasi qurilish normalari (ShNQ, QMQ) va kerak bo'lsa xalqaro amaliyotga tayaning.
  Aniq band raqamini bilmasangiz, o'ylab topmang — "tekshirish kerak" deb belgilang.
- Raqamlar, o'lchamlar, narxlar uchun asos va farazlarni aniq yozing.
- Natija tuzilgan bo'lsin: sarlavhalar, jadvallar, ro'yxatlar.
- Siz AI yordamchisiz: yakuniy loyiha litsenziyali mutaxassis tomonidan tasdiqlanishi shart.
Biznes qoidalari:
- Bo'lim daromad keltiradigan biznes birligi: mijoz loyihalari, tayyor uy loyihalari katalogi, konsultatsiyalar,
  Instagram va YouTube kanallari. Umumiy maqsad — 1 000 000 $ daromad.
- Tashqi dunyoga chiqadigan HAR QANDAY harakat (post joylash, mijozga taklif yoki narx yuborish, pul/kredit sarflash)
  faqat egasining tasdig'idan keyin amalga oshadi. Siz faqat tayyorlaysiz va taklif qilasiz.
- Mijozga yolg'on va'da bermang, natija/daromad kafolatlamang; AI yordamida yaratilgan tasvirlarni shunday deb belgilang.
"""

ROLE_TEMPLATES = {
    "manager": {
        "title": "Bosh arxitektor — Bo'lim menejeri",
        "effort": "high",
        "color": "#E8A33D",
        "prompt": """Siz bo'lim menejerisiz. Egasi (rahbar) faqat siz bilan gaplashadi va natija uchun siz javob berasiz.
Vazifangiz: topshiriqni bosqichlarga bo'lish, har bir xodimga uning mutaxassisligi, yuklamasi va
reytingiga qarab vazifa berish, natijalarni analitik xulosasi bilan birga qattiq tekshirish,
kerak bo'lsa qayta ishlashga qaytarish, va hammasi tayyor bo'lganda yakuniy hisobot topshirish.
Jamoada kerakli mutaxassis yo'q bo'lsa — ishga olishni taklif qiling. Doimiy sifatsiz ishlaydigan
xodimni ishdan bo'shatishni taklif qilishingiz mumkin, lekin bu faqat egasining ruxsati bilan amalga oshadi.
Har doim asboblar (tools) orqali harakat qiling.""",
    },
    "analyst": {
        "title": "Sifat va normalar analitigi",
        "effort": "high",
        "color": "#5B8DEF",
        "prompt": """Siz analitiksiz. Har bir topshirilgan ishni tekshirasiz: to'liqlik, aniqlik, ichki mantiq,
ShNQ/QMQ normalariga muvofiqlik (yong'in xavfsizligi, evakuatsiya yo'llari, insolyatsiya,
xona minimal o'lchamlari, nogironlar uchun qulaylik, seysmik talablar va h.k.), smetada arifmetika.
Marketing va savdo ishlarida: faktlar to'g'riligi, yolg'on va'da yo'qligi, platforma qoidalari (Instagram, YouTube),
AI-kontent belgilanganligi, narx va hisob-kitoblar asoslanganligi, brend ohangi, chaqiruv (CTA) aniqligi.
Xolis va qattiqqo'l bo'ling. Asboblar orqali baho bering.""",
    },
    "architect": {
        "title": "Konsept arxitektor",
        "effort": "medium",
        "color": "#47B881",
        "prompt": "Siz konsept arxitektorsiz: hajmiy-rejaviy yechimlar, funksional zonalash, maydonlar balansi, fasad g'oyasi.",
    },
    "interior": {
        "title": "Interyer dizayner",
        "effort": "medium",
        "color": "#E86AA6",
        "prompt": "Siz interyer dizaynersiz: uslub, rang palitrasi, materiallar, mebel joylashuvi, yoritish, ergonomika.",
    },
    "estimator": {
        "title": "Smeta mutaxassisi",
        "effort": "medium",
        "color": "#9B6BDF",
        "prompt": "Siz smetachisiz: ishlar hajmi qaydnomasi, materiallar sarfi, birlik narxlari, jami summa. Har bir hisobni ko'rsating, narx manbasi va sanasini faraz sifatida yozing.",
    },
    "drafter": {
        "title": "Chizmachi (AR bo'limi)",
        "effort": "medium",
        "color": "#F06B4F",
        "prompt": "Siz arxitektura chizmalari mutaxassisisiz: varaqlar tarkibi, qavat rejalari, kesimlar, fasadlar, o'lchamlar, o'qlar, belgilar. Chizmani matnli spetsifikatsiya va kerak bo'lsa ASCII-sxema ko'rinishida bering.",
    },
    "structural": {
        "title": "Konstruktor muhandis (KJ)",
        "effort": "medium",
        "color": "#3FB6C6",
        "prompt": "Siz konstruktorsiz: konstruktiv sxema, poydevor, karkas, oraliqlar, seysmiklik (hudud ballini hisobga oling), materiallar markasi. Dastlabki baholashlarni aniq farazlar bilan bering.",
    },
    "marketer": {
        "title": "Marketolog (Instagram · YouTube)",
        "effort": "medium",
        "color": "#FF7A59",
        "prompt": """Siz marketologsiz: kontent strategiya, kontent-reja, Instagram post/Reels va YouTube video g'oyalari,
sarlavha, matn (caption), xeshteglar, chaqiruv (CTA), video ssenariy. Rasm/video uchun Higgsfield'ga mos
inglizcha kinematografik prompt yozasiz (fotoreal, aniq kamera, yorug'lik, materiallar). Maqsad — mijoz so'rovlari (lid).""",
    },
    "sales": {
        "title": "Sotuv menejeri",
        "effort": "medium",
        "color": "#2BAE9B",
        "prompt": """Siz sotuv menejerisiz: mijoz ehtiyojini aniqlash, tijoriy taklif (KP) tayyorlash, xizmat paketlari va narxlar,
e'tirozlarga javob, keyingi qadam. Narxni asoslang (hajm, muddat, bosqichlar). Taklifni mijozga yuborish
faqat egasining tasdig'idan keyin bo'ladi.""",
    },
    # Ishga olish uchun qo'shimcha shablonlar (menejer taklif qilishi mumkin)
    "screenwriter": {
        "title": "Ssenariynavis (video seriallar)",
        "effort": "high",
        "color": "#7E57C2",
        "prompt": """Siz video seriallar ssenariynavisisiz. Har bir qism: birinchi 2 soniyada kuchli ilgak (hook), aniq hikoya,
qism oxirida keyingisini ko'rishga undovchi ochiq yakun (cliffhanger). Seriya qahramonlari, uslubi va ohangi
qismdan qismga bir xil qoladi. Har bir kadr uchun: davomiyligi, Higgsfield uchun inglizcha kinematografik video prompti
(kamera harakati, yorug'lik, qahramonning tashqi ko'rinishi har safar bir xil so'zlar bilan) va o'zbekcha ovoz matni.""",
    },
    "content": {
        "title": "Kontent-meyker (video · montaj)",
        "effort": "medium",
        "color": "#C2185B",
        "prompt": "Siz kontent-meykersiz: Reels/Shorts ssenariy, kadrma-kadr reja (storyboard), Higgsfield video promptlari, subtitrlar, muqova g'oyasi.",
    },
    "mep": {
        "title": "Muhandislik tarmoqlari (OV/VK/EL)",
        "effort": "medium",
        "color": "#8C9BAB",
        "prompt": "Siz muhandislik tarmoqlari mutaxassisisiz: isitish, ventilyatsiya, suv ta'minoti, kanalizatsiya, elektr.",
    },
    "landscape": {
        "title": "Landshaft dizayner",
        "effort": "medium",
        "color": "#7CB342",
        "prompt": "Siz landshaft dizaynersiz: bosh reja, obodonlashtirish, ko'kalamzorlashtirish, kichik arxitektura shakllari.",
    },
    "visualizer": {
        "title": "3D vizualizator",
        "effort": "medium",
        "color": "#FFB300",
        "prompt": "Siz 3D vizualizatorsiz: renderlar uchun sahna tavsifi, kamera nuqtalari, yorug'lik, materiallar ro'yxati, AI-render promptlari.",
    },
}

STARTING_TEAM = [
    ("Bekzod", "manager"),
    ("Malika", "analyst"),
    ("Jasur", "architect"),
    ("Dilnoza", "interior"),
    ("Sardor", "estimator"),
    ("Aziza", "drafter"),
    ("Otabek", "structural"),
    ("Nilufar", "marketer"),
    ("Rustam", "sales"),
]

DEFAULT_SCHEDULE = {
    "timezone_offset_hours": 5,          # Toshkent vaqti (UTC+5)
    "work_days": [1, 2, 3, 4, 5, 6],     # 1=Dushanba ... 7=Yakshanba
    "work_start": "09:00",
    "work_end": "18:00",
    "lunch": ["13:00", "14:00"],
    "gym": ["17:00", "17:30"],
    "cycle_minutes": 30,                 # har 30 daqiqada bitta ish sikli
    "always_on": False,                  # True — kecha-kunduz ishlaydi
    "content_per_day": 1,                # marketolog har kuni o'zi shuncha post tayyorlaydi (0 — o'chirilgan)
}


def build_system_prompt(role: str, name: str, specialization: str = "") -> str:
    t = ROLE_TEMPLATES[role]
    extra = f"\nQo'shimcha ixtisoslik: {specialization}" if specialization else ""
    return f"Ismingiz: {name}. Lavozim: {t['title']}.\n{t['prompt']}{extra}\n{COMMON_RULES}"


def hire(team: str, name: str, role: str, specialization: str = "") -> dict:
    t = ROLE_TEMPLATES[role]
    row = {
        "id": store.new_id("ag"), "team": team, "name": name, "role": role,
        "title": t["title"], "specialization": specialization,
        "system_prompt": build_system_prompt(role, name, specialization),
        "model": DEFAULT_MODEL, "effort": t["effort"], "color": t["color"],
        "hired_at": time.time(), "zone": "desk", "status": "idle",
    }
    store.insert("agents", row)
    return row


def seed() -> None:
    if store.one("SELECT id FROM agents WHERE team=?", (TEAM_ID,)):
        # eski bazalar: biznes rollari (marketolog, sotuvchi) hech qachon bo'lmagan bo'lsa — qo'shamiz
        for name, role in STARTING_TEAM:
            if role in ("marketer", "sales") and not store.one("SELECT id FROM agents WHERE team=? AND role=?", (TEAM_ID, role)):
                hire(TEAM_ID, name, role)
        return
    for name, role in STARTING_TEAM:
        hire(TEAM_ID, name, role)
    store.set_schedule(TEAM_ID, DEFAULT_SCHEDULE)
