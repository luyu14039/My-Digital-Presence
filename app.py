import time
import json
import threading
import datetime
import os
import psutil
import traceback
import win32gui
import win32process
import win32api
from flask import Flask, jsonify, request
from flask_cors import CORS

# --- 配置区域 ---
CONFIG = {
    "IDLE_THRESHOLD": 300,
    "DATA_DIR": "data",
    "DATA_FILE": "data/history.json",
    "DEBOUNCE_SECONDS": 5, # 5 seconds for debugging
    "SECRET_TOKEN": os.environ.get("STATUS_WRITE_TOKEN", ""), # empty means no one is authorized
    "APPS": {
        "RESEARCH": ["winword.exe", "typora.exe", "matlab.exe", "texstudio.exe", "foxitpdfreader.exe", "acrobat.exe", "zotero.exe", "cajviewer.exe", "edgespdf.exe", "notion.exe", "obsidian.exe", "excel.exe", "powerpnt.exe"],
        "CODING": ["code.exe", "pycharm64.exe", "idea64.exe", "powershell.exe", "cmd.exe", "python.exe", "windowsterminal.exe", "cursor.exe", "sublime_text.exe", "devenv.exe", "notepad++.exe", "rstudio.exe", "clion64.exe", "goland64.exe", "webstorm64.exe", "rider64.exe"],
        "GAME": ["overwatch.exe", "steam.exe", "csgo.exe", "genshinimpact.exe", "league of legends.exe", "wuthering waves.exe", "valorant.exe", "minecraft.exe"],
        "ENTERTAINMENT": ["哔哩哔哩.exe", "bilibili.exe", "potplayermini64.exe","哔哩哔哩.exe"],
        "MUSIC": ["cloudmusic.exe", "spotify.exe", "qqmusic.exe"],
        "BROWSERS": ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"]
    },
    "KEYWORDS": {
        "RESEARCH": ["gemini","deepseek","GLM","chatgpt", "claude", "arxiv", "paper", "pdf", "scholar", "overleaf", "deepseek", "doi.org", "science", "nature", "ieee", "springer", "researchgate", "cnki", "notion", "obsidian"],
        "ENTERTAINMENT": ["bilibili", "youtube", "netflix", "twitch", "douyu", "huya", "iqiyi", "video", "movie", "steam"],
        "CODING": ["github", "stackoverflow", "csdn", "juejin", "v2ex", "docs", "api", "tutorial", "python", "java", "cpp", "react", "vue"]
    }
}

os.makedirs(CONFIG["DATA_DIR"], exist_ok=True)

# --- 全局状态 ---
STATE = {
    "current": {
        "status": "Offline",
        "app": "",
        "detail": "",
        "duration": 0,
        "timestamp": 0
    },
    "today_stats": {},
    "timeline": [] # [{"start": "10:00", "end": "10:30", "status": "Coding", "app": "VS Code"}]
}
STATE_LOCK = threading.Lock()

# --- 核心逻辑 ---

def _get_token(req):
    try:
        # Prefer header, fallback to query or JSON body
        return req.headers.get("X-Auth") or req.args.get("token") or (req.json or {}).get("token")
    except Exception:
        return None

def _is_authorized(req):
    token = _get_token(req)
    secret = CONFIG.get("SECRET_TOKEN") or ""
    # Only authorized if secret is set and matches
    return bool(secret) and token == secret

def load_history():
    if os.path.exists(CONFIG["DATA_FILE"]):
        try:
            with open(CONFIG["DATA_FILE"], 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def init_today_state():
    """启动时从文件加载今日已有数据，防止重启丢数据"""
    history = load_history()
    today_str = datetime.date.today().isoformat()
    
    with STATE_LOCK:
        if today_str in history:
            STATE["today_stats"] = history[today_str].get("summary", {})
            STATE["timeline"] = history[today_str].get("timeline", [])
        else:
            STATE["today_stats"] = {}
            STATE["timeline"] = []

def save_history():
    today_str = datetime.date.today().isoformat()
    history = load_history()
    
    if today_str not in history:
        history[today_str] = {"summary": {}, "logs": [], "timeline": []}
    
    with STATE_LOCK:
        history[today_str]["summary"] = STATE["today_stats"]
        history[today_str]["timeline"] = STATE["timeline"]
    
    try:
        with open(CONFIG["DATA_FILE"], 'w', encoding='utf-8') as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"❌ Save Error: {e}")

def get_idle_time():
    try:
        last_input = win32api.GetLastInputInfo()
        current_tick = win32api.GetTickCount()
        return (current_tick - last_input) / 1000
    except:
        return 0

