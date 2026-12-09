# Qorbobo sovg'asi — Telegram Mini App

O'zbek tilidagi Telegram Mini App uchun boshlang'ich to'liq-stack loyiha.

## Tarkib
- `web/` — mobilga mos Mini App interfeysi (HTML/CSS/JS)
- `app/main.py` — FastAPI backend, Telegram `initData` tekshiruvi, SQLite
- `app/requirements.txt` — Python bog'liqliklari
- `.env.example` — sozlamalar namunasi

## Ishga tushirish (mahalliy sinov)
1. Python 3.11+ o'rnating.
2. `app` papkasida:
   ```bash
   pip install -r requirements.txt
   cp ../.env.example .env
   ```
3. `.env` ichida `BOT_TOKEN` ni BotFather tokeniga almashtiring.
4. `uvicorn main:app --host 0.0.0.0 --port 8000` buyrug'ini bajaring.
5. `web/` papkasini HTTPS domen orqali joylashtiring. Telegram Mini App haqiqiy ishlashi uchun HTTPS talab etiladi.
6. BotFather → `/mybots` → bot → **Bot Settings → Menu Button** orqali Mini App URL manzilini ulang.

## Muhim
- Bot tokenini hech qachon frontendga yozmang yoki ommaga yubormang.
- Telegram `initData` serverda tekshiriladi. Mahalliy brauzer sinovida `DEV_MODE=true` ishlatish mumkin; ommaviy serverda uni `false` qiling.
- Hozirgi versiyada SQLite ishlatiladi. Katta auditoriya uchun PostgreSQL va Redis/Celery yoki APScheduler worker tavsiya qilinadi.
- Xatlar server vaqti bo'yicha `LETTERS_UNLOCK_AT` sozlamasida ochiladi. Standart: `2027-01-01T00:00:00+05:00`.
- Sovg'a/bonuslar hozircha virtual; real pul to'lovi yoki sovrin va'dasi kiritilmagan.

## API
- `GET /api/me` — profil va shaxsiy archa
- `PATCH /api/tree` — archa nomi
- `GET /api/questions` — savollar
- `POST /api/quiz/answers` — do'st testi
- `POST /api/letters` — maktub yuborish
- `GET /api/letters` — ochilgan/yopiq maktublar holati
- `POST /api/referrals/claim` — taklif havolasi
- `POST /api/santa/groups` — Secret Santa guruhi yaratish
- `POST /api/santa/groups/{id}/join` — guruhga qo'shilish
- `POST /api/santa/groups/{id}/draw` — admin/yaratuvchi juftlashtiradi
- `GET /api/health` — server holati

Bu starter loyiha. Ishga tushirishdan oldin bot tokeni, HTTPS domen, admin Telegram ID va maxfiy kalitlarni sozlang.
