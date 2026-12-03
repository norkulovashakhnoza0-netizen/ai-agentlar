# AI Korxona — Loyiha sxemasi, arxitektura va yo'l xaritasi

> Versiya: 1.0 (poydevor) · Birinchi bo'lim: **Arxitektura** · Sana: 2026-yil dekabr

---

## 1. G'oya bir jumlada

Siz — kompaniya egasisiz. Har bir yo'nalish (arxitektura, keyin marketing, moliya, shaxsiy hayot va h.k.)
alohida **bo'lim**. Har bir bo'limda **menejer-agent**, **analitik-agent** va **xodim-agentlar** bor.
Siz faqat menejer bilan gaplashasiz; menejer ishni taqsimlaydi, tekshiradi va sizga javob beradi.

## 2. Kompaniya tuzilmasi

```mermaid
flowchart TD
    EGA["👑 EGA (Siz)"]
    EGA -->|buyruq / savol / HR qaror / jadval| HQ["🏢 Bosh ofis (kelajakda: Bosh direktor-agent)"]
    HQ --> AR["📐 Arxitektura bo'limi — v1"]
    HQ -.-> MK["📣 Marketing — v3"]
    HQ -.-> FN["💰 Moliya — v3"]
    HQ -.-> HY["🏠 Shaxsiy hayot / kundalik — v4"]
    HQ -.-> IT["💻 IT / Dasturlash — v4"]

    AR --> M["Bekzod · Bosh arxitektor-menejer"]
    M --> A["Malika · Sifat va normalar analitigi"]
    M --> W1["Jasur · Konsept arxitektor"]
    M --> W2["Dilnoza · Interyer dizayner"]
    M --> W3["Sardor · Smeta mutaxassisi"]
    M --> W4["Aziza · Chizmachi (AR)"]
    M --> W5["Otabek · Konstruktor (KJ)"]
    M -.->|ega ruxsati bilan ishga oladi| W6["+ OV/VK/EL, landshaft, 3D vizualizator…"]
```

### Rollar va mas'uliyat

| Rol | Kim bilan gaplashadi | Asosiy vazifa | Huquqlari |
|---|---|---|---|
| **Ega** | Faqat menejer | Topshiriq, savol, HR qaror, kunlik rejim | Hamma narsa; HR — faqat ega tasdiqlaydi |
| **Menejer** | Ega, barcha xodimlar | Reja, vazifa taqsimlash, natijani qabul/rad etish, yakuniy hisobot | Vazifa berish, qaytarish, boshqasiga o'tkazish, HR **taklif** qilish |
| **Analitik** | Menejer | Har bir natijaga 0–100 baho, kamchiliklar, ShNQ/QMQ muvofiqligi | Baho qo'yish (xodim reytingiga ta'sir qiladi) |
| **Xodim** | Menejer | O'z mutaxassisligi bo'yicha natija tayyorlash | Faqat o'ziga berilgan vazifa |

## 3. Ish oqimi (bitta loyiha hayoti)

```mermaid
stateDiagram-v2
    [*] --> planning: Ega topshiriq beradi
    planning --> working: Menejer vazifalarni taqsimladi
    working --> review: Xodimlar natija topshirdi
    review --> managing: Analitik baho qo'ydi
    managing --> working: Qayta ishlash / yangi vazifa / yangi xodim
    managing --> done: Hammasi qabul qilindi → yakuniy hisobot
    done --> [*]
```

- Har bir **ish sikli**da loyiha bir bosqich oldinga siljiydi (standart: har 30 daqiqada).
- Holat **SQLite**da saqlanadi → server o'chib-yonsa ham loyiha davom etadi; ish 1 oy cho'zilsa ham jadval bo'yicha davom etaveradi.
- Bitta vazifa ko'pi bilan **3 marta** qaytariladi, keyin menejer uni boshqa xodimga o'tkazadi.
- Sifat chegarasi: **75/100**. Har bir baho xodim reytingini yangilaydi (`reyting = 0.7·eski + 0.3·yangi`).