def get_active_window_info():
    try:
        hwnd = win32gui.GetForegroundWindow()
        if hwnd == 0: return None, None
        title = win32gui.GetWindowText(hwnd)
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        process = psutil.Process(pid)
        return process.name().lower(), title
    except:
        return None, None

def classify_activity(process_name, title):
    title_lower = title.lower() if title else ""
    
    # Priority 1: Exact App Match
    if process_name in [x.lower() for x in CONFIG["APPS"]["RESEARCH"]]: return "Research", process_name.split('.')[0]
    if process_name in [x.lower() for x in CONFIG["APPS"]["CODING"]]: return "Coding", "IDE"
    if process_name in [x.lower() for x in CONFIG["APPS"]["GAME"]]: return "Entertainment", "Gaming"
    if process_name in [x.lower() for x in CONFIG["APPS"]["ENTERTAINMENT"]]: return "Entertainment", "Video"
        
    # Priority 2: Browser Keywords
    if process_name in [x.lower() for x in CONFIG["APPS"]["BROWSERS"]]:
        for kw in CONFIG["KEYWORDS"]["RESEARCH"]:
            if kw in title_lower: return "Research", "Researching"
        for kw in CONFIG["KEYWORDS"]["CODING"]:
            if kw in title_lower: return "Coding", "Learning"
        for kw in CONFIG["KEYWORDS"]["ENTERTAINMENT"]:
            if kw in title_lower: return "Entertainment", "Video"
        return "Other", "Browsing"

    return "Other", process_name

def monitor_loop():
    print("👀 [Monitor] Started...")
    init_today_state() # Load previous data
    
    # --- CONFIRMED STATE (Visible to User/Timeline) ---
    confirmed_state = {
        "status": "Offline",
        "app": "",
        "start_time": time.time()
    }
    
    # --- PENDING STATE (For Debouncing) ---
    pending_state = {
        "status": None,
        "app": None,
        "first_seen": 0
    }

    last_save_tick = time.time()

    while True:
        try:
            current_time = time.time()
            
            # --- 1. Detect RAW Status ---
            idle_sec = get_idle_time()
            if idle_sec > CONFIG["IDLE_THRESHOLD"]:
                raw_status, raw_app, raw_detail = "Idle", "Away", "Away from keyboard"
            else:
                proc, title = get_active_window_info()
                if proc:
                    if "music" in proc: 
                        # Music doesn't change status, just keep previous RAW status (conceptually)
                        # We use confirmed status as fallback for now
                        raw_status, raw_app, raw_detail = confirmed_state["status"], confirmed_state["app"], "Music"
                    else:
                        s, a = classify_activity(proc, title)
                        raw_status, raw_app, raw_detail = s, a, a
                        if raw_status == "Other" and "explorer" in proc:
                            raw_status = "Idle"
                else:
                    raw_status, raw_app, raw_detail = "Idle", "Locked", "Screen Locked"

            # Init confirmed if first run
            if confirmed_state["status"] == "Offline":
                confirmed_state = {"status": raw_status, "app": raw_app, "start_time": current_time}

            # --- 2. Stabilization Logic ---
            # Decision: Should we switch the CONFIRMED state?
            
            should_switch = False
            
            if raw_status == confirmed_state["status"] and raw_app == confirmed_state["app"]:
                # Matches confirmed. Reset pending.
                pending_state = {"status": None, "app": None, "first_seen": 0}
            else:
                # Deviation detected.
                if pending_state["status"] == raw_status and pending_state["app"] == raw_app:
                    # Deviation persisting. Check duration.
                    if (current_time - pending_state["first_seen"]) > CONFIG["DEBOUNCE_SECONDS"]:
                        should_switch = True
                else:
                    # New deviation started.
                    pending_state = {"status": raw_status, "app": raw_app, "first_seen": current_time}

            # --- 3. Update Global State ---
            with STATE_LOCK:
                if should_switch:
                    # 1. Close Old Segment (Includes the pending duration as 'Old' activity)
                    # Duration is calculated until NOW (swallowing the drift)
                    duration = current_time - confirmed_state["start_time"]
                    
                    if duration > 60: # Only record meaningful blocks > 1 min
                        timeline_event = {
                            "start": datetime.datetime.fromtimestamp(confirmed_state["start_time"]).strftime("%H:%M"),
                            "end": datetime.datetime.fromtimestamp(current_time).strftime("%H:%M"),
                            "status": confirmed_state["status"],
                            "app": confirmed_state["app"],
                            "duration_sec": int(duration)
                        }
                        STATE["timeline"].append(timeline_event)

                    # 2. Start New Segment
                    confirmed_state = {
                        "status": raw_status,
                        "app": raw_app,
                        "start_time": current_time
                    }
                    pending_state = {"status": None, "app": None, "first_seen": 0}

                # Update Counters (Always count towards CONFIRMED state for stability)
                curr_s = confirmed_state["status"]
                STATE["today_stats"][curr_s] = STATE["today_stats"].get(curr_s, 0) + 1
                
                # Update Real-time Display
                STATE["current"] = {
                    "status": confirmed_state["status"],
                    "app": confirmed_state["app"],
                    "detail": raw_detail if raw_status == confirmed_state["status"] else f"(Switching to {raw_status}...)",
                    "duration": int(current_time - confirmed_state["start_time"]),
                    "timestamp": int(current_time)
                }

            # --- 3. Persistence ---
            if current_time - last_save_tick > 10:
                save_history()
                last_save_tick = current_time
                
            time.sleep(1)
            
        except Exception as e:
            # print(f"Monitor Error: {e}")
            time.sleep(5)

