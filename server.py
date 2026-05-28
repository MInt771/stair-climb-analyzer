"""
Stair Climb Analyzer — Flask backend
M5StickC Plus workout data import, analysis, and AI coaching platform.
"""

import sqlite3, os, re, json, time as _time, logging, sys
from datetime import datetime, timedelta, timezone
from functools import wraps
from flask import Flask, request, jsonify, render_template, g, send_from_directory, Response

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.log"), encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)
logging.getLogger("langchain").setLevel(logging.DEBUG)
logging.getLogger("langchain_core").setLevel(logging.DEBUG)

# LangChain imports for AI Coach
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

app = Flask(__name__)
DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "climb_data.db")

# ============================================================
# JWT Auth
# ============================================================
import jwt as pyjwt
import bcrypt

JWT_SECRET = os.environ.get("JWT_SECRET", "climb-analyzer-secret-change-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 72

def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))

def create_token(user_id: int, role: str) -> str:
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS),
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def jwt_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
        if not token:
            return jsonify({"error": "请先登录"}), 401
        try:
            payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
            g.current_user_id = int(payload["sub"])
            g.current_user_role = payload.get("role", "user")
        except pyjwt.ExpiredSignatureError:
            return jsonify({"error": "登录已过期，请重新登录"}), 401
        except pyjwt.InvalidTokenError:
            return jsonify({"error": "无效的登录凭证"}), 401
        return f(*args, **kwargs)
    return decorated

def jwt_optional(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        g.current_user_id = 1
        g.current_user_role = "user"
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            try:
                payload = pyjwt.decode(auth_header[7:], JWT_SECRET, algorithms=[JWT_ALGORITHM])
                g.current_user_id = int(payload["sub"])
                g.current_user_role = payload.get("role", "user")
            except Exception:
                pass
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if g.get("current_user_role") != "admin":
            return jsonify({"error": "需要管理员权限"}), 403
        return f(*args, **kwargs)
    return decorated

# ============================================================
# Database
# ============================================================
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA journal_mode=WAL")
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db

@app.teardown_appcontext
def close_db(_e=None):
    db = g.pop("db", None)
    if db: db.close()

def init_db():
    db = sqlite3.connect(DB)
    db.execute("PRAGMA foreign_keys=ON")

    db.executescript("""
        CREATE TABLE IF NOT EXISTS user_profile (
            id INTEGER PRIMARY KEY CHECK (id=1),
            height_cm REAL DEFAULT 170,
            weight_kg REAL DEFAULT 65,
            age INTEGER DEFAULT 25,
            gender TEXT DEFAULT 'male',
            floor_height_m REAL DEFAULT 4.0,
            updated_at TEXT
        );
        INSERT OR IGNORE INTO user_profile (id, updated_at) VALUES (1, datetime('now'));

        CREATE TABLE IF NOT EXISTS workouts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            total_laps INTEGER DEFAULT 0,
            total_floors INTEGER DEFAULT 0,
            total_time_s REAL DEFAULT 0,
            total_kcal REAL DEFAULT 0,
            notes TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS laps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            workout_id INTEGER NOT NULL,
            lap_number INTEGER,
            p0_hpa REAL,
            end_hpa REAL,
            max_alt_m REAL,
            floors INTEGER,
            time_s REAL,
            FOREIGN KEY (workout_id) REFERENCES workouts(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS llm_config (
            id INTEGER PRIMARY KEY CHECK (id=1),
            provider TEXT DEFAULT 'anthropic',
            api_key TEXT DEFAULT '',
            model TEXT DEFAULT 'claude-sonnet-4-6',
            base_url TEXT DEFAULT 'https://api.anthropic.com'
        );
        INSERT OR IGNORE INTO llm_config (id) VALUES (1);

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'user' CHECK(role IN ('admin','user')),
            is_active INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS prompt_templates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            ptype TEXT DEFAULT 'workout' CHECK(ptype IN ('workout','diet','general','custom')),
            provider TEXT DEFAULT 'any',
            system_prompt TEXT DEFAULT '',
            user_prompt_template TEXT DEFAULT '',
            no_system_fallback TEXT DEFAULT '',
            sort_order INTEGER DEFAULT 0,
            is_active INTEGER DEFAULT 1,
            is_builtin INTEGER DEFAULT 0,
            created_by INTEGER,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (created_by) REFERENCES users(id)
        );
    """)

    # Seed default admin user
    admin_exists = db.execute("SELECT id FROM users WHERE username='admin'").fetchone()
    if not admin_exists:
        db.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?,?,?,?)",
            ("admin", "admin@local", hash_password("admin123"), "admin")
        )
        logger.info("Created default admin user: admin / admin123")

    # Seed built-in prompt templates if none exist
    prompt_count = db.execute("SELECT COUNT(*) as c FROM prompt_templates").fetchone()[0]
    if prompt_count == 0:
        builtins = [
            ("训练教练 (通用)", "workout", "any",
             """You are a professional fitness coach specializing in stair climbing exercise.
Analyze the user's workout data and provide personalized training advice.
Structure your response in 3 parts:
1) **Performance Analysis**: Brief assessment of recent data trends
2) **Tomorrow's Plan**: A specific, actionable training target
3) **Form Tip**: One technique or safety tip

User Profile: {profile}
All-Time Stats: {total_stats}
Recent Workouts: {recent}

Keep it under 300 words. Always reply in Chinese. Be encouraging but honest.""",
             "{question}",
             """你是一位专业的爬楼运动教练。根据以下用户数据提供个性化训练建议。

分3部分回复：
1) **表现分析**：简短评估近期数据趋势
2) **明日计划**：一个具体、可执行的训练目标
3) **技巧提示**：一个改善爬楼姿势或安全的技巧

用户资料：{profile}
总体统计：{total_stats}
最近训练：{recent}

限300字以内。请用中文回复。保持鼓励但诚实的风格。

---
{question}"""),
            ("饮食营养师 (通用)", "diet", "any",
             """You are a certified sports nutritionist.
Based on the user's stair climbing exercise data, provide dietary advice.
Structure your response in 3 parts:
1) **Post-Workout Nutrition**: What to eat within 2 hours after climbing
2) **Daily Meal Plan**: Suggested macro balance for the day
3) **Supplements**: Evidence-based supplement recommendations

User Profile: {profile}
Calories Burned: {total_stats}

Keep it under 300 words. Always reply in Chinese. Focus on practical, affordable food options.""",
             "{question}",
             """你是一位注册运动营养师。根据用户的爬楼运动数据提供饮食建议。

分3部分回复：
1) **运动后营养**：爬楼后2小时内应该吃什么
2) **每日饮食计划**：建议的每日宏量营养素配比
3) **补剂建议**：如果有必要，推荐循证补充剂

用户资料：{profile}
消耗热量：{total_stats}

限300字以内。请用中文回复。推荐实用、经济的食物选择。

---
{question}"""),
            ("健康顾问 (通用)", "general", "any",
             """You are a holistic health & wellness coach.
Combine the user's stair climbing data with overall lifestyle advice.
Structure your response in 3 parts:
1) **Progress Check**: Where they are vs. healthy benchmarks
2) **Weekly Blueprint**: A balanced exercise schedule for the next 7 days
3) **Key Habit**: One specific, measurable habit to focus on this week

User Profile: {profile}
All-Time Stats: {total_stats}
Recent Workouts: {recent}

Keep it under 300 words. Always reply in Chinese. Be warm and motivational.""",
             "{question}",
             """你是一位整体健康与生活方式教练。根据用户的爬楼数据提供综合建议。

分3部分回复：
1) **进度评估**：对比健康基准的当前状态
2) **周计划**：接下来7天的均衡运动安排
3) **关键习惯**：本周要培养的一个具体、可衡量的习惯

用户资料：{profile}
总体统计：{total_stats}
最近训练：{recent}

限300字以内。请用中文回复。温暖而鼓舞人心。

---
{question}"""),
        ]
        for i, (name, ptype, provider, sys_p, usr_p, no_sys) in enumerate(builtins):
            db.execute(
                "INSERT INTO prompt_templates (name, ptype, provider, system_prompt, user_prompt_template, no_system_fallback, sort_order, is_builtin, created_by) VALUES (?,?,?,?,?,?,?,1,1)",
                (name, ptype, provider, sys_p, usr_p, no_sys, i)
            )
        logger.info(f"Seeded {len(builtins)} built-in prompt templates")

    db.commit()
    db.close()

