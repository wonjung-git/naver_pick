import os, secrets, time, urllib.parse
from flask import Flask, send_from_directory, request, render_template_string, jsonify
from flask_socketio import SocketIO, emit, join_room

# ===== 설정 =====
APP_PORT = int(os.environ.get("PORT", 8080))
CTRL_TOKEN = os.environ.get("CTRL_TOKEN", "changeme123")  # 자동화앱에서 같이 보낼 비밀토큰. 꼭 바꿔!

app = Flask(__name__, static_folder="public", static_url_path="/static")
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", secrets.token_hex(16))
socketio = SocketIO(app, cors_allowed_origins="*")  # 데모용 간단설정

# 접속 중인 세션 추적 (최근 본 것 골라내기 용)
SESSIONS = {}  # sid -> last_seen (epoch)

def now(): return int(time.time())

def naver_search_url(query: str) -> str:
    q = urllib.parse.quote(query)
    return f"https://search.naver.com/search.naver?query={q}"

# ---------- 카드 파서 ----------
# 규칙: 1=클로버, 2=하트, 3=스페이드, 4=다이아몬드 (네 기준 그대로)
def parse_card(s: str) -> str:
    s = (s or "").strip().lower().replace(" ", "")
    suit_map_out = {  # 출력(검색어)에 쓸 표기
        "1": "클로버", "c": "클로버", "♣": "클로버", "클로버": "클로버", "클럽": "클로버",
        "2": "하트",   "h": "하트",   "♥": "하트",   "하트": "하트",
        "3": "스페이드", "s": "스페이드", "♠": "스페이드", "스페이드": "스페이드",
        "4": "다이아몬드", "d": "다이아몬드", "♦": "다이아몬드", "다이아": "다이아몬드", "다이아몬드": "다이아몬드",
    }
    rank_map_in = {"1":"A","11":"J","12":"Q","13":"K","a":"A","j":"J","q":"Q","k":"K","t":"10"}

    # 순수 숫자: "23" -> 2(랭크), 3(무늬) / "104" -> 10, 4
    if s.isdigit():
        if len(s) == 2:
            r, t = s[0], s[1]
        elif len(s) == 3:   # 10무늬
            r, t = s[:2], s[2]
        else:
            return s  # 이상하면 그대로
    else:
        # 한글 무늬가 들어있는 경우 먼저 처리 (예: "2스페이드", "Q하트")
        for k in ["스페이드","하트","다이아몬드","다이아","클로버","클럽"]:
            if k in s:
                rank_part = s.replace(k, "")
                r = rank_map_in.get(rank_part, rank_part.upper().replace("T","10"))
                return f"{r}{suit_map_out.get(k, k)}"
        # 그 외: 끝 한 글자를 무늬로 가정 (예: "qs","10h")
        r, t = s[:-1], s[-1]

    r = rank_map_in.get(r, r.upper())
    t = suit_map_out.get(t, t)
    return f"{r}{t}"

# ---------- 관객 화면(래퍼) ----------
# 관객에겐 /show 를 열어. 내부에서 /static/index.html(네이버 스냅샷)을 iframe으로 보여주고,
# 우리 JS는 바깥(래퍼)에서 돌아간다.
SPECTATOR_HTML = """<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>네이버</title>
  <style>html,body{margin:0;height:100%} iframe{border:0;width:100%;height:100vh}</style>
</head>
<body>
  <iframe src="/static/index.html"></iframe>
  <script src="https://cdn.socket.io/4.7.5/socket.io.min.js" crossorigin="anonymous"></script>
  <script>
  (async () => {
    // 이제 sid는 항상 'magic' 고정
    const sid = 'magic';

    const socket = io("/", {transports:["websocket","polling"]});
    socket.on("connect", () => { socket.emit("join", {sid}); });

    socket.on("go", ({url}) => { window.location.replace(url); });
  })();
  </script>
</body>
</html>"""

@app.route("/show")
def show():
    # 쿼리에서 sid 가져오기 (없으면 'magic'으로 기본 설정)
    sid = request.args.get("sid", "magic")
    html = SPECTATOR_HTML.replace("const p = new URLSearchParams(location.search);", f"const sid = '{sid}';")
    return render_template_string(html)

# 기본 "/"로 와도 관객 화면 띄우게
@app.route("/")
def root():
    return show()

# ---------- 소켓: 관객 방 참가 ----------
@socketio.on("join")
def ws_join(data):
    sid = (data or {}).get("sid")
    if not sid: return
    join_room(sid)
    SESSIONS[sid] = now()
    emit("joined", {"ok": True})

# ---------- 관객 스냅샷/자원 ----------
@app.route("/<path:path>")
def static_proxy(path):
    return send_from_directory("public", path)

# ---------- 세션 발급 API (자동 생성) ----------
@app.route("/api/join", methods=["POST"])
def api_join():
    sid = secrets.token_hex(4)  # 8자리 정도
    SESSIONS[sid] = now()
    return jsonify({"sid": sid})

# ---------- 자동화앱용 훅 (HTTP GET/POST) ----------
# GET 예: /hook?token=XXX&sid=ABCD1234&q=23
@app.route("/hook")
def hook_get():
    if request.args.get("token") != CTRL_TOKEN: return "forbidden", 403
    sid = request.args.get("sid"); q = request.args.get("q","")
    if not sid or not q: return "missing", 400
    query = parse_card(q)
    socketio.emit("go", {"url": naver_search_url(query)}, room=sid)
    return "ok", 200

# POST JSON 예: { "token":"XXX", "sid":"ABCD1234", "q":"Qh" }
@app.route("/hook", methods=["POST"])
def hook_post():
    data = request.get_json(force=True, silent=True) or {}
    if data.get("token") != CTRL_TOKEN: return "forbidden", 403
    sid = data.get("sid"); q = data.get("q","")
    if not sid or not q: return "missing", 400
    query = parse_card(q)
    socketio.emit("go", {"url": naver_search_url(query)}, room=sid)
    return "ok", 200

# ---------- 어드민: 최근 접속한 sid 보기 (네 폰에서 쓸 미니 패널) ----------
@app.route("/admin/recent")
def recent():
    if request.args.get("token") != CTRL_TOKEN: return "forbidden", 403
    cutoff = now() - 600  # 최근 10분
    sids = [sid for sid,t in SESSIONS.items() if t >= cutoff]
    sids.sort()
    html = ["<h3>Recent SIDs</h3>"]
    for sid in sids:
        html.append(f"""
        <div style='margin:8px 0;padding:8px;border:1px solid #ddd;border-radius:8px;display:flex;gap:8px;align-items:center'>
          <code>{sid}</code>
          <input id='q-{sid}' placeholder='예: 23 / Qh / 10다이아' />
          <button onclick="go('{sid}')">GO</button>
        </div>
        """)
    html.append(f"""
    <script>
      async function go(sid){{
        const q = document.getElementById('q-'+sid).value;
        await fetch('/hook', {{
          method:'POST',
          headers: {{'Content-Type':'application/json'}},
          body: JSON.stringify({{token:'{CTRL_TOKEN}', sid:sid, q:q}})
        }});
      }}
    </script>""")
    return "".join(html)

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=APP_PORT)
