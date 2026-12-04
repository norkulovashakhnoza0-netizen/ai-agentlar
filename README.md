# AI Korxona — 1-versiya (Arxitektura bo'limi)

1 000 000 $ daromadni maqsad qilgan **raqamli kompaniya**. Siz asoschi va bosh rahbarsiz va faqat **menejerga** buyruq berasiz.
Menejer ishni xodim-agentlarga taqsimlaydi, **analitik** har bir natijani sifat, qurilish normalari (ShNQ/QMQ) va
platforma qoidalari bo'yicha tekshiradi. **Marketolog** har kuni Instagram/YouTube uchun kontent tayyorlaydi, **sotuvchi**
har bir yangi mijozga taklif yozadi. Tashqariga chiqadigan har bir harakat (post, taklif, xarajat, HR) avval
**Qarorlar markazi**da sizning tasdig'ingizni kutadi. Jamoa siz belgilagan **kunlik rejimda** ishlaydi, hammasi esa
**Pixar uslubidagi animatsion ofisda** ko'rinib turadi (sport zali, oshxona, dam olish zonasi, PlayStation bilan).

To'liq sxema va yo'l xaritasi: [`docs/ARXITEKTURA.md`](docs/ARXITEKTURA.md)

## Ishga tushirish

```bash
pip install -r requirements.txt
```

```bash
ant auth login   # yoki: export ANTHROPIC_API_KEY=...
```

```bash
uvicorn backend.main:app --port 8000
```

Brauzerda: http://localhost:8000

- Kalit/profil bo'lmasa — **demo rejim** ishlaydi (agentlar simulyatsiya, API pul sarflamaydi).
- Majburiy rejim: `AIK_MODE=sim` yoki `AIK_MODE=live`.
- Tez sinov uchun sikl oralig'i: `AIK_CYCLE_SECONDS=20`.
- Daromad maqsadi: `AIK_REVENUE_GOAL=1000000`.
- Claude Pro obunasi API kalitini bermaydi: jonli rejim uchun console.anthropic.com dan alohida kalit oling.

### Instagram va YouTube (ixtiyoriy)

Kalitlar bo'lmasa, tasdiqlangan post "qo'lda joylashga tayyor" bo'ladi va matnini nusxa olasiz.

| O'zgaruvchi | Qayerdan |
|---|---|
| `IG_USER_ID`, `IG_ACCESS_TOKEN` | Instagram Business/Creator + Facebook sahifa + Meta ilova (Graph API) |
| `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `YT_PRIVACY` | Google Cloud → YouTube Data API v3 OAuth |

Bu kalitlarni hech qachon repoga yozmang — faqat server muhitida saqlang.

## Tuzilma

```
backend/
  config.py     — sozlamalar (model, rejim, sifat chegarasi)
  store.py      — SQLite: agentlar, loyihalar, vazifalar, qarorlar, mijozlar, daromad, HR, jadval, jurnal
  roster.py     — Arxitektura bo'limi: rollar shablonlari, boshlang'ich jamoa, standart jadval
  llm.py        — Claude API: har bir agent uchun tool-use sikli
  engine.py     — Menejer → Xodimlar → Analitik → Menejer sikli, HR qarorlari
  business.py   — kontent va savdo liniyalari, Qarorlar markazi, mijozlar, daromad
  publisher.py  — Instagram/YouTube'ga joylash (faqat ega tasdig'idan keyin)
  scheduler.py  — kunlik rejim, ish sikllari, "ofis hayoti" (tushlik, sport, dam olish)
  bus.py        — real vaqt voqealari (WebSocket)
  main.py       — REST API + WebSocket + frontend
frontend/
  office.html   — animatsion ofis + egasining boshqaruv pulti
```

## Muhim

AI agentlar loyiha hujjatlarini tayyorlashni tezlashtiradi, lekin qurilish loyihasi qonunan
**litsenziyali arxitektor/muhandis tomonidan tekshirilib, imzolanishi** shart. Analitik agent
normalarga muvofiqlikni tekshiradi, ammo rasmiy ekspertizaning o'rnini bosmaydi.