# ============================================================
# ESP32 Serial
# ============================================================
def find_esp32_port():
    try:
        import serial.tools.list_ports
        ports = list(serial.tools.list_ports.comports())
        for p in ports:
            desc = (p.description or "") + (p.manufacturer or "")
            if any(k in desc for k in ["CP210", "CH340", "Silicon Labs", "USB Serial", "UART", "ESP32"]):
                return [{"port": p.device, "desc": p.description or p.device}]
        return [{"port": p.device, "desc": p.description or p.device} for p in ports]
    except Exception:
        return []

def read_esp32_csv(port, timeout=15):
    import serial
    import time
    ser = serial.Serial(port, 115200, timeout=1)
    time.sleep(0.8)
    ser.reset_input_buffer()

    for _ in range(3):
        ser.write(b'\r\x03')
        time.sleep(0.3)
    time.sleep(0.5)
    ser.reset_input_buffer()

    ser.write(b"print('READY')\r\n")
    time.sleep(1)
    resp = ser.read(ser.in_waiting or 1)
    if b"READY" not in resp:
        ser.write(b'\r\x03\r\x03')
        time.sleep(0.5)
        ser.read(ser.in_waiting or 1)
        ser.write(b"print('READY')\r\n")
        time.sleep(1)
        resp = ser.read(ser.in_waiting or 1)
        if b"READY" not in resp:
            ser.close()
            raise RuntimeError("Cannot reach ESP32 REPL. Is the device running? Try pressing reset button on the device.")

    ser.write(b"f=open('workout_log.csv'); print(f.read()); f.close()\r\n")
    time.sleep(2)

    out = b""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if ser.in_waiting:
            out += ser.read(ser.in_waiting)
            if b">>>" in out:
                break
        else:
            time.sleep(0.15)
    ser.close()

    text = out.decode("utf-8", errors="replace")
    lines = text.split("\n")
    csv_lines = []
    in_csv = False
    for line in lines:
        if "print(f.read())" in line:
            in_csv = True
            continue
        if in_csv:
            s = line.strip()
            if s in (">>>", ">>> ", ""):
                break
            if s and not s.startswith(">>>"):
                csv_lines.append(s)
    return "\n".join(csv_lines)


def parse_csv(csv_text):
    rows = []
    for line in csv_text.strip().split("\n"):
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 5:
            continue
        try:
            lap = int(parts[0])
            rows.append({
                "lap": lap,
                "p0": float(parts[1]),
                "end_p": float(parts[2]),
                "max_alt": float(parts[3]),
                "floors": int(parts[4]),
                "time_s": float(parts[5]) if len(parts) >= 6 else 0,
            })
        except (ValueError, IndexError):
            continue
    return rows


def calc_calories(floors, floor_height_m, weight_kg, time_s):
    if time_s > 0:
        met_kcal = 8.0 * weight_kg * (time_s / 3600.0)
    else:
        met_kcal = 0
    floor_kcal = 0.012 * weight_kg * floors
    if time_s > 0:
        return round(met_kcal, 1)
    return round(floor_kcal, 1)

# ============================================================
# API: Ports
# ============================================================
@app.route("/api/ports")
@jwt_optional
def api_ports():
    return jsonify({"ports": find_esp32_port()})

# ============================================================
# API: Import from ESP32
# ============================================================
@app.route("/api/import", methods=["POST"])
@jwt_optional
def api_import():
    data = request.get_json() or {}
    port = data.get("port", "")
    if not port:
        ports = find_esp32_port()
        if not ports:
            return jsonify({"error": "No serial port found"}), 400
        port = ports[0]["port"]

    try:
        csv_text = read_esp32_csv(port)
    except Exception as e:
        return jsonify({"error": f"Serial error: {e}"}), 500

    laps = parse_csv(csv_text)
    if not laps:
        return jsonify({"error": "No valid data on device. Complete a workout first."}), 400

    return _save_workout(laps)