### Mas'uliyat zanjiri
Ega xatoni **menejerdan** so'raydi. Shuning uchun menejer har bir natijani analitik xulosasi bilan birga
o'qib chiqmaguncha qabul qilmaydi, va yakuniy hisobotni faqat barcha vazifalar qabul qilingandan keyin topshira oladi
(bu dastur darajasida majburlangan, `submit_final_report`).

## 4. HR: ishga olish va bo'shatish

```mermaid
sequenceDiagram
    participant An as Analitik
    participant M as Menejer
    participant E as Ega
    participant S as Tizim
    An->>S: Past baho (<75) → ogohlantirish +1
    M->>S: 3+ ogohlantirish → propose_fire(sabab)
    S->>E: "HR so'rovlari" yorlig'ida kutadi
    E->>S: Tasdiqlash / Rad etish
    S->>S: Tasdiqlansa: xodim ofisdan chiqib ketadi, vazifalari menejerga qaytadi
    M->>S: propose_hire(rol, ixtisoslik, sabab)
    E->>S: Tasdiqlash → yangi agent eshikdan kirib, bo'sh stolga o'tiradi
```

Menejer **hech qachon** o'zi ishga olmaydi yoki bo'shatmaydi — faqat taklif qiladi.

### Egadan bevosita buyruq (xodim paneli)

