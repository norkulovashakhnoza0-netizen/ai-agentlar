# AI Korxona — 1-versiya (Arxitektura bo'limi)

Sizning shaxsiy AI-kompaniyangiz: siz faqat **menejerga** buyruq berasiz, menejer ishni xodim-agentlarga
taqsimlaydi, **analitik** har bir natijani sifat va qurilish normalari (ShNQ/QMQ) bo'yicha tekshiradi,
jamoa siz belgilagan **kunlik rejimda** ish tugaguncha ishlaydi, hammasi esa **Pixar uslubidagi
animatsion ofisda** ko'rinib turadi (sport zali, oshxona, dam olish zonasi, PlayStation bilan).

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

## Tuzilma

```
backend/
  config.py     — sozlamalar (model, rejim, sifat chegarasi)
  store.py      — SQLite: agentlar, loyihalar, vazifalar, HR, jadval, jurnal
  roster.py     — Arxitektura bo'limi: rollar shablonlari, boshlang'ich jamoa, standart jadval
  llm.py        — Claude API: har bir agent uchun tool-use sikli
  engine.py     — Menejer → Xodimlar → Analitik → Menejer sikli, HR qarorlari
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