# ============================================================
# API: Import from file
# ============================================================
@app.route("/api/import-file", methods=["POST"])
@jwt_optional
def api_import_file():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400
    csv_text = request.files["file"].read().decode("utf-8", errors="replace")
    laps = parse_csv(csv_text)
    if not laps:
        return jsonify({"error": "No valid data in file"}), 400
    return _save_workout(laps)

def _save_workout(laps):
    db = get_db()
    user_id = g.get("current_user_id", 1)
    profile = db.execute("SELECT * FROM user_profile WHERE id=1").fetchone()
    weight = profile["weight_kg"] if profile else 65
    floor_h = profile["floor_height_m"] if profile else 4.0

    total_floors = sum(l["floors"] for l in laps)
    total_time = sum(l["time_s"] for l in laps)
    total_kcal = sum(calc_calories(l["floors"], floor_h, weight, l["time_s"]) for l in laps)

    today = datetime.now().strftime("%Y-%m-%d")
    cur = db.execute(
        "INSERT INTO workouts (date, total_laps, total_floors, total_time_s, total_kcal) VALUES (?,?,?,?,?)",
        (today, len(laps), total_floors, total_time, total_kcal)
    )
    wid = cur.lastrowid
    for l in laps:
        db.execute(
            "INSERT INTO laps (workout_id, lap_number, p0_hpa, end_hpa, max_alt_m, floors, time_s) VALUES (?,?,?,?,?,?,?)",
            (wid, l["lap"], l["p0"], l["end_p"], l["max_alt"], l["floors"], l["time_s"])
        )
    db.commit()
    return jsonify({
        "workout_id": wid, "date": today, "laps": len(laps),
        "total_floors": total_floors, "total_time_s": total_time, "total_kcal": total_kcal,
        "details": laps,
    })

# ============================================================
# API: Workouts
# ============================================================
@app.route("/api/workouts")
@jwt_optional
def api_workouts():
    db = get_db()
    period = request.args.get("period", "all")
    if period == "week":
        cutoff = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    elif period == "month":
        cutoff = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
    else:
        cutoff = "2000-01-01"
    rows = db.execute(
        "SELECT * FROM workouts WHERE date >= ? ORDER BY date DESC, id DESC", (cutoff,)
    ).fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/workouts/<int:wid>")
@jwt_optional
def api_workout_detail(wid):
    db = get_db()
    w = db.execute("SELECT * FROM workouts WHERE id=?", (wid,)).fetchone()
    if not w:
        return jsonify({"error": "Not found"}), 404
    laps = db.execute("SELECT * FROM laps WHERE workout_id=? ORDER BY lap_number", (wid,)).fetchall()
    return jsonify({"workout": dict(w), "laps": [dict(l) for l in laps]})

@app.route("/api/workouts/<int:wid>", methods=["DELETE"])
@jwt_optional
def api_workout_delete(wid):
    db = get_db()
    db.execute("DELETE FROM laps WHERE workout_id=?", (wid,))
    db.execute("DELETE FROM workouts WHERE id=?", (wid,))
    db.commit()
    return jsonify({"ok": True})

# ============================================================
# API: Profile
# ============================================================
@app.route("/api/profile", methods=["GET", "POST"])
@jwt_optional
def api_profile():
    db = get_db()
    if request.method == "POST":
        data = request.get_json()
        db.execute(
            "UPDATE user_profile SET height_cm=?, weight_kg=?, age=?, gender=?, floor_height_m=?, updated_at=datetime('now') WHERE id=1",
            (data.get("height_cm", 170), data.get("weight_kg", 65),
             data.get("age", 25), data.get("gender", "male"),
             data.get("floor_height_m", 4.0))
        )
        db.commit()
    row = db.execute("SELECT * FROM user_profile WHERE id=1").fetchone()
    return jsonify(dict(row))

# ============================================================
# API: Dashboard Stats
# ============================================================
@app.route("/api/dashboard")
@jwt_optional
def api_dashboard():
    db = get_db()
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%d")
    month_ago = (now - timedelta(days=30)).strftime("%Y-%m-%d")

    def agg(cutoff):
        r = db.execute(
            "SELECT COALESCE(SUM(total_floors),0) as floors, COALESCE(SUM(total_time_s),0) as time_s, COALESCE(SUM(total_kcal),0) as kcal, COUNT(*) as sessions FROM workouts WHERE date >= ?",
            (cutoff,)
        ).fetchone()
        return {"floors": r["floors"], "time_s": r["time_s"], "kcal": round(r["kcal"], 1), "sessions": r["sessions"]}

    daily = db.execute(
        "SELECT date, SUM(total_floors) as floors, SUM(total_kcal) as kcal, SUM(total_time_s) as time_s, COUNT(*) as sessions FROM workouts WHERE date >= ? GROUP BY date ORDER BY date",
        (month_ago,)
    ).fetchall()

    return jsonify({
        "today": agg(today), "week": agg(week_ago), "month": agg(month_ago),
        "daily": [dict(r) for r in daily],
    })

# ============================================================
# API: LLM Config
# ============================================================
@app.route("/api/llm/config", methods=["GET", "POST"])
@jwt_optional
def api_llm_config():
    db = get_db()
    if request.method == "POST":
        data = request.get_json()
        provider = (data.get("provider", "anthropic") or "").strip()
        api_key = (data.get("api_key", "") or "").strip()
        model = (data.get("model", "claude-sonnet-4-6") or "").strip()
        base_url = (data.get("base_url", "https://api.anthropic.com") or "").strip()
        logger.info(f"Save LLM config: provider={provider} model={model} key_prefix={api_key[:8]}... key_len={len(api_key)}")
        db.execute(
            "UPDATE llm_config SET provider=?, api_key=?, model=?, base_url=? WHERE id=1",
            (provider, api_key, model, base_url)
        )
        db.commit()
    row = db.execute("SELECT * FROM llm_config WHERE id=1").fetchone()
    return jsonify(dict(row))