# --- Web Server ---
app = Flask(__name__)
CORS(app)

@app.route('/')
def index():
    return "<h1>Status Monitor Backend</h1>"

@app.route('/api/status/now')
def get_now():
    with STATE_LOCK:
        return jsonify(STATE["current"])

@app.route('/api/stats/today')
def get_stats():
    with STATE_LOCK:
        return jsonify(STATE["today_stats"])

@app.route('/api/stats/heatmap')
def get_heatmap():
    data = load_history()
    result = []
    for date_str, info in data.items():
        s = info.get("summary", {})
        count = s.get("Research", 0) + s.get("Coding", 0)
        result.append({"date": date_str, "count": count})
    return jsonify(result)

@app.route('/api/history/full')
def get_full_history():
    """获取历史数据。未授权访问时，时间轴将被隐藏。"""
    data = load_history()
    if not _is_authorized(request):
        # strip timeline for all dates
        sanitized = {}
        for d, info in data.items():
            safe = dict(info)
            safe["timeline"] = []
            sanitized[d] = safe
        return jsonify(sanitized)
    return jsonify(data)

@app.route('/api/log', methods=['POST'])
def add_log():
    if not _is_authorized(request):
        return jsonify({"error": "Forbidden"}), 403
    data = request.json
    text = data.get("text")
    if not text: return jsonify({"error": "No text"}), 400
    
    today_str = datetime.date.today().isoformat()
    history = load_history()
    if today_str not in history: history[today_str] = {"summary": {}, "logs": [], "timeline": []}
    
    # Init logs list if missing in old data
    if "logs" not in history[today_str]: history[today_str]["logs"] = []

    history[today_str]["logs"].append({
        "time": datetime.datetime.now().strftime("%H:%M:%S"),
        "text": text
    })
    
    with open(CONFIG["DATA_FILE"], 'w', encoding='utf-8') as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
    return jsonify({"success": True})

@app.route('/api/log', methods=['DELETE'])
def delete_log():
    if not _is_authorized(request):
        return jsonify({"error": "Forbidden"}), 403
    data = request.json
    date_str = data.get("date")
    index = data.get("index")
    
    if not date_str or index is None: return jsonify({"error": "Missing params"}), 400
    
    with STATE_LOCK:
        history = load_history()
        if date_str in history and "logs" in history[date_str]:
            logs = history[date_str]["logs"]
            if 0 <= index < len(logs):
                logs.pop(index)
                with open(CONFIG["DATA_FILE"], 'w', encoding='utf-8') as f:
                    json.dump(history, f, ensure_ascii=False, indent=2)
                return jsonify({"success": True})
            
    return jsonify({"error": "Log not found"}), 404

@app.route('/api/log', methods=['PUT'])
def update_log():
    if not _is_authorized(request):
        return jsonify({"error": "Forbidden"}), 403
    data = request.json
    date_str = data.get("date")
    index = data.get("index")
    new_text = data.get("text")
    
    if not date_str or index is None or not new_text: return jsonify({"error": "Missing params"}), 400
    
    with STATE_LOCK:
        history = load_history()
        if date_str in history and "logs" in history[date_str]:
            logs = history[date_str]["logs"]
            if 0 <= index < len(logs):
                logs[index]["text"] = new_text
                with open(CONFIG["DATA_FILE"], 'w', encoding='utf-8') as f:
                    json.dump(history, f, ensure_ascii=False, indent=2)
                return jsonify({"success": True})
            
    return jsonify({"error": "Log not found"}), 404

if __name__ == '__main__':
    t = threading.Thread(target=monitor_loop, daemon=True)
    t.start()
    app.run(host='0.0.0.0', port=5000, debug=False)
