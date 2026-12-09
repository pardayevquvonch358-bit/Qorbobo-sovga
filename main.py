import os, json, hmac, hashlib, sqlite3, secrets, urllib.parse, random
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE.parent / ".env")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DEV_MODE = os.getenv("DEV_MODE", "false").lower() == "true"
DB_PATH = Path(os.getenv("DATABASE_PATH", str(BASE.parent / "data/qorbobo.sqlite3")))
if not DB_PATH.is_absolute():
    DB_PATH = (BASE / DB_PATH).resolve()
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
UNLOCK_AT = os.getenv("LETTERS_UNLOCK_AT", "2027-01-01T00:00:00+05:00")
ADMIN_IDS = {int(x.strip()) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip()}

app = FastAPI(title="Qorbobo sovg'asi API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY, first_name TEXT, username TEXT, photo_url TEXT,
          tree_name TEXT DEFAULT 'Mening archam', points INTEGER DEFAULT 0,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS questions(
          id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL,
          options TEXT NOT NULL, answer INTEGER NOT NULL, active INTEGER DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS quiz_attempts(
          id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id INTEGER, friend_id INTEGER,
          score INTEGER, total INTEGER, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS letters(
          id INTEGER PRIMARY KEY AUTOINCREMENT, to_user INTEGER NOT NULL,
          from_user INTEGER, sender_alias TEXT, body TEXT NOT NULL,
          reveal_sender INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS referrals(
          id INTEGER PRIMARY KEY AUTOINCREMENT, inviter_id INTEGER, invited_id INTEGER UNIQUE,
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS santa_groups(
          id TEXT PRIMARY KEY, owner_id INTEGER, title TEXT, status TEXT DEFAULT 'open',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS santa_members(
          group_id TEXT, user_id INTEGER, wish TEXT DEFAULT '',
          recipient_id INTEGER, PRIMARY KEY(group_id,user_id)
        );
        """)
        count = c.execute("SELECT COUNT(*) n FROM questions").fetchone()["n"]
        if count == 0:
            seed = [
              ("Sevimli rangingiz qaysi?", ["Qizil","Ko'k","Yashil","Oq"], 2),
              ("Yangi yilda nimani ko'proq xohlaysiz?", ["Sayohat","Bilim","Sog'liq","Baxt"], 3),
              ("Qaysi bayramona ichimlikni tanlaysiz?", ["Choy","Kakao","Sharbat","Qahva"], 1),
              ("Qishning qaysi tomoni yoqadi?", ["Qor","Ta'til","Bayram","Issiq uy"], 0),
              ("Sovg'a sifatida nimani tanlaysiz?", ["Kitob","Texnika","Sayohat","Syurpriz"], 3)
            ]
            c.executemany("INSERT INTO questions(text,options,answer) VALUES(?,?,?)",
                          [(t,json.dumps(o,ensure_ascii=False),a) for t,o,a in seed])
init_db()

def validate_init_data(raw: Optional[str]):
    if DEV_MODE and not raw:
        return {"id": 100000001, "first_name": "Mehmon", "username": "demo"}
    if not BOT_TOKEN or not raw:
        raise HTTPException(401, "Telegram orqali oching: initData topilmadi.")
    data = dict(urllib.parse.parse_qsl(raw, keep_blank_values=True))
    received = data.pop("hash", None)
    if not received:
        raise HTTPException(401, "Telegram imzosi topilmadi.")
    check = "\n".join(f"{k}={v}" for k,v in sorted(data.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret_key, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received):
        raise HTTPException(403, "Telegram ma'lumotlari tasdiqlanmadi.")
    try:
        user = json.loads(data["user"])
        auth_date = int(data["auth_date"])
        if datetime.now(timezone.utc).timestamp() - auth_date > 86400:
            raise HTTPException(401, "Sessiya eskirgan. Mini Appni qayta oching.")
        return user
    except (KeyError, ValueError, json.JSONDecodeError):
        raise HTTPException(401, "Telegram foydalanuvchi ma'lumoti noto'g'ri.")

def current_user(x_telegram_init_data: Optional[str]):
    u = validate_init_data(x_telegram_init_data)
    uid = int(u["id"])
    with db() as c:
        c.execute("""INSERT INTO users(id,first_name,username,photo_url) VALUES(?,?,?,?)
          ON CONFLICT(id) DO UPDATE SET first_name=excluded.first_name,
          username=excluded.username,photo_url=excluded.photo_url""",
          (uid,u.get("first_name","Do'st"),u.get("username"),u.get("photo_url")))
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    return u, row

def auth(x_telegram_init_data: Optional[str] = Header(None)):
    return current_user(x_telegram_init_data)

class TreeUpdate(BaseModel):
    tree_name: str = Field(min_length=2, max_length=40)
class LetterIn(BaseModel):
    to_user: int
    body: str = Field(min_length=2, max_length=1000)
    anonymous: bool = True
class QuizIn(BaseModel):
    owner_id: int
    answers: dict[int,int]
class SantaGroupIn(BaseModel):
    title: str = Field(min_length=2, max_length=60)
class JoinIn(BaseModel):
    wish: str = Field(default="", max_length=300)


CHANNEL_USERNAME = "@Quvonch_mumin616"
CHANNEL_URL = "https://t.me/Quvonch_mumin616"

def telegram_member_status(user_id: int):
    if not BOT_TOKEN:
        raise HTTPException(503, "BOT_TOKEN sozlanmagan.")
    import urllib.request
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember"
    payload = urllib.parse.urlencode({"chat_id": CHANNEL_USERNAME, "user_id": user_id}).encode()
    req = urllib.request.Request(url, data=payload, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            result = json.loads(response.read().decode())
    except Exception:
        raise HTTPException(502, "Telegram bilan bog'lanib bo'lmadi.")
    if not result.get("ok"):
        raise HTTPException(502, "Kanal a'zoligini tekshirib bo'lmadi. Bot kanal administratori ekanini tekshiring.")
    member = result.get("result", {})
    status = member.get("status")
    subscribed = status in ("creator", "administrator", "member") or (
        status == "restricted" and member.get("is_member") is True
    )
    return {"subscribed": subscribed, "status": status, "channel": CHANNEL_URL}

@app.get("/api/subscription/status")
def subscription_status(x_telegram_init_data: Optional[str] = Header(None)):
    u, r = auth(x_telegram_init_data)
    return telegram_member_status(int(r["id"]))

@app.get("/api/health")
def health():
    return {"ok": True, "app": "Qorbobo sovg'asi"}

@app.get("/api/me")
def me(x_telegram_init_data: Optional[str] = Header(None)):
    u, r = auth(x_telegram_init_data)
    return {"id":r["id"],"first_name":r["first_name"],"username":r["username"],
            "photo_url":r["photo_url"],"tree_name":r["tree_name"],"points":r["points"],
            "letters_unlocked": datetime.now(timezone.utc) >= datetime.fromisoformat(UNLOCK_AT).astimezone(timezone.utc)}

@app.patch("/api/tree")
def update_tree(body: TreeUpdate, x_telegram_init_data: Optional[str] = Header(None)):
    u,r = auth(x_telegram_init_data)
    with db() as c: c.execute("UPDATE users SET tree_name=? WHERE id=?", (body.tree_name,r["id"]))
    return {"ok":True,"tree_name":body.tree_name}

@app.get("/api/questions")
def questions(x_telegram_init_data: Optional[str] = Header(None)):
    u,r = auth(x_telegram_init_data)
    with db() as c: rows=c.execute("SELECT id,text,options FROM questions WHERE active=1 ORDER BY RANDOM() LIMIT 10").fetchall()
    return {"questions":[{"id":x["id"],"text":x["text"],"options":json.loads(x["options"])} for x in rows]}

@app.post("/api/quiz/answers")
def quiz(body: QuizIn, x_telegram_init_data: Optional[str] = Header(None)):
    u,r=auth(x_telegram_init_data)
    with db() as c:
        qs=c.execute("SELECT id,answer FROM questions WHERE active=1").fetchall()
        score=sum(1 for q in qs if body.answers.get(q["id"])==q["answer"])
        total=len(body.answers)
        c.execute("INSERT INTO quiz_attempts(owner_id,friend_id,score,total) VALUES(?,?,?,?)",
                  (body.owner_id,r["id"],score,total))
    return {"score":score,"total":total,"percent":round(score/total*100) if total else 0}

@app.post("/api/letters")
def send_letter(body: LetterIn, x_telegram_init_data: Optional[str] = Header(None)):
    u,r=auth(x_telegram_init_data)
    with db() as c:
        target=c.execute("SELECT id FROM users WHERE id=?",(body.to_user,)).fetchone()
        if not target: raise HTTPException(404,"Qabul qiluvchi hali botga kirmagan.")
        c.execute("INSERT INTO letters(to_user,from_user,sender_alias,body,reveal_sender) VALUES(?,?,?,?,?)",
                  (body.to_user,None if body.anonymous else r["id"],
                   "Yashirin Qorbobo" if body.anonymous else r["first_name"],body.body,int(not body.anonymous)))
    return {"ok":True,"message":"Maktub yuborildi. Rahmat!"}

@app.get("/api/letters")
def letters(x_telegram_init_data: Optional[str] = Header(None)):
    u,r=auth(x_telegram_init_data)
    unlocked=datetime.now(timezone.utc)>=datetime.fromisoformat(UNLOCK_AT).astimezone(timezone.utc)
    with db() as c:
        rows=c.execute("SELECT id,sender_alias,body,created_at,reveal_sender FROM letters WHERE to_user=? ORDER BY id DESC",(r["id"],)).fetchall()
    return {"unlocked":unlocked,"unlock_at":UNLOCK_AT,
            "letters":[{"id":x["id"],"sender":x["sender_alias"] if (unlocked and x["reveal_sender"]) else ("Yashirin Qorbobo" if not x["reveal_sender"] else "Maxfiy"),
                        "body":x["body"] if unlocked else None,"created_at":x["created_at"],"locked":not unlocked} for x in rows]}

@app.post("/api/referrals/claim")
def referral(inviter_id: int, x_telegram_init_data: Optional[str] = Header(None)):
    u,r=auth(x_telegram_init_data)
    if inviter_id==r["id"]: return {"ok":False,"message":"O'zingizni taklif qila olmaysiz."}
    with db() as c:
        inviter=c.execute("SELECT id FROM users WHERE id=?",(inviter_id,)).fetchone()
        if not inviter: raise HTTPException(404,"Taklif qiluvchi topilmadi.")
        try:
            c.execute("INSERT INTO referrals(inviter_id,invited_id) VALUES(?,?)",(inviter_id,r["id"]))
            c.execute("UPDATE users SET points=points+10 WHERE id=?",(inviter_id,))
            return {"ok":True,"points_added":10}
        except sqlite3.IntegrityError: return {"ok":False,"message":"Taklif avval hisoblangan."}

@app.post("/api/santa/groups")
def create_group(body: SantaGroupIn, x_telegram_init_data: Optional[str] = Header(None)):
    u,r=auth(x_telegram_init_data); gid=secrets.token_urlsafe(7)
    with db() as c:
        c.execute("INSERT INTO santa_groups(id,owner_id,title) VALUES(?,?,?)",(gid,r["id"],body.title))
        c.execute("INSERT INTO santa_members(group_id,user_id) VALUES(?,?)",(gid,r["id"]))
    return {"id":gid,"title":body.title,"invite_code":gid}

@app.post("/api/santa/groups/{group_id}/join")
def join_group(group_id: str, body: JoinIn, x_telegram_init_data: Optional[str] = Header(None)):
    u,r=auth(x_telegram_init_data)
    with db() as c:
        g=c.execute("SELECT status FROM santa_groups WHERE id=?",(group_id,)).fetchone()
        if not g: raise HTTPException(404,"Guruh topilmadi.")
        if g["status"]!="open": raise HTTPException(400,"Guruh yopilgan.")
        c.execute("INSERT OR REPLACE INTO santa_members(group_id,user_id,wish) VALUES(?,?,?)",(group_id,r["id"],body.wish))
    return {"ok":True}

@app.post("/api/santa/groups/{group_id}/draw")
def draw_group(group_id: str, x_telegram_init_data: Optional[str] = Header(None)):
    u,r=auth(x_telegram_init_data)
    with db() as c:
        g=c.execute("SELECT * FROM santa_groups WHERE id=?",(group_id,)).fetchone()
        if not g: raise HTTPException(404,"Guruh topilmadi.")
        if g["owner_id"]!=r["id"] and r["id"] not in ADMIN_IDS: raise HTTPException(403,"Faqat guruh egasi juftlashtira oladi.")
        members=[x["user_id"] for x in c.execute("SELECT user_id FROM santa_members WHERE group_id=?",(group_id,)).fetchall()]
        if len(members)<3: raise HTTPException(400,"Kamida 3 ishtirokchi kerak.")
        recipients=members[:]
        for _ in range(100):
            random.shuffle(recipients)
            if all(a!=b for a,b in zip(members,recipients)): break
        else: raise HTTPException(500,"Juftlashtirish amalga oshmadi.")
        for giver,receiver in zip(members,recipients):
            c.execute("UPDATE santa_members SET recipient_id=? WHERE group_id=? AND user_id=?",(receiver,group_id,giver))
        c.execute("UPDATE santa_groups SET status='drawn' WHERE id=?",(group_id,))
    return {"ok":True,"message":"Juftliklar tayyor. Har bir ishtirokchiga shaxsiy natija ko'rsatiladi."}

@app.get("/api/santa/groups/{group_id}/my-match")
def my_match(group_id: str, x_telegram_init_data: Optional[str] = Header(None)):
    u,r=auth(x_telegram_init_data)
    with db() as c:
        row=c.execute("""SELECT u.first_name,u.username,m.wish FROM santa_members m
          JOIN users u ON u.id=m.recipient_id WHERE m.group_id=? AND m.user_id=?""",(group_id,r["id"])).fetchone()
    if not row: raise HTTPException(404,"Juftlik hali tayyor emas yoki siz guruhda emassiz.")
    return {"recipient":row["first_name"],"username":row["username"],"wish":row["wish"]}

# Serve the Mini App frontend from the same HTTPS origin as the API.
app.mount("/", StaticFiles(directory=str(BASE.parent / "web"), html=True), name="web")