# ============================================================
# API: LLM Test Connection
# ============================================================
@app.route("/api/llm/test", methods=["POST"])
@jwt_optional
def api_llm_test():
    data = request.get_json()
    provider = (data.get("provider", "") or "").strip()
    api_key = (data.get("api_key", "") or "").strip()
    model = (data.get("model", "") or "").strip()
    base_url = (data.get("base_url", "") or "").strip()

    if not api_key:
        return jsonify({"ok": False, "error": "请填写 API 密钥"}), 400
    if not provider:
        return jsonify({"ok": False, "error": "请选择服务商"}), 400

    preset = PROVIDER_PRESETS.get(provider, {})
    provider_type = preset.get("type", "openai")
    if not model:
        model = preset.get("model", "")
    if not base_url:
        base_url = preset.get("base_url", "")
    base_url = base_url.rstrip("/")
    temperature = preset.get("temperature", 0.7)

    test_messages = [{"role": "user", "content": "Reply with just the word OK."}]
    is_kimi_k2 = bool(re.match(r"kimi[- ]?k2", model, re.IGNORECASE))

    try:
        import urllib.request

        if provider_type == "anthropic":
            api_url = f"{base_url}/v1/messages"
            body = json.dumps({
                "model": model,
                "max_tokens": 10,
                "temperature": temperature,
                "messages": test_messages,
            }).encode("utf-8")
            headers = {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }
        else:
            api_url = f"{base_url}/chat/completions"
            if is_kimi_k2:
                body_dict = {"model": model, "max_tokens": 10, "temperature": 0.6,
                             "messages": test_messages, "thinking": {"type": "disabled"}}
            else:
                body_dict = {"model": model, "max_tokens": 10, "temperature": temperature,
                             "messages": test_messages}
            body = json.dumps(body_dict).encode("utf-8")
            headers = {
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            }

        logger.info(f"Test connection: provider={provider} model={model} key_prefix={api_key[:12]}... key_len={len(api_key)} base_url={base_url}")
        logger.info(f"  Request body: {body_dict if provider_type != 'anthropic' else 'see above'}")
        req = urllib.request.Request(api_url, body, headers)
        resp = urllib.request.urlopen(req, timeout=15)
        resp_body = json.loads(resp.read())

        if provider_type == "anthropic":
            text = resp_body.get("content", [{}])[0].get("text", "")
        else:
            msg = resp_body.get("choices", [{}])[0].get("message", {})
            text = msg.get("content", "")
            if not text:
                text = msg.get("reasoning_content", "")

        logger.info(f"Test response: {text[:100]}")
        return jsonify({"ok": True, "message": f"连接成功！模型返回: {text.strip()}"})
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode()
            err_msg = json.loads(err_body).get("error", {}).get("message", str(e))
        except Exception:
            err_msg = str(e)
        logger.error(f"Test connection HTTP {e.code}: {err_msg}")
        return jsonify({"ok": False, "error": f"HTTP {e.code}: {err_msg}"}), 400
    except Exception as e:
        logger.error(f"Test connection error: {e}", exc_info=True)
        return jsonify({"ok": False, "error": f"连接失败: {str(e)}"}), 500

# ============================================================
# LLM Provider Presets
# ============================================================
PROVIDER_PRESETS = {
    "anthropic": {
        "name": "Anthropic (Claude)",
        "base_url": "https://api.anthropic.com",
        "model": "claude-sonnet-4-6",
        "type": "anthropic",
        "temperature": 0.7,
    },
    "openai": {
        "name": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o",
        "type": "openai",
        "temperature": 0.7,
    },
    "deepseek": {
        "name": "DeepSeek (深度求索)",
        "base_url": "https://api.deepseek.com",
        "model": "deepseek-chat",
        "type": "openai",
        "temperature": 0.7,
    },
    "moonshot": {
        "name": "Kimi (月之暗面)",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-32k",
        "type": "openai",
        "temperature": 1.0,
        "no_system": True,
    },
    "zhipu": {
        "name": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
        "type": "openai",
        "temperature": 0.7,
    },
    "qwen": {
        "name": "通义千问 (阿里云)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-turbo",
        "type": "openai",
        "temperature": 0.7,
    },
}

def _build_llm(provider, model, api_key, base_url):
    preset = PROVIDER_PRESETS.get(provider, {})
    provider_type = preset.get("type", "openai")

    if not base_url:
        base_url = preset.get("base_url", "")
    if not model:
        model = preset.get("model", "gpt-3.5-turbo")

    temperature = preset.get("temperature", 0.7)
    if provider_type == "anthropic":
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=model,
            api_key=api_key,
            base_url=base_url.rstrip("/") if base_url else None,
            max_tokens=600,
            temperature=temperature,
        )
    else:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=model,
            api_key=api_key,
            base_url=base_url.rstrip("/") if base_url else None,
            max_tokens=600,
            temperature=temperature,
        )

def _get_coach_prompt(ptype, provider):
    """Load prompt template from DB, falling back to hardcoded defaults."""
    db = get_db()
    row = db.execute(
        "SELECT * FROM prompt_templates WHERE ptype=? AND is_active=1 AND (provider=? OR provider='any') ORDER BY sort_order LIMIT 1",
        (ptype, provider)
    ).fetchone()

    preset = PROVIDER_PRESETS.get(provider, {})
    no_system = preset.get("no_system", False)

    if row:
        if no_system and row["no_system_fallback"]:
            return ChatPromptTemplate.from_messages([
                ("user", row["no_system_fallback"]),
            ])
        elif row["system_prompt"]:
            return ChatPromptTemplate.from_messages([
                ("system", row["system_prompt"]),
                ("user", row["user_prompt_template"] or "{question}"),
            ])
        else:
            return ChatPromptTemplate.from_messages([
                ("user", row["user_prompt_template"] or "{question}"),
            ])

    # Fall back to hardcoded templates if DB has none
    return None

@app.route("/api/llm/providers")
@jwt_optional
def api_llm_providers():
    return jsonify({
        k: {"name": v["name"], "base_url": v["base_url"], "model": v["model"]}
        for k, v in PROVIDER_PRESETS.items()
    })

