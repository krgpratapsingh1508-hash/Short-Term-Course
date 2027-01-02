import streamlit as st
import pandas as pd
import os
import re
import base64
import json
import io
import time
import re as _re_notice_link  # 🟢 Notice Board me URL detect karke clickable link banane ke liye
import html as _html_escape_lib  # 🟢 Notice text ko safely HTML-escape karne ke liye
import requests  # 🟢 P10 naam-transliteration (Google Input Tools) ke liye
import streamlit.components.v1 as components
P1_DEFAULT_COURSE = "Intellectual Property Rights in the age of AI"
P1_DEFAULT_DURATION = "30 Hours"

# ==========================================================
# 🆓 FREE Image padhna: Google Gemini API (free tier) — GEMINI_API_KEY ho to pehle yahi use hota hai,
#    nahi ho to purana Claude (ANTHROPIC_API_KEY) chalta hai.
# ==========================================================
GEMINI_OCR_MODELS = ["gemini-4-hydrogen", "gemini-flash-latest", "gemini-2.5-flash"]   # ✏️ pehla chalega; na mile (404) ya limit ho to agla try hoga


# 📚 Paper ke hisab se Subject yaad rakhna: (Year/Sem + Paper) -> Subject  (S7.2 me type karo, S7.6 me wahi Paper ke sath aayega)
def _p7_subj_file():
    try:
        _b = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _b = os.getcwd()
    return os.path.join(_b, "p7_paper_subjects.json")


def _p7_subj_map():
    if "p7_paper_subject_map" not in st.session_state:
        _d = {}
        try:
            import json as _j0
            with open(_p7_subj_file(), "r", encoding="utf-8") as _fh:
                _d = _j0.load(_fh) or {}
        except Exception:
            _d = {}
        st.session_state["p7_paper_subject_map"] = _d
    return st.session_state["p7_paper_subject_map"]


def _p7_subj_ctx(scope, paper):
    import re as _r0
    return str(scope).strip().upper() + "|" + _r0.sub(r"\s+", "", str(paper)).lower().replace("paper-", "paper")


def _p7_subj_get(scope, paper):
    return str(_p7_subj_map().get(_p7_subj_ctx(scope, paper), "") or "").strip()


def _p7_subj_set(scope, paper, subject):
    _m = _p7_subj_map()
    _k = _p7_subj_ctx(scope, paper)
    if str(_m.get(_k, "")) == str(subject):
        return
    if subject:
        _m[_k] = subject
    else:
        _m.pop(_k, None)
    try:
        import json as _j1
        with open(_p7_subj_file(), "w", encoding="utf-8") as _fh:
            _j1.dump(_m, _fh, ensure_ascii=False)
    except Exception:
        pass


def _p7_gemini_key():
    _k = None
    try:
        _k = st.secrets.get("GEMINI_API_KEY") or st.secrets.get("GOOGLE_API_KEY")
    except Exception:
        _k = None
    return _k or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")


def _p7_gemini_rows(data_url, prompt):
    """Image + prompt Gemini ko bhejta hai (free tier). Return: (rows, error). rows = JSON ke "rows" ki list."""
    import re as _re, json as _json
    try:
        import requests as _rq
    except Exception:
        return None, "'requests' package नहीं मिला — requirements.txt में requests जोड़ें।"
    _key = _p7_gemini_key()
    _m = _re.match(r"data:(image/[A-Za-z0-9.+-]+);base64,(.*)", str(data_url), _re.S)
    if not _m:
        return None, "Image पढ़ने लायक format में नहीं मिली।"
    _body = {
        "contents": [{"parts": [
            {"inline_data": {"mime_type": _m.group(1), "data": _m.group(2)}},
            {"text": prompt},
        ]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    _last = "Gemini से जवाब नहीं मिला।"
    _tried = []
    _models = list(GEMINI_OCR_MODELS)
    # 🔎 Google se is key ke liye abhi chalne wale models ki live list (naam badal jaye to bhi chalega)
    try:
        _lr = _rq.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                      headers={"x-goog-api-key": _key}, timeout=30)
        if _lr.status_code == 200:
            _found = []
            for _mm in _lr.json().get("models", []):
                _nm = str(_mm.get("name", "")).replace("models/", "")
                _low = _nm.lower()
                if ("generateContent" in (_mm.get("supportedGenerationMethods") or [])) and "flash" in _low \
                        and not any(_x in _low for _x in ("image", "tts", "live", "audio", "embed", "robotics", "computer")):
                    _found.append(_nm)
            # lite wale baad me, baaki naya (bada naam) pehle
            _found.sort(key=lambda _n: ("lite" in _n.lower(), _n), reverse=False)
            _nolite = sorted([_n for _n in _found if "lite" not in _n.lower()], reverse=True)
            _lite = sorted([_n for _n in _found if "lite" in _n.lower()], reverse=True)
            _models = [_n for _n in (_nolite + _lite)] + [_m0 for _m0 in _models if _m0 not in _found]
    except Exception:
        pass
    for _model in _models:
        _tried.append(_model)
        try:
            _r = _rq.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{_model}:generateContent",
                headers={"x-goog-api-key": _key, "Content-Type": "application/json"},
                json=_body, timeout=120,
            )
        except Exception as _e:
            _last = f"Gemini से connect नहीं हो पाया: {_e}"
            continue
        if _r.status_code == 200:
            try:
                _parts = _r.json()["candidates"][0]["content"]["parts"]
                _txt = "".join(_pt.get("text", "") for _pt in _parts)
                _a, _b2 = _txt.find("{"), _txt.rfind("}")
                if _a < 0 or _b2 <= _a:
                    return None, "Image से कोई table नहीं पढ़ी जा सकी।"
                return list(_json.loads(_txt[_a:_b2 + 1]).get("rows", [])), None
            except Exception as _e:
                return None, f"Gemini का जवाब समझ नहीं आया: {_e}"
        if _r.status_code == 404:
            _last = "Gemini का कोई model नहीं मिला (आज़माए: " + ", ".join(_tried[:6]) + ") — GEMINI_API_KEY जाँचें या GEMINI_OCR_MODELS में सही नाम लिखें।"
            continue          # agla model try karo
        if _r.status_code == 429:
            _last = "Gemini की free limit (प्रति मिनट/दिन) अभी पूरी हो गई — थोड़ी देर बाद दोबारा कोशिश करें।"
            continue          # ho sakta hai is model ki free limit na ho, agla try karo
        if _r.status_code in (400, 401, 403):
            return None, f"Gemini key/request में समस्या ({_r.status_code}): {_r.text[:200]}"
        _last = f"Gemini error {_r.status_code}: {_r.text[:200]}"
    return None, _last


F7_OCR_MODEL = "claude-sonnet-5-5"   # ✏️ image padhne wala model


def _p7_f7_ocr_image(data_url, n_papers):
    """F7 ki image (marks sheet ki photo/screenshot) se CCE-1/2/3 ke numbers padhta hai (Claude vision).
    Return: (rows, error). rows = [{"s_no": "1", "roll": "25360001", "papers": [[c1,c2,c3], ...]}, ...]"""
    import re as _re, json as _json
    _prompt = (
        "This image is a marks sheet / CCE list for college students. The table normally has columns: S. No., Roll No., "
        f"then for each Paper (Paper-1, Paper-2 ...) four columns CCE-1, CCE-2, CCE-3, Total, and finally a Master Total. "
        f"There are at most {int(n_papers)} papers. Some images may show only CCE-1/2/3 without the Total columns, or may show only one paper.\n"
        "Read EVERY student row. For each row return the S. No., the Roll No. (or ID printed in that column) and, for each paper in order, "
        "ONLY the three CCE marks (CCE-1, CCE-2, CCE-3). Do NOT return the Total or Master Total columns.\n"
        "Rules: marks are numbers (may have a decimal point) or the text AB for absent. If a cell is empty or you cannot read it with certainty, use an empty string \"\" - never guess or calculate.\n"
        "Return ONLY valid JSON, no markdown, in exactly this shape:\n"
        '{"rows":[{"s_no":"1","roll":"25360001","papers":[["15","12","13"],["11","14","AB"]]}]}'
    )
    if _p7_gemini_key():
        return _p7_gemini_rows(data_url, _prompt)   # 🆓 free Gemini
    _key = None
    try:
        _key = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        _key = None
    _key = _key or os.environ.get("ANTHROPIC_API_KEY")
    if not _key:
        return None, "Image पढ़ने के लिए Streamlit Secrets में GEMINI_API_KEY (free) जोड़ें — aistudio.google.com से मिलती है।"
    try:
        import anthropic
    except Exception:
        return None, "'anthropic' package install नहीं है — requirements.txt में anthropic जोड़ें।"
    _m = _re.match(r"data:(image/[A-Za-z0-9.+-]+);base64,(.*)", str(data_url), _re.S)
    if not _m:
        return None, "Image पढ़ने लायक format में नहीं मिली।"
    try:
        _client = anthropic.Anthropic(api_key=_key)
        _resp = _client.messages.create(
            model=F7_OCR_MODEL, max_tokens=8000,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": _m.group(1), "data": _m.group(2)}},
                {"type": "text", "text": _prompt},
            ]}],
        )
        _txt = "".join(getattr(_b, "text", "") for _b in _resp.content if getattr(_b, "type", "") == "text")
        _a, _b2 = _txt.find("{"), _txt.rfind("}")
        if _a < 0 or _b2 <= _a:
            return None, "Image से कोई table नहीं पढ़ी जा सकी।"
        _data = _json.loads(_txt[_a:_b2 + 1])
        return list(_data.get("rows", [])), None
    except Exception as _e:
        return None, f"Image पढ़ने में समस्या: {_e}"


# ==========================================================
# ⚙️ स्टेप 1: पेज का लेआउट सेट करें और डिफ़ॉल्ट थीम्स बनाएं
# ==========================================================
st.set_page_config(layout="wide", page_title="Permanent Shared Live Database")

# ==========================================================
# 📸 P1 APPLICANT PHOTO — (1) Photo Upload   (2) Camera se photo
#    • Computer par: QR dikhta hai -> Google Lens / phone camera se scan -> phone me camera page khulta hai
#      -> photo kheench kar "Computer par bhejein" -> photo P1 form me apne aap lag jati hai.
#    • Phone par (P1 seedha phone se chalaya): QR nahi banta, phone ka camera seedha khulta hai.
#    Photo server ke chhote folder `p1_cam_inbox` me sirf kuch minute rakhi jati hai, fir hat jati hai.
# ==========================================================
_P1C_TTL = 20 * 60      # QR / token 20 minute chalta hai


def _p1c_dir():
    try:
        _b = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _b = os.getcwd()
    _d = os.path.join(_b, "p1_cam_inbox")
    os.makedirs(_d, exist_ok=True)
    return _d


def _p1c_valid_token(tok):
    return bool(tok) and re.fullmatch(r"[A-Za-z0-9_-]{8,40}", str(tok)) is not None


def p1_photo_prepare(file_bytes, as_bytes=False):
    """Photo ko seedha karke (EXIF) PASSPORT SIZE (35 x 45 mm = 7:9, 413 x 531 px) me crop + resize karke JPEG banata hai.
    Crop beech se hota hai, thoda upar ki taraf (chehra upar hota hai). Return: data-URL (ya bytes). Fail -> ''/None."""
    try:
        from PIL import Image, ImageOps
        _im = ImageOps.exif_transpose(Image.open(io.BytesIO(file_bytes))).convert("RGB")
        _im = ImageOps.fit(_im, (413, 531), method=Image.LANCZOS, centering=(0.5, 0.4))
        _buf = io.BytesIO()
        _im.save(_buf, format="JPEG", quality=85, optimize=True)
        _raw = _buf.getvalue()
        if as_bytes:
            return _raw
        return "data:image/jpeg;base64," + base64.b64encode(_raw).decode()
    except Exception:
        return None if as_bytes else ""


def p1_photo_original(file_bytes):
    """Photo ko sirf seedha (EXIF) aur chhota karta hai — crop nahi, taaki baad me apne hisaab se set ho sake."""
    try:
        from PIL import Image, ImageOps
        _im = ImageOps.exif_transpose(Image.open(io.BytesIO(file_bytes))).convert("RGB")
        _im.thumbnail((1400, 1400))
        _buf = io.BytesIO()
        _im.save(_buf, format="JPEG", quality=92)
        return _buf.getvalue()
    except Exception:
        return None


def p1_photo_set(file_bytes):
    """Nayi photo: original sambhal kar rakho aur pehle auto passport crop lagao."""
    _orig = p1_photo_original(file_bytes)
    _url = p1_photo_prepare(_orig) if _orig else ""
    if _url:
        st.session_state["p1_photo_orig"] = _orig
        st.session_state["p1_photo_url"] = _url
        st.session_state["p1_edit_ver"] = st.session_state.get("p1_edit_ver", 0) + 1     # sliders reset
    return _url


def p1_photo_crop4(orig, pts, turn=0):
    """4 bindu (0-1) wala hissa seedha karke passport size (413 x 531) photo -> data-URL.
    Chuna hua aakar passport se kaafi alag ho to photo khinchti nahi, kinare safed rehte hain."""
    from PIL import Image
    import numpy as np
    _im = Image.open(io.BytesIO(orig)).convert("RGB")
    if turn:
        _im = _im.rotate(-int(turn), expand=True)
    _w, _h = _im.size
    _src = [(min(max(float(a), 0), 1) * _w, min(max(float(b), 0), 1) * _h) for a, b in pts]
    _d = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    _W = max(20, int((_d(_src[0], _src[1]) + _d(_src[3], _src[2])) / 2))
    _H = max(20, int((_d(_src[0], _src[3]) + _d(_src[1], _src[2])) / 2))
    _A, _B = [], []
    for (x, y), (u, v) in zip([(0, 0), (_W, 0), (_W, _H), (0, _H)], _src):
        _A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        _B += [u, v]
    _co = np.linalg.solve(np.array(_A, float), np.array(_B, float))
    _cut = _im.transform((_W, _H), getattr(Image, "Transform", Image).PERSPECTIVE, tuple(_co),
                         getattr(Image, "Resampling", Image).BICUBIC)
    if 0.9 <= (_W / _H) / (413 / 531) <= 1.1:
        _out = _cut.resize((413, 531), Image.LANCZOS)
    else:
        _k = min(413 / _W, 531 / _H)
        _cut = _cut.resize((max(1, int(_W * _k)), max(1, int(_H * _k))), Image.LANCZOS)
        _out = Image.new("RGB", (413, 531), "white")
        _out.paste(_cut, ((413 - _cut.width) // 2, (531 - _cut.height) // 2))
    _buf = io.BytesIO()
    _out.save(_buf, format="JPEG", quality=85, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(_buf.getvalue()).decode()


_P1X_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8">
<style>
body{margin:0;font-family:Segoe UI,Roboto,sans-serif;color:#0F2A4A;font-size:14px}
.bar{display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap}
button{border:1px solid #0F2A4A;background:#fff;color:#0F2A4A;border-radius:8px;padding:8px 16px;font-size:16px;font-weight:700;cursor:pointer}
button.go{background:#0F2A4A;color:#fff}
#box{max-height:460px;overflow:auto;border:1px solid #ccd}
canvas{display:block;touch-action:none;cursor:crosshair}
p{margin:6px 0}
</style></head><body>
<div class="bar"><button id="plus">➕</button><button id="minus">➖</button><button id="rot">↻ घुमाएँ</button><button id="reset">⟲ Reset</button><button class="go" id="go">✂️ Crop करें</button></div>
<div id="box"><canvas id="cv"></canvas></div>
<p>चारों <b>पीले बिन्दु</b> mouse से पकड़कर फोटो के चार कोनों पर रखें, फिर <b>Crop करें</b> दबाएँ।</p>
<script>
function msg(type, data){ window.parent.postMessage(Object.assign({isStreamlitMessage:true, type:type}, data), "*"); }
function fit(){ msg("streamlit:setFrameHeight", {height:Math.max(document.body.scrollHeight + 8, 120)}); }
var $ = function(i){ return document.getElementById(i); };
var cv = $("cv"), cx = cv.getContext("2d"), img = null, src = "", view = null, turn = 0, zoom = 1, drag = -1, count = 0;
function start(){ return [[.05,.05],[.95,.05],[.95,.95],[.05,.95]]; }
var pts = start();
function build(){
  var side = turn % 180 !== 0, w = side ? img.height : img.width, h = side ? img.width : img.height;
  view = document.createElement("canvas"); view.width = w; view.height = h;
  var c = view.getContext("2d");
  c.translate(w/2, h/2); c.rotate(turn*Math.PI/180); c.drawImage(img, -img.width/2, -img.height/2);
  size();
}
function size(){
  if(!view) return;
  var bw = Math.min(document.body.clientWidth - 4 || 400, 440 * view.width / view.height);
  cv.width = Math.round(bw * zoom); cv.height = Math.round(cv.width * view.height / view.width);
  draw(); fit();
}
function draw(){
  cx.drawImage(view, 0, 0, cv.width, cv.height);
  cx.lineWidth = 2; cx.strokeStyle = "#FFC107"; cx.beginPath();
  pts.forEach(function(p, i){ cx[i ? "lineTo" : "moveTo"](p[0]*cv.width, p[1]*cv.height); });
  cx.closePath(); cx.stroke();
  pts.forEach(function(p){ cx.beginPath(); cx.arc(p[0]*cv.width, p[1]*cv.height, 9, 0, 7); cx.fillStyle = "rgba(255,193,7,.6)"; cx.fill(); cx.stroke(); });
}
function pos(e){ var b = cv.getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX-b.left)/b.width)), Math.min(1, Math.max(0, (e.clientY-b.top)/b.height))]; }
cv.addEventListener("pointerdown", function(e){
  var q = pos(e), best = 1e9;
  pts.forEach(function(p, i){ var d = Math.hypot((p[0]-q[0])*cv.width, (p[1]-q[1])*cv.height); if(d < best){ best = d; drag = i; } });
  if(best > 45){ drag = -1; return; }
  cv.setPointerCapture(e.pointerId);
});
cv.addEventListener("pointermove", function(e){ if(drag >= 0){ pts[drag] = pos(e); draw(); } });
cv.addEventListener("pointerup", function(){ drag = -1; });
cv.addEventListener("pointercancel", function(){ drag = -1; });
$("plus").onclick = function(){ zoom = Math.min(4, zoom * 1.25); size(); };
$("minus").onclick = function(){ zoom = Math.max(0.5, zoom / 1.25); size(); };
$("rot").onclick = function(){ if(!img) return; turn = (turn + 90) % 360; pts = start(); build(); };
$("reset").onclick = function(){ if(!img) return; turn = 0; zoom = 1; pts = start(); build(); };
$("go").onclick = function(){ count += 1; msg("streamlit:setComponentValue", {value:{pts:pts, turn:turn, n:count}, dataType:"json"}); };
window.addEventListener("message", function(e){
  if(!e.data || e.data.type !== "streamlit:render") return;
  var u = e.data.args.image;
  if(u && u !== src){ src = u; var im = new Image(); im.onload = function(){ img = im; build(); }; im.src = u; }
  else { fit(); }
});
msg("streamlit:componentReady", {apiVersion:1});
fit();
</script></body></html>"""


def _p1x_component():
    _d = os.path.join(_p1c_dir(), "_component_crop4")
    os.makedirs(_d, exist_ok=True)
    with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
        _fh.write(_P1X_HTML)
    return components.declare_component("p1_crop4", path=_d)


def p1_photo_editor(kf):
    """✂️ P1 photo ko 4 bindu se Crop karna."""
    _orig = st.session_state.get("p1_photo_orig")
    if not _orig:
        return
    _v = st.session_state.get("p1_edit_ver", 0)
    with st.expander("✂️ फोटो Crop / Set करें", expanded=True):
        _val = _p1x_component()(image="data:image/jpeg;base64," + base64.b64encode(_orig).decode(),
                                key=kf(f"crop4_{_v}"), default=None)
        if isinstance(_val, dict) and len(_val.get("pts") or []) == 4:
            try:
                st.session_state["p1_photo_url"] = p1_photo_crop4(_orig, _val["pts"], _val.get("turn", 0))
            except Exception:
                st.warning("चारों बिन्दु अलग-अलग कोनों पर रखकर दोबारा Crop करें।")


def p3_photo_bytes(photo_val):
    """Photo column ki value (data-URL) -> raw image bytes. Khali / kharab ho to None."""
    try:
        _m = re.match(r"data:image/[A-Za-z0-9.+-]+;base64,(.*)", str(photo_val or ""), re.S)
        return base64.b64decode(_m.group(1)) if _m else None
    except Exception:
        return None


def p3_photo_process(src_bytes, rotate=0, mode="none", crop=(0, 0, 0, 0)):
    """P3 photo edit: rotate + (bina crop / manual crop / passport-size auto) -> (data-URL, error).
    mode: 'none' = poori photo jaisi hai waisi (sirf bahut badi ho to chhoti), 'manual' = crop = (left, right, top, bottom) %,
          'passport' = 7:9 passport size me beech se (thoda upar) kaatna."""
    try:
        from PIL import Image, ImageOps
        _im = ImageOps.exif_transpose(Image.open(io.BytesIO(src_bytes))).convert("RGB")
        if rotate:
            _im = _im.rotate(-int(rotate), expand=True)          # clockwise
        _w, _h = _im.size
        if mode == "manual":
            _l, _r, _t, _b = [min(max(float(v), 0.0), 90.0) for v in crop]
            _x0, _x1 = int(_w * _l / 100.0), int(_w * (1 - _r / 100.0))
            _y0, _y1 = int(_h * _t / 100.0), int(_h * (1 - _b / 100.0))
            if _x1 - _x0 < 20 or _y1 - _y0 < 20:
                return "", "Crop ka hissa bahut chhota hai — sliders kam karein।"
            _im = _im.crop((_x0, _y0, _x1, _y1))
        elif mode == "passport":
            _im = ImageOps.fit(_im, (413, 531), method=Image.LANCZOS, centering=(0.5, 0.4))
        _im.thumbnail((900, 1100))
        _buf = io.BytesIO()
        _im.save(_buf, format="JPEG", quality=88, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(_buf.getvalue()).decode(), None
    except Exception as _e:
        return "", f"Photo process nahi ho payi: {_e}"


def p1_cam_new_token():
    import secrets as _sec
    _d = _p1c_dir()
    _now = time.time()
    for _fn in os.listdir(_d):                       # purani (expire) files saaf
        _fp = os.path.join(_d, _fn)
        try:
            if _now - os.path.getmtime(_fp) > _P1C_TTL:
                os.remove(_fp)
        except Exception:
            pass
    _tok = _sec.token_urlsafe(9)
    with open(os.path.join(_d, _tok + ".pending"), "w") as _fh:
        _fh.write(str(_now))
    return _tok


def p1_cam_token_ok(tok):
    if not _p1c_valid_token(tok):
        return False
    _d = _p1c_dir()
    for _ext in (".pending", ".jpg"):
        _fp = os.path.join(_d, str(tok) + _ext)
        try:
            if os.path.exists(_fp) and time.time() - os.path.getmtime(_fp) <= _P1C_TTL:
                return True
        except Exception:
            pass
    return False


def p1_cam_save(tok, file_bytes):
    """Phone se aayi photo ko token ke naam se rakhta hai. Return: True/False."""
    if not p1_cam_token_ok(tok) or not file_bytes or len(file_bytes) > 25 * 1024 * 1024:
        return False
    _raw = p1_photo_original(file_bytes)
    if not _raw:
        return False
    _d = _p1c_dir()
    _tmp = os.path.join(_d, str(tok) + ".tmp")
    with open(_tmp, "wb") as _fh:
        _fh.write(_raw)
    os.replace(_tmp, os.path.join(_d, str(tok) + ".jpg"))
    return True


def p1_cam_fetch(tok):
    """Desktop: phone se photo aa gayi ho to data-URL lautata hai (aur server se hata deta hai), nahi to ''."""
    if not _p1c_valid_token(tok):
        return ""
    _d = _p1c_dir()
    _fp = os.path.join(_d, str(tok) + ".jpg")
    if not os.path.exists(_fp):
        return ""
    try:
        with open(_fp, "rb") as _fh:
            _raw = _fh.read()
        for _ext in (".jpg", ".pending"):
            try:
                os.remove(os.path.join(_d, str(tok) + _ext))
            except Exception:
                pass
        return "data:image/jpeg;base64," + base64.b64encode(_raw).decode()
    except Exception:
        return ""


def p1_is_mobile():
    """True = phone/tablet, False = computer, None = pata nahi chala."""
    try:
        _ua = str(st.context.headers.get("User-Agent", "")).lower()
    except Exception:
        return None
    if not _ua:
        return None
    return bool(re.search(r"android|iphone|ipod|mobile|opera mini|iemobile", _ua))


def p1_app_base_url():
    """App ka public URL (QR ke liye). Streamlit Cloud par apne aap sahi aata hai."""
    try:
        _h = st.context.headers
        _host = str(_h.get("X-Forwarded-Host") or _h.get("Host") or "").split(",")[0].strip()
        _proto = str(_h.get("X-Forwarded-Proto") or "").split(",")[0].strip()
        if not _proto:
            _proto = "http" if re.match(r"(localhost|127\.|0\.0\.0\.0|192\.168\.|10\.)", _host) else "https"
        if _host:
            return f"{_proto}://{_host}"
    except Exception:
        pass
    return ""


def p1_qr_png(url):
    """URL ka QR (PNG bytes). `qrcode` package na ho to None."""
    try:
        import qrcode
        _qr = qrcode.QRCode(box_size=8, border=2, error_correction=qrcode.constants.ERROR_CORRECT_M)
        _qr.add_data(url)
        _qr.make(fit=True)
        _img = _qr.make_image(fill_color="black", back_color="white").convert("RGB")
        _buf = io.BytesIO()
        _img.save(_buf, format="PNG")
        return _buf.getvalue()
    except Exception:
        return None


_P1C_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{margin:0;font-family:-apple-system,Segoe UI,Roboto,sans-serif;color:#0F2A4A}
.row{display:flex;gap:10px}
.btn{flex:1;display:block;text-align:center;padding:16px 8px;border-radius:12px;font-size:16px;font-weight:700;
     background:#0F2A4A;color:#fff;cursor:pointer;-webkit-tap-highlight-color:transparent}
.btn.front{background:#C9973F}
.btn:active{opacity:.8}
input{display:none}
#msg{margin:10px 0 4px;font-size:13px;color:#555}
#pv{display:none;max-width:100%;max-height:300px;border-radius:10px;border:2px solid #C9973F;margin-top:6px}
</style></head><body>
<div class="row">
  <label class="btn">📷 पीछे वाला कैमरा<input id="b" type="file" accept="image/*" capture="environment"></label>
  <label class="btn front">🤳 सामने वाला (Selfie)<input id="f" type="file" accept="image/*" capture="user"></label>
</div>
<div id="msg">ऊपर के बटन से कैमरा चुनें — फोन का कैमरा खुलेगा।</div>
<img id="pv" alt="">
<script>
function send(type, data){ window.parent.postMessage(Object.assign({isStreamlitMessage:true, type:type}, data), "*"); }
function height(h){ send("streamlit:setFrameHeight", {height:h}); }
send("streamlit:componentReady", {apiVersion:1});
height(120);
var counter = 0;
function done(canvas){
  var url = canvas.toDataURL("image/jpeg", 0.85);
  var pv = document.getElementById("pv");
  pv.src = url; pv.style.display = "block";
  document.getElementById("msg").textContent = "✅ फोटो ली गई। दूसरी लेनी हो तो ऊपर के बटन फिर दबाएँ।";
  height(document.body.scrollHeight + 340);
  counter += 1;
  send("streamlit:setComponentValue", {value:{data:url, n:counter}, dataType:"json"});
}
function draw(src, w, h){
  var sc = Math.min(1, 600/w, 800/h);
  var c = document.createElement("canvas");
  c.width = Math.round(w*sc); c.height = Math.round(h*sc);
  c.getContext("2d").drawImage(src, 0, 0, c.width, c.height);
  done(c);
}
function handle(file){
  if(!file) return;
  document.getElementById("msg").textContent = "⏳ फोटो तैयार हो रही है…";
  if(window.createImageBitmap){
    createImageBitmap(file, {imageOrientation:"from-image"}).then(function(bm){ draw(bm, bm.width, bm.height); })
      .catch(function(){ viaImg(file); });
  } else { viaImg(file); }
}
function viaImg(file){
  var r = new FileReader();
  r.onload = function(){ var im = new Image(); im.onload = function(){ draw(im, im.naturalWidth, im.naturalHeight); }; im.src = r.result; };
  r.readAsDataURL(file);
}
document.getElementById("b").addEventListener("change", function(e){ handle(e.target.files[0]); e.target.value=""; });
document.getElementById("f").addEventListener("change", function(e){ handle(e.target.files[0]); e.target.value=""; });
</script></body></html>"""


def _p1c_component():
    """Chhota custom component (index.html) — phone ke camera ko seedha kholta hai, Back / Selfie dono ke button ke saath."""
    import streamlit.components.v1 as _cmp
    _d = os.path.join(_p1c_dir(), "_component")
    os.makedirs(_d, exist_ok=True)
    _fp = os.path.join(_d, "index.html")
    try:
        _old = open(_fp, encoding="utf-8").read() if os.path.exists(_fp) else ""
    except Exception:
        _old = ""
    if _old != _P1C_HTML:
        with open(_fp, "w", encoding="utf-8") as _fh:
            _fh.write(_P1C_HTML)
    return _cmp.declare_component("p1_cam_capture", path=_d)


def p1_phone_capture(kp, label=""):
    """Phone par 'पीछे वाला' / 'सामने वाला (Selfie)' dono ke button. Button dabate hi us side ka camera khulta hai.
    Return: kheenchi hui photo ke JPEG bytes, ya None."""
    if label:
        st.markdown(f"**{label}**")
    try:
        _val = _p1c_component()(key=kp + "_cam", default=None)
    except Exception as _e:
        st.error(f"Camera component nahi chal paya: {_e}")
        return None
    if isinstance(_val, dict) and str(_val.get("data", "")).startswith("data:image/"):
        try:
            return base64.b64decode(_val["data"].split(",", 1)[1])
        except Exception:
            return None
    return None


def p1_cam_phone_page(tok):
    """QR scan karke phone me khulne wala chhota page — sirf photo kheenchna / chunna aur bhejna."""
    st.markdown(
        "<style>[data-testid='stSidebar'],[data-testid='collapsedControl'],[data-testid='stSidebarCollapsedControl'],"
        "header[data-testid='stHeader']{display:none !important}"
        ".block-container{padding-top:1.2rem !important;max-width:560px !important}</style>",
        unsafe_allow_html=True,
    )
    st.title("📸 Applicant Photo")
    if not p1_cam_token_ok(tok):
        st.error("⚠️ यह QR पुराना / गलत है (या फोटो पहले ही कंप्यूटर पर पहुँच चुकी है)। कंप्यूटर पर नया QR बनाएँ।")
        return
    st.caption("पहले कैमरा चुनें (पीछे वाला / सामने वाला) → फोटो खींचें (चेहरा बीच में, पासपोर्ट साइज़ में अपने आप कटेगी) → '✅ कंप्यूटर पर भेजें' दबाएँ।")
    _src = p1_phone_capture("p1_phone_cam", "📷 आवेदक की फोटो — कैमरा चुनकर खींचें")
    if _src is not None:
        if st.button("✅ कंप्यूटर पर भेजें", type="primary", use_container_width=True, key="p1_phone_cam_send"):
            if p1_cam_save(tok, _src):
                st.success("✅ फोटो कंप्यूटर पर भेज दी गई। अब आप यह पेज बंद कर सकते हैं।")
                st.balloons()
            else:
                st.error("फोटो भेजी नहीं जा सकी — QR पुराना हो गया हो सकता है, कंप्यूटर पर नया QR बनाएँ।")


def p1_photo_camera_ui(kf, gen):
    """P1 ke "Camera se Photo" tab ka andar ka hissa (phone = seedha camera, computer = QR)."""
    _mobile = p1_is_mobile()
    with st.expander("⚙️ डिवाइस गलत पहचाना गया हो तो यहाँ बदलें", expanded=False):
        _m = st.radio("मैं अभी इस पर हूँ:", ["Auto", "📱 Phone", "💻 Computer"], horizontal=True, key=kf("cam_mode"))
    _is_phone = (_m == "📱 Phone") or (_m == "Auto" and bool(_mobile))

    if _is_phone:
        st.caption("📱 नीचे के बटन से कैमरा चुनें (पीछे वाला / सामने वाला) — फोन का कैमरा खुलेगा।")
        _shot = p1_phone_capture(kf("cam_shot") + f"_{gen}", "📷 आवेदक की फोटो — कैमरा चुनकर खींचें")
        if _shot is not None:
            if p1_photo_set(_shot):
                st.rerun()
            st.error("फोटो पढ़ी नहीं जा सकी, दोबारा खींचें।")
        return

    # 💻 Computer: QR
    _tok = st.session_state.get("p1_cam_token")
    if not _tok or not p1_cam_token_ok(_tok):
        _tok = p1_cam_new_token()
        st.session_state["p1_cam_token"] = _tok
    _auto = p1_app_base_url()
    with st.expander("🔗 QR काम न करे तो App का URL जाँचें", expanded=not _auto):
        _base = st.text_input("App का पता (URL)", value=_auto, placeholder="https://aapka-app.streamlit.app", key=kf("cam_base")).strip().rstrip("/")
        st.caption("लोकल (localhost) पर चलाने पर यहाँ कंप्यूटर का नेटवर्क पता डालें, जैसे http://192.168.1.5:8501 (फोन उसी WiFi पर हो)।")
    if not _base:
        st.warning("App का URL पता नहीं चला — ऊपर URL भरें।")
        return
    _url = f"{_base}/?p1cam={_tok}"
    _png = p1_qr_png(_url)
    q1, q2 = st.columns([1, 2])
    if _png:
        q1.image(_png, width=220)
    else:
        q1.warning("QR बनाने के लिए requirements.txt में `qrcode[pil]` जोड़ें। तब तक नीचे का लिंक फोन में खोलें।")
    q2.markdown("**📱 फोन से फोटो लें:**\n\n1. फोन में **Google Lens** (या camera) से यह QR स्कैन करें\n"
                "2. खुले पेज में फोटो खींचकर **'कंप्यूटर पर भेजें'** दबाएँ\n3. फोटो यहाँ अपने आप लग जाएगी")
    q2.code(_url, language=None)

    if hasattr(st, "fragment"):
        @st.fragment(run_every=2)
        def _p1_cam_poll():
            _got = p1_cam_fetch(_tok)
            if _got:
                p1_photo_set(base64.b64decode(_got.split(",", 1)[1]))
                st.rerun()
            st.caption("⏳ फोन से फोटो का इंतज़ार… (हर 2 सेकंड में अपने आप जाँचता है)")
        _p1_cam_poll()
    b1, b2 = st.columns(2)
    if b1.button("🔄 फोटो आ गई? जाँचें", key=kf("cam_check") + f"_{gen}", use_container_width=True):
        _got = p1_cam_fetch(_tok)
        if _got:
            p1_photo_set(base64.b64decode(_got.split(",", 1)[1]))
            st.rerun()
        st.info("अभी फोटो नहीं आई।")
    if b2.button("♻️ नया QR बनाएँ", key=kf("cam_newqr") + f"_{gen}", use_container_width=True):
        st.session_state.pop("p1_cam_token", None)
        st.rerun()


# ==========================================================
# 📱 P2 PHONE SCANNER — QR scan -> phone se form ki photo -> P2 me live
#    Har QR ek "session" hai. Phone ya computer, dono me se koi bhi Logout kare to wo QR band.
#    Photos `p2_scan_inbox` folder me rehti hain; P3 me Save hote hi hata di jati hain.
# ==========================================================
_P2S_IDLE = 30 * 60        # 30 minute tak koi photo na aaye to QR apne aap band
_P2S_MAX = 100             # ek QR se zyada se zyada itni photos


def _p2s_root():
    _d = os.path.join(os.path.dirname(_p1c_dir()), "p2_scan_inbox")
    os.makedirs(_d, exist_ok=True)
    return _d


def _p2s_dir(tok):
    return os.path.join(_p2s_root(), str(tok))


def p2s_new():
    import secrets as _sec, shutil as _sh
    for _n in os.listdir(_p2s_root()):                  # 2 ghante se purana data saaf
        _p = os.path.join(_p2s_root(), _n)
        try:
            if time.time() - os.path.getmtime(_p) > 2 * 60 * 60:
                _sh.rmtree(_p)
        except Exception:
            pass
    _tok = _sec.token_urlsafe(16)
    os.makedirs(_p2s_dir(_tok))
    open(os.path.join(_p2s_dir(_tok), "active"), "w").close()
    return _tok


def p2s_active(tok):
    if not _p1c_valid_token(tok):
        return False
    try:
        return time.time() - os.path.getmtime(os.path.join(_p2s_dir(tok), "active")) <= _P2S_IDLE
    except OSError:
        return False


def p2s_close(tok):
    """Logout: QR hamesha ke liye band. Aa chuki photos bani rehti hain."""
    if _p1c_valid_token(tok):
        try:
            os.remove(os.path.join(_p2s_dir(tok), "active"))
        except OSError:
            pass


P2_INBOX = "p2_inbox"          # photo yahan tab tak rehti hai jab tak delete ya P3 me save na ho
P2_BATCH = 5                   # ek baar me itne form padhe jaate hain


def p2_inbox_add(raw):
    from PIL import Image, ImageOps
    os.makedirs(P2_INBOX, exist_ok=True)
    _im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    _im.thumbnail((2400, 2400))
    _final = os.path.join(P2_INBOX, f"{time.time_ns()}.jpg")
    _im.save(_final + ".tmp", format="JPEG", quality=88)
    os.replace(_final + ".tmp", _final)


def p2s_files(tok=None):
    if not os.path.isdir(P2_INBOX):
        return []
    return sorted(os.path.join(P2_INBOX, _n) for _n in os.listdir(P2_INBOX) if _n.endswith(".jpg"))


def p2s_clear(tok):
    for _p in p2s_files(tok):
        try:
            os.remove(_p)
        except OSError:
            pass


def p2s_a4(img, pts):
    """4 kone (0-1 me: upar-baayan, upar-daayan, neeche-daayan, neeche-baayan) wala hissa seedha karke A4 (200 dpi) banata hai."""
    from PIL import Image
    import numpy as np
    _w, _h = img.size
    _src = [(min(max(float(x), 0), 1) * _w, min(max(float(y), 0), 1) * _h) for x, y in pts]
    _d = lambda a, b: ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5
    _wide = _d(_src[0], _src[1]) + _d(_src[3], _src[2]) > _d(_src[0], _src[3]) + _d(_src[1], _src[2])
    _W, _H = (2339, 1654) if _wide else (1654, 2339)
    _A, _B = [], []
    for (x, y), (u, v) in zip([(0, 0), (_W, 0), (_W, _H), (0, _H)], _src):
        _A += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        _B += [u, v]
    _co = np.linalg.solve(np.array(_A, float), np.array(_B, float))
    _persp = getattr(Image, "Transform", Image).PERSPECTIVE
    return img.transform((_W, _H), _persp, tuple(_co), getattr(Image, "Resampling", Image).BICUBIC)


def p2s_save(tok, file_bytes, pts=None):
    if not p2s_active(tok) or not file_bytes or len(file_bytes) > 25 * 1024 * 1024:
        return False
    if len(p2s_files(tok)) >= _P2S_MAX:
        return False
    try:
        from PIL import Image, ImageOps
        _im = ImageOps.exif_transpose(Image.open(io.BytesIO(file_bytes))).convert("RGB")
        if pts:
            _im = p2s_a4(_im, pts)
        _buf = io.BytesIO()
        _im.save(_buf, format="JPEG", quality=92)
        p2_inbox_add(_buf.getvalue())
        os.utime(os.path.join(_p2s_dir(tok), "active"))
        return True
    except Exception:
        return False


_P2S_HTML = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{margin:0;padding:2px;font-family:-apple-system,Segoe UI,Roboto,sans-serif;color:#0F2A4A}
.btn{display:flex;align-items:center;justify-content:center;gap:10px;box-sizing:border-box;width:100%;min-height:68px;padding:12px;margin:0 0 14px;border:0;border-radius:18px;font:800 20px -apple-system,Segoe UI,Roboto,sans-serif;background:#0F2A4A;color:#fff;box-shadow:0 6px 16px rgba(15,42,74,.22);-webkit-tap-highlight-color:transparent;touch-action:manipulation}
.btn:active{transform:scale(.97);opacity:.85}
#cam{flex-direction:column;min-height:190px;font-size:23px;background:linear-gradient(145deg,#0F2A4A,#1D5A94);border-bottom:6px solid #C9973F}
#cam i{font-style:normal;font-size:62px;line-height:1}
#send{min-height:82px;font-size:22px;background:linear-gradient(145deg,#1E9E57,#146C3A)}
.row{display:flex;gap:12px}
.row .btn{flex:1;font-size:18px;box-shadow:none}
#auto{background:#FFF3D6;color:#7A5200;border:2px solid #E3B64F}
.del{background:#FDECEC;color:#B02A2A;border:2px solid #F2B8B8}
input{display:none}
#edit{display:none}
canvas{display:block;width:100%;touch-action:none;margin-bottom:14px;border-radius:14px}
p{margin:0 0 10px;font-size:16px;line-height:1.4;text-align:center}
</style></head><body>
<label class="btn" id="cam"><i>📷</i>फॉर्म की फोटो खींचें<input id="file" type="file" accept="image/*" capture="environment"></label>
<div id="edit">
<p>👆 चारों <b>पीले गोले</b> ऊँगली से फॉर्म के चार कोनों पर रखें</p>
<p id="st"></p>
<canvas id="cv"></canvas>
<button class="btn" id="send">📤 PC में भेजें</button>
<div class="row">
<button class="btn" id="auto">✨ Auto Crop</button>
<button class="btn del" id="del">🗑️ दोबारा खींचें</button>
</div>
</div>
<script>
function msg(type, data){ window.parent.postMessage(Object.assign({isStreamlitMessage:true, type:type}, data), "*"); }
function fit(){ msg("streamlit:setFrameHeight", {height:Math.max(document.body.scrollHeight + 8, 90)}); }
var $ = function(i){ return document.getElementById(i); };
var cv = $("cv"), cx = cv.getContext("2d"), photo = null, pts = null, drag = -1, count = 0;
function start(){ return [[.06,.06],[.94,.06],[.94,.94],[.06,.94]]; }
// ✨ AUTO CROP: safed kagaz ko pehchan kar 4 kone khud lagata hai
function detect(src){
  var W = 360, H = Math.round(W*src.height/src.width), N = W*H;
  var c = document.createElement("canvas"); c.width = W; c.height = H;
  var x = c.getContext("2d"); x.drawImage(src, 0, 0, W, H);
  var d = x.getImageData(0, 0, W, H).data, g = new Uint8Array(N), hist = new Array(256).fill(0), i, t;
  for(i = 0; i < N; i++){ g[i] = Math.min(d[4*i], d[4*i+1], d[4*i+2]); hist[g[i]]++; }
  var sum = 0, sb = 0, wb = 0, best = 0, th = 128;
  for(t = 0; t < 256; t++) sum += t*hist[t];
  for(t = 0; t < 256; t++){
    wb += hist[t]; if(!wb || wb === N) continue;
    sb += t*hist[t];
    var diff = sb/wb - (sum-sb)/(N-wb), v = wb*(N-wb)*diff*diff;
    if(v > best){ best = v; th = t; }
  }
  var tries = [th, th*1.15, th*0.85, th*1.3, th*0.7];
  for(var k = 0; k < tries.length; k++){ var q = quad(g, W, H, tries[k]); if(q) return q; }
  return null;
}
function quad(g, W, H, th){
  var N = W*H, m = new Uint8Array(N), e = new Uint8Array(N), seen = new Uint8Array(N), i, x, y, E = 2;
  for(i = 0; i < N; i++) m[i] = g[i] > th ? 1 : 0;
  for(y = E; y < H-E; y++) for(x = E; x < W-E; x++){
    i = y*W+x;
    e[i] = m[i] & m[i-E] & m[i+E] & m[i-E*W] & m[i+E*W];
  }
  var top = null, stack = new Int32Array(N);
  for(var s = 0; s < N; s++){
    if(!e[s] || seen[s]) continue;
    var n = 0, sp = 0, a = [1e9,0,0], b = [-1e9,0,0], cc = [-1e9,0,0], dd = [1e9,0,0];
    stack[sp++] = s; seen[s] = 1;
    while(sp){
      var p = stack[--sp]; x = p % W; y = (p - x)/W; n++;
      if(x+y < a[0]) a = [x+y,x,y];
      if(x-y > b[0]) b = [x-y,x,y];
      if(x+y > cc[0]) cc = [x+y,x,y];
      if(x-y < dd[0]) dd = [x-y,x,y];
      [x>0 ? p-1 : -1, x<W-1 ? p+1 : -1, p-W, p+W].forEach(function(j){
        if(j >= 0 && j < N && e[j] && !seen[j]){ seen[j] = 1; stack[sp++] = j; }
      });
    }
    if(!top || n > top.n) top = {n:n, c:[a,b,cc,dd]};
  }
  if(!top) return null;
  var c = top.c.map(function(v){ return [v[1], v[2]]; }), area = 0;
  for(i = 0; i < 4; i++){ var u = c[i], w = c[(i+1)%4]; area += u[0]*w[1] - w[0]*u[1]; }
  area = Math.abs(area)/2;
  if(area < 0.15*N || area > 0.93*N || top.n/area < 0.7 || top.n/area > 1.25) return null;
  var out = [[-E,-E],[E,-E],[E,E],[-E,E]];
  return c.map(function(v, j){ return [Math.min(1, Math.max(0, (v[0]+out[j][0])/W)), Math.min(1, Math.max(0, (v[1]+out[j][1])/H))]; });
}
function autoCrop(){
  var q = null;
  try{ q = detect(photo); }catch(err){}
  pts = q || start();
  $("st").textContent = q ? "✅ कोने अपने आप लग गए — जाँचकर नीचे 'भेजें' दबाएँ।" : "⚠️ कोने पहचान में नहीं आए — पीले गोले हाथ से रखें।";
  draw(); fit();
}
function draw(){
  var w = cv.width, h = cv.height, r = w * 0.045;
  cx.drawImage(photo, 0, 0, w, h);
  cx.lineWidth = w * 0.008; cx.strokeStyle = "#FFC107"; cx.beginPath();
  pts.forEach(function(p, i){ cx[i ? "lineTo" : "moveTo"](p[0]*w, p[1]*h); });
  cx.closePath(); cx.stroke();
  pts.forEach(function(p){ cx.beginPath(); cx.arc(p[0]*w, p[1]*h, r, 0, 7); cx.fillStyle = "rgba(255,193,7,.45)"; cx.fill(); cx.stroke(); });
}
function pos(e){ var b = cv.getBoundingClientRect(); return [Math.min(1, Math.max(0, (e.clientX-b.left)/b.width)), Math.min(1, Math.max(0, (e.clientY-b.top)/b.height))]; }
cv.addEventListener("pointerdown", function(e){
  var q = pos(e), best = 1e9;
  pts.forEach(function(p, i){ var d = Math.hypot(p[0]-q[0], (p[1]-q[1])*cv.height/cv.width); if(d < best){ best = d; drag = i; } });
  if(best > 0.18){ drag = -1; return; }
  cv.setPointerCapture(e.pointerId);
});
cv.addEventListener("pointermove", function(e){ if(drag >= 0){ pts[drag] = pos(e); draw(); } });
cv.addEventListener("pointerup", function(){ drag = -1; });
cv.addEventListener("pointercancel", function(){ drag = -1; });
$("file").addEventListener("change", function(e){
  var f = e.target.files[0]; e.target.value = ""; if(!f) return;
  var u = URL.createObjectURL(f), im = new Image();
  im.onload = function(){
    var sc = Math.min(1, 2400/im.naturalWidth, 2400/im.naturalHeight);
    photo = document.createElement("canvas");
    photo.width = Math.round(im.naturalWidth*sc); photo.height = Math.round(im.naturalHeight*sc);
    photo.getContext("2d").drawImage(im, 0, 0, photo.width, photo.height);
    URL.revokeObjectURL(u);
    cv.width = 900; cv.height = Math.round(900*photo.height/photo.width);
    $("edit").style.display = "block"; $("cam").style.display = "none"; autoCrop();
  };
  im.src = u;
});
$("auto").addEventListener("click", autoCrop);
$("del").addEventListener("click", function(){ photo = null; $("edit").style.display = "none"; $("cam").style.display = "block"; fit(); });
$("send").addEventListener("click", function(){
  count += 1;
  msg("streamlit:setComponentValue", {value:{data:photo.toDataURL("image/jpeg", 0.9), pts:pts, n:count}, dataType:"json"});
});
msg("streamlit:componentReady", {apiVersion:1});
fit();
window.addEventListener("message", function(e){ if(e.data && e.data.type === "streamlit:render") fit(); });
window.addEventListener("resize", fit);
if(window.ResizeObserver){ new ResizeObserver(fit).observe(document.body); }
setTimeout(fit, 500); setTimeout(fit, 1500);
</script></body></html>"""


def _p2s_component():
    """P2 ka scanner: camera -> 4 kone set karein -> PC me bhejein / Delete."""
    _d = os.path.join(_p2s_root(), "_component_a4")
    os.makedirs(_d, exist_ok=True)
    with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
        _fh.write(_P2S_HTML)
    return components.declare_component("p2_scan_a4", path=_d)


def p2s_delete(path):
    try:
        os.remove(path)
    except OSError:
        pass


def p2_zoom_view(path):
    """Form ko bada karke dekhne ka viewer: + / − button ya photo par tap; ungli/mouse se sarka kar padhein."""
    with open(path, "rb") as _fh:
        _b64 = base64.b64encode(_fh.read()).decode()
    components.html("""<style>
body{margin:0;font-family:sans-serif}
.bar{display:flex;gap:8px;margin-bottom:8px}
.bar button{flex:1;height:56px;border:0;border-radius:14px;background:#0F2A4A;color:#fff;font-size:20px;font-weight:800;cursor:pointer}
#box{height:620px;overflow:auto;border:2px solid #C5D5EA;border-radius:12px;background:#eef2f7}
#im{display:block;width:100%}
</style>
<div class="bar"><button onclick="z(z0-0.5)">➖ छोटा</button><button onclick="z(1)">पूरा</button><button onclick="z(z0+0.5)">➕ बड़ा</button></div>
<div id="box"><img id="im" src="data:image/jpeg;base64,""" + _b64 + """" onclick="z(z0>=3?1:z0+1)"></div>
<script>
var z0=1;
function z(v){
  var b=document.getElementById("box"),old=z0;
  z0=Math.min(5,Math.max(1,v));
  var cx=(b.scrollLeft+b.clientWidth/2)/old,cy=(b.scrollTop+b.clientHeight/2)/old;
  document.getElementById("im").style.width=(z0*100)+"%";
  b.scrollLeft=cx*z0-b.clientWidth/2; b.scrollTop=cy*z0-b.clientHeight/2;
}
</script>""", height=690)


def p2s_photo_list(tok):
    """Har photo ke saath Bada dekhein aur Delete button (phone aur PC dono par)."""
    for _p in p2s_files(tok):
        _id = os.path.basename(_p)
        _no = _id[-10:-4]
        _open = st.session_state.get("p2_zoom") == _id
        _c1, _c2 = st.columns([1, 2])
        try:
            _c1.image(_p, use_container_width=True)
        except Exception:
            _c1.caption("—")
        _c2.button(f"✖️ Photo {_no} बंद करें" if _open else f"🔍 Photo {_no} बड़ा देखें", key="p2s_zoom_" + _id,
                   use_container_width=True,
                   on_click=lambda v=None if _open else _id: st.session_state.update(p2_zoom=v))
        _c2.button(f"🗑️ Photo {_no} Delete करें", key="p2s_del_" + _id,
                   on_click=p2s_delete, args=(_p,), use_container_width=True)
        if _open:
            p2_zoom_view(_p)


def p2s_phone_page(tok):
    """Phone par khulne wala page: photo kheencho -> apne aap computer par -> Logout."""
    st.markdown(
        "<style>[data-testid='stSidebar'],[data-testid='collapsedControl'],[data-testid='stSidebarCollapsedControl'],"
        "header[data-testid='stHeader']{display:none !important}"
        ".block-container{padding:1rem 1rem 2rem !important;max-width:560px !important}"
        "[data-testid='stAppViewContainer']{background:#F3F6FA}"
        ".scan-head{background:linear-gradient(135deg,#0F2A4A,#1D4A7A);border-bottom:5px solid #C9973F;border-radius:18px;padding:18px;text-align:center;color:#fff}"
        ".scan-head b{display:block;font-size:26px}.scan-head span{font-size:15px;color:#D5E0EE}"
        ".scan-tips{display:flex;gap:8px;margin:12px 0 4px}.scan-tips div{flex:1;background:#fff;border:1px solid #DCE3EC;border-radius:14px;padding:10px 4px;text-align:center;font-size:14px;font-weight:600;color:#0F2A4A;line-height:1.5}"
        ".scan-count{background:#fff;border:2px solid #C5D5EA;border-radius:18px;padding:14px;text-align:center;font-size:17px;font-weight:700;color:#0F2A4A}.scan-count b{font-size:30px;display:block}"
        "[data-testid='stButton'] button{min-height:58px;border-radius:16px}"
        "[data-testid='stButton'] button p{font-size:18px;font-weight:700}"
        ".st-key-p2s_logout{margin-top:28px}"
        ".st-key-p2s_logout button{min-height:64px;background:#fff !important;border:2px solid #C53A48 !important;color:#B02A2A !important}"
        "</style>",
        unsafe_allow_html=True,
    )
    st.markdown('<div class="scan-head"><b>📄 Form Scanner</b><span>फोटो खींचें → PC में भेजें</span></div>', unsafe_allow_html=True)
    if not p2s_active(tok):
        st.success("🔒 यह फोन Logout हो चुका है / QR बंद है। अब इससे कोई फोटो नहीं भेजी जा सकती। यह पेज बंद कर दें।")
        return
    st.markdown('<div class="scan-tips"><div>⬛<br>गहरी सतह</div><div>📐<br>चारों कोने दिखें</div><div>💡<br>परछाईं न पड़े</div></div>', unsafe_allow_html=True)
    _n = st.session_state.setdefault("p2s_shot", 0)
    _val = _p2s_component()(key=f"p2s_cam_{_n}", default=None)
    if isinstance(_val, dict) and str(_val.get("data", "")).startswith("data:image/"):
        try:
            _ok = p2s_save(tok, base64.b64decode(_val["data"].split(",", 1)[1]), _val.get("pts"))
        except Exception:
            _ok = False
        if _ok:
            st.session_state["p2s_shot"] = _n + 1          # camera box agle form ke liye khali
            st.session_state["p2s_msg"] = "✅ A4 scan PC पर पहुँच गया।"
            st.rerun()
        st.error("⚠️ नहीं पहुँचा — दोबारा 'PC में भेजें' दबाएँ।")
    _msg = st.session_state.pop("p2s_msg", None)
    if _msg:
        st.success(_msg)
    st.markdown(f'<div class="scan-count"><b>{len(p2s_files(tok))}</b>कंप्यूटर पर पहुँची फोटो</div>', unsafe_allow_html=True)
    p2s_photo_list(tok)
    if st.button("✅ काम पूरा — Logout", type="primary", use_container_width=True, key="p2s_logout"):
        p2s_close(tok)
        st.rerun()

    @st.fragment(run_every=3)
    def _watch():                                          # computer se logout hua to phone turant band
        if not p2s_active(tok):
            st.rerun()
    _watch()


def p2s_desktop_panel():
    """P2 (computer): QR, live photos, phone ko Logout. Return: P2 ke liye items."""
    with st.container(border=True):
        st.markdown("#### 📱 Phone से Form की फोटो लें (QR)")
        _tok = st.session_state.get("p2s_token")
        if p2s_active(_tok):
            _base = st.text_input("App का पता (URL)", value=p1_app_base_url(), key="p2s_base",
                                  help="localhost पर चला रहे हों तो कंप्यूटर का network पता डालें, जैसे http://192.168.1.5:8501").strip().rstrip("/")
            _c1, _c2 = st.columns([1, 2])
            if _base:
                _url = f"{_base}/?p2scan={_tok}"
                _png = p1_qr_png(_url)
                if _png:
                    _c1.image(_png, width=220)
                else:
                    _c1.warning("requirements.txt में `qrcode[pil]` जोड़ें।")
                _c2.markdown("1. फोन के camera / Google Lens से QR scan करें\n2. एक-एक फॉर्म की फोटो खींचते जाएँ\n3. काम होने पर फोन या यहाँ से Logout करें")
                _c2.code(_url, language=None)
            if st.button("🔒 Phone को Logout करें", key="p2s_kick", use_container_width=True):
                p2s_close(_tok)
                st.rerun()
        else:
            if _tok:
                st.success("🔒 Phone logout हो गया — पुराना QR अब काम नहीं करेगा।")
            if st.button("📱 नया QR बनाएँ", key="p2s_start", use_container_width=True):
                p2s_close(_tok)
                st.session_state["p2s_token"] = p2s_new()
                st.rerun()

        _paths = p2s_files(_tok)
        if _paths:
            st.caption(f"📥 बाकी फोटो: {len(_paths)} (delete या P3 में Save करने तक यहीं रहेंगी)")
            _sure = conf_select("सभी फोटो हटानी हों तो Confirmation चुनें", key="p2s_clear_sure")
            if st.button("🗑️ सभी फोटो हटाएँ", key="p2s_clear", disabled=not _sure):
                p2s_clear(_tok)
                st.rerun()
            p2s_photo_list(_tok)

        if _tok:
            _seen = (p2s_files(_tok), p2s_active(_tok))

            @st.fragment(run_every=2)
            def _poll():
                if (p2s_files(_tok), p2s_active(_tok)) != _seen:
                    st.rerun()
            _poll()

    _items = []
    for _i, _p in enumerate(_paths, 1):
        try:
            with open(_p, "rb") as _fh:
                _items.append({"name": f"Photo {os.path.basename(_p)[-10:-4]}", "bytes": _fh.read(), "mime": "image/jpeg", "id": os.path.basename(_p)})
        except OSError:
            pass
    return _items


# 📲 QR scan karke phone me khulne par: sirf camera page dikhao (login / sidebar / baaki app nahi)
try:
    _p1c_qp = st.query_params.get("p1cam")
except Exception:
    _p1c_qp = None
if _p1c_qp:
    p1_cam_phone_page(str(_p1c_qp))
    st.stop()

# 📱 P2 scanner wala QR: sirf scanner page (login / baaki app nahi)
_p2s_qp = st.query_params.get("p2scan")
if _p2s_qp:
    p2s_phone_page(str(_p2s_qp))
    st.stop()

# ==========================================================
# 🔄 UNIVERSAL UPLOAD CONVERTER: XLS / XLSX  ->  CSV  ->  DataFrame
# Kisi bhi panel me file upload ho: agar Excel (.xls/.xlsx) hai to pehle use
# CSV me convert kiya jata hai, fir bilkul CSV ki tarah hi aage process hota hai.
# ==========================================================
def _clean_raw_table(raw):
    """Khali rows/columns hatao, upar ke title-rows chhodo, sahi header row dhundo."""
    raw = raw.fillna("").astype(str).apply(lambda col: col.str.strip())
    raw = raw.loc[:, (raw != "").any(axis=0)]
    raw = raw.loc[(raw != "").any(axis=1)].reset_index(drop=True)
    if raw.empty:
        return pd.DataFrame()
    counts = (raw != "").sum(axis=1)
    hdr = int(counts[counts >= max(1, counts.max() * 0.5)].index[0])
    header = [h if h else f"Unnamed_{i}" for i, h in enumerate(raw.iloc[hdr].tolist())]
    body = raw.iloc[hdr + 1:].reset_index(drop=True)
    body.columns = header
    return body


def _best_frame(frames):
    """Kai sheets/tables me se sabse zyada data wali chuno."""
    best, best_cells = pd.DataFrame(), 0
    for f in frames:
        cleaned = _clean_raw_table(f)
        cells = cleaned.shape[0] * cleaned.shape[1]
        if cells > best_cells:
            best, best_cells = cleaned, cells
    return best


_UPLOAD_DIAG = {"info": ""}


def _decode_text(raw):
    for enc in ("utf-8-sig", "utf-16", "cp1252", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="ignore"), "latin-1"


def _parse_spreadsheetml(text):
    """Excel 2003 'XML Spreadsheet' (.xls naam se save hui XML file)."""
    import xml.etree.ElementTree as ET
    root = ET.fromstring(text.encode("utf-8"))
    frames = []
    for ws in root.iter():
        if ws.tag.split("}")[-1] != "Worksheet":
            continue
        rows = []
        for row in ws.iter():
            if row.tag.split("}")[-1] != "Row":
                continue
            cells, col = [], 0
            for cell in row:
                if cell.tag.split("}")[-1] != "Cell":
                    continue
                idx = None
                for k, v in cell.attrib.items():
                    if k.split("}")[-1] == "Index":
                        idx = int(v)
                if idx:
                    cells += [""] * (idx - 1 - len(cells))
                data = next((d for d in cell if d.tag.split("}")[-1] == "Data"), None)
                cells.append("".join(data.itertext()) if data is not None else "")
            rows.append(cells)
        if rows:
            width = max(len(r) for r in rows)
            frames.append(pd.DataFrame([r + [""] * (width - len(r)) for r in rows]))
    return frames


def _parse_delimited_text(raw):
    text, enc = _decode_text(raw)
    first = "\n".join(text.splitlines()[:20])
    seps = {"\t": first.count("\t"), ",": first.count(","), ";": first.count(";"), "|": first.count("|")}
    sep = max(seps, key=seps.get)
    df_t = pd.read_csv(io.StringIO(text), sep=sep, engine="python", dtype=str,
                       header=None, on_bad_lines="skip")
    return [df_t]


def convert_excel_to_csv_bytes(uploaded_file):
    """XLS / XLSX (ya asal me HTML / XML / text wali .xls) ko CSV bytes me badalta hai.
    File ka type extension se nahi, andar ke content se pehchana jata hai."""
    raw = uploaded_file.getvalue()
    head = raw[:4096].lstrip()
    head_l = head.lower()
    frames, kind = [], "unknown"
    try:
        if raw[:4] == b"PK\x03\x04":                                   # asli .xlsx
            kind = "xlsx"
            frames = list(pd.read_excel(io.BytesIO(raw), engine="openpyxl", dtype=str,
                                        header=None, sheet_name=None).values())
        elif raw[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":            # asli .xls (Excel 97-2003)
            kind = "xls"
            frames = list(pd.read_excel(io.BytesIO(raw), engine="xlrd", dtype=str,
                                        header=None, sheet_name=None).values())
        elif b"urn:schemas-microsoft-com:office:spreadsheet" in raw[:8192]:   # Excel 2003 XML
            kind = "spreadsheetml-xml"
            frames = _parse_spreadsheetml(_decode_text(raw)[0])
        elif head_l.startswith(b"<") or b"<table" in head_l:          # HTML wali "fake xls"
            kind = "html"
            text = _decode_text(raw)[0]
            for t in pd.read_html(io.StringIO(text)):
                if not isinstance(t.columns, pd.RangeIndex):
                    hdr_row = [str(c[-1] if isinstance(c, tuple) else c) for c in t.columns]
                    t = pd.concat([pd.DataFrame([hdr_row]),
                                   t.set_axis(range(t.shape[1]), axis=1).astype(str)], ignore_index=True)
                frames.append(t)
        else:                                                          # CSV / TSV text
            kind = "text"
            frames = _parse_delimited_text(raw)
    except Exception as parse_err:
        _UPLOAD_DIAG["info"] = f"type={kind}, size={len(raw)} bytes, parse error: {parse_err}"
        raise
    df_x = _best_frame(frames)
    preview = raw[:120].decode("latin-1", errors="replace").replace("\n", " ").replace("\r", " ")
    _UPLOAD_DIAG["info"] = (f"type={kind}, size={len(raw)} bytes, sheets/tables={len(frames)}, "
                            f"rows x cols after cleanup={df_x.shape}, file start: {preview!r}")
    if df_x.empty:
        return b""
    df_x = df_x.replace(r"\s00:00:00$", "", regex=True)
    return df_x.to_csv(index=False).encode("utf-8-sig")


def dataframe_to_excel_bytes(df_out, sheet_name="Sheet1"):
    """DataFrame ko formatted .xlsx (bold header, auto column width, freeze row) bytes me badalta hai."""
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_out.to_excel(writer, index=False, sheet_name=sheet_name[:31])
        ws = writer.sheets[sheet_name[:31]]
        for idx, col_name in enumerate(df_out.columns, start=1):
            head_cell = ws.cell(row=1, column=idx)
            head_cell.font = Font(bold=True)
            head_cell.fill = PatternFill("solid", fgColor="F2F2F2")
            head_cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            longest = max([len(str(col_name))] + [len(str(v)) for v in df_out.iloc[:, idx - 1].head(500)])
            ws.column_dimensions[get_column_letter(idx)].width = min(max(longest + 2, 8), 45)
        ws.freeze_panes = "A2"
        # 🖼️ Photo column me base64 text ki jagah asli chhoti image
        if "Photo" in df_out.columns:
            try:
                import base64 as _b64
                from openpyxl.drawing.image import Image as _XlImg
                _pc = list(df_out.columns).index("Photo") + 1
                _any = False
                for _ri, _v in enumerate(df_out["Photo"].astype(str).tolist(), start=2):
                    _m = re.match(r"data:image/[A-Za-z0-9.+-]+;base64,(.*)", _v, re.S)
                    if not _m:
                        continue
                    _img = _XlImg(io.BytesIO(_b64.b64decode(_m.group(1))))
                    _img.width, _img.height = 70, 90
                    ws.cell(row=_ri, column=_pc).value = None
                    ws.add_image(_img, f"{get_column_letter(_pc)}{_ri}")
                    ws.row_dimensions[_ri].height = 70
                    _any = True
                ws.column_dimensions[get_column_letter(_pc)].width = 14 if _any else 8
            except Exception:
                pass
    return buf.getvalue()


def make_password_protected_zip(file_bytes, inner_filename, password):
    """
    Diye gaye file bytes (e.g. .xlsx) ko ek AES-256 password-protected .zip me
    daal kar bytes return karta hai. Extract karte waqt sahi password na daalne par
    extraction fail ho jaata hai — yeh genuinely enforce hota hai (real, tested
    encryption; Excel-native 'open password' jaisi buggy library nahi).
    Requires: pyzipper (requirements.txt me `pyzipper` add karein).
    """
    import pyzipper
    zip_buf = io.BytesIO()
    with pyzipper.AESZipFile(
        zip_buf, "w",
        compression=pyzipper.ZIP_DEFLATED,
        encryption=pyzipper.WZ_AES
    ) as zf:
        zf.setpassword(password.encode("utf-8"))
        zf.writestr(inner_filename, file_bytes)
    return zip_buf.getvalue()


def conf_select(label, key=None, value=False, disabled=False):
    """Tick box ki jagah scroll-list (selectbox): 'Not Confirmation' / 'Confirmation'. Confirmation chuna ho to True lautata hai."""
    _opts = ["Not Confirmation", "Confirmation"]
    _kw = {"key": key} if key else {}
    _v = st.selectbox(label, _opts, index=1 if value else 0, disabled=disabled, **_kw)
    return _v == "Confirmation"


def make_password_protected_zip_multi(files, password):
    """files = {inner_filename: bytes, ...} -> ek AES-256 password-protected .zip (sab files ek hi password se)."""
    import pyzipper
    zip_buf = io.BytesIO()
    with pyzipper.AESZipFile(zip_buf, "w", compression=pyzipper.ZIP_DEFLATED, encryption=pyzipper.WZ_AES) as zf:
        zf.setpassword(password.encode("utf-8"))
        for _fn, _bytes in files.items():
            zf.writestr(_fn, _bytes)
    return zip_buf.getvalue()


def read_uploaded_file_as_csv_df(uploaded_file):
    """CSV / XLS / XLSX kuch bhi ho -> (convert to CSV if needed) -> DataFrame (sab text)."""
    name = uploaded_file.name.lower()
    if name.endswith((".xlsx", ".xls")):
        csv_bytes = convert_excel_to_csv_bytes(uploaded_file)
    else:
        csv_bytes = uploaded_file.getvalue()
    if not csv_bytes.strip():
        return pd.DataFrame()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(csv_bytes), dtype=str, encoding=enc).fillna("")
        except UnicodeDecodeError:
            continue
        except pd.errors.EmptyDataError:
            return pd.DataFrame()
    return pd.DataFrame()


# ==========================================================
# 🎨 PRINT HEADER STYLE — P2 "Print Header Text Customizer" ke liye
# Har header line ka Font Size (px) aur Colour yahin se control hota hai.
# Neeche ke DEFAULT wahi hain jo pehle CSS me fixed the (look pehle jaisa hi rahega).
# ==========================================================
PRINT_HEADER_LINES = [
    # (key,   css_class,       label,                 default_px, default_colour, extra_css)
    ("l1",   "h-line-1",    "1. कॉलेज का नाम",       18, "#E82D0A", "font-weight: bold; margin-bottom: 5px;"),
    ("ugpg", "h-line-ugpg", "2. UG / PG",             18, "#A97A25", "font-weight: bold; margin-bottom: 5px; letter-spacing: 0.3px;"),
    ("l2",   "h-line-2",    "3. रिपोर्ट का टाइटल",    18, "#333333", "font-weight: bold; margin-bottom: 5px;"),
    ("l3",   "h-line-3",    "4. Session / Subject",   16, "#555555", "font-style: italic;"),
    ("l4",   "h-line-4",    "5. Filter Value",        16, "#0F2A4A", "font-style: italic; margin-top: 3px;"),
]
PRINT_HEADER_MIN_PX = 8
PRINT_HEADER_MAX_PX = 60


def _hdr_style_key(line_key, field):
    return f"p2_hdr_style_{line_key}_{field}"


def get_print_header_styles():
    """Har header line ka (font_px, colour) session_state se padhta hai; na mile ya galat ho to default."""
    styles = {}
    for key, _cls, _label, d_px, d_color, _extra in PRINT_HEADER_LINES:
        try:
            px = int(st.session_state.get(_hdr_style_key(key, "size"), d_px))
        except (TypeError, ValueError):
            px = d_px
        px = max(PRINT_HEADER_MIN_PX, min(px, PRINT_HEADER_MAX_PX))
        color = str(st.session_state.get(_hdr_style_key(key, "color"), d_color))
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
            color = d_color
        styles[key] = (px, color)
    return styles


def build_print_header_css():
    """Print HTML ke <style> me lagane ke liye .h-line-* ki CSS string banata hai."""
    styles = get_print_header_styles()
    css = []
    for key, css_class, _label, _d_px, _d_color, extra in PRINT_HEADER_LINES:
        px, color = styles[key]
        css.append(f".{css_class} {{ font-size: {px}px; color: {color}; {extra} }}")
    return "\n".join(css)


def render_print_header_style_controls():
    """Text boxes ke neeche har line ke liye Font Size + Colour ke controls dikhata hai.
    🆕 Ab isme do naye cheezein hain:
    1. 🔒 Lock/Unlock Button — jab Lock ho, to koi bhi galti se Font Size/Colour badal
       nahi sakta (sabhi number_input/color_picker/reset button disable ho jaate hain).
    2. 👁️ Live Preview — screen par turant dikha deta hai ki chuna hua Size/Colour print
       me kaisa dikhega, taaki bina print kiye hi confirm ho jaaye ki setting kaam kar rahi hai."""
    if "p2_hdr_style_locked" not in st.session_state:
        st.session_state.p2_hdr_style_locked = False

    def _reset_header_styles():
        for _k, *_rest in PRINT_HEADER_LINES:
            st.session_state.pop(_hdr_style_key(_k, "size"), None)
            st.session_state.pop(_hdr_style_key(_k, "color"), None)

    lock_col1, lock_col2 = st.columns([5, 2])
    with lock_col1:
        st.markdown("**🎨 हर हेडर लाइन का Font Size (px) और Colour**")
    with lock_col2:
        is_locked_now = st.session_state.p2_hdr_style_locked
        lock_btn_label = "🔒 Locked — खोलने हेतु क्लिक करें" if is_locked_now else "🔓 Unlocked — लॉक हेतु क्लिक करें"
        if st.button(lock_btn_label, key="p2_hdr_style_lock_toggle_btn", use_container_width=True,
                     type="secondary" if is_locked_now else "primary"):
            st.session_state.p2_hdr_style_locked = not is_locked_now
            st.rerun()

    is_locked = st.session_state.p2_hdr_style_locked
    if is_locked:
        st.caption("🔒 **सेटिंग्स लॉक हैं** — गलती से Font Size/Colour नहीं बदल सकते। बदलने के लिए पहले ऊपर वाला बटन दबाकर Unlock करें।")

    cols = st.columns(len(PRINT_HEADER_LINES))
    for col, (key, css_class, label, d_px, d_color, extra) in zip(cols, PRINT_HEADER_LINES):
        with col:
            st.number_input(f"{label} — Font Size (px)", min_value=PRINT_HEADER_MIN_PX,
                            max_value=PRINT_HEADER_MAX_PX, value=d_px, step=1,
                            key=_hdr_style_key(key, "size"), disabled=is_locked)
            st.color_picker(f"{label} — Colour", value=d_color, key=_hdr_style_key(key, "color"),
                             disabled=is_locked)

    # 👁️ Live Preview: yahi par turant dikha do ki Print me yeh size/colour kaisa dikhega —
    # print kiye bina hi turant confirm ho jaayega ki setting effect kar rahi hai.
    st.markdown("**👁️ Live Preview (यह असली Print जैसा ही दिखेगा):**")
    current_styles = get_print_header_styles()
    preview_html = ('<div style="border:1px dashed #C9973F; border-radius:6px; padding:10px 14px; '
                     'background:#fff; text-align:center;">')
    for key, css_class, label, d_px, d_color, extra in PRINT_HEADER_LINES:
        px, color = current_styles[key]
        preview_html += f'<div style="font-size:{px}px; color:{color}; {extra}">{label} — नमूना टेक्स्ट (Sample)</div>'
    preview_html += "</div>"
    st.markdown(preview_html, unsafe_allow_html=True)

    st.button("↩️ Font Size / Colour Default पर वापस", key="p2_hdr_style_reset_btn",
              on_click=_reset_header_styles, disabled=is_locked)


# डेटा स्टोरेज फ़ाइलों के पाथ और नाम परिभाषा
DB_FILE = "shared_student_database.csv"
STAGE_FILE = "merge_stage_database.csv"
CRED_FILE = "user_credentials_v15.json"
MAP_FILE = "column_mapping_schema.json"
# 🔤 Print table Font Family options (quotes ke bina, taaki inline style me safe rahe)
PRINT_FONT_FAMILIES = {
    "Arial (Default)": "Arial, sans-serif",
    "Times New Roman": "Times New Roman, Times, serif",
    "Calibri": "Calibri, Arial, sans-serif",
    "Verdana": "Verdana, Geneva, sans-serif",
    "Tahoma": "Tahoma, Geneva, sans-serif",
    "Mangal (हिंदी)": "Mangal, Noto Sans Devanagari, Nirmala UI, Arial, sans-serif",
    "Courier New": "Courier New, monospace",
}

PANEL_NAME_FILE = "panel_names_schema.json"
TWIN_MAP_FILE = "twin_column_mapping_schema.json"

# 🔒 P11: PERMANENT FIXED COLUMN MAPPINGS (हमेशा सक्रिय रहेंगी, चाहे JSON फ़ाइल रीसेट/डिलीट क्यों न हो जाए)
# 🟢 इसमें बदलाव किए बिना ये 2 मैपिंग हर बार ऐप स्टार्ट होने पर अपने आप लागू (enforce) हो जाएँगी:
#    1. Application Number  ↔  Admission Application Number
#    2. Payment Date        ↔  Admission Date
PERMANENT_TWIN_MAPPINGS = {
    "Application Number": "Admission Application Number",
    "Payment Date": "Admission Date"
}

# 🙈 P15: सिर्फ़ P15 की Master Grid से छुपाई जाने वाली कॉलम्स (permanent, code-level hide)
# 🟢 ध्यान दें: ये सिर्फ P15 की लिस्ट/ग्रिड से hide होती हैं — असली डेटा, P1 फॉर्म, और
# P11 वाला Twin-Sync इंजन (जो इन्हीं कॉलम्स को "Admission Application Number" /
# "Admission Date" से सिंक करता है) पूरी तरह सुरक्षित और सामान्य रूप से काम करता रहेगा।
P15_HIDDEN_GRID_COLUMNS = ["Application Number", "Payment Date"]
PRE_LOGIN_CONFIG_FILE = "pre_login_view_config.json"
DYNAMIC_LISTS_FILE = "p1_dynamic_lists_schema.json"

# 🟢 ADD THIS MISSING LINE HERE:
NOTICE_FILE = "notice_board_schema.json" 

# 🟢 P12 SYLLABUS MANAGER: subject-wise syllabus (file ya link) yahin store hoga
SYLLABUS_FILE = "subject_syllabus_schema.json"
SYLLABUS_UPLOAD_DIR = "syllabus_uploads"
# 🟢 Syllabus ke liye Year options — app me baaki jagah (P7/P10 etc.) jo standard Year
# labels use hote hain (1st Year, 2nd Year...) wahi yahan bhi use kar rahe hain, taaki
# poori app me Year ka matlab hamesha ek jaisa rahe.
SYLLABUS_YEAR_OPTIONS = ["1st Year", "2nd Year", "3rd Year", "4th Year", "5th Year", "6th Year"]
# 🟢 नया: PG (Post-Graduate) जैसे कोर्सेज़ के लिए Semester-wise Syllabus विकल्प — जैसे 2 Year का
# PG कोर्स हो to 4 Semester (1st Sem. से 4th Sem.) बनते हैं। P10 पैनल में जो Semester labels
# already इस्तेमाल होते हैं, वही यहाँ भी इस्तेमाल कर रहे हैं ताकि पूरी app में नाम एक जैसे रहें।
SYLLABUS_SEM_OPTIONS = [
    "1st Sem.", "2nd Sem.", "3rd Sem.", "4th Sem.", "5th Sem.", "6th Sem.",
    "7th Sem.", "8th Sem.", "9th Sem.", "10th Sem.", "11th Sem.", "12th Sem."
]

# डिफ़ॉल्ट कॉन्फ़िगरेशन बैकअप डिक्शनरी
DEFAULT_PRE_LOGIN_CONFIG = {
    "show_header_text": True,
    "header_mantra": "ॐ श्री गुरवे नमः",
    "system_title": "Permanent Shared Live Database System",
    "header_mantra_font_size": 24,   # 🟢 Mantra line ka font size (px)
    "header_title_font_size": 32,    # 🟢 Main title line ka font size (px)
    "notice_board_border_color": "#FF5733",
    "notice_board_bg_color": "#f9f9f9",
    "logo_width": 110,
    "logo_height": 110,
    "logo_fit_mode": "contain"
}

DEFAULT_DYNAMIC_LISTS = {
    "file_types": [
        "admission file", "admission fee file", "unique id file", 
        "roll no file", "enrollment file", "promotion file", "result file"
    ],
    "academic_years": [str(year) for year in range(2014, 2027)],
    "academic_sessions": [f"{year}-{str(year+1)[2:]}" for year in range(2014, 2027)]
}

DEFAULT_NOTICE = (
    "1. यह एक पूर्णतः सुरक्षित, लाइव क्लाउड स्टूडेंट डेटाबेस मैनेजमेंट सिस्टम है।\n"
    "2. डेटा प्रविष्टि, सुधार, स्कॉलरशिप वेरिफिकेशन या परीक्षा परिणाम अपडेट करने के लिए अधिकृत यूजर क्रेडेंशियल्स का उपयोग करें।\n"
    "3. बिना लॉगिन के डेटाबेस तक पहुँच पूर्णतः प्रतिबंधित है। किसी भी समस्या के लिए सुपर-एडमिन से संपर्क करें।"
)

DEFAULT_CREDENTIALS = {
    "admin": {"password": "admin15master", "role": "full_admin", "label": "👑 Super Admin (All 5 Panels Control)"},
    "p2_admission": {"password": "adm2123", "role": "p2_role", "label": "🎓 P2: Admission Control Manager"},
    "p7_cce": {"password": "cce7123", "role": "p7_role", "label": "🖨️ P7: CCE panel & Foil Sheet Generator"},
}

DEFAULT_PANELS = {
    "P1": "Entry Panel", "P2": "Upload Form Panel", "P3": "Data Panel", "P4": "Attendance List", "P5": "Paper Design",
    "P6": "Marks Panel", "P7": "Result Panel", "P8": "Panel admin"
}

# 🎨 Panel design metadata (icon + chhota description) — sidebar aur panel banner me dikhta hai
PANEL_META = {
    "P1": ("📝", "आवेदन फ़ॉर्म की एंट्री यहाँ भरें — हर Short Term Course के लिए"),
    "P2": ("📷", "फ़ॉर्म की फ़ोटो अपलोड करें, एंट्री अपने-आप तैयार"),
    "P3": ("📊", "सभी आवेदन एक जगह — देखें, सुधारें, Excel में डाउनलोड करें"),
    "P4": ("📋", "उपस्थिति सूची — A4 में प्रिंट, हस्ताक्षर कॉलम के साथ"),
    "P5": ("🧾", "प्रश्न-पत्र डिज़ाइन — हर विद्यार्थी का अलग क्रम, A4 एक तरफ़"),
    "P6": ("🧮", "अंकों की एंट्री और प्रबंधन"),
    "P7": ("🏆", "परिणाम और अंक-पत्र (Marksheet)"),
    "P8": ("🛠️", "सुपर-एडमिन — ब्रांडिंग, पैनल और मास्टर डेटाबेस"),
}
def panel_icon(pid): return PANEL_META.get(pid, ("📂", ""))[0]
def panel_desc(pid): return PANEL_META.get(pid, ("📂", ""))[1]

DEFAULT_COLUMNS = [
    # --- P1/P3 form se aane wale columns ---
    "Admission Application Number", "Admission Session", "Admission Year", "Admission Date",
    "Student Name", "Photo", "Father Name", "Mother Name", "Date of Birth", "Category",
    "Subject", "Duration", "Mobile Number", "Email ID", "Address",
    # --- baaki panels se banne wale columns ---
    "Marks Obtained",   # P6/P7 ke marks isi column me save hote hain
]

# 🗑️ Master Data se hataye gaye columns — purani CSV me ho to bhi load par hat jate hain (agli save se file se bhi chale jate hain)
REMOVED_MASTER_COLUMNS = [
    "Status", "Current Year", "Student Abc Id", "Gender", "Admission Category", "Degree", "Branch",
    "Minor Subjects", "Vocational Subjects", "MDC Subjects", "PW/Ap/CE Subjects",
    "Admssion & Enrollment Fees", "Scholarship Name", "Target Panel Visibility",
    "CCE Marks Obtained", "CCE Attendance Status", "Promotion Status", "Result Status", "Exam Remarks",
    "Document Submit Status", "CCE-I", "CCE-II", "CCE-III", "CCE Total",
    "Eligibility Name", "Unique ID", "Roll No.", "Application Enrollment No.", "Enrollment No.",
    "Subject Code", "Payment Date", "Application Number",
]

# ==========================================================
# 📁 स्टेप 2: डेटा सहेजने और लोड करने वाले कोर फंक्शन्स
# ==========================================================

# 🟢 नया यूटिलिटी फंक्शन: Student Name / Father Name / Mother Name जैसे नाम वाले
# कॉलम्स को हमेशा "Riya Sharma" जैसे Proper Case (हर शब्द का पहला अक्षर Capital) में
# दिखाने के लिए। यह load_live_data और load_stage_data दोनों में लगाया गया है, इसलिए
# चाहे कोई भी बड़े/छोटे अक्षरों में डेटा अपलोड/एंटर करे, हर पैनल में (स्क्रीन पर देखने से
# लेकर प्रिंट तक) यह हमेशा Proper Case में ही दिखेगा — क्योंकि सभी पैनल इसी live_db से डेटा लेते हैं।
NAME_CASE_COLUMNS = ["Student Name", "Father Name", "Mother Name"]

def to_proper_name_case(name_val):
    s = str(name_val).strip()
    if not s or s.lower() == "nan":
        return s
    return " ".join(word.capitalize() for word in s.split(" "))

# 🔤 Father / Mother Name hamesha English me — Hindi (Devanagari) me likha ho to apne aap English me badal dena
_DV_IND_V = {"अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o", "ऍ": "e"}
_DV_MAT = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o", "ॅ": "e"}
_DV_CON = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
           "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
           "प": "p", "फ": "f", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
           "ष": "sh", "स": "s", "ह": "h", "ळ": "l"}

def _dv_word_to_latin(w):
    import unicodedata as _ud
    w = _ud.normalize("NFD", w).replace("़", "")
    w = w.replace("क्ष", "\u0001").replace("ज्ञ", "\u0002")        # ksh, gya
    # tokens: (consonant_latin, matra_or_None, has_halant)
    toks, i, n = [], 0, len(w)
    while i < n:
        ch = w[i]
        if ch == "\u0001" or ch == "\u0002" or ch in _DV_CON:
            base = "ksh" if ch == "\u0001" else ("gy" if ch == "\u0002" else _DV_CON[ch])
            i += 1
            vow, halant = "\x00", False
            if i < n and w[i] in _DV_MAT:
                vow = _DV_MAT[w[i]]; i += 1
            elif i < n and w[i] == "्":
                vow, halant = "", True; i += 1
            toks.append(["C", base, vow, halant])
        elif ch in _DV_IND_V:
            toks.append(["V", _DV_IND_V[ch], "", False]); i += 1
        elif ch in "ंँ":
            nxt = w[i + 1] if i + 1 < n else ""
            toks.append(["N", "m" if nxt in "पफबभम" else ("ng" if nxt == "ह" else "n"), "", False]); i += 1
        elif ch == "ः":
            toks.append(["N", "h", "", False]); i += 1
        else:
            toks.append(["O", ch, "", False]); i += 1
    # schwa deletion: final 'a' hata do; beech me V C[a] C V pattern me bhi
    cidx = [k for k, t in enumerate(toks) if t[0] in ("C", "V", "O")]
    for pos, k in enumerate(cidx):
        t = toks[k]
        if t[0] != "C" or t[2] != "\x00":
            continue
        nxt_ = toks[k + 1] if k + 1 < len(toks) else None
        if k == max(cidx) and (nxt_ is None):
            _pv = toks[k - 1] if k > 0 else None
            if not (_pv is not None and _pv[0] == "C" and _pv[3] and t[1] in ("r", "y", "l", "v")):
                t[2] = ""                                     # shabd ke ant ka 'a' (द्र/त्र जैसे conjunct me rehne do)
            continue
        if pos > 0 and nxt_ is not None and nxt_[0] == "C":
            prev = toks[k - 1] if k > 0 else None
            nn = toks[k + 2] if k + 2 < len(toks) else None
            nxt_has_vowel = nxt_[2] != "" and not (nxt_[2] == "\x00" and (nn is None))
            if prev is not None and prev[0] in ("C", "V") and (prev[0] == "V" or prev[2] != "") and nxt_has_vowel:
                t[2] = ""
    return "".join(t[1] + t[2].replace("\x00", "a") if t[0] == "C" else t[1] for t in toks)

def to_english_parent_name(v):
    """Devanagari wale hisse ko English (Latin) me badalta hai; English naam jaisa hai waisa hi rehta hai."""
    s = str(v or "")
    if not re.search(r"[\u0900-\u097F]", s):
        return s
    out = re.sub(r"[\u0900-\u097F]+", lambda m: _dv_word_to_latin(m.group(0)), s)
    out = re.sub(r"[।॥]", " ", out)
    return " ".join(w.capitalize() for w in out.split())

def apply_name_proper_case(df):
    for name_col in ("Father Name", "Mother Name"):
        if name_col in df.columns:
            df[name_col] = df[name_col].apply(to_english_parent_name)
    for name_col in NAME_CASE_COLUMNS:
        if name_col in df.columns:
            df[name_col] = df[name_col].apply(to_proper_name_case)
    return df

# 🆕 P2 Matrix Filter (Box 2): "Eligibility Name" column ke text se pehchanta hai
# ki record Under Graduate hai ya Post Graduate.
# - "After 12th / HSC / 10+2 / XII" jaisa likha ho (B.A., B.Com., B.Sc. jaisi degree
#   ke liye eligibility) → Under Graduate
# - "After Graduation" jaisa likha ho (M.A., M.Com., M.Sc. jaisi degree ke liye
#   eligibility) → Post Graduate
def classify_ug_pg(eligibility_val):
    s = str(eligibility_val).strip().upper()
    if not s or s == "NAN":
        return ""
    if "UNDER GRADUATE" in s or "UNDERGRADUATE" in s:
        return "Under Graduate"
    if "POST GRADUATE" in s or "POSTGRADUATE" in s:
        return "Post Graduate"
    if "12TH" in s or "HSC" in s or "10+2" in s or "XII" in s or "INTERMEDIATE" in s:
        return "Under Graduate"
    if "GRADUATION" in s or "GRADUATE" in s:
        return "Post Graduate"
    return "Other"

def load_pre_login_config():
    return _load_pre_login_config_cached()

@st.cache_data(show_spinner=False)
def _load_pre_login_config_cached():
    if os.path.exists(PRE_LOGIN_CONFIG_FILE):
        try:
            with open(PRE_LOGIN_CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict): return data
        except: return DEFAULT_PRE_LOGIN_CONFIG.copy()
    return DEFAULT_PRE_LOGIN_CONFIG.copy()

def save_pre_login_config(config_dict):
    with open(PRE_LOGIN_CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config_dict, f, ensure_ascii=False, indent=4)
    _load_pre_login_config_cached.clear()

# 🟢 P12 SYLLABUS MANAGER: har Subject + Year ke combination ke liye File-upload YA
# Link — dono me se koi bhi ek tarika chuna ja sakta hai. Data yahan nested format me
# save hota hai: { Subject: { Year: {"type","value","file_name"} } }
def load_syllabus_data():
    return _load_syllabus_data_cached()

@st.cache_data(show_spinner=False)
def _load_syllabus_data_cached():
    if os.path.exists(SYLLABUS_FILE):
        try:
            with open(SYLLABUS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict): return data
        except: return {}
    return {}

def save_syllabus_data(data_dict):
    with open(SYLLABUS_FILE, "w", encoding="utf-8") as f:
        json.dump(data_dict, f, ensure_ascii=False, indent=4)
    _load_syllabus_data_cached.clear()

# 🟢 FIX: Ab har Subject ke liye utne hi Years dikhenge jitni uski asli "Duration"
# (jaise 3 saal ka course ho to sirf 1st/2nd/3rd Year hi dikhega, 4th/5th/6th nahi) —
# Duration wahi column hai jo already "Current Year" auto-calculate karne me use hoti hai.
def get_subject_syllabus_year_count(subject_name, df):
    try:
        if "Duration" not in df.columns or "Subject" not in df.columns:
            return len(SYLLABUS_YEAR_OPTIONS)
        sub_rows = df[df["Subject"].astype(str).str.strip() == str(subject_name).strip()]
        durations = pd.to_numeric(sub_rows["Duration"], errors="coerce").dropna()
        if durations.empty:
            return len(SYLLABUS_YEAR_OPTIONS)
        # Us Subject ke jitne bhi students hain, unme sabse zyada baar aaya Duration
        # lete hain — taaki kisi ek galat/typo entry se poori list na bigde
        mode_vals = durations.mode()
        chosen = int(mode_vals.iloc[0]) if not mode_vals.empty else int(durations.iloc[0])
        chosen = max(1, chosen)
        return min(chosen, len(SYLLABUS_YEAR_OPTIONS))
    except Exception:
        return len(SYLLABUS_YEAR_OPTIONS)

def load_dynamic_lists():
    return _load_dynamic_lists_cached()

@st.cache_data(show_spinner=False)
def _load_dynamic_lists_cached():
    if os.path.exists(DYNAMIC_LISTS_FILE):
        try:
            with open(DYNAMIC_LISTS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and "file_types" in data and "academic_years" in data and "academic_sessions" in data:
                    return data
        except: return DEFAULT_DYNAMIC_LISTS.copy()
    return DEFAULT_DYNAMIC_LISTS.copy()

def save_dynamic_lists(lists_dict):
    with open(DYNAMIC_LISTS_FILE, "w", encoding="utf-8") as f:
        json.dump(lists_dict, f, ensure_ascii=False, indent=4)
    _load_dynamic_lists_cached.clear()

@st.cache_data(show_spinner=False)
def load_credentials():
    if os.path.exists(CRED_FILE):
        try:
            with open(CRED_FILE, "r") as f: return json.load(f)
        except: return DEFAULT_CREDENTIALS.copy()
    else:
        with open(CRED_FILE, "w") as f: json.dump(DEFAULT_CREDENTIALS, f)
        return DEFAULT_CREDENTIALS.copy()

def load_panel_names():
    return _load_panel_names_cached()

@st.cache_data(show_spinner=False)
def _load_panel_names_cached():
    if os.path.exists(PANEL_NAME_FILE):
        try:
            with open(PANEL_NAME_FILE, "r", encoding="utf-8") as f: _pn = json.load(f)
            # purani numbering -> nayi: P13->P6, P14->P7, P15->P8 (purane P6-P12 ke naam ignore)
            if any(_k in _pn for _k in ("P13", "P14", "P15")):
                _pn = {**{k: v for k, v in _pn.items() if k in ("P1", "P2", "P3", "P4", "P5")},
                       **{_n: _pn[_o] for _o, _n in (("P13", "P6"), ("P14", "P7"), ("P15", "P8")) if _o in _pn}}
            # purane default naam (jo kabhi rename nahi hue) naye default naam se badal do
            for _pk, _olds in (("P1", ("Panel 1", "Entry panel")), ("P2", ("Admission panel", "Upload form panel", "Upload form Panel")), ("P3", ("Panel 3", "List for data")), ("P6", ("Panel 13", "Panel 6")), ("P7", ("Panel 14", "Panel 7")), ("P4", ("Panel 4",)), ("P5", ("Panel 5",))):
                if _pn.get(_pk) in _olds:
                    _pn[_pk] = DEFAULT_PANELS[_pk]
            # sirf P1-P8 rakho
            return {_k: _pn.get(_k, _v) for _k, _v in DEFAULT_PANELS.items()}
        except: return DEFAULT_PANELS.copy()
    return DEFAULT_PANELS.copy()

def save_panel_names(panel_dict):
    with open(PANEL_NAME_FILE, "w", encoding="utf-8") as f:
        json.dump(panel_dict, f, ensure_ascii=False, indent=4)
    _load_panel_names_cached.clear()

@st.cache_data(show_spinner=False)
def load_column_mappings():
    if os.path.exists(MAP_FILE):
        try:
            with open(MAP_FILE, "r", encoding="utf-8") as f: return json.load(f)
        except: return {}
    return {}

def load_notice_board():
    return _load_notice_board_cached()

@st.cache_data(show_spinner=False)
def _load_notice_board_cached():
    if os.path.exists(NOTICE_FILE):
        try:
            with open(NOTICE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("notice_text", DEFAULT_NOTICE)
        except: return DEFAULT_NOTICE
    return DEFAULT_NOTICE

def save_notice_board(text):
    with open(NOTICE_FILE, "w", encoding="utf-8") as f:
        json.dump({"notice_text": text}, f, ensure_ascii=False, indent=4)
    _load_notice_board_cached.clear()

# 🟢 NOTICE BOARD LINK FEATURE:
# Agar Notice me admin koi link (http://..., https://..., ya www....) type karta hai,
# to use is function se pehle HTML-escape karke, phir us link ko clickable <a> tag me
# badal dete hain — jisse user Notice Board par us link par touch/click karke seedhe
# us page par pahunch jaaye (naya tab me khulega, taaki Notice Board wala tab band na ho).
_NOTICE_URL_PATTERN = _re_notice_link.compile(
    r'((?:https?://|www\.)[^\s<>\"\']+)', _re_notice_link.IGNORECASE
)

def linkify_notice_line(line_text):
    """Ek line ke andar jitne bhi URL (http/https/www) mile, unhe safe clickable <a> tag me convert karta hai.
    Baaki normal text HTML-escape karke as-is rakha jaata hai (taaki koi bhi galti se HTML/script
    likh de to bhi wo tootn na paaye)."""
    escaped = _html_escape_lib.escape(line_text)

    def _make_link(match):
        raw_url = match.group(1)
        # Trailing punctuation (., ,, ), आदि) ko link ke bahar rakho taaki link kharab na ho
        trailing = ""
        while raw_url and raw_url[-1] in ".,);:!?\u0964":
            trailing = raw_url[-1] + trailing
            raw_url = raw_url[:-1]
        href = raw_url if raw_url.lower().startswith("http") else "https://" + raw_url
        return (
            f'<a href="{href}" target="_blank" rel="noopener noreferrer" '
            f'style="color:#0F2A4A; text-decoration:underline; font-weight:600;">{raw_url}</a>{trailing}'
        )

    return _NOTICE_URL_PATTERN.sub(_make_link, escaped)

# 🆕 P11 डायनेमिक कॉलम मैपिंग लोडर फंक्शन
def load_twin_mappings():
    return _load_twin_mappings_cached()

@st.cache_data(show_spinner=False)
def _load_twin_mappings_cached():
    # 🔒 पहले सेव्ड JSON फ़ाइल से मैपिंग्स उठाओ (अगर मौजूद हो)
    if os.path.exists(TWIN_MAP_FILE):
        try:
            with open(TWIN_MAP_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
        except:
            loaded = {}
    else:
        loaded = {}

    # 🔒 PERMANENT FIX: चाहे JSON फ़ाइल खाली हो, डिलीट हो जाए या corrupt हो जाए,
    # ये 2 डिफ़ॉल्ट मैपिंग हमेशा जबरदस्ती (force) लागू रहेंगी — इन्हें कभी भी
    # ओवरराइट/डिलीट नहीं किया जा सकता, ताकि सिस्टम रीस्टार्ट/रीडिप्लॉय के बाद भी
    # यह कनेक्शन हमेशा जुड़ा हुआ मिले।
    merged = dict(loaded)
    merged.update(PERMANENT_TWIN_MAPPINGS)
    return merged

# 🆕 P11 डायनेमिक कॉलम मैपिंग सेवर फंक्शन
def save_twin_mappings(mapping_dict):
    with open(TWIN_MAP_FILE, "w", encoding="utf-8") as f:
        json.dump(mapping_dict, f, ensure_ascii=False, indent=4)
    _load_twin_mappings_cached.clear()

def load_live_data():
    try:
        st.session_state.pop("_live_db_load_error", None)
        return _load_live_data_cached().copy()
    except Exception as _ld_err:
        # 🛟 Pehle yahan error chup-chaap "khali list" ban jata tha — ab asli wajah yaad rakhi jati hai
        st.session_state["_live_db_load_error"] = f"{type(_ld_err).__name__}: {_ld_err}"
        return pd.DataFrame(columns=DEFAULT_COLUMNS)

@st.cache_data(show_spinner=False)
def _load_live_data_cached():
    if not os.path.exists(DB_FILE) or os.path.getsize(DB_FILE) == 0:
        df_empty = pd.DataFrame(columns=DEFAULT_COLUMNS)
        df_empty.to_csv(DB_FILE, index=False)
        return df_empty
    try:
        df = pd.read_csv(DB_FILE, dtype=str)
        # 🧹 Purane test-version ke bache hue columns ("Sent To P15" / "P21 Saved") database se hamesha ke liye hatao
        _stale_cols = [c for c in ("Sent To P15", "P21 Saved") if c in df.columns]
        if _stale_cols:
            df = df.drop(columns=_stale_cols)
            df.to_csv(DB_FILE, index=False)
        df = df.drop(columns=[c for c in REMOVED_MASTER_COLUMNS if c in df.columns])
        for col in DEFAULT_COLUMNS:
            if col not in df.columns: df[col] = ""
        df = df.fillna("").reset_index(drop=True)
        df = apply_name_proper_case(df)
        
        # 🔄 P11 डायनेमिक लोड-टाइम सिंक इंजन (Twin Sync)
        twin_maps = load_twin_mappings()
        for source_col, target_col in twin_maps.items():
            if source_col in df.columns and target_col in df.columns:
                # दोनों तरफ से डेटा अलाइन करें ताकि किसी भी पैनल को खाली डेटा न दिखे
                mask1 = (df[source_col].astype(str).str.strip() != "") & (df[target_col].astype(str).str.strip() == "")
                df.loc[mask1, target_col] = df.loc[mask1, source_col]
                
                mask2 = (df[target_col].astype(str).str.strip() != "") & (df[source_col].astype(str).str.strip() == "")
                df.loc[mask2, source_col] = df.loc[mask2, target_col]
        return df
    except Exception:
        raise  # fail hua (khali) result cache me na chipke; load_live_data() isse dikhayega

def save_live_data(df_to_save):
    if df_to_save.empty:
        df_to_save.fillna("").astype(str).to_csv(DB_FILE, index=False)
        _load_live_data_cached.clear()
        return

    df_temp = df_to_save.copy()
    for _pn in ("Father Name", "Mother Name"):
        if _pn in df_temp.columns:
            df_temp[_pn] = df_temp[_pn].apply(to_english_parent_name)
    
    # 🔄 P11 डायनेमिक सेव-टाइम सिंक इंजन (Twin Sync)
    twin_maps = load_twin_mappings()
    for source_col, target_col in twin_maps.items():
        if source_col in df_temp.columns and target_col in df_temp.columns:
            # ⚡ पहले हर row पर iterrows() loop चलता था (धीमा); अब वही नियम पूरे कॉलम पर एक साथ
            _s = df_temp[source_col].astype(str).str.strip()
            _t = df_temp[target_col].astype(str).str.strip()
            _m_tgt = (_s != "") & (_s != _t)      # source भरा है और target खाली/अलग -> target = source
            _m_src = (_t != "") & (_s == "")      # source खाली, target भरा -> source = target
            df_temp.loc[_m_tgt, target_col] = _s[_m_tgt]
            df_temp.loc[_m_src, source_col] = _t[_m_src]

    # 🛑 नो न्यू कॉलम पॉलिसी: केवल ओरिजिनल DEFAULT_COLUMNS ही सीएसवी फ़ाइल में सेव होंगे
    final_cols_to_save = [col for col in DEFAULT_COLUMNS if col in df_temp.columns]
    df_temp[final_cols_to_save].fillna("").astype(str).to_csv(DB_FILE, index=False)
    _load_live_data_cached.clear()

def load_stage_data():
    return _load_stage_data_cached().copy()

@st.cache_data(show_spinner=False)
def _load_stage_data_cached():
    if not os.path.exists(STAGE_FILE) or os.path.getsize(STAGE_FILE) == 0:
        return pd.DataFrame(columns=DEFAULT_COLUMNS + ["Uploaded File Name"])
    try:
        df = pd.read_csv(STAGE_FILE, dtype=str)
        df = df.fillna("").reset_index(drop=True)
        df = apply_name_proper_case(df)

        # 🟢 सेफ्टी-नेट फिक्स: पुराने मैनुअल एंट्री बग की वजह से कुछ पेंडिंग रिकॉर्ड्स में
        # "Date Of Birth" / "Email" / "Enrollment No" जैसे गलत-नाम वाले कॉलम बन गए होंगे।
        # यहाँ उनका डेटा सही स्कीमा कॉलम ("Date of Birth" / "Email ID" / "Enrollment No.") में
        # कॉपी करके गलत कॉलम हटा दिया जाता है, ताकि कोई डेटा गुम न हो।
        legacy_fix_map = {"Date Of Birth": "Date of Birth", "Email": "Email ID", "Enrollment No": "Enrollment No."}
        for bad_col, good_col in legacy_fix_map.items():
            if bad_col in df.columns:
                if good_col not in df.columns:
                    df[good_col] = ""
                mask = (df[good_col].astype(str).str.strip() == "") & (df[bad_col].astype(str).str.strip() != "")
                df.loc[mask, good_col] = df.loc[mask, bad_col]
                df = df.drop(columns=[bad_col])

        return df.reset_index(drop=True)
    except:
        return pd.DataFrame(columns=DEFAULT_COLUMNS + ["Uploaded File Name"])

def save_stage_data(df_to_save):
    df_to_save.fillna("").astype(str).to_csv(STAGE_FILE, index=False)
    _load_stage_data_cached.clear()

# ==========================================================
# 🗂️ CCE MARKS DATABASE (SUBJECT / PAPER-WISE)
# Ek course me kai subjects (papers) hote hain aur har subject ke apne CCE-I, CCE-II, CCE-III hote hain.
# Pehle marks student ki ek hi row (CCE-I/II/III columns) me jaate the, isliye naye subject ka save
# purane subject ke marks ko overwrite kar deta tha. Ab marks is alag file me
#   (Application Number + Semester/Year + Subject/Paper)  ke hisab se alag-alag row me save hote hain.
# Master Database (shared_student_database.csv) ka koi column/row yahan se nahi badalta.
# ==========================================================
CCE_MARKS_FILE = "cce_marks_database.csv"
CCE_MARKS_COLS = ["Application Number", "Student Name", "Roll No.", "Semester/Year",
                  "Paper/Subject", "CCE-I", "CCE-II", "CCE-III", "CCE Total", "Updated At", "Session", "Examination"]

def _cce_mark_fmt(v):
    """CCE marks (In Figure): 'A'/'ab' => 'AB'; decimal => round half-up (7.5=>08, 9.5=>10, 10.5=>11); ek digit => do digit (9=>09)."""
    v = " ".join(str(v).split())
    if v.lower() in ("nan", "none"):
        return ""
    if re.fullmatch(r"(?i)a(b)?", v):
        return "AB"
    if re.fullmatch(r"[0-9]+(\.[0-9]+)?", v):
        from decimal import Decimal, ROUND_HALF_UP
        return f"{int(Decimal(v).quantize(Decimal(1), rounding=ROUND_HALF_UP)):02d}"
    return v

def _cce_norm_paper(p):
    return " ".join(str(p).split()).upper()

def _cce_key(app, scope, paper):
    return (str(app).strip(), str(scope).strip().upper(), _cce_norm_paper(paper))

def cce_marks_load():
    """Subject-wise CCE marks file ko DataFrame (sab text) me padhta hai."""
    if not os.path.exists(CCE_MARKS_FILE) or os.path.getsize(CCE_MARKS_FILE) == 0:
        return pd.DataFrame(columns=CCE_MARKS_COLS)
    try:
        df = pd.read_csv(CCE_MARKS_FILE, dtype=str).fillna("")
    except Exception:
        return pd.DataFrame(columns=CCE_MARKS_COLS)
    for c in CCE_MARKS_COLS:
        if c not in df.columns:
            df[c] = ""
    return df[CCE_MARKS_COLS].copy()

def cce_marks_index(df):
    """{(app, scope, paper): [CCE-I, CCE-II, CCE-III]} — foil me marks bharne ke liye tez lookup."""
    idx = {}
    for _r in df.to_dict(orient="records"):
        idx[_cce_key(_r["Application Number"], _r["Semester/Year"], _r["Paper/Subject"])] = [
            str(_r["CCE-I"]).strip(), str(_r["CCE-II"]).strip(), str(_r["CCE-III"]).strip()]
    return idx

def cce_marks_wide_columns(app_series):
    """app_series (index = master rows, value = Application Number) -> DataFrame (same index) jisme
    har Subject [Semester] ke liye 'CCE-I | CCE-II | CCE-III | Total' columns hote hain (sirf dikhane ke liye)."""
    store = cce_marks_load()
    out = pd.DataFrame(index=app_series.index)
    if store.empty:
        return out
    apps = app_series.fillna("").astype(str).str.strip()
    store = store.copy()
    store["_app"] = store["Application Number"].astype(str).str.strip()
    groups = store[["Semester/Year", "Paper/Subject"]].drop_duplicates().copy()
    groups["_pk"] = groups["Paper/Subject"].map(_cce_norm_paper)
    groups["_sk"] = groups["Semester/Year"].astype(str).str.upper()
    groups = groups.drop_duplicates(["_sk", "_pk"]).sort_values(["_sk", "_pk"])
    for _, g in groups.iterrows():
        sub = store[(store["Semester/Year"].astype(str).str.upper() == g["_sk"]) &
                    (store["Paper/Subject"].map(_cce_norm_paper) == g["_pk"])]
        sub = sub.drop_duplicates("_app", keep="last").set_index("_app")
        label = f"{g['Paper/Subject']} [{g['Semester/Year']}]"
        for src_c, shown in (("CCE-I", "CCE-I"), ("CCE-II", "CCE-II"), ("CCE-III", "CCE-III"), ("CCE Total", "Total")):
            out[f"{label} | {shown}"] = apps.map(sub[src_c]).fillna("")
    return out

def cce_marks_save(updates, roster=None):
    """updates: list of dict(app, name, roll, scope, paper, vals[3], total).
    Same (student + semester + subject) ki row update hoti hai, nahi hai to nayi judti hai;
    teeno marks khali ho to wo row hata di jaati hai. Dusre subjects ki rows bilkul nahi chhuti."""
    df = cce_marks_load()
    rows = {}
    for _r in df.to_dict(orient="records"):
        rows[_cce_key(_r["Application Number"], _r["Semester/Year"], _r["Paper/Subject"])] = _r
    _sess_default = str(st.session_state.get("p7_session_pick", "") or "").strip()
    stamp = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
    for u in updates:
        k = _cce_key(u["app"], u["scope"], u["paper"])
        if all(v == "" for v in u["vals"]):
            rows.pop(k, None)
            continue
        rows[k] = {
            "Application Number": str(u["app"]).strip(), "Student Name": u["name"], "Roll No.": u["roll"],
            "Semester/Year": str(u["scope"]).strip(), "Paper/Subject": " ".join(str(u["paper"]).split()),
            "CCE-I": u["vals"][0], "CCE-II": u["vals"][1], "CCE-III": u["vals"][2],
            "CCE Total": u["total"], "Updated At": stamp,
            "Session": str(u.get("session") or _sess_default).strip(),
            "Examination": " ".join(str(u.get("exam") or "").split()),
        }
    out = pd.DataFrame(list(rows.values()), columns=CCE_MARKS_COLS) if rows else pd.DataFrame(columns=CCE_MARKS_COLS)
    tmp = CCE_MARKS_FILE + ".tmp"
    out.fillna("").astype(str).to_csv(tmp, index=False)
    os.replace(tmp, CCE_MARKS_FILE)      # beech me band hone par bhi puri file kharab nahi hogi
    # 📋 Foil ki poori student list (marks wale + khali) yaad rakho, taaki backup bilkul foil jaisa dikhe
    try:
        if roster and roster.get("rows"):
            cce_roster_merge(str(roster.get("session") or _sess_default).strip(), roster.get("exam", ""), roster.get("scope", ""), roster["rows"])
            _tz = str(roster.get("session") or _sess_default).strip()
            updates = list(updates) + [dict(session=_tz, _dummy=True)]
    except Exception:
        pass
    # 💾 Har save ke baad us Session ka "CCE Mark Backup - <session>.xlsx" apne aap update (fail ho to save ko nahi rokta)
    try:
        _touched = {str(u.get("session") or _sess_default).strip() for u in updates}
        _touched = _touched or {_sess_default}
        for _s in _touched:
            cce_backup_write(_s, out.fillna("").astype(str))
    except Exception:
        pass

# ==========================================================
# 💾 CCE MARK BACKUP EXCEL
#   File  : cce_mark_backups/CCE Mark Backup - <Session>.xlsx   (jaise "CCE Mark Backup - 2026-27.xlsx")
#   Sheet : har Examination ki ek alag sheet, sheet ka naam = Examination ka naam (jaise "B.A. LL.B. (Law) I Semester")
#   Layout: S. No. | Admission Application No. | Student Name | Father Name | Mother Name | Unique ID | Roll No. | Paper-1..N (CCE-1, CCE-2, CCE-3, Total)  — koi column freeze nahi
# Marks save hote hi ye file apne aap ban/update ho jaati hai.
# ==========================================================
CCE_BACKUP_DIR = "cce_mark_backups"
CCE_BACKUP_COLLEGE = "GOVT. K.R.G. POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)"
CCE_ROSTER_FILE = "cce_backup_roster.csv"
CCE_ROSTER_COLS = ["Session", "Examination", "Scope", "Application Number", "Student Name", "Father Name", "Mother Name", "Unique ID", "Roll No.", "Order"]

def _cce_nat_key(s):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", str(s))]

def cce_exam_name(subject, option, records=None):
    """Foil ke 'Examination:' jaisa naam, jaise 'B.A. LL.B. 1st Semester'.
    Subject filter 'All Subjects' ho to students ki list se Subject/Branch pehchan kar lagata hai."""
    _o = str(option or "").strip()
    _m = re.match(r"(?i)\s*(\d+)\s*(?:st|nd|rd|th)?\s*(sem|year)", _o)
    if _m:
        _n = int(_m.group(1))
        _suf = "th" if 10 <= _n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(_n % 10, "th")
        _sc = f"{_n}{_suf} {'Semester' if _m.group(2).lower() == 'sem' else 'Year'}"
    else:
        _sc = _o
    if _o in ("All Years", "All Year"):
        _sc = ""
    # Examination = P7 ke "Select Subject Filter" + "Select Semester / Year Scope" me jo chuna wahi (koi andaza nahi)
    _sub = "" if str(subject).strip() in ("", "All Subjects") else str(subject).strip()
    return f"{_sub} {_sc}".strip()

def cce_roster_from_records(records_list):
    """Foil ki student list -> dict list (foil wale hi order me): Application No., Name, Father, Mother, Unique ID, Roll No."""
    _c = lambda v: "" if str(v).strip().lower() in ("nan", "none") else str(v).strip()
    out = []
    for _r in records_list:
        out.append({
            "app": _c(_r.get("Admission Application Number", "")),
            "name": _c(_r.get("Student Name", "")),
            "father": _c(_r.get("Father Name", "")),
            "mother": _c(_r.get("Mother Name", "")),
            "uid": _c(_r.get("Unique Id", _r.get("Unique ID", ""))),
            "roll": _c(_r.get("_orig_roll", _r.get("Roll No.", ""))),
        })
    return out

def _cce_roster_load():
    if not os.path.exists(CCE_ROSTER_FILE) or os.path.getsize(CCE_ROSTER_FILE) == 0:
        return pd.DataFrame(columns=CCE_ROSTER_COLS)
    try:
        d = pd.read_csv(CCE_ROSTER_FILE, dtype=str).fillna("")
    except Exception:
        return pd.DataFrame(columns=CCE_ROSTER_COLS)
    for c in CCE_ROSTER_COLS:
        if c not in d.columns:
            d[c] = ""
    return d[CCE_ROSTER_COLS].copy()

def cce_roster_merge(session, exam, scope, rows):
    d = _cce_roster_load()
    d = d[~((d["Session"] == session) & (d["Examination"] == exam))]
    new = pd.DataFrame([[session, exam, scope, x["app"], x["name"], x["father"], x["mother"], x["uid"], x["roll"], str(i)]
                        for i, x in enumerate(rows)], columns=CCE_ROSTER_COLS)
    out = pd.concat([d, new], ignore_index=True)
    tmp = CCE_ROSTER_FILE + ".tmp"
    out.astype(str).to_csv(tmp, index=False)
    os.replace(tmp, CCE_ROSTER_FILE)

def cce_backup_path(session):
    _s = re.sub(r'[\\/:*?"<>|]', "-", str(session or "").strip()) or "Session not recorded"
    return os.path.join(CCE_BACKUP_DIR, f"CCE Mark Backup - {_s}.xlsx")

def cce_backup_sessions(df=None):
    df = cce_marks_load() if df is None else df
    return sorted({str(s).strip() for s in df["Session"].tolist()}, reverse=True)

def _cce_n_papers(scope):
    m = re.match(r"(?i)\s*(\d+)\s*(?:st|nd|rd|th)?\s*(sem)", str(scope or ""))
    if not m:
        m2 = re.match(r"(?i)\s*(VII|VIII|IX|X|XI|XII)\s+sem", str(scope or ""))
        return 5 if m2 else 6
    return 5 if int(m.group(1)) >= 7 else 6

_CCE_ONLY_SC = re.compile(r"(?i)^\s*(?:\d+\s*(?:st|nd|rd|th)?|[ivx]+)\s*(?:sem\w*|year)\.?\s*$")

def _cce_fix_exams(items):
    """items: [(exam, scope, app)] -> exam naam list. Jahan naam sirf '1st Sem.' jaisa hai wahan Master DB se
    Subject/Branch/Degree (jo us semester ke sabhi students me ek hi ho) lagakar 'B.A. LL.B. 1st Semester' banata hai."""
    try:
        mdb = load_live_data().to_dict(orient="records")
        cols = ("Subject", "Branch", "Degree")
        a2 = {c: {} for c in cols}
        for r in mdb:
            ak = str(r.get("Admission Application Number", "")).strip()
            for c in cols:
                v = str(r.get(c, "")).strip()
                if ak and v and v.lower() not in ("nan", "none"):
                    a2[c][ak] = v
        bases = []
        for ex, sc, ap in items:
            ex = " ".join(str(ex).split())
            bases.append(cce_exam_name("", str(sc).strip() or ex) if (not ex or _CCE_ONLY_SC.match(ex)) else None)
        subj = {}
        for b in set(x for x in bases if x):
            apps = {str(ap).strip() for (ex, sc, ap), bb in zip(items, bases) if bb == b}
            for c in cols:
                vals = {a2[c][a] for a in apps if a in a2[c]}
                if len(vals) == 1:
                    subj[b] = vals.pop(); break
        return [(" ".join(str(ex).split()) if b is None else (f"{subj[b]} {b}" if b in subj else b))
                for (ex, sc, ap), b in zip(items, bases)]
    except Exception:
        return [" ".join(str(ex).split()) for ex, sc, ap in items]

def cce_backup_bytes(session, df=None):
    """Ek Session ka backup workbook — F7 foil jaisa layout, har Examination ki alag sheet (sheet ka naam = Examination)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    df = cce_marks_load() if df is None else df
    sess = str(session or "").strip()
    d = df[df["Session"].astype(str).str.strip() == sess].copy()
    ro = _cce_roster_load()
    ro = ro[ro["Session"].astype(str).str.strip() == sess].copy()
    # 🆕 Examination naam foil jaisa hi: agar marks-row me naam khali ho ya sirf "1st Sem." jaisa Scope ho,
    # to usi student (Application No. + Scope) ka foil wala Examination naam roster se uthao; na mile to
    # foil jaisa "1st Semester" banao (foil me 'Sem.' => 'Semester' hi dikhta hai).
    _rx_app, _rx_scope = {}, {}
    for _rr in ro.to_dict(orient="records"):
        _en = " ".join(str(_rr.get("Examination", "")).split())
        _sc = str(_rr.get("Scope", "")).strip().upper()
        if not _en or _en.upper() == _sc:
            continue
        _rx_app[(str(_rr.get("Application Number", "")).strip(), _sc)] = _en
        _rx_scope.setdefault(_sc, set()).add(_en)
    def _ex_resolve(e, s, a):
        e = " ".join(str(e).split()); s = str(s).strip(); su = s.upper()
        if e and e.upper() != su:
            return e
        hit = _rx_app.get((str(a).strip(), su))
        if hit:
            return hit
        if len(_rx_scope.get(su, ())) == 1:
            return next(iter(_rx_scope[su]))
        return cce_exam_name("", s or e) or e or s
    d["_ex"] = [_ex_resolve(e, s, a) for e, s, a in zip(d["Examination"], d["Semester/Year"], d["Application Number"])]
    # Naam me Subject na ho (sirf "1st Semester") to Master Database se uska Subject/Degree jodo (jab us semester ke sab students ka ek hi ho)
    d["_ex"] = _cce_fix_exams(list(zip(d["_ex"], d["Semester/Year"], d["Application Number"]))) if len(d) else []
    # Examination ka naam bilkul wahi jo entry ke waqt foil me dikha tha (koi badlav nahi)
    ro["Examination"] = [_ex_resolve(e, s, a) for e, s, a in zip(ro["Examination"], ro["Scope"], ro["Application Number"])]
    ro["Examination"] = _cce_fix_exams(list(zip(ro["Examination"], ro["Scope"], ro["Application Number"]))) if len(ro) else []
    exams = sorted(set(d["_ex"].tolist()) | set(ro["Examination"].tolist()), key=_cce_nat_key) or ["No Data"]
    wb = Workbook(); wb.remove(wb.active)
    thin = Side(style="thin", color="000000"); box = Border(left=thin, right=thin, top=thin, bottom=thin)
    ctr = Alignment(horizontal="center", vertical="center", wrap_text=True)
    bold = Font(bold=True); small = Font(size=9)
    used = set()
    def _cv(v):
        try:
            f = float(v); return int(f) if f == int(f) else f
        except Exception:
            return v
    for ex in exams:
        nm = re.sub(r'[\\/*?:\[\]]', "-", ex).strip() or "Sheet"
        # Excel sheet naam max 31 akshar: lamba ho to pehle "Semester"->"Sem." phir Subject ka hissa chhota (Semester/Year wala ant bacha rehta hai)
        if len(nm) > 31:
            nm = re.sub(r"(?i)\bSemester\b", "Sem.", nm)
        if len(nm) > 31:
            _mm = re.search(r"(?i)\s*(\d+\s*(?:st|nd|rd|th)\s*(?:sem\.?|semester|year))\s*$", nm)
            if _mm:
                _tail = " " + _mm.group(1).strip()
                nm = nm[:max(1, 31 - len(_tail))].rstrip() + _tail
            nm = nm[:31]
        base, n = nm, 2
        while nm.lower() in used:
            nm = f"{base[:28]}-{n}"; n += 1
        used.add(nm.lower())
        ws = wb.create_sheet(nm)
        ds = d[d["_ex"] == ex]
        rs = ro[ro["Examination"] == ex].copy()
        scope = (ds["Semester/Year"].iloc[0] if len(ds) else (rs["Scope"].iloc[0] if len(rs) else ex))
        npap = _cce_n_papers(scope)
        papers = [f"Paper {k}" for k in range(1, npap + 1)]
        pk = {_cce_norm_paper(p) for p in papers}
        papers += sorted({str(x) for x in ds["Paper/Subject"] if _cce_norm_paper(x) not in pk}, key=_cce_nat_key)
        ID_HDRS = ["S. No.", "Admission Application No.", "Student Name", "Father Name", "Mother Name", "Unique ID", "Roll No."]
        NID = len(ID_HDRS)
        ncol = NID + 4 * len(papers)
        last = get_column_letter(ncol)
        ws.merge_cells(f"A1:{last}1"); ws["A1"] = CCE_BACKUP_COLLEGE
        ws["A1"].font = Font(bold=True, size=13); ws["A1"].alignment = ctr
        ws["A2"] = f"Examination: {ex}"; ws["A2"].font = bold
        ws[f"{last}2"] = f"Session: {sess or '-'}"; ws[f"{last}2"].font = bold
        ws[f"{last}2"].alignment = Alignment(horizontal="right")
        ws.merge_cells(f"A3:{last}3"); ws["A3"] = "CCE List (Internal Evaluation)"
        ws["A3"].font = Font(bold=True, size=12); ws["A3"].alignment = ctr
        ws.merge_cells(f"A4:{last}4"); ws["A4"] = "FOIL"
        ws["A4"].font = Font(bold=True, size=12); ws["A4"].alignment = ctr
        for i, h in enumerate(ID_HDRS, start=1):
            ws.merge_cells(start_row=5, start_column=i, end_row=6, end_column=i)
            c = ws.cell(5, i, h); c.font = bold; c.alignment = ctr; c.border = box; ws.cell(6, i).border = box
        for k, p in enumerate(papers):
            c0 = NID + 1 + 4 * k
            ws.merge_cells(start_row=5, start_column=c0, end_row=5, end_column=c0 + 3)
            subj = ""
            try:
                subj = _p7_subj_get(scope, p)
            except Exception:
                subj = ""
            lab = re.sub(r"(?i)^paper\s+(\d+)$", r"Paper-\1", p) + (f"\n{subj}" if subj else "")
            c = ws.cell(5, c0, lab); c.font = bold; c.alignment = ctr
            for j in range(4):
                ws.cell(5, c0 + j).border = box
                h = ws.cell(6, c0 + j, ["CCE-1", "CCE-2", "CCE-3", "Total"][j]); h.font = Font(bold=True, size=9); h.alignment = ctr; h.border = box
        ws.row_dimensions[5].height = 30
        # students: foil ki poori list (order me), phir marks wale jo list me nahi
        marks = {}
        for r in ds.to_dict(orient="records"):
            a = str(r["Application Number"]).strip()
            m = marks.setdefault(a, {"roll": "", "name": "", "m": {}})
            m["roll"] = m["roll"] or str(r["Roll No."]).strip(); m["name"] = m["name"] or str(r["Student Name"]).strip()
            m["m"][_cce_norm_paper(r["Paper/Subject"])] = [str(r["CCE-I"]).strip(), str(r["CCE-II"]).strip(), str(r["CCE-III"]).strip(), str(r["CCE Total"]).strip()]
        lst, seen = [], set()
        if len(rs):
            rs["_o"] = rs["Order"].map(lambda x: int(x) if str(x).isdigit() else 0)
            for _, r in rs.sort_values("_o").iterrows():
                a = str(r["Application Number"]).strip()
                lst.append({"app": a, "name": str(r["Student Name"]).strip() or marks.get(a, {}).get("name", ""),
                            "father": str(r["Father Name"]).strip(), "mother": str(r["Mother Name"]).strip(),
                            "uid": str(r["Unique ID"]).strip(), "roll": str(r["Roll No."]).strip() or marks.get(a, {}).get("roll", "")})
                if a: seen.add(a)
        extra = [{"app": a, "name": m["name"], "father": "", "mother": "", "uid": "", "roll": m["roll"]}
                 for a, m in marks.items() if a not in seen]
        extra.sort(key=lambda x: _cce_nat_key(x["roll"] or "~"))
        lst += extra
        # Master Database se khali Name/Father/Mother/Unique ID/Roll bharo (Application No. se match)
        try:
            _mdb = load_live_data()
            _mp = {}
            for _mr in _mdb.to_dict(orient="records"):
                _ak = str(_mr.get("Admission Application Number", "")).strip()
                if _ak and _ak.lower() != "nan":
                    _mp[_ak] = _mr
            for s in lst:
                _mr = _mp.get(s["app"])
                if not _mr:
                    continue
                for _k, _col in (("name", "Student Name"), ("father", "Father Name"), ("mother", "Mother Name"), ("uid", "Unique ID"), ("roll", "Roll No.")):
                    if not str(s.get(_k, "")).strip():
                        _v = str(_mr.get(_col, "")).strip()
                        s[_k] = "" if _v.lower() in ("nan", "none") else _v
        except Exception:
            pass
        for i, s in enumerate(lst, start=1):
            rr = 6 + i
            app = s["app"]
            for ci, v in enumerate([i, app, s["name"], s["father"], s["mother"], s["uid"], s["roll"]], start=1):
                ws.cell(rr, ci, v)
            ws.cell(rr, 1).font = bold
            mm = marks.get(app, {}).get("m", {}) if app else {}
            for k, p in enumerate(papers):
                for j, v in enumerate(mm.get(_cce_norm_paper(p), ["", "", "", ""])):
                    ws.cell(rr, NID + 1 + 4 * k + j, _cv(v)).font = small
            for ci in range(1, ncol + 1):
                c = ws.cell(rr, ci); c.border = box
                c.alignment = Alignment(horizontal="left" if ci in (3, 4, 5) else "center", vertical="center")
        for ci, w in enumerate([6, 22, 24, 22, 22, 16, 14], start=1):
            ws.column_dimensions[get_column_letter(ci)].width = w
        for ci in range(NID + 1, ncol + 1):
            ws.column_dimensions[get_column_letter(ci)].width = 6.5
        ws.freeze_panes = None   # koi row/column freeze nahi
        ws.page_setup.orientation = "landscape"; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    bio = io.BytesIO(); wb.save(bio)
    return bio.getvalue()

def _cce_rs_val(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return str(int(v)) if v == int(v) else str(round(v, 2))
    return " ".join(str(v).split())

def cce_restore_parse(file_bytes, default_session=""):
    """CCE Mark Backup Excel (har sheet = ek Examination) padhkar list banata hai:
    [{sheet, exam, session, scope, roster[], updates[], students, warn}] — abhi kuch save nahi karta."""
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(file_bytes), data_only=True)
    ID_MAP = {"admission application no.": "app", "student name": "name", "father name": "father",
              "mother name": "mother", "unique id": "uid", "roll no.": "roll"}
    out = []
    for ws in wb.worksheets:
        ex, sess = "", ""
        for r in range(1, 5):
            for c in range(1, ws.max_column + 1):
                v = ws.cell(r, c).value
                if isinstance(v, str):
                    vs = v.strip()
                    if vs.lower().startswith("examination:") and not ex:
                        ex = " ".join(vs.split(":", 1)[1].split())
                    elif vs.lower().startswith("session:") and not sess:
                        sess = vs.split(":", 1)[1].strip()
        if sess == "-":
            sess = ""
        info = {"sheet": ws.title, "exam": ex or ws.title, "session": sess or default_session,
                "scope": "", "roster": [], "updates": [], "students": 0, "warn": ""}
        out.append(info)
        _ms = list(re.finditer(r"(?i)(\d+)\s*(?:st|nd|rd|th)?\s*(sem(?:ester)?|year)", info["exam"]))
        if not _ms:
            info["warn"] = "Examination naam me Semester/Year nahi mila"
            continue
        _n = int(_ms[-1].group(1))
        _suf = "th" if 10 <= _n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(_n % 10, "th")
        info["scope"] = f"{_n}{_suf} " + ("Sem." if _ms[-1].group(2).lower().startswith("sem") else "Year")
        hdr = None
        for r in range(1, 15):
            v = ws.cell(r, 1).value
            if isinstance(v, str) and v.strip().lower().replace(" ", "") == "s.no.":
                hdr = r
                break
        if hdr is None:
            info["warn"] = "Header row (S. No.) nahi mili"
            continue
        idc, pcols = {}, []
        for c in range(1, ws.max_column + 1):
            h = ws.cell(hdr, c).value
            if h is None or str(h).strip() == "":
                continue
            tt = str(h).strip()
            key = ID_MAP.get(" ".join(tt.lower().split()))
            if key:
                idc[key] = c
            elif tt.lower().replace(" ", "") != "s.no.":
                lab = tt.split("\n")[0].strip()
                mp = re.match(r"(?i)^paper\s*-?\s*(\d+)$", lab)
                pcols.append((c, f"Paper {int(mp.group(1))}" if mp else lab))
        if "app" not in idc:
            info["warn"] = "Admission Application No. column nahi mila"
            continue
        g = lambda r, k: _cce_rs_val(ws.cell(r, idc[k]).value) if k in idc else ""
        for r in range(hdr + 2, ws.max_row + 1):
            app, name = g(r, "app"), g(r, "name")
            if not app and not name:
                continue
            st_row = {"app": app, "name": name, "father": g(r, "father"), "mother": g(r, "mother"),
                      "uid": g(r, "uid"), "roll": g(r, "roll")}
            info["roster"].append(st_row)
            if not app:
                continue
            info["students"] += 1
            for c0, paper in pcols:
                vals = [_cce_rs_val(ws.cell(r, c0 + j).value) for j in range(4)]
                vals[:3] = [_cce_mark_fmt(x) for x in vals[:3]]
                if all(v == "" for v in vals[:3]):
                    continue
                info["updates"].append({"app": app, "scope": info["scope"], "paper": paper, "exam": info["exam"],
                                        "name": name, "roll": st_row["roll"], "vals": vals[:3], "total": vals[3],
                                        "session": info["session"]})
    return out

def cce_restore_apply(parsed, overwrite=False):
    """parse ki hui list ko Marks Database me bharta hai (Application No. + Semester + Paper se match).
    overwrite=False => jahan marks pehle se saved hain wahan nahi badalta, sirf khali jagah bharta hai."""
    existing = cce_marks_index(cce_marks_load())
    n_marks = n_skip = n_sheets = 0
    for p in parsed:
        if not p["scope"] or not (p["updates"] or p["roster"]):
            continue
        ups = []
        for u in p["updates"]:
            if not overwrite:
                old = existing.get(_cce_key(u["app"], u["scope"], u["paper"]))
                if old and any(x for x in old):
                    n_skip += 1
                    continue
            ups.append(u)
        cce_marks_save(ups, roster=({"exam": p["exam"], "scope": p["scope"], "rows": p["roster"], "session": p["session"]}
                                    if p["roster"] else None))
        n_marks += len(ups)
        n_sheets += 1
    return n_sheets, n_marks, n_skip

def cce_backup_files():
    """cce_mark_backups/ folder me padi backup Excel files ki list [(session, path)]."""
    out = []
    try:
        for _fn in sorted(os.listdir(CCE_BACKUP_DIR)):
            _m = re.match(r"^CCE Mark Backup - (.*)\.xlsx$", _fn)
            if _m:
                out.append((_m.group(1), os.path.join(CCE_BACKUP_DIR, _fn)))
    except Exception:
        pass
    return out

def cce_backup_delete(session, with_marks=False):
    """Ek Session ki backup Excel file delete karta hai. with_marks=True ho to us Session ke saved marks
    (Marks Database) aur student-list (roster) bhi hata deta hai. Return: (file_deleted, marks_rows_deleted)."""
    _file_del, _rows_del = False, 0
    _p = cce_backup_path(session)
    if os.path.exists(_p):
        os.remove(_p)
        _file_del = True
    if with_marks:
        _sess = str(session or "").strip()
        _df = cce_marks_load()
        _keep = _df[_df["Session"].astype(str).str.strip() != _sess]
        _rows_del = len(_df) - len(_keep)
        _tmp = CCE_MARKS_FILE + ".tmp"
        _keep.fillna("").astype(str).to_csv(_tmp, index=False)
        os.replace(_tmp, CCE_MARKS_FILE)
        _ro = _cce_roster_load()
        _ro = _ro[_ro["Session"].astype(str).str.strip() != _sess]
        _tmp2 = CCE_ROSTER_FILE + ".tmp"
        _ro.astype(str).to_csv(_tmp2, index=False)
        os.replace(_tmp2, CCE_ROSTER_FILE)
    return _file_del, _rows_del

def cce_backup_write(session, df=None):
    """Backup workbook ko disk par (cce_mark_backups/) safe tareeke se likhta hai."""
    os.makedirs(CCE_BACKUP_DIR, exist_ok=True)
    p = cce_backup_path(session)
    tmp = p + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(cce_backup_bytes(session, df))
    os.replace(tmp, p)
    return p

@st.cache_data(show_spinner=False)
def get_image_base64(path):
    if os.path.exists(path):
        with open(path, "rb") as image_file:
            return f"data:image/png;base64,{base64.b64encode(image_file.read()).decode()}"
    return ""

# ==========================================================
# 🧠 स्टेप 3: सेशन स्टेट वेरिएबल्स इनिशियलाइज़ेशन
# ==========================================================
if "pre_login_config" not in st.session_state or not isinstance(st.session_state.pre_login_config, dict):
    st.session_state.pre_login_config = load_pre_login_config()

if "dynamic_lists" not in st.session_state:
    st.session_state.dynamic_lists = load_dynamic_lists()

if "p1_dropdown_schemas" not in st.session_state:
    st.session_state.p1_dropdown_schemas = {
        "file_types": [
            "admission file", "admission fee file", "unique id file", 
            "roll no file", "enrollment file", "promotion file", "result file"
        ],
        "academic_years": [str(year) for year in range(2014, 2027)],
        "academic_sessions": [f"{year}-{str(year+1)[2:]}" for year in range(2014, 2027)]
    }

if "credentials" not in st.session_state or len(st.session_state.credentials) < 14:
    st.session_state.credentials = load_credentials()

if "column_mappings" not in st.session_state: 
    st.session_state.column_mappings = load_column_mappings()

if "panel_names" not in st.session_state or set(st.session_state.panel_names.keys()) != set(DEFAULT_PANELS.keys()):
    st.session_state.panel_names = load_panel_names()

if "notice_text" not in st.session_state:
    st.session_state.notice_text = load_notice_board()

if "user_role" not in st.session_state: st.session_state.user_role = None  
if "logged_username" not in st.session_state: st.session_state.logged_username = None
if "show_login_form" not in st.session_state: st.session_state.show_login_form = False
if "admin_columns_order" not in st.session_state: st.session_state.admin_columns_order = DEFAULT_COLUMNS.copy()
if "admin_lock_state" not in st.session_state: st.session_state.admin_lock_state = True
if "admin_unhide_edit" not in st.session_state: st.session_state.admin_unhide_edit = False
if "admin_unhide_move" not in st.session_state: st.session_state.admin_unhide_move = False
if "admin_hide_master_data" not in st.session_state: st.session_state.admin_hide_master_data = False
if "cce_foil_generated" not in st.session_state: st.session_state.cce_foil_generated = False
if "p10_reg_list_generated" not in st.session_state: st.session_state.p10_reg_list_generated = False

# 🆕 फ़ाइल अपलोडर को खाली करने के लिए काउंटर (P1 ऑटो-क्लियर मैकेनिज्म हेतु)
if "uploader_key_counter" not in st.session_state:
    st.session_state.uploader_key_counter = 0

for k in DEFAULT_PANELS.keys():
    if f"hide_panel_{k}" not in st.session_state: st.session_state[f"hide_panel_{k}"] = False

# ==========================================================
# 🧠 स्टेप 3.5: मास्टर रिपॉजिटरी लोड और ऑटो-ईयर कैलकुलेशन इंजन (Duration Based)
# ==========================================================
import numpy as _np_fast

def _vectorized_current_year(df, highest_admission_year):
    """calculate_current_academic_year जैसा ही नियम, पर पूरे DataFrame पर एक साथ (row-by-row apply से कई गुना तेज़)।"""
    n = len(df)
    empty = pd.Series([""] * n, index=df.index)
    dur_s = df["Duration"].astype(str).str.strip() if "Duration" in df.columns else empty
    adm_s = df["Admission Year"].astype(str).str.strip() if "Admission Year" in df.columns else empty
    dur_s = dur_s.where(~dur_s.str.lower().str.contains("hour", na=False), "1")   # "30 Hours" jaisa short course = 1 saal
    dur = pd.to_numeric(dur_s, errors="coerce")
    adm = pd.to_numeric(adm_s, errors="coerce")
    bad = (dur_s.eq("") | dur_s.str.lower().eq("nan") | dur_s.eq("0")
           | ~_np_fast.isfinite(dur) | ~_np_fast.isfinite(adm))
    dur_i = _np_fast.trunc(dur.where(~bad, 0))
    adm_i = _np_fast.trunc(adm.where(~bad, 0))
    diff = highest_admission_year - adm_i
    ordinals = {0: "1st Year", 1: "2nd Year", 2: "3rd Year", 3: "4th Year", 4: "5th Year", 5: "6th Year"}
    lbl = diff.map(ordinals)
    lbl = lbl.where(lbl.notna(), (diff + 1).astype("int64").astype(str) + "th Year")
    status = df["Status"].astype(str).str.strip().str.upper() if "Status" in df.columns else empty
    after = _np_fast.where(status.eq("EX-STUDENT"), "EX-STUDENT", "Passout").astype(object)
    inside = (diff >= 0) & (diff < dur_i)
    res = _np_fast.select(
        [bad.to_numpy(), inside.to_numpy(), (diff >= dur_i).to_numpy()],
        [_np_fast.full(n, "plz Fill the Duretion", dtype=object), lbl.to_numpy(dtype=object), after],
        default="1st Year")
    return pd.Series(res, index=df.index)

# 1. डेटाबेस से मूल डेटा लोड करें
live_db = load_live_data()

# 2. कोर्स Duration के आधार पर लाइव ऑटोमैटिक ईयर कैलकुलेशन इंजन
if not live_db.empty and "Admission Year" in live_db.columns:
    try:
        # एडमिशन ईयर कॉलम से सबसे हाईएस्ट (लेटेस्ट) साल ढूंढें
        valid_years = pd.to_numeric(live_db["Admission Year"], errors='coerce').dropna()
        if not valid_years.empty:
            highest_admission_year = int(valid_years.max())
            
            # प्रत्येक रो के लिए लाइव एडमिशन ईयर और कोर्स Duration के आधार पर कैलकुलेट करें
            def calculate_current_academic_year(row):
                try:
                    row_admission_year = row.get("Admission Year", "")
                    student_status = str(row.get("Status", "")).strip().upper()
                    
                    # Duration कॉलम का मान निकालें और स्पेस साफ़ करें
                    duration_val = str(row.get("Duration", "")).strip()
                    
                    # 🚨 नियम: यदि Duration कॉलम खाली है, nan है, तो सीधे अलर्ट दिखाएँ
                    if not duration_val or duration_val == "" or duration_val.lower() == "nan" or duration_val == "0":
                        return "plz Fill the Duretion"
                    
                    max_duration = 1 if "hour" in duration_val.lower() else int(float(duration_val))
                    adm_yr = int(float(row_admission_year))
                    year_diff = highest_admission_year - adm_yr
                    
                    # यदि अंतर कोर्स की अवधि के अंदर है (जैसे 1st Year से 6th Year तक)
                    if 0 <= year_diff < max_duration:
                        if year_diff == 0: return "1st Year"
                        elif year_diff == 1: return "2nd Year"
                        elif year_diff == 2: return "3rd Year"
                        elif year_diff == 3: return "4th Year"
                        elif year_diff == 4: return "5th Year"
                        elif year_diff == 5: return "6th Year"
                        else: return f"{year_diff + 1}th Year"
                    
                    # यदि अंतर कोर्स की अवधि के बराबर या उससे ज़्यादा हो चुका है
                    elif year_diff >= max_duration:
                        if student_status == "EX-STUDENT":
                            return "EX-STUDENT"
                        else:
                            return "Passout"
                    else:
                        return "1st Year"
                except:
                    return "plz Fill the Duretion"
            
            # पूरे डेटाबेस ग्रिड को लाइव अपडेट करें
            # ⚡ पहले हर row पर Python function चलता था (धीमा) — अब वही नियम vectorized (पूरे कॉलम पर एक साथ) चलते हैं
            _cur_year_series = _vectorized_current_year(live_db, highest_admission_year)
            if "Current Year" in live_db.columns:
                live_db["Current Year"] = _cur_year_series
            if "Year" in live_db.columns:
                live_db["Year"] = _cur_year_series
                
    except Exception as auto_yr_err:
        st.error(f"करंट ईयर ऑटो-कैलकुलेशन इंजन में तकनीकी समस्या: {auto_yr_err}")

# पी12 और कॉलम मैपिंग के लिए यूटिलिटी फ़ंक्शंस
def get_display_name(internal_col_name):
    return st.session_state.column_mappings.get(internal_col_name, internal_col_name)

def get_panel_title(panel_id):
    return st.session_state.panel_names.get(panel_id, DEFAULT_PANELS[panel_id])

# ==========================================================
# 🔎 P15 इनलाइन-फ़िल्टर टेबल: हेडर-रो और पहली डेटा-रो के ठीक बीच में हर कॉलम का सर्च बॉक्स
#    (Streamlit की st.dataframe में यह सुविधा नहीं है, इसलिए यह एक हल्की HTML/JS टेबल है।
#     फ़िल्टर ब्राउज़र में ही चलता है — टाइप करते ही लाइव, पेज रीलोड/रीरन नहीं होता।)
#    - कई कॉलम में एक साथ टेक्स्ट भरें तो सभी शर्तें साथ (AND) लागू होती हैं (Contains, केस-इनसेंसिटिव)
#    - हेडर पर क्लिक करने से Sort (▲/▼); हेडर और सर्च-रो स्क्रॉल करने पर ऊपर चिपकी रहती हैं
# ==========================================================
_INLINE_FILTER_TABLE_HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
*{box-sizing:border-box}
html,body{margin:0;padding:0;background:transparent}
body{font-family:"Inter","Source Sans Pro","Segoe UI","Noto Sans Devanagari","Nirmala UI",Arial,sans-serif;font-size:13.5px;color:#1B2430}
#bar{display:flex;justify-content:space-between;align-items:center;min-height:30px;padding:0 4px 6px;font-size:13px;color:#0F2A4A}
#clr{display:none;border:1.5px solid #0F2A4A;background:#fff;border-radius:8px;padding:4px 12px;font-size:12px;font-weight:600;cursor:pointer;color:#0F2A4A}
#clr:hover{background:#0F2A4A;color:#fff}
#wrap{border:1px solid #DCE3EC;border-radius:12px;overflow:auto;height:__HEIGHT__px;background:#fff;box-shadow:0 4px 18px rgba(15,42,74,.10)}
table{border-collapse:separate;border-spacing:0;table-layout:fixed;min-width:100%}
th,td{padding:0 12px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border-bottom:1px solid #EEF1F6;border-right:1px solid #F3F5F9;text-align:left}
td{height:35px;line-height:20px}
td.n{text-align:center;color:#0F2A4A;font-weight:700;background:#F5F7FA}
thead th{position:sticky;z-index:2}
thead tr.h th{top:0;height:36px;font-weight:600;font-size:13px;letter-spacing:.2px;color:#fff;text-align:center;background:linear-gradient(135deg,#0F2A4A 0%,#1D4A7A 100%);border-right:1px solid rgba(255,255,255,.14);border-bottom:2px solid #C9973F;cursor:pointer;user-select:none}
thead tr.h th:hover{background:linear-gradient(135deg,#1D4A7A 0%,#2A5F9A 100%)}
thead tr.f th{top:36px;height:40px;padding:4px 6px;background:#EEF2F8;border-bottom:1px solid #DCE3EC;cursor:default}
thead tr.f input{width:100%;height:30px;border:1px solid #DCE3EC;background:#fff;border-radius:8px;padding:0 9px;font-size:12.5px;font-family:inherit;color:#1B2430;outline:none}
thead tr.f input:focus{border-color:#C9973F;box-shadow:0 0 0 2px rgba(201,151,63,.25)}
.ar{font-style:normal;font-size:10px;color:#F2C879}
tbody tr:nth-child(even) td{background:#FAFBFD}
tbody tr:nth-child(even) td.n{background:#F5F7FA}
tbody tr:hover td{background:#FFF6E3}
td.ph{padding:0 4px;text-align:center;vertical-align:middle}
img.pimg{display:inline-block;height:__PH__px;width:auto;max-width:100%;object-fit:cover;border-radius:4px;border:1px solid #DCE3EC;vertical-align:middle;cursor:zoom-in;transition:box-shadow .15s}
img.pimg:hover{box-shadow:0 0 0 2px #C9973F}
#zoom{display:none;position:fixed;z-index:9999;padding:5px;background:#fff;border:2px solid #C9973F;border-radius:10px;box-shadow:0 10px 30px rgba(15,42,74,.35);pointer-events:none}
#zoom img{display:block;border-radius:6px}
</style><style id="rhs"></style></head>
<body>
<div id="bar"><span id="cnt"></span><button id="clr" type="button">🧹 सर्च साफ़ करें</button></div>
<div id="zoom"><img id="zimg" alt=""></div>
<div id="wrap"><table id="tbl"><colgroup id="cg"></colgroup><thead id="thead"></thead><tbody id="tbody"></tbody></table></div>
<script>
(function(){
var D = __DATA__;
var SYNC = "__SYNC__";
var H = D.headers, R = D.rows, W = D.widths;
var N = R.length, C = H.length;
var HAS_PH = (H.indexOf('Photo') >= 0);
var RH = HAS_PH ? 56 : 35, BUF = 10, HEAD_H = 36, FILT_H = 40;
document.getElementById('rhs').textContent = 'td{height:' + RH + 'px}';
var wrap = document.getElementById('wrap');
var thead = document.getElementById('thead');
var tbody = document.getElementById('tbody');
var cnt = document.getElementById('cnt');
var clr = document.getElementById('clr');
var filters = []; for (var z = 0; z < C; z++) filters.push('');
var sortCol = -1, sortDir = 1, view = [], timer = null, ticking = false;

function esc(s){ return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }

var cg = '<col style="width:64px">', total_w = 64;
for (var w = 0; w < C; w++) { cg += '<col style="width:' + W[w] + 'px">'; total_w += W[w]; }
document.getElementById('cg').innerHTML = cg;
document.getElementById('tbl').style.width = total_w + 'px';

var h1 = '<tr class="h"><th>S.No.</th>', h2 = '<tr class="f"><th></th>';
for (var i = 0; i < C; i++) {
  h1 += '<th data-c="' + i + '" title="' + esc(H[i]) + '"><span>' + esc(H[i]) + '</span><i class="ar"> ⇅</i></th>';
  h2 += '<th><input type="text" data-c="' + i + '" placeholder="🔎 खोजें..." autocomplete="off"></th>';
}
thead.innerHTML = h1 + '</tr>' + h2 + '</tr>';

function dk(v){ var p = v.split('/'); if (p.length !== 3 || p[2].length !== 4) return v; return p[2] + ('0' + p[1]).slice(-2) + ('0' + p[0]).slice(-2); }
function cmp(x, y){
  x = dk(x); y = dk(y);
  var nx = Number(x), ny = Number(y);
  if (x.trim() !== '' && y.trim() !== '' && isFinite(nx) && isFinite(ny)) return nx - ny;
  return x.localeCompare(y, undefined, {numeric: true, sensitivity: 'base'});
}

function updateArrows(){
  var ths = thead.querySelectorAll('tr.h th[data-c]');
  for (var k = 0; k < ths.length; k++) {
    var c = +ths[k].getAttribute('data-c');
    ths[k].querySelector('.ar').textContent = (c === sortCol) ? (sortDir === 1 ? ' ▲' : ' ▼') : ' ⇅';
  }
}

function render(){
  var total = view.length, top = wrap.scrollTop, ch = wrap.clientHeight, hh = HEAD_H + FILT_H;
  var s = Math.max(0, Math.floor((top - hh) / RH) - BUF);
  var e = Math.min(total, Math.ceil((top + ch - hh) / RH) + BUF);
  if (e < s) e = s;
  var html = '';
  if (total === 0) {
    html = '<tr><td colspan="' + (C + 1) + '" style="height:70px;text-align:center;color:#888">कोई रिकॉर्ड मैच नहीं हुआ</td></tr>';
  } else {
    if (s > 0) html += '<tr><td colspan="' + (C + 1) + '" style="height:' + (s * RH) + 'px;padding:0;border:0"></td></tr>';
    for (var p = s; p < e; p++) {
      var row = R[view[p]];
      html += '<tr><td class="n">' + (p + 1) + '</td>';
      for (var c = 0; c < C; c++) {
        var v = row[c];
        if (v.indexOf('data:image/') === 0) { html += '<td class="ph"><img class="pimg" src="' + v + '"></td>'; continue; }
        html += (v.length > 18) ? '<td title="' + esc(v) + '">' + esc(v) + '</td>' : '<td>' + esc(v) + '</td>';
      }
      html += '</tr>';
    }
    if (e < total) html += '<tr><td colspan="' + (C + 1) + '" style="height:' + ((total - e) * RH) + 'px;padding:0;border:0"></td></tr>';
  }
  tbody.innerHTML = html;
}

function recompute(){
  var act = [];
  for (var c = 0; c < C; c++) if (filters[c] !== '') act.push(c);
  var out = [];
  for (var i = 0; i < N; i++) {
    var row = R[i], ok = true;
    for (var k = 0; k < act.length; k++) {
      if (row[act[k]].toLowerCase().indexOf(filters[act[k]]) === -1) { ok = false; break; }
    }
    if (ok) out.push(i);
  }
  if (sortCol >= 0) {
    var sc = sortCol, sd = sortDir;
    out.sort(function(a, b){
      var x = R[a][sc], y = R[b][sc];
      if (x === '' && y === '') return 0;
      if (x === '') return 1;
      if (y === '') return -1;
      return sd * cmp(x, y);
    });
  }
  view = out;
  if (SYNC) window.P4_VIEW = {key: SYNC, n: N, view: out.slice()};
  if (act.length) {
    cnt.innerHTML = '🔎 सर्च फ़िल्टर सक्रिय है — कुल <b>' + out.length + '</b> रिकॉर्ड मैच हुए (पूरे <b>' + N + '</b> रिकॉर्ड्स में से)।';
    clr.style.display = 'inline-block';
  } else {
    cnt.innerHTML = '';
    clr.style.display = 'none';
  }
  render();
}

thead.addEventListener('input', function(ev){
  var t = ev.target;
  if (t.tagName !== 'INPUT') return;
  filters[+t.getAttribute('data-c')] = t.value.trim().toLowerCase();
  clearTimeout(timer);
  timer = setTimeout(function(){ wrap.scrollTop = 0; recompute(); }, 120);
});

thead.addEventListener('click', function(ev){
  var th = ev.target.closest ? ev.target.closest('tr.h th') : null;
  if (!th) return;
  var c = th.getAttribute('data-c');
  if (c === null) return;
  c = +c;
  if (sortCol === c) { if (sortDir === 1) sortDir = -1; else { sortCol = -1; sortDir = 1; } }
  else { sortCol = c; sortDir = 1; }
  updateArrows();
  recompute();
});

clr.addEventListener('click', function(){
  var ins = thead.querySelectorAll('tr.f input');
  for (var k = 0; k < ins.length; k++) ins[k].value = '';
  for (var z2 = 0; z2 < C; z2++) filters[z2] = '';
  wrap.scrollTop = 0;
  recompute();
});

wrap.addEventListener('scroll', function(){
  if (ticking) return;
  ticking = true;
  requestAnimationFrame(function(){ ticking = false; render(); });
});
window.addEventListener('resize', render);

// Photo par mouse le jao / touch karo -> badi dikhe; hatate hi ya dobara touch karne par wapas normal
var zoom = document.getElementById('zoom'), zimg = document.getElementById('zimg'), zTimer = null;
function zoomHide(){ zoom.style.display = 'none'; clearTimeout(zTimer); }
function zoomShow(th){
  var nw = th.naturalWidth || th.width || 100, nh = th.naturalHeight || th.height || 130;
  var maxW = Math.min(260, window.innerWidth - 30), maxH = Math.min(340, window.innerHeight - 30);
  var sc = Math.min(maxW / nw, maxH / nh);
  var w = Math.round(nw * sc), h = Math.round(nh * sc);
  zimg.src = th.src; zimg.style.width = w + 'px'; zimg.style.height = h + 'px';
  var r = th.getBoundingClientRect(), pw = w + 14, ph = h + 14;
  var left = r.right + 10;
  if (left + pw > window.innerWidth - 5) left = r.left - pw - 10;
  if (left < 5) left = Math.max(5, (window.innerWidth - pw) / 2);
  var top = Math.min(Math.max(5, r.top - ph / 3), Math.max(5, window.innerHeight - ph - 5));
  zoom.style.left = left + 'px'; zoom.style.top = top + 'px'; zoom.style.display = 'block';
}
var lastTouch = 0;
tbody.addEventListener('mouseover', function(ev){
  if (Date.now() - lastTouch < 700) return;
  var t = ev.target; if (t && t.classList && t.classList.contains('pimg')) zoomShow(t);
});
tbody.addEventListener('mouseout', function(ev){
  if (Date.now() - lastTouch < 700) return;
  var t = ev.target; if (t && t.classList && t.classList.contains('pimg')) zoomHide();
});
tbody.addEventListener('touchstart', function(ev){
  lastTouch = Date.now();
  var t = ev.target;
  if (t && t.classList && t.classList.contains('pimg')) {
    clearTimeout(zTimer); zoomShow(t); zTimer = setTimeout(zoomHide, 2500);
  } else { zoomHide(); }
}, {passive: true});
document.addEventListener('touchstart', function(ev){
  if (!(ev.target && ev.target.classList && ev.target.classList.contains('pimg'))) zoomHide();
}, {passive: true});
wrap.addEventListener('scroll', zoomHide);

recompute();
})();
</script></body></html>"""


def render_inline_filter_table(df, height=520, sync_key=""):
    """DataFrame को ऐसी टेबल में दिखाता है जिसमें हेडर-रो और पहली डेटा-रो के बीच हर कॉलम का सर्च बॉक्स होता है।
    S.No. कॉलम टेबल खुद जोड़ती है (फ़िल्टर/सॉर्ट के बाद 1, 2, 3... दोबारा गिनती है)।"""
    safe_df = df.fillna("").astype(str)
    headers = [str(c) for c in safe_df.columns]
    rows = safe_df.values.tolist()

    widths = []
    sample = safe_df.head(300)
    for i, h in enumerate(headers):
        longest_cell = max([len(v) for v in sample.iloc[:, i].tolist()] or [0])
        w = max(len(h) * 8 + 40, longest_cell * 8 + 26)
        widths.append(90 if h == "Photo" else int(min(max(w, 100), 340)))

    payload = json.dumps({"headers": headers, "rows": rows, "widths": widths}, ensure_ascii=False)
    # <script> के अंदर सुरक्षित रखने के लिए
    payload = payload.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

    html_doc = _INLINE_FILTER_TABLE_HTML.replace("__PH__", "46").replace("__HEIGHT__", str(int(height))).replace("__SYNC__", sync_key).replace("__DATA__", payload)
    components.html(html_doc, height=int(height) + 44, scrolling=False)


# ==========================================================
# 🎨 P3 jaisa design + 🔎 search system — P4, P5, P6, P7 me use hota hai
#   p3s_css / p3s_hero / p3s_stats / p3s_sec  -> P3 jaisa Hero banner, Stat cards, Section heading
#   p3s_colsearch                              -> P3 (Unlock mode) jaisa कॉलम-वार सर्च; filtered DataFrame lautata hai
#   render_inline_filter_table                 -> P3 (Lock mode) jaisi table: header ke neeche search box + Sort
# ==========================================================
_P3S_CSS = """
<style>
.p3-hero{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;padding:20px 26px;border-radius:16px;
  background:linear-gradient(135deg,#0F2A4A 0%,#1D4A7A 100%);border-bottom:4px solid #C9973F;box-shadow:0 6px 20px rgba(15,42,74,.25);margin:0 0 16px 0;}
.p3-hero .t{margin:0;color:#fff;font-size:25px;font-weight:800;line-height:1.25;}
.p3-hero .s{margin:5px 0 0 0;color:#C9D6E8;font-size:13.5px;}
.p3-badge{padding:8px 18px;border-radius:999px;font-weight:700;font-size:14px;white-space:nowrap;}
.p3-badge.lock{background:#FDECEC;color:#B02A2A;border:1.5px solid #F2B8B8;}
.p3-badge.unlock{background:#E6F6EC;color:#146C3A;border:1.5px solid #A9DDBE;}
.p3-badge.edit{background:#FFF3D6;color:#8A5A00;border:1.5px solid #F0D48A;}
.p3-badge.info{background:#E8F0FA;color:#0F2A4A;border:1.5px solid #C5D5EA;}
.p3-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:0 0 18px 0;}
.p3-stat{background:#fff;border:1px solid #DCE3EC;border-left:5px solid #C9973F;border-radius:12px;padding:12px 16px;box-shadow:0 2px 10px rgba(15,42,74,.08);}
.p3-stat .v{font-size:27px;font-weight:800;color:#0F2A4A;line-height:1.1;}
.p3-stat .v.sm{font-size:16px;line-height:1.35;padding:5px 0;}
.p3-stat .l{font-size:12.5px;color:#5b6675;margin-top:4px;}
.p3-sec{display:flex;align-items:center;gap:10px;font-size:18px;font-weight:800;color:#0F2A4A;margin:6px 0 8px 0;}
.p3-sec:after{content:"";flex:1;height:2px;background:linear-gradient(90deg,#C9973F,transparent);}
.p3-hint{font-size:13px;color:#5b6675;margin:2px 0 10px 0;}
</style>"""


def p3s_css():
    st.markdown(_P3S_CSS, unsafe_allow_html=True)


def p3s_hero(icon, title, subtitle, badge_html=""):
    _t = _html_escape_lib.escape(str(title))
    st.markdown(f'<div class="p3-hero"><div><div class="t">{icon} {_t}</div>'
                f'<div class="s">{subtitle}</div></div>{badge_html}</div>', unsafe_allow_html=True)


def p3s_stats(items):
    _h = ""
    for _v, _l in items:
        _vs = _html_escape_lib.escape(str(_v))
        _cls = "v sm" if len(_vs) > 9 else "v"
        _h += f'<div class="p3-stat"><div class="{_cls}">{_vs}</div><div class="l">{_l}</div></div>'
    st.markdown(f'<div class="p3-stats">{_h}</div>', unsafe_allow_html=True)


def p3s_sec(text):
    st.markdown(f'<div class="p3-sec">{text}</div>', unsafe_allow_html=True)


def _p3s_cell(v):
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except Exception:
        pass
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def p3s_colsearch(df, prefix, title="🔎 कॉलम-वार सर्च"):
    """P3 (Unlock mode) jaisa कॉलम-वार सर्च: har column ka apna search box (4 ek row me).
    Return: (filtered_df, search_active, sig)  — sig = search text ka chhota hash (widget key badalne ke kaam aata hai)."""
    import hashlib as _hl
    if df is None or df.empty:
        return df, False, "0"
    _cols = [str(c) for c in df.columns]
    _texts = {}
    with st.container(border=True):
        st.markdown(f'<div class="p3-sec">{title}</div>', unsafe_allow_html=True)

        def _clear():
            for _cc in _cols:
                st.session_state[f"{prefix}_colsearch_{_cc}"] = ""

        for _rs in range(0, len(_cols), 4):
            _slots = st.columns(4)
            for _slot, _cn in zip(_slots, _cols[_rs:_rs + 4]):
                with _slot:
                    st.text_input(_cn, key=f"{prefix}_colsearch_{_cn}", placeholder="🔎 खोजें...")
        _mask = pd.Series(True, index=df.index)
        for _cn in _cols:
            _t = str(st.session_state.get(f"{prefix}_colsearch_{_cn}", "") or "").strip()
            if _t:
                _texts[_cn] = _t
                _mask &= df[_cn].map(_p3s_cell).str.contains(_t, case=False, na=False, regex=False)
        _out = df[_mask]
        if _texts:
            _cap_c, _clr_c = st.columns([4, 1])
            with _cap_c:
                st.caption(f"🔎 सर्च फ़िल्टर सक्रिय है — कुल `{len(_out)}` रिकॉर्ड मैच हुए (पूरे `{len(df)}` रिकॉर्ड्स में से)।")
            with _clr_c:
                st.button("🧹 सर्च साफ़ करें", key=f"{prefix}_clear_col_search_btn", use_container_width=True, on_click=_clear)
    _sig = _hl.md5(json.dumps(_texts, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:8] if _texts else "0"
    return _out, bool(_texts), _sig


# 📋 P15 Master list ko P3 (Admission Form) jaise columns me dikhane ke liye (sirf dekhne ka view — master CSV nahi badalta)
_P15_P3_FROM_MASTER = {
    "Form No.": "Admission Application Number", "Session": "Admission Session", "Category": "Category",
    "Applied Certificate Course": "Subject", "Duration": "Duration", "Date of Birth": "Date of Birth",
    "Applicant Name (English)": "Student Name", "Photo": "Photo", "Father Name": "Father Name", "Mother Name": "Mother Name",
    "Permanent Address": "Address", "Mobile No.": "Mobile Number", "Email ID": "Email ID", "Form Date": "Admission Date",
}

def p15_build_p3_style_view(master_df):
    """Master ki har row ko P3 ke columns (P1_FORM_COLUMNS) me badalta hai.
    Value pehle P1 form entry (Form No. se match) se, na mile to Master ke milte-julte column se aati hai."""
    forms = p1_form_load().fillna("").astype(str)
    fmap = {}
    for _r in forms.to_dict(orient="records"):
        _k = str(_r.get("Form No.", "")).strip()
        if _k:
            fmap[_k] = _r
    out = []
    for r in master_df.fillna("").astype(str).to_dict(orient="records"):
        fr = fmap.get(str(r.get("Admission Application Number", "")).strip(), {})
        row = {}
        for col in P1_FORM_COLUMNS:
            v = str(fr.get(col, "")).strip()
            if not v and col in _P15_P3_FROM_MASTER:
                v = str(r.get(_P15_P3_FROM_MASTER[col], "")).strip()
            row[col] = "" if v.lower() == "nan" else v
        out.append(row)
    return pd.DataFrame(out, columns=P1_FORM_COLUMNS)




def save_p1_dropdown_schemas():
    P1_SCHEMA_FILE = "p1_dropdown_config_schema.json"
    with open(P1_SCHEMA_FILE, "w", encoding="utf-8") as f:
        json.dump(st.session_state.p1_dropdown_schemas, f, ensure_ascii=False, indent=4)

# ==========================================================
# 🎨 स्टेप 4: डायनेमिक सीएसएस (CSS) रेंडरिंग इंजन (परफेक्ट स्क्रीन हाइड फिक्स)
# ==========================================================
b_color = st.session_state.pre_login_config.get("notice_board_border_color", "#FF5733")
bg_color = st.session_state.pre_login_config.get("notice_board_bg_color", "#f9f9f9")

st.markdown(f"""
    <style>
    /* 📋 स्क्रीन पर इस कंटेनर को पूरी तरह गायब रखें (ताकि नीचे कोई लिस्ट न दिखे) */
    .print-only-container {{
        display: none !important;
    }}
    
    @media print {{
        /* 1. स्क्रीन की बाकी सारी चीजें (हेडर, फॉर्म, बटन्स और ऐप की ओरिजिनल ग्रिड) छुपाएं */
        header, [data-testid="stHeader"], [data-testid="stSidebar"], 
        [data-testid="stDecoration"], [data-testid="stNotification"], 
        [data-testid="stForm"], .header-container, .notice-board,
        .print-hide, iframe, div.element-container, div[data-testid="stDataFrame"] {{
            display: none !important;
        }}
        
        /* 2. प्रिंट लेते समय इस कंटेनर और इसके अंदर की टेबल को एक्टिव करें */
        .print-only-container {{
            display: block !important;
        }}
        .print-only-container table {{
            display: table !important;
            width: 100% !important;
            border-collapse: collapse !important;
            font-family: Arial, sans-serif !important;
            font-size: 11px !important;
            color: #000 !important;
        }}
        .print-only-container th {{
            background-color: #f2f2f2 !important;
            border: 1px solid #111 !important;
            padding: 6px !important;
            font-weight: bold !important;
            text-align: center !important;
        }}
        .print-only-container td {{
            border: 1px solid #111 !important;
            padding: 5px !important;
            text-align: left !important;
        }}
        
        @page {{ 
            margin: 8mm; 
            size: A4 landscape; 
        }}
    }}
    
    /* स्क्रीन डिस्प्ले के लिए सामान्य CSS */
    .header-container {{ display: flex; align-items: center; gap: 20px; margin-bottom: 20px; }}
    .header-text {{ display: flex; flex-direction: column; }}
    .header-text h3 {{ margin: 0 !important; padding: 0 !important; color: #0F2A4A; }}
    .header-text h1 {{ margin: 0 !important; }}
    
    .notice-board {{
        background-color: {bg_color};
        border-left: 6px solid {b_color};
        padding: 15px;
        margin-bottom: 25px;
        border-radius: 4px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.05);
    }}
    .notice-title {{ font-weight: bold; color: #333; margin-bottom: 8px; font-size: 18px; }}

    /* ============================================================
       🎨 UNIFIED INSTITUTIONAL THEME — Navy + Gold
       Yeh poore app (P1 se P8 tak, login screen samet) par apne aap
       lagu hota hai kyunki yeh sabhi Streamlit ke standard widgets
       (headers, buttons, tables, alerts, inputs) ko target karta hai.
       ============================================================ */
    @import url('https://fonts.googleapis.com/css2?family=Poppins:wght@500;600;700&family=Inter:wght@400;500;600;700&display=swap');

    :root {{
        --pg-navy: #0F2A4A;
        --pg-navy-light: #1D4A7A;
        --pg-gold: #C9973F;
        --pg-gold-dark: #A97A25;
        --pg-bg: #F5F7FA;
        --pg-surface: #FFFFFF;
        --pg-border: #DCE3EC;
        --pg-text: #1B2430;
    }}

    [data-testid="stAppViewContainer"], .main, body {{
        background: var(--pg-bg) !important;
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif !important;
        color: var(--pg-text) !important;
    }}
    [data-testid="stHeader"] {{ background: transparent !important; }}
    .block-container {{ padding-top: 2rem !important; }}

    /* --- हेडलाइन्स (h1-h4) — Poppins + Navy, हर सेक्शन-हेड के नीचे गोल्ड अंडरलाइन --- */
    h1, h2, h3, h4 {{
        font-family: 'Poppins', 'Inter', sans-serif !important;
        color: var(--pg-navy) !important;
        font-weight: 600 !important;
    }}
    .stMarkdown h1, .stMarkdown h2, div[data-testid="stHeadingWithActionElements"] h1,
    div[data-testid="stHeadingWithActionElements"] h2 {{
        display: inline-block;
        padding-bottom: 6px;
        border-bottom: 3px solid var(--pg-gold);
        margin-bottom: 16px !important;
    }}

    /* --- बटन्स (सभी पैनल्स के Save/Verify/Delete/Update आदि बटन) --- */
    .stButton > button, .stDownloadButton > button {{
        border-radius: 8px !important;
        font-weight: 600 !important;
        padding: 0.55rem 1.2rem !important;
        transition: transform 0.12s ease, box-shadow 0.12s ease !important;
    }}
    .stButton > button[kind="primary"] {{
        background: linear-gradient(135deg, var(--pg-navy) 0%, var(--pg-navy-light) 100%) !important;
        border: none !important; color: #fff !important;
    }}
    .stButton > button[kind="primary"]:hover {{
        box-shadow: 0 4px 14px rgba(15,42,74,0.30) !important; transform: translateY(-1px);
    }}
    .stButton > button[kind="secondary"] {{
        background: var(--pg-surface) !important; color: var(--pg-navy) !important;
        border: 1.5px solid var(--pg-navy) !important;
    }}
    .stButton > button[kind="secondary"]:hover {{ background: #EEF2F8 !important; }}
    /* Download/Share बटन्स — Gold accent ताकि 'share' actions बाकी बटन्स से अलग दिखें */
    .stDownloadButton > button {{
        background: linear-gradient(135deg, var(--pg-gold-dark) 0%, var(--pg-gold) 100%) !important;
        color: #fff !important; border: none !important;
    }}
    .stDownloadButton > button:hover {{
        box-shadow: 0 4px 14px rgba(201,151,63,0.38) !important; transform: translateY(-1px);
    }}

    /* --- लिस्ट/शीट (st.dataframe और st.data_editor) --- */
    div[data-testid="stDataFrame"], div[data-testid="stDataEditor"] {{
        border: 1px solid var(--pg-border) !important;
        border-radius: 10px !important;
        overflow: hidden !important;
        box-shadow: 0 1px 4px rgba(15,42,74,0.07) !important;
    }}
    div[data-testid="stDataFrame"] [role="columnheader"],
    div[data-testid="stDataEditor"] [role="columnheader"] {{
        background: var(--pg-navy) !important; color: #fff !important; font-weight: 600 !important;
    }}

    /* --- अलर्ट बॉक्स (success/info/warning/error) --- */
    div[data-testid="stAlert"] {{ border-radius: 8px !important; border-left-width: 5px !important; }}

    /* --- इनपुट फ़ील्ड्स --- */
    .stTextInput input, .stNumberInput input, .stTextArea textarea,
    .stSelectbox div[data-baseweb="select"] > div {{
        border-radius: 6px !important; border-color: var(--pg-border) !important;
    }}
    .stTextInput input:focus, .stNumberInput input:focus, .stTextArea textarea:focus {{
        border-color: var(--pg-gold) !important; box-shadow: 0 0 0 1px var(--pg-gold) !important;
    }}

    /* --- टैब्स और एक्सपैंडर्स --- */
    button[data-baseweb="tab"] {{ font-weight: 600 !important; }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: var(--pg-navy) !important; border-bottom-color: var(--pg-gold) !important;
    }}
    details {{ border-radius: 8px !important; border-color: var(--pg-border) !important; }}

    .notice-board {{ border-radius: 10px !important; }}
    hr {{ border-top: 1px solid var(--pg-border) !important; }}

    /* ============================================================
       🧭 SIDEBAR NAVIGATION — "Navigate Active Modules" ko
       Dark-Navy panel ke andar Gold-highlight wale pill buttons
       jaisa banaya gaya hai, taaki active module turant dikhe.
       ============================================================ */
    [data-testid="stSidebar"] {{
        background: linear-gradient(180deg, #0F2A4A 0%, #0A1E33 100%) !important;
        border-right: 1px solid #0A1E33 !important;
    }}
    [data-testid="stSidebar"] * {{ color: #F2F5FA !important; }}
    [data-testid="stSidebar"] hr {{ border-top: 1px solid rgba(255,255,255,0.15) !important; }}
    [data-testid="stSidebar"] label[data-testid="stWidgetLabel"] p {{
        font-family: 'Poppins','Inter',sans-serif !important;
        font-size: 16px !important; font-weight: 700 !important;
        color: #E9C989 !important; letter-spacing: 0.2px;
        padding-bottom: 10px !important; margin-bottom: 4px !important;
        border-bottom: 2px solid rgba(233,201,137,0.35);
    }}

    /* हर मॉड्यूल एक साफ़, अलग-अलग "pill" कार्ड जैसा दिखे */
    [data-testid="stSidebar"] div[role="radiogroup"] {{
        display: flex !important; flex-direction: column !important; gap: 7px !important;
        margin-top: 6px !important;
    }}
    [data-testid="stSidebar"] div[role="radiogroup"] label {{
        background: rgba(255,255,255,0.06) !important;
        border: 1px solid rgba(255,255,255,0.14) !important;
        border-radius: 9px !important;
        padding: 11px 14px !important;
        margin: 0 !important;
        width: 100% !important;
        transition: background 0.15s ease, border-color 0.15s ease, transform 0.1s ease !important;
        cursor: pointer !important;
    }}
    [data-testid="stSidebar"] div[role="radiogroup"] label:hover {{
        background: rgba(201,151,63,0.18) !important;
        border-color: #C9973F !important;
        transform: translateX(2px);
    }}
    /* चुना हुआ (Active) मॉड्यूल — गोल्ड हाईलाइट */
    [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{
        background: linear-gradient(135deg, #C9973F 0%, #A97A25 100%) !important;
        border-color: #E9C989 !important;
        box-shadow: 0 2px 8px rgba(0,0,0,0.25) !important;
    }}
    [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {{
        color: #0F2A4A !important; font-weight: 700 !important;
    }}
    /* डिफ़ॉल्ट गोल बुलेट हटाकर साफ़ pill जैसा लुक */
    [data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {{
        display: none !important;
    }}
    </style>
""", unsafe_allow_html=True)



# ==========================================================
# 🎓 SHORT TERM COURSE — PREMIUM THEME v2
# Login + sabhi andar ke panels ke liye ek jaisa, saaf aur sundar design.
# Sirf look badalta hai — kisi panel ka logic/data nahi chhua gaya.
# ==========================================================
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@500;600;700;800&family=Inter:wght@400;500;600;700&family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap');

:root{
  --stc-ink:#0B2240;          /* gehra neela — text / sidebar */
  --stc-navy:#0F2A4A;
  --stc-blue:#1D4A7A;
  --stc-teal:#0E7C86;         /* skill / growth accent */
  --stc-gold:#C9973F;
  --stc-gold-soft:#F6E9CC;
  --stc-paper:#FBF8F1;        /* certificate paper */
  --stc-bg:#F3F6FA;
  --stc-line:#DCE3EC;
  --stc-muted:#5B6B80;
  --stc-ok:#1F8A5B;
  --stc-radius:14px;
}

html, body, [data-testid="stAppViewContainer"], .main{
  font-family:'Inter','Noto Sans Devanagari',-apple-system,'Segoe UI',sans-serif !important;
}
[data-testid="stAppViewContainer"]{
  background:
    radial-gradient(1000px 420px at 100% -10%, rgba(14,124,134,.07), transparent 60%),
    radial-gradient(900px 400px at -10% 0%, rgba(201,151,63,.08), transparent 60%),
    var(--stc-bg) !important;
}
h1,h2,h3,h4,.pg-hero-title{font-family:'Poppins','Noto Sans Devanagari',sans-serif !important;}

/* ---------- Content width + spacing ---------- */
.block-container{max-width:1280px !important;padding-top:1.4rem !important;padding-bottom:3rem !important;}

/* ---------- Buttons ---------- */
.stButton > button, .stDownloadButton > button{
  border-radius:10px !important;font-weight:600 !important;letter-spacing:.1px;
  padding:.6rem 1.25rem !important;min-height:2.7rem;
}
.stButton > button[kind="primary"]{
  background:linear-gradient(135deg,var(--stc-navy),var(--stc-blue)) !important;
  box-shadow:0 2px 0 rgba(201,151,63,.9), 0 8px 18px rgba(15,42,74,.22) !important;
}
.stButton > button[kind="primary"]:hover{box-shadow:0 2px 0 var(--stc-gold),0 12px 24px rgba(15,42,74,.3) !important;}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible,
.stTextInput input:focus-visible{outline:3px solid rgba(14,124,134,.45) !important;outline-offset:2px;}

/* ---------- Inputs ---------- */
.stTextInput input,.stNumberInput input,.stTextArea textarea,.stDateInput input,
.stSelectbox div[data-baseweb="select"] > div,.stMultiSelect div[data-baseweb="select"] > div{
  border-radius:10px !important;border:1.5px solid var(--stc-line) !important;background:#fff !important;
  min-height:2.7rem;transition:border-color .15s, box-shadow .15s;
}
.stTextInput input:focus,.stNumberInput input:focus,.stTextArea textarea:focus{
  border-color:var(--stc-teal) !important;box-shadow:0 0 0 3px rgba(14,124,134,.16) !important;
}
label[data-testid="stWidgetLabel"] p{font-weight:600 !important;color:var(--stc-ink) !important;font-size:.9rem !important;}

/* ---------- Forms / expanders / tabs = saaf card ---------- */
[data-testid="stForm"]{
  background:#fff;border:1px solid var(--stc-line) !important;border-radius:var(--stc-radius);
  padding:1.2rem 1.3rem !important;box-shadow:0 6px 22px rgba(15,42,74,.06);
}
details{background:#fff;border:1px solid var(--stc-line) !important;border-radius:12px !important;}
details summary{font-weight:600;color:var(--stc-navy);}
div[data-baseweb="tab-list"]{gap:6px;border-bottom:1px solid var(--stc-line);}
button[data-baseweb="tab"]{border-radius:10px 10px 0 0 !important;padding:.55rem 1rem !important;}
button[data-baseweb="tab"][aria-selected="true"]{background:#fff;border-bottom:3px solid var(--stc-gold) !important;}

/* ---------- Tables ---------- */
div[data-testid="stDataFrame"],div[data-testid="stDataEditor"]{
  border-radius:12px !important;box-shadow:0 6px 20px rgba(15,42,74,.07) !important;
}
div[data-testid="stDataFrame"] [role="columnheader"],div[data-testid="stDataEditor"] [role="columnheader"]{
  background:linear-gradient(180deg,var(--stc-navy),#143A63) !important;
}

/* ---------- Metrics ---------- */
div[data-testid="stMetric"]{
  background:#fff;border:1px solid var(--stc-line);border-left:5px solid var(--stc-gold);
  border-radius:12px;padding:.9rem 1.1rem;box-shadow:0 4px 14px rgba(15,42,74,.06);
}
div[data-testid="stMetricValue"]{font-family:'Poppins',sans-serif;color:var(--stc-navy);}

/* ---------- Alerts ---------- */
div[data-testid="stAlert"]{border-radius:12px !important;border:1px solid var(--stc-line) !important;box-shadow:0 2px 10px rgba(15,42,74,.05);}

/* ---------- Panel hero (andar ke sabhi panels ka upar ka banner) ---------- */
.pg-hero{
  border-radius:20px !important;padding:22px 28px !important;
  background:
    linear-gradient(120deg,rgba(11,34,64,.97) 0%,rgba(15,42,74,.95) 55%,rgba(14,124,134,.92) 130%),
    var(--stc-navy) !important;
  border:1px solid rgba(233,201,137,.35);
}
.pg-hero .pg-hero-icon{width:66px !important;height:66px !important;border-radius:18px !important;}
.pg-hero-badge{letter-spacing:1px !important;}
.pg-hero-title{font-size:26px !important;}
.pg-hero-desc{font-size:14px !important;max-width:70ch;font-family:'Inter','Noto Sans Devanagari',sans-serif !important;}

/* ---------- Top session bar (post-login) ---------- */
.stc-session{
  display:flex;align-items:center;gap:12px;flex-wrap:wrap;
  background:#fff;border:1px solid var(--stc-line);border-radius:14px;padding:10px 16px;margin-bottom:14px;
  box-shadow:0 4px 14px rgba(15,42,74,.05);
}
.stc-session .dot{width:10px;height:10px;border-radius:50%;background:var(--stc-ok);box-shadow:0 0 0 4px rgba(31,138,91,.18);}
.stc-session b{color:var(--stc-navy);font-family:'Poppins',sans-serif;}
.stc-chip{display:inline-block;padding:3px 12px;border-radius:999px;font:600 12px 'Inter',sans-serif;
  background:var(--stc-gold-soft);color:#7A5A16;border:1px solid #E7CF98;}

/* ---------- Notice board ---------- */
.notice-board{
  background:var(--stc-paper) !important;border:1px solid #E7DCC2 !important;border-left:6px solid var(--stc-gold) !important;
  border-radius:14px !important;padding:16px 20px !important;
}
.notice-board p{margin:.35rem 0;line-height:1.7;}
.notice-title{font-family:'Poppins','Noto Sans Devanagari',sans-serif;color:var(--stc-navy) !important;}

/* ---------- Sidebar polish ---------- */
[data-testid="stSidebar"]{background:linear-gradient(185deg,#0B2240 0%,#0A1B33 70%,#082A3A 100%) !important;}
[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked){
  background:linear-gradient(135deg,#F1DBA5,#C9973F) !important;
}

/* ============================================================
   🎓 LOGIN SCREEN
   ============================================================ */
.stc-login-hero{
  position:relative;overflow:hidden;border-radius:26px;padding:38px 40px 34px;color:#fff;
  background:
    radial-gradient(520px 260px at 92% 8%, rgba(233,201,137,.30), transparent 65%),
    radial-gradient(420px 260px at 0% 100%, rgba(14,124,134,.55), transparent 70%),
    linear-gradient(140deg,#0B2240 0%,#0F2A4A 55%,#17507F 100%);
  box-shadow:0 22px 50px rgba(11,34,64,.30);border:1px solid rgba(233,201,137,.35);
}
.stc-login-hero::before{ /* certificate ka double-line frame */
  content:"";position:absolute;inset:12px;border-radius:18px;pointer-events:none;
  border:1px solid rgba(233,201,137,.55);box-shadow:inset 0 0 0 4px rgba(11,34,64,.35),inset 0 0 0 5px rgba(233,201,137,.25);
}
.stc-brand{display:flex;align-items:center;gap:16px;position:relative;z-index:1;}
.stc-logo{flex-shrink:0;border-radius:16px;overflow:hidden;background:#0B2240;border:3px solid var(--stc-gold);
  box-shadow:0 8px 22px rgba(0,0,0,.35);display:flex;align-items:center;justify-content:center;}
.stc-mantra{font:700 15px 'Poppins','Noto Sans Devanagari',sans-serif;color:#F1DBA5;letter-spacing:.3px;margin:0;}
.stc-sys{font:600 15px 'Inter','Noto Sans Devanagari',sans-serif;color:rgba(255,255,255,.82);margin:2px 0 0;}
.stc-login-hero .stc-h1,.stc-login-hero h1{color:#fff !important;-webkit-text-fill-color:#fff !important;}
.stc-h1{position:relative;z-index:1;margin:30px 0 14px;font:800 40px/1.15 'Poppins','Noto Sans Devanagari',sans-serif;color:#fff;
  letter-spacing:-.4px;max-width:16ch;}
.stc-sub{position:relative;z-index:1;font:400 16px/1.7 'Inter','Noto Sans Devanagari',sans-serif;color:rgba(255,255,255,.82);max-width:46ch;margin:0 0 24px;}
.stc-feats{position:relative;z-index:1;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;}
.stc-feat{display:flex;gap:11px;align-items:flex-start;padding:12px 14px;border-radius:14px;
  background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.16);backdrop-filter:blur(3px);}
.stc-feat .ic{flex-shrink:0;width:36px;height:36px;border-radius:10px;display:flex;align-items:center;justify-content:center;font-size:18px;
  background:linear-gradient(135deg,#F1DBA5,#C9973F);}
.stc-feat b{display:block;font:600 14px 'Poppins','Noto Sans Devanagari',sans-serif;color:#fff;}
.stc-feat span{display:block;font:400 12.5px/1.45 'Inter','Noto Sans Devanagari',sans-serif;color:rgba(255,255,255,.74);margin-top:1px;}
.stc-seal{position:absolute;right:36px;top:34px;z-index:1;width:92px;height:92px;border-radius:50%;
  display:flex;align-items:center;justify-content:center;text-align:center;
  font:700 10.5px/1.25 'Poppins',sans-serif;color:#0B2240;letter-spacing:.4px;
  background:radial-gradient(circle at 35% 30%,#FFF3CF,#E9C989 45%,#B98428 100%);
  box-shadow:0 8px 20px rgba(0,0,0,.35),inset 0 0 0 3px rgba(255,255,255,.35),inset 0 0 0 6px rgba(11,34,64,.18);
  transform:rotate(-8deg);}
@media(max-width:900px){.stc-h1{font-size:30px}.stc-feats{grid-template-columns:1fr}.stc-seal{display:none}.stc-login-hero{padding:28px 22px}}

/* login card (st.container key="stc_login_card") */
.st-key-stc_login_card{
  background:#fff;border:1px solid var(--stc-line);border-radius:24px;padding:30px 30px 24px !important;
  box-shadow:0 22px 50px rgba(15,42,74,.14);position:relative;
}
.st-key-stc_login_card::before{content:"";position:absolute;left:30px;right:30px;top:0;height:4px;border-radius:0 0 6px 6px;
  background:linear-gradient(90deg,var(--stc-gold),#F1DBA5,var(--stc-teal));}
.stc-card-title{font:700 24px 'Poppins','Noto Sans Devanagari',sans-serif;color:var(--stc-navy);margin:6px 0 2px;border:none !important;}
.stc-card-sub{font:400 14px/1.6 'Inter','Noto Sans Devanagari',sans-serif;color:var(--stc-muted);margin:0 0 14px;}
.stc-secure{display:flex;align-items:center;gap:8px;font:500 12.5px 'Inter','Noto Sans Devanagari',sans-serif;color:var(--stc-muted);margin-top:10px;}
.stc-secure i{font-style:normal;color:var(--stc-ok);}

/* syllabus section (bina login ke) */
.stc-sec-head{display:flex;align-items:center;gap:12px;margin:26px 0 6px;}
.stc-sec-head .ic{width:42px;height:42px;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:21px;
  background:linear-gradient(135deg,var(--stc-gold-soft),#F1DBA5);border:1px solid #E7CF98;}
.stc-sec-head h3{margin:0 !important;border:none !important;font-size:20px !important;}
.stc-sec-head p{margin:0;color:var(--stc-muted);font-size:13.5px;}


/* ---------- 🎫 Course ticket (login) ---------- */
.stc-ticket{position:relative;z-index:1;display:flex;margin:0 0 22px;border-radius:18px;overflow:hidden;
  background:var(--stc-paper);color:var(--stc-ink);box-shadow:0 14px 30px rgba(0,0,0,.35);
  -webkit-mask:radial-gradient(circle 11px at calc(100% - 128px) 0,transparent 98%,#000) top/100% 51% no-repeat,
               radial-gradient(circle 11px at calc(100% - 128px) 100%,transparent 98%,#000) bottom/100% 51% no-repeat;
          mask:radial-gradient(circle 11px at calc(100% - 128px) 0,transparent 98%,#000) top/100% 51% no-repeat,
               radial-gradient(circle 11px at calc(100% - 128px) 100%,transparent 98%,#000) bottom/100% 51% no-repeat;}
.stc-ticket-main{flex:1;min-width:0;padding:18px 22px;border-left:8px solid var(--stc-teal);}
.stc-ticket-tag{font:600 12.5px 'Noto Sans Devanagari','Inter',sans-serif;color:var(--stc-teal);margin-bottom:4px;}
.stc-ticket-name{font:700 21px/1.3 'Poppins','Noto Sans Devanagari',sans-serif;color:var(--stc-navy);}
.stc-ticket-chips{display:flex;flex-wrap:wrap;gap:7px;margin-top:12px;}
.stc-ticket-chips span{font:600 12px 'Noto Sans Devanagari','Inter',sans-serif;padding:4px 11px;border-radius:999px;
  background:#fff;border:1px solid #E7DCC2;color:#6B4E12;}
.stc-ticket-stub{width:128px;flex-shrink:0;display:flex;flex-direction:column;align-items:center;justify-content:center;
  border-left:2px dashed #D9C79A;background:linear-gradient(160deg,#FFF3CF,#E9C989);padding:10px;}
.stc-ticket-num{font:800 52px/1 'Poppins',sans-serif;color:var(--stc-navy);}
.stc-ticket-unit{font:600 12.5px 'Noto Sans Devanagari','Inter',sans-serif;color:#5A430F;margin-top:4px;text-align:center;}

/* ---------- 🧭 Course journey (login) ---------- */
.stc-journey{position:relative;z-index:1;}
.stc-j-title{font:600 13.5px 'Noto Sans Devanagari','Inter',sans-serif;color:#F1DBA5;margin-bottom:10px;}
.stc-j-row{display:flex;align-items:flex-start;justify-content:space-between;position:relative;}
.stc-j-row::before{content:"";position:absolute;left:8%;right:8%;top:21px;height:2px;
  background:repeating-linear-gradient(90deg,rgba(233,201,137,.7) 0 8px,transparent 8px 14px);}
.stc-j{position:relative;flex:1;display:flex;flex-direction:column;align-items:center;gap:7px;text-align:center;}
.stc-j i{font-style:normal;width:42px;height:42px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:19px;
  background:linear-gradient(135deg,#F1DBA5,#C9973F);box-shadow:0 0 0 5px rgba(11,34,64,.9);}
.stc-j b{font:600 13px 'Noto Sans Devanagari','Inter',sans-serif;color:#fff;}
@media(max-width:900px){.stc-ticket{flex-direction:column;-webkit-mask:none;mask:none}.stc-ticket-stub{width:auto;flex-direction:row;gap:10px;border-left:0;border-top:2px dashed #D9C79A}
  .stc-ticket-name{font-size:18px}.stc-j b{font-size:11.5px}.stc-j i{width:36px;height:36px}.stc-j-row::before{top:18px}}

/* ---------- 🪧 Panel banner: course chips + stage stepper ---------- */
.pg-chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px;}
.pg-chip{font:600 12px 'Noto Sans Devanagari','Inter',sans-serif;padding:4px 12px;border-radius:999px;color:#fff;
  background:rgba(255,255,255,.13);border:1px solid rgba(233,201,137,.45);}
.pg-chip.alt{background:linear-gradient(135deg,#F1DBA5,#C9973F);color:#0B2240;border:none;}
.pg-steps{display:flex;gap:6px;margin-top:14px;flex-wrap:wrap;}
.pg-st{display:flex;align-items:center;gap:7px;padding:5px 12px 5px 6px;border-radius:999px;
  background:rgba(255,255,255,.07);border:1px solid rgba(255,255,255,.14);}
.pg-st span{width:22px;height:22px;border-radius:50%;display:flex;align-items:center;justify-content:center;
  font:700 11px 'Poppins',sans-serif;background:rgba(255,255,255,.16);color:#fff;}
.pg-st em{font:500 12.5px 'Noto Sans Devanagari','Inter',sans-serif;font-style:normal;color:rgba(255,255,255,.72);}
.pg-st.done span{background:var(--stc-teal);}
.pg-st.done em{color:rgba(255,255,255,.9);}
.pg-st.now{background:linear-gradient(135deg,#F1DBA5,#C9973F);border-color:#F3DDAA;box-shadow:0 4px 14px rgba(0,0,0,.3);}
.pg-st.now span{background:#0B2240;color:#F1DBA5;}
.pg-st.now em{color:#0B2240;font-weight:700;}

/* hero ke andar ka text hamesha saaf dikhe (Streamlit ke global rang se na dabe) */
.stc-login-hero p,.stc-login-hero span,.stc-login-hero b,.stc-login-hero div{-webkit-font-smoothing:antialiased;}
.stc-login-hero .stc-mantra{color:#F1DBA5 !important;}
.stc-login-hero .stc-sys{color:rgba(255,255,255,.86) !important;}
.stc-login-hero .stc-sub{color:rgba(255,255,255,.88) !important;}
.stc-login-hero .stc-feat b{color:#fff !important;}
.stc-login-hero .stc-feat span{color:rgba(255,255,255,.76) !important;}

@media (prefers-reduced-motion:reduce){*{transition:none !important;animation:none !important;}}
@media print{.stc-login-hero,.stc-session{display:none !important;}}
</style>
""", unsafe_allow_html=True)

# ==========================================================
# 📝 P1 / P3: "Application For Admission" (Short Term Vocational / Skill Based Certificate Course)
# P1 me form ka data entry hota hai, P3 me wahi data Excel ke roop me dikhta/download hota hai.
# ==========================================================
P1_FORM_FILE = "p1_admission_form_entries.csv"
P1_FORM_COLUMNS = [
    "Photo", "Form No.", "Session", "Category", "Class Studying",
    "Last Exam Year", "Last Exam Class", "Last Exam Marks Obtained", "Last Exam Marks Total", "Last Exam Percentage",
    "Applied Certificate Course", "Duration", "Date of Birth",
    "Applicant Name (Hindi)", "Applicant Name (English)",
    "Father Name", "Father Occupation", "Father Occupation Type",
    "Mother Name", "Mother Occupation", "Mother Occupation Type",
    "Permanent Address", "Mobile No.", "Email ID", "Form Date", "Place", "Entry Timestamp",
]

P1_REMOVED_BACKUP = "p1_removed_by_master_backup.csv"


def p1_prune_to_master(_d):
    """P8 Master Database hi asli source hai: jis Form No. ki row master me nahi rahi, wo P1 se bhi hat jaati hai
    (P2/P3/P6/P7 sab P1 se hi padhte hain). Hatane se pehle backup file me daal di jaati hai. Master load na ho paye to kuch nahi hatta."""
    if _d.empty:
        return _d
    try:
        _m = load_live_data().fillna("").astype(str)
        if st.session_state.get("_live_db_load_error"):
            return _d
        _ids = {p67_row_id(_r) for _, _r in _m.iterrows()}
        _fn = _d["Form No."].astype(str).str.strip()
        _gone = (_fn != "") & (~_fn.isin(_ids))
        if not _gone.any():
            return _d
        _bk = _d[_gone].copy()
        _bk["Removed At"] = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S")
        _bk.to_csv(P1_REMOVED_BACKUP, mode="a", header=not os.path.exists(P1_REMOVED_BACKUP), index=False, encoding="utf-8-sig")
        _keep = _d[~_gone].reset_index(drop=True)
        _keep[P1_FORM_COLUMNS].to_csv(P1_FORM_FILE, index=False, encoding="utf-8-sig")
        return _keep
    except Exception:
        return _d


# 🗂️ Form ki bheji hui photo hamesha ke liye: form_scans/<FormNo>.jpg
FORM_SCAN_DIR = "form_scans"


def scan_path(form_no, folder=""):
    _n = re.sub(r"[^\w\-]+", "_", str(form_no or "").strip())
    return os.path.join(FORM_SCAN_DIR, folder, _n + ".jpg")


def scan_store(form_no, raw, folder=""):
    from PIL import Image, ImageOps
    _p = scan_path(form_no, folder)
    os.makedirs(os.path.dirname(_p), exist_ok=True)
    ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB").save(_p, format="JPEG", quality=88)


def scan_rename(pairs):
    """Form No. badalne par photo ka naam bhi badlo (do number aapas me badalna bhi chalta hai)."""
    _moves = []
    for _i, (_old, _new) in enumerate(pairs):
        _o, _n = scan_path(_old), scan_path(_new)
        if _o != _n and os.path.exists(_o):
            os.replace(_o, _o + f".{_i}.tmp")
            _moves.append((_o + f".{_i}.tmp", _n))
    for _t, _n in _moves:
        os.replace(_t, _n)


def p1_master_delete(form_nos):
    """P1/P3 se hatayi gayi entries ko P8 Master Database se bhi hata deta hai (taaki P6/P7 me bhi na dikhein)."""
    _set = {str(x).strip() for x in form_nos if str(x).strip()}
    if not _set:
        return
    for _fn in _set:                       # delete hui entry ki photo alag folder me (naye number se na jude)
        if os.path.exists(scan_path(_fn)):
            os.makedirs(os.path.join(FORM_SCAN_DIR, "_deleted"), exist_ok=True)
            os.replace(scan_path(_fn), scan_path(_fn, "_deleted"))
    _m = load_live_data().fillna("").astype(str)
    _mask = _m.apply(lambda _r: p67_row_id(_r) in _set, axis=1)
    if _mask.any():
        save_live_data(_m[~_mask].reset_index(drop=True))


# 🧩 P1/P2/P3 entry ke auto-sudhar:
#    (1) Mother Occupation "House Wife" ho to Mother Occupation Type = "Non Govt"
#    (2) Class Studying / Last Exam Class = "B.A. LL.B. III Semester" (ginti hamesha Roman me)
_HW_RX = re.compile(r"(?i)(house[\s\-]*wife|home[\s\-]*maker|हाउस\s*वा[इई]फ|गृहिणी|गृहणी|गृहिणि|ग्रहणी)|^\s*h\.?\s*w\.?\s*$")

def p1_is_housewife(occupation):
    return bool(_HW_RX.search(str(occupation or "")))

_ROMAN = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]

def p1_class_format(value):
    v = " ".join(str(value or "").split())
    if not v or v.lower() == "nan":
        return v
    # Course ka naam
    for rx, name in (
        (r"(?<![a-z])b\.?\s*b\.?\s*a\.?[\s,\-]*l\.?\s*l\.?\s*b(?![a-z])\.?", "B.B.A. LL.B."),
        (r"(?<![a-z])b\.?\s*com\.?[\s,\-]*l\.?\s*l\.?\s*b(?![a-z])\.?", "B.Com. LL.B."),
        (r"(?<![a-z])b\.?\s*a\.?[\s,\-]*l\.?\s*l\.?\s*b(?![a-z])\.?", "B.A. LL.B."),
        (r"बी\.?\s*ए\.?[\s,\-]*एल\.?\s*एल\.?\s*बी\.?", "B.A. LL.B."),
        (r"(?<![a-z])l\.?\s*l\.?\s*b(?![a-z])\.?", "LL.B."),
        (r"(?<![a-z])l\.?\s*l\.?\s*m(?![a-z])\.?", "LL.M."),
    ):
        v = re.sub("(?i)" + rx, name + " ", v)
    v = re.sub(r"10\s*\+\s*2", "XII", v)
    # Semester / Year ki spelling
    v = re.sub(r"(?i)(\d(?:st|nd|rd|th))(?=[a-z])", r"\1 ", v)
    v = re.sub(r"(?i)(?<![a-z])([ivx]+)(?=sem)", r"\1 ", v)
    v = re.sub(r"(?i)(?<![a-z])(?:semester|semister|semster|sem)(?![a-z])\.?|सेमेस्टर|सेमिस्टर", " Semester ", v)
    v = re.sub(r"(?i)(?<![a-z])(?:year|yr)(?![a-z])\.?", " Year ", v)
    for n, word in enumerate(("first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth", "tenth"), 1):
        v = re.sub(rf"(?i)\b{word}\b(?=\s*(?:Semester|Year))", _ROMAN[n], v)
    v = " ".join(v.split())
    v = re.sub(r"(Semester|Year)\s*[-:–]\s*(?=\d)", r"\1 ", v)
    v = re.sub(r"(?i)(\d(?:st|nd|rd|th)?)\s*-\s*(?=Semester|Year)", r"\1 ", v)
    # 1, 2, 3 -> I, II, III (saal jaise 2025-26 ya 85.5 ko nahi chhedte)
    v = re.sub(r"(?i)(?<![\d./\-])(\d{1,2})(?:\s*(?:st|nd|rd|th)(?![a-z]))?(?![\d/\-]|\.\d)",
               lambda m: _ROMAN[int(m.group(1))] if 1 <= int(m.group(1)) <= 12 else m.group(0), v)
    v = re.sub(r"(?i)(?<![a-z.])([ivx]+)(?=\s*(?:Semester|Year))", lambda m: m.group(1).upper(), v)
    v = re.sub(r"(?<![IVX] )\b(Semester|Year) ([IVX]+)\b", r"\2 \1", v)        # "Semester III" -> "III Semester"
    v = re.sub(r"(LL\.B\.) ([IVXivx]+)$", lambda m: f"{m.group(1)} {m.group(2).upper()} Semester", v)
    return " ".join(v.split())

# 🧩 Father / Mother Occupation: Hindi -> English, aur kaam dekh kar Govt / Non Govt
_OCC_WORDS = {
    # Hindi
    "गृहिणी": "House Wife", "गृहणी": "House Wife", "गृहिणि": "House Wife", "ग्रहणी": "House Wife", "हाउस वाइफ": "House Wife", "हाउसवाइफ": "House Wife",
    "किसान": "Farmer", "कृषक": "Farmer", "कृषि": "Agriculture", "खेती": "Farming", "काश्तकार": "Farmer",
    "मजदूर": "Labourer", "मजदूरी": "Labour", "श्रमिक": "Labourer", "व्यापार": "Business", "व्यापारी": "Businessman",
    "व्यवसाय": "Business", "व्यवसायी": "Businessman", "दुकानदार": "Shopkeeper", "दुकान": "Shop",
    "शिक्षक": "Teacher", "शिक्षिका": "Teacher", "अध्यापक": "Teacher", "अध्यापिका": "Teacher", "प्राध्यापक": "Professor",
    "नौकरी": "Service", "सेवा": "Service", "सर्विस": "Service", "सेवानिवृत्त": "Retired", "रिटायर्ड": "Retired",
    "शासकीय": "Government", "सरकारी": "Government", "अशासकीय": "Private", "गैर सरकारी": "Private", "प्राइवेट": "Private", "निजी": "Private",
    "पुलिस": "Police", "आरक्षक": "Constable", "सिपाही": "Constable", "सेना": "Army", "फौजी": "Soldier", "सैनिक": "Soldier",
    "रेलवे": "Railway", "पटवारी": "Patwari", "तहसीलदार": "Tehsildar", "बाबू": "Clerk", "लिपिक": "Clerk",
    "चपरासी": "Peon", "भृत्य": "Peon", "चालक": "Driver", "ड्राइवर": "Driver", "वाहन चालक": "Driver",
    "दर्जी": "Tailor", "सिलाई": "Tailoring", "मिस्त्री": "Mechanic", "बढ़ई": "Carpenter", "लोहार": "Blacksmith",
    "वकील": "Advocate", "अधिवक्ता": "Advocate", "डॉक्टर": "Doctor", "चिकित्सक": "Doctor", "नर्स": "Nurse",
    "अभियंता": "Engineer", "इंजीनियर": "Engineer", "आंगनवाड़ी कार्यकर्ता": "Anganwadi Worker", "आंगनवाड़ी सहायिका": "Anganwadi Helper",
    "आंगनवाड़ी": "Anganwadi", "बेरोजगार": "Unemployed", "स्वर्गीय": "Late", "मृत": "Deceased",
    # Roman me likhi Hindi
    "kisan": "Farmer", "kisaan": "Farmer", "kheti": "Farming", "majdoor": "Labourer", "mazdoor": "Labourer",
    "majduri": "Labour", "mazdoori": "Labour", "dukandar": "Shopkeeper", "dukaan": "Shop", "vyapar": "Business",
    "vyapari": "Businessman", "shikshak": "Teacher", "naukri": "Service", "sarkari": "Government",
    "shaskiya": "Government", "ashaskiya": "Private", "grahni": "House Wife", "grihini": "House Wife",
}

def _occ_norm(text):
    import unicodedata
    return " ".join(unicodedata.normalize("NFD", str(text or "")).replace("\u093c", "").split())

@st.cache_data(show_spinner=False, max_entries=2000)
def _occ_online(text):
    # Jo Hindi shabd upar ki list me na ho, uska online anuvad (fail hone par cache nahi hota)
    r = requests.get("https://translate.googleapis.com/translate_a/single",
                     params={"client": "gtx", "sl": "hi", "tl": "en", "dt": "t", "q": text}, timeout=4)
    r.raise_for_status()
    out = "".join(x[0] for x in r.json()[0] if x and x[0]).strip(" .")
    if not out or re.search(r"[\u0900-\u097F]", out):
        raise ValueError("anuvad nahi mila")
    return out

def p1_occupation_english(value):
    v = _occ_norm(value)
    if not v or v.lower() == "nan":
        return ""
    words = {_occ_norm(k).lower(): e for k, e in _OCC_WORDS.items()}
    if v.lower() in words:
        return words[v.lower()]
    for k in sorted((k for k in words if " " in k), key=len, reverse=True):
        v = v.replace(k, words[k])
    v = "".join(words.get(t.lower(), t) for t in re.split(r"([\s/,()&.\-]+)", v))
    if re.search(r"[\u0900-\u097F]", v):
        try:
            v = _occ_online(_occ_norm(value))
        except Exception:
            return " ".join(str(value).split())        # anuvad na ho paye to jaisa likha tha
    return " ".join((w[:1].upper() + w[1:]) if w.islower() else w for w in v.split())

def p1_occupation_type(occupation):
    """'Govt' / 'Non Govt'; jahan kaam se pakka na ho (Teacher, Doctor...) wahan ''."""
    v = p1_occupation_english(occupation).lower()
    if not v:
        return ""
    if re.search(r"\b(non|not)[\s\-]*(govt|government)|\bprivate\b|\bpvt\b", v):
        return "Non Govt"
    if re.search(r"\b(govt|government)\b", v):
        return "Govt"
    if re.search(r"\b(police|constable|army|soldier|military|air force|navy|bsf|crpf|railways?|patwari|tehsildar|collector)\b", v):
        return "Govt"
    if p1_is_housewife(v) or re.search(r"\b(farmer|farming|agriculture|labour|labourer|laborer|business|businessman|shopkeeper|shop|"
                                       r"tailor|tailoring|mechanic|carpenter|blacksmith|advocate|lawyer|self[\s\-]*employed|unemployed)\b", v):
        return "Non Govt"
    return ""

def p1_date_format(value):
    """Har date ko DD/MM/YYYY banata hai (saath me time ho to rehta hai). Samajh na aaye to jaisi thi waisi."""
    import datetime as _dtm
    v = " ".join(str(value or "").split())
    if not v or v.lower() in ("nan", "nat", "none"):
        return ""
    time_part = ""
    m = re.match(r"(.*?)[ T](\d{1,2}:\d{2}(?::\d{2})?)(?:\.\d+)?$", v)
    if m:
        v_date, time_part = m.group(1), " " + m.group(2)
    else:
        v_date = v
    try:
        if m := re.fullmatch(r"(\d{4})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})", v_date):
            y, mo, d = (int(x) for x in m.groups())
        elif m := (re.fullmatch(r"(\d{1,2})\s*[-/. ]\s*(\d{1,2})\s*[-/. ]\s*(\d{4}|\d{2})", v_date)
                   or re.fullmatch(r"(\d{2})(\d{2})(\d{4})", v_date)):
            d, mo, y = (int(x) for x in m.groups())
            if mo > 12 >= d:                      # MM/DD/YYYY likha ho (jaise 05/25/2010)
                d, mo = mo, d
            if len(m.group(3)) == 2:
                y += 2000 if y <= _dtm.date.today().year % 100 else 1900
        elif m := re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?[-/ .]*([A-Za-z]{3,9})[-/ .,]*(\d{4})", v_date):
            d, y = int(m.group(1)), int(m.group(3))
            mo = "jan feb mar apr may jun jul aug sep oct nov dec".split().index(m.group(2)[:3].lower()) + 1
        elif re.fullmatch(r"[1-4]\d{4}(\.0)?", v_date):     # Excel serial number
            x = _dtm.date(1899, 12, 30) + _dtm.timedelta(days=int(float(v_date)))
            d, mo, y = x.day, x.month, x.year
        else:
            return v
        return _dtm.date(y, mo, d).strftime("%d/%m/%Y") + time_part
    except ValueError:
        return v

def p1_year_range(value, single_is_end=False):
    """Session / Last Exam Year ko YYYY-YY banata hai. Sirf ek saal likha ho to:
    Session 2026 -> 2026-27 ; Last Exam Year 2026 (single_is_end) -> 2025-26."""
    v = " ".join(str(value or "").split())
    if not v or v.lower() == "nan":
        return ""
    if m := re.fullmatch(r"(\d{4}|\d{2})\s*[-–—/ ]\s*(\d{4}|\d{2})", v):
        a, b = m.groups()
        y1 = int(a) if len(a) == 4 else 2000 + int(a)
        y2 = int(b) if len(b) == 4 else y1 // 100 * 100 + int(b)
        if y2 < y1 and len(b) == 2:
            y2 += 100
        if not (1950 <= y1 <= 2099 and 1 <= y2 - y1 <= 6):
            return v
    elif m := re.fullmatch(r"(\d{4})(\.0)?", v):
        y = int(m.group(1))
        if not 1950 <= y <= 2099:
            return v
        y1, y2 = (y - 1, y) if single_is_end else (y, y + 1)
    else:
        return v
    return f"{y1}-{y2 % 100:02d}"

def p1_apply_entry_rules(df):
    for _c, _end in (("Session", False), ("Last Exam Year", True)):
        if _c in df.columns:
            df[_c] = df[_c].fillna("").astype(str).apply(p1_year_range, single_is_end=_end)
    for _c in ("Date of Birth", "Form Date", "Entry Timestamp"):
        if _c in df.columns:
            df[_c] = df[_c].fillna("").astype(str).apply(p1_date_format)
    for _c in ("Class Studying", "Last Exam Class"):
        if _c in df.columns:
            df[_c] = df[_c].fillna("").astype(str).apply(p1_class_format)
    for _who in ("Father", "Mother"):
        _o, _t = f"{_who} Occupation", f"{_who} Occupation Type"
        if _o in df.columns and _t in df.columns:
            df[_o] = df[_o].fillna("").astype(str).apply(p1_occupation_english)
            _auto = df[_o].apply(p1_occupation_type)
            df.loc[_auto != "", _t] = _auto[_auto != ""]
    return df

def p1_form_load():
    if os.path.exists(P1_FORM_FILE):
        try:
            _d = pd.read_csv(P1_FORM_FILE, dtype=str, keep_default_na=False)
            for _c in P1_FORM_COLUMNS:
                if _c not in _d.columns:
                    _d[_c] = ""
            for _pn in ("Father Name", "Mother Name"):
                _d[_pn] = _d[_pn].apply(to_english_parent_name)
            return p1_apply_entry_rules(p1_fill_course_duration_df(_d[P1_FORM_COLUMNS]))
        except Exception:
            pass
    return pd.DataFrame(columns=P1_FORM_COLUMNS)

# 🔗 P1/P2/P3 ki Admission Form entries -> P15 ke Master Database (shared_student_database.csv) me apne aap jodna
#    Form No. = "Admission Application Number" (Application Number apne aap twin-sync se bhar jata hai)
def _p1_to_master_record(r):
    def g(k):
        v = str(r.get(k, "") or "").strip()
        return "" if v.lower() == "nan" else v
    _sess = g("Session")
    _ym = re.match(r"\s*(\d{4})", _sess)
    return {
        "Admission Application Number": g("Form No."),
        "Admission Session": _sess,
        "Admission Year": _ym.group(1) if _ym else "",
        "Admission Date": g("Form Date"),
        "Student Name": g("Applicant Name (English)") or g("Applicant Name (Hindi)"),
        "Photo": g("Photo"),
        "Father Name": g("Father Name"),
        "Mother Name": g("Mother Name"),
        "Date of Birth": g("Date of Birth"),
        "Category": g("Category"),
        "Subject": g("Applied Certificate Course") or P1_DEFAULT_COURSE,
        "Duration": g("Duration") or P1_DEFAULT_DURATION,
        "Mobile Number": g("Mobile No."),
        "Email ID": g("Email ID"),
        "Address": g("Permanent Address"),
    }

def _p1_name_key(v):
    return " ".join(str(v).upper().split())

def p1_sync_to_master(df_forms):
    """Form entries ko Master DB me upsert karta hai. Match sirf Form No. se hota hai, isliye P3 me naam ya koi bhi detail
    sudharne par Master ki wahi row update hoti hai (nayi row nahi banti). P3 ke jo fields Master me hote hain wo P3 jaise hi ho jaate
    hain (khali kiya hua field bhi). Master ke baaki columns (marks, CCE aadi) nahi chhute. Return: (added, updated)."""
    master = load_live_data()
    for c in DEFAULT_COLUMNS:
        if c not in master.columns:
            master[c] = ""
    added = updated = 0
    for r in df_forms.to_dict(orient="records"):
        rec = _p1_to_master_record(r)
        if not rec["Admission Application Number"]:
            continue
        hit = master.index[master["Admission Application Number"].astype(str).str.strip() == rec["Admission Application Number"]]
        if len(hit):
            for k, v in rec.items():
                master.loc[hit[0], k] = v
            updated += 1
        else:
            row = {c: "" for c in master.columns}
            row.update(rec)
            master = pd.concat([master, pd.DataFrame([row])], ignore_index=True)
            added += 1
    save_live_data(master)
    return added, updated

def p1_master_renumber(old_df, new_df):
    """Renumber ke baad Master DB ke Form No. bhi naye number se badal deta hai (pehle sab match, phir ek saath badlav)."""
    master = load_live_data()
    olds = p1_sort_entries(old_df).reset_index(drop=True)
    scan_rename([(olds.at[i, "Form No."], new_df.at[i, "Form No."]) for i in range(min(len(olds), len(new_df)))])
    plan = []
    for i in range(min(len(olds), len(new_df))):
        o_no = str(olds.at[i, "Form No."]).strip()
        nm = _p1_name_key(olds.at[i, "Applicant Name (English)"] or olds.at[i, "Applicant Name (Hindi)"])
        hit = master.index[(master["Admission Application Number"].astype(str).str.strip() == o_no) &
                           (master["Student Name"].map(_p1_name_key) == nm)]
        if len(hit):
            plan.append((hit[0], str(new_df.at[i, "Form No."]).strip()))
    for idx, n_no in plan:
        master.loc[idx, "Admission Application Number"] = n_no
    save_live_data(master)


def p1_master_rename(changes):
    """Edit me Form No. badalne par Master DB ka number bhi badalta hai. changes = [(purana_no, naam, naya_no)].
    Pehle sab match hote hain, phir ek saath badlav (isliye do bacchon ke number aapas me badalna bhi chalta hai)."""
    if not changes:
        return
    scan_rename([(o, n) for o, _nm, n in changes])
    master = load_live_data()
    plan = []
    for o_no, nm, n_no in changes:
        hit = master.index[(master["Admission Application Number"].astype(str).str.strip() == str(o_no).strip()) &
                           (master["Student Name"].map(_p1_name_key) == _p1_name_key(nm))]
        if len(hit):
            plan.append((hit[0], str(n_no).strip()))
    for idx, n_no in plan:
        master.loc[idx, "Admission Application Number"] = n_no
    save_live_data(master)


def p1_default_course_duration(course, duration):
    """Course ka naam / Duration khali ho (type nahi kiya, ya phone se form ki photo me nahi mila) to ye default lagta hai."""
    c = str(course or "").strip()
    d = str(duration or "").strip()
    if not c or c.lower() == "nan":
        c = P1_DEFAULT_COURSE
    if not d or d.lower() == "nan":
        d = P1_DEFAULT_DURATION
    return c, d

def p1_fill_course_duration_df(df):
    """DataFrame me jahan Course / Duration khali ho wahan default bhar do."""
    if df is None or len(df) == 0:
        return df
    df = df.copy()
    for _col, _dv in (("Applied Certificate Course", P1_DEFAULT_COURSE), ("Duration", P1_DEFAULT_DURATION)):
        if _col in df.columns:
            _v = df[_col].fillna("").astype(str).str.strip()
            df[_col] = _v.where(~(_v.eq("") | _v.str.lower().eq("nan")), _dv)
    return df

def p1_form_save(df_to_save, sync=False):
    # P1/P2/P3 ki entries sirf P1 file (P3 list) me jaati hain. Master (P8) me sirf P3 ke "Save to Master Database" button se jaati hain (sync=True).
    df_to_save = p1_fill_course_duration_df(df_to_save)
    for _c in P1_FORM_COLUMNS:
        if _c not in df_to_save.columns:
            df_to_save[_c] = ""
    for _pn in ("Father Name", "Mother Name"):
        df_to_save[_pn] = df_to_save[_pn].apply(to_english_parent_name)
    df_to_save = p1_apply_entry_rules(df_to_save)
    df_to_save[P1_FORM_COLUMNS].to_csv(P1_FORM_FILE, index=False, encoding="utf-8-sig")
    if sync:
        try:
            p1_sync_to_master(df_to_save[P1_FORM_COLUMNS].fillna("").astype(str))
        except Exception as _e:
            try:
                st.warning(f"⚠️ Entry P1 में सेव हो गई, पर P8 Master Database में जोड़ने में समस्या: {_e}")
            except Exception:
                pass


def p1_natural_key(text):
    """'B.A.LL.B 2 Sem' < 'B.A.LL.B 10 Sem' (ank ko sankhya ki tarah), badi-chhoti letter ek jaisi."""
    return [int(x) if x.isdigit() else x.casefold() for x in re.split(r"(\d+)", str(text).strip())]

def p1_sort_entries(df):
    """Sirf Applicant Name (English) ke hisaab se A->Z (Class se koi matlab nahi). Index (original labels) wahi rehta hai."""
    if df.empty:
        return df
    _nm = df["Applicant Name (English)"].astype(str).str.strip()
    _order = sorted(df.index, key=lambda i: (_nm[i] == "", p1_natural_key(_nm[i])))
    return df.loc[_order]

# ---- P3 Print / PDF: 3 hastakshar (designation + naam) — Course ke hisaab se alag naam rakhe ja sakte hain ----
P3_SIGN_FILE = "p3_signatories.json"
P3_SIGN_DEFAULT = [
    {"designation": "तैयार करने वाला / Prepared By", "name": ""},
    {"designation": "जाँचकर्ता / Verified By", "name": ""},
    {"designation": "प्राचार्य / Principal", "name": ""},
]


def p3_sign_size_val(v):
    """Sign ka size (% me): 40 se 250, default 100 (= normal)."""
    try:
        return max(40, min(250, int(float(v))))
    except Exception:
        return 100


P3_SIGN_MAX = 6


def p3_sign_rot_val(v):
    """Sign ko ghumane ka kon (degree): -180 se 180. Positive = ghadi ki disha (clockwise)."""
    try:
        return ((int(float(v)) + 180) % 360) - 180
    except Exception:
        return 0


def _p3_sign_norm(lst):
    out = []
    _n = min(len(lst), P3_SIGN_MAX) if isinstance(lst, list) and len(lst) > 0 else 3
    for i in range(_n):
        _d = lst[i] if isinstance(lst, list) and i < len(lst) and isinstance(lst[i], dict) else {}
        out.append({"designation": str(_d.get("designation", (P3_SIGN_DEFAULT[i]["designation"] if i < len(P3_SIGN_DEFAULT) else "")) or "").strip(),
                    "name": str(_d.get("name", "") or "").strip(),
                    "img": str(_d.get("img", "") or "").strip(),
                    "size": p3_sign_size_val(_d.get("size")),
                    "rot": p3_sign_rot_val(_d.get("rot"))})
    return out


def p3_sign_img_uri(file_bytes):
    """Upload ki hui sign ki photo -> chhoti PNG (data-URL). Safed background hata kar transparent bana deta hai."""
    from PIL import Image
    _im = Image.open(io.BytesIO(file_bytes))
    _im = _im.convert("RGBA")
    _px = _im.getdata()
    _im.putdata([(r, g, b, 0) if (r > 235 and g > 235 and b > 235) else (r, g, b, a) for (r, g, b, a) in _px])
    _im.thumbnail((640, 260))
    _buf = io.BytesIO()
    _im.save(_buf, format="PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(_buf.getvalue()).decode()


def p3_sign_trim(data_url, rot=0):
    """Sign ke aas-paas ki khali (transparent / safed) jagah kaat deta hai, taaki sign print me poori bhar kar bada dikhe."""
    try:
        from PIL import Image
        _m = re.match(r"data:image/[A-Za-z0-9.+-]+;base64,(.*)", str(data_url or ""), re.S)
        _im = Image.open(io.BytesIO(base64.b64decode(_m.group(1)))).convert("RGBA")
        _rot = p3_sign_rot_val(rot)
        if _rot:
            _im = _im.rotate(-_rot, expand=True, resample=Image.BICUBIC, fillcolor=(0, 0, 0, 0))
        _a = _im.split()[3].point(lambda v: 255 if v > 20 else 0)
        _bb = _a.getbbox()
        if not _bb:
            return data_url
        _pad = 4
        _bb = (max(_bb[0] - _pad, 0), max(_bb[1] - _pad, 0), min(_bb[2] + _pad, _im.size[0]), min(_bb[3] + _pad, _im.size[1]))
        _buf = io.BytesIO()
        _im.crop(_bb).save(_buf, format="PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(_buf.getvalue()).decode()
    except Exception:
        return data_url


def p3_sign_load():
    """{"default": [3 dict], "courses": {course: [3 dict]}}"""
    try:
        with open(P3_SIGN_FILE, "r", encoding="utf-8") as _f:
            _j = json.load(_f)
        return {"default": _p3_sign_norm(_j.get("default")),
                "courses": {str(k): _p3_sign_norm(v) for k, v in (_j.get("courses") or {}).items()},
                "dept_default": str(_j.get("dept_default") or "").strip(),
                "dept_courses": {str(k): str(v or "").strip() for k, v in (_j.get("dept_courses") or {}).items()},
                "locked": bool(_j.get("locked", False))}
    except Exception:
        return {"default": _p3_sign_norm(None), "courses": {}, "dept_default": "", "dept_courses": {}, "locked": False}


def p3_sign_save(cfg):
    with open(P3_SIGN_FILE, "w", encoding="utf-8") as _f:
        json.dump(cfg, _f, ensure_ascii=False, indent=2)


def p3_dept_for(cfg, course=""):
    """Is course ke liye alag Department saved ho to wo, warna Default Department (khali bhi ho sakta hai)."""
    if not cfg:
        return ""
    _c = re.sub(r"\s+", " ", str(course or "").strip()).casefold()
    for _k, _v in (cfg.get("dept_courses") or {}).items():
        if _c and re.sub(r"\s+", " ", str(_k).strip()).casefold() == _c and str(_v).strip():
            return str(_v).strip()
    return str(cfg.get("dept_default") or "").strip()


def p3_sign_for(cfg, course=""):
    """Is course ke liye alag naam saved ho to wo, warna Default (sab course ke liye)."""
    if not cfg:
        return _p3_sign_norm(None)
    _c = re.sub(r"\s+", " ", str(course or "").strip()).casefold()
    for _k, _v in (cfg.get("courses") or {}).items():
        if re.sub(r"\s+", " ", str(_k).strip()).casefold() == _c and _c:
            return _v
    return cfg.get("default") or _p3_sign_norm(None)


# ---- P3 list: column ka kram + Ascending/Descending sort ----
P3_VIEW_FIRST = [
    "Form No.", "Photo", "Session", "Applicant Name (English)", "Applicant Name (Hindi)",
    "Father Name", "Father Occupation", "Father Occupation Type",
    "Mother Name", "Mother Occupation", "Mother Occupation Type",
    "Date of Birth", "Category",
]


def p3_order_columns(df):
    """Form No., Photo, Session, English naam, Hindi naam, Father, Mother, DOB, Category ... phir baaki sab."""
    _first = [c for c in P3_VIEW_FIRST if c in df.columns]
    return df[_first + [c for c in df.columns if c not in _first]]


def p3_sort_df(df, col, ascending=True):
    """Chune hue column ke hisaab se sort. Khaali values hamesha aakhir me. Index (original labels) wahi rehta hai."""
    if df.empty or col not in df.columns:
        return df
    _s = df[col].astype(str).str.strip()
    if col in ("Date of Birth", "Form Date"):
        _dt = pd.to_datetime(_s, format="%d/%m/%Y", errors="coerce")
        _keys = {i: (pd.isna(_dt[i]), _dt[i].value if not pd.isna(_dt[i]) else 0) for i in df.index}
        _filled = [i for i in df.index if not _keys[i][0]]
        _empty = [i for i in df.index if _keys[i][0]]
        _filled.sort(key=lambda i: _keys[i][1], reverse=not ascending)
        return df.loc[_filled + _empty]
    _filled = [i for i in df.index if _s[i] != ""]
    _empty = [i for i in df.index if _s[i] == ""]
    _filled.sort(key=lambda i: p1_natural_key(_s[i]), reverse=not ascending)
    return df.loc[_filled + _empty]


def p1_next_form_no(df):
    """Agla Form No.: LAW001 se shuru, phir LAW002, LAW003 ..."""
    _nums = []
    for x in df["Form No."].astype(str):
        m = re.fullmatch(r"LAW(\d+)", x.strip(), re.I)
        if m:
            _nums.append(int(m.group(1)))
    return f"LAW{(max(_nums) if _nums else 0) + 1:03d}"

def p1_renumber_law(df):
    """Sirf Naam (A->Z) ke kram me sabko LAW001, LAW002 ... Form No. deta hai."""
    out = p1_sort_entries(df).copy()
    out["Form No."] = [f"LAW{n:03d}" for n in range(1, len(out) + 1)]
    return out.reset_index(drop=True)

# ==========================================================
# 🧮 P6 (Marks) / 🏆 P7 (Result) — Marks 100 me se, Percentage aur Grade apne aap
# ==========================================================
P6_MARKS_FILE = "p6_marks.csv"        # Form No. -> Marks Obtained (yahin save hota hai)
P6_TOTAL_MARKS = 100                  # ✏️ Total marks
# ✏️ Grade scale: (minimum percentage, grade) — upar se neeche. Isse kam ho to P7_FAIL_GRADE.
P7_GRADE_SCALE = [(90, "A+"), (80, "A"), (70, "B+"), (60, "B"), (50, "C"), (40, "D")]
P7_FAIL_GRADE = "F"


def p67_row_id(r):
    """Master ki ek row ka ID (Form No.): pehla bhara hua ID-column."""
    for _c in P67_ID_COLUMNS:
        _v = str(r.get(_c, "")).strip()
        if _v and _v.lower() != "nan":
            return _v
    return ""


def p6_marks_migrate_legacy():
    """Purani p6_marks.csv ke marks ek baar P8 Master Database ke 'Marks Obtained' me daal do (jo master me hain unhi ke)."""
    if not os.path.exists(P6_MARKS_FILE):
        return
    try:
        _d = pd.read_csv(P6_MARKS_FILE, dtype=str, keep_default_na=False)
        _old = {str(r["Form No."]).strip(): str(r["Marks Obtained"]).strip() for _, r in _d.iterrows()}
        _m = load_live_data().fillna("").astype(str)
        _ch = False
        for _i in _m.index:
            _id = p67_row_id(_m.loc[_i])
            if _id and _old.get(_id) and not str(_m.at[_i, "Marks Obtained"]).strip():
                _m.at[_i, "Marks Obtained"] = _old[_id]
                _ch = True
        if _ch:
            save_live_data(_m)
        os.replace(P6_MARKS_FILE, P6_MARKS_FILE + ".migrated")
    except Exception:
        pass


def p6_marks_load():
    """{Form No.: Marks} — sirf P8 Master Database se ('Marks Obtained' column). Master se row hati to uske marks bhi gaye."""
    p6_marks_migrate_legacy()
    _m = load_live_data().fillna("").astype(str)
    _out = {}
    for _, _r in _m.iterrows():
        _id, _mk = p67_row_id(_r), str(_r.get("Marks Obtained", "")).strip()
        if _id and _mk and _mk.lower() != "nan":
            _out[_id] = _mk
    return _out


def p6_marks_save(marks_map):
    """Marks seedha P8 Master Database ke 'Marks Obtained' column me likhta hai (map me jo ID nahi, uske marks khali)."""
    _m = load_live_data().fillna("").astype(str)
    for _i in _m.index:
        _id = p67_row_id(_m.loc[_i])
        if _id:
            _m.at[_i, "Marks Obtained"] = str(marks_map.get(_id, "")).strip()
    save_live_data(_m)


def p67_num(v):
    try:
        if v is None or str(v).strip() == "" or str(v).strip().lower() == "nan":
            return None
        return float(str(v).strip())
    except Exception:
        return None


def p67_pct(marks):
    return None if marks is None or pd.isna(marks) else round(float(marks) * 100.0 / P6_TOTAL_MARKS, 2)


def p67_pct_text(marks):
    _p = p67_pct(marks)
    return "" if _p is None else f"{_p:.2f}%"


def p67_grade(marks):
    _p = p67_pct(marks)
    if _p is None:
        return "—"
    for _min, _g in P7_GRADE_SCALE:
        if _p >= _min:
            return _g
    return P7_FAIL_GRADE


P67_ID_COLUMNS = ["Admission Application Number", "Application Number", "Roll No.", "Unique ID", "Enrollment No.", "Application Enrollment No."]


def p67_students():
    """Sari student list sirf P8 Master Database se. Columns: Form No., Student Name, Father Name.
    Form No. = pehla bhara hua ID: Admission Application Number -> Application Number -> Roll No. -> Unique ID -> Enrollment No.
    Master se row delete hui to wo P6 / P7 se bhi hat jaati hai."""
    _m = load_live_data().fillna("").astype(str)
    _rows, _seen, _skip = [], set(), 0
    for _, _r in _m.iterrows():
        _nm = str(_r.get("Student Name", "")).strip()
        _fn = p67_row_id(_r)
        if not _nm and not _fn:
            continue
        if not _fn or _fn in _seen:
            _skip += 1
            continue
        _seen.add(_fn)
        _rows.append({"Form No.": _fn, "Student Name": _nm, "Father Name": str(_r.get("Father Name", "")).strip()})
    st.session_state["p67_master_rows"] = len(_m)
    st.session_state["p67_skipped"] = _skip
    st.session_state["p67_source"] = "P8 Master Database"
    return pd.DataFrame(_rows, columns=["Form No.", "Student Name", "Father Name"])


def p67_base_df():
    """P8 Master Database ki list + P6 ke saved marks. Columns: Form No., Student Name, Father Name, Marks Obtained."""
    _d = p67_students()
    _marks = p6_marks_load()
    _d["Marks Obtained"] = [p67_num(_marks.get(_fn)) for _fn in _d["Form No."]]
    return _d


# ==========================================================
# 🧮 P6 working list (draft) — Blank List / Photo se marks / Save to Database
# Draft sirf P6 me rehti hai. 💾 Save to Database dabate hi marks P7 (p6_marks.csv) me chale jaate hain
# aur P6 ki draft list khali ho jaati hai.
# ==========================================================
P6_AUTOLOAD_FLAG = "p6_autoload_done.flag"   # ek baar auto-load / ya Save ho gaya -> ab P6 sirf Blank List dabane par bharega
P6_DRAFT_FILE = "p6_draft.csv"        # P6 me abhi chal rahi list: Form No. -> Marks Obtained (khali bhi ho sakta hai)


def p6_draft_load():
    if os.path.exists(P6_DRAFT_FILE):
        try:
            _d = pd.read_csv(P6_DRAFT_FILE, dtype=str, keep_default_na=False)
            return {str(r["Form No."]).strip(): str(r["Marks Obtained"]).strip() for _, r in _d.iterrows()}
        except Exception:
            pass
    return {}


def p6_draft_save(d):
    """Draft file me Form No. + Name + Father Name + Marks sab saath rakhta hai (taaki list dikhane ke liye dobara lookup na lage)."""
    _names = {}
    if os.path.exists(P6_DRAFT_FILE):
        try:
            _o = pd.read_csv(P6_DRAFT_FILE, dtype=str, keep_default_na=False)
            for _, _r in _o.iterrows():
                _names[str(_r["Form No."]).strip()] = (str(_r.get("Student Name", "")), str(_r.get("Father Name", "")))
        except Exception:
            pass
    try:
        for _, _r in p67_students().iterrows():
            _names[_r["Form No."]] = (_r["Student Name"], _r["Father Name"])
    except Exception:
        pass
    pd.DataFrame([{"Form No.": k, "Student Name": _names.get(k, ("", ""))[0], "Father Name": _names.get(k, ("", ""))[1], "Marks Obtained": v}
                  for k, v in d.items()],
                 columns=["Form No.", "Student Name", "Father Name", "Marks Obtained"]).to_csv(P6_DRAFT_FILE, index=False, encoding="utf-8-sig")


def p6_draft_df(draft):
    """P6 ki list: P8 Master ke students jo draft me hain. Columns: Form No., Student Name, Father Name, Marks Obtained."""
    _d = p67_students()
    _d = _d[_d["Form No."].isin(list(draft.keys()))].copy().reset_index(drop=True)
    _d["Marks Obtained"] = pd.to_numeric(pd.Series([p67_num(draft.get(_fn)) for _fn in _d["Form No."]], dtype="object"), errors="coerce").astype("float64")
    return _d


def p6_vision_rows(data_url, prompt):
    """Photo + prompt -> (rows, error). Pehle free Gemini, nahi to Claude (ANTHROPIC_API_KEY)."""
    if _p7_gemini_key():
        return _p7_gemini_rows(data_url, prompt)
    _key = None
    try:
        _key = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        _key = None
    _key = _key or os.environ.get("ANTHROPIC_API_KEY")
    if not _key:
        return None, "Photo पढ़ने के लिए Streamlit Secrets में GEMINI_API_KEY (free) जोड़ें — aistudio.google.com से मिलती है।"
    try:
        import anthropic
    except Exception:
        return None, "'anthropic' package install नहीं है — requirements.txt में anthropic जोड़ें।"
    _m = re.match(r"data:(image/[A-Za-z0-9.+-]+);base64,(.*)", str(data_url), re.S)
    if not _m:
        return None, "Image पढ़ने लायक format में नहीं मिली।"
    try:
        _resp = anthropic.Anthropic(api_key=_key).messages.create(
            model=F7_OCR_MODEL, max_tokens=8000,
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": _m.group(1), "data": _m.group(2)}},
                {"type": "text", "text": prompt}]}])
        _txt = "".join(getattr(_b, "text", "") for _b in _resp.content if getattr(_b, "type", "") == "text")
        _a, _b2 = _txt.find("{"), _txt.rfind("}")
        if _a < 0 or _b2 <= _a:
            return None, "Image से कोई table नहीं पढ़ी जा सकी।"
        return list(json.loads(_txt[_a:_b2 + 1]).get("rows", [])), None
    except Exception as _e:
        return None, f"Image पढ़ने में समस्या: {_e}"


def p6_ocr_marks_image(data_url):
    """Marks list ki photo se (S.No., Form No., Name, Marks) padhta hai. Return: (rows, error)."""
    _prompt = (
        "This image is a marks list of college students (printed or handwritten). Typical columns: S. No., Form No. / Roll No. / "
        f"Application No., Student Name, Father Name, Marks Obtained (out of {P6_TOTAL_MARKS}), maybe Signature.\n"
        "Read EVERY student row. For each row return: s_no, form_no (the ID printed in that row, e.g. LAW001 or 12; \"\" if none), "
        "name (student name as written; \"\" if none) and marks (the Marks Obtained only).\n"
        "Rules: marks is a number (decimal allowed) or the text AB for absent. If the marks cell is empty or you cannot read it with "
        "certainty, use \"\" - never guess or calculate. Ignore Total / Percentage / Signature columns.\n"
        "Return ONLY valid JSON, no markdown, exactly this shape:\n"
        '{"rows":[{"s_no":"1","form_no":"LAW001","name":"Ravi Kumar","marks":"78"}]}'
    )
    return p6_vision_rows(data_url, _prompt)


def p6_apply_ocr(rows, df):
    """OCR rows ko list (df) ke students se milao: Form No. -> S.No. -> Naam. Return: (filled{form_no: marks}, unmatched[str])."""
    import difflib as _dl
    def _fkey(v):
        v = str(v or "").strip().upper()
        _m = re.fullmatch(r"(?:LAW)?\s*0*(\d+)", v)
        return _m.group(1) if _m else v
    def _nkey(v):
        return re.sub(r"[^a-z0-9\u0900-\u097F]+", "", str(v or "").casefold())
    _by_form = {_fkey(r["Form No."]): r["Form No."] for _, r in df.iterrows()}
    _names = {_nkey(r["Student Name"]): r["Form No."] for _, r in df.iterrows() if _nkey(r["Student Name"])}
    _order = list(df["Form No."])
    _filled, _bad = {}, []
    for _r in rows:
        _mk = str(_r.get("marks", "") or "").strip()
        _num = p67_num(_mk)
        if _num is None or _num < 0 or _num > P6_TOTAL_MARKS:
            if _mk and _mk.upper() != "AB":
                _bad.append(f"{_r.get('form_no') or _r.get('s_no') or '?'} {_r.get('name', '')} — marks '{_mk}' सही नहीं")
            continue
        _fn = _by_form.get(_fkey(_r.get("form_no"))) if str(_r.get("form_no", "")).strip() else None
        if not _fn and str(_r.get("name", "")).strip():
            _nk = _nkey(_r.get("name"))
            _fn = _names.get(_nk)
            if not _fn:
                _c = _dl.get_close_matches(_nk, list(_names.keys()), n=1, cutoff=0.85)
                _fn = _names[_c[0]] if _c else None
        if not _fn and not str(_r.get("form_no", "")).strip() and not str(_r.get("name", "")).strip():
            try:
                _i = int(str(_r.get("s_no", "")).strip()) - 1
                _fn = _order[_i] if 0 <= _i < len(_order) else None
            except Exception:
                _fn = None
        if _fn:
            _filled[_fn] = f"{_num:g}"
        else:
            _bad.append(f"{_r.get('form_no') or _r.get('s_no') or '?'} {_r.get('name', '')} — list में नहीं मिला")
    return _filled, _bad


P67_COLLEGE_HI = "शासकीय कमलाराजा कन्या स्नातकोत्तर स्वशासी महाविद्यालय ग्वालियर (म.प्र.)"
P67_COLLEGE_EN = "Govt. Kamla Raja Girls Post Graduate Autonomous College, Gwalior (M.P.)"


def p67_logos():
    """P3 jaise hi do logo (left: college, right: short-term course) data-URI me. Na mile to ''."""
    _l = find_college_logo_uri() or get_image_base64(st.session_state.pre_login_config.get("logo_path", "logo pratap.png"))
    return _l, find_short_term_logo_uri()


def p67_excel_bytes(df_out, title, sign=False, show_date=True, landscape=True, subtitle=""):
    """Logo + college naam + title ke saath formatted .xlsx (P3 ke print jaisa header)."""
    import base64 as _b64
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    _df = df_out.fillna("").astype(str).reset_index(drop=True)
    if sign:
        _df = _df.assign(Signature="")
    _cols = ["S.No."] + list(_df.columns)
    wb = Workbook()
    ws = wb.active
    ws.title = (re.sub(r"[\\/*?:\[\]]", "-", str(title)).strip("' ")[:28] or "Sheet1")   # Excel sheet name me : / \ ? * [ ] allowed nahi
    n = len(_cols)
    _last = get_column_letter(n)
    for _r, (_txt, _font) in enumerate([
        (P67_COLLEGE_HI, Font(bold=True, size=14, color="0F2A4A")),
        (P67_COLLEGE_EN, Font(bold=True, size=11, color="A97A25")),
        ((str(subtitle), Font(bold=True, size=11, color="0F2A4A")) if subtitle else
         (f"{title} — {pd.Timestamp.now().strftime('%d/%m/%Y')}" if show_date else str(title), Font(size=10, color="555555")))], start=1):
        ws.merge_cells(f"A{_r}:{_last}{_r}")
        ws[f"A{_r}"] = _txt
        ws[f"A{_r}"].font = _font
        ws[f"A{_r}"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[_r].height = 24
    if subtitle:   # 🟢 Course | Duration (row 3, bina label ke) ke baad title (row 4)
        ws.merge_cells(f"A4:{_last}4")
        ws["A4"] = (f"{title} — {pd.Timestamp.now().strftime('%d/%m/%Y')}" if show_date else str(title))
        ws["A4"].font = Font(size=10, color="555555")
        ws["A4"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[4].height = 24
    _hdr = 5
    _thin = Side(style="thin", color="9AA5B5")
    for i, c in enumerate(_cols, start=1):
        _c = ws.cell(row=_hdr, column=i, value=c)
        _c.font = Font(bold=True, color="FFFFFF")
        _c.fill = PatternFill("solid", fgColor="0F2A4A")
        _c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        _c.border = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
    for r, row in enumerate(_df.values.tolist(), start=1):
        for i, v in enumerate([r] + row, start=1):
            _c = ws.cell(row=_hdr + r, column=i, value=v)
            _c.border = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
            _c.alignment = Alignment(vertical="center", wrap_text=True)
        if sign:
            ws.row_dimensions[_hdr + r].height = 28
    for i, c in enumerate(_cols, start=1):
        _long = max([len(str(c))] + [len(str(v)) for v in ([*range(1, len(_df) + 1)] if i == 1 else _df.iloc[:, i - 2].head(500))])
        ws.column_dimensions[get_column_letter(i)].width = 28 if (sign and c == "Signature") else min(max(_long + 3, 8), 40)
    ws.freeze_panes = f"A{_hdr + 1}"
    ws.page_setup.orientation = "landscape" if landscape else "portrait"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = f"{_hdr}:{_hdr}"
    for _uri, _anchor in zip(p67_logos(), ("A1", f"{_last}1")):
        _m = re.match(r"data:image/[a-z+.-]+;base64,(.*)", _uri or "", re.S)
        if not _m:
            continue
        try:
            _img = XLImage(io.BytesIO(_b64.b64decode(_m.group(1))))
            _img.width, _img.height = 62, 62
            ws.add_image(_img, _anchor)
        except Exception:
            pass
    ws.row_dimensions[1].height = 30
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def pfit_button(key):
    """↔️ Har print / PDF list ke liye 'Column Autofit' toggle button. Return: True = autofit chalu."""
    _k = "pfit_" + key
    _on = bool(st.session_state.get(_k, False))
    st.button("✅ Column Autofit चालू है (बंद करने के लिए दबाएँ)" if _on else "↔️ Column Autofit करें (PDF / Print)",
              key=_k + "_btn", use_container_width=True, type="primary" if _on else "secondary",
              on_click=lambda: st.session_state.update({_k: not st.session_state.get(_k, False)}))
    return bool(st.session_state.get(_k, False))


def pprev_button(key):
    """👁️ Har print / PDF list ke liye 'Print / PDF Preview' toggle button. Return: True = preview khula hai."""
    _k = "pprev_" + key
    _on = bool(st.session_state.get(_k, False))
    st.button("✖️ Preview बंद करें" if _on else "👁️ Print / PDF का Preview देखें",
              key=_k + "_btn", use_container_width=True, type="secondary" if _on else "primary",
              on_click=lambda: st.session_state.update({_k: not st.session_state.get(_k, False)}))
    return bool(st.session_state.get(_k, False))


def pprev_wrap(html_str, width):
    """PDF / Print wale HTML ko screen par dikhane layak banata hai (jo page banenge wahi, chhoti screen par scale hokar)."""
    _pre = ('<style>.bar{display:none!important}html,body{background:#E9EDF3!important}'
            '#area{background:#fff;box-shadow:0 2px 12px rgba(15,42,74,.25);transform-origin:top left;margin:10px 0 0 10px;}'
            '.pg{margin-bottom:14px;box-shadow:0 1px 6px rgba(15,42,74,.2);}</style>')
    _post = ("<script>function pfit(){var a=document.getElementById('area');if(!a)return;var k=Math.min(1,(document.body.clientWidth-20)/%d);"
             "a.style.width='%dpx';a.style.transform='scale('+k+')';document.body.style.height=(a.offsetHeight*k+24)+'px';}"
             "window.addEventListener('load',pfit);window.addEventListener('resize',pfit);"
             "if(document.fonts&&document.fonts.ready){document.fonts.ready.then(pfit);}setTimeout(pfit,400);</script>") % (width, width)
    _h = html_str.replace("#area{position:absolute;left:-12000px;top:0;", "#area{position:static;")
    return _pre + _h + _post


def pfit_widths(headers, rows, total, mx=300):
    """Autofit: har column ki chaudai (px) uske data ki sabse lambi line ke hisab se; total me fit."""
    _nat = []
    for _j, _h in enumerate(headers):
        _l = max([len(str(_h))] + [len(str(r[_j])) for r in rows] or [1])
        _nat.append(min(max(_l * 7.2 + 18, 50), mx))
    _sc = total / sum(_nat) if _nat else 1
    return [w * _sc for w in _nat]


def pphoto_button(key):
    """📷 Har print / PDF list ke liye 'Photo Column' toggle button. Return: True = photo column chalu."""
    _k = "pphoto_" + key
    _on = bool(st.session_state.get(_k, False))
    st.button("✅ Photo Column चालू है (हटाने के लिए दबाएँ)" if _on else "📷 Photo Column जोड़ें (PDF / Print)",
              key=_k + "_btn", use_container_width=True, type="primary" if _on else "secondary",
              on_click=lambda: st.session_state.update({_k: not st.session_state.get(_k, False)}))
    return bool(st.session_state.get(_k, False))


def pphoto_map():
    """P8 Master Database se: Form No. -> photo (data-URL)."""
    _out = {}
    try:
        _m = load_live_data().fillna("").astype(str)
    except Exception:
        return _out
    if "Photo" not in _m.columns:
        return _out
    for _, _r in _m.iterrows():
        _ph = str(_r.get("Photo", "")).strip()
        if _ph:
            _out.setdefault(p67_row_id(_r), _ph)
    return _out


def pphoto_cell(photo_val, w=34, h=44):
    """Print / PDF table ke liye chhoti photo (<img>); photo na ho to 'फोटो नहीं'."""
    _raw = p3_photo_bytes(photo_val)
    if _raw:
        try:
            from PIL import Image, ImageOps
            _im = ImageOps.exif_transpose(Image.open(io.BytesIO(_raw))).convert("RGB")
            _im = ImageOps.pad(_im, (w * 3, h * 3), color="white")
            _buf = io.BytesIO()
            _im.save(_buf, format="JPEG", quality=85)
            return (f'<img src="data:image/jpeg;base64,{base64.b64encode(_buf.getvalue()).decode()}" '
                    f'style="display:block;margin:0 auto;width:{w}px;height:{h}px;border:1px solid #C9D3E0;background:#fff;">')
        except Exception:
            pass
    return f'<div style="margin:0 auto;width:{w}px;height:{h}px;font-size:8px;line-height:11px;color:#999;text-align:center;padding-top:{max(h // 2 - 11, 0)}px;box-sizing:border-box;border:1px solid #C9D3E0;">फोटो<br>नहीं</div>'


def p67_export_block(df_out, title, fname, key, sign=False, excel=True, show_date=True, landscape=True, subtitle="", sync_key=""):
    """List ke niche: 📥 Excel + 📄 PDF + 🖨️ Print (A4 Landscape). sign=True: aakhir me khali 'Signature' column."""
    import html as _h
    _df = df_out.fillna("").astype(str).reset_index(drop=True)
    _cb1, _cb2 = st.columns(2)
    with _cb1:
        _ph_on = pphoto_button(key) if "Form No." in _df.columns else False      # 📷 Photo Column button
    with _cb2:
        _fit_on = pfit_button(key)                                                  # ↔️ Column Autofit button
    _W = 1062 if landscape else 740
    _tbl_attr, _colgrp = "", ""
    if _fit_on:
        _fixed = 44 + (56 if _ph_on else 0) + (200 if sign else 0)
        _wd = pfit_widths(list(_df.columns), _df.values.tolist(), _W - 12 - _fixed)
        _colgrp = ("<colgroup><col style='width:44px'>" + ("<col style='width:56px'>" if _ph_on else "")
                   + "".join(f"<col style='width:{w:.1f}px'>" for w in _wd) + ("<col style='width:200px'>" if sign else "") + "</colgroup>")
        _tbl_attr = ' style="table-layout:fixed;word-wrap:break-word;overflow-wrap:anywhere"'
    _ph_map = pphoto_map() if _ph_on else {}
    _fn_list = _df["Form No."].tolist() if "Form No." in _df.columns else []
    _head = "<th>S.No.</th>" + ("<th>फोटो</th>" if _ph_on else "") + "".join(f"<th>{_h.escape(str(c))}</th>" for c in _df.columns) + ('<th style="width:200px">Signature</th>' if sign else "")
    _body = "".join(
        f"<tr><td>{i + 1}</td>" + (f'<td style="padding:2px;text-align:center;width:44px">{pphoto_cell(_ph_map.get(str(_fn_list[i]).strip(), ""))}</td>' if _ph_on else "")
        + "".join(f"<td>{_h.escape(str(v))}</td>" for v in row) + ('<td style="height:30px"></td>' if sign else "") + "</tr>"
        for i, row in enumerate(_df.values.tolist()))
    _stamp = pd.Timestamp.now().strftime("%d/%m/%Y")
    _html = """
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap" rel="stylesheet">
<style>
 body{margin:0;font-family:"Segoe UI","Noto Sans Devanagari",Arial,sans-serif;background:transparent;}
 .bar{display:flex;gap:16px;}
 .bar button{flex:1;height:46px;border:0;border-radius:10px;color:#fff;font-size:15px;font-weight:700;cursor:pointer;box-shadow:0 3px 8px rgba(0,0,0,.22);font-family:inherit;}
 .bar button:disabled{opacity:.65;cursor:wait;}
 #pdfBtn{background:linear-gradient(135deg,#E04B4B,#B02A2A);}
 #prBtn{background:linear-gradient(135deg,#2F6FDB,#1B4A9C);}
 #area{position:absolute;left:-12000px;top:0;width:__W__px;background:#fff;color:#000;padding:6px;}
 #area .hd{display:flex;align-items:center;gap:14px;padding:4px 4px 8px 4px;}
 #area .logo{width:68px;height:68px;object-fit:contain;flex-shrink:0;border-radius:10px;border:1.5px solid #C9973F;background:#fff;}
 #area .ttl{flex:1;text-align:center;}
 #area .hi{font-size:17px;font-weight:700;color:#0F2A4A;line-height:1.25;}
 #area .en{font-size:12.5px;font-weight:700;color:#A97A25;margin-top:1px;}
 #area .sub{font-size:13px;font-weight:700;color:#0F2A4A;margin-top:4px;}
 #area .d{text-align:center;margin:0 0 10px 0;font-size:12px;color:#444;}
 #area table{width:100%;border-collapse:collapse;font-size:13px;}
 #area th{background:#0F2A4A;color:#fff;padding:7px 8px;border:1px solid #0F2A4A;text-align:left;}
 #area td{padding:6px 8px;border:1px solid #9aa5b5;}
 #area tr{page-break-inside:avoid;} #area thead{display:table-header-group;}
 #area tr:nth-child(even) td{background:#F3F6FA;}
 @media print{ .bar{display:none;} #area{position:static;width:auto;} @page{size:A4 __ORIENT__;margin:8mm;} }
</style>
<div class="bar">
  <button id="pdfBtn" onclick="mkpdf()">📄 PDF डाउनलोड</button>
  <button id="prBtn" onclick="window.print()">🖨️ Print</button>
</div>
<div id="area">__HEADER__<p class="d">__DATELINE__</p><table__TBLATTR__>__COLGROUP__<thead><tr>__HEAD__</tr></thead><tbody>__BODY__</tbody></table></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js"></script>
<script>
async function mkpdf(){
  var b=document.getElementById('pdfBtn');
  if(!window.html2pdf){alert('PDF library load nahi hui (internet check karein). Tab tak Print -> Save as PDF use karein.');return;}
  b.disabled=true; b.textContent='⏳ बन रही है...';
  try{ await document.fonts.load('400 14px "Noto Sans Devanagari"','अआइईक'); await document.fonts.ready; }catch(e){}
  var el=document.getElementById('area').cloneNode(true);
  el.removeAttribute('id'); el.style.position='static'; el.style.left='0'; el.style.top='0'; el.style.width='__W__px'; el.style.background='#fff';
  html2pdf().set({margin:8,filename:'__FNAME__.pdf',image:{type:'jpeg',quality:0.98},
    html2canvas:{scale:2,scrollX:0,scrollY:0,windowWidth:__W__},jsPDF:{unit:'mm',format:'a4',orientation:'__ORIENT__'},
    pagebreak:{mode:['css']}}).from(el).save().then(function(){b.disabled=false;b.textContent='📄 PDF डाउनलोड';});
}
</script>
"""
    _lg_l, _lg_r = p67_logos()
    _hdr_html = ('<div class="hd">' + (f'<img class="logo" src="{_lg_l}">' if _lg_l else '<div class="logo" style="border:none"></div>')
                 + f'<div class="ttl"><div class="hi">{P67_COLLEGE_HI}</div><div class="en">{P67_COLLEGE_EN}</div>'
                 + (f'<div class="sub">{_h.escape(subtitle)}</div>' if subtitle else "")
                 + f'<div class="sub">{_h.escape(title)}</div></div>'
                 + (f'<img class="logo" src="{_lg_r}">' if _lg_r else '<div class="logo" style="border:none"></div>') + '</div>')
    _html = (_html.replace("__HEADER__", _hdr_html).replace("__TITLE__", _h.escape(title)).replace("__ORIENT__", "landscape" if landscape else "portrait").replace("__W__", "1062" if landscape else "740").replace("__DATELINE__", f"Date: {_stamp}" if show_date else "")
                  .replace("__TBLATTR__", _tbl_attr).replace("__COLGROUP__", _colgrp).replace("__HEAD__", _head).replace("__BODY__", _body).replace("__FNAME__", fname))
    if sync_key:
        _html += P4_SYNC_JS.replace("__KEY__", sync_key)
    if excel:
        _c1, _c2 = st.columns([1, 2])
        with _c1:
            st.download_button("📥 Excel डाउनलोड (.xlsx)", data=p67_excel_bytes(_df, title, sign=sign, show_date=show_date, landscape=landscape, subtitle=subtitle),
                               file_name=f"{fname}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               key=key, use_container_width=True)
        with _c2:
            components.html(_html, height=56)
        st.caption("📄 PDF / 🖨️ Print A4 " + ("Landscape" if landscape else "Portrait") + " में बनता है। PDF बनने में कुछ सेकंड लग सकते हैं।")
    else:
        components.html(_html, height=56)
    if pprev_button(key):                                                          # 👁️ Print / PDF Preview button
        components.html(pprev_wrap(_html, _W), height=780, scrolling=True)



# ==========================================================
# 🗓️ P4 -> S4.2 : Date-wise Attendance Register (teacher khali box me P / A likhe)
# ==========================================================
P4_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
P4_ROWS_PER_PAGE = 19      # ek page par kitne students
P4_ROWS_PER_PAGE_PHOTO = 12  # photo column ke saath (photo ki wajah se row lambi hoti hai)
P4_MAX_DAYS = 365          # ek baar me max 1 saal


def p4_att_dates(d_from, d_to, skip_sunday=True):
    """From se To tak (dono shamil) ki dates ki list."""
    _all = [d_from + pd.Timedelta(days=i) for i in range((d_to - d_from).days + 1)]
    return [d for d in _all if not (skip_sunday and d.weekday() == 6)]


# MP शासन सामान्य अवकाश 2027 (समाचार रिपोर्टों से; नए साल की list यहाँ जोड़ें)
P4_GOVT_HOLIDAYS = {
    "20270126": "गणतंत्र दिवस",
    "20270220": "संत रविदास जयंती",
    "20270306": "महाशिवरात्रि",
    "20270310": "ईद-उल-फितर",
    "20270323": "होली",
    "20270326": "गुड फ्राइडे",
    "20270407": "गुड़ी पड़वा",
    "20270408": "चेटीचंड",
    "20270414": "डॉ. आंबेडकर जयंती / बैसाखी",
    "20270415": "रामनवमी",
    "20270419": "महावीर जयंती",
    "20270517": "ईद-उल-जुहा",
    "20270520": "बुद्ध पूर्णिमा",
    "20270607": "महाराणा प्रताप जयंती",
    "20270616": "मोहर्रम",
    "20270815": "स्वतंत्रता दिवस",
    "20270817": "रक्षाबंधन",
    "20270825": "जन्माष्टमी",
    "20270904": "गणेश चतुर्थी",
    "20271002": "गांधी जयंती",
    "20271007": "दुर्गाष्टमी",
    "20271009": "दशहरा",
    "20271015": "महर्षि वाल्मीकि जयंती",
    "20271029": "दीपावली",
    "20271030": "गोवर्धन पूजा",
    "20271114": "गुरु नानक जयंती",
    "20271115": "जनजातीय गौरव दिवस",
    "20271225": "क्रिसमस",
}


def p4_att_holidays(dates, extra=None, removed=()):
    """Sunday + सरकारी + calendar से जोड़ी छुट्टियां. Return: {"YYYYMMDD": naam}."""
    _hol = {}
    for d in dates:
        _k = f"{d:%Y%m%d}"
        if d.weekday() == 6:
            _hol[_k] = "रविवार (SUNDAY)"
        if _k in P4_GOVT_HOLIDAYS and _k not in removed:
            _hol[_k] = P4_GOVT_HOLIDAYS[_k]
    _hol.update(extra or {})
    return _hol


def p4_att_months(dates):
    """Dates ko mahine ke hisab se alag karo: har mahine ka apna page / sheet."""
    _g = {}
    for d in dates:
        _g.setdefault((d.year, d.month), []).append(d)
    return list(_g.values())


def pformno_button(key):
    """🔢 'Form No. Column' toggle button (Photo Column button jaisa). Return: True = Form No. column chalu."""
    _k = "pformno_" + key
    _on = bool(st.session_state.get(_k, False))
    st.button("✅ Form No. Column चालू है (हटाने के लिए दबाएँ)" if _on else "🔢 Form No. Column जोड़ें (PDF / Print)",
              key=_k + "_btn", use_container_width=True, type="primary" if _on else "secondary",
              on_click=lambda: st.session_state.update({_k: not st.session_state.get(_k, False)}))
    return bool(st.session_state.get(_k, False))


def p4_att_month_line(month_dates, session):
    _d = month_dates[0]
    return (f"Year: {_d.year}     |     " + (f"Session: {session}     |     " if session else "")
            + f"Month: {P4_MONTHS[_d.month - 1]}")


def p4_att_excel_bytes(df_out, title, dates, session="", subtitle="", holidays=None):
    """S4.2 ki Excel: har mahine ki ek sheet, S4.1 jaisa header; date wale box me sirf P / A."""
    import base64 as _b64
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XLImage
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation
    _df = df_out.fillna("").astype(str).reset_index(drop=True)
    _thin = Side(style="thin", color="9AA5B5")
    _box = Border(left=_thin, right=_thin, top=_thin, bottom=_thin)
    _logos = p67_logos()
    wb = Workbook()
    wb.remove(wb.active)
    for _chunk in p4_att_months(dates):
        ws = wb.create_sheet(f"{P4_MONTHS[_chunk[0].month - 1]} {_chunk[0].year}")
        _cols = ["S.No."] + list(_df.columns) + [f"{d:%d}\n{d:%a}" for d in _chunk]
        _n_info = 1 + len(_df.columns)
        _last = get_column_letter(len(_cols))
        _hrows = [
            (P67_COLLEGE_HI, Font(bold=True, size=14, color="0F2A4A")),
            (P67_COLLEGE_EN, Font(bold=True, size=11, color="A97A25")),
            ]
        if subtitle:   # 🟢 Course | Duration ki line (bina label ke) — title se pehle
            _hrows.append((str(subtitle), Font(bold=True, size=11, color="0F2A4A")))
        _hrows.append((str(title), Font(size=10, color="555555")))
        _hrows += [
            (p4_att_month_line(_chunk, session), Font(bold=True, size=12, color="0F2A4A")),
            ("P = Present (उपस्थित)     A = Absent (अनुपस्थित)", Font(size=10, color="0F2A4A"))]
        for _r, (_txt, _font) in enumerate(_hrows, start=1):
            ws.merge_cells(f"A{_r}:{_last}{_r}")
            ws[f"A{_r}"] = _txt
            ws[f"A{_r}"].font = _font
            ws[f"A{_r}"].alignment = Alignment(horizontal="center", vertical="center")
            ws.row_dimensions[_r].height = 24
        ws.row_dimensions[1].height = 30
        _hdr = len(_hrows) + 2
        for i, c in enumerate(_cols, start=1):
            _c = ws.cell(row=_hdr, column=i, value=c)
            _c.font = Font(bold=True, color="FFFFFF")
            _c.fill = PatternFill("solid", fgColor="0F2A4A")
            _c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            _c.border = _box
        ws.row_dimensions[_hdr].height = 32
        for r, row in enumerate(_df.values.tolist(), start=1):
            for i, v in enumerate([r] + row + [""] * len(_chunk), start=1):
                _c = ws.cell(row=_hdr + r, column=i, value=v if v != "" else None)
                _c.border = _box
                _c.alignment = Alignment(horizontal="center" if i > _n_info else None, vertical="center", wrap_text=True)
            ws.row_dimensions[_hdr + r].height = 24
        if len(_df):
            _dv = DataValidation(type="list", formula1='"P,A"', allow_blank=True)
            _dv.error, _dv.showErrorMessage = "Sirf P ya A likhein.", True
            ws.add_data_validation(_dv)
            _dv.add(f"{get_column_letter(_n_info + 1)}{_hdr + 1}:{_last}{_hdr + len(_df)}")
        # 🔴 Holiday column: saari rows jodkar naam neeche se upar
        if len(_df):
            for _j, _d in enumerate(_chunk, start=_n_info + 1):
                _name = (holidays or {}).get(f"{_d:%Y%m%d}")
                if not _name:
                    continue
                ws.merge_cells(start_row=_hdr + 1, start_column=_j, end_row=_hdr + len(_df), end_column=_j)
                _c = ws.cell(row=_hdr + 1, column=_j)
                _c.value = _name
                _c.font = Font(bold=True, color="A32D2D")
                _c.fill = PatternFill("solid", fgColor="FDE8E8")
                _c.alignment = Alignment(horizontal="center", vertical="center", text_rotation=90)
        for i, c in enumerate(_cols, start=1):
            if i > _n_info:
                _w = 4.5
            else:
                _vals = [len(str(len(_df)))] if i == 1 else [len(v) for v in _df.iloc[:, i - 2]]
                _w = min(max([len(c)] + _vals) + 2, 32)
            ws.column_dimensions[get_column_letter(i)].width = _w
        ws.freeze_panes = f"{get_column_letter(_n_info + 1)}{_hdr + 1}"
        ws.page_setup.paperSize = 9
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.print_title_rows = f"{_hdr}:{_hdr}"
        ws.page_margins.left = ws.page_margins.right = 0.3
        for _uri, _anchor in zip(_logos, ("A1", f"{get_column_letter(max(len(_cols) - 1, 1))}1")):
            _m = re.match(r"data:image/[a-z+.-]+;base64,(.*)", _uri or "", re.S)
            if not _m:
                continue
            try:
                _img = XLImage(io.BytesIO(_b64.b64decode(_m.group(1))))
                _img.width, _img.height = 62, 62
                ws.add_image(_img, _anchor)
            except Exception:
                pass
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# 🔗 P4: Print / PDF me wahi order aur wahi rows, jo upar wali list me dikh rahi hain (header sort + search)
P4_SYNC_JS = """
<script>
(function(){
var KEY = "__KEY__", last = null;
var area = document.getElementById('area');
var orig = area.cloneNode(true);
var N = orig.querySelectorAll('tbody tr').length;
function state(){
  try {
    var f = window.parent.frames;
    for (var i = 0; i < f.length; i++) {
      try { var s = f[i].P4_VIEW; if (s && s.key === KEY) return s; } catch(e) {}
    }
  } catch(e) {}
  return null;
}
function copy(n){ return n.cloneNode(true); }
function list(view){                       // S4.1
  var body = area.querySelector('tbody');
  var rows = orig.querySelectorAll('tbody tr');
  body.innerHTML = '';
  view.forEach(function(i, n){ var tr = copy(rows[i]); tr.cells[0].textContent = n + 1; body.appendChild(tr); });
}
function register(view){                   // S4.2 : har mahine ke pages dobara bante hain
  var groups = {}, order = [];
  orig.querySelectorAll('.pg').forEach(function(pg){
    var m = pg.getAttribute('data-m');
    if (!groups[m]) { groups[m] = []; order.push(m); }
    groups[m].push(pg);
  });
  area.innerHTML = '';
  var rpp = N / order.length;
  order.forEach(function(m){
    var pages = groups[m], rows = [];
    pages.forEach(function(pg){ pg.querySelectorAll('tbody tr').forEach(function(tr){ rows.push(tr); }); });
    var dates = rows[0].querySelectorAll('td.dt');
    var size = pages[0].querySelectorAll('tbody tr').length;
    for (var s = 0; s < view.length; s += size) {
      var page = copy(pages[0]), body = page.querySelector('tbody');
      var part = view.slice(s, s + size);
      body.innerHTML = '';
      part.forEach(function(i, n){
        var tr = copy(rows[i]);
        tr.querySelectorAll('td.dt').forEach(function(td){ td.remove(); });
        tr.cells[0].textContent = s + n + 1;
        dates.forEach(function(td){
          var hol = td.classList.contains('hol');
          if (hol && n > 0) return;
          var c = copy(td); if (hol) c.rowSpan = part.length;
          tr.appendChild(c);
        });
        body.appendChild(tr);
      });
      area.appendChild(page);
    }
  });
  var all = area.querySelectorAll('.pg');
  all.forEach(function(pg, i){ pg.querySelector('.d').lastElementChild.textContent = 'Page ' + (i + 1) + ' / ' + all.length; });
}
function sync(){
  var s = state();
  var total = orig.querySelector('.pg') ? null : N;
  if (!s) return;
  if (total === null) {
    var ms = {}; orig.querySelectorAll('.pg').forEach(function(p){ ms[p.getAttribute('data-m')] = 1; });
    total = N / Object.keys(ms).length;
  }
  if (s.n !== total) return;
  var sig = s.view.join(',');
  if (sig === last) return;
  last = sig;
  if (orig.querySelector('.pg')) { register(s.view); if (window.drawHol) drawHol(); }
  else list(s.view);
  if (window.pfit) pfit();
}
sync();
setInterval(sync, 700);
document.getElementById('pdfBtn').addEventListener('click', sync, true);
document.getElementById('prBtn').addEventListener('click', sync, true);
window.addEventListener('beforeprint', sync);
})();
</script>
"""

def p4_att_print_html(df_out, title, dates, fname, session="", subtitle="", photo=False, autofit=False, form_no=True, holidays=None, sync_key=""):
    """S4.2 ka PDF / Print (A4 Landscape). Har page alag banta hai, isliye badi list bhi sahi aati hai."""
    import html as _h
    _df = df_out.fillna("").astype(str).reset_index(drop=True)
    _rows = _df.values.tolist()
    _lg_l, _lg_r = p67_logos()
    _chunks = p4_att_months(dates)
    _rpp = P4_ROWS_PER_PAGE_PHOTO if photo else P4_ROWS_PER_PAGE
    _starts = list(range(0, len(_rows), _rpp))
    _total = len(_chunks) * len(_starts)
    _ph_map = pphoto_map() if photo else {}
    _fns = _df["Form No."].tolist() if "Form No." in _df.columns else [""] * len(_rows)
    if not form_no:          # Form No. column band ho to chhupao (photo phir bhi Form No. se hi milti hai)
        _df = _df.drop(columns=["Form No."], errors="ignore")
        _rows = _df.values.tolist()
    _colgrp, _tbl_attr = "", ""
    if autofit:
        _wd = pfit_widths(list(_df.columns), _rows, 1050 - 12 - 28 - (34 if photo else 0) - 20 * 31, mx=260)
        _colgrp_head = "<colgroup><col style='width:28px'>" + ("<col style='width:34px'>" if photo else "") + "".join(f"<col style='width:{w:.1f}px'>" for w in _wd)
        _tbl_attr = ' style="table-layout:fixed;word-wrap:break-word;overflow-wrap:anywhere"'
    _info_head = "<th class='sn'>S.No.</th>" + ("<th class='ph'>फोटो</th>" if photo else "") + "".join(f"<th>{_h.escape(str(c))}</th>" for c in _df.columns)
    _pages = []
    for _chunk in _chunks:
        _date_head = "".join(f"<th class='dt'>{d:%d}<br><small>{d:%a}</small></th>" for d in _chunk)
        for _s in _starts:
            _page_rows = _rows[_s:_s + _rpp]
            def _date_cells(i):
                _out = ""
                for d in _chunk:
                    _name = (holidays or {}).get(f"{d:%Y%m%d}")
                    if not _name:
                        _out += "<td class='dt'></td>"
                    elif i == 0:
                        _out += f"<td class='dt hol' rowspan='{len(_page_rows)}' data-t='{_h.escape(_name, quote=True)}'></td>"
                return _out
            _body = "".join(
                f"<tr><td class='sn'>{_s + i + 1}</td>"
                + (f"<td class='ph'>{pphoto_cell(_ph_map.get(str(_fns[_s + i]).strip(), ''), 30, 39)}</td>" if photo else "")
                + "".join(f"<td>{_h.escape(v)}</td>" for v in row)
                + _date_cells(i) + "</tr>"
                for i, row in enumerate(_page_rows))
            _pages.append(
                f'<div class="pg" data-m="{_chunk[0]:%Y%m}"><div class="hd">'
                + ('<img class="logo l">' if _lg_l else '<div class="logo none"></div>')
                + f'<div class="ttl"><div class="hi">{P67_COLLEGE_HI}</div><div class="en">{P67_COLLEGE_EN}</div>'
                + (f'<div class="sub">{_h.escape(subtitle)}</div>' if subtitle else "")
                + f'<div class="sub">{_h.escape(title)}</div></div>'
                + ('<img class="logo r">' if _lg_r else '<div class="logo none"></div>') + '</div>'
                + f'<div class="mon">{_h.escape(p4_att_month_line(_chunk, session))}</div>'
                + f'<div class="d"><span>Date: {_chunk[0]:%d/%m/%Y} से {_chunk[-1]:%d/%m/%Y} तक</span>'
                + '<span><b>P</b> = Present &nbsp; <b>A</b> = Absent</span>'
                + f'<span>Page {len(_pages) + 1} / {_total}</span></div>'
                + f'<table{_tbl_attr}>' + ((_colgrp_head + "<col style='width:20px'>" * len(_chunk) + "</colgroup>") if autofit else "")
                + f'<thead><tr>{_info_head}{_date_head}</tr></thead><tbody>{_body}</tbody></table></div>')
    _html = """
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap" rel="stylesheet">
<style>
 body{margin:0;font-family:"Segoe UI","Noto Sans Devanagari",Arial,sans-serif;background:transparent;}
 .bar{display:flex;gap:16px;}
 .bar button{flex:1;height:46px;border:0;border-radius:10px;color:#fff;font-size:15px;font-weight:700;cursor:pointer;box-shadow:0 3px 8px rgba(0,0,0,.22);font-family:inherit;}
 .bar button:disabled{opacity:.65;cursor:wait;}
 #pdfBtn{background:linear-gradient(135deg,#E04B4B,#B02A2A);}
 #prBtn{background:linear-gradient(135deg,#2F6FDB,#1B4A9C);}
 #area{position:absolute;left:-12000px;top:0;width:1050px;color:#000;}
 .pg{width:1050px;background:#fff;padding:2px;box-sizing:border-box;}
 .hd{display:flex;align-items:center;gap:14px;padding:2px 4px 6px 4px;}
 .logo{width:62px;height:62px;object-fit:contain;flex-shrink:0;border-radius:10px;border:1.5px solid #C9973F;background:#fff;}
 .logo.none{border:none;}
 .ttl{flex:1;text-align:center;}
 .hi{font-size:17px;font-weight:700;color:#0F2A4A;line-height:1.25;}
 .en{font-size:12.5px;font-weight:700;color:#A97A25;}
 .sub{font-size:13px;font-weight:700;color:#0F2A4A;margin-top:3px;}
 .d{display:flex;justify-content:space-between;font-size:12px;color:#333;margin:0 2px 6px 2px;}
 .mon{text-align:center;font-size:14px;font-weight:700;color:#0F2A4A;white-space:pre;margin:0 0 5px 0;}
 table{width:100%;border-collapse:collapse;font-size:10.5px;}
 th{background:#0F2A4A;color:#fff;padding:5px 4px;border:1px solid #0F2A4A;text-align:left;}
 td{height:27px;padding:1px 4px;border:1px solid #6f7b8c;line-height:1.15;}
 tr:nth-child(even) td{background:#F3F6FA;}
 .sn{width:28px;text-align:center;}
 th.ph,td.ph{width:34px;min-width:34px;padding:1px 2px;text-align:center;}
 th.dt,td.dt{width:20px;min-width:20px;padding:2px 0;text-align:center;}
 th.dt{border-color:#fff;font-size:10.5px;} th small{font-weight:400;font-size:8px;}
 td.dt.hol{background:#FDE8E8;padding:0;vertical-align:middle;}
 td.hol img{display:block;margin:auto;width:16px;}
 @media print{
  .bar{display:none;} #area{position:static;} .pg{break-after:page;} .pg:last-child{break-after:auto;}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact;}
  @page{size:A4 landscape;margin:8mm;}
 }
</style>
<div class="bar">
  <button id="pdfBtn" onclick="mkpdf()">📄 PDF डाउनलोड</button>
  <button id="prBtn" onclick="window.print()">🖨️ Print</button>
</div>
<div id="area">__PAGES__</div>
<script>
var LG={l:"__LGL__",r:"__LGR__"};
['l','r'].forEach(function(k){document.querySelectorAll('img.logo.'+k).forEach(function(i){i.src=LG[k];});});
</script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>
<script>
function drawHol(){
  document.querySelectorAll('#area td.hol').forEach(function(td){
    td.innerHTML='';
    var h=Math.max(td.clientHeight-6,20), w=16, k=4;
    var c=document.createElement('canvas'); c.width=w*k; c.height=h*k;
    var x=c.getContext('2d'); x.scale(k,k); x.translate(w/2,h/2); x.rotate(-Math.PI/2);
    x.font='700 11px "Noto Sans Devanagari",Arial'; x.fillStyle='#A32D2D';
    x.textAlign='center'; x.textBaseline='middle';
    x.fillText(td.getAttribute('data-t'),0,0,h);
    var im=new Image(); im.style.height=h+'px'; im.src=c.toDataURL(); td.appendChild(im);
  });
}
drawHol();
if(document.fonts){ document.fonts.load('700 11px "Noto Sans Devanagari"','रवि').then(drawHol); }
async function mkpdf(){
  var b=document.getElementById('pdfBtn');
  if(!window.html2canvas||!window.jspdf){alert('PDF library load nahi hui (internet check karein). Tab tak Print -> Save as PDF use karein.');return;}
  b.disabled=true;
  try{
    try{ await document.fonts.load('400 14px "Noto Sans Devanagari"','अआइईक'); await document.fonts.ready; }catch(e){}
    drawHol();
    var pages=document.querySelectorAll('#area .pg');
    var pdf=new window.jspdf.jsPDF({unit:'mm',format:'a4',orientation:'landscape'});
    for(var i=0;i<pages.length;i++){
      b.textContent='⏳ Page '+(i+1)+' / '+pages.length;
      var cv=await html2canvas(pages[i],{scale:2,scrollX:0,scrollY:0,windowWidth:1050,backgroundColor:'#ffffff'});
      var W=281, H=cv.height*W/cv.width;
      if(H>194){ W=W*194/H; H=194; }
      if(i){ pdf.addPage('a4','landscape'); }
      pdf.addImage(cv.toDataURL('image/jpeg',0.95),'JPEG',(297-W)/2,8,W,H);
    }
    pdf.save('__FNAME__.pdf');
  }catch(e){ alert('PDF nahi ban payi. Print -> Save as PDF use karein.'); }
  b.disabled=false; b.textContent='📄 PDF डाउनलोड';
}
</script>
"""
    return (_html.replace("__LGL__", _lg_l or "").replace("__LGR__", _lg_r or "")
                 .replace("__FNAME__", fname).replace("__PAGES__", "".join(_pages))
            ) + (P4_SYNC_JS.replace("__KEY__", sync_key) if sync_key else "")


# ==========================================================
# 📋 P4 Attendance List  |  📝 P5 Paper Design
# P5: objective questions (A/B/C/D) -> har student ke liye alag question order (seed + Form No. se fixed),
#     A4, sirf 1 column me print. Questions p5_questions.json me save rehte hain.
# ==========================================================
P5_QUESTIONS_FILE = "p5_questions.json"
P5_OPT_LETTERS = ["A", "B", "C", "D", "E"]
_P5_HI = {"क": "A", "ख": "B", "ग": "C", "घ": "D"}
_P5_OPT_SPLIT = re.compile(r"(?:(?<=\s)|^)[\(\[]?([A-Ea-eकखगघ])[\)\]\.:][ \t]*")      # A) (A) A. a) क) (क) A:
_P5_OPT_SPLIT_NUM = re.compile(r"(?:(?<=\s)|^)[\(\[]?([1-5])[\)\]\.:][ \t]*")           # 1) (1) 1. 1:
def _p5_letter(x):
    x = str(x).strip()
    _m = re.match(r"^(?:(?:ans(?:wer)?|उत्तर|सही\s*उत्तर)(?:\s*[/|]\s*(?:ans(?:wer)?|उत्तर))?\s*[:\-=\.]?\s*)?\(?([A-Ea-eकखगघ1-4])\)?\.?$", x, re.I)
    if _m:
        x = _m.group(1)
    if x in _P5_HI:
        return _P5_HI[x]
    if x in ("1", "2", "3", "4", "5"):
        return P5_OPT_LETTERS[int(x) - 1]
    return x.upper()


def p5_questions_load():
    try:
        with open(P5_QUESTIONS_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except Exception:
        return []


def p5_questions_save(qs):
    with open(P5_QUESTIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(qs, f, ensure_ascii=False, indent=1)


def _p5_split_with(rx, text):
    exp, parts = 0, []
    for m in rx.finditer(text):
        if exp < len(P5_OPT_LETTERS) and _p5_letter(m.group(1)) == P5_OPT_LETTERS[exp]:
            parts.append(m)
            exp += 1
    if len(parts) < 2:
        return text.strip(), []
    q = text[:parts[0].start()].strip()
    opts = []
    for i, m in enumerate(parts):
        end = parts[i + 1].start() if i + 1 < len(parts) else len(text)
        opts.append(text[m.end():end].strip())
    return q, opts


def _p5_split_options(text):
    """'question A) x B) y C) z D) w' -> (question, [x, y, z, w]). Options A/B/C/D, (A), A., क/ख/ग/घ, ya 1/2/3/4 (1), 1. — sab chalte hain.
    Pehle letter-wale options dekhta hai, na mile to number-wale (1,2,3,4)."""
    q, opts = _p5_split_with(_P5_OPT_SPLIT, text)
    if len(opts) < 2:
        q2, opts2 = _p5_split_with(_P5_OPT_SPLIT_NUM, text)
        if len(opts2) >= 2:
            return q2, opts2
    return q, opts


_P5_NUM_RE = re.compile(r"^\s*(?:Q\.?\s*)?\d{1,3}\s*[\.\)\-:]\s+", re.I)
_P5_ANS_RE = re.compile(r"^\s*(?:ans(?:wer)?|उत्तर|सही\s*उत्तर)(?:\s*[/|]\s*(?:ans(?:wer)?|उत्तर))?\s*(?:[:\-=\.]\s*\(?([A-Ea-eकखगघ1-4])|\(([A-Ea-eकखगघ1-4])\))(?![A-Za-z0-9\u0900-\u097F]).*$", re.I)


_P5_PAGE_RE = re.compile(r"^\s*[-–—\[\(]*\s*(?:page|pg|p|पृष्ठ|पेज)\s*(?:no\.?|number|सं\.?|संख्या|नं\.?)?\s*[:\-\.]?\s*\d+(?:\s*(?:of|/)\s*\d+)?\s*[-–—\]\)]*\s*$|^\s*[-–—]\s*\d+\s*[-–—]\s*$", re.I)


def p5_parse_text(txt):
    """Paste kiya text -> [{'q','opts','ans'}]. Format: '1. Question' + neeche options (A) B) C) D) ya 1) 2) 3) 4) — alag line ya ek hi line me),
    optional 'Ans: B' / 'उत्तर/Answer: B'. Numbering na ho to blank line se alag questions maane jaate hain."""
    lines = [l for l in str(txt or "").replace("\r", "").split("\n") if not _P5_PAGE_RE.match(l)]
    has_num = sum(1 for l in lines if _P5_NUM_RE.match(l)) >= 2
    blocks, cur = [], []
    qn, k = 0, 0
    for l in lines:
        if has_num:
            m = _P5_NUM_RE.match(l)
            if m:
                n = int(re.search(r"\d+", m.group(0)).group(0))
                if not cur:
                    is_q = True
                else:
                    has_let = len(_p5_split_with(_P5_OPT_SPLIT, "\n".join(cur))[1]) >= 2
                    opt_c = (not has_let) and n == k + 1 and k < 4 and (n != qn + 1 or k >= 1)
                    is_q = not opt_c
                if is_q:
                    if cur:
                        blocks.append(cur)
                    cur, qn, k = [l], n, 0
                else:
                    cur.append(l)
                    k += 1
            elif l.strip() and cur:
                cur.append(l)
        else:
            if l.strip():
                cur.append(l)
            elif cur:
                blocks.append(cur)
                cur = []
    if cur:
        blocks.append(cur)
    out = []
    for b in blocks:
        ans, body = "", []
        for l in b:
            m = _P5_ANS_RE.match(l)
            if m:
                ans = _p5_letter(m.group(1) or m.group(2))
            else:
                body.append(l.strip())
        text = "\n".join(body)
        if has_num:
            text = _P5_NUM_RE.sub("", text, count=1)
        q, opts = _p5_split_options(text)
        if q:
            out.append({"q": q, "opts": opts, "ans": ans if ans in P5_OPT_LETTERS[:max(len(opts), 1)] else ""})
    return out


def p5_qs_df(qs):
    """Questions list -> table (display ke liye)."""
    return pd.DataFrame([{"No.": i + 1, "Question": str(q["q"]).replace("\n", " / "),
                          **{P5_OPT_LETTERS[k]: str(o).replace("\n", " / ") for k, o in enumerate(q["opts"])},
                          "Ans": q.get("ans", "")} for i, q in enumerate(qs)])


def p5_parse_table(df):
    """Excel/CSV (header=None se padhi hui) -> questions.
    Header ho ya na ho dono chalega. Bina header: column 1 = Question, column 2-5 = Options, column 6 = Answer.
    Header ho to: Question/प्रश्न, A B C D (ya Option 1..4), Answer/उत्तर columns naam se pehchaane jaate hain."""
    df = df.copy().fillna("").astype(str)
    df = df.loc[~(df.apply(lambda r: all(not str(x).strip() or str(x).strip().lower() == "nan" for x in r), axis=1))].reset_index(drop=True)
    if df.empty:
        return []
    # --- pehli row header hai ya data? ---
    _HDR_RX = re.compile(r"^(s\.?\s?no\.?|sr\.?\s?no\.?|क्र\.?\s?सं\.?|questions?|प्रश्न|option\s*[a-e1-5]?|opt\s*[a-e1-5]|विकल्प\s*[a-e1-5कखगघ]?|answer|ans|उत्तर|सही\s*उत्तर|correct(\s*answer)?|उत्तर\s*[/|]\s*answer|answer\s*[/|]\s*उत्तर)$", re.I)
    def _hdr_cell(c):
        c = str(c).strip()
        if not c or len(c) > 25:
            return False
        return bool(_HDR_RX.match(c)) or bool(re.match(r"^(?:[A-E]|\([A-Ea-e1-5]\)|[कखगघ])$", c))
    first = [str(x).strip() for x in df.iloc[0].tolist()]
    has_hdr = sum(_hdr_cell(c) for c in first) >= 2
    if has_hdr:
        cols, body = first, df.iloc[1:].reset_index(drop=True)
    else:
        cols, body = list(range(df.shape[1])), df
    body.columns = list(range(body.shape[1]))
    cols = list(cols)
    def norm(c):
        return re.sub(r"[\s_\(\)\.]|option|opt|विकल्प", "", str(c).strip().lower())
    qi = ai = None
    oi = {}
    if has_hdr:
        for j, c in enumerate(cols):
            cl = str(c).lower()
            if qi is None and ("question" in cl or "प्रश्न" in str(c)):
                qi = j
            elif ai is None and ("ans" in cl or "उत्तर" in str(c) or "correct" in cl):
                ai = j
        for j, c in enumerate(cols):
            if j in (qi, ai):
                continue
            n = norm(c)
            n = _P5_HI.get(n, n.upper())
            n = {"1": "A", "2": "B", "3": "C", "4": "D", "5": "E"}.get(n, n)
            if n in P5_OPT_LETTERS and n not in oi:
                oi[n] = j
    if len(oi) < 2:
        # positional: serial-number column ho to chhod do
        start = 0
        if body.shape[1] >= 3 and all(re.match(r"^\s*\d+\s*[\.\)]?\s*$", str(v)) for v in body[0].tolist()):
            start = 1
        qi = start
        n_after = body.shape[1] - (start + 1)
        if n_after >= 5:
            opt_cols, ai = list(range(start + 1, start + 5)), start + 5
        elif n_after == 4:
            opt_cols, ai = list(range(start + 1, start + 5)), None
        else:
            opt_cols, ai = list(range(start + 1, body.shape[1])), None
        oi = {P5_OPT_LETTERS[k]: j for k, j in enumerate(opt_cols) if k < len(P5_OPT_LETTERS)}
    if qi is None:
        qi = next((j for j in range(body.shape[1]) if j not in oi.values() and j != ai), 0)
    out = []
    for _, r in body.iterrows():
        q = str(r.get(qi, "")).strip()
        if not q or q.lower() == "nan":
            continue
        opts = [str(r.get(oi[L], "")).strip() for L in P5_OPT_LETTERS if L in oi]
        opts = [o for o in opts if o and o.lower() != "nan"]
        a = ""
        if ai is not None:
            raw = str(r.get(ai, "")).strip()
            if raw and raw.lower() != "nan":
                a = _p5_letter(raw)
                if a not in P5_OPT_LETTERS[:len(opts)]:
                    # answer me option ka poora text likha ho to usse match karo
                    a = next((P5_OPT_LETTERS[k] for k, o in enumerate(opts) if o.strip() == raw), "")
        out.append({"q": q, "opts": opts, "ans": a if a in P5_OPT_LETTERS[:max(len(opts), 1)] else ""})
    return out


P5_SETS = ["A", "B", "C", "D", "E", "F", "G", "H"]   # sirf 8 sets: Set A se Set H


def p5_student_paper(qs, set_letter, seed, shuffle_opts=False):
    """Ek Set ka paper: (items, key, set_code). Order (seed + Set letter) se fixed — dobara print karne par wahi order aata hai."""
    import random, zlib
    rnd = random.Random(f"{seed}|{set_letter}")
    order = list(range(len(qs)))
    rnd.shuffle(order)
    items, key = [], []
    for n, qi in enumerate(order, 1):
        q = qs[qi]
        opts = list(q.get("opts", []))
        idx = list(range(len(opts)))
        if shuffle_opts and len(opts) > 1:
            rnd.shuffle(idx)
        new_opts = [opts[i] for i in idx]
        a = q.get("ans", "")
        new_a = P5_OPT_LETTERS[idx.index(P5_OPT_LETTERS.index(a))] if a in P5_OPT_LETTERS[:len(opts)] else ""
        items.append((n, q["q"], new_opts))
        key.append(new_a)
    code = str(set_letter)
    return items, key, code


_P5_PAPER_HTML = """
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
 @page{size:A4 __PSIZE__;margin:7mm;}
 *{-webkit-print-color-adjust:exact;print-color-adjust:exact;}
 body{margin:0;font-family:"Noto Sans Devanagari","Segoe UI",Arial,sans-serif;background:#dde3ec;color:#000;}
 .bar{position:sticky;top:0;z-index:5;background:linear-gradient(135deg,#0F2A4A,#1D4A7A);padding:8px 12px;display:flex;gap:14px;align-items:center;border-bottom:3px solid #C9973F;}
 .bar button{height:40px;padding:0 24px;border:0;border-radius:10px;color:#0F2A4A;font-size:15px;font-weight:700;cursor:pointer;background:linear-gradient(135deg,#F3D9A0,#C9973F);font-family:inherit;box-shadow:0 2px 6px rgba(0,0,0,.3);}
 .bar button:hover{filter:brightness(1.07);}
 .bar span{font-size:12.5px;color:#D5E0EE;line-height:1.35;}
 .src{display:none;}
 .np{display:none;} .showall .np{display:block;}
 .page{position:relative;width:__PW__;height:__PH__;margin:10px auto;background:#fff;color:#000;box-sizing:border-box;overflow:hidden;box-shadow:0 3px 14px rgba(15,42,74,.35);page-break-after:always;break-after:page;}
 .page .body{height:calc(100% - 10mm);overflow:hidden;}
 .page .pn{position:absolute;left:4mm;right:4mm;bottom:1.5mm;display:flex;justify-content:space-between;font-size:8.5pt;font-weight:600;color:#222;border-top:.25mm solid #888;padding-top:.8mm;}
 .rh{display:flex;justify-content:space-between;align-items:center;height:5mm;box-sizing:border-box;padding:0 .5mm .6mm;margin-bottom:1.5mm;border-bottom:.35mm solid #000;font-size:9pt;font-weight:700;}
 .rh .rs{border:.35mm solid #000;border-radius:1mm;padding:0 2.2mm;font-size:9pt;}
 .page:not(.p1pg) .qs{height:calc(100% - 6.5mm);}
 .p1{display:block;height:100%;}
 .p1 .top{width:100%;}
 /* ---------- Header ---------- */
 .cn{text-align:center;font-weight:700;font-size:12.5pt;line-height:1.3;letter-spacing:.3px;margin:0 0 2.2mm 0;padding:0 0 1.6mm 0;border-bottom:1.1mm double #000;}
 .cn .cs{display:inline-block;margin-top:1.4mm;padding:.5mm 5mm;border:.35mm solid #000;border-radius:5mm;font-size:9.5pt;letter-spacing:1.2px;font-weight:700;background:#f1f1f1;}
 .frm{break-inside:avoid;border:.45mm solid #000;border-radius:1.6mm;padding:0 2.8mm 1.6mm 2.8mm;margin:0 0 2mm 0;font-size:9.5pt;line-height:1.25;overflow:hidden;}
 .frm .fs{text-align:center;font-weight:700;font-size:9pt;letter-spacing:.8px;background:#e6e6e6;border-bottom:.35mm solid #000;margin:0 -2.8mm 1.4mm -2.8mm;padding:1.1mm 0;}
 .frm .fl{display:flex;align-items:flex-end;margin:2mm 0 0 0;}
 .frm .fl>div{display:flex;align-items:flex-end;flex:1;}
 .frm .fl>div+div{margin-left:4.5mm;}
 .frm .lb{white-space:nowrap;margin-right:1.5mm;font-weight:600;font-size:9pt;}
 .frm .vl{flex:1;border-bottom:.3mm dotted #000;min-height:5.2mm;font-weight:700;padding-left:1mm;overflow:hidden;}
 .frm .vl.st{flex:0 0 11mm;text-align:center;border:.5mm solid #000;border-radius:1.2mm;min-height:7mm;line-height:7mm;font-size:14pt;padding:0;background:#f1f1f1;}
 .sg2{display:flex;justify-content:flex-end;margin-top:1mm;}
 .sg2>div{width:44%;text-align:center;font-size:8.5pt;line-height:1.2;}
 .sg2 .ln{display:block;height:8mm;border-bottom:.3mm solid #000;margin-bottom:.8mm;}
 .mk{border:.45mm solid #000;border-radius:1.6mm;margin:0 0 2mm 0;font-size:9pt;overflow:hidden;}
 .mk .mt{background:#e6e6e6;border-bottom:.35mm solid #000;text-align:center;font-weight:700;padding:1.1mm 0;font-size:9pt;letter-spacing:.8px;}
 .mk table{width:100%;border-collapse:collapse;}
 .mk td{font-size:8.8pt;width:50%;padding:1mm 2mm;vertical-align:top;line-height:1.25;} .mk td+td{border-left:.3mm solid #000;}
 .mk .bx{height:11mm;}
 .sg{display:flex;gap:6mm;margin:0 0 1mm 0;}
 .bt .sg{gap:6mm;margin:0 0 1.5mm 0;} .bt .sg .ln{height:9mm;}
 .sg>div{flex:1;text-align:center;font-size:8.5pt;line-height:1.25;}
 .sg .ln{display:block;height:15mm;border-bottom:.3mm solid #000;margin-bottom:1mm;}
 .ins{border:.3mm solid #000;border-left-width:1.2mm;border-radius:1.2mm;padding:1.4mm 2.8mm;margin:0 0 2.2mm 0;font-size:9pt;line-height:1.35;background:#fafafa;}
 .ins .it{font-weight:700;font-size:9pt;margin-bottom:.6mm;letter-spacing:.6px;}
 .ph{margin:0 0 2.2mm 0;}
 .ph .tm{display:flex;justify-content:space-between;align-items:center;border:.4mm solid #000;border-radius:1.4mm;background:#f1f1f1;padding:1.2mm 3.5mm;font-size:10.5pt;font-weight:700;margin:0 0 1.4mm 0;}
 .ph .qt{text-align:center;font-size:11pt;font-weight:700;letter-spacing:.8px;text-transform:uppercase;margin:1.2mm 0;}
 .ph .nt{display:flex;justify-content:space-between;font-size:10pt;font-weight:600;margin:.6mm 0 0 0;padding:0 1mm 1.2mm;border-bottom:.3mm solid #000;}
 .p1 .ph{margin-bottom:1.5mm;} .p1 .cn{font-size:12pt;margin:0 0 1.8mm 0;}
 /* ---------- Landscape: page-1 header 2 column ---------- */
 .pl .p1 .top{display:grid;grid-template-columns:1.15fr 1fr;grid-template-areas:"cn cn" "frm bt" "ph ins";column-gap:4mm;align-items:start;}
 .pl .top .cn{grid-area:cn;} .pl .top .frm{grid-area:frm;} .pl .top .bt{grid-area:bt;} .pl .top .ph{grid-area:ph;} .pl .top .ins{grid-area:ins;}
 .pl .top .ins{margin-top:0;}
 /* ---------- Questions ---------- */
 .qs{column-count:2;column-gap:7mm;column-rule:.3mm solid #8a8a8a;line-height:1.38;height:100%;column-fill:auto;box-sizing:border-box;width:100%;overflow:hidden;}
 .pl .qs{column-count:3;column-gap:6mm;}
 .q{break-inside:avoid;display:flex;gap:1.6mm;margin:0 0 2.8mm 0;}
 .qn{flex:0 0 6.4mm;font-weight:700;text-align:left;}
 .qb{flex:1;min-width:0;}
 .ql{font-weight:600;}
 .ql.l2{font-weight:500;color:#222;margin-top:.3mm;}
 .o{display:grid;gap:1mm 3.2mm;margin-top:1.3mm;}
 .o.o1{grid-template-columns:1fr;} .o.o2{grid-template-columns:1fr 1fr;} .o.o3{grid-template-columns:1fr 1fr 1fr;} .o.o4{grid-template-columns:1fr 1fr 1fr 1fr;}
 .op{display:flex;align-items:flex-start;gap:1.4mm;min-width:0;}
 .ol{flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;width:4.3mm;height:4.3mm;box-sizing:border-box;border:.3mm solid #000;border-radius:50%;font-style:normal;font-weight:700;font-size:.78em;line-height:1;margin-top:.5mm;}
 .ot{font-weight:400;min-width:0;overflow-wrap:anywhere;}
 /* ---------- Compact (page limit) ---------- */
 .cp .qs{column-count:3;column-gap:4mm;column-rule:.25mm solid #bbb;line-height:1.14;}
 .cp .q{margin:0 0 1mm 0;gap:1mm;} .cp .qn{flex-basis:5mm;} .cp .o{margin-top:.3mm;gap:.4mm 2mm;}
 .cp .ol{width:3.4mm;height:3.4mm;margin-top:.3mm;}
 .cp .frm .fl{margin-top:1.2mm;} .cp .frm .vl{min-height:4.2mm;}
 .pt.cp .qs{column-count:3;}
 .page.c1 .qs{column-count:1 !important;column-gap:0 !important;column-rule:none !important;}
 .page.over{outline:3px solid #d33;outline-offset:-3px;}
 @media print{ body{background:#fff;} .bar{display:none;} .page{margin:0;box-shadow:none;} }
</style>
<div class="bar"><button onclick="doPrint()">🖨️ Print (सभी __N__ papers)</button><span>Preview में पहले __PREV__ papers दिखते हैं; Print में सब आते हैं। सारे questions अपने आप pages में बँटते हैं (Page No. नीचे आता है)।<br>Print dialog में Paper A4, Scale 100% रखें (Orientation अपने आप सही आएगा)।</span></div>
<div id="wrap">__PAPERS__</div>
<script>
function esc(s){ return String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function fits(pg){ var q=pg.querySelector('.qs'); return q.scrollWidth<=q.clientWidth+2; }
function build(stu,fs){
  var src=stu.querySelector('.src'), out=stu.querySelector('.pages');
  out.innerHTML='';
  var onec=stu.getAttribute('data-onecol')==='1';
  var cp=stu.getAttribute('data-compact')==='1', port=stu.getAttribute('data-orient')==='portrait';
  var setc=stu.getAttribute('data-set')||'', subj=stu.getAttribute('data-subj')||'';
  var left=[].map.call(src.querySelectorAll('.cn,.frm,.bt,.ins,.ph'),function(n){return n.outerHTML;}).join('');
  var qs=[].slice.call(src.querySelectorAll('.q')), pages=[];
  function mk(first){
    var pg=document.createElement('div'); pg.className='page'+(first?' p1pg':'')+(cp?' cp':'')+(onec?' c1':'')+(port?' pt':' pl');
    var st=' style="font-size:'+fs+'pt"';
    var rh='<div class="rh"><span>'+esc(subj)+'</span><span class="rs">SET '+esc(setc)+'</span></div>';
    pg.innerHTML=first
      ? '<div class="body"><div class="p1"><div class="top">'+left+'</div><div class="qs"'+st+'></div></div></div><div class="pn"></div>'
      : '<div class="body">'+rh+'<div class="qs"'+st+'></div></div><div class="pn"></div>';
    out.appendChild(pg); pages.push(pg);
    if(first){ var tp=pg.querySelector('.top'), bd=pg.querySelector('.body'), qb=pg.querySelector('.qs');
      qb.style.height=Math.max(60, bd.clientHeight-tp.offsetHeight-2)+'px'; }
    return pg;
  }
  var pg=mk(true);
  qs.forEach(function(q){
    var c=q.cloneNode(true);
    var box=pg.querySelector('.qs');
    box.appendChild(c);
    if(!fits(pg) && box.children.length>1){
      box.removeChild(c); pg=mk(false); pg.querySelector('.qs').appendChild(c);
    }
  });
  pages.forEach(function(p,i){ p.querySelector('.pn').innerHTML='<span>Set '+esc(setc)+'</span><span>Page '+(i+1)+' of '+pages.length+'</span><span>'+esc(subj)+'</span>'; });
  return pages.length;
}
var FSH=null, FSMIN=4.5;
function layout(stu){
  var fs0=parseFloat(stu.getAttribute('data-fs'))||9, mp=parseInt(stu.getAttribute('data-maxpages'))||0;
  if(!mp){ build(stu,fs0); return; }
  var fs;
  if(FSH===null){
    if(build(stu,fs0)<=mp){ fs=fs0; }
    else{
      var lo=FSMIN, hi=fs0;
      for(var i=0;i<8;i++){ var mid=(lo+hi)/2; if(build(stu,mid)<=mp){lo=mid;}else{hi=mid;} }
      fs=Math.floor(lo*10)/10;
    }
    FSH=fs;
  }else{ fs=Math.min(fs0,FSH); }
  var n=build(stu,fs);
  while(n>mp && fs>FSMIN){ fs=Math.round((fs-0.2)*10)/10; n=build(stu,fs); if(fs<FSH){FSH=fs;} }
  if(n>mp){ stu.querySelectorAll('.page').forEach(function(p,i){ if(i>=mp){p.classList.add('over');} }); }
  stu.setAttribute('data-usedfs',fs);
}
function buildAll(){
  document.querySelectorAll('.stu').forEach(function(s){
    if(s.offsetParent!==null){ layout(s); }
  });
}
function doPrint(){ document.body.classList.add('showall'); buildAll(); setTimeout(function(){window.print();},300); }
window.onafterprint=function(){document.body.classList.remove('showall');};
window.onload=buildAll; if(document.fonts&&document.fonts.ready){document.fonts.ready.then(buildAll);}
</script>
"""


def _p5_opts_cls(opts):
    """Options ki lambai ke hisab se layout: chhote options ek line me (4 / 3), medium 2 column, lambe ek-ek line me."""
    n = len(opts)
    L = 0
    for o in opts:
        L = max(L, len(" ".join(x.strip() for x in str(o).split("\n") if x.strip())))
    if n == 4 and L <= 6:
        return "o4"
    if n == 3 and L <= 9:
        return "o3"
    if n <= 4 and L <= 30:
        return "o2"
    return "o1"


def p5_build_html(qs, students, seed, shuffle_opts, exam, subject, date_txt, time_txt, max_marks, font_pt, preview_n=3, meta=None, max_pages=0, one_col=True):
    """students: DataFrame (Form No., Student Name, Father Name). Return (html, key_df).
    Paper multi-page banta hai (100+ questions bhi poore aate hain) aur har page ke neeche Set / Page No. aata hai."""
    import html as _h
    meta = meta or {}
    E = lambda x: _h.escape(str(x or ""))
    papers, key_rows = [], []
    _set_cache = {}
    _is_port = str(meta.get("orient", "")).lower().startswith("p")
    for i, (_, r) in enumerate(students.iterrows()):
        fn, nm, fa = str(r["Form No."]), str(r["Student Name"]), str(r["Father Name"])
        _sl = P5_SETS[i % len(P5_SETS)]
        if _sl not in _set_cache:
            _set_cache[_sl] = p5_student_paper(qs, _sl, seed, shuffle_opts)
        items, key, code = _set_cache[_sl]
        qh = []
        for n, qt, opts in items:
            def _opt(o):
                ls = [x.strip() for x in str(o).split("\n") if x.strip()]
                return _h.escape(ls[0] + (" (" + " ".join(ls[1:]) + ")" if len(ls) > 1 else "")) if ls else ""
            oh = "".join(f'<span class="op"><i class="ol">{k + 1}</i><span class="ot">{_opt(o)}</span></span>' for k, o in enumerate(opts))
            _qls = [x.strip() for x in str(qt).split("\n") if x.strip()]
            qtxt = "".join(f'<div class="ql{" l2" if j else ""}">{_h.escape(x)}</div>' for j, x in enumerate(_qls))
            qh.append(f'<div class="q"><div class="qn">{n}.</div><div class="qb">{qtxt}'
                      + (f'<div class="o {_p5_opts_cls(opts)}">{oh}</div>' if oh else "") + "</div></div>")
        mins = (f'<span>Min. Marks: {E(meta.get("min_marks"))}</span>' if str(meta.get("min_marks") or "").strip() else "<span></span>")
        hdr = ('<div class="ph">'
               + f'<div class="tm"><span>Time: {E(time_txt)}</span>{mins}<span>Max. Marks: {E(max_marks)}</span></div>'
               + (f'<div class="qt">{E(meta.get("qtype"))}</div>' if str(meta.get("qtype") or "").strip() else "")
               + (f'<div class="nt"><span>NOTE: {E(meta.get("note"))}</span><span>{E(meta.get("marks_line"))}</span></div>'
                  if (str(meta.get("note") or "").strip() or str(meta.get("marks_line") or "").strip()) else "")
               + '</div>')
        def _fl(*cells):
            return '<div class="fl">' + "".join(f'<div><span class="lb">{l}</span><span class="vl{" st" if l == "Set" else ""}">{E(v)}</span></div>' for l, v in cells) + '</div>'
        # Form No., Name, Father's Name, Date of Exam khali (haath se bharenge); sirf Set bhara hua aata hai
        frm = ('<div class="frm"><div class="fs">STUDENT DETAILS / विद्यार्थी विवरण</div>'
               + _fl(("Form No. / फॉर्म नं.", ""), ("Roll No.", ""), ("Set", code))
               + _fl(("Name / नाम", ""))
               + _fl(("Father's Name / पिता का नाम", ""))
               + _fl(("Subject / विषय", subject), ("Date of Exam / दिनांक", ""))
               + '<div class="sg2"><div><span class="ln"></span>Signature of Student<br>विद्यार्थी के हस्ताक्षर</div></div>'
               + '</div>')
        _ins_lines = [x.strip() for x in str(meta.get("instr") or "").split("\n") if x.strip()]
        ins = ('<div class="ins"><div class="it">INSTRUCTIONS / निर्देश</div>' + "".join(f"<div>{k + 1}. {E(x)}</div>" for k, x in enumerate(_ins_lines)) + '</div>') if _ins_lines else ""
        bt = ('<div class="bt"><div class="mk"><div class="mt">FOR EXAMINER USE / जाँचकर्ता हेतु</div><table>'
              '<tr><td>Marks Obtained (in figures)<br>प्राप्तांक (अंकों में)<div class="bx"></div></td>'
              '<td>Marks Obtained (in words)<br>प्राप्तांक (शब्दों में)<div class="bx"></div></td></tr></table></div>'
              '<div class="sg"><div><span class="ln"></span>Signature of Invigilator<br>निरीक्षक के हस्ताक्षर</div>'
              '<div><span class="ln"></span>Signature of Examiner<br>कॉपी जाँचकर्ता के हस्ताक्षर</div></div></div>')
        papers.append(f'<section class="stu{"" if i < preview_n else " np"}" data-fs="{font_pt}" data-maxpages="{int(max_pages or 0)}" data-compact="{1 if max_pages else 0}" data-onecol="{1 if one_col else 0}" data-orient="{"portrait" if _is_port else "landscape"}" data-set="{E(code)}" data-subj="{E(subject)}">'
                      f'<div class="src"><div class="cn">GOVERNMENT KAMLA RAJA GIRLS POST GRADUATE (AUTONOMOUS) COLLEGE, GWALIOR<br><span class="cs">QUESTION PAPER / प्रश्न-पत्र</span></div>{frm}{bt}{ins}{hdr}{"".join(qh)}</div><div class="pages"></div></section>')
        key_rows.append([fn, nm, code] + [(str(P5_OPT_LETTERS.index(x) + 1) + " (" + x + ")") if x in P5_OPT_LETTERS else "" for x in key])
    _orient = "portrait" if _is_port else "landscape"
    _pw, _ph = ("196mm", "283mm") if _is_port else ("283mm", "196mm")
    html = (_P5_PAPER_HTML.replace("__PSIZE__", _orient).replace("__PW__", _pw).replace("__PH__", _ph)
            .replace("__PAPERS__", "".join(papers)).replace("__N__", str(len(papers)))
            .replace("__PREV__", str(min(preview_n, len(papers)))))
    key_df = pd.DataFrame(key_rows, columns=["Form No.", "Student Name", "Set Code"] + [f"Q{n}" for n in range(1, len(qs) + 1)])
    return html, key_df


def p5_build_answer_html(qs, students, seed, shuffle_opts, exam, subject, label_style="abcd"):
    """Answer-key PDF/print page: har Set alag page par, sirf 'No. (a) option-text' (question nahi).
    Sets wahi aate hain jo selected students ko mile hain (A, B, C ...), order paper jaisa hi (seed + Set se fixed)."""
    import html as _h
    E = lambda x: _h.escape(str(x or ""))
    n_sets = min(len(students), len(P5_SETS))
    pages = []
    for sl in P5_SETS[:max(n_sets, 1)]:
        items, key, code = p5_student_paper(qs, sl, seed, shuffle_opts)
        rows = []
        for (n, qt, opts), a in zip(items, key):
            if a in P5_OPT_LETTERS and P5_OPT_LETTERS.index(a) < len(opts):
                _k = P5_OPT_LETTERS.index(a)
                lab = a.lower() if label_style == "abcd" else str(_k + 1)
                _ls = [x.strip() for x in str(opts[_k]).split("\n") if x.strip()]
                txt = _ls[0] + (" (" + " ".join(_ls[1:]) + ")" if len(_ls) > 1 else "") if _ls else ""
                ans = f'<b>({E(lab)})</b> {E(txt)}'
            else:
                ans = '<span class="na">—</span>'
            rows.append(f'<div class="r"><span class="n">{n}.</span><span class="a">{ans}</span></div>')
        pages.append(f'<section class="pg"><div class="cn">GOVERNMENT KAMLA RAJA GIRLS POST GRADUATE (AUTONOMOUS) COLLEGE, GWALIOR<br>'
                     f'<span class="cs">ANSWER KEY / उत्तर-कुंजी</span></div>'
                     f'<div class="meta"><span>{E(exam)}</span><span>{E(subject)}</span><span class="st">SET {E(code)}</span></div>'
                     f'<div class="rows">{"".join(rows)}</div></section>')
    return ("""<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
 @page{size:A4 portrait;margin:10mm;}
 *{-webkit-print-color-adjust:exact;print-color-adjust:exact;box-sizing:border-box;}
 body{margin:0;font-family:"Noto Sans Devanagari","Segoe UI",Arial,sans-serif;background:#dde3ec;color:#000;}
 .bar{position:sticky;top:0;z-index:5;background:linear-gradient(135deg,#0F2A4A,#1D4A7A);padding:8px 12px;display:flex;gap:14px;align-items:center;border-bottom:3px solid #C9973F;}
 .bar button{height:40px;padding:0 24px;border:0;border-radius:10px;color:#0F2A4A;font-size:15px;font-weight:700;cursor:pointer;background:linear-gradient(135deg,#F3D9A0,#C9973F);font-family:inherit;}
 .bar span{font-size:12.5px;color:#D5E0EE;}
 .pg{width:190mm;min-height:270mm;margin:10px auto;background:#fff;padding:6mm 8mm;box-shadow:0 3px 14px rgba(15,42,74,.35);page-break-after:always;break-after:page;}
 .pg:last-child{page-break-after:auto;break-after:auto;}
 .cn{text-align:center;font-weight:700;font-size:12.5pt;line-height:1.3;margin:0 0 2.5mm;padding:0 0 1.6mm;border-bottom:1.1mm double #000;}
 .cn .cs{display:inline-block;margin-top:1.4mm;padding:.5mm 5mm;border:.35mm solid #000;border-radius:5mm;font-size:9.5pt;letter-spacing:1.2px;background:#f1f1f1;}
 .meta{display:flex;justify-content:space-between;align-items:center;border:.4mm solid #000;border-radius:1.4mm;background:#f1f1f1;padding:1.2mm 3.5mm;font-size:10.5pt;font-weight:700;margin:0 0 3mm;}
 .meta .st{border:.4mm solid #000;border-radius:1mm;padding:0 3mm;background:#fff;}
 .r{display:flex;gap:2.5mm;font-size:11pt;line-height:1.3;padding:.9mm 1mm;border-bottom:.2mm dotted #999;break-inside:avoid;}
 .r .n{flex:0 0 10mm;font-weight:700;text-align:right;}
 .r .a{flex:1;} .r .na{color:#999;}
 @media print{body{background:#fff;} .bar{display:none;} .pg{margin:0;box-shadow:none;width:auto;min-height:0;padding:0;}}
</style>
<div class="bar"><button onclick="window.print()">🖨️ Print / Save as PDF (Answer Key)</button><span>हर Set अलग page पर। Print dialog में Destination = Save as PDF चुनें।</span></div>
""" + "".join(pages))


P2_OCR_FIELDS = [c for c in P1_FORM_COLUMNS if c not in ("Entry Timestamp", "Photo")]

def p2_image_to_data_url(file_bytes, mime):
    """Upload ki gayi photo ko (zarurat par chhota karke) data-URL me badalta hai."""
    import base64 as _b64
    try:
        from PIL import Image, ImageOps
        _im = ImageOps.exif_transpose(Image.open(io.BytesIO(file_bytes))).convert("RGB")
        _im.thumbnail((2200, 2200))
        _buf = io.BytesIO()
        _im.save(_buf, format="JPEG", quality=88)
        return "data:image/jpeg;base64," + _b64.b64encode(_buf.getvalue()).decode()
    except Exception:
        return f"data:{mime};base64," + _b64.b64encode(file_bytes).decode()

def p2_pdf_to_images(pdf_bytes, dpi=170, max_pages=200):
    """PDF ke har page ko JPEG bytes me badalta hai. Return: ([(page_no, jpeg_bytes), ...], error).
    Pehle pypdfium2 (sirf pip, koi system tool nahi), na ho to PyMuPDF (fitz) try karta hai."""
    _pages = []
    try:
        import pypdfium2 as _pdfium
        _pdf = _pdfium.PdfDocument(pdf_bytes)
        for _i in range(min(len(_pdf), max_pages)):
            _img = _pdf[_i].render(scale=dpi / 72.0).to_pil().convert("RGB")
            _buf = io.BytesIO()
            _img.save(_buf, format="JPEG", quality=90)
            _pages.append((_i + 1, _buf.getvalue()))
        return _pages, None
    except ImportError:
        pass
    except Exception as _e:
        return [], f"PDF khul nahi payi: {_e}"
    try:
        import fitz as _fitz
        _doc = _fitz.open(stream=pdf_bytes, filetype="pdf")
        for _i in range(min(len(_doc), max_pages)):
            _pix = _doc[_i].get_pixmap(dpi=dpi)
            _pages.append((_i + 1, _pix.tobytes("jpeg")))
        return _pages, None
    except ImportError:
        return [], "PDF padhne ke liye requirements.txt me 'pypdfium2' jodein (pip install pypdfium2)।"
    except Exception as _e:
        return [], f"PDF khul nahi payi: {_e}"


def p2_expand_uploads(files):
    """Upload ki gayi files (JPG/PNG/PDF) ko 'ek form = ek item' list me badalta hai.
    JPG/PNG = 1 item; PDF = uska har page 1 item. Return: (items, errors); item = {name, bytes, mime}.
    PDF ke pages session me cache hote hain taaki har rerun par dobara render na ho."""
    _cache = st.session_state.setdefault("p2_pdf_cache", {})
    _items, _errs = [], []
    for _f in files or []:
        _nm = _f.name
        if _nm.lower().endswith(".pdf") or (_f.type or "") == "application/pdf":
            _ck = f"{_nm}|{getattr(_f, 'size', 0)}"
            if _ck not in _cache:
                with st.spinner(f"{_nm} ke pages ban rahe hain..."):
                    _cache[_ck] = p2_pdf_to_images(_f.getvalue())
            _pgs, _e = _cache[_ck]
            if _e:
                _errs.append(f"{_nm}: {_e}")
                continue
            for _pn, _jb in _pgs:
                _items.append({"name": f"{_nm} (पेज {_pn}/{len(_pgs)})", "bytes": _jb, "mime": "image/jpeg"})
        else:
            _items.append({"name": _nm, "bytes": _f.getvalue(), "mime": _f.type or "image/jpeg"})
    return _items, _errs


def p2_auto_read_phone(items):
    """📱 QR se aayi har nayi photo ko apne aap padhkar review table (p2_parsed_df) me jodta hai."""
    _done = st.session_state.setdefault("p2_auto_done", set())
    _df = st.session_state.get("p2_parsed_df")
    _ed = st.session_state.get("p2_review_editor")
    _rows = [] if _df is None else _df.to_dict("records")
    if _ed:          # table me haath se kiye sudhaar / tick pehle sambhal lo
        for _i, _chg in _ed.get("edited_rows", {}).items():
            _rows[int(_i)].update(_chg)
        _gone = {int(_i) for _i in _ed.get("deleted_rows", [])}
        _rows = [r for _i, r in enumerate(_rows) if _i not in _gone] + [dict(r) for r in _ed.get("added_rows", [])]
    _names = {f["name"] for f in items}
    _kept = [r for r in _rows if not str(r.get("Source File", "")).startswith("Photo ") or r["Source File"] in _names]
    _new = [f for f in items if f["id"] not in _done]

    def _commit():
        st.session_state["p2_parsed_df"] = pd.DataFrame(_kept) if _kept else None
        st.session_state.pop("p2_review_editor", None)

    if len(_kept) != len(_rows) or (_new and len(_kept) < P2_BATCH):   # delete hui photo ki row hatao / nayi padho
        _commit()
        for _f in _new:
            if len(_kept) >= P2_BATCH:
                break
            with st.spinner(f"📖 {_f['name']} से फॉर्म पढ़ रहे हैं..."):
                _rec, _err = p2_ocr_form_image(p2_image_to_data_url(_f["bytes"], _f["mime"]))
                if not _err and any(str(_rec.get(k, "")).strip() for k in ("Form No.", "Applicant Name (English)", "Mobile No.")):
                    _kept.append(p2_fix_hindi_names([{"Source File": _f["name"], **_rec}])[0])
                    _commit()
                else:
                    st.session_state.setdefault("p2_auto_failed", {})[_f["id"]] = f"{_f['name']}: {_err or 'कोई डेटा नहीं मिला — फोटो साफ़ खींचकर दोबारा भेजें'}"
                _done.add(_f["id"])

    _wait = sum(1 for f in items if f["id"] not in _done)
    if _wait:
        st.info(f"⏳ {_wait} photo बाकी हैं — नीचे वाले form P3 में भेजते ही अगले अपने आप पढ़े जाएँगे।")
    _in_table = {r.get("Source File") for r in _kept}
    _lost = [f["id"] for f in items if f["id"] in _done and f["name"] not in _in_table
             and f["id"] not in st.session_state.get("p2_auto_failed", {})]
    if _lost and st.button(f"🔁 Table से हटे {len(_lost)} form दोबारा पढ़ें", key="p2_auto_redo"):
        _done.difference_update(_lost)
        st.rerun()

    _failed = st.session_state.get("p2_auto_failed", {})
    _now = {f.get("id") for f in items}
    _bad = {k: v for k, v in _failed.items() if k in _now}
    for _msg in _bad.values():
        st.error("⚠️ " + _msg)
    if _bad and st.button("🔁 दोबारा पढ़ें", key="p2_auto_retry"):
        for _k in _bad:
            _done.discard(_k)
            _failed.pop(_k, None)
        st.rerun()


def p3_form_folder():
    """📁 Upload hui form ki photo — sirf unki jinka data P3 me abhi maujood hai."""
    _have = []
    for _r in p1_sort_entries(p1_form_load()).to_dict(orient="records"):
        _fn = str(_r.get("Form No.", "")).strip()
        if _fn and os.path.exists(scan_path(_fn)):
            _have.append((_fn, str(_r.get("Applicant Name (English)", "")).strip()))
    _open = st.session_state.get("p3_folder_open", False)
    st.markdown("""<style>
.st-key-p3_folder_btn .stButton > button[kind]{min-height:96px;width:100%;border:0 !important;border-radius:18px;background:linear-gradient(135deg,#0F2A4A,#1D5A94) !important;border-bottom:6px solid #C9973F !important;box-shadow:0 8px 20px rgba(15,42,74,.28);transition:transform .12s,filter .12s}
.st-key-p3_folder_btn .stButton > button[kind]:hover{filter:brightness(1.12);transform:translateY(-2px)}
.st-key-p3_folder_btn .stButton > button[kind]:active{transform:scale(.98)}
.st-key-p3_folder_btn .stButton > button[kind] p{color:#fff !important;font-size:23px !important;font-weight:800 !important}
</style>""", unsafe_allow_html=True)
    st.button(f"✖️  Form Folder बंद करें" if _open else f"📂  Form Folder खोलें  •  {len(_have)} form",
              key="p3_folder_btn", use_container_width=True,
              on_click=lambda: st.session_state.update(p3_folder_open=not st.session_state.get("p3_folder_open", False)))
    if not _open:
        return
    with st.container(border=True):
        if not _have:
            st.info("अभी किसी form की photo store नहीं है। P2 में photo upload करके 'P3 में Save करें' दबाने पर यहाँ दिखेगी।")
            return
        _q = st.text_input("🔎 Form No. या नाम से खोजें", key="p3_folder_q").strip().casefold()
        _list = [x for x in _have if _q in f"{x[0]} {x[1]}".casefold()]

        _big = st.session_state.get("p3_folder_view")
        _hit = [x for x in _have if x[0] == _big]
        if _hit:
            st.markdown(f"**{_hit[0][0]} — {_hit[0][1]}**")
            p2_zoom_view(scan_path(_big))
            st.button("✖️ बंद करें", key="p3_folder_close", use_container_width=True,
                      on_click=lambda: st.session_state.pop("p3_folder_view", None))

        _pages = max(1, (len(_list) + 11) // 12)
        _pg = st.selectbox("पेज", range(1, _pages + 1), key=f"p3_folder_pg_{_pages}_{_q}") if _pages > 1 else 1
        _part = _list[(_pg - 1) * 12:_pg * 12]
        for _i in range(0, len(_part), 4):
            for _col, (_fn, _nm) in zip(st.columns(4), _part[_i:_i + 4]):
                with _col:
                    st.image(scan_path(_fn), use_container_width=True)
                    st.markdown(f"**{_fn}**  \n{_nm}")
                    st.button("🔍 बड़ा देखें", key=f"p3_folder_v_{_fn}", use_container_width=True,
                              on_click=lambda f=_fn: st.session_state.update(p3_folder_view=f))
                    with open(scan_path(_fn), "rb") as _fh:
                        st.download_button("⬇️ Download", _fh.read(), file_name=f"{_p8_safe(_fn, 20)}_{_p8_safe(_nm)}.jpg",
                                           mime="image/jpeg", key=f"p3_folder_d_{_fn}", use_container_width=True)
        if not _list:
            st.warning("कोई form मैच नहीं हुआ।")
            return
        if st.button(f"📦 सभी {len(_list)} form की ZIP बनाएँ", key="p3_folder_zip", use_container_width=True):
            import zipfile
            _buf = io.BytesIO()
            with zipfile.ZipFile(_buf, "w") as _zf:
                for _fn, _nm in _list:
                    _zf.write(scan_path(_fn), f"{_p8_safe(_fn, 20)}_{_p8_safe(_nm)}.jpg")
            st.download_button("⬇️ ZIP Download करें", _buf.getvalue(), file_name="Forms.zip",
                               mime="application/zip", key="p3_folder_zip_dl", use_container_width=True)


def p3_bulk_fill(df_all, view):
    """✍️ Column chuno → students tick karo → value ek baar likho → sab tick walon me bhar jaye."""
    _msg = st.session_state.pop("p3_bulk_msg", None)
    if _msg:
        st.success(_msg)
    with st.container(border=True):
        st.markdown('<div class="p3-sec">✍️ एक साथ भरें (कई students में)</div>', unsafe_allow_html=True)
        _col = st.selectbox("1️⃣ कौन सा Column भरना है?", [c for c in P1_FORM_COLUMNS if c not in ("Form No.", "Photo", "Entry Timestamp")],
                            index=None, placeholder="Column चुनें", key="p3_bulk_col")
        if not _col:
            return
        st.markdown("2️⃣ **Students पर tick करें**")
        _all = st.checkbox(f"सभी {len(view)} students चुनें", key="p3_bulk_all")
        _tbl = pd.DataFrame({"✅": _all, "Form No.": view["Form No."], "नाम": view["Applicant Name (English)"]}, index=view.index)
        if _col != "Applicant Name (English)":
            _tbl["अभी: " + _col] = view[_col]
        _sig = abs(hash((_col, _all, tuple(view.index), tuple(view["Form No."].astype(str)))))
        _tick = st.data_editor(_tbl, hide_index=True, use_container_width=True, key=f"p3_bulk_tick_{_sig}",
                               disabled=[c for c in _tbl.columns if c != "✅"],
                               column_config={"✅": st.column_config.CheckboxColumn("✅")})
        _sel = list(_tick.index[_tick["✅"].astype(bool)])

        _opts = p3_edit_colcfg(df_all).get(_col, {}).get("type_config", {}).get("options")
        _typed = "✍️ खुद लिखें"
        _pick = st.selectbox("3️⃣ List से चुनें या खुद लिखें", [_typed] + list(_opts), key=f"p3_bulk_pick_{_col}") if _opts else _typed
        _val = st.text_input(f"3️⃣ '{_col}' में क्या भरना है? (एक बार लिखें)", key=f"p3_bulk_val_{_col}") if _pick == _typed else _pick
        _val = str(_val).strip()

        _had = sum(1 for i in _sel if str(df_all.at[i, _col]).strip() not in ("", "nan", _val))
        if _had and _val:
            st.warning(f"⚠️ {_had} students में पहले से अलग value है — वह बदल जाएगी।")
        if st.button(f"4️⃣ ✅ {len(_sel)} students में भरें और Save करें", type="primary", key="p3_bulk_btn",
                     disabled=not (_sel and _val), use_container_width=True):
            _full = df_all.copy()
            _full[_col] = _full[_col].astype(object)
            _full.loc[_sel, _col] = _val
            p1_form_save(_full)
            st.session_state.pop("p3_editor", None)
            st.session_state["p3_bulk_msg"] = f"✅ {len(_sel)} students के '{_col}' में “{_val}” भर दिया गया।"
            st.rerun()


def p3_letter_boxes(text, count=28):
    """Naam ko ek-ek khane me (Hindi me matra / aadha akshar apne akshar ke saath)."""
    import unicodedata
    _cells = []
    for ch in str(text).strip():
        if _cells and (unicodedata.category(ch).startswith("M") or ch in "\u200c\u200d" or _cells[-1].endswith(("\u094d", "\u200d"))):
            _cells[-1] += ch
        else:
            _cells.append(ch)
    _cells += [""] * (count - len(_cells))
    return '<div class="boxes">' + "".join(f"<i>{_html_escape_lib.escape(c)}</i>" for c in _cells) + "</div>"


def p3_digital_form_page(r, logo_uri="", right_logo_uri=""):
    """Ek student ka bhara hua Admission Form (A4) — college ke chhape hue form jaisa."""
    def raw(col):
        _t = str(r.get(col, "")).strip()
        return "" if _t.lower() == "nan" else _t

    def v(col):
        return _html_escape_lib.escape(raw(col))

    def dot(value, grow=1):
        return f'<b class="d" style="flex:{grow}">{value}</b>'

    _cat = re.sub(r"[^a-z]", "", raw("Category").lower())
    _boxes = "".join(f'<span class="cb"><u>{"✔" if _cat == re.sub(r"[^a-z]", "", c.lower()) else ""}</u>{c}</span>'
                     for c in ("S.C.", "S.T", "O.B.C.", "P.H", "Mino", "Gen."))
    _d = [x for x in re.split(r"[^0-9]+", raw("Date of Birth")) if x]
    if len(_d) >= 3 and len(_d[0]) == 4:                      # yyyy-mm-dd
        _day, _mon, _yr = _d[2], _d[1], _d[0]
    elif len(_d) == 3:
        _day, _mon, _yr = _d
    else:
        _day, _mon, _yr = v("Date of Birth"), "", ""
    _l = f'<img class="lg" src="{logo_uri}">' if logo_uri else '<span class="lg"></span>'
    _rt = f'<img class="lg" src="{right_logo_uri}">' if right_logo_uri else '<span class="lg"></span>'
    _ph = p3_print_photo_tag(r.get("Photo", "")) if raw("Photo") else ""
    _course = v("Applied Certificate Course") or P1_DEFAULT_COURSE
    _dur = v("Duration") or P1_DEFAULT_DURATION
    return f"""<div class="pg">
<div class="hd">{_l}<div class="tt"><div class="hi">शासकीय कमलाराजा कन्या स्नातकोत्तर स्वशासी महाविद्यालय ग्वालियर (म.प्र.)</div>
<div class="en">Govt. Kamla Raja Girls Post Graduate Autonomous College, Gwalior (M. P.)</div></div>{_rt}</div>
<div class="top">
<div class="fno"><div class="rw">फॉर्म नं. {dot(v("Form No."))}</div><div class="rw">Form No. :- {dot(v("Form No."))}</div></div>
<div class="mid"><div>प्रवेश–आवेदन पत्र</div><div>Application For Admission</div>
<div>लघुअवधि वोकेशनल/ कौशल विकास सर्टिफिकेट पाठ्यक्रम</div><div>Short Term Vocational/ Skill Based Certificate Course</div>
<div class="rw ses">सत्र/ Session :– {dot(v("Session"))}</div></div>
<div class="ph">{_ph}<hr></div></div>
<div>Category : संवर्ग–सही का निशान बॉक्स में लगायें (जो लागू हो)</div>
<div class="ind">Mark <u class="sq"></u> in the box (which ever is Applicable)</div>
<div class="cbs">{_boxes}</div>
<div>अनुसूचित जाति/ अनुसूचित जन जाति/ अन्य पिछड़ावर्ग/ नि:शक्तजन/ अल्पसंख्यक/ सामान्य</div>
<div class="rw">अध्ययनरत कक्षा/ Class Studying {dot(v("Class Studying"))}</div>
<div>विगत परीक्षा के प्राप्तांक/ Mark of the last exam</div>
<table><tr><th>वर्ष<br>Year</th><th>कक्षा<br>Class</th><th>प्राप्तांक<br>Obtained</th><th>पूर्णांक<br>Total</th><th>प्रतिशत<br>Percentage</th></tr>
<tr><td>{v("Last Exam Year")}</td><td>{v("Last Exam Class")}</td><td>{v("Last Exam Marks Obtained")}</td><td>{v("Last Exam Marks Total")}</td><td>{v("Last Exam Percentage")}</td></tr></table>
<div class="gap">आवेदित सर्टिफिकेट कोर्स का नाम</div>
<div class="rw">Name of Applied Certificate Course : {dot(_course)}</div>
<div class="rw">अवधि/ Duration : {dot(_dur)}</div>
<div class="rw">जन्मतिथि (अंको में)/Date of Birth : दिनांक/Date {dot(_day)} माह/Month {dot(_mon)} वर्ष/Year {dot(_yr)}</div>
<div class="num">1. आवेदक का पूरा नाम (हिन्दी में)/ Full Name of Applicat (in Hindi)</div>{p3_letter_boxes(raw("Applicant Name (Hindi)"))}
<div class="num">2. आवेदक का पूरा नाम (अंग्रेजी में केपिटल लेटर)/ Full Name of Applicat (Capital letter in English)</div>{p3_letter_boxes(raw("Applicant Name (English)").upper())}
<div class="rw num">3. पिता का नाम एवं व्यवसाय &nbsp;नाम {dot(v("Father Name"))} व्यवसाय (शास./अशास.)</div>
<div class="rw sub">Father's Name &amp; Occupation {dot(v("Father Occupation"))} Occupation(Govt/Non Govt) {dot(v("Father Occupation Type"), .5)}</div>
<div class="rw num">4. माता का नाम एवं व्यवसाय &nbsp;नाम {dot(v("Mother Name"))} व्यवसाय (शास./अशास.)</div>
<div class="rw sub">Mother's Name &amp; Occupation {dot(v("Mother Occupation"))} Occupation(Govt/Non Govt) {dot(v("Mother Occupation Type"), .5)}</div>
<div class="rw num">5. स्थायी पता / Permanent Address {dot(v("Permanent Address"))}</div>
<div class="rw num">6. मोबा. नं./ (Mob. No.) {dot(v("Mobile No."))} Email ID {dot(v("Email ID"), 1.3)}</div>
<div class="dt"><div class="rw">दिनांक {dot(v("Form Date"))}</div><div class="rw">स्थान {dot(v("Place"))}</div></div>
<div class="sg">छात्रा के हस्ताक्षर</div></div>"""


def p3_digital_forms_html(rows):
    _logo, _rlogo = find_college_logo_uri(), find_short_term_logo_uri()
    _pages = "".join(p3_digital_form_page(r, _logo, _rlogo) for r in rows)
    return """<!doctype html><html><head><meta charset="utf-8"><title>Admission Forms</title><style>
*{box-sizing:border-box}body{margin:0;background:#dfe5ee;font-family:'Times New Roman','Noto Serif Devanagari','Noto Sans Devanagari','Nirmala UI',Mangal,serif;color:#111}
.bar{position:sticky;top:0;padding:8px;background:#dfe5ee;z-index:2}.bar button{width:100%;height:54px;border:0;border-radius:12px;background:#0F2A4A;color:#fff;font-size:19px;font-weight:700;cursor:pointer}
.pg{width:794px;height:1120px;margin:10px auto;background:#fff;padding:30px 34px;font-size:14px;line-height:1.5;overflow:hidden}
.hd{display:flex;align-items:center;gap:6px;border-bottom:1.5px solid #222;padding-bottom:6px}.lg{width:70px;height:70px;object-fit:contain;flex-shrink:0}
.tt{flex:1;text-align:center;font-weight:700}.hi{font-size:16.5px}.en{font-size:15px}
.top{display:flex;gap:8px;margin:8px 0;min-height:178px}.fno{width:150px;margin-right:-12px}.fno .d{font-size:13.5px;padding:0 2px}.mid{flex:1;text-align:center;font-weight:700;line-height:1.6}
.ph{width:122px;height:172px;border:1.5px solid #333;border-radius:16px;position:relative;overflow:hidden;text-align:center}
.ph hr{position:absolute;left:0;right:0;top:128px;margin:0;border:0;border-top:1px solid #333}.stph{width:104px;height:124px;object-fit:contain;margin-top:2px}
.rw{display:flex;gap:6px;align-items:flex-end;margin-top:4px;white-space:nowrap}
.d{min-width:0;border-bottom:1px dotted #222;min-height:20px;padding:0 5px;color:#12327a;font-size:14.5px;text-align:left;overflow:hidden}
.ses{justify-content:center}.ses .d{flex:0 0 160px!important;text-align:center}
.ind{padding-left:100px}u{text-decoration:none}.sq,.cb u{display:inline-block;width:19px;height:19px;border:1.3px solid #222;vertical-align:middle;line-height:17px;text-align:center;font-weight:700;color:#12327a}
.cbs{display:flex;justify-content:space-between;padding:3px 90px 3px 30px}.cb u{margin-right:3px}
table{width:100%;border-collapse:collapse;text-align:center;margin-top:2px}th,td{border:1px solid #222;width:20%;padding:2px}th{font-weight:400}td{height:36px;color:#12327a;font-weight:700}
.gap{margin-top:14px}.num{margin-top:7px}.sub{padding-left:18px}
.boxes{display:flex;margin:2px 0 0 18px;border-left:1px solid #222}.boxes i{flex:1;height:27px;border:1px solid #222;border-left:0;font-style:normal;font-weight:700;text-align:center;line-height:25px;color:#12327a;font-size:14px}
.dt{width:250px;margin-top:22px}.sg{text-align:right;padding-right:24px;margin-top:30px}
@media screen and (max-width:820px){.pg{zoom:.44}}
@media print{@page{size:A4 portrait;margin:0}body{background:#fff}.bar{display:none}.pg{margin:0 auto;zoom:1;page-break-after:always;break-after:page;-webkit-print-color-adjust:exact}.pg:last-child{page-break-after:auto;break-after:auto}}
</style></head><body><div class="bar"><button onclick="window.print()">🖨️ Print / PDF Save करें</button></div>""" + _pages + "</body></html>"


def p3_digital_forms(view):
    """🧾 P3 ke data se bhare hue digital form."""
    _open = st.session_state.get("p3_dform_open", False)
    st.markdown("""<style>
.st-key-p3_dform_btn .stButton > button[kind]{min-height:84px;border:0 !important;border-radius:18px;background:linear-gradient(135deg,#0E7C86,#14606E) !important;border-bottom:6px solid #C9973F !important}
.st-key-p3_dform_btn .stButton > button[kind] p{color:#fff !important;font-size:22px !important;font-weight:800 !important}
</style>""", unsafe_allow_html=True)
    st.button("✖️  Digital Form बंद करें" if _open else f"🧾  Digital Form देखें  •  {len(view)} student",
              key="p3_dform_btn", use_container_width=True,
              on_click=lambda: st.session_state.update(p3_dform_open=not st.session_state.get("p3_dform_open", False)))
    if not _open:
        return
    with st.container(border=True):
        if view.empty:
            st.info("अभी कोई एंट्री नहीं है।")
            return
        _rows = view.to_dict(orient="records")
        _mode = st.radio("किसका form?", ["👤 एक student", f"👥 सभी {len(_rows)} student"], horizontal=True, key="p3_dform_mode")
        if _mode.startswith("👤"):
            _i = st.selectbox("Student चुनें", range(len(_rows)), key="p3_dform_sel",
                              format_func=lambda k: f'{_rows[k].get("Form No.", "")} — {_rows[k].get("Applicant Name (English)", "")}')
            _rows = [_rows[_i or 0]]
        _html = p3_digital_forms_html(_rows)
        st.download_button("⬇️ Form Download करें", _html.encode("utf-8"), file_name="Admission_Forms.html",
                           mime="text/html", key="p3_dform_dl", use_container_width=True)
        components.html(_html, height=640, scrolling=True)


def p3_edit_colcfg(df_all):
    """P3 Edit mode: kuch columns me scroll list. Pehle se bhari value waisi hi dikhti hai; cell kholne par list aati hai."""
    def _opts(col, base):
        _out = list(base)
        if col in df_all.columns:
            for _v in sorted(df_all[col].dropna().astype(str).unique()):
                if _v.strip() and _v.strip().lower() != "nan" and _v not in _out:
                    _out.append(_v)
        return _out
    _lists = {
        "Applied Certificate Course": [P1_DEFAULT_COURSE],
        "Session": ["2026-27", "2027-28"],
        "Category": ["S.C.", "S.T.", "O.B.C.", "P.H.", "Mino", "Gen."],
        "Duration": [P1_DEFAULT_DURATION],
        "Father Occupation Type": ["Govt", "Non Govt"],
        "Mother Occupation Type": ["Govt", "Non Govt"],
        "Place": ["Gwalior", "Dabra"],
    }
    _cfg = p1_photo_colcfg()
    for _col, _base in _lists.items():
        _cfg[_col] = st.column_config.SelectboxColumn(_col, options=_opts(_col, _base))
    # Form No.: scroll list me utne hi number jitne bacchon ki entry hain (LAW001 ... LAW<n>), purane/alag number bhi rehte hain
    _fn_base = [f"LAW{n:03d}" for n in range(1, len(df_all) + 1)]
    _cfg["Form No."] = st.column_config.SelectboxColumn("Form No.", options=_opts("Form No.", _fn_base),
                                                        help="List me से नया Form No. चुनें। एक Form No. दो बच्चों का नहीं हो सकता।")
    return _cfg


def p1_photo_colcfg():
    """Photo column ko tables me base64 text ki jagah chhoti image ki tarah dikhane ke liye."""
    try:
        return {"Photo": st.column_config.ImageColumn("Photo", width="small")}
    except Exception:
        return {}


def p2_crop_applicant_photo(data_url, box):
    """Form ki image me se applicant ki passport photo ko crop karke chhota data-URL banata hai.
    box = [ymin, xmin, ymax, xmax] (0-1000 scale). Box galat / bahut bada-chhota ho to "" (photo nahi mili)."""
    import base64 as _b64
    try:
        _b = [float(x) for x in list(box)[:4]]
        if len(_b) != 4:
            return ""
        _y0, _x0, _y1, _x1 = [min(max(v, 0.0), 1000.0) for v in _b]
        if _y1 <= _y0 or _x1 <= _x0:
            return ""
        _area = ((_y1 - _y0) / 1000.0) * ((_x1 - _x0) / 1000.0)
        if _area < 0.004 or _area > 0.35:          # photo form ka chhota hissa hota hai
            return ""
        from PIL import Image
        _m = re.match(r"data:image/[A-Za-z0-9.+-]+;base64,(.*)", str(data_url), re.S)
        if not _m:
            return ""
        _im = Image.open(io.BytesIO(_b64.b64decode(_m.group(1)))).convert("RGB")
        _w, _h = _im.size
        _c = _im.crop((int(_x0 / 1000 * _w), int(_y0 / 1000 * _h), int(_x1 / 1000 * _w), int(_y1 / 1000 * _h)))
        if _c.width < 20 or _c.height < 20:
            return ""
        _c.thumbnail((180, 230))
        _buf = io.BytesIO()
        _c.save(_buf, format="JPEG", quality=80)
        return "data:image/jpeg;base64," + _b64.b64encode(_buf.getvalue()).decode()
    except Exception:
        return ""


def p2_clean_hindi(txt):
    """Hindi naam se faltu cheezein (box lines, English letters, digits, symbols) hatata hai; sirf Devanagari + space rakhta hai."""
    import unicodedata as _ud
    t = _ud.normalize("NFC", str(txt or ""))
    t = re.sub(r"[​‌‍﻿]", "", t)
    t = re.sub(r"[^ऀ-ॿ\s]", " ", t)
    t = re.sub(r"[।॥०-९]", " ", t)       # purna viram aur Devanagari ank
    t = re.sub(r"\s+", " ", t).strip()
    return t if re.search(r"[क-हऄ-औ]", t) else ""

def p2_text_json(prompt):
    """Sirf text prompt (bina image) Gemini/Claude ko bhejta hai. Return: (dict, error)."""
    _txt = None
    if _p7_gemini_key():
        try:
            import requests as _rq
        except Exception:
            return None, "'requests' package नहीं मिला।"
        _last = "Gemini से जवाब नहीं मिला।"
        for _model in list(GEMINI_OCR_MODELS):
            try:
                _r = _rq.post(f"https://generativelanguage.googleapis.com/v1beta/models/{_model}:generateContent",
                              headers={"x-goog-api-key": _p7_gemini_key(), "Content-Type": "application/json"},
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}}, timeout=90)
            except Exception as _e:
                _last = str(_e); continue
            if _r.status_code == 200:
                try:
                    _txt = "".join(_p.get("text", "") for _p in _r.json()["candidates"][0]["content"]["parts"])
                    break
                except Exception as _e:
                    return None, str(_e)
            _last = f"Gemini error {_r.status_code}"
        if _txt is None:
            return None, _last
    else:
        _key = None
        try:
            _key = st.secrets.get("ANTHROPIC_API_KEY")
        except Exception:
            _key = None
        _key = _key or os.environ.get("ANTHROPIC_API_KEY")
        if not _key:
            return None, "API key नहीं मिली।"
        try:
            import anthropic
            _resp = anthropic.Anthropic(api_key=_key).messages.create(
                model=F7_OCR_MODEL, max_tokens=2000, messages=[{"role": "user", "content": prompt}])
            _txt = "".join(getattr(_b, "text", "") for _b in _resp.content if getattr(_b, "type", "") == "text")
        except Exception as _e:
            return None, str(_e)
    _a, _z = _txt.find("{"), _txt.rfind("}")
    if _a < 0 or _z <= _a:
        return None, "जवाब समझ नहीं आया।"
    try:
        return json.loads(_txt[_a:_z + 1]), None
    except Exception as _e:
        return None, str(_e)

def p2_fix_hindi_names(records):
    """Har record ka Hindi naam English naam ke hisaab se sahi Devanagari spelling me theek karta hai (ek hi call me sab)."""
    items = []
    for i, r in enumerate(records):
        en = str(r.get("Applicant Name (English)", "")).strip()
        hi = p2_clean_hindi(r.get("Applicant Name (Hindi)", ""))
        r["Applicant Name (Hindi)"] = hi
        if en or hi:
            items.append({"i": i, "english": en, "ocr_hindi": hi})
    if not items:
        return records
    _prompt = (
        "Below are Indian student names. For each item, return the CORRECT Hindi (Devanagari) spelling of the person's full name. "
        "'english' is the reliable name (read from capital-letter boxes). 'ocr_hindi' is a possibly wrong handwriting-OCR reading - "
        "keep it if it is a valid spelling of the same name, otherwise correct it (fix matras, half letters, missing/extra letters). "
        "If 'english' is empty, only clean up 'ocr_hindi'. Use standard Hindi spellings of common names "
        "(e.g. PRATAP SINGH -> प्रताप सिंह). Do not add or drop any name part. Output Devanagari only.\n"
        'Return ONLY JSON: {"rows":[{"i":<same i>,"hindi":"<Devanagari name>"}]}\n'
        "Items: " + json.dumps(items, ensure_ascii=False)
    )
    res, err = p2_text_json(_prompt)
    if err or not res:
        return records
    for row in res.get("rows", []):
        try:
            i = int(row.get("i"))
            hi = p2_clean_hindi(row.get("hindi", ""))
            if hi and 0 <= i < len(records):
                records[i]["Applicant Name (Hindi)"] = hi
        except Exception:
            continue
    return records


def p2_ocr_form_image(data_url):
    """Admission form ki photo se saare fields padhta hai. Return: (dict, error)."""
    _keys = ", ".join(f'"{c}"' for c in P2_OCR_FIELDS)
    _prompt = (
        "This image is ONE filled-in college form: 'Application For Admission - Short Term Vocational / Skill Based Certificate Course' "
        "(Govt. Kamla Raja Girls PG Autonomous College, Gwalior). The form is bilingual (Hindi + English) and may be handwritten.\n"
        "Read the filled values and return them as JSON with EXACTLY these keys: " + _keys + ".\n"
        "Rules:\n"
        "- 'Category': the ONE ticked box among S.C., S.T., O.B.C., P.H., Mino, Gen. Return exactly that label, or \"\" if none is clearly ticked.\n"
        "- 'Last Exam ...' fields come from the 'Mark of the last exam' table row (Year, Class, Obtained, Total, Percentage).\n"
        "- 'Date of Birth' and 'Form Date' as DD/MM/YYYY.\n"
        "- 'Applicant Name (English)': CAPITAL letters from the letter boxes, one letter per box, spaces between names.\n"
        "- 'Applicant Name (Hindi)': the handwritten Devanagari name from the Hindi letter boxes. Read it letter by letter WITH every matra "
        "(ा ि ी ु ू े ै ो ौ ं ँ ्) and conjunct, in correct Unicode. It is normally the SAME person name as the English name, so use the English "
        "name as a cross-check: the Hindi must be a correct Devanagari spelling of that same name. Output Devanagari ONLY (no English letters, "
        "no digits, no box lines or punctuation). If the handwriting is unclear, give the standard Devanagari spelling of the English name.\n"
        "- 'Father Occupation Type' / 'Mother Occupation Type': 'Govt' or 'Non Govt' (whichever is indicated), else \"\".\n"
        "- 'Mobile No.': digits only.\n"
        "- ALSO add one extra key 'Photo Box': the bounding box of the APPLICANT'S PASSPORT-SIZE PHOTO pasted on the form (the small square/rectangle photo area, usually top-right) as [ymin, xmin, ymax, xmax] with every number on a 0-1000 scale relative to the full image. If no photo is pasted/visible, use [].\n"
        "- Do NOT copy the printed labels; only the filled values. If a value is empty or you cannot read it with certainty use \"\" - never guess.\n"
        'Return ONLY valid JSON, no markdown, in the shape {"rows":[{...}]} with exactly one object in rows.'
    )
    _rows, _err = None, None
    if _p7_gemini_key():
        _rows, _err = _p7_gemini_rows(data_url, _prompt)
    else:
        _key = None
        try:
            _key = st.secrets.get("ANTHROPIC_API_KEY")
        except Exception:
            _key = None
        _key = _key or os.environ.get("ANTHROPIC_API_KEY")
        if not _key:
            return None, "फॉर्म की फोटो पढ़ने के लिए Streamlit Secrets में GEMINI_API_KEY (free, aistudio.google.com) या ANTHROPIC_API_KEY जोड़ें।"
        try:
            import anthropic
        except Exception:
            return None, "'anthropic' package install नहीं है — requirements.txt में anthropic जोड़ें।"
        _m = re.match(r"data:(image/[A-Za-z0-9.+-]+);base64,(.*)", str(data_url), re.S)
        if not _m:
            return None, "Image पढ़ने लायक format में नहीं मिली।"
        try:
            _resp = anthropic.Anthropic(api_key=_key).messages.create(
                model=F7_OCR_MODEL, max_tokens=4000,
                messages=[{"role": "user", "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": _m.group(1), "data": _m.group(2)}},
                    {"type": "text", "text": _prompt}]}])
            _txt = "".join(getattr(_b, "text", "") for _b in _resp.content if getattr(_b, "type", "") == "text")
            _a, _z = _txt.find("{"), _txt.rfind("}")
            if _a < 0 or _z <= _a:
                return None, "Image से फॉर्म नहीं पढ़ा जा सका।"
            _rows = list(json.loads(_txt[_a:_z + 1]).get("rows", []))
        except Exception as _e:
            return None, f"Image पढ़ने में समस्या: {_e}"
    if _err or not _rows:
        return None, _err or "Image से फॉर्म नहीं पढ़ा जा सका।"
    _r = _rows[0] if isinstance(_rows[0], dict) else {}
    _out = {c: str(_r.get(c, "") or "").strip() for c in P2_OCR_FIELDS}
    _out["Applied Certificate Course"], _out["Duration"] = p1_default_course_duration(_out.get("Applied Certificate Course"), _out.get("Duration"))
    _out = {"Photo": p2_crop_applicant_photo(data_url, _r.get("Photo Box") or []), **_out}   # form me se applicant ki photo
    _out["Applicant Name (English)"] = _out["Applicant Name (English)"].upper()
    _out["Applicant Name (Hindi)"] = p2_clean_hindi(_out["Applicant Name (Hindi)"])
    _out["Mobile No."] = re.sub(r"\D", "", _out["Mobile No."])[-10:] if _out["Mobile No."] else ""
    if not _out["Last Exam Percentage"]:
        try:
            _out["Last Exam Percentage"] = f"{float(_out['Last Exam Marks Obtained']) / float(_out['Last Exam Marks Total']) * 100:.2f}"
        except Exception:
            pass
    # Percentage hamesha "xx.xx%" format me (photo se bina % ke aaye to % jod do)
    _pc = _out["Last Exam Percentage"].replace("%", "").strip()
    if re.fullmatch(r"\d+(\.\d+)?", _pc):
        _out["Last Exam Percentage"] = f"{float(_pc):.2f}%"
    return _out, None


def find_logo_uri(*words):
    """Repo/app folder me jis file ke naam me diye gaye sabhi words (aur 'logo') ho (jaise 'college logo.png') use data-URI banakar deta hai.
    Na mile to "" (tab caller fallback use karta hai)."""
    import base64 as _b64
    _dirs = []
    try:
        _dirs.append(os.path.dirname(os.path.abspath(__file__)))
    except Exception:
        pass
    _dirs.append(os.getcwd())
    _seen = set()
    for _d in _dirs:
        if _d in _seen or not os.path.isdir(_d):
            continue
        _seen.add(_d)
        for _f in sorted(os.listdir(_d)):
            _low = _f.lower()
            _ext = os.path.splitext(_low)[1]
            if "logo" in _low and all(_w in _low for _w in words) and _ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                try:
                    with open(os.path.join(_d, _f), "rb") as _fh:
                        _mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}[_ext]
                        return f"data:{_mime};base64," + _b64.b64encode(_fh.read()).decode()
                except Exception:
                    continue
    return ""


def find_college_logo_uri():
    return find_logo_uri("college")

def find_short_term_logo_uri():
    return find_logo_uri("short") or find_logo_uri("stcc") or find_logo_uri("krgc")

def p3_print_photo_tag(photo_val):
    """Print / PDF ke liye chhoti photo (<img>). 7:9 ke safed frame me poori photo - na kategi, na khinchegi."""
    _raw = p3_photo_bytes(photo_val)
    if _raw:
        try:
            from PIL import Image, ImageOps
            _im = ImageOps.exif_transpose(Image.open(io.BytesIO(_raw))).convert("RGB")
            _im = ImageOps.pad(_im, (168, 216), color="white")
            _buf = io.BytesIO()
            _im.save(_buf, format="JPEG", quality=85)
            return f'<img class="stph" src="data:image/jpeg;base64,{base64.b64encode(_buf.getvalue()).decode()}">'
        except Exception:
            pass
    return '<div class="stph none">फोटो<br>नहीं</div>'


def p3_build_report_pages(df_view, cols, logo_uri="", right_logo_uri="", fs_override=None, show_photo=False, sign_cfg=None, autofit=None):
    """P3 ki list ke liye saaf A4-landscape report (HTML pages).
    - Text wrap hota hai (shabd beech se nahi katte).
    - Agar columns zyada hain to unhe kai "hisso" me baant diya jata hai; har hisse me Form No. + Naam saath rehta hai,
      taaki har page par saari details padhne layak size me aayein.
    - Har page par header + table header + footer (Part / Page x of y); aakhri page par signature line."""
    import math as _math
    _esc = _html_escape_lib.escape
    PAGE_H, HEAD_H, FOOT_H, PAD = 728, 132, 26, 12
    CAP = PAGE_H - HEAD_H - FOOT_H - PAD          # table ke liye bachi hui height (px)
    SIGN_H = 68
    LINE_H, CELL_PAD = 14, 10
    SNO_W = 46
    PHOTO_W = 70 if show_photo else 0
    PHOTO_ROW_H = 83 if show_photo else 0           # photo (72px) + cell padding
    TOTAL_W = 1062 - SNO_W - PHOTO_W
    CH = 6.9                                       # ek akshar ka andaza (px) — Hindi/English dono ke liye surakshit
    # PDF/Print me ye columns nahi aate (Excel me rehte hain)
    cols = [c for c in cols if c not in ("Entry Timestamp", "Place", "Form Date", "Photo", "Department")]
    # Course / Session / Duration header me likhe jate hain; sirf tab table me rakhte hain jab list me ek se zyada alag-alag value ho
    def _uniq(col):
        if col not in df_view.columns:
            return []
        seen = []
        for v in df_view[col].astype(str).str.strip():
            if v and v.lower() != "nan" and v not in seen:
                seen.append(v)
        return seen
    _course_u, _sess_u, _dur_u = _uniq("Applied Certificate Course"), _uniq("Session"), _uniq("Duration")
    # 🏢 Department: table me nahi, college ke naam ke neeche "Organized by :- ..." (us course ke page par)
    _org_v = p3_dept_for(sign_cfg, _course_u[0] if len(_course_u) == 1 else "")
    _org_u = [_org_v] if _org_v else []
    _org_extra = 16 if _org_u else 0
    CAP -= _org_extra
    _sg_pre = p3_sign_for(sign_cfg, _course_u[0] if len(_course_u) == 1 else "")
    if any(x.get("img") for x in _sg_pre):
        SIGN_H = 44 + round(72 * max(p3_sign_size_val(x.get("size")) for x in _sg_pre if x.get("img")) / 100)                                 # sign ki photo (bada size) ke liye zyada jagah
    # 🟢 Course / Duration khali ho to header me default dikhao (blank box nahi)
    if not _course_u:
        _course_u = [P1_DEFAULT_COURSE]
    if not _dur_u:
        _dur_u = [P1_DEFAULT_DURATION]
    for _col, _u in (("Applied Certificate Course", _course_u), ("Session", _sess_u), ("Duration", _dur_u)):
        if _col in cols and len(_u) <= 1:
            cols.remove(_col)
    def _join(u):
        return ", ".join(u[:3]) + (f" +{len(u) - 3} और" if len(u) > 3 else "")
    _chip_l = f'<div class="chip"><span>सत्र / Session</span><b>{_esc(_join(_sess_u))}</b></div>' if _sess_u else '<div class="chip empty"></div>'
    _chip_r = f'<div class="chip"><span>अवधि / Duration</span><b>{_esc(_join(_dur_u))}</b></div>' if _dur_u else '<div class="chip empty"></div>'
    _crs_mid = (f'<div class="crsbox"><span>सर्टिफिकेट कोर्स / Certificate Course</span><b>{_esc(_join(_course_u))}</b></div>'
                if _course_u else '<div class="crsbox"></div>')
    strip_html = f'<div class="strip">{_chip_l}{_crs_mid}{_chip_r}</div>'
    if not cols:
        cols = ["Form No."]
    # 👩‍🎓 Naam + Pita + Mata ko ek hi column "Student Details" me jodo:
    #    PRATAP (English, bold) / प्रताप (Hindi, bold) / पिता: नाम - काम (Govt) / माता: नाम - काम (Govt)
    _STU = "Student Details"
    _merge = ("Applicant Name (English)", "Applicant Name (Hindi)", "Father Name", "Father Occupation", "Father Occupation Type",
              "Mother Name", "Mother Occupation", "Mother Occupation Type")
    _hit = [c for c in cols if c in _merge]
    rows_html = {}
    if _hit:
        _pos = min(cols.index(c) for c in _hit)
        cols = [c for c in cols if c not in _merge]
        cols.insert(_pos, _STU)
    # 📝 Last exam ke saare columns (Year, Class, Obtained, Total, Percentage) ek hi column "Last Exam" me
    _LEX = "Last Exam"
    _lex_merge = ("Last Exam Year", "Last Exam Class", "Last Exam Marks Obtained", "Last Exam Marks Total", "Last Exam Percentage")
    _hit2 = [c for c in cols if c in _lex_merge]
    if _hit2:
        _pos2 = min(cols.index(c) for c in _hit2)
        cols = [c for c in cols if c not in _lex_merge]
        cols.insert(_pos2, _LEX)
    def _g(i, col):
        return str(df_view[col].iloc[i]).strip() if col in df_view.columns and str(df_view[col].iloc[i]).strip().lower() != "nan" else ""
    def _parent(i, label, nm, oc, tp):
        """(plain, html): 'पिता नाम - Ram - Teacher (Govt)' — Govt/Non Govt bracket me."""
        n, o, t = _g(i, nm), _g(i, oc), _g(i, tp)
        if not (n or o or t):
            return "", ""
        body = " - ".join([x for x in (n, o) if x])
        plain = f"{label} - {body}" + (f" ({t})" if t else "")
        html_ = f"<span class='lb'>{_esc(label)} -</span> {_esc(body)}" + (f" <span class='tp'>({_esc(t)})</span>" if t else "")
        return plain, html_
    # 📞 Mobile No. wale column me hi Email aur Address bhi (upar-neeche)
    _CON = "Mob. No. / Email / Address"
    if "Mobile No." in cols:
        _pos3 = cols.index("Mobile No.")
        cols[_pos3] = _CON
        cols = [c for c in cols if c not in ("Email ID", "Permanent Address")]
    rows_all = {}
    for c in cols:
        if c == _STU:
            plain, html_c = [], []
            for i in range(len(df_view)):
                en, hi = _g(i, "Applicant Name (English)"), _g(i, "Applicant Name (Hindi)")
                fa_p, fa_h = _parent(i, "पिता नाम", "Father Name", "Father Occupation", "Father Occupation Type")
                mo_p, mo_h = _parent(i, "माता नाम", "Mother Name", "Mother Occupation", "Mother Occupation Type")
                name_p = en + (f" ({hi})" if hi and en else hi)
                name_h = (f"<span class='en'>{_esc(en)}</span>" if en else "") + (f" <span class='hi'>({_esc(hi)})</span>" if hi and en else (f"<span class='hi'>{_esc(hi)}</span>" if hi else ""))
                plain.append("\n".join([x for x in (name_p, fa_p, mo_p) if x]))
                parts = []
                if name_h: parts.append(f"<div class='nm'>{name_h}</div>")
                if fa_h: parts.append(f"<div class='pr'>{fa_h}</div>")
                if mo_h: parts.append(f"<div class='pr'>{mo_h}</div>")
                html_c.append("".join(parts))
            rows_all[c], rows_html[c] = plain, html_c
        elif c == _CON:
            plain, html_c = [], []
            for i in range(len(df_view)):
                vals = [_g(i, "Mobile No."), _g(i, "Email ID"), _g(i, "Permanent Address")]
                plain.append("\n".join([x for x in vals if x]))
                html_c.append("".join(f"<div style='overflow-wrap:anywhere;'>{_esc(x)}</div>" for x in vals if x))
            rows_all[c], rows_html[c] = plain, html_c
        elif c == _LEX:
            plain, html_c = [], []
            for i in range(len(df_view)):
                yr, cl = _g(i, "Last Exam Year"), _g(i, "Last Exam Class")
                ob, tt, pc = _g(i, "Last Exam Marks Obtained"), _g(i, "Last Exam Marks Total"), _g(i, "Last Exam Percentage")
                l1 = " · ".join([x for x in (cl, yr) if x])
                l2 = (f"{ob} / {tt}" if (ob and tt) else (ob or tt))
                pl = [x for x in (l1, (f"अंक {l2}" if l2 else ""), (f"{pc}" if pc else "")) if x]
                plain.append("\n".join(pl))
                ph = []
                if l1: ph.append(f"<div class='le1'>{_esc(l1)}</div>")
                if l2: ph.append(f"<div class='le2'><span class='lb'>अंक</span> {_esc(l2)}</div>")
                if pc: ph.append(f"<div class='le3'>{_esc(pc)}</div>")
                html_c.append("".join(ph))
            rows_all[c], rows_html[c] = plain, html_c
        else:
            rows_all[c] = [str(v) for v in df_view[c].tolist()]
            rows_html[c] = [_esc(v) for v in rows_all[c]]
    n_rows = len(df_view)

    def _want(c):                                  # column ki pasand ki chaudai (px)
        longest = max([len(v) for v in rows_all[c]] + [0])
        longest_word = max([len(w) for w in c.split()] + [3])
        need_min = longest_word * CH + 14          # sabse lamba shabd na kate
        for v in rows_all[c]:
            for w in v.split():
                need_min = max(need_min, min(len(w), 36) * CH + 14)
        ideal = min(longest, 34) * CH + 14
        return max(need_min, min(ideal, 260)), need_min

    anchors = [c for c in ("Form No.", "Student Details", "Applicant Name (English)") if c in cols]
    if not anchors:
        anchors = cols[:1]
    rest = [c for c in cols if c not in anchors]
    groups = [rest]          # columns kabhi alag-alag part me nahi bantte — sab ek hi table me
    n_groups = len(groups)

    def _lines(text, w):
        cpl = max(int((w - 12) / CH), 2)
        total = 0
        for part in str(text).split("\n"):
            line, cnt = 0, 1
            for word in part.split(" "):
                wl = len(word)
                if line == 0:
                    line = wl
                elif line + 1 + wl <= cpl:
                    line += 1 + wl
                else:
                    cnt += 1; line = wl
                if wl > cpl:
                    cnt += _math.ceil(wl / cpl) - 1
            total += cnt
        return max(1, total)

    # har hisse ke liye pages banao — pehle poori list EK page me fit karne ki koshish (font chhota karte hue)
    built = []   # (group_cols, widths, pages(list of row index lists), head_h, row_h)
    FS_STEPS = [10.5, 10, 9.5, 9, 8.5, 8, 7.5, 7, 6.5]
    if show_photo and n_rows * PHOTO_ROW_H + SIGN_H > CAP:
        FS_STEPS = [9]                               # ek page me aana mumkin nahi, to font bekar me chhota na karo
    if fs_override:
        FS_STEPS = [fs_override]
    fs = FS_STEPS[0]
    for g in groups:
        gcols = anchors + g
        for fs in FS_STEPS:
            CH = fs * 0.60
            LINE_H = round(fs * 1.33)
            CELL_PAD = round(fs * 0.95)
            want = [_want(c)[0] for c in gcols]
            scale = TOTAL_W / sum(want)
            widths = [w * scale for w in want] if scale >= 1 else [_want(c)[1] * (TOTAL_W / sum(_want(x)[1] for x in gcols)) for c in gcols]
            if (st.session_state.get("p3_autofit", False) if autofit is None else autofit):
                # ↔️ Autofit: har column ki chaudai uske data ki sabse lambi line ke hisab se
                nat = [min(max(len(x) for v in [c] + rows_all[c] for x in str(v).split("\n")) * CH + 16, 300) for c in gcols]
                widths = [w * TOTAL_W / sum(nat) for w in nat]
            head_h = max(_lines(c, widths[j]) for j, c in enumerate(gcols)) * LINE_H + CELL_PAD + 2
            row_h = [max(_lines(rows_all[c][i], widths[j]) for j, c in enumerate(gcols)) * LINE_H + CELL_PAD for i in range(n_rows)]
            row_h = [max(h, PHOTO_ROW_H) for h in row_h]
            if head_h + sum(row_h) + SIGN_H <= CAP:
                break                                 # sab ek page me aa gaya
        pages, cp, used = [], [], head_h
        for i, h in enumerate(row_h):
            if cp and used + h > CAP:
                pages.append(cp); cp, used = [], head_h
            cp.append(i); used += h
        if cp:
            pages.append(cp)
        if not pages:
            pages = [[]]
        built.append((gcols, widths, pages, head_h, row_h))
    # aakhri hisse ke aakhri page par signature ki jagah chahiye
    gcols, widths, pages, head_h, row_h = built[-1]
    if len(pages) > 1:
        # rows kai pages me jaa rahi hon aur aakhri page par signature ki jagah na bache -> pichhle page ki aakhri row(s) aage le aao
        while len(pages[-2]) > 1 and head_h + sum(row_h[i] for i in pages[-1]) + SIGN_H > CAP:
            pages[-1].insert(0, pages[-2].pop())
    n_pages = sum(len(bg[2]) for bg in built)
    _org_html = f'<div class="org">Organized by :- {_esc(_join(_org_u))}</div>' if _org_u else ""
    now = pd.Timestamp.now().strftime("%d/%m/%Y %H:%M")
    logo_html = f'<img class="logo" src="{logo_uri}">' if logo_uri else '<div class="logo ph">🏛️</div>'
    right_logo_html = f'<img class="logo" src="{right_logo_uri}">' if right_logo_uri else '<div class="logo" style="border:none"></div>'
    photos = []
    if show_photo:
        photos = [p3_print_photo_tag(df_view["Photo"].iloc[i] if "Photo" in df_view.columns else "") for i in range(n_rows)]
    out, pno = [], 0
    for gi, (gcols, widths, pages, head_h, row_h) in enumerate(built):
        colgroup = f'<col style="width:{SNO_W}px">' + (f'<col style="width:{PHOTO_W}px">' if show_photo else "") + "".join(f'<col style="width:{w:.1f}px">' for w in widths)
        thead = "<thead><tr><th class='c'>S.No.</th>" + ("<th class='c'>फोटो</th>" if show_photo else "") + "".join(f"<th>{_esc('विद्यार्थी / Student (नाम · पिता · माता)' if c == _STU else ('पिछली परीक्षा / Last Exam' if c == _LEX else c))}</th>" for c in gcols) + "</tr></thead>"
        for pi, idxs in enumerate(pages):
            pno += 1
            body = "".join(
                "<tr><td class='c'>" + str(i + 1) + "</td>" + (f"<td>{photos[i]}</td>" if show_photo else "") + "".join(f"<td>{rows_html[c][i]}</td>" for c in gcols) + "</tr>" for i in idxs
            )
            table = f'<table><colgroup>{colgroup}</colgroup>{thead}<tbody>{body}</tbody></table>' if idxs else ""
            sign = ""
            if pno == n_pages:
                _sg = p3_sign_for(sign_cfg, _course_u[0] if len(_course_u) == 1 else "")
                sign = f'<div class="sign" style="justify-content:{"flex-end" if len(_sg) == 1 else "space-between"}">' + "".join(
                    f'<div class="sgc" style="width:{270 if len(_sg) <= 3 else int(960 / len(_sg))}px">' + (f'<img class="sgi" src="{p3_sign_trim(x["img"], x.get("rot"))}" style="height:{round(72 * p3_sign_size_val(x.get("size")) / 100)}px;max-width:{round(200 * p3_sign_size_val(x.get("size")) / 100)}px">' if x.get("img") else '') + '<div class="sgl">' + (f'<b class="sgn">{_esc(x["name"])}</b>' if x["name"] else '') + f'<span class="sgd">{_esc(x["designation"])}</span></div></div>'
                    for x in _sg) + '</div>'

            part = f" — Part {gi + 1} of {n_groups}" if n_groups > 1 else ""
            out.append(
                f'<div class="pg">'
                f'<div class="hd">{logo_html}<div class="ttl">'
                f'<div class="hi">शासकीय कमलाराजा कन्या स्नातकोत्तर स्वशासी महाविद्यालय ग्वालियर (म.प्र.)</div>'
                f'<div class="en">Govt. Kamla Raja Girls Post Graduate Autonomous College, Gwalior (M.P.)</div>'
                f'{_org_html}'
                f'<div class="sub">Short Term Vocational / Skill Based Certificate Course — Admission Form Entries</div></div>'
                f'{right_logo_html}</div>'
                f'{strip_html}'
                f'<div class="bd">{table}</div>{sign}'
                f'<div class="ft"><span>Admission Form Entries{part} &nbsp;•&nbsp; कुल / Total: {n_rows} &nbsp;•&nbsp; {now}</span><span>Page {pno} of {n_pages}</span></div>'
                f'</div>'
            )
    css = """
 *{box-sizing:border-box;}
 .pg{width:1062px;height:%dpx;position:relative;background:#fff;color:#111;overflow:hidden;
     font-family:Arial,'Segoe UI',Roboto,'Noto Sans Devanagari','Nirmala UI','Mangal',sans-serif;page-break-after:always;break-after:page;}
 .pg:last-child{page-break-after:auto;break-after:auto;}
 .hd{height:84px;display:flex;align-items:center;gap:14px;padding:4px 4px 6px 4px;}
 .logo{width:68px;height:68px;object-fit:contain;flex-shrink:0;border-radius:10px;border:1.5px solid #C9973F;background:#fff;}
 .logo.ph{display:flex;align-items:center;justify-content:center;font-size:30px;}
 .ttl{flex:1;text-align:center;}
 .hi{font-size:17px;font-weight:700;color:#0F2A4A;line-height:1.25;}
 .en{font-size:12.5px;font-weight:700;color:#A97A25;margin-top:1px;}
 .sub{font-size:11px;color:#555;margin-top:3px;}
 .strip{height:40px;margin-top:2px;display:flex;align-items:stretch;gap:10px;}
 .chip{width:190px;border:1px solid #E3D2A8;background:#FBF6E9;border-radius:8px;display:flex;flex-direction:column;justify-content:center;align-items:center;line-height:1.25;}
 .chip.empty{visibility:hidden;}
 .chip span{font-size:9.5px;color:#8A6A24;}
 .chip b{font-size:13px;color:#0F2A4A;}
 .crsbox{flex:1;border-radius:8px;background:linear-gradient(90deg,#0F2A4A,#1B4170);display:flex;flex-direction:column;justify-content:center;align-items:center;line-height:1.25;box-shadow:0 1px 0 #C9973F;}
 .crsbox span{font-size:9.5px;color:#E9C989;}
 .crsbox b{font-size:16px;color:#fff;}
 .bd{padding-top:10px;}
 table{border-collapse:separate;border-spacing:0;width:100%%;table-layout:fixed;font-size:%.1fpx;line-height:%dpx;border:1px solid #C9D3E0;border-radius:6px;overflow:hidden;}
 th{background:#0F2A4A;color:#fff;font-weight:700;text-align:left;padding:5px 6px;border-right:1px solid #2A4A74;border-bottom:2px solid #C9973F;vertical-align:middle;white-space:normal;word-break:normal;overflow-wrap:normal;}
 td{padding:5px 6px;border-right:1px solid #DDE4EE;border-bottom:1px solid #DDE4EE;vertical-align:top;white-space:normal;word-break:normal;overflow-wrap:normal;}
 th:last-child,td:last-child{border-right:none;}
 .nm{font-size:%.1fpx;color:#0F2A4A;}
 .nm .en{font-weight:700;font-size:%.1fpx;color:#0F2A4A;margin:0;}
 .nm .hi{font-weight:700;font-size:%.1fpx;color:#333;line-height:inherit;}
 .pr{color:#222;margin-top:1px;}
 .le1{font-weight:700;color:#0F2A4A;}
 .le2{color:#222;margin-top:1px;}
 .le2 .lb{color:#8A6A24;font-weight:700;}
 .le3{display:inline-block;margin-top:2px;padding:0 6px;border-radius:9px;background:#E8F0FA;color:#0F2A4A;font-weight:700;border:1px solid #C5D5EA;}
 .pr .lb{color:#8A6A24;font-weight:700;}
 .pr .tp{color:#0F2A4A;font-weight:700;}
 tbody tr:nth-child(even) td{background:#F6F8FC;}
 th.c,td.c{text-align:center;}
 .sign{position:absolute;left:0;right:0;bottom:%dpx;display:flex;justify-content:space-between;padding:0 30px;font-size:11px;color:#333;}
 .sign .sgc{width:270px;text-align:center;line-height:1.3;}
 .sign .sgl{border-top:1px solid #333;padding-top:4px;}
 .sign .sgi{display:block;margin:0 auto 2px auto;height:72px;max-width:200px;object-fit:contain;}
 .sign .sgn{display:block;font-size:12px;color:#0F2A4A;}
 .sign .sgd{display:block;font-size:10.5px;color:#444;}
 .ft{position:absolute;left:0;right:0;bottom:0;height:%dpx;border-top:1px solid #C9D3E0;display:flex;justify-content:space-between;align-items:center;font-size:10px;color:#666;padding:0 4px;}
""" % (PAGE_H, fs, LINE_H, fs + 1, fs + 1, fs + 1, FOOT_H + 6, FOOT_H)
    css = css.replace(".hd{height:84px;", f".hd{{height:{84 + _org_extra}px;")
    css += ".org{font-size:11.5px;font-weight:700;color:#0F2A4A;margin-top:1px;}\n"
    if show_photo:
        css += """
  .stph{display:block;width:56px;height:72px;margin:0 auto;border:1px solid #C9D3E0;background:#fff;}
  .stph.none{font-size:9px;color:#999;text-align:center;padding-top:22px;line-height:13px;}
"""
    return css, "".join(out)

def p3_build_report_pages_grouped(df_view, cols, logo_uri="", right_logo_uri="", show_photo=False, sign_cfg=None, autofit=None):
    """Session alag ho ya Course alag ho to uske liye alag page(s) banata hai.
    Har (Course, Session) group ke apne header chips, apni S.No., apna Total aur aakhri page par apni signature line hoti hai.
    Page number poori report me 1..N chalta hai. Return: (css, pages_html, groups_info) — groups_info = [(course, session, count), ...]"""
    import re as _re
    _df = df_view.reset_index(drop=True)
    def _norm(v):
        v = str(v).strip()
        return "" if v.lower() == "nan" else v
    _cc = _df["Applied Certificate Course"].map(_norm) if "Applied Certificate Course" in _df.columns else pd.Series([""] * len(_df))
    _ss = _df["Session"].map(_norm) if "Session" in _df.columns else pd.Series([""] * len(_df))
    _keys = list(zip(_cc.str.casefold().str.replace(r"\s+", " ", regex=True), _ss.str.casefold().str.replace(r"\s+", " ", regex=True)))
    _order = sorted(set(_keys))                       # pehle Course (A→Z), phir Session
    _groups = [[i for i, k in enumerate(_keys) if k == ko] for ko in _order]
    if len(_groups) <= 1:
        _css, _pg = p3_build_report_pages(_df, cols, logo_uri, right_logo_uri, show_photo=show_photo, sign_cfg=sign_cfg, autofit=autofit)
        return _css, _pg, [(_cc.iloc[0] if len(_cc) else "", _ss.iloc[0] if len(_ss) else "", len(_df))]

    def _fs_of(css):
        _m = _re.search(r"table\{[^}]*font-size:([\d.]+)px", css)
        return float(_m.group(1)) if _m else None
    # pass 1: har group ka font-size nikalo; poori report me CSS ek hi hai, isliye sabse chhota font sab par lagao
    _fs_all = [_fs_of(p3_build_report_pages(_df.iloc[g].reset_index(drop=True), cols, logo_uri, right_logo_uri, show_photo=show_photo, autofit=autofit)[0]) for g in _groups]
    _fs_all = [f for f in _fs_all if f]
    _fs_use = min(_fs_all) if _fs_all else None
    css_out, parts, info = "", [], []
    for g in _groups:
        _sub = _df.iloc[g].reset_index(drop=True)
        for _col, _ser in (("Applied Certificate Course", _cc), ("Session", _ss)):
            if _col in _sub.columns:
                _sub[_col] = _ser.iloc[g[0]]          # spelling / space ka farak ho to ek hi naam header me aaye
        css_out, _pg = p3_build_report_pages(_sub, cols, logo_uri, right_logo_uri, fs_override=_fs_use, show_photo=show_photo, sign_cfg=sign_cfg, autofit=autofit)
        parts.append(_pg)
        info.append((_cc.iloc[g[0]], _ss.iloc[g[0]], len(g)))
    _html = "".join(parts)
    _total = len(_re.findall(r"<span>Page \d+ of \d+</span>", _html))
    _n = [0]
    def _renum(_m):
        _n[0] += 1
        return f"<span>Page {_n[0]} of {_total}</span>"
    _html = _re.sub(r"<span>Page \d+ of \d+</span>", _renum, _html)
    return css_out, _html, info


P8_DEFAULT_PRINT_COLS = ["Form No.", "Applicant Name (English)", "Applicant Name (Hindi)",
                         "Father Name", "Father Occupation", "Father Occupation Type",
                         "Mother Name", "Mother Occupation", "Mother Occupation Type",
                         "Last Exam Year", "Last Exam Class", "Last Exam Marks Obtained", "Last Exam Marks Total", "Last Exam Percentage",
                         "Category", "Date of Birth", "Mobile No."]


def p3_pdf_print_html(css, pages, fname):
    """📄 PDF डाउनलोड + 🖨️ Print buttons (P3 aur P8 dono me same)."""
    _t = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap" rel="stylesheet">
<style>
 body{margin:0;font-family:"Segoe UI",Arial,sans-serif;background:transparent;}
 .bar{display:flex;gap:16px;}
 .bar button{flex:1;height:46px;border:0;border-radius:10px;color:#fff;font-size:15px;font-weight:700;cursor:pointer;
   box-shadow:0 3px 8px rgba(0,0,0,.22);transition:all .15s;font-family:inherit;}
 .bar button:hover{filter:brightness(1.08);transform:translateY(-1px);}
 .bar button:disabled{opacity:.65;cursor:wait;}
 #pdfBtn{background:linear-gradient(135deg,#E04B4B,#B02A2A);}
 #prBtn{background:linear-gradient(135deg,#2F6FDB,#1B4A9C);}
 #area{position:absolute;left:-12000px;top:0;width:1062px;background:#fff;}
 __CSS__
 @media print{ .bar{display:none;} #area{position:static;width:auto;} @page{size:A4 landscape;margin:8mm;} }
</style>
<div class="bar">
  <button id="pdfBtn" onclick="mkpdf()">📄 PDF डाउनलोड</button>
  <button id="prBtn" onclick="window.print()">🖨️ Print</button>
</div>
<div id="area">__PAGES__</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js"></script>
<script>
async function mkpdf(){
  var b=document.getElementById('pdfBtn');
  if(!window.html2pdf){alert('PDF library load nahi hui (internet check karein). Tab tak Print -> Save as PDF use karein.');return;}
  b.disabled=true; b.textContent='⏳ बन रही है...';
  try{
    await document.fonts.load('400 14px "Noto Sans Devanagari"','अआइईकखगप्रताप');
    await document.fonts.load('700 14px "Noto Sans Devanagari"','अआइईकखगप्रताप');
    await document.fonts.ready;
  }catch(e){}
  var el=document.getElementById('area').cloneNode(true);
  el.removeAttribute('id');
  el.style.position='static'; el.style.left='0'; el.style.top='0'; el.style.width='1062px';
  el.style.background='#fff'; el.style.color='#000';
  html2pdf().set({margin:8,filename:'__FNAME__.pdf',image:{type:'jpeg',quality:0.98},
    html2canvas:{scale:2,scrollX:0,scrollY:0,windowWidth:1062},jsPDF:{unit:'mm',format:'a4',orientation:'landscape'},
    pagebreak:{mode:['css']}})
   .from(el).save().then(function(){b.disabled=false;b.textContent='📄 PDF डाउनलोड';});
}
</script>
"""
    return _t.replace("__CSS__", css).replace("__PAGES__", pages).replace("__FNAME__", fname)


def p3_preview_html(css, pages):
    _t = """
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap" rel="stylesheet">
<style>
 html,body{margin:0;padding:0;background:#E9EDF3;font-family:"Segoe UI",Arial,sans-serif;}
 #wrap{padding:10px 0;}
 #sheet{width:1062px;transform-origin:top left;background:#fff;box-shadow:0 2px 12px rgba(15,42,74,.25);}
 __CSS__
</style>
<div id="wrap"><div id="sheet">__PAGES__</div></div>
<script>
function fit(){
  var s=document.getElementById('sheet'), w=document.body.clientWidth-20;
  var k=Math.min(1, w/1062);
  s.style.transform='scale('+k+')';
  s.style.marginLeft='10px';
  document.getElementById('wrap').style.height=(s.offsetHeight*k+20)+'px';
}
window.addEventListener('load',fit); window.addEventListener('resize',fit);
if(document.fonts&&document.fonts.ready){document.fonts.ready.then(fit);}
setTimeout(fit,400);
</script>
"""
    return _t.replace("__CSS__", css).replace("__PAGES__", pages)


@st.cache_data(show_spinner=False)
def p8_photo_sign_list_html(df_view, cols, logo_uri, right_logo_uri, sign_cfg, autofit):
    """📷 Photo + Signature list (A4 Landscape) — P8 ki backup ZIP me ek alag .html file ke roop me jaati hai.
    Browser me kholkar 🖨️ Print (ya Save as PDF) kar sakte hain."""
    _d = df_view.copy()
    _d["Signature"] = ""
    _css, _pages, _info = p3_build_report_pages_grouped(_d, list(cols) + ["Signature"], logo_uri, right_logo_uri,
                                                        show_photo=True, sign_cfg=sign_cfg, autofit=autofit)
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'><title>Photo + Signature List</title>"
        "<link href='https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap' rel='stylesheet'>"
        "<style>body{margin:0;background:#E9EDF3;} .wrap{width:1062px;margin:0 auto;background:#fff;}"
        ".nobar{text-align:center;padding:10px;} .nobar button{padding:10px 26px;font-size:15px;font-weight:700;border:0;border-radius:8px;"
        "background:#2F6FDB;color:#fff;cursor:pointer;}"
        "@media print{body{background:#fff;} .nobar{display:none;} .wrap{width:auto;margin:0;} @page{size:A4 landscape;margin:8mm;}}"
        + _css + "</style></head><body>"
        "<div class='nobar'><button onclick='window.print()'>🖨️ Print / Save as PDF (A4 Landscape)</button></div>"
        "<div class='wrap'>" + _pages + "</div></body></html>"
    ).encode("utf-8")


# ==========================================================
# 💾 P8 BACKUP ZIP  (Master Excel + photos folder + sign_list folder)  &  ♻️ RESTORE
#   backup.zip
#   ├── master_database.xlsx                 (poora Master Database)
#   (koi CSV nahi — restore master_database.xlsx + photos/ + sign_list/ se hota hai)
#   ├── photos/<FormNo>_<NAME>.jpg           (sab students ki photo)
#   └── sign_list/
#       ├── signature_list.xlsx              (Course-wise Department / Designation / Name / Sign file)
#       ├── signatories.json                 (pad / naam / Department)
#       └── signatures/                      (upload ki hui sign ki photos)
# ZIP / Excel par koi password nahi — password sirf Download karne se pehle poocha jaata hai.
# ==========================================================
P8_BACKUP_PASSWORD = "15081999"
# Backup ki Master List ke columns (S.No. pehle aur Marks Obtained / Percentage / Grade aakhir me khud jud jaate hain)
P8_BACKUP_XLSX_COLS = [
    "Form No.", "Photo", "Applicant Name (English)", "Applicant Name (Hindi)",
    "Father Name", "Father Occupation", "Father Occupation Type",
    "Mother Name", "Mother Occupation", "Mother Occupation Type",
    "Session", "Category", "Class Studying",
    "Last Exam Year", "Last Exam Class", "Last Exam Marks Obtained", "Last Exam Marks Total", "Last Exam Percentage",
    "Applied Certificate Course", "Duration", "Date of Birth",
    "Permanent Address", "Mobile No.", "Email ID", "Form Date", "Place",
]


def _p8_img_ext(b):
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if b[:4] == b"RIFF":
        return "webp"
    return "jpg"


def _p8_safe(v, n=40):
    return re.sub(r"[^\w\-]+", "_", str(v or "").strip(), flags=re.U).strip("_")[:n] or "x"


def _p8_bytes_to_uri(b):
    _mime = {"png": "image/png", "webp": "image/webp", "jpg": "image/jpeg"}[_p8_img_ext(b)]
    return f"data:{_mime};base64," + base64.b64encode(b).decode()


def p8_sign_list_xlsx(pv, cfg):
    """Har Course ki ek alag sheet: S.No., Photo, Form No., Naam, Father, Signature (khali) + neeche 3 hastakshar (sign ke saath)."""
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XlImg
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from PIL import Image as PILImage
    wb = Workbook()
    wb.remove(wb.active)
    thin = Side(style="thin", color="999999")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    _crs = pv["Applied Certificate Course"].astype(str).str.strip().replace({"": P1_DEFAULT_COURSE, "nan": P1_DEFAULT_COURSE})
    used = set()

    def _xl_img(raw, w, h):
        im = PILImage.open(io.BytesIO(raw))
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
        else:
            im = im.convert("RGB")
        im.thumbnail((w * 2, h * 2))
        b = io.BytesIO()
        im.save(b, format="PNG" if im.mode == "RGBA" else "JPEG")
        b.seek(0)
        x = XlImg(b)
        x.width, x.height = w, h
        return x

    for course in sorted(set(_crs), key=lambda x: x.casefold()):
        sub = pv[_crs == course].copy()
        sub = p1_sort_entries(sub).reset_index(drop=True)
        base = re.sub(r"[\[\]:*?/\\]", " ", course).strip()[:28] or "Course"
        title, k = base, 2
        while title.casefold() in used:
            title = f"{base[:26]}_{k}"; k += 1
        used.add(title.casefold())
        ws = wb.create_sheet(title)
        widths = {"A": 6, "B": 13, "C": 12, "D": 28, "E": 24, "F": 24, "G": 28}
        for c, w in widths.items():
            ws.column_dimensions[c].width = w
        ws.merge_cells("A1:G1"); ws["A1"] = "शासकीय कमलाराजा कन्या स्नातकोत्तर स्वशासी महाविद्यालय ग्वालियर (म.प्र.)"
        ws.merge_cells("A2:G2"); ws["A2"] = "Govt. Kamla Raja Girls Post Graduate Autonomous College, Gwalior (M.P.)"
        _dept = p3_dept_for(cfg, course)
        r = 3
        if _dept:
            ws.merge_cells(f"A{r}:G{r}"); ws[f"A{r}"] = f"Organized by :- {_dept}"; r += 1
        _ses = ", ".join(dict.fromkeys([x for x in sub["Session"].astype(str).str.strip() if x and x.lower() != "nan"]))
        ws.merge_cells(f"A{r}:G{r}"); ws[f"A{r}"] = f"Course: {course}" + (f"   |   Session: {_ses}" if _ses else "") + f"   |   Total: {len(sub)}"
        for rr in range(1, r + 1):
            ws[f"A{rr}"].alignment = Alignment(horizontal="center", vertical="center")
            ws[f"A{rr}"].font = Font(bold=True, size=13 if rr == 1 else 11)
        r += 2
        heads = ["S.No.", "Photo", "Form No.", "Student Name (English)", "Student Name (Hindi)", "Father Name", "Signature"]
        for j, h in enumerate(heads, start=1):
            c = ws.cell(row=r, column=j, value=h)
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="0F2A4A")
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); c.border = box
        ws.freeze_panes = ws.cell(row=r + 1, column=1)
        r += 1
        for i, row in sub.iterrows():
            vals = [i + 1, "", row.get("Form No.", ""), row.get("Applicant Name (English)", ""),
                    row.get("Applicant Name (Hindi)", ""), row.get("Father Name", ""), ""]
            for j, v in enumerate(vals, start=1):
                c = ws.cell(row=r, column=j, value=v)
                c.border = box; c.alignment = Alignment(vertical="center", wrap_text=True, horizontal="center" if j in (1, 3) else "left")
            ws.row_dimensions[r].height = 72
            _raw = p3_photo_bytes(row.get("Photo", ""))
            if _raw:
                try:
                    ws.add_image(_xl_img(_raw, 56, 72), f"B{r}")
                except Exception:
                    pass
            r += 1
        r += 2
        _sg = p3_sign_for(cfg, course)
        for j, col in enumerate(("C", "E", "G")):
            x = _sg[j]
            ws.row_dimensions[r].height = 48
            _raw = p3_photo_bytes(x.get("img", ""))
            if _raw:
                try:
                    ws.add_image(_xl_img(_raw, 120, 44), f"{col}{r}")
                except Exception:
                    pass
            ws[f"{col}{r + 1}"] = x.get("name", ""); ws[f"{col}{r + 1}"].font = Font(bold=True)
            ws[f"{col}{r + 2}"] = x.get("designation", "")
            for rr in (r + 1, r + 2):
                ws[f"{col}{rr}"].alignment = Alignment(horizontal="center", wrap_text=True)
            ws[f"{col}{r + 1}"].border = Border(top=thin)
        ws.page_setup.orientation = "landscape"; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
    if not wb.sheetnames:
        wb.create_sheet("Sign List")
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def p8_ordered_view(master_df):
    """P8 ki list ka final order: Form No., Photo, naam (Eng, Hindi), Father, Mother, Session ... Place, Marks Obtained, Percentage, Grade."""
    pv = p15_build_p3_style_view(master_df)
    mk = [str(r.get("Marks Obtained", "")).strip() for r in master_df.fillna("").astype(str).to_dict(orient="records")]
    mk = ["" if x.lower() == "nan" else x for x in mk]
    out = pv[[c for c in P8_BACKUP_XLSX_COLS if c in pv.columns]].copy()
    _n = [p67_num(x) if x else None for x in mk]
    out["Marks Obtained"] = mk
    out["Percentage"] = ["" if x is None else p67_pct_text(x) for x in _n]
    out["Grade"] = ["" if x is None else p67_grade(x) for x in _n]
    return out


def p8_master_list_xlsx(pv, marks_by_form=None):
    """Backup ki Master List: P8 ki list jaisi (S.No., Photo, Form No., Session ... Naam Hindi/English, Father + detail, Mother + detail ...)
    aur Photo column me student ki photo Excel ke andar lagi hui."""
    from openpyxl import Workbook
    from openpyxl.drawing.image import Image as XlImg
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    from PIL import Image as PILImage
    marks_by_form = marks_by_form or {}
    cols = list(P8_BACKUP_XLSX_COLS)
    wb = Workbook()
    ws = wb.active
    ws.title = "Master Database"
    thin = Side(style="thin", color="999999")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    heads = ["S.No."] + cols + ["Marks Obtained", "Percentage", "Grade"]
    for j, h in enumerate(heads, start=1):
        c = ws.cell(row=1, column=j, value=h)
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="0F2A4A")
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); c.border = box
    ws.row_dimensions[1].height = 32
    ws.freeze_panes = "A2"
    _pj = heads.index("Photo") + 1

    def _xl_img(raw, w, h):
        im = PILImage.open(io.BytesIO(raw))
        im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
        im.thumbnail((w * 2, h * 2))
        b = io.BytesIO()
        im.save(b, format="PNG" if im.mode == "RGBA" else "JPEG")
        b.seek(0)
        x = XlImg(b)
        x.width, x.height = w, h
        return x

    for i, (_, row) in enumerate(pv.iterrows(), start=1):
        r = i + 1
        _mk = marks_by_form.get(str(row.get("Form No.", "")).strip(), "")
        _mkn = p67_num(_mk) if str(_mk).strip() else None
        _extra = {"Marks Obtained": _mk, "Percentage": p67_pct_text(_mkn) if _mkn is not None else "",
                  "Grade": p67_grade(_mkn) if _mkn is not None else ""}
        for j, h in enumerate(heads, start=1):
            v = i if h == "S.No." else ("" if h == "Photo" else (_extra[h] if h in _extra else row.get(h, "")))
            c = ws.cell(row=r, column=j, value=v)
            c.border = box
            c.alignment = Alignment(vertical="center", wrap_text=True, horizontal="center" if h in ("S.No.", "Photo", "Form No.") else "left")
        ws.row_dimensions[r].height = 72
        _raw = p3_photo_bytes(row.get("Photo", ""))
        if _raw:
            try:
                ws.add_image(_xl_img(_raw, 56, 72), f"{get_column_letter(_pj)}{r}")
            except Exception:
                pass
    for j, h in enumerate(heads, start=1):
        _w = {"S.No.": 6, "Photo": 11, "Form No.": 12, "Permanent Address": 36}.get(h)
        if _w is None:
            _mx = max([len(str(x)) for x in pv[h].astype(str).head(300)] + [len(h)]) if h in pv.columns else len(h) + 2
            _w = min(max(_mx + 2, 12), 34)
        ws.column_dimensions[get_column_letter(j)].width = _w
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def p8_build_backup_zip():
    """Poora backup ZIP (bina password) — bytes lautata hai."""
    import zipfile
    master = load_live_data().fillna("").astype(str)
    pv = p15_build_p3_style_view(master)
    cfg = p3_sign_load()
    stamp = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # 1) Master Excel (Photo ka text hatakar — photo alag folder me)
        _m = master.copy()
        if "Photo" in _m.columns:
            _m["Photo"] = ""
        # Master List = P8 jaisi list + photo Excel ke andar
        _mk_map = {p67_row_id(r): str(r.get("Marks Obtained", "")).strip() for r in master.to_dict(orient="records")}
        zf.writestr("master_database.xlsx", p8_master_list_xlsx(pv, _mk_map))
        # 3) photos folder
        _n_ph = 0
        for _, r in pv.iterrows():
            _fn = str(r.get("Form No.", "")).strip()
            _raw = p3_photo_bytes(r.get("Photo", ""))
            if _fn and _raw:
                zf.writestr(f"photos/{_p8_safe(_fn, 20)}_{_p8_safe(r.get('Applicant Name (English)', ''))}.{_p8_img_ext(_raw)}", _raw)
                _n_ph += 1
        # form ki poori photo, Form No. ke naam se
        for _, r in pv.iterrows():
            _fn = str(r.get("Form No.", "")).strip()
            if _fn and os.path.exists(scan_path(_fn)):
                zf.write(scan_path(_fn), f"form_scans/{_p8_safe(_fn, 20)}_{_p8_safe(r.get('Applicant Name (English)', ''))}.jpg")
        _ul = os.path.join(FORM_SCAN_DIR, "_unlinked")
        if os.path.isdir(_ul):
            for _n in sorted(os.listdir(_ul)):
                zf.write(os.path.join(_ul, _n), f"form_scans/_unlinked/{_n}")
        # 4) sign_list folder: Excel + signatures folder
        # (Student list nahi — sirf Signature List ki settings: Course / Department / Designation / Name / Sign file)
        _j = {"default": [], "courses": {}, "dept_default": cfg.get("dept_default", ""), "dept_courses": cfg.get("dept_courses", {}), "locked": bool(cfg.get("locked", False)), "backup_time": stamp}
        def _pack(lst, tag):
            out = []
            for i, x in enumerate(lst):
                d = {"designation": x.get("designation", ""), "name": x.get("name", ""), "img": "", "size": p3_sign_size_val(x.get("size")), "rot": p3_sign_rot_val(x.get("rot"))}
                _raw = p3_photo_bytes(x.get("img", ""))
                if _raw:
                    _fnm = f"{tag}_{i + 1}.{_p8_img_ext(_raw)}"
                    zf.writestr(f"sign_list/signatures/{_fnm}", _raw)
                    d["img"] = _fnm
                out.append(d)
            return out
        _j["default"] = _pack(cfg["default"], "default")
        for n, (cn, lst) in enumerate(cfg["courses"].items(), start=1):
            _j["courses"][cn] = _pack(lst, f"course{n}")
        zf.writestr("sign_list/signatories.json", json.dumps(_j, ensure_ascii=False, indent=2))
        # Signature List ka Excel (hastakshar: pad + naam + Department, har Course ke hisaab se)
        _rows = []
        for _d in _j["default"]:
            _rows.append({"Course": "Default (सभी Course)", "Department / Organized by": _j.get("dept_default", ""),
                          "Designation / पद": _d["designation"], "Name / नाम": _d["name"],
                          "Sign Photo": "हाँ" if _d["img"] else "नहीं", "Sign File": _d["img"]})
        for _cn, _lst in _j["courses"].items():
            for _d in _lst:
                _rows.append({"Course": _cn, "Department / Organized by": (_j.get("dept_courses") or {}).get(_cn, ""),
                              "Designation / पद": _d["designation"], "Name / नाम": _d["name"],
                              "Sign Photo": "हाँ" if _d["img"] else "नहीं", "Sign File": _d["img"]})
        _sdf = pd.DataFrame(_rows, columns=["Course", "Department / Organized by", "Designation / पद", "Name / नाम", "Sign Photo", "Sign File"])
        zf.writestr("sign_list/signature_list.xlsx", dataframe_to_excel_bytes(_sdf, "Signature List"))
    return buf.getvalue(), len(master), _n_ph


def p8_inspect_backup_zip(zbytes):
    """ZIP ki jaanch: (master rows, photos, signatures) — galat ZIP par Exception."""
    import zipfile
    zf = zipfile.ZipFile(io.BytesIO(zbytes))
    names = zf.namelist()
    if "master_database.xlsx" not in names:
        raise ValueError("ये P8 का Backup ZIP नहीं लग रहा (master_database.xlsx नहीं मिली)।")
    _df = pd.read_excel(io.BytesIO(zf.read("master_database.xlsx")), dtype=str).fillna("")
    return len(_df), len([n for n in names if n.startswith("photos/") and not n.endswith("/")]), \
        len([n for n in names if n.startswith("sign_list/signatures/") and not n.endswith("/")])


def p8_restore_backup_zip(zbytes):
    """Backup ZIP ka data wahin wapas save karta hai jaha se liya tha:
    Master Database (P8), P3 entries + photos, Signature List (sign / naam / Department)."""
    import zipfile
    zf = zipfile.ZipFile(io.BytesIO(zbytes))
    names = zf.namelist()
    _x = pd.read_excel(io.BytesIO(zf.read("master_database.xlsx")), dtype=str).fillna("")
    photos = {}
    for n in names:
        if n.startswith("photos/") and not n.endswith("/"):
            _stem = os.path.splitext(os.path.basename(n))[0]
            photos[_stem.split("_", 1)[0]] = _p8_bytes_to_uri(zf.read(n))
    # Excel (P8 jaisi list) se P3 form entries wapas banao
    _f = pd.DataFrame({c: (_x[c].astype(str).str.strip() if c in _x.columns else "") for c in P1_FORM_COLUMNS})
    _f["Form No."] = _f["Form No."].astype(str).str.strip()
    _f["Photo"] = [photos.get(str(v).strip(), "") for v in _f["Form No."]]
    _f = _f[_f["Form No."] != ""].reset_index(drop=True)
    _x = _x[_x["Form No."].astype(str).str.strip() != ""].reset_index(drop=True) if "Form No." in _x.columns else _x
    # 1) Master Database + photo (+ Marks Obtained)
    _m = pd.DataFrame([_p1_to_master_record(r) for r in _f.to_dict(orient="records")], columns=DEFAULT_COLUMNS).fillna("")
    for c in DEFAULT_COLUMNS:
        if c not in _m.columns:
            _m[c] = ""
    if "Marks Obtained" in _x.columns and len(_x) == len(_m):
        _m["Marks Obtained"] = _x["Marks Obtained"].astype(str).str.strip().replace({"nan": ""}).values
    _m["Photo"] = [photos.get(p67_row_id(r), "") for _, r in _m.iterrows()]
    save_live_data(_m)
    # 2) P3 entries + photo
    p1_form_save(_f[P1_FORM_COLUMNS])
    _n_forms = len(_f)
    # form ki photo wapas (purani files mitayi nahi jaati, same Form No. wali badal jaati hai)
    for n in names:
        if n.startswith("form_scans/") and n.endswith(".jpg"):
            _stem = os.path.splitext(os.path.basename(n))[0]
            _un = n.startswith("form_scans/_unlinked/")
            scan_store(_stem if _un else _stem.split("_", 1)[0], zf.read(n), "_unlinked" if _un else "")
    # 3) Signature list (sign images + naam + Department)
    _n_sg = 0
    if "sign_list/signatories.json" in names:
        _j = json.loads(zf.read("sign_list/signatories.json").decode("utf-8"))
        _cnt = [0]
        def _unpack(lst):
            out = []
            for x in (lst or []):
                _img = ""
                _p = f"sign_list/signatures/{x.get('img', '')}"
                if x.get("img") and _p in names:
                    _img = _p8_bytes_to_uri(zf.read(_p)); _cnt[0] += 1
                out.append({"designation": x.get("designation", ""), "name": x.get("name", ""), "img": _img, "size": x.get("size", 100), "rot": x.get("rot", 0)})
            return _p3_sign_norm(out)
        _cfg = {"default": _unpack(_j.get("default")),
                "courses": {k: _unpack(v) for k, v in (_j.get("courses") or {}).items()},
                "dept_default": _j.get("dept_default", ""), "dept_courses": _j.get("dept_courses", {}),
                "locked": bool(_j.get("locked", False))}
        p3_sign_save(_cfg)
        _n_sg = _cnt[0]
    return len(_m), len(photos), _n_forms, _n_sg


def _stc_clean_html(s):
    """Markdown ko HTML ko 'code block' samajhne se rokta hai: khali lines aur aage ki indentation hata deta hai."""
    return "\n".join(l.strip() for l in str(s).splitlines() if l.strip())


# 🔍 Logo par click karne se logo poori screen jitna bada ho jaata hai; dobara click (ya Esc) par pehle jaisa normal.
components.html("""
<script>
(function(){
  var P = window.parent, D = P.document;
  if (P.__stcLogoZoom) return;  P.__stcLogoZoom = true;
  var st = D.createElement('style');
  st.textContent = 'img[alt="logo"]{cursor:zoom-in !important;}' +
    '#stc-logo-zoom{position:fixed;inset:0;z-index:2147483647;background:rgba(8,16,30,.94);display:flex;align-items:center;justify-content:center;cursor:zoom-out;}' +
    '#stc-logo-zoom img{width:100vw;height:100vh;object-fit:contain;cursor:zoom-out !important;}';
  D.head.appendChild(st);
  function close(){ var o = D.getElementById('stc-logo-zoom'); if (o) o.remove(); }
  D.addEventListener('click', function(e){
    if (D.getElementById('stc-logo-zoom')) { close(); return; }
    var t = e.target;
    if (t && t.tagName === 'IMG' && t.getAttribute('alt') === 'logo') {
      var o = D.createElement('div'); o.id = 'stc-logo-zoom';
      var im = D.createElement('img'); im.src = t.src; o.appendChild(im);
      D.body.appendChild(o);
    }
  }, true);
  D.addEventListener('keydown', function(e){ if (e.key === 'Escape') close(); });
})();
</script>
""", height=0)


# ==========================================================
# 🛑स्टेप 5: सुरक्षित लॉगिन ऑथेंटिकेशन गेटवे (Bold Mantra & Shadow Border Added)
# ==========================================================
if st.session_state.user_role is None:
    show_header = st.session_state.pre_login_config.get("show_header_text", True)
    mantra = st.session_state.pre_login_config.get("header_mantra", "ॐ श्री गुरवे नमः")
    sys_title = st.session_state.pre_login_config.get("system_title", "Permanent Shared Live Database System")
    logo_file_path = st.session_state.pre_login_config.get("logo_path", "logo pratap.png")
    logo_w = st.session_state.pre_login_config.get("logo_width", 110)
    logo_h = st.session_state.pre_login_config.get("logo_height", 110)
    logo_fit = st.session_state.pre_login_config.get("logo_fit_mode", "contain")
    mantra_font_px = int(st.session_state.pre_login_config.get("header_mantra_font_size", 24))  # 🟢 FONT SIZE OPTION
    title_font_px = int(st.session_state.pre_login_config.get("header_title_font_size", 32))    # 🟢 FONT SIZE OPTION
    
    _stc_logo_uri = get_image_base64(logo_file_path)
    _stc_logo_html = (
        f"<img src='{_stc_logo_uri}' alt='logo' style='height:100%;width:auto;max-width:150px;display:block;'>"
        if _stc_logo_uri else "<span style='font-size:38px'>🎓</span>"
    )
    _stc_lw, _stc_lh = min(int(logo_w), 96), min(int(logo_h), 96)

    # 🎓 LOGIN: left = Short Term Course ka parichay, right = Secure login card
    _stc_left, _stc_right = st.columns([1.15, 0.85], gap="large")
    with _stc_left:
        st.markdown(_stc_clean_html(f"""
        <div class="stc-login-hero">
            <div class="stc-brand">
                <div class="stc-logo" style="height:{_stc_lh}px;min-width:{_stc_lh}px;">{_stc_logo_html}</div>
                <div>
                    {f'<p class="stc-mantra">{mantra}</p>' if show_header else ''}
                    <p class="stc-sys">{sys_title}</p>
                </div>
            </div>
            <h1 class="stc-h1">Short Term Certificate Course</h1>
            <p class="stc-sub">कम समय, पक्का हुनर। रोज़गारपरक और कौशल-आधारित प्रमाण-पत्र पाठ्यक्रम — आवेदन से परिणाम तक सब कुछ एक ही जगह।</p>

            <div class="stc-ticket">
                <div class="stc-ticket-main">
                    <div class="stc-ticket-tag">🎓 चालू पाठ्यक्रम</div>
                    <div class="stc-ticket-name">{P1_DEFAULT_COURSE}</div>
                    <div class="stc-ticket-chips">
                        <span>🛠️ कौशल-आधारित</span><span>🏅 प्रमाण-पत्र</span><span>💼 रोज़गारपरक</span>
                    </div>
                </div>
                <div class="stc-ticket-stub">
                    <div class="stc-ticket-num">{''.join(ch for ch in str(P1_DEFAULT_DURATION).split()[0] if ch.isdigit()) or P1_DEFAULT_DURATION}</div>
                    <div class="stc-ticket-unit">घंटे की अवधि</div>
                </div>
            </div>

            <div class="stc-journey">
                <div class="stc-j-title">पाठ्यक्रम की यात्रा</div>
                <div class="stc-j-row">
                    <div class="stc-j"><i>📝</i><b>आवेदन</b></div>
                    <div class="stc-j"><i>📋</i><b>उपस्थिति</b></div>
                    <div class="stc-j"><i>🧾</i><b>परीक्षा</b></div>
                    <div class="stc-j"><i>🧮</i><b>अंक</b></div>
                    <div class="stc-j"><i>🏆</i><b>परिणाम</b></div>
                </div>
            </div>
        </div>
        """), unsafe_allow_html=True)

    with _stc_right:
        _stc_card = st.container(key="stc_login_card")

        with _stc_card:
            st.markdown("""
                <h2 class="stc-card-title">स्वागत है 👋</h2>
                <p class="stc-card-sub">अपना खाता चुनें और पासवर्ड डालकर पैनल में प्रवेश करें।</p>
            """, unsafe_allow_html=True)

            user_list_options = list(st.session_state.credentials.keys())
            def get_lbl(uid): return st.session_state.credentials[uid].get("label", uid)
            user_input = st.selectbox("👤 यूज़र खाता (User ID)", options=user_list_options, format_func=get_lbl, key="stc_login_user")
            password_input = st.text_input("🔑 पासवर्ड", type="password", placeholder="अपना पासवर्ड यहाँ लिखें", key="stc_login_pass")

            if st.button("🔓 लॉगिन करें", type="primary", use_container_width=True, key="stc_login_btn"):
                if user_input in st.session_state.credentials and st.session_state.credentials[user_input]["password"] == password_input:
                    st.session_state.user_role = st.session_state.credentials[user_input]["role"]
                    st.session_state.logged_username = user_input
                    st.session_state.show_login_form = False
                    st.success("✅ क्रेडेंशियल स्वीकृत! पैनल में प्रवेश किया जा रहा है...")
                    st.rerun()
                else:
                    st.error("❌ पासवर्ड गलत है। कृपया दोबारा जाँचकर लिखें।")

            st.markdown('<div class="stc-secure"><i>●</i> कनेक्शन सुरक्षित है — केवल अधिकृत यूज़र ही प्रवेश कर सकते हैं।</div>', unsafe_allow_html=True)

    st.markdown('<div style="height:18px"></div>', unsafe_allow_html=True)
    # 📢 कॉलेज सूचना पटल (Official Notice Board)
    # 🟢 FIX: ab har line ke andar agar koi link (http/https/www) hai to use HTML-escape karne
    # ke baad clickable <a> tag me convert kar dete hain — Notice Board par click/touch karte hi
    # user seedhe us link ke page par (naye tab me) pahunch jaayega.
    formatted_notice = "".join([f"<p>{linkify_notice_line(line.strip())}</p>" for line in st.session_state.notice_text.split('\n') if line.strip()])
    st.markdown(f"""
        <div class="notice-board">
            <div class="notice-title">📢 सूचना पटल — Notice Board</div>
            {formatted_notice}
        </div>
    """, unsafe_allow_html=True)

    # ==========================================================
    # 📚 STUDENT SYLLABUS LOOKUP (बिना लॉगिन के, Desk Board पर ही)
    # P12 (Admin) me jo Subject + Year ke hisab se Syllabus File/Link
    # save ki jaati hai, wahi yahan student khud Subject aur Year
    # chunkar dekh/download kar sakta hai — koi login nahi chahiye.
    # ==========================================================
    _p_syllabus_data = load_syllabus_data()
    # 🟢 Fix: "__mode__" sirf Year/Semester mode yaad rakhne wali internal key hai (koi
    # asli Syllabus entry nahi) — isliye is akeli key ke aadhar par Subject ko "Syllabus
    # available" mat maano, warna khaali Subject bhi list me dikhne lagega.
    _p_syllabus_subjects = sorted([
        s for s, yrs in _p_syllabus_data.items()
        if any(k != "__mode__" for k in yrs)
    ])
    if _p_syllabus_subjects:
        st.markdown("""
            <div class="stc-sec-head">
                <div class="ic">📚</div>
                <div><h3>अपना Syllabus देखें</h3>
                <p>अपना कोर्स और वर्ष चुनें — Syllabus की फ़ाइल या लिंक तुरंत यहीं मिलेगी। लॉगिन की ज़रूरत नहीं।</p></div>
            </div>
        """, unsafe_allow_html=True)

        _p_col_subj, _p_col_year = st.columns(2)
        with _p_col_subj:
            _p_sel_subject = st.selectbox(
                "📘 अपना कोर्स / Subject चुनें",
                options=_p_syllabus_subjects,
                key="p_public_syllabus_subject_select"
            )
        with _p_col_year:
            # 🟢 नया: Subject ya to Year-wise (SYLLABUS_YEAR_OPTIONS) ya Semester-wise
            # (SYLLABUS_SEM_OPTIONS — जैसे PG के 2 Year = 4 Semester) मोड में सेव हुआ हो सकता
            # है, इसलिए दोनों लिस्ट में से जो भी इस Subject में असल में मौजूद हैं वही दिखाएँ।
            _p_subj_years_available = [
                y for y in (SYLLABUS_YEAR_OPTIONS + SYLLABUS_SEM_OPTIONS)
                if y in _p_syllabus_data.get(_p_sel_subject, {})
            ]
            if _p_subj_years_available:
                _p_sel_year = st.selectbox(
                    "🗓️ Year / Semester चुनें",
                    options=_p_subj_years_available,
                    key="p_public_syllabus_year_select"
                )
            else:
                _p_sel_year = None
                st.info("इस Subject के लिए अभी किसी भी Year/Semester की Syllabus उपलब्ध नहीं है।")

        if _p_sel_year:
            _p_result = _p_syllabus_data.get(_p_sel_subject, {}).get(_p_sel_year, {})
            if _p_result.get("type") == "file" and _p_result.get("value") and os.path.exists(_p_result["value"]):
                st.success(f"✅ **{_p_sel_subject} — {_p_sel_year}** की Syllabus मिल गई!")
                try:
                    with open(_p_result["value"], "rb") as _p_fh:
                        st.download_button(
                            "⬇️ Syllabus Download करें",
                            data=_p_fh.read(),
                            file_name=_p_result.get("file_name", os.path.basename(_p_result["value"])),
                            key="p_public_syllabus_download_btn",
                            use_container_width=True,
                            type="primary"
                        )
                except Exception:
                    st.error("⚠️ फ़ाइल पढ़ने में समस्या आई — कृपया एडमिन से संपर्क करें।")
            elif _p_result.get("type") == "link" and _p_result.get("value"):
                st.success(f"✅ **{_p_sel_subject} — {_p_sel_year}** की Syllabus मिल गई!")
                st.markdown(
                    f'<a href="{_p_result["value"]}" target="_blank" rel="noopener noreferrer" '
                    f'style="display:inline-block; padding:10px 18px; background:linear-gradient(135deg,#A97A25,#C9973F); color:white; '
                    f'border-radius:8px; text-decoration:none; font-weight:600; box-shadow:0 3px 10px rgba(201,151,63,0.35);">🔗 Syllabus खोलें (नए टैब में)</a>',
                    unsafe_allow_html=True
                )
            else:
                st.info("इस Subject/Year के लिए अभी Syllabus उपलब्ध नहीं है।")


# ==========================================================
# 🧭 स्टेप 6: पोस्ट-लॉगिन वर्कस्पेस और पैनल राउटिंग इंजन
# ==========================================================
else:
    role = st.session_state.user_role
    username = st.session_state.logged_username
    
    # 🏛️ Post-login: chhota brand header + session bar (logout ke saath)
    show_header = st.session_state.pre_login_config.get("show_header_text", True)
    mantra = st.session_state.pre_login_config.get("header_mantra", "ॐ श्री गुरवे नमः")
    sys_title = st.session_state.pre_login_config.get("system_title", "Permanent Shared Live Database System")
    logo_file_path = st.session_state.pre_login_config.get("logo_path", "logo pratap.png")
    logo_fit = st.session_state.pre_login_config.get("logo_fit_mode", "contain")

    if show_header:
        _stc_img = get_image_base64(logo_file_path)
        st.markdown(f"""
        <div class="print-hide" style="display:flex;align-items:center;gap:14px;margin:0 0 12px;">
            <div style="height:56px;min-width:56px;flex-shrink:0;border-radius:14px;overflow:hidden;background:#0B2240;border:2.5px solid #C9973F;
                        box-shadow:0 6px 16px rgba(15,42,74,.22);display:flex;align-items:center;justify-content:center;">
                {"<img alt='logo' src='" + _stc_img + "' style='height:100%;width:auto;max-width:110px;display:block;'>" if _stc_img else "<span style='font-size:26px'>🎓</span>"}
            </div>
            <div style="min-width:0;">
                <div style="font:700 13px 'Poppins','Noto Sans Devanagari',sans-serif;color:#A97A25;">{mantra}</div>
                <div style="font:700 20px 'Poppins','Noto Sans Devanagari',sans-serif;color:#0F2A4A;line-height:1.2;">{sys_title}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # 🚪 सक्रिय सत्र और लॉगआउट
    st.markdown('<div class="print-hide">', unsafe_allow_html=True)
    col_top1, col_top2 = st.columns([3, 1])
    with col_top1:
        st.markdown(
            f"""<div class="stc-session"><span class="dot"></span>
                <span>सक्रिय सत्र: <b>{username.upper()}</b></span>
                <span class="stc-chip">भूमिका · {role.replace('_',' ').upper()}</span></div>""",
            unsafe_allow_html=True,
        )
    with col_top2:
        if st.button("🔒 लॉगआउट", type="primary", use_container_width=True, key="stc_logout_btn"):
            st.session_state.user_role = None
            st.session_state.logged_username = None
            st.session_state.cce_foil_generated = False
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)

    allowed_panels = list(DEFAULT_PANELS.keys()) if role == "full_admin" else []

    active_tabs_names = [f"{p} : {get_panel_title(p)}" for p in allowed_panels if not st.session_state.get(f"hide_panel_{p}", False) or role == "full_admin"]
    
    if not active_tabs_names:
        st.warning("⚠️ वर्तमान में आपकी भूमिका के लिए कोई भी पैनल एक्टिव नहीं किया गया है।")
    else:
        _hidden_n = sum(1 for p in allowed_panels if st.session_state.get(f"hide_panel_{p}", False))
        _initial = (username[:1] or "U").upper()
        # 🖼️ Sidebar avatar me ab letter ki jagah Pratap logo (wahi logo jo header me lagta hai)
        _nav_logo_uri = get_image_base64(st.session_state.pre_login_config.get("logo_path", "logo pratap.png"))
        if _nav_logo_uri:
            _avatar_html = f'<div class="pgnav-avatar has-logo"><img src="{_nav_logo_uri}" alt="logo"></div>'
        else:
            _avatar_html = f'<div class="pgnav-avatar">{_initial}</div>'
        st.sidebar.markdown(
            f"""
            <div class="pgnav-user">
                {_avatar_html}
                <div class="pgnav-user-text">
                    <div class="pgnav-uname">{username.upper()}</div>
                    <div class="pgnav-role">{role.replace('_',' ').upper()}</div>
                </div>
                <div class="pgnav-count" title="Active modules">{len(active_tabs_names)}</div>
            </div>
            <div class="pgnav-section">MODULES{f' &nbsp;·&nbsp; {_hidden_n} hidden' if _hidden_n else ''}</div>
            """,
            unsafe_allow_html=True
        )
        _nav_options = list(active_tabs_names)

        def _nav_fmt(opt):
            _pid, _ttl = opt.split(" : ", 1)
            _h = " 🙈" if st.session_state.get(f"hide_panel_{_pid}", False) else ""
            return f"{panel_icon(_pid)}  **{_pid}**  ·  {_ttl}{_h}"

        st.sidebar.markdown(
            """<style>
            /* ===== 🧭 PREMIUM SIDEBAR NAV ===== */
            [data-testid="stSidebar"] .st-key-main_nav_choice > label,
            [data-testid="stSidebar"] .st-key-main_nav_choice [data-testid="stWidgetLabel"]{display:none !important;}
            .pgnav-user{display:flex;align-items:center;gap:11px;padding:12px;margin-bottom:14px;
                background:linear-gradient(135deg,rgba(255,255,255,.10),rgba(255,255,255,.04));
                border:1px solid rgba(233,201,137,.30);border-radius:14px;box-shadow:0 4px 14px rgba(0,0,0,.25);}
            .pgnav-avatar{width:42px;height:42px;border-radius:12px;flex-shrink:0;display:flex;align-items:center;justify-content:center;
                font:700 19px 'Poppins',sans-serif;color:#0F2A4A !important;background:linear-gradient(135deg,#E9C989,#C9973F);
                box-shadow:0 2px 8px rgba(201,151,63,.45);}
            .pgnav-avatar.has-logo{width:54px;height:54px;background:transparent !important;padding:0;overflow:hidden;border:2px solid #C9973F;box-shadow:0 3px 10px rgba(0,0,0,.45);}
            .pgnav-avatar.has-logo img{width:100%;height:100%;object-fit:cover;display:block;border-radius:0;}
            .pgnav-user-text{flex:1;min-width:0;line-height:1.25;}
            .pgnav-uname{font:700 13.5px 'Poppins',sans-serif;color:#fff !important;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
            .pgnav-role{display:inline-block;margin-top:3px;padding:1px 8px;border-radius:20px;font:600 9.5px 'Inter',sans-serif;
                letter-spacing:.8px;color:#E9C989 !important;background:rgba(201,151,63,.18);border:1px solid rgba(233,201,137,.35);}
            .pgnav-count{min-width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;
                font:700 12px 'Inter',sans-serif;color:#0F2A4A !important;background:#E9C989;}
            .pgnav-section{font:700 10.5px 'Inter',sans-serif;letter-spacing:2px;color:rgba(233,201,137,.75) !important;
                margin:4px 4px 6px;padding-bottom:6px;border-bottom:1px solid rgba(255,255,255,.12);}

            [data-testid="stSidebar"] div[role="radiogroup"]{gap:6px !important;margin-top:2px !important;}
            [data-testid="stSidebar"] div[role="radiogroup"] label{
                position:relative;background:transparent !important;border:1px solid transparent !important;
                border-radius:12px !important;padding:11px 14px 11px 18px !important;overflow:hidden;
                transition:all .18s ease !important;}
            [data-testid="stSidebar"] div[role="radiogroup"] label::before{content:"";position:absolute;left:0;top:20%;bottom:20%;width:3px;
                border-radius:0 3px 3px 0;background:#E9C989;opacity:0;transform:scaleY(.3);transition:all .18s ease;}
            [data-testid="stSidebar"] div[role="radiogroup"] label:hover{
                background:rgba(255,255,255,.08) !important;border-color:rgba(233,201,137,.35) !important;transform:translateX(3px);}
            [data-testid="stSidebar"] div[role="radiogroup"] label:hover::before{opacity:.7;transform:scaleY(1);}
            [data-testid="stSidebar"] div[role="radiogroup"] label p{font:500 14px 'Inter',sans-serif !important;color:rgba(242,245,250,.88) !important;margin:0 !important;}
            [data-testid="stSidebar"] div[role="radiogroup"] label p strong{
                display:inline-block;padding:1px 7px;border-radius:6px;font:700 11px 'Poppins',sans-serif;letter-spacing:.4px;
                background:rgba(255,255,255,.12);color:#E9C989 !important;margin-right:2px;}
            [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked){
                background:linear-gradient(135deg,#E9C989 0%,#C9973F 100%) !important;border-color:#F3DDAA !important;
                box-shadow:0 6px 18px rgba(0,0,0,.35),inset 0 1px 0 rgba(255,255,255,.45) !important;transform:translateX(4px);}
            [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked)::before{opacity:0;}
            [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p{color:#0F2A4A !important;font-weight:700 !important;}
            [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p strong{background:#0F2A4A;color:#E9C989 !important;}

            /* ===== 🪧 PANEL HERO BANNER ===== */
            .pg-hero{position:relative;overflow:hidden;display:flex;align-items:center;gap:18px;padding:20px 24px;margin:4px 0 22px;
                border-radius:18px;color:#fff;background:linear-gradient(120deg,#0F2A4A 0%,#1D4A7A 60%,#2A63A0 100%);
                box-shadow:0 10px 30px rgba(15,42,74,.28);}
            .pg-hero::after{content:"";position:absolute;right:-60px;top:-60px;width:220px;height:220px;border-radius:50%;
                background:radial-gradient(circle,rgba(233,201,137,.45),rgba(233,201,137,0) 70%);}
            .pg-hero::before{content:"";position:absolute;left:0;bottom:0;height:4px;width:100%;
                background:linear-gradient(90deg,#C9973F,#E9C989,rgba(233,201,137,0));}
            .pg-hero-icon{flex-shrink:0;width:62px;height:62px;border-radius:16px;display:flex;align-items:center;justify-content:center;
                font-size:30px;background:rgba(255,255,255,.14);border:1px solid rgba(233,201,137,.55);backdrop-filter:blur(4px);
                box-shadow:inset 0 1px 0 rgba(255,255,255,.3);}
            .pg-hero-body{position:relative;z-index:1;min-width:0;}
            .pg-hero-badge{display:inline-block;padding:2px 11px;border-radius:20px;margin-bottom:6px;
                font:700 11px 'Poppins',sans-serif;letter-spacing:1.5px;color:#0F2A4A;background:linear-gradient(135deg,#E9C989,#C9973F);}
            .pg-hero-title{font:700 24px 'Poppins',sans-serif;line-height:1.2;color:#fff;margin:0;}
            .pg-hero-desc{font:400 13.5px 'Inter',sans-serif;color:rgba(255,255,255,.78);margin-top:4px;}
            @media(max-width:640px){.pg-hero{padding:14px;gap:12px}.pg-hero-icon{width:46px;height:46px;font-size:22px}.pg-hero-title{font-size:18px}}

            /* panel ke andar section headings thode halke, banner ko hi main title rehne do */
            div[data-testid="stMainBlockContainer"] h2,.main .block-container h2{font-size:1.35rem !important;}

            /* ===== 🚧 EMPTY-STATE CARD ===== */
            .pg-empty{text-align:center;padding:54px 24px;border:2px dashed #C9D4E3;border-radius:18px;
                background:linear-gradient(180deg,#fff,#F5F7FA);}
            .pg-empty-ic{font-size:46px;margin-bottom:8px;}
            .pg-empty h3{margin:0 0 6px !important;border:none !important;}
            .pg-empty p{color:#5B6B80;margin:0;}
            </style>""",
            unsafe_allow_html=True,
        )
        selected_tab_ui = st.sidebar.radio("🧭 Navigate Active Modules:", options=_nav_options, key="main_nav_choice", format_func=_nav_fmt, label_visibility="collapsed")
        current_panel_id = selected_tab_ui.split(" : ")[0]

        _stc_stages = ["आवेदन", "सूची", "उपस्थिति", "प्रश्न-पत्र", "अंक", "परिणाम"]
        _stc_stage_of = {"P1": 0, "P2": 0, "P3": 1, "P4": 2, "P5": 3, "P6": 4, "P7": 5}
        _stc_cur = _stc_stage_of.get(current_panel_id, -1)
        _stc_steps = "".join(
            f'<div class="pg-st {"done" if _i < _stc_cur else ("now" if _i == _stc_cur else "")}"><span>{"✓" if _i < _stc_cur else _i + 1}</span><em>{_n}</em></div>'
            for _i, _n in enumerate(_stc_stages)
        )
        _stc_stage_note = (f'<span class="pg-chip alt">पड़ाव {_stc_cur + 1} / {len(_stc_stages)}</span>' if _stc_cur >= 0
                           else '<span class="pg-chip alt">एडमिन नियंत्रण</span>')
        st.markdown(
            f"""<div class="pg-hero print-hide">
                <div class="pg-hero-icon">{panel_icon(current_panel_id)}</div>
                <div class="pg-hero-body">
                    <span class="pg-hero-badge">MODULE {current_panel_id}</span>
                    <div class="pg-hero-title">{get_panel_title(current_panel_id)}</div>
                    <div class="pg-hero-desc">{panel_desc(current_panel_id)}</div>
                    <div class="pg-chips">
                        <span class="pg-chip">📘 {P1_DEFAULT_COURSE}</span>
                        <span class="pg-chip">⏱️ {P1_DEFAULT_DURATION}</span>
                        {_stc_stage_note}
                    </div>
                    <div class="pg-steps">{_stc_steps}</div>
                </div>
            </div>""",
            unsafe_allow_html=True,
        )

        # ----------------------------------------------------------------------
        # P1: ADMISSION FORM DATA ENTRY
        # ----------------------------------------------------------------------
        if current_panel_id == "P1":
            st.header(f"📝 {get_panel_title('P1')} (Application For Admission — Data Entry)")
            st.caption("Short Term Vocational / Skill Based Certificate Course ke form ka data yahan bharein. Save hone par P3 ke Excel me apne aap judta hai.")
            _p1_df = p1_form_load()
            _p1_msg = st.session_state.pop("p1_saved_msg", None)
            if _p1_msg:
                st.success(_p1_msg)
            _p1_cats = ["S.C.", "S.T.", "O.B.C.", "P.H.", "Mino", "Gen."]

            # 🔁 Form save hone ke baad saare fields khali karne ke liye har baar naya "round" number (widget keys me judta hai)
            _n = st.session_state.get("p1_form_round", 0)
            _k = lambda name: f"p1_{name}_{_n}"

            f1, f2, f3 = st.columns(3)
            p1_form_no = f1.text_input("फॉर्म नं. / Form No. *", value=p1_next_form_no(_p1_df), key=_k("form_no"), help="अपने आप अगला नंबर (LAW001, LAW002…) भर जाता है; चाहें तो बदल सकते हैं।")
            p1_session = f2.text_input("सत्र / Session", placeholder="जैसे 2026-27", key=_k("session"))
            p1_class_study = f3.text_input("अध्ययनरत कक्षा / Class Studying", key=_k("class_study"))
            p1_category = st.radio("संवर्ग / Category", _p1_cats, horizontal=True, index=None, key=_k("category"))

            st.markdown("**विगत परीक्षा के प्राप्तांक / Mark of the last exam**")
            m1, m2, m3, m4, m5 = st.columns(5)
            p1_ex_year = m1.text_input("वर्ष / Year", placeholder="जैसे 2025-26", key=_k("ex_year"))
            p1_ex_class = m2.text_input("कक्षा / Class", key=_k("ex_class"))
            p1_ex_obt = m3.text_input("प्राप्तांक / Obtained", key=_k("ex_obt"))
            p1_ex_tot = m4.text_input("पूर्णांक / Total", key=_k("ex_tot"))
            # 🧮 Percentage = Obtained ÷ Total × 100 — Obtained/Total bharte hi khud nikal jata hai
            try:
                _o, _t = float(p1_ex_obt.strip()), float(p1_ex_tot.strip())
                p1_ex_pct = f"{_o / _t * 100:.2f}%" if _t > 0 else ""
            except Exception:
                p1_ex_pct = ""
            m5.text_input("प्रतिशत / Percentage (auto)", value=p1_ex_pct, disabled=True,
                          key=_k("ex_pct_" + (p1_ex_pct or "blank")), help="Obtained ÷ Total × 100 — अपने आप निकलता है।")

            c1, c2 = st.columns([3, 1])
            p1_course = c1.text_input("आवेदित सर्टिफिकेट कोर्स का नाम / Name of Applied Certificate Course", key=_k("course"),
                                       placeholder=P1_DEFAULT_COURSE, help="खाली छोड़ेंगे तो Save पर यही नाम अपने आप लग जाएगा।")
            p1_duration = c2.text_input("अवधि / Duration", key=_k("duration"),
                                        placeholder=P1_DEFAULT_DURATION, help="खाली छोड़ेंगे तो Save पर यही अवधि अपने आप लग जाएगी।")
            p1_dob = st.date_input("जन्मतिथि / Date of Birth", value=None, min_value=pd.Timestamp(1970, 1, 1).date(), max_value=pd.Timestamp.now().date(), format="DD/MM/YYYY", key=_k("dob"))

            p1_name_hi = st.text_input("1. आवेदक का पूरा नाम (हिन्दी में) / Full Name of Applicant (in Hindi)", key=_k("name_hi"))
            p1_name_en = st.text_input("2. आवेदक का पूरा नाम (अंग्रेजी में, CAPITAL LETTERS) / Full Name of Applicant (in English)", key=_k("name_en"))

            st.markdown("**3. पिता का नाम एवं व्यवसाय / Father's Name & Occupation**")
            fa1, fa2, fa3 = st.columns([3, 3, 2])
            p1_father = fa1.text_input("पिता का नाम / Father's Name", key=_k("father"))
            p1_father_occ = fa2.text_input("व्यवसाय / Occupation", key=_k("father_occ"))
            if p1_occupation_type(p1_father_occ):
                st.session_state[_k("father_type")] = p1_occupation_type(p1_father_occ)      # kaam dekh kar apne aap
            p1_father_type = fa3.selectbox("शासकीय / अशासकीय", ["", "Govt", "Non Govt"], key=_k("father_type"))

            st.markdown("**4. माता का नाम एवं व्यवसाय / Mother's Name & Occupation**")
            mo1, mo2, mo3 = st.columns([3, 3, 2])
            p1_mother = mo1.text_input("माता का नाम / Mother's Name", key=_k("mother"))
            p1_mother_occ = mo2.text_input("व्यवसाय / Occupation", key=_k("mother_occ"))
            if p1_occupation_type(p1_mother_occ):
                st.session_state[_k("mother_type")] = p1_occupation_type(p1_mother_occ)      # kaam dekh kar apne aap
            p1_mother_type = mo3.selectbox("शासकीय / अशासकीय", ["", "Govt", "Non Govt"], key=_k("mother_type"))

            p1_address = st.text_area("5. स्थायी पता / Permanent Address", height=80, key=_k("address"))
            e1, e2 = st.columns(2)
            p1_mobile = e1.text_input("6. मोबाइल नं. / Mob. No.", max_chars=10, key=_k("mobile"))
            p1_email = e2.text_input("Email ID", key=_k("email"))
            d1, d2 = st.columns(2)
            p1_form_date = d1.date_input("दिनांक / Date", value=pd.Timestamp.now().date(), format="DD/MM/YYYY", key=_k("form_date"))
            p1_place = d2.text_input("स्थान / Place", key=_k("place"))

            # 📸 Applicant Photo: (1) Upload  (2) Camera se (computer par QR / phone par seedha camera)
            st.markdown("**📸 आवेदक की फोटो / Applicant Photo**")
            st.caption("फोटो अपने आप **पासपोर्ट साइज़ (35 × 45 mm)** में कट जाती है — खींचते समय चेहरा बीच में रखें और थोड़ा ऊपर तक का हिस्सा आने दें।")
            _p1_gen = st.session_state.get("p1_photo_gen", 0)
            _p1_photo_url = st.session_state.get("p1_photo_url", "")
            if _p1_photo_url:
                _ph1, _ph2 = st.columns([1, 4])
                with _ph2:
                    p1_photo_editor(_k)
                _ph1.image(st.session_state.get("p1_photo_url", ""), width=140)
                _ph2.success("✅ फोटो जुड़ गई — 'Save Entry' दबाते ही फॉर्म के साथ सेव होगी।")
                if _ph2.button("🗑️ फोटो हटाएँ / दोबारा लें", key=_k("photo_remove")):
                    st.session_state["p1_photo_url"] = ""
                    st.session_state.pop("p1_photo_orig", None)
                    st.session_state.pop("p1_cam_token", None)
                    st.session_state["p1_photo_gen"] = _p1_gen + 1
                    st.rerun()
            else:
                _p1_tab_up, _p1_tab_cam = st.tabs(["📤 Photo Upload", "📷 Camera से Photo"])
                with _p1_tab_up:
                    _p1_up = st.file_uploader("आवेदक की फोटो चुनें (JPG / PNG)", type=["jpg", "jpeg", "png", "webp"], key=_k("photo_upload") + f"_{_p1_gen}")
                    if _p1_up is not None:
                        if p1_photo_set(_p1_up.getvalue()):
                            st.rerun()
                        st.error("फोटो पढ़ी नहीं जा सकी — दूसरी फोटो चुनें।")
                with _p1_tab_cam:
                    p1_photo_camera_ui(_k, _p1_gen)

            p1_submit = st.button("💾 Save Entry", type="primary", use_container_width=True, key="p1_save_entry_btn")

            if p1_submit:
                _errs = []
                if not p1_form_no.strip():
                    _errs.append("Form No. ज़रूरी है।")
                elif p1_form_no.strip() in set(_p1_df["Form No."].astype(str).str.strip()):
                    _errs.append(f"Form No. {p1_form_no.strip()} पहले से सेव है — नीचे टेबल में उसे सुधार सकते हैं।")
                if not (p1_name_en.strip() or p1_name_hi.strip()):
                    _errs.append("आवेदक का नाम (हिन्दी या अंग्रेज़ी) भरें।")
                if p1_mobile.strip() and not re.fullmatch(r"\d{10}", p1_mobile.strip()):
                    _errs.append("Mobile No. 10 अंकों का होना चाहिए।")
                if p1_email.strip() and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", p1_email.strip()):
                    _errs.append("Email ID सही नहीं लग रहा।")
                if _errs:
                    for _e in _errs:
                        st.error("⚠️ " + _e)
                else:
                    _pct = p1_ex_pct
                    _new = {
                        "Form No.": p1_form_no.strip(), "Session": p1_session.strip(), "Category": p1_category or "",
                        "Class Studying": p1_class_study.strip(),
                        "Last Exam Year": p1_ex_year.strip(), "Last Exam Class": p1_ex_class.strip(),
                        "Last Exam Marks Obtained": p1_ex_obt.strip(), "Last Exam Marks Total": p1_ex_tot.strip(),
                        "Last Exam Percentage": _pct,
                        "Applied Certificate Course": p1_default_course_duration(p1_course, p1_duration)[0], "Duration": p1_default_course_duration(p1_course, p1_duration)[1],
                        "Date of Birth": p1_dob.strftime("%d/%m/%Y") if p1_dob else "",
                        "Applicant Name (Hindi)": p1_name_hi.strip(), "Applicant Name (English)": p1_name_en.strip().upper(),
                        "Photo": st.session_state.get("p1_photo_url", ""),
                        "Father Name": p1_father.strip(), "Father Occupation": p1_father_occ.strip(), "Father Occupation Type": p1_father_type,
                        "Mother Name": p1_mother.strip(), "Mother Occupation": p1_mother_occ.strip(), "Mother Occupation Type": p1_mother_type,
                        "Permanent Address": p1_address.strip(), "Mobile No.": p1_mobile.strip(), "Email ID": p1_email.strip(),
                        "Form Date": p1_form_date.strftime("%d/%m/%Y") if p1_form_date else "", "Place": p1_place.strip(),
                        "Entry Timestamp": pd.Timestamp.now().strftime("%d/%m/%Y %H:%M:%S"),
                    }
                    p1_form_save(pd.concat([_p1_df, pd.DataFrame([_new])], ignore_index=True))
                    st.session_state["p1_photo_url"] = ""                # अगली एंट्री के लिए फोटो भी खाली
                    st.session_state.pop("p1_photo_orig", None)
                    st.session_state.pop("p1_cam_token", None)
                    st.session_state["p1_photo_gen"] = st.session_state.get("p1_photo_gen", 0) + 1
                    st.session_state["p1_form_round"] = _n + 1          # सारे fields खाली
                    st.session_state["p1_saved_msg"] = f"✅ Form No. {_new['Form No.']} सेव हो गया। (कुल एंट्रियाँ: {len(_p1_df) + 1})"
                    st.rerun()

            st.markdown("---")
            st.subheader(f"📋 अब तक की एंट्रियाँ ({len(_p1_df)})")
            if _p1_df.empty:
                st.info("अभी कोई एंट्री नहीं है।")
                st.dataframe(_p1_df, hide_index=True, use_container_width=True, column_config=p1_photo_colcfg())
            else:
                st.caption("गलती सुधारने के लिए सेल पर डबल-क्लिक करें; रो हटाने के लिए उसे चुनकर Delete दबाएँ; फिर नीचे 'Save Changes' दबाएँ।")
                _p1_edit = st.data_editor(_p1_df, num_rows="dynamic", use_container_width=True, hide_index=True, key="p1_entries_editor", column_config=p1_photo_colcfg())
                if st.button("💾 Save Changes", key="p1_entries_save_changes"):
                    p1_form_save(_p1_edit.fillna("").astype(str))
                    st.success("✅ बदलाव सेव हो गए।")
                    st.rerun()

        # ----------------------------------------------------------------------
        # P2: ADMISSION FORM PHOTO UPLOAD -> AUTO ENTRY (P3 Excel me dikhta hai)
        # ----------------------------------------------------------------------
        elif current_panel_id == "P2":
            st.header(f"📷 {get_panel_title('P2')} (Form Photo Upload → P3 Entry)")
            st.caption("Admission form ki photo/scan ya PDF upload karein (PDF ka har page ek form) — data ek-ek karke apne aap padh liya jata hai. Check karke Save karte hi entry P3 (Excel) me aa jati hai.")
            _p2_up = st.file_uploader("📤 Form ki photo (JPG / PNG) ya PDF — ek ya kai", type=["jpg", "jpeg", "png", "webp", "pdf"],
                                      accept_multiple_files=True, key=f"p2_form_photos_{st.session_state.get('p2_up_n', 0)}",
                                      help="PDF me ek page = ek form.")
            if _p2_up:
                _imgs, _exp_errs = p2_expand_uploads(_p2_up)
                for _f in _imgs:
                    try:
                        p2_inbox_add(_f["bytes"])
                    except Exception as _ie:
                        _exp_errs.append(f"{_f['name']}: {_ie}")
                st.session_state["p2_up_errs"] = _exp_errs
                st.session_state["p2_up_n"] = st.session_state.get("p2_up_n", 0) + 1
                st.rerun()
            for _e in st.session_state.pop("p2_up_errs", []):
                st.error("⚠️ " + _e)
            _p2_files = p2s_desktop_panel()          # 📱 phone + PC ki sabhi bachi hui photo

            p2_auto_read_phone(_p2_files)          # 📱 QR wali photo apne aap padho

            _p2_df = st.session_state.get("p2_parsed_df")
            if _p2_df is not None and not _p2_df.empty:
                st.subheader(f"✅ पढ़ा गया डेटा ({len(_p2_df)}) — ज़रूरत हो तो सुधारें")
                st.caption("हाथ की लिखावट में गलती हो सकती है, इसलिए Save से पहले एक बार मिलान कर लें। Form No. खाली न रहे।")
                _p2_df = _p2_df.copy()
                if "Confirm ✅" not in _p2_df.columns:
                    _p2_df.insert(0, "Confirm ✅", False)
                _p2_df["Confirm ✅"] = _p2_df["Confirm ✅"].map(lambda v: v is True or str(v) == "True")
                st.info("👉 जो form सही हों उनके आगे **Confirm ✅** पर tick करें, फिर नीचे Save दबाएँ।")
                _p2_edit = st.data_editor(_p2_df, use_container_width=True, hide_index=True, num_rows="dynamic", key="p2_review_editor",
                                          column_config={**p1_photo_colcfg(), "Confirm ✅": st.column_config.CheckboxColumn("Confirm ✅", default=False)})
                if st.button("🔤 Hindi naam English naam se theek karo", key="p2_fix_hindi_btn",
                             help="English naam badla ho ya Hindi naam galat laga ho to dabayein."):
                    _recs = _p2_edit.fillna("").astype(str).to_dict("records")
                    with st.spinner("Hindi naam theek kar rahe hain..."):
                        _recs = p2_fix_hindi_names(_recs)
                    for _x in _recs:
                        _x["Confirm ✅"] = str(_x.get("Confirm ✅")) == "True"
                    st.session_state["p2_parsed_df"] = pd.DataFrame(_recs)
                    st.session_state.pop("p2_review_editor", None)
                    st.rerun()
                _p2_over = conf_select("पहले से सेव Form No. हो तो उसे नए डेटा से बदल दें (वरना छोड़ दिया जाएगा)", key="p2_overwrite")
                _p2_ok = _p2_edit["Confirm ✅"].map(lambda v: v is True or str(v) == "True")
                if st.button(f"💾 Confirm वाले {int(_p2_ok.sum())} form P3 में भेजें", type="primary", key="p2_save_btn",
                             disabled=not _p2_ok.any(), use_container_width=True):
                    _cur = p1_form_load()
                    _ed = _p2_edit.fillna("").astype(str)
                    _added, _updated, _skipped, _autos = 0, 0, [], []
                    _stamp = pd.Timestamp.now().strftime("%d/%m/%Y %H:%M:%S")
                    _src = {f["name"]: f["bytes"] for f in _p2_files}
                    _scans, _saved, _seen_no = {}, [], set()
                    for _ix, _r in _ed[_p2_ok].iterrows():
                        _fn = _r.get("Form No.", "").strip()
                        _rec = {c: str(_r.get(c, "")).strip() for c in P1_FORM_COLUMNS}
                        if not _fn:
                            # Form No. photo se nahi padha gaya / khali hai -> entry ruke nahi, apne aap AUTO number de do
                            _fn = p1_next_form_no(_cur)
                            _rec["Form No."] = _fn
                            _autos.append(f"{_r.get('Source File', '?')} → {_fn}")
                        _rec["Applied Certificate Course"], _rec["Duration"] = p1_default_course_duration(_rec.get("Applied Certificate Course"), _rec.get("Duration"))
                        _rec["Entry Timestamp"] = _stamp
                        _hit = _cur.index[_cur["Form No."].astype(str).str.strip() == _fn]
                        if _fn in _seen_no:
                            _skipped.append(f"Form No. {_fn} (दो बार है — Form No. सुधारें)")
                            continue
                        _seen_no.add(_fn)
                        _sn = _r.get("Source File", "")
                        if not len(_hit) or _p2_over:
                            _saved.append(_ix)
                            if _sn in _src:
                                _scans[_sn] = _fn
                        if len(_hit):
                            if _p2_over:
                                if not _rec.get("Photo"):
                                    _rec["Photo"] = str(_cur.at[_hit[0], "Photo"])
                                _cur.loc[_hit[0], P1_FORM_COLUMNS] = pd.Series(_rec)[P1_FORM_COLUMNS]
                                _updated += 1
                            else:
                                _skipped.append(f"Form No. {_fn} (पहले से मौजूद)")
                        else:
                            _cur = pd.concat([_cur, pd.DataFrame([_rec])], ignore_index=True)
                            _added += 1
                    p1_form_save(_cur)
                    _scan_errs, _sent = [], set()
                    for _sn, _k in _scans.items():
                        try:
                            scan_store(_k, _src[_sn])
                            _sent.add(_sn)
                        except Exception as _se:
                            _scan_errs.append(f"{_k}: {_se}")
                    for _f in _p2_files:          # sirf P3 me gayi photo hatao, baaki rehne do
                        if _f["name"] in _sent:
                            p2s_delete(os.path.join(P2_INBOX, _f["id"]))
                    _left = _p2_edit.drop(index=_saved)
                    st.session_state["p2_parsed_df"] = _left.reset_index(drop=True) if len(_left) else None
                    st.session_state.pop("p2_review_editor", None)
                    st.session_state["p2_save_msg"] = f"✅ {_added} नई एंट्री जुड़ी, {_updated} अपडेट हुई — P3 (Data Panel) में देखें। अब कुल एंट्रियाँ: {len(_cur)}"
                    _w = []
                    if _autos:
                        _w.append("Form No. खाली था, इसलिए अपने आप नंबर दिया गया (P3 में Edit करके असली नंबर डाल सकते हैं): " + "; ".join(_autos))
                    if _skipped:
                        _w.append("छोड़ी गई एंट्रियाँ: " + "; ".join(_skipped))
                    if _scan_errs:
                        _w.append("कुछ form की photo store नहीं हो पाई: " + "; ".join(_scan_errs))
                    st.session_state["p2_save_warn"] = _w
                    st.rerun()
            _p2_msg = st.session_state.pop("p2_save_msg", None)
            if _p2_msg:
                st.success(_p2_msg)
                for _w in st.session_state.pop("p2_save_warn", []):
                    st.warning("⚠️ " + _w)

        # ----------------------------------------------------------------------
        # P3: ADMISSION FORM ENTRIES — EXCEL (Edit / Lock / Print / PDF / Excel)
        # ----------------------------------------------------------------------
        elif current_panel_id == "P3":
            _p3_df = p3_order_columns(p1_form_load())
            # Default: Form No. ascending (LAW001, LAW002 ...). Sort tabhi badalta hai jab user khud Ascending/Descending ya dusra column chune.
            _p3_sort_col = st.session_state.get("p3_sort_col", "Form No.")
            _p3_sort_dir = st.session_state.get("p3_sort_dir", "⬆️ Ascending (A→Z / 1→9)")
            _p3_df = p3_sort_df(_p3_df, _p3_sort_col, ascending=_p3_sort_dir.startswith("⬆️"))
            st.session_state.setdefault("p3_locked", True)
            st.session_state.setdefault("p3_edit_mode", False)
            st.session_state.setdefault("p3_sort_col", "Form No.")
            st.session_state.setdefault("p3_sort_dir", "⬆️ Ascending (A→Z / 1→9)")
            _p3_locked = st.session_state["p3_locked"]
            _p3_editing = st.session_state["p3_edit_mode"] and not _p3_locked

            # ---------- कॉलम-वार सर्च का नतीजा (Unlock मोड में). Lock मोड में टेबल खुद हेडर के नीचे सर्च देती है ----------
            _p3_view = _p3_df
            _p3_col_active = False
            if not _p3_df.empty and not _p3_locked:
                _m0 = pd.Series(True, index=_p3_df.index)
                for _cn in _p3_df.columns:
                    _t0 = str(st.session_state.get(f"p3_colsearch_{_cn}", "") or "").strip()
                    if _t0:
                        _p3_col_active = True
                        _m0 &= _p3_df[_cn].astype(str).str.contains(_t0, case=False, na=False, regex=False)
                _p3_view = _p3_df[_m0]
            _p3_filtered = _p3_col_active

            # ---------- 🎨 P3 का डिज़ाइन ----------
            st.markdown("""
<style>
.p3-hero{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;padding:20px 26px;border-radius:16px;
  background:linear-gradient(135deg,#0F2A4A 0%,#1D4A7A 100%);border-bottom:4px solid #C9973F;box-shadow:0 6px 20px rgba(15,42,74,.25);margin:0 0 16px 0;}
.p3-hero .t{margin:0;color:#fff;font-size:25px;font-weight:800;line-height:1.25;}
.p3-hero .s{margin:5px 0 0 0;color:#C9D6E8;font-size:13.5px;}
.p3-badge{padding:8px 18px;border-radius:999px;font-weight:700;font-size:14px;white-space:nowrap;}
.p3-badge.lock{background:#FDECEC;color:#B02A2A;border:1.5px solid #F2B8B8;}
.p3-badge.unlock{background:#E6F6EC;color:#146C3A;border:1.5px solid #A9DDBE;}
.p3-badge.edit{background:#FFF3D6;color:#8A5A00;border:1.5px solid #F0D48A;}
.p3-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px;margin:0 0 18px 0;}
.p3-stat{background:#fff;border:1px solid #DCE3EC;border-left:5px solid #C9973F;border-radius:12px;padding:12px 16px;box-shadow:0 2px 10px rgba(15,42,74,.08);}
.p3-stat .v{font-size:27px;font-weight:800;color:#0F2A4A;line-height:1.1;}
.p3-stat .l{font-size:12.5px;color:#5b6675;margin-top:4px;}
.p3-sec{display:flex;align-items:center;gap:10px;font-size:18px;font-weight:800;color:#0F2A4A;margin:6px 0 8px 0;}
.p3-sec:after{content:"";flex:1;height:2px;background:linear-gradient(90deg,#C9973F,transparent);}
.p3-hint{font-size:13px;color:#5b6675;margin:2px 0 10px 0;}
</style>""", unsafe_allow_html=True)

            _p3_title = str(get_panel_title('P3')).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            if _p3_editing:
                _p3_badge = '<span class="p3-badge edit">✏️ Edit Mode</span>'
            elif _p3_locked:
                _p3_badge = '<span class="p3-badge lock">🔒 Locked</span>'
            else:
                _p3_badge = '<span class="p3-badge unlock">🔓 Unlocked</span>'
            st.markdown(f'<div class="p3-hero"><div><div class="t">📊 {_p3_title}</div>'
                        f'<div class="s">Admission Form की सभी एंट्रियाँ — Excel view, Search, Print और Download</div></div>{_p3_badge}</div>',
                        unsafe_allow_html=True)

            p3_form_folder()          # 📁 upload hui form ki photo
            p3_digital_forms(_p3_view)   # 🧾 bhare hue digital form

            def _p3_nuniq(_df, _c):
                if _c not in _df.columns:
                    return 0
                return int(_df[_c].astype(str).str.strip().replace("", pd.NA).dropna().nunique())

            st.markdown(
                '<div class="p3-stats">'
                f'<div class="p3-stat"><div class="v">{len(_p3_df)}</div><div class="l">📋 कुल एंट्रियाँ</div></div>'
                f'<div class="p3-stat"><div class="v">{len(_p3_view)}</div><div class="l">👁️ अभी दिख रही एंट्रियाँ</div></div>'
                f'<div class="p3-stat"><div class="v">{_p3_nuniq(_p3_df, "Applied Certificate Course")}</div><div class="l">🎓 अलग-अलग कोर्स</div></div>'
                f'<div class="p3-stat"><div class="v">{_p3_nuniq(_p3_df, "Class Studying")}</div><div class="l">🏫 अलग-अलग Class</div></div>'
                '</div>', unsafe_allow_html=True)

            _p3_del_msg = st.session_state.pop("p3_del_msg", None)
            if _p3_del_msg:
                st.success(_p3_del_msg)

            # 🔘 Toolbar: Unlock/Lock (Edit सिर्फ़ Unlock के बाद दिखता है)
            if _p3_locked:
                _tb1, _tb_sp = st.columns([1, 3])
            else:
                _tb1, _tb2, _tb_sp = st.columns([1, 1, 2])
            with _tb1:
                if st.button("🔓 Unlock करें" if _p3_locked else "🔒 Lock करें", key="p3_lock_btn", use_container_width=True,
                             type="primary" if _p3_locked else "secondary",
                             help="Lock होने पर list सिर्फ़ देखी जा सकती है।"):
                    st.session_state["p3_locked"] = not _p3_locked
                    if not _p3_locked:   # अब Lock हुआ -> edit बंद
                        st.session_state["p3_edit_mode"] = False
                    st.rerun()
            if not _p3_locked:
                with _tb2:
                    if st.button("✖️ Edit बंद करें" if _p3_editing else "✏️ Edit करें", key="p3_edit_btn", use_container_width=True):
                        st.session_state["p3_edit_mode"] = not _p3_editing
                        st.rerun()
            # 💾 P3 -> P8 Master Database: entries yahin se Master me jaati hain (uske baad P6/P7/Attendance sab apne-aap)
            try:
                _p3_mdf = load_live_data().fillna("").astype(str)
                _p3_mids = {p67_row_id(_r) for _, _r in _p3_mdf.iterrows()}
                _p3_fn_s = _p3_df["Form No."].astype(str).str.strip()
                _p3_pending = int(((_p3_fn_s != "") & (~_p3_fn_s.isin(_p3_mids))).sum())
            except Exception:
                _p3_pending = None
            with st.container(border=True):
                _mc1, _mc2 = st.columns([3, 1])
                with _mc1:
                    if _p3_pending is None:
                        st.caption("P8 Master Database की स्थिति अभी पढ़ी नहीं जा सकी।")
                    elif _p3_pending:
                        st.markdown(f"🟠 **{_p3_pending} एंट्री** अभी Master Database में नहीं गई है। नीचे का बटन दबाने पर सभी एंट्रियाँ P8 में जाएँगी और P6 / P7 / Attendance आदि में अपने-आप दिखेंगी।")
                    else:
                        st.markdown("🟢 सभी एंट्रियाँ Master Database में हैं। (बदलाव करने के बाद बटन फिर दबाएँ, तो Master में अपडेट हो जाएगा।)")
                with _mc2:
                    if st.button("💾 Save to Master Database", key="p3_save_master_btn", type="primary", use_container_width=True,
                                 disabled=_p3_df.empty or _p3_editing,
                                 help="Edit mode में पहले 💾 Save Changes दबाएँ।" if _p3_editing else "P3 की सभी एंट्रियाँ P8 Master Database में सेव करता है।"):
                        try:
                            _ad, _up = p1_sync_to_master(_p3_df[P1_FORM_COLUMNS].fillna("").astype(str))
                            st.session_state["p3_del_msg"] = f"✅ Master Database में सेव हो गया — {_ad} नई, {_up} अपडेट।"
                        except Exception as _e:
                            st.session_state["p3_del_msg"] = f"⚠️ Master में सेव नहीं हो सका: {_e}"
                        st.rerun()

            if _p3_locked:
                st.markdown('<div class="p3-hint">🔒 अभी list सिर्फ़ देखने के लिए है। Edit, Delete और Form No. बनाने के टूल्स के लिए <b>🔓 Unlock करें</b> दबाएँ।</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="p3-hint">🔓 Unlocked — <b>Edit करें</b> से बदलाव करें, या रो सिलेक्ट करके Delete करें। काम होने पर <b>🔒 Lock करें</b>।</div>', unsafe_allow_html=True)

            # 🛠️ सिर्फ़ Unlock होने पर दिखने वाले टूल्स: कॉलम-वार सर्च + Form No. (LAW001…)
            if not _p3_locked:
                if not _p3_df.empty:
                    with st.container(border=True):
                        st.markdown('<div class="p3-sec">↕️ Sort (Ascending / Descending)</div>', unsafe_allow_html=True)
                        _sc1, _sc2 = st.columns([2, 2])
                        with _sc1:
                            st.selectbox("किस कॉलम से Sort करें", [c for c in _p3_df.columns if c != "Photo"], key="p3_sort_col")
                        with _sc2:
                            st.radio("क्रम", ["⬆️ Ascending (A→Z / 1→9)", "⬇️ Descending (Z→A / 9→1)"], horizontal=True, key="p3_sort_dir")
                        st.caption("Normal रूप से list हमेशा Form No. के Ascending क्रम में रहती है; क्रम तभी बदलेगा जब आप ऊपर से चुनें। Edit करते समय भी यही क्रम रहेगा।")
                if not _p3_df.empty:
                    with st.container(border=True):
                        st.markdown('<div class="p3-sec">🔎 कॉलम-वार सर्च</div>', unsafe_allow_html=True)
                        _p3_search_cols = list(_p3_df.columns)

                        def _p3_clear_col_search():
                            for _cc in _p3_search_cols:
                                st.session_state[f"p3_colsearch_{_cc}"] = ""

                        for _rs in range(0, len(_p3_search_cols), 4):
                            _chunk = _p3_search_cols[_rs:_rs + 4]
                            _slots = st.columns(4)
                            for _slot, _cn in zip(_slots, _chunk):
                                with _slot:
                                    st.text_input(_cn, key=f"p3_colsearch_{_cn}", placeholder="🔎 खोजें...")
                        if _p3_col_active:
                            _cap_c, _clr_c = st.columns([4, 1])
                            with _cap_c:
                                st.caption(f"🔎 सर्च फ़िल्टर सक्रिय है — कुल `{len(_p3_view)}` रिकॉर्ड मैच हुए (पूरे `{len(_p3_df)}` रिकॉर्ड्स में से)।")
                            with _clr_c:
                                st.button("🧹 सर्च साफ़ करें", key="p3_clear_col_search_btn", use_container_width=True, on_click=_p3_clear_col_search)

                with st.expander("🔢 Form No. LAW001 से बनाएँ (नाम के क्रम में, A→Z)"):
                    st.caption("List English नाम (A→Z) के क्रम में जमती है। "
                               "नीचे का बटन इसी क्रम में सभी को LAW001, LAW002, LAW003… Form No. दे देता है। ध्यान दें: इससे सभी पुराने Form No. बदल जाएँगे।")
                    _law_ok = conf_select("समझ गया — सभी Form No. नए सिरे से बनेंगे", key=f"p3_law_ok_{st.session_state.get('p3_law_ver', 0)}")
                    if st.button("🔢 Form No. बनाएँ", key="p3_law_btn", type="primary", disabled=not _law_ok or _p3_df.empty):
                        _p3_new_law = p1_renumber_law(_p3_df)
                        p1_form_save(_p3_new_law, sync=False)
                        p1_master_renumber(_p3_df, _p3_new_law)
                        st.session_state["p3_law_ver"] = st.session_state.get("p3_law_ver", 0) + 1
                        st.success("✅ Form No. LAW001 से नए सिरे से बन गए।")
                        st.rerun()

            st.markdown(f'<div class="p3-sec">📋 एंट्रियों की सूची</div>', unsafe_allow_html=True)
            if _p3_editing:
                st.info("✏️ सेल पर डबल-क्लिक करके बदलें। रो हटाने के लिए उसे चुनकर Delete दबाएँ (Delete सिर्फ़ तब, जब सभी Search खाली हों)। फिर 'Save Changes' दबाएँ।")
                p3_bulk_fill(_p3_df, _p3_view)
                _p3_edit = st.data_editor(_p3_view, num_rows="fixed" if _p3_filtered else "dynamic",
                                          use_container_width=True, hide_index=True, key="p3_editor", column_config=p3_edit_colcfg(_p3_df))
                if st.button("💾 Save Changes", type="primary", key="p3_save_changes"):
                    _full = _p3_df.copy()
                    _ed = _p3_edit.fillna("").astype(str)
                    if _p3_filtered:
                        _full.loc[_ed.index, P1_FORM_COLUMNS] = _ed[P1_FORM_COLUMNS]
                    else:
                        _full = _ed[P1_FORM_COLUMNS].reset_index(drop=True)
                    _fn_all = _full["Form No."].astype(str).str.strip()
                    _dups = sorted(set(_fn_all[(_fn_all != "") & _fn_all.duplicated(keep=False)]))
                    if _dups:
                        st.error("⚠️ ये Form No. एक से ज़्यादा बच्चों को दिए गए हैं: " + ", ".join(_dups) + " — हर बच्चे का Form No. अलग रखें, फिर Save करें।")
                    else:
                        _chg = []
                        for _i in _ed.index.intersection(_p3_df.index):
                            _o = str(_p3_df.at[_i, "Form No."]).strip()
                            _n = str(_ed.at[_i, "Form No."]).strip()
                            if _o and _n and _o != _n:
                                _chg.append((_o, _p3_df.at[_i, "Applicant Name (English)"] or _p3_df.at[_i, "Applicant Name (Hindi)"], _n))
                        try:
                            p1_master_rename(_chg)     # Master DB (P6/P7) me bhi naya Form No.
                        except Exception as _e:
                            st.warning(f"⚠️ Master में Form No. बदलने में समस्या: {_e}")
                        p1_form_save(_full)
                        st.session_state["p3_edit_mode"] = False
                        st.session_state["p3_locked"] = True
                        st.success("✅ बदलाव सेव हो गए — P3 फिर से Lock हो गया।")
                        st.rerun()

                # ---------------- 🖼️ फोटो Edit: बदलें / Crop / बिना Crop / Rotate / हटाएँ ----------------
                with st.container(border=True):
                    st.markdown('<div class="p3-sec">🖼️ फोटो Edit करें</div>', unsafe_allow_html=True)
                    st.caption("किसी एंट्री की फोटो बदलें, Crop करें, बिना Crop रखें, घुमाएँ या हटाएँ। फोटो 💾 दबाते ही अपने-आप सेव हो जाती है। "
                               "टेबल के सेल बदले हों तो उन्हें अलग से ऊपर **💾 Save Changes** से सेव करें।")
                    _ph_df = p1_form_load()
                    if _ph_df.empty:
                        st.info("अभी कोई एंट्री नहीं है।")
                    else:
                        _ph_labels = {str(r["Form No."]): f'{r["Form No."]} — {r["Applicant Name (English)"]}' for _, r in _p3_df.iterrows()}
                        _ph_fn = st.selectbox("किस एंट्री की फोटो?", list(_ph_labels.keys()), format_func=lambda x: _ph_labels.get(x, x), key="p3_ph_sel")
                        _ph_hit = _ph_df.index[_ph_df["Form No."].astype(str).str.strip() == str(_ph_fn).strip()]
                        if len(_ph_hit):
                            _ph_i = _ph_hit[0]
                            _ph_cur = p3_photo_bytes(_ph_df.at[_ph_i, "Photo"])
                            _ph_ver = st.session_state.setdefault("p3_ph_ver", 0)
                            _kk = f"{_ph_fn}_{_ph_ver}"
                            _pc1, _pc2 = st.columns([1, 2])
                            with _pc1:
                                st.markdown("**अभी की फोटो**")
                                if _ph_cur:
                                    st.image(_ph_cur, width=170)
                                else:
                                    st.info("इस एंट्री में फोटो नहीं है।")
                            with _pc2:
                                _ph_new = st.file_uploader("📤 नई फोटो चुनें (खाली छोड़ें तो मौजूदा फोटो को ही Crop / Rotate करें)",
                                                           type=["jpg", "jpeg", "png", "webp"], key=f"p3_ph_up_{_kk}")
                                _ph_src = _ph_new.getvalue() if _ph_new is not None else _ph_cur
                                _ph_mode_lbl = st.radio("फोटो कैसी रखें?", ["📷 बिना Crop (जैसी है वैसी)", "✂️ Manual Crop", "🪪 Passport size (अपने-आप)"],
                                                        horizontal=True, key=f"p3_ph_mode_{_kk}")
                                _ph_rot = st.radio("घुमाएँ (Rotate)", [0, 90, 180, 270], horizontal=True, key=f"p3_ph_rot_{_kk}",
                                                   format_func=lambda d: "सीधी" if d == 0 else f"{d}° →")
                                _ph_crop = (0, 0, 0, 0)
                                _ph_mode = "none"
                                if _ph_mode_lbl.startswith("✂️"):
                                    _ph_mode = "manual"
                                    _ck = {s: f"p3_ph_{s}_{_kk}" for s in ("l", "r", "t", "b")}

                                    def _ph_crop_reset(_keys=tuple(_ck.values())):
                                        for _k in _keys:
                                            st.session_state[_k] = 0

                                    st.markdown(
                                        '<div style="background:linear-gradient(90deg,#1565c0,#42a5f5);color:#fff;padding:8px 14px;'
                                        'border-radius:10px 10px 0 0;font-weight:700;font-size:15px;">✂️ Crop — हर तरफ़ से कितना % काटना है</div>'
                                        '<div style="border:1px solid rgba(21,101,192,.35);border-top:none;border-radius:0 0 10px 10px;'
                                        'padding:4px 12px 2px 12px;margin-bottom:8px;font-size:12px;opacity:.8;">'
                                        '＋ / － दबाएँ या नंबर लिखें। बीच के चित्र में नीला हिस्सा = जो फोटो बचेगी।</div>',
                                        unsafe_allow_html=True)
                                    _nk = dict(min_value=0, max_value=80, value=0, step=1, format="%d")
                                    _g1 = st.columns([1, 1.3, 1])
                                    _ct = _g1[1].number_input("⬆️ ऊपर से (%)", key=_ck["t"], **_nk)
                                    _g2 = st.columns([1, 1.3, 1])
                                    _cl = _g2[0].number_input("⬅️ बाएँ से (%)", key=_ck["l"], **_nk)
                                    _mid = _g2[1].empty()
                                    _cr = _g2[2].number_input("➡️ दाएँ से (%)", key=_ck["r"], **_nk)
                                    _g3 = st.columns([1, 1.3, 1])
                                    _cb = _g3[1].number_input("⬇️ नीचे से (%)", key=_ck["b"], **_nk)
                                    _keep_w, _keep_h = 100 - _cl - _cr, 100 - _ct - _cb
                                    _ok = _keep_w >= 10 and _keep_h >= 10
                                    _mid.markdown(
                                        '<div style="position:relative;height:96px;margin-top:6px;border:2px dashed #90a4ae;border-radius:8px;'
                                        'background:rgba(144,164,174,.15);overflow:hidden;">'
                                        + (f'<div style="position:absolute;left:{_cl}%;right:{_cr}%;top:{_ct}%;bottom:{_cb}%;'
                                           'background:rgba(30,136,229,.55);border:2px solid #1565c0;border-radius:4px;"></div>' if _ok else
                                           '<div style="padding:30px 6px;text-align:center;color:#c62828;font-weight:700;font-size:12px;">⚠️ बहुत ज़्यादा कट रहा है</div>')
                                        + '</div>'
                                        + f'<div style="text-align:center;font-size:12px;margin-top:2px;">बचेगा: <b>{max(_keep_w, 0)}% × {max(_keep_h, 0)}%</b></div>',
                                        unsafe_allow_html=True)
                                    st.button("🔄 Crop Reset (सब 0)", key=f"p3_ph_rst_{_kk}", on_click=_ph_crop_reset, use_container_width=True)
                                    _ph_crop = (_cl, _cr, _ct, _cb)
                                elif _ph_mode_lbl.startswith("🪪"):
                                    _ph_mode = "passport"
                            if not _ph_src:
                                st.info("📤 ऊपर से नई फोटो चुनें — इस एंट्री में अभी फोटो नहीं है।")
                            else:
                                _ph_out, _ph_err = p3_photo_process(_ph_src, _ph_rot, _ph_mode, _ph_crop)
                                if _ph_err:
                                    st.error("⚠️ " + _ph_err)
                                else:
                                    _pc1.markdown("**नई फोटो (Preview)**")
                                    _pc1.image(p3_photo_bytes(_ph_out), width=170)
                                _b1, _b2 = st.columns(2)
                                with _b1:
                                    if st.button("💾 यह फोटो सेव करें", type="primary", key=f"p3_ph_save_{_kk}", use_container_width=True, disabled=bool(_ph_err)):
                                        _ph_df.at[_ph_i, "Photo"] = _ph_out
                                        p1_form_save(_ph_df)
                                        st.session_state["p3_ph_ver"] = _ph_ver + 1
                                        st.session_state["p3_ph_msg"] = f"✅ Form No. {_ph_fn} की फोटो सेव हो गई।"
                                        st.rerun()
                                with _b2:
                                    if _ph_cur and st.button("🗑️ फोटो हटाएँ", key=f"p3_ph_del_{_kk}", use_container_width=True):
                                        _ph_df.at[_ph_i, "Photo"] = ""
                                        p1_form_save(_ph_df)
                                        st.session_state["p3_ph_ver"] = _ph_ver + 1
                                        st.session_state["p3_ph_msg"] = f"🗑️ Form No. {_ph_fn} की फोटो हटा दी गई।"
                                        st.rerun()
                    _ph_msg = st.session_state.pop("p3_ph_msg", None)
                    if _ph_msg:
                        st.success(_ph_msg)
            elif _p3_locked and not _p3_view.empty:
                # 🔒 P8 जैसी टेबल: हेडर और पहली रो के बीच हर कॉलम का सर्च बॉक्स, हेडर पर क्लिक = Sort (▲/▼), S.No. अपने-आप
                st.caption("🔒 Locked — हर कॉलम के नीचे के बॉक्स में टाइप करके सर्च करें, हेडर पर क्लिक करके Sort करें।")
                render_inline_filter_table(_p3_view, height=520)
            elif _p3_view.empty:
                st.info("अभी P1 में कोई एंट्री नहीं हुई है।" if _p3_df.empty else "🔎 कोई रिकॉर्ड मैच नहीं हुआ।")
                st.dataframe(_p3_df.iloc[0:0], hide_index=True, use_container_width=True)
            else:
                # 🔴 P15 ki Master file jaisa Delete: row par click/checkbox se select karo, phir "Delete Selected Rows"
                st.caption("🔴 जिस एंट्री को Delete करना है, उसे नीचे टेबल में क्लिक करके सिलेक्ट करें (बाईं ओर चेकबॉक्स; ऊपर हेडर के चेकबॉक्स से सभी चुनें), फिर **🗑️ Delete Selected Rows** दबाएँ।")
                _p3_ver = st.session_state.setdefault("p3_sel_ver", 0)
                _p3_src = _p3_view.copy()
                _p3_src.insert(0, "_row_id", list(_p3_view.index))
                _p3_event = st.dataframe(
                    _p3_src, use_container_width=True, hide_index=True,
                    column_order=[c for c in _p3_src.columns if c != "_row_id"], column_config=p1_photo_colcfg(),
                    on_select="rerun", selection_mode="multi-row", key=f"p3_delete_selector_{_p3_ver}")
                _p3_pos = list(_p3_event.selection.rows) if _p3_event and _p3_event.selection else []
                _p3_marked = _p3_src.iloc[_p3_pos] if _p3_pos else _p3_src.iloc[0:0]
                _dc1, _dc2 = st.columns([3, 1])
                with _dc1:
                    if not _p3_marked.empty:
                        st.warning(f"⚠️ कुल {len(_p3_marked)} एंट्री सिलेक्ट हैं — Delete दबाने पर ये हमेशा के लिए हट जाएँगी।")
                with _dc2:
                    if st.button("🗑️ Delete Selected Rows", type="primary", use_container_width=True,
                                 disabled=_p3_marked.empty, key="p3_delete_selected_btn"):
                        _full_now = p1_form_load()
                        _ids = [i for i in _p3_marked["_row_id"].tolist() if i in _full_now.index]
                        _names = [f"{_full_now.loc[i, 'Form No.']}" for i in _ids]
                        p1_form_save(_full_now.drop(index=_ids).reset_index(drop=True))
                        p1_master_delete([_full_now.loc[i, "Form No."] for i in _ids])
                        st.session_state["p3_sel_ver"] = _p3_ver + 1
                        st.session_state["p3_del_msg"] = f"🗑️ {len(_ids)} एंट्री हटा दी गई: " + ", ".join(_names)
                        st.rerun()

            # ======================================================================
            # 📤 Export / Print — list के ठीक नीचे: 📥 Excel | 📄 PDF | 🖨️ Print
            # ======================================================================
            if not _p3_df.empty and not _p3_view.empty:
                st.markdown("""
<style>
.p3-exp-title{font-size:19px;font-weight:800;color:#0F2A4A;margin:0 0 2px 0;}
.p3-exp-sub{font-size:13px;color:#5b6675;margin:0 0 10px 0;}
.p3-exp-sub b{color:#0F2A4A;}
.st-key-p3_excel_download button{height:46px;border-radius:10px;border:0;background:linear-gradient(135deg,#1E9E57,#146C3A);box-shadow:0 3px 8px rgba(20,108,58,.35);transition:all .15s;}
.st-key-p3_excel_download button:hover{filter:brightness(1.08);transform:translateY(-1px);border:0;}
.st-key-p3_excel_download button p,.st-key-p3_excel_download button span{color:#fff !important;font-weight:700;font-size:15px;}
</style>""", unsafe_allow_html=True)
                _p3_print_options = [c for c in P1_FORM_COLUMNS if c not in ("Entry Timestamp", "Place", "Form Date", "Photo", "Department")]
                _p3_default_print = [c for c in ["Form No.", "Applicant Name (English)", "Applicant Name (Hindi)",
                                                 "Father Name", "Father Occupation", "Father Occupation Type",
                                                 "Mother Name", "Mother Occupation", "Mother Occupation Type",
                                                 "Last Exam Year", "Last Exam Class", "Last Exam Marks Obtained", "Last Exam Marks Total", "Last Exam Percentage",
                                                 "Category", "Date of Birth", "Mobile No."] if c in _p3_print_options]
                with st.container(border=True):
                    st.markdown(f'<div class="p3-exp-title">📤 Export / Print</div>'
                                f'<div class="p3-exp-sub">ऊपर की list की <b>{len(_p3_view)}</b> एंट्री (जितनी दिख रही हैं) Excel, PDF या Print में जाएँगी।</div>',
                                unsafe_allow_html=True)
                    with st.expander("🖨️ Print / PDF में कौन से columns आएँ (Excel में सभी columns आते हैं)"):
                        _p3_print_cols = st.multiselect("Print / PDF में आने वाले columns:", _p3_print_options, default=_p3_default_print, key="p3_print_cols")
                    if not _p3_print_cols:
                        _p3_print_cols = _p3_default_print

                    # ✍️ Signature list: Print / PDF ke niche ke 3 hastakshar ke naam (Course ke hisaab se alag rakh sakte hain)
                    with st.expander("✍️ Signature List — Print / PDF के नीचे के 3 हस्ताक्षर (पद + नाम)"):
                        _sg_cfg = p3_sign_load()
                        _sg_courses = []
                        for _c in list(_p3_df["Applied Certificate Course"].astype(str).str.strip()) + list(_sg_cfg["courses"].keys()):
                            if _c and _c.lower() != "nan" and _c not in _sg_courses:
                                _sg_courses.append(_c)
                        _SG_ALL = "सभी Course के लिए (Default)"
                        _sg_lock = bool(_sg_cfg.get("locked", False))
                        if st.button("🔒 Signature List Lock है — बदलने के लिए Unlock करें" if _sg_lock else "🔓 Signature List Lock करें",
                                     key="p3_sg_lock_btn", use_container_width=True, type="primary" if _sg_lock else "secondary"):
                            _sg_cfg["locked"] = not _sg_lock
                            p3_sign_save(_sg_cfg)
                            st.rerun()
                        if _sg_lock:
                            st.info("🔒 Signature List Lock है — नाम, Sign और Size बदले नहीं जा सकते। बदलना हो तो ऊपर के बटन से Unlock करें।")
                        st.markdown("""<style>
[class*="st-key-p3_sg_"][class*="_sz"] input{font-weight:800;font-size:18px;text-align:center;color:#0F2A4A;}
[class*="st-key-p3_sg_"][class*="_sz"] [data-baseweb="input"]{border:2px solid #C9973F;border-radius:12px;overflow:hidden;background:#FFFBF2;}
[class*="st-key-p3_sg_"][class*="_sz"] button{background:#0F2A4A;color:#fff;border:0;font-weight:800;}
[class*="st-key-p3_sg_"][class*="_sz"] button:hover:not(:disabled){background:#C9973F;color:#0F2A4A;}
[class*="st-key-p3_sg_"][class*="_sz"] button:disabled{opacity:.45;}
[class*="st-key-p3_sg_"][class*="_rot"] input{font-weight:800;font-size:16px;text-align:center;color:#0F2A4A;}
[class*="st-key-p3_sg_"][class*="_rot"] [data-baseweb="input"]{border:2px solid #2F6FDB;border-radius:12px;overflow:hidden;background:#F2F7FF;}
[class*="st-key-p3_sg_"][class*="_rot_"] button{font-size:18px;font-weight:800;}
.sgsz-cap{margin-top:2px;text-align:center;font-size:12px;color:#5a6577;}
</style>""", unsafe_allow_html=True)
                        st.caption("हर Course के लिए अलग नाम रख सकते हैं। किसी Course के लिए अलग नाम सेव नहीं है तो Default वाले नाम आएँगे। "
                                   "नाम खाली छोड़ेंगे तो सिर्फ़ पद (Designation) छपेगा।")
                        _sg_sel = st.selectbox("किस Course की list बदलनी है?", [_SG_ALL] + _sg_courses, key="p3_sg_sel")
                        _sg_cur = _sg_cfg["default"] if _sg_sel == _SG_ALL else _sg_cfg["courses"].get(_sg_sel, _sg_cfg["default"])
                        if _sg_sel != _SG_ALL and _sg_sel not in _sg_cfg["courses"]:
                            st.info("इस Course के लिए अलग नाम अभी सेव नहीं है — अभी Default वाले नाम आ रहे हैं। नीचे बदलकर सेव करने पर सिर्फ़ इसी Course के लिए लगेंगे।")
                        _dept_cur = _sg_cfg.get("dept_default", "") if _sg_sel == _SG_ALL else _sg_cfg.get("dept_courses", {}).get(_sg_sel, _sg_cfg.get("dept_default", ""))
                        _dept_new = st.text_input("🏢 विभाग / Department (Organized by)", value=_dept_cur, key=f"p3_dept_{abs(hash(_sg_sel))}", disabled=_sg_lock,
                                                  placeholder="जैसे: विधि विभाग / Department of Law",
                                                  help="PDF / Print में इस Course के पेज पर कॉलेज के नाम के नीचे 'Organized by :- ...' छपेगा। खाली रखेंगे तो कुछ नहीं छपेगा।")
                        _sg_new = []
                        _sg_ck = f"p3_sg_{abs(hash(_sg_sel))}_cnt"
                        if _sg_ck not in st.session_state:
                            st.session_state[_sg_ck] = len(_sg_cur)
                        _sg_cnt = int(st.session_state[_sg_ck])
                        _ab1, _ab2, _ab3 = st.columns([2, 2, 3])
                        if _ab1.button(f"➕ और Sign जोड़ें ({_sg_cnt}/{P3_SIGN_MAX})", key="p3_sg_add", use_container_width=True,
                                       disabled=_sg_lock or _sg_cnt >= P3_SIGN_MAX,
                                       help="किसी भी व्यक्ति की Sign / पद जोड़ें (ज़्यादा से ज़्यादा 6)"):
                            st.session_state[_sg_ck] = _sg_cnt + 1
                            st.rerun()
                        if _ab2.button("➖ आख़िरी Sign हटाएँ", key="p3_sg_less", use_container_width=True,
                                       disabled=_sg_lock or _sg_cnt <= 1):
                            st.session_state[_sg_ck] = _sg_cnt - 1
                            st.rerun()
                        _ab3.caption("➕ / ➖ के बाद नीचे **💾 Signature List सेव करें** ज़रूर दबाएँ।")
                        _hc1, _hc2, _hc3, _hc4 = st.columns([3, 3, 3, 2])
                        _hc1.markdown("**पद / Designation**")
                        _hc2.markdown("**नाम / Name**")
                        _hc3.markdown("**✍️ Sign Upload (फोटो)**")
                        _hc4.markdown("**📏 Sign Size (%)**")
                        _sg_blank = {"designation": "", "name": "", "img": "", "size": 100}
                        for _i in range(_sg_cnt):
                            _sgc_i = _sg_cur[_i] if _i < len(_sg_cur) else _sg_blank
                            _x1, _x2, _x3, _x4 = st.columns([3, 3, 3, 2])
                            _kd = f"p3_sg_{abs(hash(_sg_sel))}_{_i}_d"
                            _kn = f"p3_sg_{abs(hash(_sg_sel))}_{_i}_n"
                            _ku = f"p3_sg_{abs(hash(_sg_sel))}_{_i}_u"
                            _d_ = _x1.text_input(f"पद {_i + 1}", value=_sgc_i["designation"], key=_kd, label_visibility="collapsed", disabled=_sg_lock)
                            _n_ = _x2.text_input(f"नाम {_i + 1}", value=_sgc_i["name"], key=_kn, label_visibility="collapsed", placeholder="नाम लिखें", disabled=_sg_lock)
                            _up_ = _x3.file_uploader(f"Sign {_i + 1}", type=["png", "jpg", "jpeg"], key=_ku, label_visibility="collapsed", disabled=_sg_lock)
                            _sz_ = _x4.number_input(f"Size {_i + 1}", min_value=40, max_value=250, value=p3_sign_size_val(_sgc_i.get("size")), step=5, format="%d",
                                                    key=f"p3_sg_{abs(hash(_sg_sel))}_{_i}_sz", label_visibility="collapsed", disabled=_sg_lock,
                                                    help="− / + दबाएँ या सीधे नंबर लिखें (40 से 250)। 100% = normal, उससे कम = छोटी, ज़्यादा = बड़ी Sign।")
                            _x4.markdown(f'<div class="sgsz-cap">{"🔹 Normal" if int(_sz_) == 100 else ("🔸 बड़ी" if int(_sz_) > 100 else "🔸 छोटी")} · <b>{int(_sz_)}%</b></div>', unsafe_allow_html=True)
                            _rk = f"p3_sg_{abs(hash(_sg_sel))}_{_i}_rot"
                            _rot_ = _x4.number_input(f"Rotate {_i + 1}", min_value=-180, max_value=180, value=p3_sign_rot_val(_sgc_i.get("rot")), step=5,
                                                     format="%d", key=_rk, label_visibility="collapsed", disabled=_sg_lock,
                                                     help="Sign ko घुमाएँ: + = घड़ी की दिशा में, − = उल्टी दिशा में। सीधे नंबर भी लिख सकते हैं।")
                            _rb1, _rb2, _rb3 = _x4.columns(3)
                            _rb1.button("↺", key=_rk + "_l", help="90° उल्टी दिशा में", disabled=_sg_lock, use_container_width=True,
                                        on_click=lambda k=_rk: st.session_state.update({k: p3_sign_rot_val(st.session_state.get(k, 0) - 90)}))
                            _rb2.button("↻", key=_rk + "_r", help="90° घड़ी की दिशा में", disabled=_sg_lock, use_container_width=True,
                                        on_click=lambda k=_rk: st.session_state.update({k: p3_sign_rot_val(st.session_state.get(k, 0) + 90)}))
                            _rb3.button("0°", key=_rk + "_z", help="सीधा करें", disabled=_sg_lock, use_container_width=True,
                                        on_click=lambda k=_rk: st.session_state.update({k: 0}))
                            _x4.markdown(f'<div class="sgsz-cap">🔄 Rotate · <b>{int(_rot_)}°</b></div>', unsafe_allow_html=True)
                            _img_ = _sgc_i.get("img", "")
                            _img_err = ""
                            if _up_ is not None:
                                try:
                                    _img_ = p3_sign_img_uri(_up_.getvalue())
                                except Exception as _e:
                                    _img_err = f"फोटो पढ़ नहीं पाए: {_e}"
                            if _img_err:
                                _x3.error(_img_err)
                            elif _img_:
                                _x3.image(p3_sign_trim(_img_, _rot_), width=120, caption="नई Sign (सेव करना बाकी)" if _up_ is not None else "सेव की हुई Sign")
                                if _up_ is None and not _sg_lock and _x3.button("🗑️ Sign हटाएँ", key=f"p3_sg_{abs(hash(_sg_sel))}_{_i}_rm"):
                                    if _sg_sel == _SG_ALL:
                                        _sg_cfg["default"][_i]["img"] = ""
                                    else:
                                        _tmp = _sg_cfg["courses"].get(_sg_sel) or [dict(x) for x in _sg_cfg["default"]]
                                        _tmp[_i]["img"] = ""
                                        _sg_cfg["courses"][_sg_sel] = _tmp
                                    p3_sign_save(_sg_cfg)
                                    st.rerun()
                            _sg_new.append({"designation": _d_.strip(), "name": _n_.strip(), "img": _img_, "size": int(_sz_), "rot": int(_rot_)})
                        _sb1, _sb2 = st.columns(2)
                        with _sb1:
                            if st.button("💾 Signature List सेव करें", key="p3_sg_save", type="primary", use_container_width=True, disabled=_sg_lock):
                                if _sg_sel == _SG_ALL:
                                    _sg_cfg["default"] = _sg_new
                                    _sg_cfg["dept_default"] = _dept_new.strip()
                                else:
                                    _sg_cfg["courses"][_sg_sel] = _sg_new
                                    _sg_cfg.setdefault("dept_courses", {})[_sg_sel] = _dept_new.strip()
                                p3_sign_save(_sg_cfg)
                                st.success("✅ Signature List और Department सेव हो गए — Preview / PDF / Print में दिखेंगे।")
                                st.rerun()
                        with _sb2:
                            if _sg_sel != _SG_ALL and (_sg_sel in _sg_cfg["courses"] or _sg_sel in _sg_cfg.get("dept_courses", {})) and st.button("↩️ इस Course का अलग नाम हटाएँ", key="p3_sg_reset", disabled=_sg_lock, use_container_width=True):
                                _sg_cfg["courses"].pop(_sg_sel, None)
                                _sg_cfg.get("dept_courses", {}).pop(_sg_sel, None)
                                st.session_state.pop(_sg_ck, None)
                                p3_sign_save(_sg_cfg)
                                st.rerun()

                        # 📋 Save ki hui Signature List — list (table) form me
                        _sg_saved = p3_sign_load()
                        _sg_rows = []
                        for _d in _sg_saved["default"]:
                            _sg_rows.append({"Course": _SG_ALL, "Department": _sg_saved.get("dept_default", ""),
                                             "पद / Designation": _d.get("designation", ""), "नाम / Name": _d.get("name", ""),
                                             "Sign": "✅" if _d.get("img") else "—"})
                        for _cn, _lst in _sg_saved["courses"].items():
                            for _d in _lst:
                                _sg_rows.append({"Course": _cn, "Department": _sg_saved.get("dept_courses", {}).get(_cn, ""),
                                                 "पद / Designation": _d.get("designation", ""), "नाम / Name": _d.get("name", ""),
                                                 "Sign": "✅" if _d.get("img") else "—"})
                        st.markdown("**📋 सेव की हुई Signature List**")
                        st.dataframe(pd.DataFrame(_sg_rows), use_container_width=True, hide_index=True)

                    _p3_fit_on = st.session_state.get("p3_autofit", False)
                    st.button("✅ Column Autofit चालू है (बंद करने के लिए दबाएँ)" if _p3_fit_on else "↔️ Column Autofit करें (PDF / Print)",
                              key="p3_autofit_btn", use_container_width=True,
                              type="primary" if _p3_fit_on else "secondary",
                              on_click=lambda: st.session_state.update(p3_autofit=not st.session_state.get("p3_autofit", False)))

                    _p3_photo = pphoto_button("p3")      # 📷 Photo Column button
                    _fname = f"admission_form_entries_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}"
                    _p3_css, _p3_pages, _p3_grp = p3_build_report_pages_grouped(
                        _p3_view, _p3_print_cols,
                        find_college_logo_uri() or get_image_base64(st.session_state.pre_login_config.get("logo_path", "logo pratap.png")),
                        find_short_term_logo_uri(), show_photo=_p3_photo, sign_cfg=p3_sign_load())
                    if len(_p3_grp) > 1:
                        st.info(f"📑 Course / Session अलग-अलग हैं, इसलिए PDF / Print में {len(_p3_grp)} अलग हिस्से बनेंगे (हर हिस्से के अलग page): "
                                + " | ".join(f"{c or '—'} · {se or '—'} ({n})" for c, se, n in _p3_grp))
                    _p3_html = """
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap" rel="stylesheet">
<style>
 body{margin:0;font-family:"Segoe UI",Arial,sans-serif;background:transparent;}
 .bar{display:flex;gap:16px;}
 .bar button{flex:1;height:46px;border:0;border-radius:10px;color:#fff;font-size:15px;font-weight:700;cursor:pointer;
   box-shadow:0 3px 8px rgba(0,0,0,.22);transition:all .15s;font-family:inherit;}
 .bar button:hover{filter:brightness(1.08);transform:translateY(-1px);}
 .bar button:active{transform:translateY(0);}
 .bar button:disabled{opacity:.65;cursor:wait;}
 #pdfBtn{background:linear-gradient(135deg,#E04B4B,#B02A2A);}
 #prBtn{background:linear-gradient(135deg,#2F6FDB,#1B4A9C);}
 #area{position:absolute;left:-12000px;top:0;width:1062px;background:#fff;}
 __CSS__
 @media print{ .bar{display:none;} #area{position:static;width:auto;} @page{size:A4 landscape;margin:8mm;} }
</style>
<div class="bar">
  <button id="pdfBtn" onclick="mkpdf()">📄 PDF डाउनलोड</button>
  <button id="prBtn" onclick="window.print()">🖨️ Print</button>
</div>
<div id="area">__PAGES__</div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js"></script>
<script>
async function mkpdf(){
  var b=document.getElementById('pdfBtn');
  if(!window.html2pdf){alert('PDF library load nahi hui (internet check karein). Tab tak 🖨️ Print -> Save as PDF use karein.');return;}
  b.disabled=true; b.textContent='⏳ बन रही है...';
  // Hindi font pehle pura load ho jaye (warna akshar toot jate hain)
  try{
    await document.fonts.load('400 14px "Noto Sans Devanagari"','अआइईकखगप्रताप');
    await document.fonts.load('700 14px "Noto Sans Devanagari"','अआइईकखगप्रताप');
    await document.fonts.ready;
  }catch(e){}
  // area ko screen se bahar (left:-12000px) rakha gaya hai -> uska clone seedha visible position me do, warna PDF blank aati hai
  var el=document.getElementById('area').cloneNode(true);
  el.removeAttribute('id');
  el.style.position='static'; el.style.left='0'; el.style.top='0'; el.style.width='1062px';
  el.style.background='#fff'; el.style.color='#000';
  html2pdf().set({margin:8,filename:'__FNAME__.pdf',image:{type:'jpeg',quality:0.98},
    html2canvas:{scale:2,scrollX:0,scrollY:0,windowWidth:1062},jsPDF:{unit:'mm',format:'a4',orientation:'landscape'},
    pagebreak:{mode:['css']}})
   .from(el).save().then(function(){b.disabled=false;b.textContent='📄 PDF डाउनलोड';});
}
</script>
"""
                    _p3_html = _p3_html.replace("__CSS__", _p3_css).replace("__PAGES__", _p3_pages).replace("__FNAME__", _fname)

                    _ex_c1, _ex_c2 = st.columns([1, 2])
                    with _ex_c1:
                        st.download_button("📥 Excel डाउनलोड (.xlsx)",
                                           data=dataframe_to_excel_bytes(_p3_view, "Admission Forms"),
                                           file_name=f"{_fname}.xlsx",
                                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                           key="p3_excel_download", use_container_width=True)
                    with _ex_c2:
                        components.html(_p3_html, height=56)
                    st.caption("📄 PDF / 🖨️ Print A4 Landscape में बनता है। PDF बनने में कुछ सेकंड लग सकते हैं।")

                    # 👁️ Print / PDF Preview — jo page PDF / Print me banenge, wahi download se pehle yahan dikhte hain
                    # बड़ा button: एक बार दबाने पर Preview खुलेगा, दोबारा दबाने पर बंद
                    _p3_prev_on = st.session_state.get("p3_preview_on", False)
                    st.button("✖️ Preview बंद करें" if _p3_prev_on else "👁️ Print / PDF का Preview देखें",
                              key="p3_preview_btn", use_container_width=True,
                              type="secondary" if _p3_prev_on else "primary",
                              on_click=lambda: st.session_state.update(p3_preview_on=not st.session_state.get("p3_preview_on", False)))
                    if _p3_prev_on:
                        _p3_prev_html = """
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;700&display=swap" rel="stylesheet">
<style>
 html,body{margin:0;padding:0;background:#E9EDF3;font-family:"Segoe UI",Arial,sans-serif;}
 #wrap{padding:10px 0;}
 #sheet{width:1062px;transform-origin:top left;background:#fff;box-shadow:0 2px 12px rgba(15,42,74,.25);}
 __CSS__
</style>
<div id="wrap"><div id="sheet">__PAGES__</div></div>
<script>
function fit(){
  var s=document.getElementById('sheet'), w=document.body.clientWidth-20;
  var k=Math.min(1, w/1062);
  s.style.transform='scale('+k+')';
  s.style.marginLeft='10px';
  document.getElementById('wrap').style.height=(s.offsetHeight*k+20)+'px';
}
window.addEventListener('load',fit); window.addEventListener('resize',fit);
if(document.fonts&&document.fonts.ready){document.fonts.ready.then(fit);}
setTimeout(fit,400);
</script>
"""
                        _p3_prev_html = _p3_prev_html.replace("__CSS__", _p3_css).replace("__PAGES__", _p3_pages)
                        st.caption("👁️ यह A4 Landscape पेजों का Preview है (स्क्रीन के हिसाब से छोटा दिखता है)। ठीक लगे तो ऊपर 📄 PDF डाउनलोड / 🖨️ Print दबाएँ।")
                        components.html(_p3_prev_html, height=780, scrolling=True)

            with st.expander("📑 Excel के कॉलम्स"):
                st.write(", ".join(P1_FORM_COLUMNS))

        # ----------------------------------------------------------------------
        # P4, P5, P6, P7: PLACEHOLDER PANELS (har panel ka kaam baad me jodna hai)
        # ----------------------------------------------------------------------
        elif current_panel_id == "P6":
            p3s_css()
            st.session_state.setdefault("p6_locked", True)
            _p6_locked = st.session_state["p6_locked"]
            _p6_badge = ('<span class="p3-badge lock">🔒 Locked</span>' if _p6_locked else
                         ('<span class="p3-badge edit">✏️ Data Entry ON</span>' if st.session_state.get("p6_entry_mode", True)
                          else '<span class="p3-badge unlock">🔓 Unlocked</span>'))
            p3s_hero("🧮", get_panel_title('P6'),
                     f"Marks ({P6_TOTAL_MARKS} में से) की entry: ✏️ हाथ से भरें या 📤 photo से अपने आप भरवाएँ → 💾 Save to Database। "
                     "Search करें, सारे column यहीं दिखते रहेंगे; P7 में सिर्फ़ Grade जाएगा।", _p6_badge)
            _p6_msg = st.session_state.pop("p6_msg", None)
            if _p6_msg:
                st.success(_p6_msg)
            _p6_err = st.session_state.pop("p6_msg_err", None)
            if _p6_err:
                st.error(_p6_err)
            st.session_state.setdefault("p6_entry_mode", True)
            st.session_state.setdefault("p6_show_upload", False)
            st.session_state.setdefault("p6_ver", 0)
            _p6_draft = p6_draft_load()
            _p6_stu = p67_students()
            # 🆕 P6 me hamesha P8 Master ke SAB students aur unke saare column (Form No., Name, Father, Marks, Percentage) dikhte hain.
            # Marks: abhi ka badla hua (unsaved) ya pehle se Save kiya hua. P7 me sirf Grade jaata hai.
            _sv = p6_marks_load()
            _sync = {fn: _p6_draft.get(fn, _sv.get(fn, "")) for fn in _p6_stu["Form No."].tolist()}
            if _sync != _p6_draft:
                p6_draft_save(_sync)
                _p6_draft = _sync
            _p6_top = st.container()
            _p6_pr = st.container()
            _p6_body = st.container()

            # ---- buttons (Data Entry Mode | Blank List | Save to Database | Upload Image) ----
            with _p6_top:
                _save_clicked = False
                _lk1, _lk_sp = st.columns([1, 3])
                with _lk1:
                    if st.button("🔓 Unlock करें" if _p6_locked else "🔒 Lock करें", key="p6_lock_btn", use_container_width=True,
                         type="primary" if _p6_locked else "secondary",
                         help="Lock होने पर list सिर्फ़ देखी जा सकती है — marks बदलना, Blank List, Save और Upload बंद रहते हैं।"):
                        st.session_state["p6_locked"] = not _p6_locked
                        st.rerun()
                if _p6_locked:
                    st.markdown('<div class="p3-hint">🔒 अभी list सिर्फ़ देखने के लिए है। Marks भरने / बदलने के लिए <b>🔓 Unlock करें</b> दबाएँ।</div>', unsafe_allow_html=True)
                else:
                    st.markdown('<div class="p3-hint">🔓 Unlocked — marks भरें / बदलें और <b>💾 Save to Database</b> दबाएँ। काम होने पर <b>🔒 Lock करें</b>।</div>', unsafe_allow_html=True)
                if not _p6_locked:
                    _b1, _b2, _b3, _b4 = st.columns(4)
                    _mode_on = st.session_state["p6_entry_mode"]
                    if _b1.button("✏️ Data Entry Mode: ON" if _mode_on else "👁️ Data Entry Mode: OFF", key="p6_btn_mode", use_container_width=True):
                        st.session_state["p6_entry_mode"] = not _mode_on
                        st.rerun()
                    if _b2.button("📄 Blank List", key="p6_btn_blank", use_container_width=True,
                                  help="सारे marks खाली करके Blank / Sign List बनाता है (Database के Save marks नहीं हटते)।"):
                        _all = p67_students()["Form No."].tolist()
                        if not _all:
                            st.session_state["p6_msg_err"] = (f"P8 Master Database में {st.session_state.get('p67_master_rows', 0)} rows हैं पर कोई student list नहीं बनी "
                                                              f"(ID / Application Number खाली या दोहराया हुआ: {st.session_state.get('p67_skipped', 0)} rows)।")
                        else:
                            p6_draft_save({fn: "" for fn in _all})
                            st.session_state["p6_ver"] += 1
                            st.session_state["p6_msg"] = f"📄 {len(_all)} students की Blank List बन गई (Database के Save marks वैसे ही हैं — नए marks भरकर Save करें)।"
                        st.rerun()
                    _save_clicked = _b3.button("💾 Save to Database", key="p6_btn_save", type="primary", use_container_width=True,
                                               disabled=not _p6_draft)
                    if _b4.button("📤 Upload Image", key="p6_btn_upload", use_container_width=True, disabled=not _p6_draft,
                                  help="Marks list की photo — नंबर अपने आप भर जाएँगे।"):
                        st.session_state["p6_show_upload"] = not st.session_state["p6_show_upload"]
                        st.rerun()
                _p6_sign = st.session_state.get("p6_sign", False)
                if st.button("❌ Sign Column हटाएँ" if _p6_sign else "✍️ Sign Column जोड़ें", key="p6_btn_sign"):
                    st.session_state["p6_sign"] = not _p6_sign
                    st.rerun()
                _p6_stu = p67_students()
                st.caption(f"📚 सूची का स्रोत: {st.session_state.get('p67_source')} — Master में {st.session_state.get('p67_master_rows', 0)} rows | "
                           f"list में आने लायक students: {len(_p6_stu)} | पहले से Save marks: {len(p6_marks_load())}")
                if st.session_state.get("p67_skipped"):
                    st.warning(f"⚠️ Master में {st.session_state['p67_skipped']} rows बिना ID / दोहरे ID की हैं — वे list में नहीं आईं।")

            # ---- photo se marks ----
            if st.session_state["p6_show_upload"] and _p6_draft and not _p6_locked:
                with _p6_body:
                    _imgs = st.file_uploader("📤 Marks list की photo (JPG / PNG) — नंबर अपने आप भर जाएँगे", type=["jpg", "jpeg", "png", "webp"],
                                             accept_multiple_files=True, key=f"p6_img_{st.session_state['p6_ver']}")
                    _done = st.session_state.setdefault("p6_ocr_done", set())
                    for _f in (_imgs or []):
                        _sig = f"{_f.name}|{_f.size}"
                        if _sig in _done:
                            continue
                        with st.spinner(f"🔍 {_f.name} पढ़ी जा रही है..."):
                            _durl = p2_image_to_data_url(_f.getvalue(), _f.type or "image/jpeg")
                            _rows, _err = p6_ocr_marks_image(_durl)
                        if _err:
                            st.error(f"{_f.name}: {_err}")
                            continue
                        _dfm = p6_draft_df(_p6_draft)
                        _fill, _bad = p6_apply_ocr(_rows or [], _dfm)
                        _p6_draft.update(_fill)
                        p6_draft_save(_p6_draft)
                        _done.add(_sig)
                        st.session_state["p6_ver"] += 1
                        st.session_state["p6_msg"] = f"✅ {_f.name}: {len(_fill)} students के marks photo से भर गए।" + (
                            f" ⚠️ {len(_bad)} row नहीं मिलीं: " + " | ".join(_bad[:8]) if _bad else "")
                        st.rerun()

            with _p6_body:
                if not _p6_draft:
                    st.info("📋 P8 Master Database में अभी कोई student नहीं है — इसलिए P6 खाली है।")
                    _p6_cols = ["Form No.", "Student Name", "Father Name", "Marks Obtained", "Percentage"] + (["Signature"] if st.session_state.get("p6_sign", False) else [])
                    st.dataframe(pd.DataFrame(columns=_p6_cols), hide_index=True, use_container_width=True)
                    st.caption(f"🔎 P8 Master Database: {st.session_state.get('p67_master_rows', 0)} rows | list में आने लायक students: {len(_p6_stu)} | "
                               f"marks पहले Save: {sum(1 for f in _p6_stu['Form No.'] if f in p6_marks_load())} | बिना ID/दोहरे ID वाली rows: {st.session_state.get('p67_skipped', 0)}")
                else:
                    _p6df = p6_draft_df(_p6_draft)
                    _done_n = int(_p6df["Marks Obtained"].notna().sum())
                    p3s_stats([(len(_p6df), "👥 कुल students"), (_done_n, "✅ Marks भरे"), (len(_p6df) - _done_n, "⏳ बाकी"),
                               (len(p6_marks_load()), "💾 Database में Save marks")])
                    _p6df["Percentage"] = [p67_pct_text(_x) for _x in _p6df["Marks Obtained"]]
                    if st.session_state.get("p6_sign", False):
                        _p6df["Signature"] = ""
                    p3s_sec("📋 Marks की सूची")
                    if st.session_state["p6_entry_mode"] and not _p6_locked:
                        # 🔎 P3 jaisa कॉलम-वार सर्च — filter me sirf match hui rows editor me aati hain, baaki rows ke marks vaise hi rehte hain
                        _p6v, _p6act, _p6sig = p3s_colsearch(_p6df, "p6")
                        if _p6v.empty:
                            st.info("🔎 कोई रिकॉर्ड मैच नहीं हुआ।")
                            _p6ed = _p6v
                        else:
                            _p6ed = st.data_editor(
                                _p6v, hide_index=True, use_container_width=True, num_rows="fixed",
                                disabled=["Form No.", "Student Name", "Father Name", "Percentage", "Signature"],
                                column_config={"Marks Obtained": st.column_config.NumberColumn(
                                    f"Marks Obtained (/{P6_TOTAL_MARKS})", min_value=0, max_value=P6_TOTAL_MARKS, step=0.5, format="%g")},
                                key=f"p6_editor_{st.session_state['p6_ver']}_{_p6sig}")
                        _cur = {str(_fn).strip(): ("" if pd.isna(_mk) else f"{float(_mk):g}")
                                for _fn, _mk in zip(_p6df["Form No."], _p6df["Marks Obtained"])}
                        for _, _r in _p6ed.iterrows():
                            _cur[str(_r["Form No."]).strip()] = "" if pd.isna(_r["Marks Obtained"]) else f"{float(_r['Marks Obtained']):g}"
                    else:
                        # 🔒 P3 (Lock mode) jaisi table: header ke neeche हर कॉलम का सर्च बॉक्स, header par click = Sort
                        st.caption("🔎 हर कॉलम के नीचे के बॉक्स में टाइप करके सर्च करें, हेडर पर क्लिक करके Sort (▲/▼) करें।")
                        _p6disp = _p6df.copy()
                        _p6disp["Marks Obtained"] = [_p3s_cell(_x) for _x in _p6disp["Marks Obtained"]]
                        render_inline_filter_table(_p6disp, height=520)
                        _p6ed, _cur = _p6df, dict(_p6_draft)
                    if _cur != {k: (f"{float(v):g}" if p67_num(v) is not None else "") for k, v in _p6_draft.items()}:
                        p6_draft_save(_cur)           # haath se badle marks bhi draft me yaad rahe
                        _p6_draft = _cur
                    st.caption("💾 Save to Database दबाने पर marks सेव होंगे और P7 में उनका Grade दिखेगा। यह list वैसी ही रहेगी।")

            # ---- Save to Database ----
            if _save_clicked and _p6_draft:
                _to_save = {k: v for k, v in _p6_draft.items() if p67_num(v) is not None}
                _m = p6_marks_load()
                _m.update(_to_save)
                p6_marks_save(_m)
                p6_draft_save({})                 # draft saaf -> agli baar P6 Save hue marks ke saath hi dikhega
                st.session_state["p6_locked"] = True      # Save ke baad list wapas Lock (P3 jaisa)
                st.session_state["p6_ver"] += 1
                st.session_state["p6_ocr_done"] = set()
                st.session_state["p6_show_upload"] = False
                st.session_state["p6_msg"] = f"🎉 {len(_to_save)} students के Marks सेव हुए — P6 में सारे column वैसे ही दिखेंगे, P7 में सिर्फ़ Grade जाएगा।"
                st.rerun()

            # ---- Print / PDF (sign list) ----
            if _p6_draft:
                with _p6_pr:
                    _p6_out = p6_draft_df(_p6_draft)[["Form No.", "Student Name", "Father Name", "Marks Obtained"]].copy()
                    _p6_out["Marks Obtained"] = [("" if pd.isna(_x) else f"{_x:g}") for _x in _p6_out["Marks Obtained"]]
                    p67_export_block(_p6_out, "Marks / Sign List", f"sign_list_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}",
                                     "p6_excel_download", sign=st.session_state.get("p6_sign", False), excel=False)

        elif current_panel_id == "P7":
            p3s_css()
            p3s_hero("🏆", get_panel_title('P7'),
                     "Form No., Student Name, Father Name और Grade — सिर्फ़ Grade P7 में आता है — P6 में 💾 Save to Database दबाने पर। Search, Sort, Excel / PDF / Print।",
                     '<span class="p3-badge info">🔎 Search + Sort</span>')
            _p7 = p67_base_df()
            if _p7.empty:
                st.info("P8 Master Database में अभी कोई student नहीं है — इसलिए P7 खाली है।")
                st.dataframe(pd.DataFrame(columns=["Form No.", "Student Name", "Father Name", "Grade"] + (["Signature"] if st.session_state.get("p7_sign", False) else [])),
                             hide_index=True, use_container_width=True)
            else:
                _p7["Grade"] = [p67_grade(_x) for _x in _p7["Marks Obtained"]]
                _p7_out = _p7[["Form No.", "Student Name", "Father Name", "Grade"]]
                _p7_done = int(_p7["Marks Obtained"].notna().sum())
                p3s_stats([(len(_p7), "👥 कुल students"), (_p7_done, "🏆 Grade मिला"), (len(_p7) - _p7_done, "⏳ Marks Save नहीं")])
                _scale = " | ".join(f"{_g}: {_min}%+" for _min, _g in P7_GRADE_SCALE) + f" | {P7_FAIL_GRADE}: {P7_GRADE_SCALE[-1][0]}% से कम"
                st.caption(f"📋 Grade scale — {_scale}  (जिनके Marks अभी Save नहीं हुए, उनका Grade '—')")
                _p7_sign = st.session_state.get("p7_sign", False)
                if st.button("❌ Sign Column हटाएँ" if _p7_sign else "✍️ Sign Column जोड़ें", key="p7_btn_sign"):
                    st.session_state["p7_sign"] = not _p7_sign
                    st.rerun()
                p3s_sec("📋 Result की सूची")
                st.caption("🔎 हर कॉलम के नीचे के बॉक्स में टाइप करके सर्च करें, हेडर पर क्लिक करके Sort (▲/▼) करें।")
                render_inline_filter_table(_p7_out.assign(Signature="") if _p7_sign else _p7_out, height=520)
                p3s_sec("📤 Export / Print")
                p67_export_block(_p7_out, "Result List", f"result_list_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}", "p7_excel_download", sign=_p7_sign)

        elif current_panel_id == "P4":
            p3s_css()
            p3s_hero("📋", get_panel_title('P4'),
                     "P8 Master Database के सभी students — S4.1 Signature वाली Attendance List (A4 Portrait) और S4.2 Date-wise P / A Register (A4 Landscape)।",
                     '<span class="p3-badge info">🔎 Search + Sort</span>')
            _p4 = p67_students()
            if _p4.empty:
                st.info("📋 P8 Master Database में अभी कोई student नहीं है — इसलिए Attendance List खाली है।")
            else:
                _p4_all = _p4
                _t41, _t42 = st.tabs(["S4.1 — ✍️ Signature वाली List", "S4.2 — 🗓️ Date-wise P / A Register"])
                with _t41:
                    _a0, _a0b = st.columns([3, 1])
                    _p4_course_in = _a0.text_input("🎓 Name of Applied Certificate Course (heading में)", value=P1_DEFAULT_COURSE, key="p4_course")
                    _p4_dur_in = _a0b.text_input("⏱️ Duration (heading में)", value=P1_DEFAULT_DURATION, key="p4_duration")
                    _p4_course, _p4_dur = p1_default_course_duration(_p4_course_in, _p4_dur_in)  # खाली हो तो default
                    _a2, _a3 = st.columns(2)
                    _p4_date = _a2.text_input("📅 Date", value=pd.Timestamp.now().strftime("%d/%m/%Y"), key="p4_date")
                    _p4_sort = _a3.selectbox("↕️ Order", ["Form No. के क्रम में", "Name A → Z", "Master के क्रम में"], key="p4_sort")
                    if _p4_sort == "Name A → Z":
                        _p4 = _p4.sort_values("Student Name", key=lambda c: c.str.lower()).reset_index(drop=True)
                    elif _p4_sort == "Form No. के क्रम में":
                        _p4 = _p4.sort_values("Form No.", key=lambda c: c.map(_cce_nat_key)).reset_index(drop=True)
                    p3s_stats([(len(_p4), "👥 कुल students"), (_p4_date.strip() or "—", "📅 Date"), (_p4_sort, "↕️ Order")])
                    p3s_sec("📋 Attendance की सूची")
                    st.caption("🔎 हर कॉलम के नीचे के बॉक्स में टाइप करके सर्च करें, हेडर पर क्लिक करके Sort (▲/▼) करें।")
                    render_inline_filter_table(_p4.assign(Signature=""), height=520, sync_key="p4")
                    p3s_sec("📤 Export / Print")
                    _p4_title = "Attendance List" + (f" | Date: {_p4_date.strip()}" if _p4_date.strip() else "")
                    _p4_sub = f"{_p4_course} | {_p4_dur}"   # 🟢 label के बिना, सिर्फ़ Course | Duration
                    p67_export_block(_p4, _p4_title, f"attendance_list_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}", "p4_excel_download", sign=True, show_date=False, landscape=False, subtitle=_p4_sub, sync_key="p4")
                with _t42:
                    _today = pd.Timestamp.now().date()
                    _b1, _b1d = st.columns([3, 1])
                    _b5, _b4 = st.columns(2)
                    _b2, _b3 = st.columns(2)
                    _r_course_in = _b1.text_input("🎓 Name of Applied Certificate Course (heading में)", value=P1_DEFAULT_COURSE, key="p4r_course")
                    _r_dur_in = _b1d.text_input("⏱️ Duration (heading में)", value=P1_DEFAULT_DURATION, key="p4r_duration")
                    _r_course, _r_dur = p1_default_course_duration(_r_course_in, _r_dur_in)  # खाली हो तो default
                    _r_from = _b2.date_input("📅 किस Date से", value=_today, format="DD/MM/YYYY", key="p4r_from")
                    _r_to = _b3.date_input("📅 किस Date तक", value=_today + pd.Timedelta(days=14), format="DD/MM/YYYY", key="p4r_to")
                    _r_sort = _b4.selectbox("↕️ Order", ["Form No. के क्रम में", "Name A → Z", "Master के क्रम में"], key="p4r_sort")
                    _r_sy = _r_from.year if _r_from.month >= 7 else _r_from.year - 1
                    _r_session = _b5.text_input("🎓 Session", value=f"{_r_sy}-{(_r_sy + 1) % 100:02d}", key="p4r_session").strip()
                    _r_skip = conf_select("🚫 रविवार (Sunday) की date हटाएँ", value=False, key="p4r_skip_sunday")
                    st.markdown("**🎉 अपनी छुट्टी जोड़ें** (सरकारी छुट्टियाँ अपने-आप जुड़ी हैं)")
                    _r_extra = st.session_state.setdefault("p4r_extra_hol", {})
                    _h1, _h2 = st.columns(2)
                    _r_hdate = _h1.date_input("📅 छुट्टी की तारीख", value=_today, format="DD/MM/YYYY", key="p4r_hdate")
                    _r_hname = _h2.text_input("✏️ छुट्टी का नाम", key="p4r_hname")
                    if st.button("➕ छुट्टी जोड़ें", key="p4r_hadd", use_container_width=True):
                        _r_extra[f"{_r_hdate:%Y%m%d}"] = _r_hname.strip() or "अवकाश (HOLIDAY)"
                    for _k in sorted(_r_extra):
                        if st.button(f"❌ {_k[6:]}/{_k[4:6]}/{_k[:4]} — {_r_extra[_k]}", key=f"p4r_hdel_{_k}"):
                            del _r_extra[_k]
                            st.rerun()
                    _r_removed = st.multiselect("कोई सरकारी छुट्टी हटानी हो तो चुनें", list(P4_GOVT_HOLIDAYS), format_func=lambda k: f"{k[6:]}/{k[4:6]}/{k[:4]} — {P4_GOVT_HOLIDAYS[k]}", key="p4r_hremove")
                    _r_dates = p4_att_dates(_r_from, _r_to, _r_skip) if _r_from <= _r_to else []
                    if _r_from > _r_to:
                        st.error("⚠️ 'किस Date तक' वाली date, 'किस Date से' के बाद की होनी चाहिए।")
                    elif (_r_to - _r_from).days + 1 > P4_MAX_DAYS:
                        st.error(f"⚠️ एक बार में ज़्यादा से ज़्यादा {P4_MAX_DAYS} दिन (1 साल) चुनें।")
                    elif not _r_dates:
                        st.warning("⚠️ चुनी हुई range में सिर्फ़ रविवार है — दूसरी date चुनें।")
                    else:
                        _r_hol = p4_att_holidays(_r_dates, _r_extra, _r_removed)
                        _p4r = _p4_all
                        if _r_sort == "Name A → Z":
                            _p4r = _p4r.sort_values("Student Name", key=lambda c: c.str.lower()).reset_index(drop=True)
                        elif _r_sort == "Form No. के क्रम में":
                            _p4r = _p4r.sort_values("Form No.", key=lambda c: c.map(_cce_nat_key)).reset_index(drop=True)
                        _rb_a, _rb_c, _rb_b = st.columns(3)
                        with _rb_c:
                            _r_formno = pformno_button("p4r")    # 🔢 Form No. Column button
                        _r_view = _p4r if _r_formno else _p4r.drop(columns=["Form No."], errors="ignore")
                        with _rb_a:
                            _r_photo = pphoto_button("p4r")      # 📷 Photo Column button
                        with _rb_b:
                            _r_fit = pfit_button("p4r")          # ↔️ Column Autofit button
                        _r_rpp = P4_ROWS_PER_PAGE_PHOTO if _r_photo else P4_ROWS_PER_PAGE
                        _r_pages = len(p4_att_months(_r_dates)) * -(-len(_p4r) // _r_rpp)
                        p3s_stats([(len(_p4r), "👥 कुल students"), (len(_r_dates), "📅 कुल Dates"), (_r_pages, "📄 PDF के pages")])
                        p3s_sec("📋 P / A Register")
                        st.caption("✍️ Date वाले खाली box में teacher **P** (Present / उपस्थित) या **A** (Absent / अनुपस्थित) लिखें।")
                        render_inline_filter_table(_r_view.assign(**{f"{d:%d-%m}": _r_hol.get(f"{d:%Y%m%d}", "") for d in _r_dates}), height=520, sync_key="p4r")
                        p3s_sec("📤 Export / Print")
                        _r_title = "Attendance Register"
                        _r_sub = f"{_r_course} | {_r_dur}"   # 🟢 label के बिना, सिर्फ़ Course | Duration
                        _r_fname = f"attendance_register_{_r_from:%d%m%Y}_{_r_to:%d%m%Y}"
                        _x1, _x2 = st.columns([1, 2])
                        with _x1:
                            st.download_button("📥 Excel डाउनलोड (.xlsx)", data=p4_att_excel_bytes(_r_view, _r_title, _r_dates, _r_session, subtitle=_r_sub, holidays=_r_hol),
                                               file_name=f"{_r_fname}.xlsx",
                                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                               key="p4r_excel_download", use_container_width=True)
                        with _x2:
                            components.html(p4_att_print_html(_p4r, _r_title, _r_dates, _r_fname, _r_session, subtitle=_r_sub, photo=_r_photo, autofit=_r_fit, form_no=_r_formno, holidays=_r_hol, sync_key="p4r"), height=56)
                        st.caption(f"📄 PDF / 🖨️ Print A4 Landscape में बनता है — हर महीने का अलग page (एक page पर {_r_rpp} students)।")
                        if pprev_button("p4r"):                  # 👁️ Print / PDF Preview button
                            components.html(pprev_wrap(p4_att_print_html(_p4r, _r_title, _r_dates, _r_fname, _r_session, subtitle=_r_sub, photo=_r_photo, autofit=_r_fit, form_no=_r_formno, holidays=_r_hol, sync_key="p4r"), 1050), height=780, scrolling=True)

        elif current_panel_id == "P5":
            st.markdown("""
<style>
.p5-hero{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;padding:22px 28px;border-radius:18px;
  background:linear-gradient(135deg,#0F2A4A 0%,#1D4A7A 70%,#2A63A0 100%);border-bottom:4px solid #C9973F;box-shadow:0 8px 24px rgba(15,42,74,.25);margin:0 0 16px 0;}
.p5-hero .t{margin:0;color:#fff;font-size:26px;font-weight:800;line-height:1.25;}
.p5-hero .s{margin:6px 0 0 0;color:#C9D6E8;font-size:13.5px;line-height:1.5;max-width:760px;}
.p5-hero .tag{padding:8px 18px;border-radius:999px;font-weight:800;font-size:13px;color:#0F2A4A;background:linear-gradient(135deg,#F3D9A0,#C9973F);white-space:nowrap;}
.p5-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:14px;margin:0 0 18px 0;}
.p5-stat{background:#fff;border:1px solid #DCE3EC;border-left:5px solid #C9973F;border-radius:12px;padding:12px 16px;box-shadow:0 2px 10px rgba(15,42,74,.08);}
.p5-stat .v{font-size:27px;font-weight:800;color:#0F2A4A;line-height:1.1;}
.p5-stat .l{font-size:12.5px;color:#5b6675;margin-top:4px;}
.p5-sec{display:flex;align-items:center;gap:10px;font-size:17px;font-weight:800;color:#0F2A4A;margin:2px 0 10px 0;}
.p5-sec:after{content:"";flex:1;height:2px;background:linear-gradient(90deg,#C9973F,transparent);}
.p5-chips{display:flex;flex-wrap:wrap;gap:10px;margin:0 0 10px 0;}
.p5-chips span{padding:6px 14px;border-radius:999px;background:#E8F0FA;border:1px solid #C5D5EA;color:#0F2A4A;font-weight:700;font-size:13px;}
.p5-note{font-size:13px;color:#5b6675;margin:6px 0 4px 0;}
</style>""", unsafe_allow_html=True)
            p3s_css()
            _p5_qs = p5_questions_load()
            _p5_stu = p67_students()
            _p5_nans = sum(1 for _q in _p5_qs if _q.get("ans"))
            st.session_state.setdefault("p5_locked", bool(_p5_qs))   # list ho to Lock se shuru (P3 jaisa), khali ho to Unlock
            _p5_locked = st.session_state["p5_locked"]
            _p5_badge = '<span class="p3-badge lock">🔒 Locked</span>' if _p5_locked else '<span class="p3-badge unlock">🔓 Unlocked</span>'
            p3s_hero("📝", get_panel_title('P5'),
                     "Objective questions डालें → हर student को उसके Set (A–H) के हिसाब से अलग क्रम में प्रश्न मिलते हैं, ताकि नकल न हो। A4 paper, हर page पर Set व Page No.", _p5_badge)
            p3s_stats([(len(_p5_qs), "📚 Saved Questions"), (len(_p5_stu), "👥 Students (P8 Master)"),
                     (len(P5_SETS), "🅰️ Sets (A से H)"), (_p5_nans, "🔑 Answers के साथ Questions")])
            _p5_lk, _p5_lk_sp = st.columns([1, 3])
            with _p5_lk:
                if st.button("🔓 Unlock करें" if _p5_locked else "🔒 Lock करें", key="p5_lock_btn", use_container_width=True,
                     type="primary" if _p5_locked else "secondary",
                     help="Lock होने पर questions की list सिर्फ़ देखी जा सकती है — Delete और नए questions डालना बंद रहता है।"):
                    st.session_state["p5_locked"] = not _p5_locked
                    st.rerun()
            if _p5_locked:
                st.markdown('<div class="p3-hint">🔒 अभी list सिर्फ़ देखने के लिए है। Questions जोड़ने या Delete करने के लिए <b>🔓 Unlock करें</b> दबाएँ।</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div class="p3-hint">🔓 Unlocked — Questions जोड़ें, या row सिलेक्ट करके Delete करें। काम होने पर <b>🔒 Lock करें</b>।</div>', unsafe_allow_html=True)
            _p5_t1, _p5_t2 = st.tabs(["① Questions डालें", "② Papers बनाएँ / Print"])

            with _p5_t1:
                if st.session_state.get("p5_del_msg"):
                    st.success(st.session_state.pop("p5_del_msg"))
                _p5_new = None
                if not _p5_locked:
                    p3s_sec("✍️ Questions जोड़ें")
                    _p5_mode = st.radio("Questions कैसे डालेंगे?", ["✍️ Text paste करें", "📤 Excel / CSV upload करें"], horizontal=True, key="p5_mode")
                    if _p5_mode.startswith("✍️"):
                        st.caption("Format: `1. प्रश्न` फिर नीचे `A) ...  B) ...  C) ...  D) ...` (अलग-अलग line में या एक ही line में)। सही उत्तर देना हो तो `Ans: B` लिखें (Answer Key के लिए, optional)।")
                        _p5_txt = st.text_area("Questions यहाँ paste करें", height=320, key="p5_text",
                                               placeholder="1. भारत की राजधानी क्या है?\nWhat is the capital of India?\nA) मुंबई\nB) दिल्ली (Delhi)\nC) कोलकाता\nD) चेन्नई\nAns: B\n\n2. ...")
                        if st.button("🔍 Questions पढ़ें", key="p5_parse_btn", type="primary"):
                            _p5_new = p5_parse_text(_p5_txt)
                    else:
                        st.caption("Excel में: **Column 1 = Question, Column 2 से 5 = Options, Column 6 = Answer (A/B/C/D या 1-4; सिर्फ़ teacher के लिए, paper में नहीं छपेगा)**। Header row हो या न हो, दोनों चलेगा।")
                        _p5_up = st.file_uploader("Excel / CSV", type=["xlsx", "xls", "csv"], key="p5_upload")
                        if _p5_up is not None and st.button("🔍 File पढ़ें", key="p5_file_btn", type="primary"):
                            try:
                                _p5_df = pd.read_csv(_p5_up, dtype=str, encoding="utf-8-sig", header=None).fillna("") if _p5_up.name.lower().endswith(".csv") \
                                    else pd.read_excel(_p5_up, dtype=str, header=None).fillna("")
                                _p5_new = p5_parse_table(_p5_df)
                            except Exception as _e:
                                st.error(f"File पढ़ी नहीं गई: {_e}")
                if _p5_new is not None:
                    st.session_state["p5_pending"] = _p5_new
                _pend = st.session_state.get("p5_pending")
                if _pend:
                    _no_opt = [i + 1 for i, q in enumerate(_pend) if len(q["opts"]) < 2]
                    _n_ans = sum(1 for q in _pend if q["ans"])
                    st.success(f"✅ {len(_pend)} questions मिले" + (f" | सही उत्तर मिले: {_n_ans}" if _n_ans else " | (सही उत्तर नहीं दिए — Answer Key नहीं बनेगी)"))
                    if len(_pend) != 100:
                        st.warning(f"⚠️ आपने 100 questions बताए थे, यहाँ {len(_pend)} मिले — एक बार नीचे list जाँच लें।")
                    if _no_opt:
                        st.warning("⚠️ इन question numbers में 2 से कम options पहचाने गए: " + ", ".join(map(str, _no_opt[:30])))
                    if _p5_locked:
                        st.caption("🔒 Locked — Preview सिर्फ़ देखने के लिए है। Delete / Save के लिए 🔓 Unlock करें।")
                        render_inline_filter_table(p5_qs_df(_pend), height=420)
                    else:
                        st.caption("🔴 जो question हटाना है उसे नीचे टेबल में सिलेक्ट करें (बाईं ओर चेकबॉक्स; हेडर के चेकबॉक्स से सभी), फिर **🗑️ Delete Selected Rows** दबाएँ।")
                        _pv = st.session_state.setdefault("p5_pend_ver", 0)
                        _pdf, _pact, _psig = p3s_colsearch(p5_qs_df(_pend), "p5pend")
                        if _pdf.empty:
                            st.info("🔎 कोई question मैच नहीं हुआ।")
                        _pev = st.dataframe(_pdf, hide_index=True, use_container_width=True,
                                            on_select="rerun", selection_mode="multi-row", key=f"p5_pend_sel_{_pv}_{_psig}")
                        # सर्च लगा हो तब भी सिलेक्ट की गई row का असली question No. ("No." कॉलम) से सही position मिलती है
                        _ppos = [int(_pdf.iloc[i]["No."]) - 1 for i in (list(_pev.selection.rows) if _pev and _pev.selection else [])
                                 if i < len(_pdf) and int(_pdf.iloc[i]["No."]) - 1 < len(_pend)]
                        _pc1, _pc2 = st.columns([3, 1])
                        if _ppos:
                            _pc1.warning(f"⚠️ कुल {len(_ppos)} question सिलेक्ट हैं — Delete दबाने पर ये Preview से हट जाएँगे।")
                        if _pc2.button("🗑️ Delete Selected Rows", type="primary", use_container_width=True, disabled=not _ppos, key="p5_pend_del_btn"):
                            st.session_state["p5_pending"] = [q for i, q in enumerate(_pend) if i not in set(_ppos)]
                            st.session_state["p5_pend_ver"] = _pv + 1
                            st.rerun()
                        _s1, _s2 = st.columns(2)
                        if _s1.button("💾 ये Questions Save करें", key="p5_save_btn", type="primary", use_container_width=True):
                            p5_questions_save(_pend)
                            st.session_state.pop("p5_pending", None)
                            st.session_state["p5_locked"] = True      # Save ke baad list wapas Lock
                            st.success(f"🎉 {len(_pend)} questions Save हो गए — अब ② Papers बनाएँ में जाएँ।")
                            st.rerun()
                        if _s2.button("🗑️ Preview हटाएँ", key="p5_clear_pending", use_container_width=True):
                            st.session_state.pop("p5_pending", None)
                            st.rerun()
                elif _p5_qs:
                    _p5_noopt = [i + 1 for i, q in enumerate(_p5_qs) if len(q.get("opts", [])) < 2]
                    if _p5_noopt:
                        st.error("⚠️ इन questions में options नहीं मिले, इसलिए paper में options नहीं आएँगे (Question No.): " + ", ".join(map(str, _p5_noopt[:60]))
                                 + (" ..." if len(_p5_noopt) > 60 else "") + " — इन्हें Delete करके options के साथ दोबारा paste करें।")
                    p3s_sec(f"📋 Save किए हुए {len(_p5_qs)} Questions की सूची")
                    if _p5_locked:
                        st.caption("🔒 Locked — हर कॉलम के नीचे के बॉक्स में टाइप करके सर्च करें, हेडर पर क्लिक करके Sort करें। Delete के लिए 🔓 Unlock करें।")
                        render_inline_filter_table(p5_qs_df(_p5_qs), height=520)
                    else:
                        st.caption("🔴 जिस question को Delete करना है, उसे नीचे टेबल में क्लिक करके सिलेक्ट करें (बाईं ओर चेकबॉक्स; ऊपर हेडर के चेकबॉक्स से सभी चुनें), फिर **🗑️ Delete Selected Rows** दबाएँ।")
                        _sv = st.session_state.setdefault("p5_sel_ver", 0)
                        _sdf, _sact, _ssig = p3s_colsearch(p5_qs_df(_p5_qs), "p5saved")
                        if _sdf.empty:
                            st.info("🔎 कोई question मैच नहीं हुआ।")
                        _sev = st.dataframe(_sdf, hide_index=True, use_container_width=True,
                                            on_select="rerun", selection_mode="multi-row", key=f"p5_saved_sel_{_sv}_{_ssig}")
                        # सर्च लगा हो तब भी सिलेक्ट की गई row का असली question No. ("No." कॉलम) से सही position मिलती है
                        _spos = [int(_sdf.iloc[i]["No."]) - 1 for i in (list(_sev.selection.rows) if _sev and _sev.selection else [])
                                 if i < len(_sdf) and int(_sdf.iloc[i]["No."]) - 1 < len(_p5_qs)]
                        _sc1, _sc2 = st.columns([3, 1])
                        if _spos:
                            _sc1.warning(f"⚠️ कुल {len(_spos)} question सिलेक्ट हैं — Delete दबाने पर ये हमेशा के लिए हट जाएँगे (बाकी questions का No. अपने आप नए सिरे से लग जाएगा)।")
                        if _sc2.button("🗑️ Delete Selected Rows", type="primary", use_container_width=True, disabled=not _spos, key="p5_saved_del_btn"):
                            _keep = [q for i, q in enumerate(_p5_qs) if i not in set(_spos)]
                            p5_questions_save(_keep)
                            st.session_state["p5_sel_ver"] = _sv + 1
                            st.session_state["p5_del_msg"] = f"🗑️ {len(_spos)} question हटा दिए गए — अब {len(_keep)} questions बचे हैं।"
                            st.rerun()

            with _p5_t2:
                if not _p5_qs:
                    st.info("पहले ① Questions डालें और Save करें।")
                elif _p5_stu.empty:
                    st.info("📋 P8 Master Database में अभी कोई student नहीं है।")
                else:
                    _p5_exam = ""   # Exam का नाम paper में नहीं छपता
                    _p5_date = ""   # Date, Name, Form No., Father Name paper में खाली छपते हैं (हाथ से भरेंगे); सिर्फ़ Set भरा आता है
                    _p5_code = ""   # Paper Code paper में नहीं छपता
                    _p5_paper = ""  # PAPER-I paper में नहीं छपता
                    with st.container(border=True):
                        st.markdown('<div class="p5-sec"><span>📄</span> Paper की जानकारी</div>', unsafe_allow_html=True)
                        _p5_sub = st.text_input("📖 Subject", key="p5_subject")
                        _h1, _h2, _h3 = st.columns(3)
                        _p5_time = _h1.text_input("⏱️ Time", value="1 Hour", key="p5_time")
                        _p5_max = _h2.text_input("🎯 Max Marks", value=str(len(_p5_qs)), key="p5_max")
                        _p5_min = _h3.text_input("✅ Min. Marks", value="", key="p5_min")
                        _q1, _q2, _q3 = st.columns([2, 2, 1])
                        _p5_qtype = _q1.text_input("🧾 Question type", value="Objective Type Questions", key="p5_qtype")
                        _p5_note = _q2.text_input("📌 NOTE", value="Attempt All Questions.", key="p5_note")
                        _p5_mline = _q3.text_input("🧮 Marks line", value=f"{len(_p5_qs)}x1={len(_p5_qs)}", key=f"p5_mline_{len(_p5_qs)}")
                        _p5_instr = st.text_area("📋 निर्देश / Instructions (optional — हर line अलग; खाली छोड़ेंगे तो box नहीं आएगा)", value="", height=80, key="p5_instr")
                    with st.container(border=True):
                        st.markdown('<div class="p5-sec"><span>🔀</span> Set और Questions का क्रम</div>', unsafe_allow_html=True)
                        st.markdown('<div class="p5-note">🅰️ Papers में सिर्फ़ 8 Set (A से H) बनते हैं; students को क्रम से Set A, B, C … H मिलते हैं (पास-पास वालों का Set अलग)।</div>', unsafe_allow_html=True)
                        _sd1, _sd2 = st.columns([1, 2])
                        _p5_seed = _sd1.text_input("🔑 Set / Seed", value="SET1", key="p5_seed",
                                                   help="यही रखेंगे तो दोबारा print करने पर हर student का वही order आएगा। बदलेंगे तो सबका order बदल जाएगा।")
                        _p5_shopt = _sd2.checkbox("🔀 Options (1/2/3/4) भी हर student के लिए आपस में बदलें", value=False, key="p5_shopt",
                                                  help="बंद रखने पर सिर्फ़ questions ऊपर-नीचे होंगे, options वैसे ही रहेंगे।")
                    with st.container(border=True):
                        st.markdown('<div class="p5-sec"><span>🖨️</span> Print Layout</div>', unsafe_allow_html=True)
                        _p5_orient = st.radio("📐 Paper Orientation", ["↔️ Landscape (आड़ा)", "↕️ Portrait (सीधा)"], horizontal=True, key="p5_orient")
                        _lc1, _lc2 = st.columns(2)
                        _p5_font = _lc1.slider("🔠 Font (pt) — बड़ा font = पढ़ने में आसान", 6.0, 12.0, 9.5, 0.1, key="p5_font3",
                                               help="Questions ज़्यादा हों तो paper अपने आप अगले page पर चला जाता है (कोई question कटता नहीं)।")
                        _p5_pg_opts = {"♾️ कोई limit नहीं (जितने pages लगें, Font slider के हिसाब से)": 0,
                                       "📄 सिर्फ़ 1 page": 1, "📄 सिर्फ़ 2 pages": 2, "📄 सिर्फ़ 3 pages": 3}
                        _p5_pg_sel = _lc2.selectbox("📑 Pages की limit", list(_p5_pg_opts.keys()), index=0, key="p5_pg_limit",
                                                    help="limit चुनने पर font अपने आप छोटा होता है ताकि paper उतने pages में आ जाए (सबसे छोटा 4.5pt)। 'कोई limit नहीं' में Font slider जितना बड़ा font और ज़रूरत के हिसाब से pages बनेंगे।")
                        _p5_maxpg = _p5_pg_opts[_p5_pg_sel]
                        _p5_onecol = True   # हमेशा सिर्फ़ 1 column (2/3 column हटा दिया गया)
                    _p5_use = _p5_stu
                    with st.container(border=True):
                        st.markdown('<div class="p5-sec"><span>👥</span> Students</div>', unsafe_allow_html=True)
                        _p5_all = conf_select("सभी students के papers बनाएँ", value=True, key="p5_all")
                        if not _p5_all:
                            _lab = {f"{r['Form No.']} — {r['Student Name']}": r["Form No."] for _, r in _p5_stu.iterrows()}
                            _pick = st.multiselect("Students चुनें", list(_lab.keys()), key="p5_pick")
                            _p5_use = _p5_stu[_p5_stu["Form No."].isin([_lab[x] for x in _pick])]
                    if _p5_use.empty:
                        st.info("कम से कम एक student चुनें।")
                    else:
                        _html, _key_df = p5_build_html(_p5_qs, _p5_use, _p5_seed.strip() or "SET1", _p5_shopt, _p5_exam.strip(), _p5_sub.strip(),
                                                       _p5_date, _p5_time.strip(), _p5_max.strip(), _p5_font,
                                                       meta={"code": _p5_code, "paper": _p5_paper, "min_marks": _p5_min, "qtype": _p5_qtype,
                                                             "note": _p5_note, "marks_line": _p5_mline, "instr": _p5_instr,
                                                             "orient": "portrait" if "Portrait" in _p5_orient else "landscape"},
                                                       max_pages=_p5_maxpg, one_col=_p5_onecol)
                        st.markdown('<div class="p5-sec"><span>👁️</span> Preview और Print</div>', unsafe_allow_html=True)
                        st.markdown(f'<div class="p5-chips"><span>👥 Papers: {len(_p5_use)}</span><span>❓ हर paper में questions: {len(_p5_qs)}</span>'
                                    f'<span>📐 {"Portrait" if "Portrait" in _p5_orient else "Landscape"}</span><span>🔠 {_p5_font} pt</span></div>', unsafe_allow_html=True)
                        components.html(_html, height=980, scrolling=True)
                        st.caption("🖨️ ऊपर के **Print** बटन से print करें। Print dialog में Paper = A4, Scale = 100%, One-sided रखें। सारे questions अपने आप कई pages में बँटते हैं और हर page के नीचे Set व Page No. आता है।")
                        if any(q.get("ans") for q in _p5_qs):
                            _mk = pd.DataFrame([{"No.": i + 1, "Question": q["q"].replace("\n", " / "),
                                                 **{f"Option {k + 1}": o.replace("\n", " ") for k, o in enumerate(q["opts"])},
                                                 "Answer": (str(P5_OPT_LETTERS.index(q["ans"]) + 1) if q.get("ans") in P5_OPT_LETTERS else ""),
                                                 "Answer (A-D)": q.get("ans", "")} for i, q in enumerate(_p5_qs)])
                            with st.expander("📄 Answer Key PDF (सभी Sets एक-एक करके — सिर्फ़ answers, questions नहीं)", expanded=False):
                                _ak_style = st.radio("Answer का निशान", ["(a) (b) (c) (d)", "(1) (2) (3) (4) — paper के options जैसा"], horizontal=True, key="p5_ak_style")
                                _ak_html = p5_build_answer_html(_p5_qs, _p5_use, _p5_seed.strip() or "SET1", _p5_shopt, _p5_exam.strip(), _p5_sub.strip(),
                                                                "abcd" if _ak_style.startswith("(a)") else "num")
                                components.html(_ak_html, height=700, scrolling=True)
                                st.caption("ऊपर **Print / Save as PDF** दबाएँ → Destination: *Save as PDF*। जितने students हैं उतने (अधिकतम 8) Sets A, B, C… क्रम से आएँगे।")
                            st.download_button("👩‍🏫 Teacher Answer Key (Question-wise: No. / Answer) — Excel",
                                               data=dataframe_to_excel_bytes(_mk, "Teacher Key"),
                                               file_name=f"teacher_answer_key_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx",
                                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                               key="p5_master_key_download")
                            st.download_button("🔑 Student-wise Answer Key (हर student का अलग क्रम) — Excel",
                                               data=dataframe_to_excel_bytes(_key_df, "Answer Key"),
                                               file_name=f"answer_key_{(_p5_seed.strip() or 'SET1')}_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx",
                                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                               key="p5_key_download")
                        else:
                            st.caption("ℹ️ Questions में सही उत्तर (Ans) नहीं दिए गए, इसलिए Answer Key नहीं बनी।")

        elif current_panel_id == "P8":
            st.header(f"🛠️ {get_panel_title('P8')} (Full Super-Admin Control Command)")
            
            # 📢 Live Notice Board Manager Panel Area
            hdr_c1_p15_show_notice_board, hdr_c2_p15_show_notice_board = st.columns([6, 1])
            with hdr_c1_p15_show_notice_board:
                st.subheader("📢 Live Notice Board Manager")
            with hdr_c2_p15_show_notice_board:
                if st.button("🙈 Hide" if st.session_state.get("p15_show_notice_board", True) else "👁️ Unhide", key="p15_show_notice_board_toggle_btn", use_container_width=True):
                    st.session_state["p15_show_notice_board"] = not st.session_state.get("p15_show_notice_board", True)
                    st.rerun()

            if st.session_state.get("p15_show_notice_board", True):
                with st.expander("कॉलेज सूचना पटल (Official Notice Board) की गाइडलाइंस एडिट करें", expanded=True):
                    with st.form(key="p15_global_notice_form_final_secure"):
                        updated_notice_input = st.text_area(
                            "सूचना पटल की पंक्तियाँ लिखें (प्रत्येक नई लाइन मुख्य पेज पर एक नया पॉइंट बनेगी):",
                            value=st.session_state.notice_text,
                            height=150,
                            key="p15_notice_text_area_input_final_secure"
                        )
                        if st.form_submit_button("Publish & Save Notice Board Permanently", type="primary", use_container_width=True):
                            st.session_state.notice_text = updated_notice_input
                            save_notice_board(updated_notice_input)
                            st.success("🎉 कॉलेज सूचना पटल सफलतापूर्वक अपडेट हो गया है! यह बिना लॉगिन वाले होम पेज पर लाइव दिखाई देगा।")
                            st.rerun()

            st.markdown("---")

            # --- (P12 se yahan shift kiya gaya) Header Elements & Branding Themes ---
            hdr_c1_p15_show_header_branding, hdr_c2_p15_show_header_branding = st.columns([6, 1])
            with hdr_c1_p15_show_header_branding:
                st.subheader("🖼️ Header Elements & Branding Themes")
            with hdr_c2_p15_show_header_branding:
                if st.button("🙈 Hide" if st.session_state.get("p15_show_header_branding", True) else "👁️ Unhide", key="p15_show_header_branding_toggle_btn", use_container_width=True):
                    st.session_state["p15_show_header_branding"] = not st.session_state.get("p15_show_header_branding", True)
                    st.rerun()

            if st.session_state.get("p15_show_header_branding", True):
                with st.form(key="p15_landing_view_editor_form_secure"):
                    col_view1, col_view2 = st.columns(2)
                    with col_view1:
                        header_toggle = conf_select(
                            "Display Institutional Header Text Block",
                            key="p8_header_toggle_sel",
                            value=bool(st.session_state.pre_login_config.get("show_header_text", True))
                        )
                        mantra_text = st.text_input(
                            "Spiritual Invocation / Mantra Text:", 
                            value=str(st.session_state.pre_login_config.get("header_mantra", "ॐ श्री गुरवे नमः"))
                        )
                    with col_view2:
                        system_title_text = st.text_input(
                            "Main Gateway Application Title:", 
                            value=str(st.session_state.pre_login_config.get("system_title", "Permanent Shared Live Database System"))
                        )

                    st.markdown("##### 🔤 Header Text Font Size")
                    col_font1, col_font2 = st.columns(2)
                    with col_font1:
                        mantra_font_size = st.number_input(
                            "Spiritual Invocation / Mantra — Font Size (px):",
                            min_value=10, max_value=60,
                            value=int(st.session_state.pre_login_config.get("header_mantra_font_size", 24)),
                            key="p15_mantra_font_size_slider"
                        )
                    with col_font2:
                        title_font_size = st.number_input(
                            "Main Gateway Application Title — Font Size (px):",
                            min_value=10, max_value=80,
                            value=int(st.session_state.pre_login_config.get("header_title_font_size", 32)),
                            key="p15_title_font_size_slider"
                        )

                    st.markdown("##### Notice Board Branding Colors")
                    col_theme1, col_theme2 = st.columns(2)
                    with col_theme1:
                        border_color = st.color_picker(
                            "Left Accent Border Color:",
                            value=str(st.session_state.pre_login_config.get("notice_board_border_color", "#FF5733"))
                        )
                    with col_theme2:
                        bg_color = st.color_picker(
                            "Container Background Surface Color:", 
                            value=str(st.session_state.pre_login_config.get("notice_board_bg_color", "#f9f9f9"))
                        )
                    
                    submit_settings = st.form_submit_button("💾 Apply & Save Landing View Settings Permanently", type="primary", use_container_width=True)
                    
                    if submit_settings:
                        updated_config = {
                            "show_header_text": header_toggle,
                            "header_mantra": mantra_text,
                            "system_title": system_title_text,
                            "header_mantra_font_size": mantra_font_size,
                            "header_title_font_size": title_font_size,
                            "notice_board_border_color": border_color,
                            "notice_board_bg_color": bg_color
                        }
                        st.session_state.pre_login_config = updated_config
                        save_pre_login_config(updated_config)
                        st.success("🎉 डैशबोर्ड विजुअल सेटिंग्स सफलतापूर्वक सेव हो गई हैं!")
                        st.rerun()

            st.markdown("---")

            # --- (P12 se yahan shift kiya gaya) Logo Upload, Size & Fit Mode Customizer ---
            hdr_c1_p15_show_logo_upload, hdr_c2_p15_show_logo_upload = st.columns([6, 1])
            with hdr_c1_p15_show_logo_upload:
                st.subheader("🖼️ लोगो अपलोड, साइज़ और फिट मोड कंट्रोल")
            with hdr_c2_p15_show_logo_upload:
                if st.button("🙈 Hide" if st.session_state.get("p15_show_logo_upload", True) else "👁️ Unhide", key="p15_show_logo_upload_toggle_btn", use_container_width=True):
                    st.session_state["p15_show_logo_upload"] = not st.session_state.get("p15_show_logo_upload", True)
                    st.rerun()

            if st.session_state.get("p15_show_logo_upload", True):
                st.caption("यहाँ से नया लोगो अपलोड करें, उसकी Width/Height अलग-अलग सेट करें और Fit Mode चुनें — Live Preview में सेव करने से पहले ही देख सकते हैं कि लोगो कैसा दिखेगा।")

                current_logo_path = st.session_state.pre_login_config.get("logo_path", "logo pratap.png")
                current_logo_w = int(st.session_state.pre_login_config.get("logo_width", 110))
                current_logo_h = int(st.session_state.pre_login_config.get("logo_height", 110))
                current_logo_fit = st.session_state.pre_login_config.get("logo_fit_mode", "contain")

                new_logo_file = st.file_uploader(
                    "नया लोगो अपलोड करें (PNG/JPG) — खाली छोड़ने पर मौजूदा लोगो बना रहेगा:",
                    type=["png", "jpg", "jpeg"],
                    key="p15_logo_uploader_v1"
                )

                col_logo1, col_logo2, col_logo3 = st.columns(3)
                with col_logo1:
                    logo_width_input = st.number_input("↔️ Logo Width (px)", min_value=30, max_value=400, value=current_logo_w, key="p15_logo_width_slider_v1")
                with col_logo2:
                    logo_height_input = st.number_input("↕️ Logo Height (px)", min_value=30, max_value=400, value=current_logo_h, key="p15_logo_height_slider_v1")
                with col_logo3:
                    fit_options = ["contain", "cover"]
                    fit_index = fit_options.index(current_logo_fit) if current_logo_fit in fit_options else 0
                    logo_fit_input = st.selectbox(
                        "🖼️ Fit Mode",
                        options=fit_options,
                        index=fit_index,
                        format_func=lambda x: "contain (पूरी image दिखेगी, कटेगी नहीं)" if x == "contain" else "cover (box भरेगा, extra हिस्सा crop हो सकता है)",
                        key="p15_logo_fit_selector_v1"
                    )

                preview_img_base64 = ""
                if new_logo_file is not None:
                    preview_bytes = new_logo_file.getvalue()
                    preview_img_base64 = f"data:image/png;base64,{base64.b64encode(preview_bytes).decode()}"
                else:
                    preview_img_base64 = get_image_base64(current_logo_path)

                st.markdown("##### 👁️ Live Preview")
                if preview_img_base64:
                    st.markdown(
                        f"""
                        <div style="width:{logo_width_input}px; height:{logo_height_input}px; display:flex; align-items:center; justify-content:center;
                                    overflow:hidden; border-radius:8px; box-shadow:0 4px 10px rgba(0,0,0,0.15); border:1px solid #e2e8f0; background:#fff;">
                            <img src="{preview_img_base64}" style="width:100%; height:100%; object-fit:{logo_fit_input}; display:block;">
                        </div>
                        """,
                        unsafe_allow_html=True
                    )
                else:
                    st.info("ℹ️ अभी कोई लोगो उपलब्ध नहीं है — प्रीव्यू देखने के लिए एक लोगो अपलोड करें।")

                if st.button("📏 साइज़ & फिट सेव करें", type="primary", use_container_width=True, key="p15_logo_save_btn_v1"):
                    saved_path = current_logo_path
                    if new_logo_file is not None:
                        ext = os.path.splitext(new_logo_file.name)[1] or ".png"
                        saved_path = f"custom_logo{ext}"
                        with open(saved_path, "wb") as f_logo:
                            f_logo.write(new_logo_file.getvalue())

                    updated_logo_config = dict(st.session_state.pre_login_config)
                    updated_logo_config["logo_path"] = saved_path
                    updated_logo_config["logo_width"] = logo_width_input
                    updated_logo_config["logo_height"] = logo_height_input
                    updated_logo_config["logo_fit_mode"] = logo_fit_input

                    st.session_state.pre_login_config = updated_logo_config
                    save_pre_login_config(updated_logo_config)
                    st.success("🎉 लोगो साइज़, फिट मोड और (यदि अपलोड की गई हो तो) नई इमेज सफलतापूर्वक सेव हो गई!")
                    st.rerun()

            st.markdown("---")
            hdr_c1_p15_show_panel_names, hdr_c2_p15_show_panel_names = st.columns([6, 1])
            with hdr_c1_p15_show_panel_names:
                st.subheader("✏️ Dynamic 5 Panels Name & Label Customizer")
            with hdr_c2_p15_show_panel_names:
                if st.button("🙈 Hide" if st.session_state.get("p15_show_panel_names", True) else "👁️ Unhide", key="p15_show_panel_names_toggle_btn", use_container_width=True):
                    st.session_state["p15_show_panel_names"] = not st.session_state.get("p15_show_panel_names", True)
                    st.rerun()

            if st.session_state.get("p15_show_panel_names", True):
                with st.expander("5 पैनल्स के नाम (App Titles) एडिट करने के लिए यहाँ क्लिक करें", expanded=False):
                    with st.form(key="p15_panel_rename_matrix_form_final_secure"):
                        p_setup1, p_setup2 = st.columns(2)
                        temp_panel_mappings = {}
                        for idx, p_key in enumerate(DEFAULT_PANELS.keys()):
                            current_panel_name = st.session_state.panel_names.get(p_key, DEFAULT_PANELS[p_key])
                            if idx % 2 == 0:
                                with p_setup1: 
                                    temp_panel_mappings[p_key] = st.text_input(f"Name for {p_key}:", value=current_panel_name, key=f"p15_ren_final_{p_key}")
                            else:
                                with p_setup2: 
                                    temp_panel_mappings[p_key] = st.text_input(f"Name for {p_key}:", value=current_panel_name, key=f"p15_ren_final_{p_key}")
                        
                        if st.form_submit_button("Save All 5 Panel Titles Permanently", type="primary", use_container_width=True):
                            st.session_state.panel_names = temp_panel_mappings
                            save_panel_names(temp_panel_mappings)
                            st.success("✅ सभी 5 पैनल्स के नाम अपडेट हो गए हैं!")
                            st.rerun()

            st.markdown("---")
            hdr_c1_p15_show_panel_visibility, hdr_c2_p15_show_panel_visibility = st.columns([6, 1])
            with hdr_c1_p15_show_panel_visibility:
                st.subheader("🛡️ Global 5 Panels Visibility Toggle Switch Board")
            with hdr_c2_p15_show_panel_visibility:
                if st.button("🙈 Hide" if st.session_state.get("p15_show_panel_visibility", True) else "👁️ Unhide", key="p15_show_panel_visibility_toggle_btn", use_container_width=True):
                    st.session_state["p15_show_panel_visibility"] = not st.session_state.get("p15_show_panel_visibility", True)
                    st.rerun()

            if st.session_state.get("p15_show_panel_visibility", True):
                vis_cols = st.columns(len(DEFAULT_PANELS))
                for i, p_key in enumerate(DEFAULT_PANELS.keys()):
                    with vis_cols[i]:
                        status_lbl = "🙈 Hidden" if st.session_state.get(f"hide_panel_{p_key}", False) else "👀 Active"
                        if st.button(f"{p_key}\n({status_lbl})", use_container_width=True, key=f"p15_btn_v_final_{p_key}"):
                            st.session_state[f"hide_panel_{p_key}"] = not st.session_state.get(f"hide_panel_{p_key}", False)
                            st.rerun()

            # ⚙️ सुपर-एडमिन मास्टर ड्रॉपडाउन लिस्ट कस्टमाइज़र
            st.markdown("---")
            hdr_c1_p15_show_dropdown_customizer, hdr_c2_p15_show_dropdown_customizer = st.columns([6, 1])
            with hdr_c1_p15_show_dropdown_customizer:
                st.subheader("⚙️ Super-Admin Master Dropdown List Customizer")
            with hdr_c2_p15_show_dropdown_customizer:
                if st.button("🙈 Hide" if st.session_state.get("p15_show_dropdown_customizer", True) else "👁️ Unhide", key="p15_show_dropdown_customizer_toggle_btn", use_container_width=True):
                    st.session_state["p15_show_dropdown_customizer"] = not st.session_state.get("p15_show_dropdown_customizer", True)
                    st.rerun()

            if st.session_state.get("p15_show_dropdown_customizer", True):
                st.markdown("पैनल 1 (Data Onboarding) में दिखने वाली तीनों स्क्रॉल सूचियों के विकल्पों को यहाँ से लाइव कस्टमाइज़ करें:")
                
                col_drop1, col_drop2, col_drop3 = st.columns(3)
                with col_drop1:
                    st.markdown("##### 📁 1. File Segments / Types")
                    edited_file_types = st.text_area("File Types (एक प्रति लाइन):", value="\n".join(st.session_state.p1_dropdown_schemas["file_types"]), height=140, key="p15_custom_file_types_text")
                with col_drop2:
                    st.markdown("##### 📆 2. Academic Years")
                    edited_years = st.text_area("Admission Years (एक प्रति लाइन):", value="\n".join(st.session_state.p1_dropdown_schemas["academic_years"]), height=140, key="p15_custom_years_text")
                with col_drop3:
                    st.markdown("##### ⏳ 3. Academic Sessions")
                    edited_sessions = st.text_area("Admission Sessions (एक प्रति line):", value="\n".join(st.session_state.p1_dropdown_schemas["academic_sessions"]), height=140, key="p15_custom_sessions_text")
                
                if st.button("💾 Apply & Update Master Dropdown Framework", type="primary", use_container_width=True, key="p15_save_dropdowns_btn"):
                    st.session_state.p1_dropdown_schemas["file_types"] = [line.strip() for line in edited_file_types.split("\n") if line.strip()]
                    st.session_state.p1_dropdown_schemas["academic_years"] = [line.strip() for line in edited_years.split("\n") if line.strip()]
                    st.session_state.p1_dropdown_schemas["academic_sessions"] = [line.strip() for line in edited_sessions.split("\n") if line.strip()]
                    st.success("🎉 ड्रॉपडाउन सूचियाँ सफलतापूर्वक अपडेट हो गईं!")
                    st.rerun()

            # ======================================================================
            # 🔐 न्यू मॉड्यूल: सुरक्षित मास्टर CSV/XLSX फ़ाइल ओवरराइट अपलोडर (Fixed Auto Lock)
            # ======================================================================
            st.markdown("---")
            hdr_c1_p15_show_master_overwrite, hdr_c2_p15_show_master_overwrite = st.columns([6, 1])
            with hdr_c1_p15_show_master_overwrite:
                st.subheader("⚠️ Advanced Action: Dangerous Master File Overwrite Uploader (CSV / XLSX)")
            with hdr_c2_p15_show_master_overwrite:
                if st.button("🙈 Hide" if st.session_state.get("p15_show_master_overwrite", True) else "👁️ Unhide", key="p15_show_master_overwrite_toggle_btn", use_container_width=True):
                    st.session_state["p15_show_master_overwrite"] = not st.session_state.get("p15_show_master_overwrite", True)
                    st.rerun()

            if st.session_state.get("p15_show_master_overwrite", True):
                st.warning("यह एक अत्यंत संवेदनशील विकल्प है। यहाँ नई फ़ाइल अपलोड करने पर वर्तमान का पूरा लाइव डेटाबेस (`shared_student_database.csv`) स्थायी रूप से मिट जाएगा और नई फ़ाइल का डेटा नया मास्टर बन जाएगा।")
                
                # ऑटो-रीसेट ट्रिगर काउंटर स्टेट जो विजेट को रीबूट करेगा
                if "p15_uploader_reset_counter" not in st.session_state:
                    st.session_state.p15_uploader_reset_counter = 0

                with st.expander("🔑 सुरक्षित मास्टर फ़ाइल अपलोड गेटवे खोलें", expanded=False):
                    col_up_pass, col_up_file = st.columns(2)
                    
                    with col_up_pass:
                        # काउंटर को की (Key) के साथ जोड़कर डायनेमिक बनाया गया है ताकि एरर न आए
                        uploader_secure_password = st.text_input(
                            "🛡️ फ़ाइल अपलोडर स्पेशल पासवर्ड दर्ज करें:", 
                            type="password", 
                            key=f"p15_master_pass_widget_run_{st.session_state.p15_uploader_reset_counter}"
                        )
                    
                    with col_up_file:
                        is_password_correct = (uploader_secure_password == "admin@upload15")
                        
                        uploaded_master_file = st.file_uploader(
                            "मास्टर फ़ाइल (CSV / XLSX / XLS) या Backup ZIP चुनें:", 
                            type=["csv", "xlsx", "xls", "zip"],
                            key=f"p15_master_file_widget_run_{st.session_state.p15_uploader_reset_counter}",
                            disabled=not is_password_correct
                        )
                    
                    if uploader_secure_password and not is_password_correct:
                        st.error("❌ गलत फ़ाइल अपलोडर पासवर्ड! अपलोड ब्लॉक लॉक है।")
                    elif is_password_correct:
                        st.success("🔓 पासवर्ड सत्यापित! आप फ़ाइल अपलोड कर सकते हैं।")
                        
                        if uploaded_master_file is not None and str(uploaded_master_file.name).lower().endswith(".zip"):
                            # ♻️ Backup ZIP se Restore (Master + P3 entries + photos + Signature List)
                            _rz_bytes = uploaded_master_file.getvalue()
                            try:
                                _ri = p8_inspect_backup_zip(_rz_bytes)
                                st.info(f"📦 Backup ZIP: `{uploaded_master_file.name}` — ZIP में मिला: 📄 {_ri[0]} रिकॉर्ड • 🖼️ {_ri[1]} फोटो • ✍️ {_ri[2]} Sign")
                                st.caption("Restore में Master Database, P3 की entries, फोटो और Signature List (Sign / नाम / Department) जहाँ के थे वहीं वापस सेव हो जाएँगे।")
                                _rz_ok = conf_select("हाँ, मौजूदा Master Database को इस Backup ZIP के डेटा से बदलना चाहता हूँ।",
                                                     key=f"p15_zip_restore_chk_{st.session_state.p15_uploader_reset_counter}")
                                if st.button("♻️ BACKUP ZIP से RESTORE करें", type="primary", use_container_width=True,
                                             disabled=not _rz_ok, key=f"p15_zip_restore_btn_{st.session_state.p15_uploader_reset_counter}"):
                                    _rr = p8_restore_backup_zip(_rz_bytes)
                                    st.session_state["p8_restore_msg"] = (f"✅ Restore हो गया — Master में {_rr[0]} रिकॉर्ड, {_rr[1]} फोटो, "
                                                                          f"P3 की {_rr[2]} entries और {_rr[3]} Sign वापस सेव हुईं।")
                                    st.session_state.p15_uploader_reset_counter += 1
                                    st.rerun()
                            except Exception as _rz_err:
                                st.error(f"ZIP पढ़ने/Restore में समस्या: {_rz_err}")
                        elif uploaded_master_file is not None:
                            st.info(f"📁ं चयनित फ़ाइल: `{uploaded_master_file.name}` प्रोसेस होने के लिए तैयार है।")
                            
                            confirm_overwrite_checkbox = conf_select(
                                "मैं प्रमाणित करता हूँ कि मैं पुराना मास्टर डेटा डिलीट करके इस नई फ़ाइल को लाइव डेटाबेस बनाना चाहता हूँ।",
                                key=f"p15_master_chk_run_{st.session_state.p15_uploader_reset_counter}"
                            )
                            
                            if st.button("💥 FORCE OVERWRITE COMPLETE MASTER DATABASE NOW", type="primary", use_container_width=True, disabled=not confirm_overwrite_checkbox):
                                try:
                                    raw_uploaded_df = read_uploaded_file_as_csv_df(uploaded_master_file)
                                    
                                    if raw_uploaded_df.empty:
                                        st.error("❌ अपलोडेड फ़ाइल के अंदर कोई मान्य डेटा नहीं मिला।")
                                        if _UPLOAD_DIAG["info"]:
                                            st.caption(f"🔎 Diagnostic: {_UPLOAD_DIAG['info']}")
                                    else:
                                        raw_uploaded_df = raw_uploaded_df.apply(lambda x: x.str.strip() if x.dtype == "object" else x)
                                        
                                        for col in DEFAULT_COLUMNS:
                                            if col not in raw_uploaded_df.columns:
                                                raw_uploaded_df[col] = ""
                                        
                                        finalized_uploaded_master = raw_uploaded_df[DEFAULT_COLUMNS].copy()
                                        save_live_data(finalized_uploaded_master)
                                        
                                        # 🔒 सुरक्षित रीसेट मैकेनिज्म: काउंटर बदलते ही विजेट फ्रेश रीबूट हो जाएगा और पुराना डेटा मिट जाएगा
                                        st.session_state.p15_uploader_reset_counter += 1
                                        
                                        st.success(f"🎉 शत-प्रतिशत सफलता! `{uploaded_master_file.name}` को नया लाइव मास्टर डेटाबेस बना दिया गया है। गेटवे को सुरक्षित लॉक कर दिया गया है।")
                                        st.balloons()
                                        st.rerun()
                                        
                                except Exception as upload_err:
                                    st.error(f"मास्टर फ़ाइल डेटा प्रोसेसिंग चक्र में तकनीकी खराबी आई: {upload_err}")

            # ----------------------------------------------------------------------
            # यहाँ से आपका पुराना कोड वापस शुरू हो जाएगा:
            # ----------------------------------------------------------------------
            st.markdown("---")
            hdr_c1_p15_show_master_db_view, hdr_c2_p15_show_master_db_view = st.columns([6, 1])
            with hdr_c1_p15_show_master_db_view:
                st.subheader("📊 Master Database List View & Advanced Operational Controls")
            with hdr_c2_p15_show_master_db_view:
                if st.button("🙈 Hide" if st.session_state.get("p15_show_master_db_view", True) else "👁️ Unhide", key="p15_show_master_db_view_toggle_btn", use_container_width=True):
                    st.session_state["p15_show_master_db_view"] = not st.session_state.get("p15_show_master_db_view", True)
                    st.rerun()

            if st.session_state.get("p15_show_master_db_view", True):
                
                # Action Toggles Column Layout
                col_ctrl1, col_ctrl2, col_ctrl3 = st.columns(3)
                with col_ctrl3:
                    lock_label = "🔒 लिस्ट लॉक करें (Locked)" if st.session_state.admin_lock_state else "🔓 लिस्ट अनलॉक करें (Editable)"
                    if st.button(lock_label, use_container_width=True, type="primary" if not st.session_state.admin_lock_state else "secondary", key="p15_lock_toggle_master_btn_final"):
                        st.session_state.admin_lock_state = not st.session_state.admin_lock_state
                        st.rerun()

                with col_ctrl1:
                    lbl_edit = "👀 एडमिट टेक्स्ट FUNCTION: active" if st.session_state.admin_unhide_edit else "🙈 एडमिट टेक्स्ट FUNCTION: hidden"
                    if st.button(lbl_edit, use_container_width=True, disabled=st.session_state.admin_lock_state, key="p15_edit_toggle_master_btn_final"):
                        st.session_state.admin_unhide_edit = not st.session_state.admin_unhide_edit
                        st.rerun()

                with col_ctrl2:
                    lbl_move = "👀 कॉलम मूव बटन्स: active" if st.session_state.admin_unhide_move else "🙈 कॉलम मूव बटन्स: hidden"
                    if st.button(lbl_move, use_container_width=True, key="p15_move_toggle_master_btn_final"):
                        st.session_state.admin_unhide_move = not st.session_state.admin_unhide_move
                        st.rerun()

                # ======================================================================
                # 🔀 कॉलम शिफ्टर ब्लॉक (लिस्ट लॉक होने पर यह आटोमेटिक फ्रीज हो जाएगा)
                # ======================================================================
                if st.session_state.admin_unhide_move:
                    st.info("🔀 कॉलम का क्रम बदलने के लिए सेलेक्ट करें (Select Column to Shift):")
                    
                    # 🚨 यदि लिस्ट लॉक है, तो ड्रॉपडाउन को भी डिसेबल (फ्रीज) कर दें
                    target_col = st.selectbox(
                        "मूव करने के लिए कॉलम चुनें:", 
                        options=[c for c in st.session_state.admin_columns_order if c not in P15_HIDDEN_GRID_COLUMNS], 
                        disabled=st.session_state.admin_lock_state,
                        key="p15_column_shifter_select_box_final"
                    )
                    c_left, c_right = st.columns(2)
                    
                    # 🔒 सुरक्षा गेटवे: यदि लिस्ट लॉक है (admin_lock_state = True), तो बटन लॉक रहेंगे
                    if c_left.button("⬅️ Shift Left", use_container_width=True, disabled=st.session_state.admin_lock_state, key="p15_shift_left_master_btn_final"):
                        idx = st.session_state.admin_columns_order.index(target_col)
                        if idx > 0:
                            st.session_state.admin_columns_order[idx], st.session_state.admin_columns_order[idx-1] = st.session_state.admin_columns_order[idx-1], st.session_state.admin_columns_order[idx]
                            st.rerun()
                            
                    if c_right.button("➡️ Shift Right", use_container_width=True, disabled=st.session_state.admin_lock_state, key="p15_shift_right_master_btn_final"):
                        idx = st.session_state.admin_columns_order.index(target_col)
                        if idx < len(st.session_state.admin_columns_order) - 1:
                            st.session_state.admin_columns_order[idx], st.session_state.admin_columns_order[idx+1] = st.session_state.admin_columns_order[idx+1], st.session_state.admin_columns_order[idx]
                            st.rerun()

                # फ़ील्ड्स और ऑर्डर्स मैपिंग
                # 🙈 Permanent Fix: "Application Number" aur "Payment Date" ab P15 ki master grid me nahi dikhenge
                # (In dono ka data aur P11 wala Twin-Sync engine bilkul pehle jaisa hi normal kaam karta rahega)
                render_columns = [col for col in st.session_state.admin_columns_order if col in live_db.columns and col not in P15_HIDDEN_GRID_COLUMNS]

                # 🕓 "पेंडिंग डिलीट" स्टेज: जब तक "Save Grid Changes" बटन नहीं दबाया जाता, तब तक Delete
                #    सिर्फ़ रो को व्यू से छुपाता है — असली CSV फ़ाइल में कुछ भी परमानेंट डिलीट नहीं होता।
                if "p15_pending_delete_ids" not in st.session_state:
                    st.session_state.p15_pending_delete_ids = set()

                live_db_for_display = live_db.drop(
                    index=[i for i in st.session_state.p15_pending_delete_ids if i in live_db.index],
                    errors="ignore"
                )

                ordered_db = live_db_for_display[render_columns].copy()
                ordered_db_display = ordered_db.rename(columns={c: get_display_name(c) for c in ordered_db.columns})
                # 🛡️ पूरा (बिना सर्च-फ़िल्टर वाला) view — "Save Grid Changes" इसी से सेव होगा, ताकि सर्च चालू होने पर बाकी रिकॉर्ड CSV से गलती से न हट जाएँ
                ordered_db_display_all = ordered_db_display.copy()

                # ======================================================================
                # 🔍 हर कॉलम के नाम के ठीक नीचे, टेबल शुरू होने से ठीक पहले सर्च बॉक्स
                #    टाइप करते ही टेबल लाइव फ़िल्टर होगी (केस-इनसेंसिटिव, "Contains" मैच)।
                #    कई कॉलम में एक साथ टेक्स्ट भरें तो सभी शर्तें एक साथ (AND) लागू होंगी।
                # ======================================================================
                if not live_db.empty and not st.session_state.admin_lock_state:
                    search_display_columns = list(ordered_db_display.columns)
                    cols_per_row = 4
                    col_search_values = {}
                    for row_start in range(0, len(search_display_columns), cols_per_row):
                        row_cols_chunk = search_display_columns[row_start:row_start + cols_per_row]
                        search_row_widgets = st.columns(len(row_cols_chunk))
                        for widget_slot, disp_col_name in zip(search_row_widgets, row_cols_chunk):
                            with widget_slot:
                                col_search_values[disp_col_name] = st.text_input(
                                    disp_col_name,
                                    key=f"p15_colsearch_{disp_col_name}",
                                    placeholder="🔎 खोजें..."
                                )

                    # फ़िल्टर लागू करें: सिर्फ़ वही रो दिखेंगी जो हर भरे हुए सर्च बॉक्स की शर्त पूरी करें
                    active_filter_mask = pd.Series(True, index=ordered_db_display.index)
                    for disp_col_name, search_text in col_search_values.items():
                        search_text = (search_text or "").strip()
                        if search_text:
                            active_filter_mask &= ordered_db_display[disp_col_name].astype(str).str.contains(
                                search_text, case=False, na=False, regex=False
                            )

                    if not active_filter_mask.all():
                        cap_col, clear_col = st.columns([4, 1])
                        with cap_col:
                            st.caption(f"🔎 सर्च फ़िल्टर सक्रिय है — कुल `{active_filter_mask.sum()}` रिकॉर्ड मैच हुए (पूरे `{len(active_filter_mask)}` रिकॉर्ड्स में से)।")
                        with clear_col:
                            if st.button("🧹 सर्च साफ़ करें", key="p15_clear_col_search_btn", use_container_width=True):
                                for disp_col_name in search_display_columns:
                                    st.session_state[f"p15_colsearch_{disp_col_name}"] = ""
                                st.rerun()

                    ordered_db_display = ordered_db_display[active_filter_mask]
                    live_db_for_display = live_db_for_display.loc[ordered_db_display.index]

                ordered_db_display.insert(0, "S.No.", range(1, len(ordered_db_display) + 1))

                # 🆕 Subject-wise CCE marks (Format 5 se save hue) ko Master Grid ke view/Excel me jodo.
                # Ye sirf dikhane ke liye hain — master CSV me koi naya column save nahi hota aur edit/save table pehle jaisi hi rehti hai.
                ordered_db_view = ordered_db_display.copy()
                try:
                    _app_src = "Admission Application Number" if "Admission Application Number" in live_db.columns else "Application Number"
                    _cce_extra = cce_marks_wide_columns(live_db.loc[ordered_db_display.index, _app_src])
                    if not _cce_extra.empty:
                        # Purane (ab khali) single CCE-I/II/III/Total columns hata do, taaki double/khali columns na dikhein
                        for _lg in ("CCE-I", "CCE-II", "CCE-III", "CCE Total"):
                            _lgd = get_display_name(_lg)
                            if _lgd in ordered_db_view.columns and (ordered_db_view[_lgd].astype(str).str.strip().replace({"nan": ""}) == "").all():
                                ordered_db_view = ordered_db_view.drop(columns=[_lgd])
                        ordered_db_view = ordered_db_view.join(_cce_extra)
                except Exception as _cce_view_err:
                    st.warning(f"Subject-wise CCE marks जोड़ने में समस्या: {_cce_view_err}")

                st.markdown(f"**📈 मुख्य लाइव डेटाबेस रिकॉर्ड्स की कुल संख्या:** `{len(ordered_db_display)}`")
                if len(ordered_db_view.columns) > len(ordered_db_display.columns) - 0 and any(" | CCE-" in str(c) for c in ordered_db_view.columns):
                    st.caption("📊 हर Subject के CCE-I / II / III / Total अलग columns में दिख रहे हैं (P7 Format 5 से सेव हुए marks)। ये columns सिर्फ़ 🔒 Locked view और Excel download में आते हैं।")

                # ==================================================================
                # 📥 P15 Master Database — Excel (.xlsx) Download System
                # जो भी रिकॉर्ड्स अभी ग्रिड में दिख रहे हैं (सर्च फ़िल्टर लगा हो तो सिर्फ़ वही),
                # उन्हीं को उसी कॉलम-ऑर्डर में फॉर्मेटेड .xlsx फ़ाइल में डाउनलोड कर देता है।
                # ==================================================================
                # ==================================================================
                # 💾 BACKUP ZIP (Master Excel + photos + sign_list)  |  ♻️ RESTORE
                # ZIP me koi password nahi; password sirf download se pehle poocha jaata hai.
                # ==================================================================
                _p8_rmsg = st.session_state.pop("p8_restore_msg", None)
                if _p8_rmsg:
                    st.success(_p8_rmsg)
                with st.container(border=True):
                    st.markdown("**💾 Backup ZIP डाउनलोड**")
                    st.caption("ZIP के अंदर: 📄 `master_database.xlsx` • 🖼️ `photos/` (सभी students की फोटो) • 📁 `sign_list/` (`signature_list.xlsx` — Course-wise पद / नाम / Department की Excel, और `signatures/` — अपलोड की हुई Sign)। "
                               "ZIP और Excel पर कोई password नहीं होता — password सिर्फ़ डाउनलोड से पहले डालना होता है।")
                    if live_db.empty:
                        st.info("Master Database खाली है — Backup के लिए कुछ नहीं है।")
                    else:
                        # Password डालकर Enter दबाते ही ZIP अपने-आप डाउनलोड; password box अपने-आप खाली हो जाता है
                        with st.form("p8_backup_form", clear_on_submit=True, border=False):
                            _bk_pw = st.text_input("🔑 Download Password (डालकर Enter दबाएँ)", type="password", key="p8_backup_pw")
                            _bk_go = st.form_submit_button("Download", use_container_width=False)
                        if _bk_go:
                            if _bk_pw != P8_BACKUP_PASSWORD:
                                st.error("❌ Password गलत है।")
                            else:
                                try:
                                    with st.spinner("Backup बन रहा है..."):
                                        _bz, _bn, _bp = p8_build_backup_zip()
                                    _bfn = f"Short Term Course Master Data {pd.Timestamp.now(tz='Asia/Kolkata').strftime('%d-%m-%Y %I-%M %p')}.zip"
                                    # Parent page ke context se download (iframe sandbox me download block ho jaata hai)
                                    components.html(
                                        "<script>(function(){var P=window.parent,D=P.document;var b=atob(%s),n=b.length,a=new Uint8Array(n);"
                                        "for(var i=0;i<n;i++)a[i]=b.charCodeAt(i);"
                                        "var u=P.URL.createObjectURL(new P.Blob([a],{type:'application/zip'})),l=D.createElement('a');"
                                        "l.href=u;l.download=%s;l.style.display='none';D.body.appendChild(l);l.click();"
                                        "setTimeout(function(){l.remove();P.URL.revokeObjectURL(u);},60000);})();</script>"
                                        % (json.dumps(base64.b64encode(_bz).decode()), json.dumps(_bfn)), height=0)
                                    st.success(f"✅ Download Successfully — `{_bfn}` ({_bn} रिकॉर्ड, {_bp} फोटो)")
                                    st.download_button("⬇️ अगर अपने-आप download न हुई हो तो यहाँ दबाएँ", data=_bz, file_name=_bfn,
                                                       mime="application/zip", key="p8_backup_dl_fallback")
                                except Exception as _bk_err:
                                    st.error(f"Backup बनाने में समस्या आई: {_bk_err} (requirements.txt में `openpyxl` और `Pillow` जोड़ें)")

                if not ordered_db_display.empty:
                    # ==================================================================
                    # 📤 P8 Export / Print — P3 jaisa: 📥 Excel | 📄 PDF | 🖨️ Print | ↔️ Autofit | 👁️ Preview
                    # ==================================================================
                    try:
                        _p8_view = p15_build_p3_style_view(live_db_for_display)
                    except Exception as _p8_v_err:
                        _p8_view = pd.DataFrame()
                        st.warning(f"Export list बनाने में समस्या: {_p8_v_err}")
                    if not _p8_view.empty:
                        st.markdown("""
<style>
.st-key-p8_excel_download button{height:46px;border-radius:10px;border:0;background:linear-gradient(135deg,#1E9E57,#146C3A);box-shadow:0 3px 8px rgba(20,108,58,.35);transition:all .15s;}
.st-key-p8_excel_download button:hover{filter:brightness(1.08);transform:translateY(-1px);border:0;}
.st-key-p8_excel_download button p,.st-key-p8_excel_download button span{color:#fff !important;font-weight:700;font-size:15px;}
</style>""", unsafe_allow_html=True)
                        with st.container(border=True):
                            st.markdown(f"**📤 Export / Print** — ऊपर की list की **{len(_p8_view)}** एंट्री (जितनी दिख रही हैं) Excel, PDF या Print में जाएँगी।")
                            _p8_opts = [c for c in P1_FORM_COLUMNS if c not in ("Entry Timestamp", "Place", "Form Date", "Photo", "Department")]
                            with st.expander("🖨️ Print / PDF में कौन से columns आएँ (Excel में सभी columns आते हैं)"):
                                _p8_cols = st.multiselect("Print / PDF में आने वाले columns:", _p8_opts,
                                                          default=[c for c in P8_DEFAULT_PRINT_COLS if c in _p8_opts], key="p8_print_cols")
                            if not _p8_cols:
                                _p8_cols = [c for c in P8_DEFAULT_PRINT_COLS if c in _p8_opts]
                            _p8_fit_on = st.session_state.get("p8_autofit", False)
                            st.button("✅ Column Autofit चालू है (बंद करने के लिए दबाएँ)" if _p8_fit_on else "↔️ Column Autofit करें (PDF / Print)",
                                      key="p8_autofit_btn", use_container_width=True,
                                      type="primary" if _p8_fit_on else "secondary",
                                      on_click=lambda: st.session_state.update(p8_autofit=not st.session_state.get("p8_autofit", False)))
                            _p8_photo = pphoto_button("p8")      # 📷 Photo Column button
                            _p8_fname = f"master_database_list_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}"
                            _p8_css, _p8_pages, _p8_grp = p3_build_report_pages_grouped(
                                _p8_view, _p8_cols,
                                find_college_logo_uri() or get_image_base64(st.session_state.pre_login_config.get("logo_path", "logo pratap.png")),
                                find_short_term_logo_uri(), show_photo=_p8_photo, sign_cfg=p3_sign_load(),
                                autofit=bool(st.session_state.get("p8_autofit", False)))
                            if len(_p8_grp) > 1:
                                st.info(f"📑 Course / Session अलग-अलग हैं, इसलिए PDF / Print में {len(_p8_grp)} अलग हिस्से बनेंगे: "
                                        + " | ".join(f"{c or '—'} · {se or '—'} ({n})" for c, se, n in _p8_grp))
                            _p8_x1, _p8_x2 = st.columns([1, 2])
                            with _p8_x1:
                                st.download_button("📥 Excel डाउनलोड (.xlsx)",
                                                   data=p8_master_list_xlsx(_p8_view, {p67_row_id(_r): str(_r.get("Marks Obtained", "")).strip() for _r in live_db_for_display.fillna("").astype(str).to_dict(orient="records")}),
                                                   file_name=f"{_p8_fname}.xlsx",
                                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                   key="p8_excel_download", use_container_width=True)
                            with _p8_x2:
                                components.html(p3_pdf_print_html(_p8_css, _p8_pages, _p8_fname), height=56)
                            st.caption("📄 PDF / 🖨️ Print A4 Landscape में बनता है। 📁 Sign List (हर Course की अलग sheet) और फोटो ऊपर वाली Backup ZIP में मिलेंगी।")
                            _p8_prev_on = st.session_state.get("p8_preview_on", False)
                            st.button("✖️ Preview बंद करें" if _p8_prev_on else "👁️ Print / PDF का Preview देखें",
                                      key="p8_preview_btn", use_container_width=True,
                                      type="secondary" if _p8_prev_on else "primary",
                                      on_click=lambda: st.session_state.update(p8_preview_on=not st.session_state.get("p8_preview_on", False)))
                            if _p8_prev_on:
                                components.html(p3_preview_html(_p8_css, _p8_pages), height=780, scrolling=True)

                if live_db.empty:
                    _ld_e = st.session_state.get("_live_db_load_error")
                    if _ld_e:
                        st.error(f"❌ Master CSV ({DB_FILE}) पढ़ने में error आया, इसलिए list खाली दिख रही है: {_ld_e}")
                    elif os.path.exists(DB_FILE):
                        st.warning(f"💡 `{DB_FILE}` फ़ाइल मौजूद है (size: {os.path.getsize(DB_FILE)} bytes) पर उसमें कोई रिकॉर्ड नहीं है। Streamlit Cloud redeploy/restart पर फ़ाइल reset हो जाती है — backup से Master File Overwrite Uploader से वापस डालें।")
                    else:
                        st.warning("💡 वर्तमान में मास्टर डेटाबेस पूरी तरह खाली है। कृपया पहले Panel 1 से नया डेटा लोड करें।")
                else:
                    if st.session_state.admin_lock_state:
                        # लॉक मोड: केवल डेटा व्यू करने के लिए (Read-Only) — हेडर और पहली रो के बीच सर्च बॉक्स के साथ
                        st.caption("🔒 लिस्ट अभी **Locked** है — रो Delete/Edit करने के लिए ऊपर **🔓 लिस्ट अनलॉक करें (Editable)** बटन दबाएं।")
                        # 📋 P3 jaise columns (Form No., Session, Category, Class Studying, ... Mobile No., Email ID ...)
                        render_inline_filter_table(p8_ordered_view(live_db_for_display), height=520)
                    else:
                        # अनलॉक मोड: ग्रिड एडिटिंग और रो डिलीट करने के लिए एक्टिवेट
                        if st.session_state.admin_unhide_edit:
                            st.warning("✏️ **अभी EDIT टेबल दिख रही है (👀 एडमिट टेक्स्ट FUNCTION: active)** — इसमें सिर्फ़ सेल बदले जा सकते हैं, **Row Delete का option यहाँ नहीं आता।** रो डिलीट करने के लिए ऊपर का **'👀 एडमिट टेक्स्ट FUNCTION'** बटन दबाकर उसे **🙈 hidden** कर दें — तब Delete टेबल (चेकबॉक्स + 🗑️ Delete Selected Rows बटन) दिखेगी।")
                        else:
                            st.info("🔓 **डिलीट मोड सक्रिय:** नीचे टेबल में रो सेलेक्ट करें (बाईं ओर चेकबॉक्स), फिर 🗑️ **Delete Selected Rows** बटन दबाएं। सेल एडिट करना हो तो ऊपर '👀 एडमिट टेक्स्ट FUNCTION' को active करें।")
                        
                        disabled_fields = ["S.No."]
                        # यदि 'एडमिट टेक्स्ट FUNCTION' चालू नहीं (hidden) है, तो संवेदनशील कॉलम्स लॉक रहेंगे
                        if not st.session_state.admin_unhide_edit:
                            disabled_fields.extend([get_display_name("Application Number"), get_display_name("Student Name"), get_display_name("Father Name")])

                        disabled_fields = ["S.No."]
                        # यदि 'एडमिट टेक्स्ट FUNCTION' चालू नहीं (hidden) है, तो संवेदनशील कॉलम्स लॉक रहेंगे
                        if not st.session_state.admin_unhide_edit:
                            disabled_fields.extend([get_display_name("Application Number"), get_display_name("Student Name"), get_display_name("Father Name")])
                        
                        # 🛡️ 🆕 यहाँ यह नया स्कीमा एडिटर (कॉलम और रो जोड़ने/हटाने का फ़ंक्शन) पेस्ट हो रहा है:
                        if role == "full_admin" and not st.session_state.admin_lock_state:
                            st.markdown("---")
                            st.markdown("#### 🛠️ Super-Admin Schema Editor (Add/Delete Columns & Rows)")
                            tab_col_ctrl, tab_row_ctrl = st.tabs(["📊 Dynamic Column Panel Engine", "➕ Manual Row Injector"])
                            
                            with tab_col_ctrl:
                                col_add_side, col_del_side = st.columns(2)
                                with col_add_side:
                                    st.markdown("##### ➕ नया कॉलम जोड़ें (Add Column)")
                                    new_col_input = st.text_input("नया कॉलम का सटीक नाम दर्ज करें:", key="p15_new_col_input_name").strip()
                                    if st.button("🚀 Create Column Globally", type="primary", use_container_width=True):
                                        if new_col_input and new_col_input not in live_db.columns:
                                            live_db[new_col_input] = ""
                                            if new_col_input not in DEFAULT_COLUMNS: DEFAULT_COLUMNS.append(new_col_input)
                                            if new_col_input not in st.session_state.admin_columns_order: st.session_state.admin_columns_order.append(new_col_input)
                                            save_live_data(live_db)
                                            st.success(f"🎉 कॉलम `{new_col_input}` संरचना में जुड़ गया है।")
                                            st.rerun()
                                            
                                with col_del_side:
                                    st.markdown("##### 🗑️ कॉलम हटाएं (Delete Column)")
                                    col_to_delete = st.selectbox("हटाने के लिए कॉलम चुनें:", options=list(live_db.columns), key="p15_col_to_delete_select")
                                    confirm_col_del = conf_select("हाँ, मैं इस कॉलम का पूरा डेटा नष्ट करना चाहता हूँ।", key="p15_confirm_col_del_chk")
                                    if st.button("🗑️ ERASE COLUMN PERMANENT PERMANENTLY", type="primary", use_container_width=True, disabled=not confirm_col_del):
                                        if col_to_delete in live_db.columns: live_db = live_db.drop(columns=[col_to_delete])
                                        if col_to_delete in DEFAULT_COLUMNS: DEFAULT_COLUMNS.remove(col_to_delete)
                                        if col_to_delete in st.session_state.admin_columns_order: st.session_state.admin_columns_order.remove(col_to_delete)
                                        save_live_data(live_db)
                                        st.error(f"💥 कॉलम `{col_to_delete}` हटा दिया गया है!")
                                        st.rerun()

                            with tab_row_ctrl:
                                st.markdown("##### ➕ डेटाबेस में सिंगल रो इंजेक्ट करें (Add Row)")
                                if st.button("➕ Inject Blank Data Row at the End", use_container_width=True):
                                    blank_row = {c: "" for c in live_db.columns}
                                    live_db = pd.concat([live_db, pd.DataFrame([blank_row])], ignore_index=True)
                                    save_live_data(live_db)
                                    st.success("🎉 एक खाली रो डेटाबेस के अंत में जोड़ दी गई है!")
                                    st.rerun()

                        st.markdown("---")
                        
                        # 🎯 आपकी शर्त: लॉक होने पर माउस कर्सर से कॉलम हिलना बंद होगा, अनलॉक पर चालू रहेगा
                        if st.session_state.admin_lock_state:
                            # 🔒 लॉक मोड: यह माउस कर्सर से कॉलम को खींचना (Move करना) पूरी तरह बंद कर देगा
                            st.dataframe(
                                ordered_db_display, 
                                use_container_width=True, 
                                hide_index=True
                            )
                            edited_master_db = ordered_db_display_all
                        else:
                            # 🔓 अनलॉक मोड: यहाँ आप माउस कर्सर से कॉलम को अपनी मर्जी से आगे-पीछे हिला सकते हैं
                            #
                            # 🔴 रो डिलीट करने के लिए Streamlit की असली "native" row-selection
                            #    (लाल हाइलाइट वाली, खाली चेकबॉक्स) इस्तेमाल की गई है — जिस रो पर
                            #    क्लिक करेंगे वह लाल हो जाएगी/चेकबॉक्स टिक हो जाएगा, और यह चयन Python कोड को भी
                            #    मिलता है (st.dataframe के on_select फीचर से)। इसी में हेडर पर एक
                            #    बिल्ट-इन "सभी चुनें" चेकबॉक्स भी अपने-आप आता है — अलग से कुछ नहीं जोड़ा गया।
                            #
                            # 🆔 हर रो की असली पहचान (live_db का असली index) एक छिपे हुए कॉलम "_row_id" में
                            #    रखते हैं, ताकि सही रो ही डिलीट हो — गलत रो डिलीट होने वाली दिक्कत दोबारा न आए।
                            select_source_df = ordered_db_display.copy()
                            select_source_df.insert(0, "_row_id", live_db_for_display.index)
                            edit_disabled_fields = list(dict.fromkeys(disabled_fields + ["_row_id"]))
                            visible_columns_order = [c for c in select_source_df.columns if c != "_row_id"]

                            if st.session_state.p15_pending_delete_ids:
                                pend_col1, pend_col2 = st.columns([3, 1])
                                with pend_col1:
                                    st.info(f"🕓 {len(st.session_state.p15_pending_delete_ids)} रो अभी सिर्फ़ छुपाई गई हैं (Hidden), CSV फ़ाइल में अभी तक permanent delete नहीं हुईं हैं। पक्का करने के लिए नीचे **💾 Save Grid Changes** बटन दबाएं।")
                                with pend_col2:
                                    if st.button("↩️ Undo Pending Deletes", use_container_width=True, key="p15_undo_pending_delete_btn"):
                                        st.session_state.p15_pending_delete_ids = set()
                                        st.rerun()

                            # 🔁 एक ही टॉगल (👀 एडमिट टेक्स्ट FUNCTION) से तय होता है कि अभी एडिट टेबल दिखे या डिलीट टेबल —
                            #    दोनों एक साथ कभी नहीं दिखतीं। "👀 एडमिट टेक्स्ट FUNCTION: active" हो तो एडिट टेबल, वरना डिलीट टेबल।
                            if st.session_state.admin_unhide_edit:
                                st.caption("✏️ किसी भी सेल पर क्लिक करके सीधे वैल्यू बदलें।")

                                edited_select_df = st.data_editor(
                                    select_source_df,
                                    use_container_width=True,
                                    hide_index=True,
                                    column_order=visible_columns_order,
                                    disabled=edit_disabled_fields,
                                    key=f"p15_master_editor_{st.session_state.get('p15_delete_selector_version', 0)}"
                                )
                                edited_master_db = edited_select_df.drop(columns=["_row_id"], errors="ignore")
                            else:
                                # 🔴 रो डिलीट करने के लिए Streamlit की असली "native" row-selection
                                #    (लाल हाइलाइट वाली, खाली चेकबॉक्स) इस्तेमाल की गई है — जिस रो पर
                                #    क्लिक करेंगे वह लाल हो जाएगी/चेकबॉक्स टिक हो जाएगा, और यह चयन Python कोड को भी
                                #    मिलता है (st.dataframe के on_select फीचर से)।
                                st.caption("🔴 जिस रो को डिलीट करना है, उसे नीचे टेबल में क्लिक करके सिलेक्ट करें (रो लाल हो जाएगी), फिर Delete बटन दबाएं।")

                                if "p15_delete_selector_version" not in st.session_state:
                                    st.session_state.p15_delete_selector_version = 0
                                selector_key = f"p15_master_delete_selector_{st.session_state.p15_delete_selector_version}"

                                select_event = st.dataframe(
                                    select_source_df,
                                    use_container_width=True,
                                    hide_index=True,
                                    column_order=visible_columns_order,
                                    on_select="rerun",
                                    selection_mode="multi-row",
                                    key=selector_key
                                )

                                selected_positions = list(select_event.selection.rows) if select_event and select_event.selection else []
                                rows_marked_for_delete = select_source_df.iloc[selected_positions] if selected_positions else select_source_df.iloc[0:0]

                                del_col1, del_col2 = st.columns([3, 1])
                                with del_col1:
                                    if not rows_marked_for_delete.empty:
                                        st.warning(f"⚠️ कुल {len(rows_marked_for_delete)} रो सिलेक्ट हैं — Delete बटन दबाने पर ये टेबल से छुप जाएंगी (अभी CSV में permanent नहीं होंगी, उसके लिए Save Grid Changes दबाना होगा)।")
                                with del_col2:
                                    if st.button(
                                        "🗑️ Delete Selected Rows",
                                        type="primary",
                                        use_container_width=True,
                                        disabled=rows_marked_for_delete.empty,
                                        key="p15_delete_selected_rows_btn"
                                    ):
                                        row_ids_to_delete = [
                                            rid for rid in rows_marked_for_delete["_row_id"].tolist()
                                            if pd.notna(rid) and rid in live_db.index
                                        ]
                                        st.session_state.p15_pending_delete_ids.update(row_ids_to_delete)
                                        st.session_state.p15_delete_selector_version += 1
                                        st.warning(f"🕓 कुल {len(row_ids_to_delete)} रो अस्थायी रूप से छुपाई गई हैं — Save Grid Changes दबाने पर ही permanent डिलीट होंगी।")
                                        st.rerun()

                                edited_master_db = select_source_df.drop(columns=["_row_id"], errors="ignore")

                        if st.button("💾 Save Grid Changes to Master CSV File", type="primary", use_container_width=True, key="p15_save_master_csv_btn"):
                            try:
                                clean_edited_master = edited_master_db.drop(columns=["S.No."], errors="ignore")
                                display_to_orig_map = {get_display_name(c): c for c in live_db.columns}
                                clean_edited_master = clean_edited_master.rename(columns=display_to_orig_map)
                                save_live_data(clean_edited_master)
                                # ✅ यही वह पल है जब पेंडिंग डिलीट रो असल में CSV से permanent हटती हैं
                                #    (ऊपर की टेबल पहले से ही इन्हें छुपाकर दिखा रही थी, अब सेव भी हो गया)
                                st.session_state.p15_pending_delete_ids = set()
                                st.success("🎉 संपूर्ण मास्टर चेंजेस लाइव डेटाबेस फ़ाइल में सुरक्षित अपडेट हो गए हैं! (Pending delete रो भी अब permanent हट गई हैं)")
                                st.rerun()
                            except Exception as e:
                                st.error(f"डेटाबेस अपडेट चक्र में तकनीकी समस्या आई: {e}")

                        # ======================================================================
                        # 🔁 नया सब-सिस्टम: Database Find & Replace (पूरे डेटाबेस में ढूंढें और बदलें)
                        #    किसी भी एक कॉलम में मौजूद किसी वैल्यू को नई वैल्यू से बदलने के लिए
                        # ======================================================================
                        if role == "full_admin" and not st.session_state.admin_lock_state:
                            st.markdown("---")
                            st.markdown("#### 🔁 Database Find & Replace (डेटाबेस में ढूंढें और बदलें)")
                            st.caption("किसी एक कॉलम को चुनें, जो वैल्यू ढूंढनी है वो लिखें, और जिससे बदलनी है वो लिखें — यह पूरे मास्टर डेटाबेस में लागू होगा।")

                            fr_col1, fr_col2, fr_col3 = st.columns(3)
                            with fr_col1:
                                fr_target_col = st.selectbox(
                                    "🎯 किस कॉलम में बदलना है:",
                                    options=list(live_db.columns),
                                    key="p15_find_replace_col"
                                )
                            with fr_col2:
                                fr_find_val = st.text_input("🔍 ढूंढें (Find):", key="p15_find_replace_find_val")
                            with fr_col3:
                                fr_replace_val = st.text_input("✏️ इससे बदलें (Replace With):", key="p15_find_replace_new_val")

                            fr_opt1, fr_opt2 = st.columns(2)
                            with fr_opt1:
                                fr_match_mode = st.radio(
                                    "मिलान का तरीक़ा (Match Type):",
                                    options=["🎯 पूरी वैल्यू बिल्कुल मैच हो (Exact Match)", "🔎 वैल्यू के अंदर कहीं भी मौजूद हो (Contains / Partial)"],
                                    key="p15_find_replace_match_mode"
                                )
                            with fr_opt2:
                                fr_case_sensitive = conf_select("🔠 Case Sensitive (बड़े/छोटे अक्षर का फ़र्क़ माना जाए)", value=False, key="p15_find_replace_case_sensitive")

                            fr_exact_mode = fr_match_mode.startswith("🎯")

                            def _fr_series_for_compare(series):
                                s = series.astype(str)
                                return s if fr_case_sensitive else s.str.lower()

                            fr_find_compare = fr_find_val if fr_case_sensitive else fr_find_val.lower()

                            if fr_find_val.strip() != "" and fr_target_col in live_db.columns:
                                compare_series = _fr_series_for_compare(live_db[fr_target_col])
                                if fr_exact_mode:
                                    fr_match_mask = compare_series == fr_find_compare
                                else:
                                    fr_match_mask = compare_series.str.contains(re.escape(fr_find_compare), na=False)
                                fr_match_count = int(fr_match_mask.sum())
                            else:
                                fr_match_mask = None
                                fr_match_count = 0

                            if fr_find_val.strip() != "":
                                st.info(f"🔍 **{fr_match_count}** रिकॉर्ड्स में `{fr_target_col}` कॉलम का मिलान मिला।")

                            fr_confirm = conf_select(
                                f"हाँ, मैं `{fr_target_col}` कॉलम में `{fr_find_val}` को `{fr_replace_val}` से बदलना चाहता हूँ।",
                                key="p15_find_replace_confirm_chk",
                                disabled=(fr_match_count == 0)
                            )

                            if st.button(
                                "🔁 Apply Find & Replace to Database",
                                type="primary",
                                use_container_width=True,
                                disabled=(fr_match_count == 0 or not fr_confirm),
                                key="p15_find_replace_apply_btn"
                            ):
                                try:
                                    if fr_exact_mode:
                                        live_db.loc[fr_match_mask, fr_target_col] = fr_replace_val
                                    else:
                                        col_as_str = live_db[fr_target_col].astype(str)
                                        if fr_case_sensitive:
                                            live_db.loc[fr_match_mask, fr_target_col] = col_as_str[fr_match_mask].str.replace(fr_find_val, fr_replace_val, regex=False)
                                        else:
                                            live_db.loc[fr_match_mask, fr_target_col] = col_as_str[fr_match_mask].str.replace(fr_find_val, fr_replace_val, case=False, regex=False)
                                    save_live_data(live_db)
                                    st.success(f"🎉 सफलता! `{fr_target_col}` कॉलम में कुल {fr_match_count} रिकॉर्ड्स अपडेट होकर मास्टर डेटाबेस में सुरक्षित हो गए हैं।")
                                    st.session_state["p15_find_replace_confirm_chk"] = False
                                    st.rerun()
                                except Exception as fr_err:
                                    st.error(f"Find & Replace लागू करने में तकनीकी समस्या आई: {fr_err}")

                        # ======================================================================
                        # 🎓 न्यू सब-सिस्टम: Degree + Branch → Subject ऑटो-जेनरेटर
                        #    (Degree के ब्रैकेट में लिखा नंबर अपने-आप Duration कॉलम में चला जाएगा,
                        #     ब्रैकेट/उसका डेटा Degree से हट जाएगा, फिर Degree + Branch जोड़कर
                        #     "Degree (Branch)" फॉर्मेट में Subject कॉलम में लिख दिया जाएगा)
                        # ======================================================================
                        if role == "full_admin" and not st.session_state.admin_lock_state and "Degree" in live_db.columns:
                            st.markdown("---")
                            st.subheader("🎓 Degree + Branch → Subject Auto-Generator (Bracket → Duration)")
                            st.info(
                                "🔓 इस बटन को दबाने पर: Degree कॉलम में मौजूद `(...)` ब्रैकेट में अगर कोई नंबर लिखा है "
                                "तो वह नंबर उसी रो के Duration कॉलम में सेट हो जाएगा, और Degree से ब्रैकेट + उसके अंदर "
                                "का डेटा हटा दिया जाएगा। फिर Degree और Branch को जोड़कर Subject कॉलम में "
                                "`Degree (Branch)` फॉर्मेट में लिख दिया जाएगा। उदाहरण: Degree = `M.Sc.`, "
                                "Branch = `Home Science` → Subject = `M.Sc. (Home Science)`"
                            )

                            bracket_pattern = re.compile(r"\(([^)]*)\)")

                            if st.button(
                                "🚀 Process Degree/Branch → Subject & Duration (All Rows)",
                                type="primary",
                                use_container_width=True,
                                key="p15_degree_branch_subject_auto_btn"
                            ):
                                try:
                                    processed_counter = 0
                                    duration_updated_counter = 0

                                    for idx in live_db.index:
                                        degree_raw = str(live_db.at[idx, "Degree"]) if pd.notna(live_db.at[idx, "Degree"]) else ""
                                        if degree_raw.strip().lower() == "nan":
                                            degree_raw = ""

                                        branch_raw = ""
                                        if "Branch" in live_db.columns and pd.notna(live_db.at[idx, "Branch"]):
                                            branch_raw = str(live_db.at[idx, "Branch"])
                                            if branch_raw.strip().lower() == "nan":
                                                branch_raw = ""

                                        if degree_raw.strip() == "" and branch_raw.strip() == "":
                                            continue

                                        # 1️⃣ Degree में मौजूद हर ब्रैकेट ढूंढें
                                        bracket_matches = bracket_pattern.findall(degree_raw)

                                        # 2️⃣ अगर किसी ब्रैकेट के अंदर सिर्फ नंबर है तो वह Duration कॉलम में डालें
                                        for bracket_content in bracket_matches:
                                            num_match = re.search(r"\d+(\.\d+)?", bracket_content)
                                            if num_match:
                                                if "Duration" in live_db.columns:
                                                    live_db.at[idx, "Duration"] = num_match.group(0)
                                                    duration_updated_counter += 1
                                                break  # पहला नंबर वाला ब्रैकेट मिलते ही रुक जाएँ

                                        # 3️⃣ Degree से हर ब्रैकेट + उसके अंदर का डेटा हटा दें (चाहे नंबर हो या टेक्स्ट)
                                        clean_degree = bracket_pattern.sub("", degree_raw)
                                        clean_degree = re.sub(r"\s{2,}", " ", clean_degree).strip()

                                        # 4️⃣ Degree + Branch जोड़कर Subject कॉलम बनाएँ
                                        branch_clean = branch_raw.strip()
                                        if clean_degree and branch_clean:
                                            new_subject = f"{clean_degree} ({branch_clean})"
                                        elif clean_degree:
                                            new_subject = clean_degree
                                        else:
                                            new_subject = branch_clean

                                        live_db.at[idx, "Degree"] = clean_degree
                                        if "Subject" in live_db.columns:
                                            live_db.at[idx, "Subject"] = new_subject
                                        processed_counter += 1

                                    save_live_data(live_db)
                                    st.success(
                                        f"🎉 सफलता! कुल {processed_counter} रिकॉर्ड्स प्रोसेस किए गए, जिनमें से "
                                        f"{duration_updated_counter} रिकॉर्ड्स में ब्रैकेट वाला नंबर Duration कॉलम में अपडेट हुआ।"
                                    )
                                    st.balloons()
                                    st.rerun()
                                except Exception as deg_err:
                                    st.error(f"Degree/Branch → Subject प्रोसेस करने में तकनीकी समस्या आई: {deg_err}")

                        # ======================================================================
                        # 📚 न्यू सब-सिस्टम: बल्क सब्जेक्ट-वाइज ड्यूरेशन कस्टमाइज़र (सिर्फ एडमिन लॉक-सिक्योर)
                        # ======================================================================
                        if not live_db.empty and "Subject" in live_db.columns:
                            st.markdown("---")
                            st.subheader("📚 Bulk Subject-Wise Duration Settings (Admin Control)")
                            
                            # लॉक स्टेट के आधार पर एडमिन को निर्देश दिखाएं
                            if st.session_state.admin_lock_state:
                                st.warning("🔒 **यह ग्रिड अभी लॉक है:** ड्यूरेशन बदलने के लिए ऊपर जाकर पहले '🔓 लिस्ट अनलॉक करें (Editable)' बटन दबाएं।")
                            else:
                                st.info("🔓 **अनलॉक मोड सक्रिय:** अब आप किसी भी विषय के सामने उसकी कोर्स अवधि (Duration) बदल सकते हैं।")
                            
                            # 1. डेटाबेस से सभी उपलब्ध यूनीक विषयों की लिस्ट निकालें
                            unique_db_subjects = sorted([s for s in live_db["Subject"].dropna().unique() if str(s).strip() != ""])
                            
                            if not unique_db_subjects:
                                st.warning("⚠️ डेटाबेस में कोई भी विषय (Subject) नहीं मिला।")
                            else:
                                # 2. कस्टमाइज़ेशन के लिए एक डेटाफ्रेम मैट्रिक्स तैयार करें
                                subject_duration_mapping = []
                                for sub in unique_db_subjects:
                                    existing_sub_rows = live_db[live_db["Subject"] == sub]
                                    existing_duration = "3" # डिफ़ॉल्ट मान
                                    if not existing_sub_rows.empty:
                                        valid_durations = existing_sub_rows["Duration"].dropna().unique()
                                        valid_durations = [str(d).strip() for d in valid_durations if str(d).strip() != ""]
                                        if valid_durations:
                                            first_val = valid_durations[0].split('.')[0]
                                            if first_val in ["1", "2", "3", "4", "5", "6"]:
                                                existing_duration = first_val
                                    
                                    subject_duration_mapping.append({
                                        "Subject Name": sub,
                                        "Course Duration (Years)": existing_duration
                                    })
                                
                                sub_mapping_df = pd.DataFrame(subject_duration_mapping)
                                
                                # 🚨 सुरक्षा गेटवे: यदि मास्टर लिस्ट लॉक है, तो पूरा ग्रिड डिसेबल रहेगा
                                is_grid_disabled = st.session_state.admin_lock_state
                                
                                # 3. एडमिन के लिए एक इंटरैक्टिव कस्टमाइज़ेशन ग्रिड रेंडर करें
                                edited_sub_mapping_df = st.data_editor(
                                    sub_mapping_df,
                                    use_container_width=True,
                                    disabled=True if is_grid_disabled else ["Subject Name"], # लॉक होने पर पूरी टेबल फ्रीज हो जाएगी
                                    column_config={
                                        "Course Duration (Years)": st.column_config.SelectboxColumn(
                                            "Select Duration",
                                            options=["1", "2", "3", "4", "5", "6"],
                                            required=True,
                                            help="इस विषय के लिए कोर्स की कुल अवधि वर्षों में चुनें"
                                        )
                                    },
                                    key="p15_bulk_subject_duration_editor_grid_final_clean",
                                    hide_index=True
                                )
                                
                                # 🚨 सुरक्षा गेटवे 2: सेव बटन केवल तभी दिखाई देगा जब लिस्ट अनलॉक होगी
                                if not st.session_state.admin_lock_state:
                                    if st.button("💾 Apply & Update Bulk Subject Durations", type="primary", use_container_width=True, key="p15_save_bulk_sub_duration_btn"):
                                        try:
                                            bulk_update_counter = 0
                                            bulk_skip_counter = 0
                                            
                                            # ग्रिड की प्रत्येक रो को लूप करें और मास्टर डेटाबेस में बदलें
                                            for _, edit_row in edited_sub_mapping_df.iterrows():
                                                target_sub = edit_row["Subject Name"]
                                                new_duration_to_apply = edit_row["Course Duration (Years)"]
                                                
                                                # मास्टर डेटाबेस में इस सब्जेक्ट के सभी इंडेक्स ढूंढें
                                                sub_match_indices = live_db[live_db["Subject"] == target_sub].index
                                                
                                                if not sub_match_indices.empty:
                                                    for idx in sub_match_indices:
                                                        # 🚨 अगर इस रो में Duration पहले से भरा हुआ है, तो उसे छोड़ दें (ignore) और अगली रो पर जाएँ
                                                        existing_val = live_db.at[idx, "Duration"]
                                                        existing_val_str = "" if pd.isna(existing_val) else str(existing_val).strip()
                                                        if existing_val_str != "" and existing_val_str.lower() != "nan":
                                                            bulk_skip_counter += 1
                                                            continue

                                                        # Duration खाली है, तभी नया मान भरेंगे
                                                        live_db.at[idx, "Duration"] = str(new_duration_to_apply)
                                                        bulk_update_counter += 1
                                                        
                                            # परिवर्तनों को स्थायी रूप से सेव करें
                                            save_live_data(live_db)
                                            st.success(
                                                f"🎉 शत-प्रतिशत सफलता! कुल {bulk_update_counter} छात्रों का ड्यूरेशन डेटा विषय के अनुसार अपडेट कर दिया गया है। "
                                                f"({bulk_skip_counter} रिकॉर्ड्स को छोड़ दिया गया क्योंकि उनमें Duration पहले से भरा हुआ था)"
                                            )
                                            st.balloons()
                                            st.rerun()
                                        except Exception as bulk_err:
                                            st.error(f"सब्जेक्ट-वाइज ड्यूरेशन सिंक करने में तकनीकी समस्या आई: {bulk_err}")