Ofisdagi istalgan xodimni (sahnada yoki "Jamoa" ro'yxatida) bosganda **xodim paneli** ochiladi:

- **Buyruq berish** — vazifa menejerni chetlab to'g'ridan-to'g'ri xodimga boradi (`POST /api/agents/{id}/task`).
  Xodim navbatdagi siklda bajaradi, Malika (analitik) baho qo'yadi.
- **Ishini tekshirish** — xodimning barcha vazifalari: topshiriq, natija, analitik xulosasi, baho (`GET /api/agents/{id}`).
  Bevosita buyruqlar bo'yicha **qarorni ega qiladi**: "Qabul qilish" yoki izoh bilan "Qayta ishlashga"
  (`POST /api/tasks/{id}/decision`). Loyiha vazifalari bo'yicha qaror menejerda qoladi.
- Menejer panelida — yangi loyiha topshirish va loyihalar holati; Lola panelida — suhbat uchun tayyor buyruq matni.

## 5. Kunlik rejim

Ega har bir bo'lim uchun belgilaydi: ish kunlari, boshlanish/tugash, tushlik, sport vaqti, sikl oralig'i,
yoki "kecha-kunduz" rejimi.

| Vaqt | Agentlar qayerda |
|---|---|
| Ish vaqti, vazifa bor | O'z stolida ishlaydi / majlis xonasida |
| Ish vaqti, bo'sh | Stol, oshxona (qahva), dam olish zonasi, PlayStation, sport zali |
| Tushlik | Oshxonada (ish sikllari to'xtaydi) |
| Sport vaqti | Sport zalida |
| Ish vaqtidan tashqari | Uyga ketadi (ofisdan chiqish eshigi) |

## 6. Texnik arxitektura

```mermaid
flowchart LR
    UI["Brauzer: animatsion ofis + pult (SVG, JS)"] <-->|REST + WebSocket| API["FastAPI (main.py)"]
    API --> ENG["engine.py — bosqichlar mashinasi"]
    SCH["scheduler.py — kunlik rejim"] --> ENG
    ENG --> LLM["llm.py — agent tool-use sikli"]
    LLM -->|Messages API| CL["Claude (claude-opus-5-5)"]
    ENG --> DB[("SQLite: agents, projects, tasks, hr_requests, schedules, events")]
    ENG --> BUS["bus.py — real vaqt voqealari"] --> UI
```

**Nega o'z orkestratorimiz (Messages API + tool use)?** Har bir agentning holatini soniyama-soniya animatsiyaga
uzatish, HR jarayoni va kunlik rejim — bularning hammasi bizning nazoratimizda bo'lishi kerak. Keyingi bosqichda
uzoq, fayl bilan ishlaydigan vazifalar uchun Anthropic **Managed Agents** (Anthropic hostingidagi agent sikli va
konteyner) ga o'tish ko'zda tutilgan (v3).

**Agent asboblari (tools):**

| Agent | Asboblar |
|---|---|
| Menejer | `assign_task`, `accept_task`, `request_revision`, `reassign_task`, `propose_hire`, `propose_fire`, `submit_final_report` |
| Analitik | `submit_review(score, passed, issues, norms_check)` |
| Xodim | (v1: matnli natija; v2: fayl, chizma, smeta jadvali yaratish asboblari) |

**Xavfsizlik va ishonchlilik:** `strict: true` asbob sxemalari; xavfsizlik filtri rad etsa server tomonda
muqobil modelga o'tish (`fallbacks: "default"`); xatolar jurnalga yoziladi va sikl to'xtamaydi.

## 7. Yo'l xaritasi

| Bosqich | Muddat | Nima qo'shiladi | Natija |
|---|---|---|---|
| **v1 — Poydevor** ✅ | hozir | Arxitektura bo'limi (7 agent), menejer→xodim→analitik sikli, HR (ega ruxsati bilan), kunlik rejim, animatsion ofis, demo rejim | Ishlaydigan prototip |
| **v2 — Haqiqiy hujjatlar** | 3–5 hafta | Chizmalar SVG/DXF ko'rinishida, smeta Excel (.xlsx), PDF hisobot; fayl yuklash (yer uchastkasi, eskiz); ShNQ bazasi (RAG) analitik uchun; Telegram-bot orqali menejerga buyruq | Mijozga topshiriladigan paket |
| **v3 — Ko'p bo'limli korxona** | 2–3 oy | Bosh direktor-agent (bo'limlararo), Marketing va Moliya bo'limlari, Managed Agents ga o'tish, xarajat nazorati (har bo'lim byudjeti), ko'p qavatli ofis | 3+ bo'lim |
| **v4 — Shaxsiy hayot** | 3–4 oy | Kundalik/rejalar bo'limi, kalendar va pochta ulanishi, IT bo'limi | Hayotni yengillashtiruvchi yordamchilar |
| **v5 — Mahsulot** | 6+ oy | Ko'p foydalanuvchi, obuna, mobil ilova, 3D ofis (Three.js), agentlar "xotirasi" va o'sishi | Sotiladigan SaaS |

## 8. "1 000 000 $ loyiha" darajasi nima degani

Qiymatni kod hajmi emas, quyidagilar belgilaydi — arxitektura hammasini hisobga olgan holda qurildi:

1. **Kengaytiriluvchanlik** — yangi bo'lim = `roster.py` dagi kabi rol shablonlari + jadval. Dvigatel umumiy.
2. **Nazorat va javobgarlik** — har bir qaror, baho, HR harakati jurnalga yoziladi.
3. **Inson nazorati** — HR va yakuniy hisobot faqat ega orqali; litsenziyali tasdiqlash talabi.
4. **Uzoq muddatli ishonchlilik** — holat diskda, jadval bo'yicha davom etish.
5. **Tajriba (UX)** — jonli animatsion ofis: kim nima qilyapti, bir qarashda ko'rinadi.

Taxminiy xarajat (v1, jonli rejim): bitta o'rtacha loyiha ~15–40 ta model chaqiruvi; aniq narx topshiriq hajmiga
bog'liq — v3 da har bir bo'lim uchun oylik byudjet chegarasi qo'shiladi.

## 9. Cheklovlar (halol)

- v1 xodimlari **matnli** natija beradi (spetsifikatsiya, jadval, ASCII-sxema). Haqiqiy CAD/Revit fayllari — v2+.
- Analitik normalarni bilim asosida tekshiradi; aniq band raqamlari ShNQ bazasi (v2) ulanmaguncha "tekshirish kerak" deb belgilanadi.
- Qurilish loyihasi qonunan litsenziyali mutaxassis imzosini talab qiladi.