@app.route("/api/llm/advice", methods=["POST"])
@jwt_optional
def api_llm_advice():
    db = get_db()
    llm_cfg = db.execute("SELECT * FROM llm_config WHERE id=1").fetchone()
    if not llm_cfg or not llm_cfg["api_key"]:
        logger.warning("LLM advice requested but no API key configured")
        return jsonify({"error": "请先在个人设置中配置 API 密钥"}), 400

    profile = db.execute("SELECT * FROM user_profile WHERE id=1").fetchone()
    data = request.get_json()
    prompt_type = data.get("type", "workout")

    recent = db.execute("SELECT * FROM workouts ORDER BY date DESC LIMIT 10").fetchall()
    total = db.execute(
        "SELECT COUNT(*) as sessions, COALESCE(SUM(total_floors),0) as floors, COALESCE(SUM(total_time_s),0) as time_s, COALESCE(SUM(total_kcal),0) as kcal FROM workouts"
    ).fetchone()

    profile_str = f"{profile['height_cm']}cm, {profile['weight_kg']}kg, age {profile['age']}, {profile['gender']}"
    total_str = f"{total['sessions']} sessions, {total['floors']} floors, {total['kcal']} kcal burned"
    recent_str = "; ".join(
        f"{r['date']}: {r['total_floors']}F in {r['total_laps']} laps, {r['total_kcal']}kcal"
        for r in recent[:10]
    ) or "No workouts yet"

    user_q = data.get("question", "").strip()
    if not user_q:
        user_q = "请给我分析我的运动数据并给出建议。"

    logger.info("=" * 50)
    logger.info(f"LLM Request | provider={llm_cfg['provider']} model={llm_cfg['model']} type={prompt_type}")
    logger.info(f"  Profile: {profile_str}")
    logger.info(f"  Question: {user_q[:100]}")

    preset = PROVIDER_PRESETS.get(llm_cfg["provider"], {})

    # Try DB prompt template first, fall back to hardcoded
    prompt_template = _get_coach_prompt(prompt_type, llm_cfg["provider"])
    if prompt_template is None:
        if preset.get("no_system"):
            prompt_template = COACH_PROMPTS_NO_SYSTEM.get(prompt_type, COACH_PROMPTS_NO_SYSTEM["general"])
        else:
            prompt_template = COACH_PROMPTS.get(prompt_type, COACH_PROMPTS["general"])

    try:
        llm = _build_llm(llm_cfg["provider"], llm_cfg["model"], llm_cfg["api_key"], llm_cfg["base_url"])
        logger.info(f"  LLM built: {type(llm).__name__}")
    except ImportError as e:
        logger.error(f"  Import error: {e}")
        return jsonify({"error": f"缺少依赖包: {e}。请安装 langchain-anthropic 或 langchain-openai"}), 500
    except Exception as e:
        logger.error(f"  Failed to build LLM: {e}")
        return jsonify({"error": f"初始化模型失败: {e}"}), 500

    invoke_vars = {
        "profile": profile_str,
        "total_stats": total_str,
        "recent": recent_str,
        "question": user_q,
    }
    formatted = prompt_template.invoke(invoke_vars)
    _LC_ROLE_MAP = {"human": "user", "ai": "assistant", "system": "system"}
    messages = [{"role": _LC_ROLE_MAP.get(m.type, m.type), "content": m.content} for m in formatted.messages]
    logger.info(f"  Prompt: {len(messages)} messages, {sum(len(m['content']) for m in messages)} chars total")

    temperature = preset.get("temperature", 0.7)
    base_url = (llm_cfg["base_url"] or preset.get("base_url", "")).rstrip("/")
    model_name = llm_cfg["model"]
    is_kimi_k2 = bool(re.match(r"kimi[- ]?k2", model_name, re.IGNORECASE))

    try:
        import urllib.request
        if preset.get("type") == "anthropic":
            api_url = f"{base_url}/v1/messages"
            system_msgs = [m["content"] for m in messages if m["role"] == "system"]
            chat_msgs = [m for m in messages if m["role"] != "system"]
            body = {
                "model": model_name,
                "max_tokens": 1000,
                "temperature": temperature,
                "messages": chat_msgs,
            }
            if system_msgs:
                body["system"] = "\n\n".join(system_msgs)
            req_body = json.dumps(body).encode("utf-8")
            headers = {
                "x-api-key": llm_cfg["api_key"],
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            }
        else:
            api_url = f"{base_url}/chat/completions"
            if is_kimi_k2:
                body = {"model": model_name, "max_tokens": 1000, "temperature": 0.6,
                        "messages": messages, "thinking": {"type": "disabled"}}
            else:
                body = {"model": model_name, "max_tokens": 1000, "temperature": temperature,
                        "messages": messages}
            req_body = json.dumps(body).encode("utf-8")
            headers = {
                "Authorization": f"Bearer {llm_cfg['api_key']}",
                "Content-Type": "application/json",
            }

        logger.info(f"  Calling: {api_url}")
        req = urllib.request.Request(api_url, req_body, headers)
        resp = urllib.request.urlopen(req, timeout=60)
        resp_body = json.loads(resp.read())

        if preset.get("type") == "anthropic":
            result_text = resp_body.get("content", [{}])[0].get("text", "")
        else:
            msg = resp_body.get("choices", [{}])[0].get("message", {})
            result_text = msg.get("content", "")
            if not result_text:
                result_text = msg.get("reasoning_content", "")

        if not result_text:
            logger.error(f"  Empty response. Full: {json.dumps(resp_body, ensure_ascii=False)[:500]}")
            return jsonify({"error": "模型返回了空内容，请检查模型名称是否正确或 API 配额是否充足"}), 500

        logger.info(f"  Response: {result_text[:300]}...")
        return jsonify({"advice": result_text})
    except Exception as e:
        logger.error(f"  API call error: {e}", exc_info=True)
        err_msg = str(e)
        if hasattr(e, "read"):
            try:
                err_body = e.read().decode()
                err_msg = json.loads(err_body).get("error", {}).get("message", err_msg)
            except:
                pass
        return jsonify({"error": f"API 调用失败: {err_msg}"}), 500

