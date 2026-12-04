# AI Korxona — Loyiha sxemasi, arxitektura va yo'l xaritasi

> Versiya: 1.1 (poydevor + biznes qatlami) · Birinchi bo'lim: **Arxitektura** · Sana: 2026-yil dekabr

---

## 1. G'oya bir jumlada

Bu kontent chiqaradigan bot emas. Bu **raqamli kompaniya**: bir nechta avtonom AI jamoalari ishlaydi,
daromad keltiradi va maqsadi 1 000 000 $. Siz asoschi va bosh rahbarsiz. Har bir yo'nalish alohida **bo'lim**:
arxitektura, keyin marketing, moliya, shaxsiy hayot va h.k. Har bir bo'limda **menejer**, **analitik**, mutaxassislar,
**marketolog** va **sotuvchi** bor. Siz faqat menejer bilan gaplashasiz. Jamoa o'zi ishlaydi, lekin tashqi dunyoga
chiqadigan **har bir qarordan oldin sizdan so'raydi**.

## 2. Kompaniya tuzilmasi

```mermaid
flowchart TD
    EGA["👑 EGA — asoschi va bosh rahbar"]
    EGA -->|buyruq / savol / jadval| M
    EGA <-->|"🛎️ Qarorlar markazi: post, taklif, xarajat, HR"| QM["Qarorlar markazi"]
    EGA -.-> HQ["🏢 Bosh direktor-agent (v3)"]
    HQ -.-> MK["📣 Marketing bo'limi — v3"]
    HQ -.-> FN["💰 Moliya — v3"]
    HQ -.-> HY["🏠 Shaxsiy hayot — v4"]

    subgraph AR["📐 Arxitektura bo'limi — v1 (biznes birligi)"]
      M["Bekzod · Bosh arxitektor-menejer"]
      A["Malika · Sifat, normalar va kontent analitigi"]
      W1["Jasur · Konsept arxitektor"]
      W2["Dilnoza · Interyer dizayner"]
      W3["Sardor · Smeta"]
      W4["Aziza · Chizmachi (AR)"]
      W5["Otabek · Konstruktor (KJ)"]
      MK1["Nilufar · Marketolog (Instagram · YouTube)"]
      SL["Rustam · Sotuv menejeri"]
      M --> A & W1 & W2 & W3 & W4 & W5 & MK1 & SL
      M -.->|ega ruxsati bilan ishga oladi| NEW["+ kontent-meyker, 3D vizualizator, OV/VK/EL…"]
    end
    MK1 & SL & M -->|ruxsat so'rovi| QM
    LOLA["📸 Lola · Surat ustasi (Higgsfield)"] -.->|rasm/video| MK1
```

### Rollar va mas'uliyat