# ============================================================
# Hardcoded coach prompts (fallback when DB has none)
# ============================================================
COACH_PROMPTS = {
    "workout": ChatPromptTemplate.from_messages([
        ("system", """You are a professional fitness coach specializing in stair climbing exercise.
Analyze the user's workout data and provide personalized training advice.
Structure your response in 3 parts:
1) **Performance Analysis**: Brief assessment of recent data trends
2) **Tomorrow's Plan**: A specific, actionable training target
3) **Form Tip**: One technique or safety tip

User Profile: {profile}
All-Time Stats: {total_stats}
Recent Workouts: {recent}

Keep it under 300 words. Always reply in Chinese. Be encouraging but honest."""),
        ("user", "{question}"),
    ]),
    "diet": ChatPromptTemplate.from_messages([
        ("system", """You are a certified sports nutritionist.
Based on the user's stair climbing exercise data, provide dietary advice.
Structure your response in 3 parts:
1) **Post-Workout Nutrition**: What to eat within 2 hours after climbing
2) **Daily Meal Plan**: Suggested macro balance for the day
3) **Supplements**: Evidence-based supplement recommendations (only if relevant)

User Profile: {profile}
Calories Burned: {total_stats}

Keep it under 300 words. Always reply in Chinese. Focus on practical, affordable food options."""),
        ("user", "{question}"),
    ]),
    "general": ChatPromptTemplate.from_messages([
        ("system", """You are a holistic health & wellness coach.
Combine the user's stair climbing data with overall lifestyle advice.
Structure your response in 3 parts:
1) **Progress Check**: Where they are vs. healthy benchmarks
2) **Weekly Blueprint**: A balanced exercise schedule for the next 7 days
3) **Key Habit**: One specific, measurable habit to focus on this week

User Profile: {profile}
All-Time Stats: {total_stats}
Recent Workouts: {recent}

Keep it under 300 words. Always reply in Chinese. Be warm and motivational."""),
        ("user", "{question}"),
    ]),
}

COACH_PROMPTS_NO_SYSTEM = {
    "workout": ChatPromptTemplate.from_messages([
        ("user", """你是一位专业的爬楼运动教练。根据以下用户数据提供个性化训练建议。

分3部分回复：
1) **表现分析**：简短评估近期数据趋势
2) **明日计划**：一个具体、可执行的训练目标
3) **技巧提示**：一个改善爬楼姿势或安全的技巧

用户资料：{profile}
总体统计：{total_stats}
最近训练：{recent}

限300字以内。请用中文回复。保持鼓励但诚实的风格。

---
{question}"""),
    ]),
    "diet": ChatPromptTemplate.from_messages([
        ("user", """你是一位注册运动营养师。根据用户的爬楼运动数据提供饮食建议。

分3部分回复：
1) **运动后营养**：爬楼后2小时内应该吃什么
2) **每日饮食计划**：建议的每日宏量营养素配比
3) **补剂建议**：如果有必要，推荐循证补充剂

用户资料：{profile}
消耗热量：{total_stats}

限300字以内。请用中文回复。推荐实用、经济的食物选择。

---
{question}"""),
    ]),
    "general": ChatPromptTemplate.from_messages([
        ("user", """你是一位整体健康与生活方式教练。根据用户的爬楼数据提供综合建议。

分3部分回复：
1) **进度评估**：对比健康基准的当前状态
2) **周计划**：接下来7天的均衡运动安排
3) **关键习惯**：本周要培养的一个具体、可衡量的习惯

用户资料：{profile}
总体统计：{total_stats}
最近训练：{recent}

限300字以内。请用中文回复。温暖而鼓舞人心。

---
{question}"""),
    ]),
}