| Rol | Kim bilan gaplashadi | Asosiy vazifa | Huquqlari |
|---|---|---|---|
| **Ega** | Menejer + Qarorlar markazi | Topshiriq, savol, barcha tashqi qarorlar, HR, kunlik rejim | Hamma narsa |
| **Menejer** | Ega, barcha xodimlar | Reja, vazifa taqsimlash (mutaxassislik, reyting, yuklama bo'yicha), qattiq tekshirish, hisobot | Vazifa berish, qaytarish, o'tkazish; HR va tashqi harakatni faqat **taklif** qiladi |
| **Analitik** | Menejer | Har bir natijaga 0–100 baho: ShNQ/QMQ, faktlar, platforma qoidalari, narx asoslanganligi | Baho (xodim reytingiga ta'sir qiladi) |
| **Mutaxassislar** | Menejer | Loyiha ishlari: konsept, interyer, chizmalar, konstruktiv, smeta | O'z vazifasi |
| **Marketolog** | Menejer | Kundalik post/Reels/Shorts: matn, xeshteg, CTA, Higgsfield prompti | Faqat tayyorlaydi — joylash ega tasdig'idan keyin |
| **Sotuvchi** | Menejer | Har bir yangi mijozga tijoriy taklif, paketlar va narxlar | Faqat tayyorlaydi — yuborish ega tasdig'idan keyin |

## 3. Ish oqimi (loyiha hayoti)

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
- Holat **SQLite**da saqlanadi: server o'chib-yonsa ham loyiha davom etadi. Ish 1 oy cho'zilsa ham jadval bo'yicha davom etaveradi.
- Bitta vazifa ko'pi bilan **3 marta** qaytariladi, keyin menejer uni boshqa xodimga o'tkazadi.
- Sifat chegarasi: **75/100**. Har bir baho xodim reytingini yangilaydi (`reyting = 0.7·eski + 0.3·yangi`).

### Mas'uliyat zanjiri
Ega xatoni **menejerdan** so'raydi. Shuning uchun menejer har bir natijani analitik xulosasi bilan birga
o'qib chiqmaguncha qabul qilmaydi. Yakuniy hisobotni faqat barcha vazifalar qabul qilingandan keyin topshira oladi
(bu dastur darajasida majburlangan, `submit_final_report`).

## 4. Biznes qatlami: daromad mashinasi

Loyiha siklidan tashqari, bo'limda ikkita **avtonom liniya** har ish siklida o'zi ishlaydi (`backend/business.py`):

```mermaid
flowchart LR
    subgraph K["Kontent liniyasi (har kuni, o'zi)"]
      K1["Nilufar: post / Reels / Shorts<br/>matn + Higgsfield prompti"] --> K2["Malika: tekshiruv ≥75"]
    end
    subgraph S["Savdo liniyasi (har yangi mijozda)"]
      S1["Ega: DM yozgan mijozni qo'shadi"] --> S2["Rustam: tijoriy taklif"] --> S3["Malika: tekshiruv ≥75"]
    end
    K2 --> Q{"🛎️ Qarorlar markazi<br/>EGA"}
    S3 --> Q
    Q -->|tasdiq + media URL| P["publisher.py → Instagram / YouTube<br/>(kanal ulanmagan bo'lsa: qo'lda joylash)"]
    Q -->|tasdiq| O["Taklif mijozga → bosqich 'Taklif'"]
    Q -->|rad + izoh| R["Xodim izoh bo'yicha qayta tayyorlaydi"]
    O --> W["Mijoz 'Yutildi' → daromad avtomatik yoziladi"]
    W --> G["🎯 1 000 000 $ progress"]
    P --> L["DM → yangi mijozlar"] --> S1
```

### Qarorlar siyosati: "har bir qarordan avval mendan so'rasin"

| Harakat | Kim tayyorlaydi | Egasiz bajariladimi? |
|---|---|---|
| Ichki ish: reja, chizma, smeta, matn qoralamasi | Xodimlar | Ha (ichki, tashqariga chiqmaydi) |
| Instagram / YouTube'ga post joylash | Marketolog | **Yo'q** — `publish` so'rovi |
| Mijozga narx yoki taklif yuborish | Sotuvchi | **Yo'q** — `offer` so'rovi |
| Pul yoki kredit sarflash (reklama, Higgsfield) | Menejer | **Yo'q** — `spend` so'rovi; Lola har suratdan oldin narxni aytadi |
| Xodim olish / bo'shatish | Menejer | **Yo'q** — HR so'rovi |

Ega so'rovdagi matnni tahrirlab tasdiqlashi mumkin. Izoh bilan rad etilgan so'rov xodimga qaytadi va xodim shu izohga qarab qayta tayyorlaydi.
Menejer har siklda ega rad etgan so'rovlar izohlarini ko'radi va keyingi rejasini shunga moslaydi.

### Daromad manbalari (Arxitektura bo'limi)

Narxlar — **boshlang'ich faraz**. Ularni bozorga qarab ega belgilaydi.

| Manba | Mahsulot | Taxminiy chek |
|---|---|---|
| Mijoz loyihalari (asosiy) | Konsept / Standart (+AR chizmalar) / To'liq (+interyer, smeta) | 900 $ / 2 400 $ / 4 800 $ |
| Tayyor uy loyihalari katalogi | Raqamli mahsulot: reja + fasad + smeta | 49–149 $ |
| Onlayn konsultatsiya | 30–60 daqiqa | 30–80 $ |
| YouTube | Reklama daromadi, homiylar (kanal o'sgach) | o'zgaruvchan |

### 1 000 000 $ gacha bo'lgan yo'l: halol hisob

O'rtacha chek **3 500 $** bo'lsa, 1 000 000 $ uchun **~285 ta shartnoma** kerak. 36 oyda bu **oyiga ~8 ta**.
Voronka farazlari (har oy o'lchab boriladi va moslanadi):

| Bosqich | Faraz | Oyiga |
|---|---|---|
| Post / Reels / Shorts | kuniga 1–3 ta | 30–90 |
| Mijoz so'rovi (DM, izoh) | sifatli kontentdan | ~120 |
| Haqiqiy mijoz (lid) | ~65% | ~80 |
| Taklif yuborilgan | ~60% | ~48 |
| Shartnoma | ~17% (lid → shartnoma ≈10%) | **~8** |

Bu kafolat emas, rejalashtirish modeli. Haqiqiy raqamlar ilova ichidagi **Mijozlar** voronkasida va **Daromad maqsadi**
kartasida ko'rinadi. Katalog va konsultatsiyalar kerakli shartnomalar sonini kamaytiradi.

> Muhim: o'sish bilan **haqiqiy ishlab chiqarish quvvati** kerak bo'ladi. Loyihani imzolaydigan litsenziyali arxitektor,
> keyinroq qurilish hamkorlari kerak. AI jamoa sotish, kontent va loyihaning 70–80% tayyorgarligini oladi; yuridik javobgarlik insonda qoladi.

### Video seriallar studiyasi

Seriallar oddiy postlardan ko'ra ko'proq daromad keltiradi. Har qism ilgak (hook) bilan boshlanib, ochiq yakun bilan
tugaydi, shuning uchun tomoshabin keyingi qismni kutadi. Natijada obunachi, ko'rish vaqti va ishonch yig'iladi, ular esa
pulga aylanadi.

```mermaid
flowchart LR
    E1["Ega: serial g'oyasi, format, qismlar soni, model"] --> HR{"Ssenariynavis bormi?"}
    HR -->|yo'q| H["Menejer ishga olishni taklif qiladi → ega tasdiqlaydi"]
    HR -->|bor / vaqtincha marketolog| W["Ssenariy: ilgak + kadrlar (4–15 s, Higgsfield prompti, 🎙 ovoz) + ochiq yakun"]
    W --> A["Malika: tekshiruv ≥75"] --> Q{"🛎️ Ega: qism + kredit narxi"}
    Q -->|tasdiq| L["Lola: har kadr narxi → tasdiq → Higgsfield video"] --> V["Montaj + subtitr → media havolasi"] --> P["YouTube / Instagram"]
    Q -->|rad + izoh| W
    Q -->|qaror chiqdi| N["Keyingi qism yoziladi (jadval bo'yicha)"] --> W
```

- Keyingi qism **faqat** oldingisi bo'yicha qaror chiqqandan keyin yoziladi: kredit va kontent sizsiz to'planib qolmaydi.
- Kredit **ikki marta** nazoratdan o'tadi: ssenariyni tasdiqlaganingizda taxminiy narx ko'rsatiladi, Lola esa video yaratishdan oldin aniq narxni aytadi.
- Serialni istalgan payt to'xtatish yoki davom ettirish mumkin ("Seriallar" yorlig'i).

**Video narxi (Higgsfield, 2026-12-04 smetasi):** MAGI-2 1080p — **25 kredit / 10 s**, Seedance 2.5 720p — **70 kredit / 10 s**.
25 soniyalik qism ≈ 63 kredit (MAGI-2) yoki ≈ 175 kredit (Seedance). 862 kredit taxminan **13 qism**ga yetadi (MAGI-2).
Shuning uchun aralash usul tavsiya etiladi: ilgak va asosiy sahnalar AI-videoda, qolgani bepul materialdan
(renderlar, chizmalar, ekran yozuvi + ovoz).

**Video qanday daromad keltiradi (halol):**

| Manba | Shart / haqiqat |
|---|---|
| Mijoz so'rovlari | **Asosiy va eng tez manba.** Har qism oxirida CTA bor ("uyingiz loyihasi uchun DM"); lidlar savdo liniyasiga tushadi |
| YouTube reklama daromadi (YPP) | 1 000 obunachi va 12 oyda 4 000 soat ko'rish **yoki** 90 kunda 10 mln Shorts ko'rishi kerak. Dastur mamlakatingizda mavjudligini YouTube Studio → "Earn" bo'limida tekshiring |
| Homiylar (brend integratsiyasi) | Qurilish materiallari, mebel, santexnika brendlari. Odatda bir necha ming obunachidan keyin |
| Raqamli mahsulotlar | Serialdagi uyning tayyor loyihasi katalogda sotiladi (49–149 $) |
| Instagram | Reels uchun to'g'ridan-to'g'ri to'lov ko'p mamlakatlarda yo'q. Asosiy qiymati — mijozlar va homiylar |

## 5. HR: ishga olish va bo'shatish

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

## 6. Kunlik rejim

Ega har bir bo'lim uchun belgilaydi: ish kunlari, boshlanish/tugash, tushlik, sport vaqti, sikl oralig'i,
**kunlik post soni** (Nilufar), yoki "kecha-kunduz" rejimi.

| Vaqt | Agentlar qayerda |
|---|---|
| Ish vaqti, vazifa bor | O'z stolida ishlaydi / majlis xonasida |
| Ish vaqti, bo'sh | Stol, oshxona (qahva), dam olish zonasi, PlayStation, sport zali |
| Tushlik | Oshxonada (ish sikllari to'xtaydi) |
| Sport vaqti | Sport zalida |
| Ish vaqtidan tashqari | Uyga ketadi (ofisdan chiqish eshigi) |

## 7. Texnik arxitektura

```mermaid
flowchart LR
    UI["Brauzer: animatsion ofis + pult<br/>(Qarorlar, Mijozlar, Daromad)"] <-->|REST + WebSocket| API["FastAPI (main.py)"]
    API --> ENG["engine.py — loyiha bosqichlari"]
    API --> BIZ["business.py — kontent/savdo liniyalari,<br/>qarorlar, mijozlar, daromad"]
    SCH["scheduler.py — kunlik rejim"] --> ENG --> BIZ
    ENG & BIZ --> LLM["llm.py — agent tool-use sikli"]
    LLM -->|Messages API| CL["Claude (claude-opus-5-5)"]
    BIZ -->|faqat ega tasdig'idan keyin| PUB["publisher.py"] --> IG["Instagram Graph API"] & YT["YouTube Data API"]
    ENG & BIZ --> DB[("SQLite: agents, projects, tasks, approvals,<br/>leads, revenue, hr_requests, schedules, events")]
    ENG & BIZ --> BUS["bus.py — real vaqt voqealari"] --> UI
```

**Agent asboblari (tools):**

| Agent | Asboblar |
|---|---|
| Menejer | `assign_task`, `accept_task`, `request_revision`, `reassign_task`, `propose_hire`, `propose_fire`, `request_approval`, `submit_final_report` |
| Analitik | `submit_review(score, passed, issues, norms_check)` |
| Marketolog (kontent liniyasi) | `submit_post(channel, title, caption, media_prompt, expected)` |
| Ssenariynavis (seriallar) | `submit_episode(title, hook, shots[{seconds, prompt, voiceover}], cliffhanger, description)` |
| Xodimlar, sotuvchi | Matnli natija (v2: fayl, chizma, smeta jadvali asboblari) |

**API (biznes):** `GET /api/teams/{team}/business`, `POST /api/approvals/{id}`, `POST /api/teams/{team}/leads`,
`PATCH /api/leads/{id}`, `POST /api/teams/{team}/revenue`, `POST /api/teams/{team}/series`, `PATCH /api/series/{id}`.

**Xavfsizlik va ishonchlilik:** `strict: true` asbob sxemalari. Xavfsizlik filtri rad etsa, server tomonda
muqobil modelga o'tiladi (`fallbacks: "default"`). Xatolar jurnalga yoziladi va sikl to'xtamaydi.
Tashqi harakatlarning yagona yo'li — `decide_approval()`; agentlarda joylash yoki yuborish asbobi yo'q.

## 8. Sizdagi vositalar va ulanishlar

| Vosita | Nima uchun | Eslatma |
|---|---|---|
| **Claude Pro** | Lola (surat ustasi) va boshqa ko'nikmalar Claude suhbatida ishlaydi | Pro obunasi **API kalitini bermaydi**. Server jonli rejimda ishlashi uchun console.anthropic.com dan alohida API kalit (to'lov ishlatilgan hajmga qarab) kerak. Kalitsiz hamma narsa demo rejimda ishlaydi |
| **Higgsfield** | Post uchun rasm, serial qismlari uchun video | Claude suhbatidagi Lola orqali, narxni aytib, tasdiq bilan. Natija havolasi Qarorlar markazidagi "Media havolasi" maydoniga qo'yiladi |
| **Instagram** | Avtomatik joylash | Business/Creator akkaunt + Facebook sahifa + Meta ilova → `IG_USER_ID`, `IG_ACCESS_TOKEN` |
| **YouTube** | Shorts/video joylash | Google Cloud OAuth → `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN` (`YT_PRIVACY`, standart `public`). AI-kontent `containsSyntheticMedia` bilan belgilanadi |

Kanal ulanmagan bo'lsa, tasdiqlangan post "qo'lda joylashga tayyor" holatiga o'tadi va matnini bir tugma bilan nusxa olasiz.
`publisher.py` haqiqiy akkauntlarda hali sinalmagan: birinchi postni nazorat ostida qiling.

## 9. Yo'l xaritasi

| Bosqich | Muddat | Nima qo'shiladi | Natija |
|---|---|---|---|
| **v1 — Poydevor** ✅ | hozir | Arxitektura bo'limi (9 agent), menejer→xodim→analitik sikli, HR, kunlik rejim, animatsion ofis, xodim paneli, **Qarorlar markazi, kontent va savdo liniyalari, video seriallar studiyasi, mijozlar voronkasi, daromad maqsadi**, Instagram/YouTube joylash moduli | Ishlaydigan, daromadga yo'naltirilgan prototip |
| **v2 — Daromadni tezlashtirish** | 3–5 hafta | Kadrlarni avtomatik montaj, subtitr va ovoz (TTS); Instagram DM va izohlardan avtomatik lid; Telegram-bot: qarorlarni telefonda tasdiqlash; post statistikasi (qamrov, DM) → marketologga qayta aloqa; chizmalar SVG/DXF, smeta Excel, PDF taklif; ShNQ bazasi (RAG); tayyor loyihalar katalogi sahifasi va to'lov (Click/Payme) | Birinchi barqaror oylik daromad |
| **v3 — Ko'p bo'limli korxona** | 2–3 oy | Bosh direktor-agent; alohida Marketing va Moliya bo'limlari (hisob-faktura, to'lovlar, byudjet nazorati); Managed Agents'ga o'tish; ko'p qavatli ofis | 3+ bo'lim |
| **v4 — Shaxsiy hayot** | 3–4 oy | Kundalik/rejalar bo'limi, kalendar va pochta ulanishi, IT bo'limi | Hayotni yengillashtiruvchi yordamchilar |
| **v5 — Mahsulot** | 6+ oy | Ko'p foydalanuvchi, obuna, mobil ilova, 3D ofis, agentlar xotirasi va o'sishi | Sotiladigan SaaS — o'zi alohida daromad manbai |

## 10. "1 000 000 $ loyiha" darajasi nima degani

Qiymatni kod hajmi emas, quyidagilar belgilaydi:

1. **Daromad mexanizmi** — kontent → mijoz → taklif → shartnoma → daromad zanjiri tizimga qurilgan va o'lchanadi.
2. **Inson nazorati** — har bir tashqi qaror egadan o'tadi; agentda "o'zi e'lon qilish" imkoniyati yo'q.
3. **Kengaytiriluvchanlik** — yangi bo'lim = `roster.py` dagi rol shablonlari + jadval. Dvigatel va biznes qatlami umumiy.
4. **Nazorat va javobgarlik** — har bir qaror, baho, HR va daromad jurnalga yoziladi.
5. **Uzoq muddatli ishonchlilik** — holat diskda, jadval bo'yicha davom etish.
6. **Tajriba (UX)** — jonli animatsion ofis: kim nima qilyapti, bir qarashda ko'rinadi.

## 11. Cheklovlar (halol)

- v1 xodimlari **matnli** natija beradi. Haqiqiy CAD/Revit fayllari v2+ da.
- Analitik normalarni bilim asosida tekshiradi. ShNQ bazasi (v2) ulanmaguncha aniq band raqamlari "tekshirish kerak" deb belgilanadi.
- Qurilish loyihasi qonunan litsenziyali mutaxassis imzosini talab qiladi.
- Daromad prognozi — faraz. Haqiqiy natija bozor, narx, kontent sifati va sizning sotuvdagi ishtirokingizga bog'liq.
- Server Higgsfield'ga to'g'ridan-to'g'ri ulanmaydi (v1). Media Lola orqali yaratiladi va havolasi qo'lda qo'yiladi.
- Kadrlarni bitta videoga ulash (montaj) va subtitr v1 da qo'lda qilinadi (CapCut va h.k.). v2 da avtomatlashtiriladi.