# ============================================================
# API: SSE Streaming Chat
# ============================================================
@app.route("/api/llm/chat/stream", methods=["POST"])
@jwt_optional
def api_llm_chat_stream():
    db = get_db()
    llm_cfg = db.execute("SELECT * FROM llm_config WHERE id=1").fetchone()
    if not llm_cfg or not llm_cfg["api_key"]:
        return jsonify({"error": "请先在个人设置中配置 API 密钥"}), 400

    profile = db.execute("SELECT * FROM user_profile WHERE id=1").fetchone()
    data = request.get_json()
    prompt_type = data.get("type", "workout")
    user_question = (data.get("question") or "").strip()
    chat_messages = data.get("messages", [])

    # Gather context
    recent = db.execute("SELECT * FROM workouts ORDER BY date DESC LIMIT 10").fetchall()
    total = db.execute(
        "SELECT COUNT(*) as sessions, COALESCE(SUM(total_floors),0) as floors, COALESCE(SUM(total_time_s),0) as time_s, COALESCE(SUM(total_kcal),0) as kcal FROM workouts"
    ).fetchone()

    profile_str = f"{profile['height_cm']}cm, {profile['weight_kg']}kg, age {profile['age']}, {profile['gender']}"
    total_str = f"{total['sessions']} sessions, {total['floors']} floors, {total['kcal']} kcal burned"
    recent_str = "; ".join(
        f"{r['date']}: {r['total_floors']}F in {r['total_laps']} laps, {r['total_kcal']}kcal"
        for r in recent[:10]
    ) or "No workouts yet"

    preset = PROVIDER_PRESETS.get(llm_cfg["provider"], {})
    provider_type = preset.get("type", "openai")
    no_system = preset.get("no_system", False)

    # Load prompt template
    db_prompt = db.execute(
        "SELECT * FROM prompt_templates WHERE ptype=? AND is_active=1 AND (provider=? OR provider='any') ORDER BY sort_order LIMIT 1",
        (prompt_type, llm_cfg["provider"])
    ).fetchone()

    # Build system message and formatted user prompt
    if db_prompt:
        sys_content = db_prompt["no_system_fallback"] if no_system and db_prompt["no_system_fallback"] else db_prompt["system_prompt"]
        user_tpl = db_prompt["user_prompt_template"] or "{question}"
    elif no_system:
        fallback = COACH_PROMPTS_NO_SYSTEM.get(prompt_type, COACH_PROMPTS_NO_SYSTEM["general"])
        sys_content = None
        user_tpl = None
    else:
        fallback = COACH_PROMPTS.get(prompt_type, COACH_PROMPTS["general"])
        sys_content = None
        user_tpl = None

    # Build the full message array for the LLM API
    api_messages = []

    if db_prompt and sys_content:
        if no_system:
            # Fold system content into first user message
            ctx_block = sys_content.format(profile=profile_str, total_stats=total_str, recent=recent_str)
            user_ctx = f"{ctx_block}\n\n---\n\n{user_question if user_question else '请给我分析我的运动数据并给出建议。'}"
            api_messages = chat_messages + [{"role": "user", "content": user_ctx}]
        else:
            ctx_block = sys_content.format(profile=profile_str, total_stats=total_str, recent=recent_str)
            if user_question:
                api_messages = [{"role": "system", "content": ctx_block}] + chat_messages + [{"role": "user", "content": user_question}]
            else:
                default_q = user_tpl.format(profile=profile_str, total_stats=total_str, recent=recent_str, question="请给我分析我的运动数据并给出建议。")
                api_messages = [{"role": "system", "content": ctx_block}] + chat_messages + [{"role": "user", "content": default_q}]
    else:
        # Fallback to hardcoded prompts
        invoke_vars = {"profile": profile_str, "total_stats": total_str, "recent": recent_str, "question": user_question or "请给我分析我的运动数据并给出建议。"}
        formatted = fallback.invoke(invoke_vars)
        _LC_ROLE_MAP = {"human": "user", "ai": "assistant", "system": "system"}
        for m in formatted.messages:
            api_messages.append({"role": _LC_ROLE_MAP.get(m.type, m.type), "content": m.content})
        # Append conversation history
        api_messages = api_messages[:1] + chat_messages + api_messages[-1:]

    temperature = preset.get("temperature", 0.7)
    base_url = (llm_cfg["base_url"] or preset.get("base_url", "")).rstrip("/")
    model_name = llm_cfg["model"]
    is_kimi_k2 = bool(re.match(r"kimi[- ]?k2", model_name, re.IGNORECASE))

    if is_kimi_k2:
        temperature = 0.6

    def generate():
        try:
            import urllib.request

            if provider_type == "anthropic":
                api_url = f"{base_url}/v1/messages"
                system_msgs = [m["content"] for m in api_messages if m["role"] == "system"]
                chat_msgs = [m for m in api_messages if m["role"] != "system"]
                body = {
                    "model": model_name,
                    "max_tokens": 1000,
                    "temperature": temperature,
                    "messages": chat_msgs,
                    "stream": True,
                }
                if system_msgs:
                    body["system"] = "\n\n".join(system_msgs)
                req_body = json.dumps(body).encode("utf-8")
                headers = {
                    "x-api-key": llm_cfg["api_key"],
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                }
            else:
                api_url = f"{base_url}/chat/completions"
                body = {
                    "model": model_name,
                    "max_tokens": 1000,
                    "temperature": temperature,
                    "messages": api_messages,
                    "stream": True,
                }
                if is_kimi_k2:
                    body["thinking"] = {"type": "disabled"}
                req_body = json.dumps(body).encode("utf-8")
                headers = {
                    "Authorization": f"Bearer {llm_cfg['api_key']}",
                    "Content-Type": "application/json",
                }

            logger.info(f"SSE stream: {api_url} model={model_name}")
            req = urllib.request.Request(api_url, req_body, headers)
            resp = urllib.request.urlopen(req, timeout=120)

            buffer = b""
            while True:
                chunk = resp.read(4096)
                if not chunk:
                    break
                buffer += chunk

                # Parse SSE events from buffer
                while b"\n" in buffer:
                    line_end = buffer.index(b"\n")
                    line = buffer[:line_end].decode("utf-8", errors="replace").strip()
                    buffer = buffer[line_end + 1:]

                    if not line or line.startswith(":"):
                        continue

                    # Anthropic SSE format: "event: content_block_delta\ndata: {...}"
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            yield f"data: {json.dumps({'type': 'done'})}\n\n"
                            resp.close()
                            return
                        try:
                            event = json.loads(data_str)
                        except json.JSONDecodeError:
                            continue

                        if provider_type == "anthropic":
                            delta = event.get("delta", {})
                            if delta.get("type") == "text_delta":
                                yield f"data: {json.dumps({'type': 'content', 'text': delta.get('text', '')})}\n\n"
                        else:
                            choices = event.get("choices", [])
                            if choices:
                                delta = choices[0].get("delta", {})
                                content = delta.get("content", "")
                                reasoning = delta.get("reasoning_content", "")
                                if content:
                                    yield f"data: {json.dumps({'type': 'content', 'text': content})}\n\n"
                                if reasoning:
                                    yield f"data: {json.dumps({'type': 'reasoning', 'text': reasoning})}\n\n"

            yield f"data: {json.dumps({'type': 'done'})}\n\n"
        except Exception as e:
            logger.error(f"SSE stream error: {e}", exc_info=True)
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        }
    )

# ============================================================
# API: Auth
# ============================================================
@app.route("/api/auth/register", methods=["POST"])
def api_auth_register():
    data = request.get_json()
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not email or not password:
        return jsonify({"error": "用户名、邮箱和密码不能为空"}), 400
    if len(username) < 2:
        return jsonify({"error": "用户名至少需要2个字符"}), 400
    if len(password) < 6:
        return jsonify({"error": "密码至少需要6个字符"}), 400

    db = get_db()
    existing = db.execute("SELECT id FROM users WHERE username=? OR email=?", (username, email)).fetchone()
    if existing:
        return jsonify({"error": "用户名或邮箱已被使用"}), 409

    try:
        cur = db.execute(
            "INSERT INTO users (username, email, password_hash, role) VALUES (?,?,?,?)",
            (username, email, hash_password(password), "user")
        )
        db.commit()
        user_id = cur.lastrowid
        token = create_token(user_id, "user")
        return jsonify({
            "token": token,
            "user": {"id": user_id, "username": username, "email": email, "role": "user"}
        }), 201
    except Exception as e:
        return jsonify({"error": f"注册失败: {e}"}), 500

@app.route("/api/auth/login", methods=["POST"])
def api_auth_login():
    data = request.get_json()
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not password:
        return jsonify({"error": "请输入用户名和密码"}), 400

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not user or not verify_password(password, user["password_hash"]):
        return jsonify({"error": "用户名或密码错误"}), 401
    if not user["is_active"]:
        return jsonify({"error": "账户已被禁用"}), 403

    token = create_token(user["id"], user["role"])
    return jsonify({
        "token": token,
        "user": {"id": user["id"], "username": user["username"], "email": user["email"], "role": user["role"]}
    })

@app.route("/api/auth/me")
@jwt_required
def api_auth_me():
    db = get_db()
    user = db.execute("SELECT id, username, email, role, is_active, created_at FROM users WHERE id=?", (g.current_user_id,)).fetchone()
    if not user:
        return jsonify({"error": "用户不存在"}), 404
    return jsonify(dict(user))

# ============================================================
# API: Prompt Templates
# ============================================================
@app.route("/api/prompts")
@jwt_required
def api_prompts_list():
    db = get_db()
    rows = db.execute("SELECT * FROM prompt_templates ORDER BY sort_order, id").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/prompts/<int:pid>")
@jwt_required
def api_prompts_get(pid):
    db = get_db()
    row = db.execute("SELECT * FROM prompt_templates WHERE id=?", (pid,)).fetchone()
    if not row:
        return jsonify({"error": "模板不存在"}), 404
    return jsonify(dict(row))

@app.route("/api/prompts", methods=["POST"])
@jwt_required
@admin_required
def api_prompts_create():
    data = request.get_json()
    db = get_db()
    try:
        cur = db.execute(
            """INSERT INTO prompt_templates (name, ptype, provider, system_prompt, user_prompt_template, no_system_fallback, sort_order, is_active, created_by)
               VALUES (?,?,?,?,?,?,?,?,?)""",
            (data.get("name", "New Prompt"), data.get("ptype", "workout"), data.get("provider", "any"),
             data.get("system_prompt", ""), data.get("user_prompt_template", "{question}"),
             data.get("no_system_fallback", ""), data.get("sort_order", 0),
             data.get("is_active", 1), g.current_user_id)
        )
        db.commit()
        row = db.execute("SELECT * FROM prompt_templates WHERE id=?", (cur.lastrowid,)).fetchone()
        return jsonify(dict(row)), 201
    except Exception as e:
        return jsonify({"error": f"创建失败: {e}"}), 500

@app.route("/api/prompts/<int:pid>", methods=["PUT"])
@jwt_required
@admin_required
def api_prompts_update(pid):
    data = request.get_json()
    db = get_db()
    existing = db.execute("SELECT * FROM prompt_templates WHERE id=?", (pid,)).fetchone()
    if not existing:
        return jsonify({"error": "模板不存在"}), 404
    try:
        db.execute(
            """UPDATE prompt_templates SET name=?, ptype=?, provider=?, system_prompt=?, user_prompt_template=?,
               no_system_fallback=?, sort_order=?, is_active=?, updated_at=datetime('now') WHERE id=?""",
            (data.get("name", existing["name"]), data.get("ptype", existing["ptype"]),
             data.get("provider", existing["provider"]), data.get("system_prompt", existing["system_prompt"]),
             data.get("user_prompt_template", existing["user_prompt_template"]),
             data.get("no_system_fallback", existing["no_system_fallback"]),
             data.get("sort_order", existing["sort_order"]), data.get("is_active", existing["is_active"]),
             pid)
        )
        db.commit()
        row = db.execute("SELECT * FROM prompt_templates WHERE id=?", (pid,)).fetchone()
        return jsonify(dict(row))
    except Exception as e:
        return jsonify({"error": f"更新失败: {e}"}), 500

@app.route("/api/prompts/<int:pid>", methods=["DELETE"])
@jwt_required
@admin_required
def api_prompts_delete(pid):
    db = get_db()
    existing = db.execute("SELECT * FROM prompt_templates WHERE id=?", (pid,)).fetchone()
    if not existing:
        return jsonify({"error": "模板不存在"}), 404
    if existing["is_builtin"]:
        return jsonify({"error": "内置模板不能删除"}), 403
    db.execute("DELETE FROM prompt_templates WHERE id=?", (pid,))
    db.commit()
    return jsonify({"ok": True})

# ============================================================
# API: User Management (admin)
# ============================================================
@app.route("/api/users")
@jwt_required
@admin_required
def api_users_list():
    db = get_db()
    rows = db.execute("SELECT id, username, email, role, is_active, created_at FROM users ORDER BY id").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/api/users/<int:uid>", methods=["PUT"])
@jwt_required
@admin_required
def api_users_update(uid):
    data = request.get_json()
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    if not user:
        return jsonify({"error": "用户不存在"}), 404
    db.execute(
        "UPDATE users SET role=?, is_active=?, updated_at=datetime('now') WHERE id=?",
        (data.get("role", user["role"]), data.get("is_active", user["is_active"]), uid)
    )
    db.commit()
    return jsonify({"ok": True})

@app.route("/api/users/<int:uid>", methods=["DELETE"])
@jwt_required
@admin_required
def api_users_delete(uid):
    if uid == g.current_user_id:
        return jsonify({"error": "不能删除自己的账户"}), 400
    db = get_db()
    db.execute("DELETE FROM users WHERE id=?", (uid,))
    db.commit()
    return jsonify({"ok": True})

# ============================================================
# SPA & Static Serving
# ============================================================
DIST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "dist")

@app.route("/")
def index():
    # Serve new SPA if built, otherwise old template
    if os.path.exists(os.path.join(DIST_DIR, "index.html")):
        return send_from_directory(DIST_DIR, "index.html")
    return render_template("index.html")

@app.route("/app")
@app.route("/app/<path:path>")
def serve_spa(path=""):
    if os.path.exists(os.path.join(DIST_DIR, "index.html")):
        if path and os.path.exists(os.path.join(DIST_DIR, path)):
            return send_from_directory(DIST_DIR, path)
        return send_from_directory(DIST_DIR, "index.html")
    return render_template("index.html")

# ============================================================
# Startup
# ============================================================
if __name__ == "__main__":
    init_db()
    print(f"\n{'='*55}")
    print(f"   Stair Climb Analyzer")
    print(f"   http://localhost:8088")
    print(f"   默认管理员: admin / admin123")
    print(f"{'='*55}")
    ports = find_esp32_port()
    if ports:
        print(f"   Serial ports: {', '.join(p['port'] for p in ports)}")
    else:
        print(f"   No serial ports detected")
    print(f"{'='*55}\n")
    app.run(host="0.0.0.0", port=8088, debug=False)
