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

# ==========================================================
# 📄 P7 (S7.1 se S7.8) — PDF Download system
# Har foil ke toolbar me "📄 PDF" button judta hai. Screen par jo foil dikh raha hai (Marks List / Sign. List / Blank List)
# wahi, Print wale layout me, A4 PDF ban kar download hota hai. (html2pdf.js library browser me cdnjs se aati hai)
# ==========================================================
_P7_PDF_SNIPPET = r"""
<script>
(function () {
  if (window.__p7pdf) { return; }
  window.__p7pdf = true;
  var PAGE_SEL = '.page, .pg, .wrapper, .a4-page-wrapper';
  function loadLib(cb) {
    if (window.html2pdf) { cb(); return; }
    var s = document.createElement('script');
    s.src = 'https://cdnjs.cloudflare.com/ajax/libs/html2pdf.js/0.10.1/html2pdf.bundle.min.js';
    s.onload = cb;
    s.onerror = function () { alert('PDF library load nahi hui (internet check karein). Tab tak 🖨️ Print -> Save as PDF use karein.'); setBtn('📄 PDF'); };
    document.head.appendChild(s);
  }
  function setBtn(txt) { var b = document.getElementById('p7PdfBtn'); if (b) { b.textContent = txt; b.disabled = (txt !== '📄 PDF'); } }
  function printCss() {
    var out = '';
    try {
      Array.prototype.forEach.call(document.styleSheets, function (sh) {
        var rules; try { rules = sh.cssRules; } catch (e) { return; }
        Array.prototype.forEach.call(rules || [], function (r) {
          if (r.type === 4 && r.media && /print/i.test(r.media.mediaText)) {
            Array.prototype.forEach.call(r.cssRules, function (x) { out += x.cssText + '\n'; });
          }
        });
      });
    } catch (e) {}
    return out + '\n.p7pdfbar, .bar { display: none !important; }\nhtml, body, #sw { height: auto !important; max-height: none !important; overflow: visible !important; }\n';
  }
  window.p7MakePdf = function () {
    setBtn('⏳ PDF ban rahi hai...');
    loadLib(function () {
      try { if (typeof editing !== 'undefined' && editing && typeof setMode === 'function') { setMode(false); } } catch (e) {}
      var target = document.getElementById('sw') || document.body;
      var st = document.createElement('style'); st.id = 'p7pdfstyle'; st.textContent = printCss(); document.head.appendChild(st);
      var pages = Array.prototype.slice.call(target.querySelectorAll(PAGE_SEL)).filter(function (e) {
        return e.offsetParent !== null && !(e.parentElement && e.parentElement.closest(PAGE_SEL));
      });
      var old = pages.map(function (e) { return e.style.pageBreakAfter; });
      // scroll-box (jaise #sw: height 634px + max-height) hatao taaki SAARE pages capture hon, sirf screen par dikhne wala hissa nahi
      var tsv = { h: target.style.height, mh: target.style.maxHeight, ov: target.style.overflow, oy: target.style.overflowY };
      target.style.height = 'auto'; target.style.maxHeight = 'none'; target.style.overflow = 'visible'; target.style.overflowY = 'visible';
      var fullH = Math.max(target.scrollHeight, target.offsetHeight, 1), fullW = Math.max(target.scrollWidth, 900);
      var sc = Math.max(0.7, Math.min(2, Math.sqrt(16000000 / (fullW * fullH))));
      pages.forEach(function (e, i) { e.style.pageBreakAfter = (i < pages.length - 1) ? 'always' : 'auto'; });
      var landscape = /size:\s*A4\s+landscape/i.test(document.documentElement.innerHTML);
      var ex = document.querySelector('.exam');
      var nm = ((ex ? ex.textContent : '') || document.title || 'CCE Foil').replace(/^\s*Examination\s*:?\s*/i, '').replace(/[^A-Za-z0-9 ._()-]+/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 80) || 'CCE Foil';
      var opt = {
        margin: 6, filename: nm + '.pdf',
        image: { type: 'jpeg', quality: 0.95 },
        html2canvas: { scale: sc, useCORS: true, scrollX: 0, scrollY: 0, windowWidth: fullW, windowHeight: fullH },
        jsPDF: { unit: 'mm', format: 'a4', orientation: landscape ? 'landscape' : 'portrait' },
        pagebreak: { mode: ['css', 'legacy'], avoid: 'tr' }
      };
      function done() {
        pages.forEach(function (e, i) { e.style.pageBreakAfter = old[i]; });
        target.style.height = tsv.h; target.style.maxHeight = tsv.mh; target.style.overflow = tsv.ov; target.style.overflowY = tsv.oy;
        var x = document.getElementById('p7pdfstyle'); if (x) { x.parentNode.removeChild(x); }
        setBtn('📄 PDF');
      }
      try {
        window.html2pdf().set(opt).from(target).save().then(done, function () { done(); alert('PDF nahi ban payi. 🖨️ Print -> Save as PDF use karein.'); });
      } catch (e) { done(); alert('PDF nahi ban payi. 🖨️ Print -> Save as PDF use karein.'); }
    });
  };
  function addBtn() {
    if (document.getElementById('p7PdfBtn')) { return; }
    var b = document.createElement('button');
    b.id = 'p7PdfBtn'; b.type = 'button'; b.textContent = '📄 PDF';
    b.addEventListener('click', function () { window.p7MakePdf(); });
    var bar = document.querySelector('.bar');
    if (bar) { bar.appendChild(b); }
    else {
      var d = document.createElement('div');
      d.className = 'p7pdfbar';
      d.style.cssText = 'position:sticky;top:0;z-index:50;background:#fff;padding:4px 8px;text-align:right;width:100%;box-sizing:border-box;';
      d.appendChild(b);
      document.body.insertBefore(d, document.body.firstChild);
    }
  }
  addBtn();
})();
</script>
"""

def _p7_pdf_inject(html_doc):
    """Kisi bhi foil ke HTML me '📄 PDF' button + script jodta hai (</body> se pehle)."""
    _s = str(html_doc)
    if "p7PdfBtn" in _s:
        return _s
    _i = _s.lower().rfind("</body>")
    return (_s[:_i] + _P7_PDF_SNIPPET + _s[_i:]) if _i >= 0 else (_s + _P7_PDF_SNIPPET)

# ==========================================================
# 🧩 P7 FORMAT 5: foil ke andar se Master Database me Save karne ke liye chhota two-way component
# (alag file ki zaroorat nahi: index.html app chalte waqt khud ban jaati hai)
# ==========================================================
_F5_SHELL_HTML = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>html,body{overflow:hidden !important;}#sw{height:634px;max-height:calc(100vh - 8px);overflow-y:scroll;overflow-x:auto;box-sizing:border-box;}@media print{html,body{overflow:visible !important;height:auto !important;}#sw{height:auto !important;overflow:visible !important;}}</style>
<style id="dyn"></style>
</head>
<body>
<div id="sw">
<div class="bar">
  <span id="statusLbl"></span>
  <span id="modeLbl">Mode: 🖨️ Print Ready</span>
  <button id="modeBtn" type="button">✏️ Data Entry Mode</button>
  <button id="signBtn" type="button">📝 Sign. List</button>
  <button id="saveBtn" type="button">💾 Save to Database</button>
  <button id="printBtn" type="button">🖨️ Print</button>
</div>
<div id="marksSet"></div>
<div id="signSet"></div>
</div>
<script>
  var A = null, domSig = null, cells = [], editing = false, signing = false;
  var TOPN = 2, PREFILL_HTML = "";
  var btn = document.getElementById('modeBtn'), lbl = document.getElementById('modeLbl');
  var signBtn = document.getElementById('signBtn'), saveBtn = document.getElementById('saveBtn');
  var statusLbl = document.getElementById('statusLbl');

  function normMark(t) { t = (t || '').trim(); if (/^a(b)?$/i.test(t)) { return 'AB'; } if (/^[0-9]+([.][0-9]+)?$/.test(t)) { var r = Math.floor(parseFloat(t) + 0.5); return (r < 10 ? '0' : '') + r; } return t; }
  function normCell(td) { var o = td.textContent || ''; var n = normMark(o); if (n !== o) { td.textContent = n; } return n; }
  function post(type, data) {
    var m = {isStreamlitMessage: true, type: type};
    for (var k in data) { m[k] = data[k]; }
    window.parent.postMessage(m, "*");
  }

  var ones = ['Zero','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten','Eleven','Twelve','Thirteen','Fourteen','Fifteen','Sixteen','Seventeen','Eighteen','Nineteen'];
  var tens = ['','','Twenty','Thirty','Forty','Fifty','Sixty','Seventy','Eighty','Ninety'];
  function w(n) {
    if (n < 20) { return ones[n]; }
    if (n < 100) { return tens[Math.floor(n / 10)] + (n % 10 ? ' ' + ones[n % 10] : ''); }
    if (n < 1000) { return ones[Math.floor(n / 100)] + ' Hundred' + (n % 100 ? ' ' + w(n % 100) : ''); }
    return String(n);
  }
  function words(x) {
    var s = String(Math.round(x * 100) / 100);
    var p = s.split('.');
    var out = w(parseInt(p[0], 10));
    if (p[1]) { out += ' Point ' + p[1].split('').map(function(d) { return ones[parseInt(d, 10)]; }).join(' '); }
    return out;
  }

  // Total = CCE-I/II/III me se sabse zyada TOPN marks ka jod (teeno bhare hon tabhi); wahi cells green; 2/3 AB => "2 AB"/"3 AB"
  function calcRow(tr) {
    var eds = Array.prototype.slice.call(tr.querySelectorAll('td.ed'));
    var tot = tr.querySelector('td.tot');
    var wd = tr.querySelector('td.wd');
    var items = [], filled = 0, abCount = 0;
    eds.forEach(function(c, i) {
      c.classList.remove('hi');
      var t = (c.textContent || '').trim();
      c.classList.toggle('ab', t.toUpperCase() === 'AB');
      if (t !== '') { filled++; }
      if (t.toUpperCase() === 'AB') { abCount++; }
      var v = parseFloat(t);
      if (!isNaN(v)) { items.push({v: v, i: i}); }
    });
    function clearTot() {
      tot.innerHTML = PREFILL_HTML; wd.innerHTML = PREFILL_HTML;
      tot.classList.remove('has'); wd.classList.remove('has');
    }
    if (filled < eds.length) { clearTot(); return; }
    if (abCount >= 2) {
      var abTxt = abCount + " <span class='ab'>AB</span>";
      tot.innerHTML = abTxt; wd.innerHTML = abTxt;
      tot.classList.add('has'); wd.classList.add('has');
      return;
    }
    if (!items.length) { clearTot(); return; }
    items.sort(function(a, b) { return (b.v - a.v) || (a.i - b.i); });
    var sum = 0;
    items.slice(0, TOPN).forEach(function(t) { sum += t.v; eds[t.i].classList.add('hi'); });
    sum = Math.round(sum * 100) / 100;
    tot.textContent = String(sum);
    wd.textContent = words(sum);
    tot.classList.add('has'); wd.classList.add('has');
  }

  function setSign(on) {
    if (on && editing) { setMode(false); }
    signing = on;
    document.body.classList.toggle('signmode', on);
    signBtn.textContent = on ? '↩️ Marks List (वापस)' : '📝 Sign. List';
    btn.disabled = on; saveBtn.disabled = on;
    lbl.textContent = on ? 'Mode: 📝 Sign. List' : 'Mode: 🖨️ Print Ready';
  }
  function setMode(on) {
    editing = on;
    cells.forEach(function(td) { td.contentEditable = on ? 'true' : 'false'; });
    if (!on) { cells.forEach(function(td) { normCell(td); }); cells.forEach(function(td) { calcRow(td.parentElement); }); }
    document.body.classList.toggle('entry', on);
    btn.textContent = on ? '✅ Done (Print ke liye)' : '✏️ Data Entry Mode';
    lbl.textContent = on ? 'Mode: ✏️ Data Entry' : 'Mode: 🖨️ Print Ready';
    if (on && cells.length) { cells[0].focus(); }
  }
  btn.addEventListener('click', function() { setMode(!editing); });
  signBtn.addEventListener('click', function() { setSign(!signing); });
  document.getElementById('printBtn').addEventListener('click', function() { window.print(); });
  window.addEventListener('beforeprint', function() { if (editing) { setMode(false); } });

  saveBtn.addEventListener('click', function() {
    if (editing) { setMode(false); }
    var rows = Array.prototype.slice.call(document.querySelectorAll('#marksSet tbody tr'));
    var marks = rows.map(function(tr) {
      return Array.prototype.slice.call(tr.querySelectorAll('td.ed')).map(function(c) { return normCell(c); });
    });
    statusLbl.textContent = '⏳ Saving...';
    post("streamlit:setComponentValue", {value: {action: "save", nonce: String(Date.now()), sig: A.data_sig, marks: marks}, dataType: "json"});
  });

  function build(a) {
    document.getElementById('marksSet').innerHTML = a.marks_html;
    document.getElementById('signSet').innerHTML = a.sign_html;
    TOPN = a.topn; PREFILL_HTML = a.prefill_html;
    cells = Array.prototype.slice.call(document.querySelectorAll('#marksSet td.ed'));
    cells.forEach(function(td, i) {
      td.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          var nxt = cells[i + 3];   // ek row neeche, usi column me
          if (nxt) { nxt.focus(); }
        }
      });
      td.addEventListener('input', function() { calcRow(td.parentElement); });
      td.addEventListener('blur', function() { normCell(td); calcRow(td.parentElement); });
    });
    document.querySelectorAll('#marksSet tbody tr').forEach(calcRow);   // Database se aaye marks ka Total/green/In Words
    editing = false;
    document.body.classList.remove('entry');
    btn.textContent = '✏️ Data Entry Mode';
    lbl.textContent = signing ? 'Mode: 📝 Sign. List' : 'Mode: 🖨️ Print Ready';
  }

  function onRender(a) {
    A = a;
    document.getElementById('dyn').textContent = a.css;
    if (a.dom_sig !== domSig) { domSig = a.dom_sig; build(a); }
    saveBtn.style.display = a.can_save ? '' : 'none';
    statusLbl.textContent = a.status || '';
    post("streamlit:setFrameHeight", {height: 650});
  }

  window.addEventListener("message", function(ev) {
    var d = ev.data;
    if (d && d.type === "streamlit:render") { onRender(d.args); }
  });
  post("streamlit:componentReady", {apiVersion: 1});
</script>
</body>
</html>
"""


_F7_SHELL_HTML = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>html,body{overflow:hidden !important;}#sw{height:634px;max-height:calc(100vh - 8px);overflow-y:scroll;overflow-x:auto;box-sizing:border-box;}@media print{html,body{overflow:visible !important;height:auto !important;}#sw{height:auto !important;overflow:visible !important;}}</style>
<style id="dyn"></style>
</head>
<body>
<div id="sw">
<div class="bar">
  <span id="statusLbl"></span>
  <span id="modeLbl">Mode: 🖨️ Print Ready</span>
  <button id="modeBtn" type="button">✏️ Data Entry Mode</button>
  <button id="blankBtn" type="button">📄 Blank List</button>
  <button id="saveBtn" type="button">💾 Save to Database</button>
  <button id="uploadBtn" type="button">📤 Upload Image</button>
  <input id="imgInput" type="file" accept="image/*" style="display:none">
  <button id="printBtn" type="button">🖨️ Print</button>
</div>
<div id="marksSet"></div>
<div id="blankSet"></div>
</div>
<script>
  var A = null, domSig = null, cells = [], editing = false, blanking = false;
  var TOPN = 2, NP = 6;
  var btn = document.getElementById('modeBtn'), lbl = document.getElementById('modeLbl');
  var blankBtn = document.getElementById('blankBtn'), saveBtn = document.getElementById('saveBtn');
  var statusLbl = document.getElementById('statusLbl');
  var uploadBtn = document.getElementById('uploadBtn'), imgInput = document.getElementById('imgInput');
  var lastFillNonce = null;

  function normMark(t) { t = (t || '').trim(); if (/^a(b)?$/i.test(t)) { return 'AB'; } if (/^[0-9]+([.][0-9]+)?$/.test(t)) { var r = Math.floor(parseFloat(t) + 0.5); return (r < 10 ? '0' : '') + r; } return t; }
  function normCell(td) { var o = td.textContent || ''; var n = normMark(o); if (n !== o) { td.textContent = n; } return n; }
  function post(type, data) {
    var m = {isStreamlitMessage: true, type: type};
    for (var k in data) { m[k] = data[k]; }
    window.parent.postMessage(m, "*");
  }

  // 📤 Image upload: photo/screenshot ko chhota karke Python ko bhejte hain; wahan se padhe hue numbers wapas cells me bharte hain
  uploadBtn.addEventListener('click', function() { imgInput.value = ''; imgInput.click(); });
  imgInput.addEventListener('change', function() {
    var f = imgInput.files && imgInput.files[0];
    if (!f) { return; }
    statusLbl.textContent = '⏳ Image padh raha hoon...';
    var rd = new FileReader();
    rd.onload = function() {
      var im = new Image();
      im.onload = function() {
        var MAXD = 2000, sc = Math.min(1, MAXD / Math.max(im.width, im.height));
        var cv = document.createElement('canvas');
        cv.width = Math.round(im.width * sc); cv.height = Math.round(im.height * sc);
        var cx = cv.getContext('2d');
        cx.fillStyle = '#fff'; cx.fillRect(0, 0, cv.width, cv.height);
        cx.drawImage(im, 0, 0, cv.width, cv.height);
        post("streamlit:setComponentValue", {value: {action: "ocr", nonce: String(Date.now()), sig: A.data_sig, image: cv.toDataURL('image/jpeg', 0.88)}, dataType: "json"});
      };
      im.onerror = function() { statusLbl.textContent = '❌ Image khul nahi payi'; };
      im.src = rd.result;
    };
    rd.readAsDataURL(f);
  });

  // OCR se aaye numbers cells me bharo (sirf non-empty values; baaki cells jaise the waise), phir Total/Master Total dobara
  function applyFill(fl) {
    var rows = Array.prototype.slice.call(document.querySelectorAll('#marksSet tbody tr'));
    var n = 0;
    rows.forEach(function(tr, i) {
      var vals = fl.marks[i] || [];
      var eds = tr.querySelectorAll('td.ed');
      for (var j = 0; j < eds.length; j++) {
        var v = (vals[j] == null ? '' : String(vals[j])).trim();
        if (v !== '') { eds[j].textContent = v; n++; }
      }
      calcRow(tr);
    });
    setMode(true);   // check/sudhaar karke Save kar sakein
    statusLbl.textContent = fl.msg || ('✅ ' + n + ' cells bhare');
  }

  // Har Paper: teeno CCE bhare hon tabhi Total (sabse zyada TOPN ka jod); 2/3 AB => "2 AB"/"3 AB".
  // Master Total = sab Paper ke Total ka jod (AB wale Paper ka 0); sab Paper ka Total aaye tabhi.
  function calcRow(tr) {
    var eds = Array.prototype.slice.call(tr.querySelectorAll('td.ed'));
    var tots = Array.prototype.slice.call(tr.querySelectorAll('td.ptot'));
    var mt = tr.querySelector('td.mt');
    var master = 0, allDone = tots.length > 0;
    for (var p = 0; p < tots.length; p++) {
      var g = eds.slice(p * 3, p * 3 + 3);
      var filled = 0, abCount = 0, nums = [];
      g.forEach(function(c) {
        var t = (c.textContent || '').trim();
        c.classList.toggle('ab', t.toUpperCase() === 'AB');
        if (t !== '') { filled++; }
        if (t.toUpperCase() === 'AB') { abCount++; }
        var v = parseFloat(t);
        if (!isNaN(v) && t.toUpperCase() !== 'AB') { nums.push(v); }
      });
      var cell = tots[p];
      if (filled < 3) { cell.innerHTML = ''; allDone = false; continue; }
      if (abCount >= 2) { cell.innerHTML = abCount + " <span class='ab'>AB</span>"; continue; }
      nums.sort(function(a, b) { return b - a; });
      var s = 0;
      nums.slice(0, TOPN).forEach(function(x) { s += x; });
      s = Math.round(s * 100) / 100;
      cell.textContent = String(s);
      master += s;
    }
    if (mt) { mt.textContent = allDone ? String(Math.round(master * 100) / 100) : ''; }
  }

  function setBlank(on) {
    if (on && editing) { setMode(false); }
    blanking = on;
    document.body.classList.toggle('blankmode', on);
    blankBtn.textContent = on ? '↩️ Marks List (वापस)' : '📄 Blank List';
    btn.disabled = on; saveBtn.disabled = on; uploadBtn.disabled = on;
    lbl.textContent = on ? 'Mode: 📄 Blank List' : 'Mode: 🖨️ Print Ready';
  }
  function setMode(on) {
    editing = on;
    cells.forEach(function(td) { td.contentEditable = on ? 'true' : 'false'; });
    if (!on) { cells.forEach(function(td) { normCell(td); }); cells.forEach(function(td) { calcRow(td.parentElement); }); }
    document.body.classList.toggle('entry', on);
    btn.textContent = on ? '✅ Done (Print ke liye)' : '✏️ Data Entry Mode';
    lbl.textContent = on ? 'Mode: ✏️ Data Entry' : 'Mode: 🖨️ Print Ready';
    if (on && cells.length) { cells[0].focus(); }
  }
  btn.addEventListener('click', function() { setMode(!editing); });
  blankBtn.addEventListener('click', function() { setBlank(!blanking); });
  document.getElementById('printBtn').addEventListener('click', function() { window.print(); });
  window.addEventListener('beforeprint', function() { if (editing) { setMode(false); } });

  saveBtn.addEventListener('click', function() {
    if (editing) { setMode(false); }
    var rows = Array.prototype.slice.call(document.querySelectorAll('#marksSet tbody tr'));
    var marks = rows.map(function(tr) {
      return Array.prototype.slice.call(tr.querySelectorAll('td.ed')).map(function(c) { return normCell(c); });
    });
    statusLbl.textContent = '⏳ Saving...';
    post("streamlit:setComponentValue", {value: {action: "save", nonce: String(Date.now()), sig: A.data_sig, marks: marks}, dataType: "json"});
  });

  function build(a) {
    document.getElementById('marksSet').innerHTML = a.marks_html;
    document.getElementById('blankSet').innerHTML = a.blank_html;
    TOPN = a.topn; NP = a.np;
    cells = Array.prototype.slice.call(document.querySelectorAll('#marksSet td.ed'));
    var step = NP * 3;   // ek row neeche, usi column me
    cells.forEach(function(td, i) {
      td.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          var nxt = cells[i + step];
          if (nxt) { nxt.focus(); }
        }
      });
      td.addEventListener('input', function() { calcRow(td.parentElement); });
      td.addEventListener('blur', function() { normCell(td); calcRow(td.parentElement); });
    });
    document.querySelectorAll('#marksSet tbody tr').forEach(calcRow);
    editing = false;
    document.body.classList.remove('entry');
    btn.textContent = '✏️ Data Entry Mode';
    lbl.textContent = blanking ? 'Mode: 📄 Blank List' : 'Mode: 🖨️ Print Ready';
  }

  function onRender(a) {
    A = a;
    document.getElementById('dyn').textContent = a.css;
    if (a.dom_sig !== domSig) { domSig = a.dom_sig; build(a); }
    saveBtn.style.display = a.can_save ? '' : 'none';
    uploadBtn.style.display = a.can_save ? '' : 'none';
    statusLbl.textContent = a.status || '';
    if (a.fill && a.fill.sig === a.data_sig && a.fill.nonce !== lastFillNonce) {
      lastFillNonce = a.fill.nonce;
      applyFill(a.fill);
    }
    post("streamlit:setFrameHeight", {height: 650});
  }

  window.addEventListener("message", function(ev) {
    var d = ev.data;
    if (d && d.type === "streamlit:render") { onRender(d.args); }
  });
  post("streamlit:componentReady", {apiVersion: 1});
</script>
</body>
</html>
"""


@st.cache_resource(show_spinner=False)
def _p7_get_foil_component_f7():
    """F7 ka alag two-way component (F5 wale se bilkul alag folder/naam)."""
    import tempfile
    try:
        _base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _base = os.getcwd()
    for _root in (_base, tempfile.gettempdir()):
        try:
            _d = os.path.join(_root, "_p7_foil_component_f7_v3")
            os.makedirs(_d, exist_ok=True)
            with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
                _fh.write(_p7_pdf_inject(_F7_SHELL_HTML))
            return components.declare_component("p7_foil_marks_component_f7_v3", path=_d)
        except Exception:
            continue
    return None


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
# 📄 S7.2 — University Entry Foil: F1 jaisa Side-by-Side foil + F7 jaisa Data Entry / Save / Upload Image toolbar
# ==========================================================
_UEF_SHELL_HTML = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>html,body{overflow:hidden !important;}#sw{height:634px;max-height:calc(100vh - 8px);overflow-y:scroll;overflow-x:auto;box-sizing:border-box;}@media print{html,body{overflow:visible !important;height:auto !important;}#sw{height:auto !important;overflow:visible !important;}}</style>
<style id="dyn"></style>
</head>
<body>
<div id="sw">
<div class="bar">
  <span id="statusLbl"></span>
  <span id="modeLbl">Mode: 🖨️ Print Ready</span>
  <button id="modeBtn" type="button">✏️ Data Entry Mode</button>
  <button id="blankBtn" type="button">📄 Blank List</button>
  <button id="saveBtn" type="button">💾 Save to Database</button>
  <button id="uploadBtn" type="button">📤 Upload Image</button>
  <input id="imgInput" type="file" accept="image/*" style="display:none">
  <button id="printBtn" type="button">🖨️ Print</button>
</div>
<div id="marksSet"></div>
<div id="blankSet"></div>
</div>
<script>
  var A = null, domSig = null, cells = [], editing = false, blanking = false;
  var btn = document.getElementById('modeBtn'), lbl = document.getElementById('modeLbl');
  var blankBtn = document.getElementById('blankBtn'), saveBtn = document.getElementById('saveBtn');
  var statusLbl = document.getElementById('statusLbl');
  var uploadBtn = document.getElementById('uploadBtn'), imgInput = document.getElementById('imgInput');
  var lastFillNonce = null;

  function normMark(t) { t = (t || '').trim(); if (/^a(b)?$/i.test(t)) { return 'AB'; } if (/^[0-9]+([.][0-9]+)?$/.test(t)) { var r = Math.floor(parseFloat(t) + 0.5); return (r < 10 ? '0' : '') + r; } return t; }
  function normCell(td) { var o = td.textContent || ''; var n = normMark(o); if (n !== o) { td.textContent = n; } return n; }
  function post(type, data) {
    var m = {isStreamlitMessage: true, type: type};
    for (var k in data) { m[k] = data[k]; }
    window.parent.postMessage(m, "*");
  }

  // ---- number -> words (In Words column) ----
  var ONES = ['ZERO','ONE','TWO','THREE','FOUR','FIVE','SIX','SEVEN','EIGHT','NINE','TEN','ELEVEN','TWELVE','THIRTEEN','FOURTEEN','FIFTEEN','SIXTEEN','SEVENTEEN','EIGHTEEN','NINETEEN'];
  var TENS = ['','','TWENTY','THIRTY','FORTY','FIFTY','SIXTY','SEVENTY','EIGHTY','NINETY'];
  function intWords(n) {
    if (n < 20) { return ONES[n]; }
    if (n < 100) { return TENS[Math.floor(n / 10)] + (n % 10 ? ' ' + ONES[n % 10] : ''); }
    if (n < 1000) { return ONES[Math.floor(n / 100)] + ' HUNDRED' + (n % 100 ? ' ' + intWords(n % 100) : ''); }
    return String(n);
  }
  function numWords(t) {
    t = (t || '').trim();
    if (!t) { return ''; }
    if (t.toUpperCase() === 'AB') { return 'ABSENT'; }
    if (!/^\d+(\.\d+)?$/.test(t)) { return ''; }
    var parts = t.split('.');
    var w = intWords(parseInt(parts[0], 10));
    if (parts.length > 1) {
      var fr = parts[1].replace(/0+$/, '');
      if (fr !== '') {
        w += ' POINT ' + fr.split('').map(function(d) { return ONES[parseInt(d, 10)]; }).join(' ');
      }
    }
    return w + ' ONLY';
  }

  // ---- header (Examination / Subject / Paper / Max / Min) ----
  function setHdr(sel, text, dots) {
    var t = (text === null || text === undefined) ? '' : String(text).trim();
    var shown = t !== '' ? t : new Array(dots + 1).join('.');
    document.querySelectorAll(sel).forEach(function(el) { el.textContent = shown; });
  }
  function applyHeader(h) {
    h = h || {};
    setHdr('.h-exam', h.exam, 8);
    setHdr('.h-subj', h.subject, 22);
    setHdr('.h-paper', h.paper, 18);
    setHdr('.h-min', h.minpass, 10);
  }

  // marks -> In Words, AB, Min Pass se kam => red, aur Maximum Marks (entered marks me sabse bada)
  function recalc() {
    var minp = NaN;
    if (A && A.hdr && A.hdr.minpass !== '' && A.hdr.minpass !== null && A.hdr.minpass !== undefined) { minp = parseFloat(A.hdr.minpass); }
    var mx = null;
    document.querySelectorAll('#marksSet td.ed').forEach(function(td) {
      var t = (td.textContent || '').trim();
      td.classList.toggle('ab', t.toUpperCase() === 'AB');
      var num = /^\d+(\.\d+)?$/.test(t) ? parseFloat(t) : NaN;
      var low = !isNaN(num) && !isNaN(minp) && num < minp;
      td.classList.toggle('low', low);
      var wd = td.parentElement.querySelector('td.wd');
      if (wd) { wd.textContent = numWords(t); wd.classList.toggle('low', low); }
      if (!isNaN(num) && (mx === null || num > mx)) { mx = num; }
    });
    setHdr('.h-max', mx === null ? '' : String(Math.round(mx * 100) / 100), 14);
  }

  // 📤 Image upload: photo/screenshot chhota karke Python ko bhejte hain; wahan se padhe numbers wapas cells me bharte hain
  uploadBtn.addEventListener('click', function() { imgInput.value = ''; imgInput.click(); });
  imgInput.addEventListener('change', function() {
    var f = imgInput.files && imgInput.files[0];
    if (!f) { return; }
    statusLbl.textContent = '⏳ Image padh raha hoon...';
    var rd = new FileReader();
    rd.onload = function() {
      var im = new Image();
      im.onload = function() {
        var MAXD = 2000, sc = Math.min(1, MAXD / Math.max(im.width, im.height));
        var cv = document.createElement('canvas');
        cv.width = Math.round(im.width * sc); cv.height = Math.round(im.height * sc);
        var cx = cv.getContext('2d');
        cx.fillStyle = '#fff'; cx.fillRect(0, 0, cv.width, cv.height);
        cx.drawImage(im, 0, 0, cv.width, cv.height);
        post("streamlit:setComponentValue", {value: {action: "ocr", nonce: String(Date.now()), sig: A.data_sig, image: cv.toDataURL('image/jpeg', 0.88)}, dataType: "json"});
      };
      im.onerror = function() { statusLbl.textContent = '❌ Image khul nahi payi'; };
      im.src = rd.result;
    };
    rd.readAsDataURL(f);
  });

  function applyFill(fl) {
    var n = 0;
    cells.forEach(function(td) {
      var i = parseInt(td.getAttribute('data-i'), 10);
      var v = (fl.marks[i] === null || fl.marks[i] === undefined) ? '' : String(fl.marks[i]).trim();
      if (v !== '') { td.textContent = normMark(v); n++; }
    });
    recalc();
    setMode(true);   // check/sudhaar karke Save kar sakein
    statusLbl.textContent = fl.msg || ('✅ ' + n + ' cells bhare');
  }

  function setBlank(on) {
    if (on && editing) { setMode(false); }
    blanking = on;
    document.body.classList.toggle('blankmode', on);
    blankBtn.textContent = on ? '↩️ Marks List (वापस)' : '📄 Blank List';
    btn.disabled = on; saveBtn.disabled = on; uploadBtn.disabled = on;
    lbl.textContent = on ? 'Mode: 📄 Blank List' : 'Mode: 🖨️ Print Ready';
  }
  function setMode(on) {
    editing = on;
    cells.forEach(function(td) { td.contentEditable = on ? 'true' : 'false'; });
    if (!on) { cells.forEach(function(td) { normCell(td); }); recalc(); }
    document.body.classList.toggle('entry', on);
    btn.textContent = on ? '✅ Done (Print ke liye)' : '✏️ Data Entry Mode';
    lbl.textContent = on ? 'Mode: ✏️ Data Entry' : 'Mode: 🖨️ Print Ready';
    if (on && cells.length) { cells[0].focus(); }
  }
  btn.addEventListener('click', function() { setMode(!editing); });
  blankBtn.addEventListener('click', function() { setBlank(!blanking); });
  document.getElementById('printBtn').addEventListener('click', function() { window.print(); });
  window.addEventListener('beforeprint', function() { if (editing) { setMode(false); } });

  saveBtn.addEventListener('click', function() {
    if (editing) { setMode(false); }
    var n = (A && A.total) ? A.total : cells.length;
    var marks = [];
    for (var k = 0; k < n; k++) { marks.push(''); }
    cells.forEach(function(td) { marks[parseInt(td.getAttribute('data-i'), 10)] = normCell(td); });
    statusLbl.textContent = '⏳ Saving...';
    post("streamlit:setComponentValue", {value: {action: "save", nonce: String(Date.now()), sig: A.data_sig, marks: marks}, dataType: "json"});
  });

  function build(a) {
    document.getElementById('marksSet').innerHTML = a.marks_html;
    document.getElementById('blankSet').innerHTML = a.blank_html;
    cells = Array.prototype.slice.call(document.querySelectorAll('#marksSet td.ed'));
    cells.sort(function(x, y) { return parseInt(x.getAttribute('data-i'), 10) - parseInt(y.getAttribute('data-i'), 10); });
    cells.forEach(function(td, pos) {
      td.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          var nxt = cells[pos + 1];   // agla student
          if (nxt) { nxt.focus(); }
        }
      });
      td.addEventListener('input', recalc);
      td.addEventListener('blur', function() { normCell(td); recalc(); });
    });
    editing = false;
    document.body.classList.remove('entry');
    btn.textContent = '✏️ Data Entry Mode';
    lbl.textContent = blanking ? 'Mode: 📄 Blank List' : 'Mode: 🖨️ Print Ready';
  }

  function onRender(a) {
    A = a;
    document.getElementById('dyn').textContent = a.css;
    if (a.dom_sig !== domSig) { domSig = a.dom_sig; build(a); }
    applyHeader(a.hdr);
    recalc();
    saveBtn.style.display = a.can_save ? '' : 'none';
    uploadBtn.style.display = a.can_save ? '' : 'none';
    statusLbl.textContent = a.status || '';
    if (a.fill && a.fill.sig === a.data_sig && a.fill.nonce !== lastFillNonce) {
      lastFillNonce = a.fill.nonce;
      applyFill(a.fill);
    }
    post("streamlit:setFrameHeight", {height: 650});
  }

  window.addEventListener("message", function(ev) {
    var d = ev.data;
    if (d && d.type === "streamlit:render") { onRender(d.args); }
  });
  post("streamlit:componentReady", {apiVersion: 1});
</script>
</body>
</html>
"""


@st.cache_resource(show_spinner=False)
def _p7_get_foil_component_uef():
    """S7.2 (University Entry Foil) ka alag two-way component (F5/F7 wale se bilkul alag folder/naam)."""
    import tempfile
    try:
        _base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _base = os.getcwd()
    for _root in (_base, tempfile.gettempdir()):
        try:
            _d = os.path.join(_root, "_p7_foil_component_uef_v3")
            os.makedirs(_d, exist_ok=True)
            with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
                _fh.write(_p7_pdf_inject(_UEF_SHELL_HTML))
            return components.declare_component("p7_foil_marks_component_uef_v3", path=_d)
        except Exception:
            continue
    return None


def _p7_uef_ocr_image(data_url):
    """S7.2 ki image (foil ki photo/screenshot) se sirf 'Marks Obtained (In Fig)' ke numbers padhta hai (Claude vision).
    Return: (rows, error). rows = [{"s_no": "1", "roll": "25360001", "marks": "15"}, ...]"""
    import re as _re, json as _json
    _prompt = (
        "This image is a university marks foil (CCE) for college students. The table has columns: Code No. (serial number), "
        "Roll No. (or the student's name/ID), and 'Marks Obtained' split into 'In Fig' (figures) and 'In Words'. "
        "The image may contain one foil or two foils side by side.\n"
        "Read EVERY student row. For each row return the Code No. as s_no, the Roll No. (or the text printed in that column) as roll, "
        "and ONLY the number written in the 'In Fig' column as marks. Do NOT return the words column.\n"
        "Rules: marks are numbers (may have a decimal point) or the text AB for absent. If a cell is empty or you cannot read it "
        "with certainty, use an empty string \"\" - never guess or calculate.\n"
        "Return ONLY valid JSON, no markdown, in exactly this shape:\n"
        '{"rows":[{"s_no":"1","roll":"25360001","marks":"15"},{"s_no":"2","roll":"25360002","marks":"AB"}]}'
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


@st.cache_resource(show_spinner=False)
def _p7_get_foil_component():
    """index.html ko app ke saath wale folder me likh kar two-way component register karta hai."""
    import tempfile
    try:
        _base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _base = os.getcwd()
    for _root in (_base, tempfile.gettempdir()):
        try:
            _d = os.path.join(_root, "_p7_foil_component_v3")
            os.makedirs(_d, exist_ok=True)
            with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
                _fh.write(_p7_pdf_inject(_F5_SHELL_HTML))
            return components.declare_component("p7_foil_marks_component_v3", path=_d)
        except Exception:
            continue
    return None
  # 🟢 यह लाइन यहाँ नीचे जोड़नी है

# 🟢 P10 प्रिंट ट्रांसलेशन फीचर के लिए लाइब्रेरी (अगर इंस्टॉल नहीं है तो feature अपने आप डिसेबल हो जाएगा)
try:
    from deep_translator import GoogleTranslator
    TRANSLATOR_AVAILABLE = True
except Exception:
    TRANSLATOR_AVAILABLE = False

# ==========================================================
# ⚙️ स्टेप 1: पेज का लेआउट सेट करें और डिफ़ॉल्ट थीम्स बनाएं
# ==========================================================
st.set_page_config(layout="wide", page_title="Permanent Shared Live Database")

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
    "P2": "Admission panel", "P7": "CCE panel", "P15": "Panel admin"
}

DEFAULT_COLUMNS = [
    "Admission Year", "Admission Session", "Eligibility Name", "Admission Application Number",
    "Admission Date", "Unique ID", "Roll No.", "Application Enrollment No.",
    "Enrollment No.", "Student Name", "Father Name", "Mother Name", "Date of Birth",
    "Category", "Subject Code", "Subject", "Duration", "Mobile Number", "Email ID", "Address", "Status",
    "Current Year", "Application Number", "Student Abc Id", "Gender", "Admission Category", "Degree",
    "Branch", "Minor Subjects", "Vocational Subjects", "MDC Subjects", "PW/Ap/CE Subjects",
    "Admssion & Enrollment Fees", "Scholarship Name", "Payment Date", "Target Panel Visibility",
    "CCE Marks Obtained", "CCE Attendance Status", "Promotion Status", "Marks Obtained", "Result Status", "Exam Remarks",
    "Document Submit Status", "CCE-I", "CCE-II", "CCE-III", "CCE Total"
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

def apply_name_proper_case(df):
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
            with open(PANEL_NAME_FILE, "r", encoding="utf-8") as f: return json.load(f)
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
    return _load_live_data_cached().copy()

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
    except:
        return pd.DataFrame(columns=DEFAULT_COLUMNS)

def save_live_data(df_to_save):
    if df_to_save.empty:
        df_to_save.fillna("").astype(str).to_csv(DB_FILE, index=False)
        _load_live_data_cached.clear()
        return

    df_temp = df_to_save.copy()
    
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

if "panel_names" not in st.session_state or len(st.session_state.panel_names) < 15:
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
                    
                    max_duration = int(float(duration_val))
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
            live_db["Current Year"] = _vectorized_current_year(live_db, highest_admission_year)
            if "Year" in live_db.columns:
                live_db["Year"] = live_db["Current Year"]
                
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
body{font-family:"Source Sans Pro","Segoe UI","Noto Sans Devanagari","Nirmala UI",Arial,sans-serif;font-size:14px;color:#31333f}
#bar{display:flex;justify-content:space-between;align-items:center;min-height:28px;padding:0 2px 4px;font-size:13px;color:#555}
#clr{display:none;border:1px solid #d0d4dc;background:#fff;border-radius:6px;padding:3px 10px;font-size:12px;cursor:pointer;color:#31333f}
#clr:hover{background:#f0f2f6}
#wrap{border:1px solid #e6e9ef;border-radius:8px;overflow:auto;height:__HEIGHT__px;background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.08)}
table{border-collapse:separate;border-spacing:0;table-layout:fixed;min-width:100%}
th,td{padding:0 10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;border-bottom:1px solid #eceef3;border-right:1px solid #f1f2f6;text-align:left}
td{height:35px;line-height:20px}
td.n{text-align:right;color:#31333f}
thead th{position:sticky;background:#f7f8fb;z-index:2}
thead tr.h th{top:0;height:36px;font-weight:400;color:#6b7080;cursor:pointer;user-select:none}
thead tr.h th:hover{background:#eef0f6}
thead tr.f th{top:36px;height:40px;padding:4px 5px;background:#fff;cursor:default}
thead tr.f input{width:100%;height:30px;border:1px solid transparent;background:#f0f2f6;border-radius:6px;padding:0 8px;font-size:13px;font-family:inherit;color:#31333f;outline:none}
thead tr.f input:focus{border-color:#ff4b4b;background:#fff}
.ar{font-style:normal;font-size:10px;color:#ff4b4b}
tbody tr:hover td{background:#f7f9fc}
</style></head>
<body>
<div id="bar"><span id="cnt"></span><button id="clr" type="button">🧹 सर्च साफ़ करें</button></div>
<div id="wrap"><table id="tbl"><colgroup id="cg"></colgroup><thead id="thead"></thead><tbody id="tbody"></tbody></table></div>
<script>
(function(){
var D = __DATA__;
var H = D.headers, R = D.rows, W = D.widths;
var N = R.length, C = H.length;
var RH = 35, BUF = 10, HEAD_H = 36, FILT_H = 40;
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
  h1 += '<th data-c="' + i + '" title="' + esc(H[i]) + '"><span>' + esc(H[i]) + '</span><i class="ar"></i></th>';
  h2 += '<th><input type="text" data-c="' + i + '" placeholder="🔎 खोजें..." autocomplete="off"></th>';
}
thead.innerHTML = h1 + '</tr>' + h2 + '</tr>';

function cmp(x, y){
  var nx = Number(x), ny = Number(y);
  if (x.trim() !== '' && y.trim() !== '' && isFinite(nx) && isFinite(ny)) return nx - ny;
  return x.localeCompare(y, undefined, {numeric: true, sensitivity: 'base'});
}

function updateArrows(){
  var ths = thead.querySelectorAll('tr.h th[data-c]');
  for (var k = 0; k < ths.length; k++) {
    var c = +ths[k].getAttribute('data-c');
    ths[k].querySelector('.ar').textContent = (c === sortCol) ? (sortDir === 1 ? ' ▲' : ' ▼') : '';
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

recompute();
})();
</script></body></html>"""


def render_inline_filter_table(df, height=520):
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
        widths.append(int(min(max(w, 100), 340)))

    payload = json.dumps({"headers": headers, "rows": rows, "widths": widths}, ensure_ascii=False)
    # <script> के अंदर सुरक्षित रखने के लिए
    payload = payload.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

    html_doc = _INLINE_FILTER_TABLE_HTML.replace("__HEIGHT__", str(int(height))).replace("__DATA__", payload)
    components.html(html_doc, height=int(height) + 44, scrolling=False)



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
       Yeh poore app (P1 se P15 tak, login screen samet) par apne aap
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
    
    if show_header:
        img_base64 = get_image_base64(logo_file_path)
        
        # 🎨 यहाँ लोगो पर 'box-shadow' बॉर्डर और मंत्र को 'font-weight: bold' किया गया है
        header_html = f"""
        <div style="display: flex; align-items: center; gap: 20px; margin-bottom: 20px; font-family: 'Poppins','Inter',sans-serif; background: linear-gradient(135deg, #FFFFFF 0%, #F5F7FA 100%); border: 1px solid #DCE3EC; border-radius: 12px; padding: 16px 20px;">
            <div style="flex-shrink: 0; width: {logo_w}px; height: {logo_h}px; display: flex; align-items: center; justify-content: center; overflow: hidden; border-radius: 10px; box-shadow: 0 4px 12px rgba(15,42,74,0.18); border: 2px solid #C9973F;">
                {"<img src='" + img_base64 + "' style='width: 100%; height: 100%; object-fit: " + logo_fit + "; display: block;'>" if img_base64 else "<h1 style='margin: 0;'>🏛️</h1>"}
            </div>
            <div style="display: flex; flex-direction: column; justify-content: center;">
                <h3 style="margin: 0 !important; padding: 0 !important; color: #A97A25; font-weight: 700 !important; font-size: {mantra_font_px}px; letter-spacing: 0.5px;">{mantra}</h3>
                <h1 style="margin: 5px 0 0 0 !important; padding: 0 !important; color: #0F2A4A; font-size: {title_font_px}px; font-weight: 700; border: none !important;">{sys_title}</h1>
            </div>
        </div>
        <hr style="margin-top: 10px; margin-bottom: 25px; border: 0; border-top: 1px solid #DCE3EC;">
        """
        st.markdown(header_html, unsafe_allow_html=True)

    # 📢 कॉलेज सूचना पटल (Official Notice Board)
    # 🟢 FIX: ab har line ke andar agar koi link (http/https/www) hai to use HTML-escape karne
    # ke baad clickable <a> tag me convert kar dete hain — Notice Board par click/touch karte hi
    # user seedhe us link ke page par (naye tab me) pahunch jaayega.
    formatted_notice = "".join([f"<p>{linkify_notice_line(line.strip())}</p>" for line in st.session_state.notice_text.split('\n') if line.strip()])
    st.markdown(f"""
        <div class="notice-board">
            <div class="notice-title">📢 कॉलेज सूचना पटल (Official Notice Board)</div>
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
        st.markdown("---")
        st.markdown("### 📚 अपना Syllabus देखें (Check Your Syllabus)")
        st.caption("नीचे अपना Subject और Year/Semester चुनें — Syllabus File या Link तुरंत यहीं मिल जाएगी।")

        _p_col_subj, _p_col_year = st.columns(2)
        with _p_col_subj:
            _p_sel_subject = st.selectbox(
                "📘 अपना Subject चुनें:",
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
                    "🗓️ अपना Year/Semester चुनें:",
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

    if not st.session_state.show_login_form:
        if st.button("🔐 Click Here to Open Secure Login System", type="primary", use_container_width=True):
            st.session_state.show_login_form = True
            st.rerun()
            
    if st.session_state.show_login_form:
        st.markdown("---")
        st.subheader("🔒 Enter Secure Gateway Credentials")
        col_l1, col_l2 = st.columns(2)
        
        with col_l1:
            user_list_options = list(st.session_state.credentials.keys())
            def get_lbl(uid): return st.session_state.credentials[uid].get("label", uid)
            user_input = st.selectbox("👤 Select Your User ID / Panel Account:", options=user_list_options, format_func=get_lbl)
            
        with col_l2:
            password_input = st.text_input("🔑 Enter Secure Password:", type="password")
            
        c_btn1, c_btn2 = st.columns(2)
        with c_btn1:
            if st.button("🔓 Verify & Access System", type="primary", use_container_width=True):
                if user_input in st.session_state.credentials and st.session_state.credentials[user_input]["password"] == password_input:
                    st.session_state.user_role = st.session_state.credentials[user_input]["role"]
                    st.session_state.logged_username = user_input
                    st.session_state.show_login_form = False
                    st.success("✅ क्रेडेंशियल स्वीकृत! पैनल में प्रवेश किया जा रहा है...")
                    st.rerun()
                else:
                    st.error("❌ गलत पासवर्ड दर्ज किया गया है!")
                    
        with c_btn2:
            if st.button("❌ Close Login Windows", type="secondary", use_container_width=True):
                st.session_state.show_login_form = False
                st.rerun()

# ==========================================================
# 🧭 स्टेप 6: पोस्ट-लॉगिन वर्कस्पेस और पैनल राउटिंग इंजन
# ==========================================================
else:
    role = st.session_state.user_role
    username = st.session_state.logged_username
    
    # 🏛️ हर पैनल के ऊपर भी इमेज जैसा हॉरिजॉन्टल हेडर दिखाएं
    show_header = st.session_state.pre_login_config.get("show_header_text", True)
    mantra = st.session_state.pre_login_config.get("header_mantra", "ॐ श्री गुरवे नमः")
    sys_title = st.session_state.pre_login_config.get("system_title", "Permanent Shared Live Database System")
    logo_file_path = st.session_state.pre_login_config.get("logo_path", "logo pratap.png")
    logo_w = st.session_state.pre_login_config.get("logo_width", 110)
    logo_h = st.session_state.pre_login_config.get("logo_height", 110)
    logo_fit = st.session_state.pre_login_config.get("logo_fit_mode", "contain")
    # 🟢 FONT SIZE OPTION: panel ke andar header thoda chhota rehta hai, isliye yahan
    # Part-2 me set kiye gaye size ka ~75% le rahe hain (login page jaisa bada nahi, lekin
    # ratio bana rehta hai — jitna bada Mantra/Title font Part-2 me set karoge, utna hi
    # yahan bhi proportionally bada/chhota dikhega).
    mantra_font_px = max(10, int(round(int(st.session_state.pre_login_config.get("header_mantra_font_size", 24)) * 0.75)))
    title_font_px = max(10, int(round(int(st.session_state.pre_login_config.get("header_title_font_size", 32)) * 0.75)))
    
    if show_header:
        img_base64 = get_image_base64(logo_file_path)
        
        # 🎨 पैनल के अंदर प्रीमियम शैडो बॉर्डर और बोल्ड लुक
        panel_header_html = f"""
        <div class="print-hide" style="display: flex; align-items: center; gap: 15px; margin-bottom: 15px; font-family: 'Poppins','Inter',sans-serif; background: linear-gradient(135deg, #FFFFFF 0%, #F5F7FA 100%); border: 1px solid #DCE3EC; border-radius: 10px; padding: 12px 16px;">
            <div style="flex-shrink: 0; width: {logo_w}px; height: {logo_h}px; display: flex; align-items: center; justify-content: center; overflow: hidden; border-radius: 8px; box-shadow: 0 3px 8px rgba(15,42,74,0.15); border: 2px solid #C9973F;">
                {"<img src='" + img_base64 + "' style='width: 100%; height: 100%; object-fit: " + logo_fit + "; display: block;'>" if img_base64 else "<h2 style='margin: 0;'>🏛️</h2>"}
            </div>
            <div style="display: flex; flex-direction: column; justify-content: center;">
                <h4 style="margin: 0 !important; padding: 0 !important; color: #A97A25; font-weight: 700 !important; font-size: {mantra_font_px}px;">{mantra}</h4>
                <h2 style="margin: 3px 0 0 0 !important; padding: 0 !important; color: #0F2A4A; font-size: {title_font_px}px; font-weight: 700; border: none !important;">{sys_title}</h2>
            </div>
        </div>
        <div class="print-hide"><hr style="margin-top: 5px; margin-bottom: 15px; border: 0; border-top: 1px solid #DCE3EC;"></div>
        """
        st.markdown(panel_header_html, unsafe_allow_html=True)

    # 🚪 सक्रिय सत्र और लॉगआउट ब्लॉक
    st.markdown('<div class="print-hide">', unsafe_allow_html=True)
    col_top1, col_top2 = st.columns(2)
    with col_top1:
        st.success(f"🔑 सक्रिय सत्र: {username.upper()} | भूमिका अधिकार: {role.upper()}")
    with col_top2:
        if st.button("🔒 Secure Logout / Exit System", type="primary", use_container_width=True):
            st.session_state.user_role = None
            st.session_state.logged_username = None
            st.session_state.cce_foil_generated = False
            st.rerun()
    st.markdown('</div>', unsafe_allow_html=True)
    st.markdown("---")

    allowed_panels = []
    if role == "full_admin":
        allowed_panels = list(DEFAULT_PANELS.keys()) 
    elif role == "p2_role": allowed_panels = ["P2"]
    elif role == "p7_role": allowed_panels = ["P7"]

    active_tabs_names = [f"{p} : {get_panel_title(p)}" for p in allowed_panels if not st.session_state.get(f"hide_panel_{p}", False) or role == "full_admin"]
    
    if not active_tabs_names:
        st.warning("⚠️ वर्तमान में आपकी भूमिका के लिए कोई भी पैनल एक्टिव नहीं किया गया है।")
    else:
        st.sidebar.markdown(
            f"""
            <div style="display:flex; align-items:center; gap:10px; padding:2px 2px 14px 2px; margin-bottom:10px; border-bottom:1px solid rgba(255,255,255,0.15);">
                <div style="width:38px; height:38px; border-radius:9px; background:linear-gradient(135deg,#C9973F,#A97A25); display:flex; align-items:center; justify-content:center; font-size:19px; box-shadow:0 2px 6px rgba(0,0,0,0.3); flex-shrink:0;">🏛️</div>
                <div style="line-height:1.25;">
                    <div style="font-size:13px; color:#E9C989; font-weight:700;">{username.upper()}</div>
                    <div style="font-size:11px; color:rgba(242,245,250,0.65);">{role.upper()} · {len(active_tabs_names)} Module{'s' if len(active_tabs_names) != 1 else ''} Active</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )
        # 🗂️ P2 ke sub-panels (S2.1 / S2.2) — ab ek hi navigation list me, P2 ke THEEK niche
        _P2_SUBS = ["↳ S2.1 : Document Submit Status", "↳ S2.2 : Admission & Payment Tracker"]
        # 🗂️ P7 ke 8 sub-panels (S7.1 se S7.8) — har ek ek Foil Format (F1 se F7) hai, P7 ke THEEK niche
        _P7_SUB_FORMATS = {
            "↳ S7.1 : F1 - University Blank Foil": "University Official Blank Foil Sheets (Side-by-Side)",
            "↳ S7.2 : F2 - University Entry Foil": "University Entry Foil (Side-by-Side + Marks Entry)",
            "↳ S7.3 : F2 - CCE Mark Entry": "CCE Mark Entry (Detailed Marks View)",
            "↳ S7.4 : F3 - CCE List (Multi Paper)": "CCE List (Internal Evaluation - Multi Paper)",
            "↳ S7.5 : F4 - CCE List (Signature)": "CCE List - Signature Format (CCE-1 to CCE-4 + Total)",
            "↳ S7.6 : F5 - CCE Foil (Code No.)": "CCE Foil - Code No. Format (CCE-I, II, III + Total + In Words)",
            "↳ S7.7 : F6 - CCE List (P-1 to P-6)": "CCE List - Paper-wise (P-1 to P-6)",
            "↳ S7.8 : F7 - CCE List (CCE-1/2/3 Detail)": "CCE List - Paper-wise Detail (CCE-1/2/3 + Total)",
        }
        _P7_SUBS = list(_P7_SUB_FORMATS.keys())
        # Sub-panels tabhi dikhenge jab unka parent panel (ya uska koi sub-panel) chuna ho
        _cur_nav = st.session_state.get("main_nav_choice") or (active_tabs_names[0] if active_tabs_names else "")
        _cur_pid = "P2" if _cur_nav in _P2_SUBS else ("P7" if _cur_nav in _P7_SUBS else str(_cur_nav).split(" : ")[0])
        _nav_options = []
        for _t in active_tabs_names:
            _nav_options.append(_t)
            _tid = _t.split(" : ")[0]
            if _tid == "P2" and _cur_pid == "P2":
                _nav_options.extend(_P2_SUBS)
            elif _tid == "P7" and _cur_pid == "P7":
                _nav_options.extend(_P7_SUBS)

        st.sidebar.markdown(
            "<style>"
            "section[data-testid='stSidebar'] .st-key-main_nav_choice label p{font-size:0.95rem !important;}"
            "</style>",
            unsafe_allow_html=True,
        )
        selected_tab_ui = st.sidebar.radio("🧭 Navigate Active Modules:", options=_nav_options, key="main_nav_choice")

        if selected_tab_ui in _P2_SUBS:
            # S2.1 / S2.2 chuna -> panel P2 hi hai, sub-panel yaad rakho
            current_panel_id = "P2"
            st.session_state["p2_sub_panel_choice"] = selected_tab_ui
        elif selected_tab_ui in _P7_SUBS:
            # S7.1..S7.7 chuna -> panel P7 hi hai, sub-panel (Foil Format) yaad rakho
            current_panel_id = "P7"
            st.session_state["p7_sub_panel_choice"] = selected_tab_ui
        else:
            current_panel_id = selected_tab_ui.split(" : ")[0]
            if current_panel_id == "P7":
                st.session_state["p7_sub_panel_choice"] = None   # sirf P7 -> Data Entry Desk

        # ----------------------------------------------------------------------
        # P2: PANEL ADMISSION MODULE (Displays Only Content Explicitly Approved for P2)
        # ----------------------------------------------------------------------
        if current_panel_id == "P2":
            st.header(f"🎓 {get_panel_title('P2')} (Admission Control & Payment Tracker)")
            
            # 🔍 Isolated Firewall Query Filter Rule
            p2_authorized_db = live_db[live_db["Target Panel Visibility"] == "P2"].copy()

            # 🆕 2.1 "Save" ke baad (rerun ke baad) result message dikhao
            _p21_move_msg = st.session_state.pop("p21_move_msg", None)
            if _p21_move_msg:
                st.success(_p21_move_msg)
            
            if p2_authorized_db.empty: 
                st.warning("⚠️ डेटाबेस वर्तमान में खाली है या इस पैनल के लिए कोई अधिकृत स्वीकृत (Approved) डेटा उपलब्ध नहीं है।")
            else:
                # ==============================================================
                # 🗂️ P2 ke andar 2 sub-panel: 2.1 (Document Submit Status) aur 2.2 (purana poora P2)
                # ==============================================================
                # ⚡ st.tabs me dono tab ka code har baar chalta hai (2.2 ka bhi, jo bhaari hai) — isliye radio: sirf chuna hua sub-panel chalta hai
                # 🧭 Sub-panel ab sidebar me (P2 ke niche) chuna jaata hai
                _p2_sub = st.session_state.get("p2_sub_panel_choice", _P2_SUBS[0])
                if _p2_sub not in _P2_SUBS:
                    _p2_sub = _P2_SUBS[0]

                # ==============================================================
                # 📄 2.1 — P2 ki list + "Document Submit Status" column + har row ke left me Submit / Not Submit Document button
                # ==============================================================
                if _p2_sub == _P2_SUBS[0]:
                    st.subheader("📄 2.1 Document Submit Status")
                    st.caption("हर छात्र के बाईं ओर ✅ Submit / ❌ Not Submit Document बटन दबाएँ — स्थिति सीधे मुख्य डेटाबेस में सेव हो जाएगी।")

                    _P21_COL = "Document Submit Status"
                    # 🔄 Save ke baad row-buttons ke keys badal jate hain, taaki purane click/focus ki halat kisi dusre student ke button par na chipke
                    _p21_kv = int(st.session_state.get("p21_key_ver", 0))

                    def _p21_set_status(row_idx, new_status):
                        """Ek student ki Document Submit Status ko database me turant save karta hai."""
                        _fresh_db = load_live_data()
                        if _P21_COL not in _fresh_db.columns:
                            _fresh_db[_P21_COL] = ""
                        if row_idx in _fresh_db.index:
                            _fresh_db.at[row_idx, _P21_COL] = new_status
                            save_live_data(_fresh_db)

                    p21_db = p2_authorized_db.copy()      # index = live_db ka asli index (isi se save hoga)
                    if _P21_COL not in p21_db.columns:
                        p21_db[_P21_COL] = ""
                    for _c in ["Admission Year", "Subject", "Student Name", "Father Name", "Admission Application Number", _P21_COL]:
                        if _c not in p21_db.columns:
                            p21_db[_c] = ""
                        p21_db[_c] = p21_db[_c].fillna("").astype(str).str.strip()

                    # 🆕 Jo students 2.1 me Save ho chuke wo sirf 2.1 ki list se hatenge (database, 2.2 aur P15 me jaise the waise rahenge).
                    #    Koi naya column nahi — Save ki gayi list ek chhoti JSON file me rehti hai.
                    _P21_SAVED_FILE = "p21_saved_students.json"

                    def _p21_key(_name, _father, _app):
                        return f"{str(_app).strip()}|{str(_name).strip()}|{str(_father).strip()}".lower()

                    def _p21_load_saved():
                        """{student-key: saved status} — purani list wali file ho to sabko 'Submit' maana jayega."""
                        try:
                            with open(_P21_SAVED_FILE, "r", encoding="utf-8") as _f:
                                _d = json.load(_f)
                            if isinstance(_d, list):
                                return {str(_k): "Submit" for _k in _d}
                            return {str(_k): str(_v) for _k, _v in dict(_d).items()}
                        except Exception:
                            return {}

                    def _p21_write_saved(_d):
                        with open(_P21_SAVED_FILE, "w", encoding="utf-8") as _f:
                            json.dump(_d, _f, ensure_ascii=False, indent=2)

                    # Status ko pehle saaf karo (sirf "Submit" / "Not Submit Document", warna khaali)
                    p21_db[_P21_COL] = p21_db[_P21_COL].apply(lambda v: v if v in ("Submit", "Not Submit Document") else "")

                    _p21_saved = _p21_load_saved()
                    if _p21_saved and not p21_db.empty:
                        _keys_now = p21_db.apply(lambda _r: _p21_key(_r["Student Name"], _r["Father Name"],
                                                                    _r["Admission Application Number"]), axis=1)
                        _saved_status = _keys_now.map(_p21_saved)                      # NaN = Save nahi hua
                        # 🙈 Sirf "Submit" wali rows hide hongi — "Not Submit Document" wali row Save ke baad bhi list me rahegi
                        _hide_mask = _saved_status.notna() & (_saved_status == p21_db[_P21_COL]) & (p21_db[_P21_COL] == "Submit")
                        # 🔁 Save ke baad jis student ka status badal gaya / hat gaya (P15 me), uski purani Save-entry hata do —
                        #    wo 2.1 me wapas dikhega aur dobara Save dabane par hi hatega
                        _stale = set(_keys_now[_saved_status.notna() & ~_hide_mask])
                        if _stale:
                            _p21_saved = {_k: _v for _k, _v in _p21_saved.items() if _k not in _stale}
                            try:
                                _p21_write_saved(_p21_saved)
                            except Exception:
                                pass
                        p21_db = p21_db[~_hide_mask]

                    p21_view = p21_db.copy()

                    # ---- 🔎 P15 jaisa inline column-search: header ke theek neeche har column ka search box
                    #      (widget values session_state me pehle se hoti hain, isliye filter list/count/pagination se PEHLE lag jata hai)
                    _cf_defs = [("p21_cf_name", "Student Name"), ("p21_cf_father", "Father Name"),
                                ("p21_cf_app", "Admission Application Number"), ("p21_cf_subj", "Subject"),
                                ("p21_cf_status", _P21_COL)]

                    def _p21_clear_cf():
                        for _k, _ in _cf_defs:
                            st.session_state[_k] = ""

                    _cf_active = False
                    for _k, _col in _cf_defs:
                        _q = str(st.session_state.get(_k, "") or "").strip().lower()
                        if _q:
                            _cf_active = True
                            p21_view = p21_view[p21_view[_col].str.lower().str.contains(_q, regex=False)]

                    _n_sub = int((p21_view[_P21_COL] == "Submit").sum())
                    _n_not = int((p21_view[_P21_COL] == "Not Submit Document").sum())
                    _n_unm = int((p21_view[_P21_COL] == "").sum())
                    st.write(f"कुल छात्र: **{len(p21_view)}**  |  ✅ Submit: **{_n_sub}**  |  ❎ Not Submit Document: **{_n_not}**  |  ⏳ Not Marked: **{_n_unm}**")
                    if _cf_active:
                        st.button("🧹 सर्च साफ़ करें", key="p21_cf_clear", on_click=_p21_clear_cf)

                    # ---- 💾 Save: jin students ka "Document Submit Status" 'Submit' hai unki poori row 2.1 ki list se hat jayegi.
                    #      "Not Submit Document" aur khaali (Not Marked) wale students list me rahenge.
                    _n_ready_p21 = int((p21_db[_P21_COL] == "Submit").sum())
                    # 🙈 Button tabhi dikhega jab kam se kam ek student ka status aaya ho; Save ke baad wo rows hat jati hain, isliye button bhi hide ho jata hai
                    if _n_ready_p21 > 0 and st.button(f"💾 Save ({_n_ready_p21} rows 2.1 se hategi)",
                                 key="p21_save_hide_submit_btn", type="primary",
                                 help="Jinka Document Submit Status 'Submit' hai, unki poori row 2.1 se hata deta hai. 'Not Submit Document' wali rows list me rahengi (2.2 aur P15 me sab pehle jaisa rahega)."):
                        _marked_rows = p21_db[p21_db[_P21_COL] == "Submit"]
                        _p21_new = {_p21_key(_r["Student Name"], _r["Father Name"], _r["Admission Application Number"]): _r[_P21_COL]
                                    for _, _r in _marked_rows.iterrows()}
                        _p21_write_saved({**_p21_load_saved(), **_p21_new})
                        st.session_state["p21_key_ver"] = _p21_kv + 1
                        st.session_state["p21_move_msg"] = f"✅ {len(_p21_new)} Submit students save ho gaye aur unki row 2.1 ki list se hata di gayi। ❎ Not Submit Document wali rows list me hi rahengi।"
                        st.rerun()

                    # 🔀 List Order Selector — 2.2 jaisa hi Sort Order system ab 2.1 me bhi
                    #    (sirf list ka dikhne wala order badalta hai; har row ka asli index wahi rehta hai,
                    #     isliye ✅ / ❎ aur Save usi student par lagte hain jo screen par dikh raha hai)
                    p21_sort_order_choice = st.selectbox(
                        "🔀 लिस्ट किस क्रम में करें (Sort Order):",
                        options=[
                            "डिफ़ॉल्ट क्रम (जैसा डेटा है)",
                            "Student Name (अल्फाबेटिक A-Z क्रम में)",
                            "Subject → Student Name (पहले Subject, फिर नाम अनुसार A-Z)"
                        ],
                        key="p21_sort_order_choice"
                    )
                    if not p21_view.empty:
                        if p21_sort_order_choice.startswith("Subject"):
                            # 🔤 पहले Subject के अल्फाबेटिक क्रम में, फिर उसी Subject के अंदर Student Name A-Z
                            p21_view = p21_view.assign(
                                _sk1=p21_view["Subject"].astype(str).str.strip().str.upper(),
                                _sk2=p21_view["Student Name"].astype(str).str.strip().str.upper()
                            ).sort_values(by=["_sk1", "_sk2"], ascending=[True, True], kind="mergesort"
                            ).drop(columns=["_sk1", "_sk2"])
                        elif p21_sort_order_choice.startswith("Student Name"):
                            # 🔤 Alphabetical (A-Z) क्रम — Student Name के आधार पर
                            p21_view = p21_view.assign(
                                _sk=p21_view["Student Name"].astype(str).str.strip().str.upper()
                            ).sort_values(by=["_sk"], ascending=[True], kind="mergesort"
                            ).drop(columns=["_sk"])
                        # "डिफ़ॉल्ट क्रम" चुनने पर कोई sort नहीं — डेटा जैसा है वैसा ही क्रम रहेगा

                    # ---- pagination (buttons zyada hone se page heavy na ho)
                    _start = 0
                    p21_page_df = p21_view.iloc[0:0]
                    if not p21_view.empty:
                        pg1, pg2 = st.columns(2)
                        with pg1:
                            p21_page_size = st.selectbox("एक पेज पर कितनी rows:", [5, 10, 25, 50, 100], key="p21_page_size")
                        _total_pages = max(1, (len(p21_view) + p21_page_size - 1) // p21_page_size)
                        # filter lagne par pages kam ho jaayein to page number automatically 1 par
                        if int(st.session_state.get("p21_page_no", 1)) > _total_pages:
                            st.session_state["p21_page_no"] = 1
                        with pg2:
                            p21_page_no = st.number_input(f"पेज नंबर (1 – {_total_pages}):", min_value=1, max_value=_total_pages,
                                                          value=1, step=1, key="p21_page_no")
                        _start = (int(p21_page_no) - 1) * p21_page_size
                        p21_page_df = p21_view.iloc[_start:_start + p21_page_size]

                    # ---- header row
                    _W = [0.7, 0.7, 0.6, 2.3, 2.1, 1.9, 2.3, 1.8]
                    st.markdown(
                        "<style>"
                        "[class*='st-key-p21_btn_'] button{min-height:1.9rem !important;height:1.9rem !important;"
                        "padding:0 .55rem !important;font-size:.95rem !important;line-height:1 !important;"
                        "border-radius:6px !important;width:auto !important;}"
                        "[class*='st-key-p21_btn_'] button p{font-size:.95rem !important;margin:0 !important;}"
                        "[class*='st-key-p21_btn_'] button[kind='secondary']:focus:not(:hover):not(:active){"
                        "border-color:rgba(49,51,63,.2) !important;color:inherit !important;box-shadow:none !important;outline:none !important;}"
                        "</style>",
                        unsafe_allow_html=True)
                    st.caption("✅ = Submit   |   ❎ = Not Submit Document")
                    _h = st.columns(_W)
                    for _hc, _lbl in zip(_h, ["✅", "❎", "S. No.", "Student Name", "Father Name",
                                              "Application No.", "Subject", _P21_COL]):
                        _hc.markdown(f"**{_lbl}**")

                    # ---- search-box row (header aur pehli data-row ke beech) — hamesha dikhti hai, taaki khaali result me bhi saaf kar sakein
                    _fr = st.columns(_W)
                    for _ci, (_k, _col) in zip([3, 4, 5, 6, 7], _cf_defs):
                        _fr[_ci].text_input(_col, key=_k, placeholder="🔎 खोजें...", label_visibility="collapsed")
                    st.markdown("---")

                    if p21_view.empty:
                        st.info("इन फ़िल्टर्स के अनुसार कोई छात्र नहीं मिला।")
                    else:
                        _pretty = {"Submit": "✅ Submit", "Not Submit Document": "❎ Not Submit Document", "": "—"}
                        for _n, (_ridx, _r) in enumerate(p21_page_df.iterrows(), start=_start + 1):
                            _ridx = int(_ridx)
                            _cur = _r[_P21_COL]
                            _c = st.columns(_W)
                            _c[0].button("✅", key=f"p21_btn_sub_{_ridx}_v{_p21_kv}", help="Submit",
                                         type="secondary",   # 🔕 laal (selected) look hata diya — abhi ka status sabse right wale column me likha dikhta hai,
                                         on_click=_p21_set_status, args=(_ridx, "Submit"))
                            _c[1].button("❎", key=f"p21_btn_not_{_ridx}_v{_p21_kv}", help="Not Submit Document",
                                         type="secondary",
                                         on_click=_p21_set_status, args=(_ridx, "Not Submit Document"))
                            _c[2].write(_n)
                            _c[3].write(_r["Student Name"])
                            _c[4].write(_r["Father Name"])
                            _c[5].write(_r["Admission Application Number"])
                            _c[6].write(_r["Subject"])
                            _c[7].write(_pretty[_cur])

                # ==============================================================
                # 🎓 2.2 — P2 me jo kuch pehle se tha, wo sab bilkul waisa hi (sirf ek level andar)
                # ==============================================================
                if _p2_sub == _P2_SUBS[1]:
                    # 🟢 Fix: "Student Abc Id" ko galti se "Student Abc ld" (typo) mein rename kar diya jaata tha,
                    # jisse yeh column aage 'Student Abc Id' naam se dhoondhne par nahi milta tha aur khaali dikhta tha.
                    column_mapping_fixes = {
                        "Unique Id": "Unique ID",
                        "Date Of Birth": "Date of Birth", "Duretion": "Duration", 
                        "Email Id": "Email ID", "Year": "Current Year",
                        "Application Number": "Admission Application Number"
                    }
                    p2_authorized_db = p2_authorized_db.rename(columns=column_mapping_fixes)
                    p2_authorized_db = p2_authorized_db.loc[:, ~p2_authorized_db.columns.duplicated()].copy()

                    # सभी कॉलम के डेटा को साफ़ और स्ट्रिंग (String) में बदलें
                    for c in p2_authorized_db.columns:
                        p2_authorized_db[c] = p2_authorized_db[c].astype(str).str.strip()

                    # ==================================================================
                    # 🎛️ Advanced Matrix Filters System
                    # ==================================================================
                    st.markdown('<div class="print-hide">', unsafe_allow_html=True)
                    st.subheader("🔍 Advanced Matrix Filters System")
                
                    col_p2_1, col_p2_2, col_p2_3, col_p2_4, col_p2_5 = st.columns(5)
                
                    with col_p2_1:
                        year_list = ["All Years"] + sorted([y for y in p2_authorized_db["Admission Year"].unique() if y and y.lower() != "nan"])
                        p2_filter_year = st.selectbox("1. Select Admission Year:", options=year_list, key="p2_scroll_filter_year_v18")
                
                    temp_db_after_year = p2_authorized_db.copy()
                    if p2_filter_year != "All Years":
                        temp_db_after_year = temp_db_after_year[temp_db_after_year["Admission Year"] == p2_filter_year]

                    # 🆕 बॉक्स 2: Under Graduate / Post Graduate फ़िल्टर — "Eligibility Name" कॉलम के टेक्स्ट से पहचानता है
                    with col_p2_2:
                        if "Eligibility Name" in temp_db_after_year.columns:
                            ugpg_seen = sorted({classify_ug_pg(d) for d in temp_db_after_year["Eligibility Name"].unique()} - {""})
                        else:
                            ugpg_seen = []
                        ugpg_list = ["All"] + ugpg_seen
                        p2_filter_ugpg = st.selectbox("2. Select Under Graduate/Post Graduate:", options=ugpg_list, key="p2_scroll_filter_ugpg_v18")

                    temp_db_for_sub = temp_db_after_year.copy()
                    if p2_filter_ugpg != "All" and "Eligibility Name" in temp_db_for_sub.columns:
                        temp_db_for_sub = temp_db_for_sub[temp_db_for_sub["Eligibility Name"].apply(classify_ug_pg) == p2_filter_ugpg]

                    with col_p2_3:
                        subject_list = ["All Subjects"] + sorted([s for s in temp_db_for_sub["Subject"].unique() if s and s.lower() != "nan"])
                        p2_filter_subject = st.selectbox("3. Select Subject:", options=subject_list, key="p2_scroll_filter_subject_v18")
                
                    with col_p2_4:
                        # 🟢 Fix: "Subject" ko yahan se hata diya gaya hai kyunki uska apna dedicated
                        # dropdown (3. Select Subject) upar hi maujood hai — dono jagah Subject rakhne se
                        # confusing double-filtering hoti thi. Ab "Subject" ki jagah is dropdown mein
                        # nahi dikhega (jab bhi "All Subjects" ho ya na ho, "Column Filter Target" hamesha
                        # baaki dusre columns hi dikhayega).
                        ignore_cols = ["Target Panel Visibility", "Uploaded File Name", "Uploaded File Type", "Subject"]
                        available_cols = [c for c in p2_authorized_db.columns if c not in ignore_cols]
                        p2_selected_col = st.selectbox("4. Select Column Filter Target:", options=available_cols, key="p2_scroll_filter_column_name_v18")
                
                    dependent_db = p2_authorized_db.copy()
                    if p2_filter_year != "All Years":
                        dependent_db = dependent_db[dependent_db["Admission Year"] == p2_filter_year]
                    if p2_filter_ugpg != "All" and "Eligibility Name" in dependent_db.columns:
                        dependent_db = dependent_db[dependent_db["Eligibility Name"].apply(classify_ug_pg) == p2_filter_ugpg]
                    if p2_filter_subject != "All Subjects":
                        dependent_db = dependent_db[dependent_db["Subject"] == p2_filter_subject]

                    with col_p2_5:
                        raw_vals = dependent_db[p2_selected_col].unique()
                        val_list = ["All Values"] + sorted([v for v in raw_vals if v and v.lower() != "nan"])
                        p2_selected_val = st.selectbox(f"5. Filter Value for '{p2_selected_col}':", options=val_list, key="p2_scroll_filter_value_data_v18")
                
                    # Payment Date Range Filter
                    st.markdown("---")
                    if "p2_show_date_filter_section" not in st.session_state:
                        st.session_state.p2_show_date_filter_section = True
                    hdr_dt_1, hdr_dt_2 = st.columns([6, 1])
                    with hdr_dt_1:
                        st.subheader("📆 Filter Records By Payment Date Range")
                    with hdr_dt_2:
                        st.write("")
                        if st.button("🙈 Hide" if st.session_state.p2_show_date_filter_section else "👁️ Unhide",
                                     key="p2_toggle_date_filter_section", use_container_width=True):
                            st.session_state.p2_show_date_filter_section = not st.session_state.p2_show_date_filter_section

                    start_date = pd.to_datetime("2024-01-01")
                    end_date = pd.to_datetime("2026-12-31")

                    if st.session_state.p2_show_date_filter_section:
                        use_date_filter = st.checkbox("Enable Payment Date Range Filter (तारीख सीमा फ़िल्टर सक्रिय करें)", value=False, key="p2_enable_date_filter_secure_v18")

                        if use_date_filter:
                            col_dt1, col_dt2 = st.columns(2)
                            with col_dt1:
                                start_date = st.date_input("कब से (From Date):", value=pd.to_datetime("2024-01-01"), key="p2_start_date_secure_v18")
                            with col_dt2:
                                end_date = st.date_input("कब तक (To Date):", value=pd.to_datetime("2026-12-31"), key="p2_end_date_secure_v18")
                    else:
                        st.caption("🙈 यह सेक्शन फ़िलहाल छुपा हुआ है। (Unhide करने पर पिछली सेटिंग बनी रहेगी)")

                    use_date_filter = st.session_state.get("p2_enable_date_filter_secure_v18", False)
                    start_date = st.session_state.get("p2_start_date_secure_v18", pd.to_datetime("2024-01-01"))
                    end_date = st.session_state.get("p2_end_date_secure_v18", pd.to_datetime("2026-12-31"))
                
                    st.markdown('</div>', unsafe_allow_html=True)

                    # ==================================================================
                    # ⚡ Filters Execution Engine
                    # ==================================================================
                    admission_display_db = p2_authorized_db.copy()
                
                    if p2_filter_year != "All Years":
                        admission_display_db = admission_display_db[admission_display_db["Admission Year"] == p2_filter_year]
                
                    if p2_filter_ugpg != "All" and "Eligibility Name" in admission_display_db.columns:
                        admission_display_db = admission_display_db[admission_display_db["Eligibility Name"].apply(classify_ug_pg) == p2_filter_ugpg]
                
                    if p2_filter_subject != "All Subjects":
                        admission_display_db = admission_display_db[admission_display_db["Subject"] == p2_filter_subject]
                
                    if p2_selected_val != "All Values":
                        admission_display_db = admission_display_db[admission_display_db[p2_selected_col] == p2_selected_val]

                    if use_date_filter:
                        try:
                            admission_display_db["_parsed_date"] = pd.to_datetime(admission_display_db["Payment Date"], dayfirst=True, errors="coerce")
                            admission_display_db = admission_display_db[
                                (admission_display_db["_parsed_date"] >= pd.to_datetime(start_date)) & 
                                (admission_display_db["_parsed_date"] <= pd.to_datetime(end_date))
                            ]
                            admission_display_db = admission_display_db.drop(columns=["_parsed_date"], errors="ignore")
                        except Exception as date_err:
                            st.error(f"तिथि फ़ॉर्मेट मिलान में तकनीकी त्रुटि: {date_err}")

                    # ==================================================================
                    # ✍️ Print Header Text Boxes Customizer
                    # ==================================================================
                    st.markdown("---")
                    if "p2_show_header_customizer_section" not in st.session_state:
                        st.session_state.p2_show_header_customizer_section = True
                    hdr_pc_1, hdr_pc_2 = st.columns([6, 1])
                    with hdr_pc_1:
                        st.subheader("✍️ प्रिंट हेडर कस्टमाइज़र (Print Header Text Customizer)")
                    with hdr_pc_2:
                        st.write("")
                        if st.button("🙈 Hide" if st.session_state.p2_show_header_customizer_section else "👁️ Unhide",
                                     key="p2_toggle_header_customizer_section", use_container_width=True):
                            st.session_state.p2_show_header_customizer_section = not st.session_state.p2_show_header_customizer_section

                    # 🔄 Header 3 & Header 4 ऑटो-सिंक इंजन — जब भी ऊपर "Advanced Matrix Filters System" में
                    # Year/Subject (बॉक्स 3 के लिए) या Column Filter Target/Filter Value (बॉक्स 4 के लिए) बदलें,
                    # ये टेक्स्ट बॉक्स अपने आप नई चुनी हुई वैल्यू के हिसाब से रीफ़्रेश हो जाएंगे।
                    # (पहले सिर्फ पहली बार वाली default value सेट होती थी, बाद में year/subject बदलने पर भी
                    # बॉक्स पुरानी वैल्यू पर ही अटका रहता था — यही bug अब ठीक कर दिया गया है)
                    default_header_3 = f"Session: {p2_filter_year} | Subject: {p2_filter_subject}"
                    default_header_4 = f"{p2_selected_col}: {p2_selected_val}" if p2_selected_val != "All Values" else ""
                    default_header_ugpg = p2_filter_ugpg if p2_filter_ugpg != "All" else ""

                    _h3_track_key = "_p2_h3_last_filters"
                    if st.session_state.get(_h3_track_key) != (p2_filter_year, p2_filter_subject):
                        st.session_state["p2_custom_head_line_3_final_fixed"] = default_header_3
                        st.session_state[_h3_track_key] = (p2_filter_year, p2_filter_subject)

                    _h4_track_key = "_p2_h4_last_filters"
                    if st.session_state.get(_h4_track_key) != (p2_selected_col, p2_selected_val):
                        st.session_state["p2_custom_head_line_4_final_fixed"] = default_header_4
                        st.session_state[_h4_track_key] = (p2_selected_col, p2_selected_val)

                    # 🆕 हेडर लाइन 2 (Under Graduate/Post Graduate) — मैट्रिक्स फ़िल्टर बॉक्स 2 से अपने आप सिंक होगी।
                    # जब "All" चुना हो तो यह खाली रहेगी और प्रिंट में पूरी तरह गायब हो जाएगी (नीचे वाली लाइन ऊपर खिसक आएगी)।
                    _h_ugpg_track_key = "_p2_h_ugpg_last_filter"
                    if st.session_state.get(_h_ugpg_track_key) != p2_filter_ugpg:
                        st.session_state["p2_custom_head_line_ugpg_final_fixed"] = default_header_ugpg
                        st.session_state[_h_ugpg_track_key] = p2_filter_ugpg

                    if st.session_state.p2_show_header_customizer_section:
                        st.caption("नीचे दिए गए बॉक्स में आप जो भी लिखेंगे, वह प्रिंट रिपोर्ट के पहले पेज पर सबसे ऊपर दिखाई देगा। "
                                    "बॉक्स 2, 4 और 5 अपने आप ऊपर चुने गए Under Graduate/Post Graduate, Year/Subject और Column Filter Target/Filter Value के हिसाब से अपडेट होते हैं "
                                    "(बॉक्स 2 सिर्फ तभी दिखेगा जब 'Select Under Graduate/Post Graduate' में 'All' के अलावा कोई खास वैल्यू चुनी गई हो, और बॉक्स 5 सिर्फ तभी जब 'Filter Value for...' में 'All Values' के अलावा कोई खास वैल्यू चुनी गई हो — जरूरत न हो तो ये खाली/print में गायब रहेंगे, और उनकी जगह खाली रो नहीं बनेगी, बाकी लाइनें अपने आप ऊपर खिसक आएँगी)।")

                        col_tb1, col_tb2, col_tb3, col_tb4, col_tb5 = st.columns(5)
                        with col_tb1:
                            custom_header_1 = st.text_input("1. हेडर लाइन 1 (उदा. कॉलेज का नाम):", value="GOVT. KAMLARAJA GIRLS POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)", key="p2_custom_head_line_1_final_fixed")
                        with col_tb2:
                            custom_header_ugpg = st.text_input("2. Select Under Graduate/Post Graduate:", value=default_header_ugpg, key="p2_custom_head_line_ugpg_final_fixed")
                        with col_tb3:
                            custom_header_2 = st.text_input("3. हेडर लाइन 2 (उदा. रिपोर्ट का प्रकार):", value="ADMISSION LIST", key="p2_custom_head_line_2_final_fixed")
                        with col_tb4:
                            custom_header_3 = st.text_input("4. हेडर लाइन 3 (उदा. आदेश संख्या या कोई विशेष नोट):", value=default_header_3, key="p2_custom_head_line_3_final_fixed")
                        with col_tb5:
                            custom_header_4 = st.text_input(f"5. Select Column Filter Target: (Filter Value for '{p2_selected_col}'):", value=default_header_4, key="p2_custom_head_line_4_final_fixed")

                        render_print_header_style_controls()
                    else:
                        st.caption("🙈 यह सेक्शन फ़िलहाल छुपा हुआ है। (Unhide करने पर पिछली सेटिंग बनी रहेगी)")

                    custom_header_1 = st.session_state.get("p2_custom_head_line_1_final_fixed", "GOVT. K.R.G. POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)")
                    custom_header_ugpg = st.session_state.get("p2_custom_head_line_ugpg_final_fixed", default_header_ugpg)
                    custom_header_2 = st.session_state.get("p2_custom_head_line_2_final_fixed", "ADMISSION CONTROL & FEES PAYMENT REPORT SHEET")
                    custom_header_3 = st.session_state.get("p2_custom_head_line_3_final_fixed", default_header_3)
                    custom_header_4 = st.session_state.get("p2_custom_head_line_4_final_fixed", default_header_4)
                    header_style_css = build_print_header_css()  # 🎨 Font size + colour (print header)
                
                    # ==================================================================
                    # 👁️ NEW: Multi-Select Column Filter (कॉलम यहाँ से सेलेक्ट करें)
                    # ==================================================================
                    st.markdown("---")
                    if "p2_show_columns_section" not in st.session_state:
                        st.session_state.p2_show_columns_section = True
                    hdr_cs_1, hdr_cs_2 = st.columns([6, 1])
                    with hdr_cs_1:
                        st.subheader("👁️ Select Columns to Display & Print")
                    with hdr_cs_2:
                        st.write("")
                        if st.button("🙈 Hide" if st.session_state.p2_show_columns_section else "👁️ Unhide",
                                     key="p2_toggle_columns_section", use_container_width=True):
                            st.session_state.p2_show_columns_section = not st.session_state.p2_show_columns_section

                    # 🟢 फिक्स: यहाँ पहले कॉलम नाम असली डेटा कॉलम्स से मेल नहीं खाते थे
                    # (जैसे "Date Of Birth" vs असली कॉलम "Date of Birth", "Email" vs "Email ID",
                    # "Enrollment No" vs "Enrollment No.") — इसी वजह से DOB, Email और Enrollment No
                    # हमेशा खाली दिखते थे। अब नाम बिल्कुल सही स्कीमा फॉर्मेट में फिक्स किए गए हैं।
                    all_possible_p2_cols = [
                        "Application Number", "Student Abc Id", "Unique ID", "Roll No.", "Student Name", "Father Name", "Mother Name",
                        "Date of Birth", "Category", "Admission Category", "Subject", "Degree", "Branch",
                        "Minor Subjects", "Vocational Subjects", "MDC Subjects", "PW/Ap/CE Subjects",
                        "Mobile Number", "Email ID", "Address", "Enrollment No.", "Admssion & Enrollment Fees",
                        "Scholarship Name", "Payment Date", "Document Submit Status", "Remark"
                    ]
                    # 🆕 2.1 me mark hua "Document Submit Status" ab 2.2 me bhi ek column ke roop me dikhta hai.
                    # Purane session me multiselect ki saved list me ye column nahi hota, isliye ek baar automatically jod dete hain.
                    _ms_key = "p2_columns_multiselect_dropdown_v20"
                    if not st.session_state.get("_p2_docstatus_col_added"):
                        if _ms_key in st.session_state and "Document Submit Status" not in st.session_state[_ms_key]:
                            st.session_state[_ms_key] = list(st.session_state[_ms_key]) + ["Document Submit Status"]
                        st.session_state["_p2_docstatus_col_added"] = True
                    # 🆕 Unique ID aur Roll No. bhi ab fee ki tarah P2 me merge hokar aate hain —
                    # purane session ki saved column-list me ye dono nahi hote, isliye ek baar automatically jod dete hain.
                    if not st.session_state.get("_p2_uid_roll_cols_added"):
                        if _ms_key in st.session_state:
                            _cur_sel = list(st.session_state[_ms_key])
                            for _nc in ["Unique ID", "Roll No."]:
                                if _nc not in _cur_sel:
                                    _cur_sel.append(_nc)
                            st.session_state[_ms_key] = _cur_sel
                        st.session_state["_p2_uid_roll_cols_added"] = True

                    if st.session_state.p2_show_columns_section:
                        # ड्रॉपडाउन लिस्ट जो स्क्रीन और प्रिंट दोनों को कंट्रोल करेगी
                        chosen_render_cols = st.multiselect(
                            "रिपोर्ट में देखने के लिए आवश्यक कॉलम्स चुनें:",
                            options=all_possible_p2_cols,
                            default=all_possible_p2_cols, # डिफ़ॉल्ट रूप से सभी सेलेक्ट रहेंगे
                            key="p2_columns_multiselect_dropdown_v20"
                        )

                        # 🖨️ नया फ़ीचर: प्रिंट ओरिएंटेशन चुनने का विकल्प (Portrait / Landscape)
                        print_orientation = st.selectbox(
                            "🖨️ प्रिंट पेज का लेआउट चुनें (Choose Print Orientation):",
                            options=["Portrait (खड़ा पेज - कम कॉलम्स के लिए उत्तम)", "Landscape (आड़ा पेज - अधिक कॉलम्स के लिए उत्तम)"],
                            index=1, # डिफ़ॉल्ट रूप से Landscape सेट रहेगा
                            key="p2_print_orientation_selector"
                        )
                    else:
                        st.caption("🙈 यह सेक्शन फ़िलहाल छुपा हुआ है। (Unhide करने पर पिछली सेटिंग बनी रहेगी)")

                    chosen_render_cols = st.session_state.get("p2_columns_multiselect_dropdown_v20", all_possible_p2_cols)
                    print_orientation = st.session_state.get(
                        "p2_print_orientation_selector",
                        "Landscape (आड़ा पेज - अधिक कॉलम्स के लिए उत्तम)"
                    )

                    # सीएसएस के लिए वैल्यू सेट करना
                    orientation_css = "portrait" if "Portrait" in print_orientation else "landscape"

                    # सुरक्षा नियम: यदि सब डिलीट कर दें तो कम से कम नाम और नंबर जरूर दिखे
                    if not chosen_render_cols:
                        chosen_render_cols = ["Admission Application Number", "Student Name"]

                    # 🔀 List Order Selector — P10 जैसा ही Sort Order सिस्टम अब P2 में भी
                    p2_sort_order_choice = st.selectbox(
                        "🔀 लिस्ट किस क्रम में प्रिंट करें (Sort Order):",
                        options=[
                            "डिफ़ॉल्ट क्रम (जैसा डेटा है)",
                            "Student Name (अल्फाबेटिक A-Z क्रम में)",
                            "Subject → Student Name (पहले Subject, फिर नाम अनुसार A-Z)"
                        ],
                        key="p2_sort_order_choice"
                    )
                    if p2_sort_order_choice.startswith("Subject"):
                        # 🔤 पहले Subject के अल्फाबेटिक क्रम में, फिर उसी Subject के अंदर Student Name A-Z
                        admission_display_db["_sort_key_1"] = admission_display_db.get("Subject", "").astype(str).str.strip().str.upper()
                        admission_display_db["_sort_key_2"] = admission_display_db.get("Student Name", "").astype(str).str.strip().str.upper()
                        admission_display_db = admission_display_db.sort_values(
                            by=["_sort_key_1", "_sort_key_2"], ascending=[True, True]
                        ).drop(columns=["_sort_key_1", "_sort_key_2"]).reset_index(drop=True)
                    elif p2_sort_order_choice.startswith("Student Name"):
                        # 🔤 Alphabetical (A-Z) क्रम — Student Name के आधार पर
                        admission_display_db["_sort_key"] = admission_display_db.get("Student Name", "").astype(str).str.strip().str.upper()
                        admission_display_db = admission_display_db.sort_values(
                            by=["_sort_key"], ascending=[True]
                        ).drop(columns=["_sort_key"]).reset_index(drop=True)
                    # "डिफ़ॉल्ट क्रम" चुनने पर कोई sort नहीं होगा — डेटा जैसा है वैसा ही क्रम रहेगा

                    st.markdown("---")
                
                    # ==================================================================
                    # 📊 Data Grid Overview (स्क्रीन पर दिखने वाली एकमात्र मुख्य तालिका)
                    # ==================================================================
                    # 🟢 सुधार: दोनों नाम विविधताओं को सुरक्षित रूप से सिंक करें
                    if "Admission Application Number" in admission_display_db.columns:
                        admission_display_db["Application Number"] = admission_display_db["Admission Application Number"]
                    elif "Application Number" in admission_display_db.columns:
                        admission_display_db["Admission Application Number"] = admission_display_db["Application Number"]

                    for col in chosen_render_cols:
                        if col not in admission_display_db.columns:
                            if col == "Admission & Enrollment Fees" and "Admssion & Enrollment Fees" in admission_display_db.columns:
                                admission_display_db["Admission & Enrollment Fees"] = admission_display_db["Admssion & Enrollment Fees"]
                            else:
                                admission_display_db[col] = ""
                        
                    # 🧹 Unique ID / Roll No. jinki value merge se nahi aayi, wahan "nan" ki jagah khaali dikhe
                    for _uc in ["Unique ID", "Roll No."]:
                        if _uc in admission_display_db.columns:
                            admission_display_db[_uc] = admission_display_db[_uc].astype(str).str.strip().replace({"nan": "", "None": "", "NaN": ""})
                    final_p2_render = admission_display_db[chosen_render_cols].copy()
                
                    # 🟢 पुराना रीनेम कोड हटाकर इसे पूरी तरह साफ़ और सुरक्षित किया गया
                    final_p2_render = final_p2_render.loc[:, ~final_p2_render.columns.duplicated()].copy()
                
                    if not final_p2_render.empty:
                        final_p2_render.insert(0, "S. No.", range(1, len(final_p2_render) + 1))
                
                    st.write(f"ग्रिड में प्रदर्शित कुल छात्र रिकॉर्ड संख्या: **{len(final_p2_render)}**")
                
                    # ==================================================================
                    # ✏️ कॉलम नाम एडिटर — जिस भी कॉलम का नाम (हेडर) बदलना हो, यहाँ से बदलें
                    # (सिर्फ़ स्क्रीन/प्रिंट/डाउनलोड में दिखने वाला नाम बदलता है, असली डेटा कॉलम सुरक्षित रहता है)
                    # ==================================================================
                    def render_column_name_editor(df_in, section_key):
                        """
                        Har column ke liye ek chhota text box deta hai jisse uska display
                        naam (header) badla ja sake. Return: renamed dataframe.
                        Original data / underlying column names change nahi hote — sirf
                        is table (screen + print + download) me dikhne wala label badalta hai.
                        """
                        rename_map_key = f"{section_key}_rename_map"
                        if rename_map_key not in st.session_state:
                            st.session_state[rename_map_key] = {}

                        with st.expander("✏️ कॉलम नाम एडिटर (Edit Column Header Names)", expanded=False):
                            st.caption("नीचे जिस कॉलम का नाम बदलना है, उसके सामने नया नाम लिखें। खाली छोड़ने पर पुराना नाम ही रहेगा।")
                            editable_cols = [c for c in df_in.columns if c != "S. No."]
                            new_names = {}
                            n_per_row = 3
                            for i in range(0, len(editable_cols), n_per_row):
                                row_cols = st.columns(n_per_row)
                                for j, orig_col in enumerate(editable_cols[i:i + n_per_row]):
                                    with row_cols[j]:
                                        current_label = st.session_state[rename_map_key].get(orig_col, orig_col)
                                        new_val = st.text_input(
                                            f"'{orig_col}' का नया नाम:",
                                            value=current_label,
                                            key=f"{section_key}_rename_{orig_col}"
                                        )
                                        new_names[orig_col] = new_val.strip() if new_val.strip() else orig_col
                            if st.button("✅ नाम लागू करें (Apply Names)", key=f"{section_key}_apply_rename_btn"):
                                st.session_state[rename_map_key] = new_names
                                st.rerun()
                            if st.session_state[rename_map_key]:
                                if st.button("↩️ मूल नाम पर वापस जाएँ (Reset Names)", key=f"{section_key}_reset_rename_btn"):
                                    st.session_state[rename_map_key] = {}
                                    st.rerun()

                        active_map = {k: v for k, v in st.session_state[rename_map_key].items() if k in df_in.columns}
                        return df_in.rename(columns=active_map) if active_map else df_in.copy()

                    final_p2_render = render_column_name_editor(final_p2_render, "p2_grid")

                    # ==================================================================
                    # 📐 Remark कॉलम का साइज़ (Width / Height) खुद तय करें
                    # ==================================================================
                    remark_display_label = st.session_state.get("p2_grid_rename_map", {}).get("Remark", "Remark")
                    if remark_display_label in final_p2_render.columns:
                        with st.expander("📐 Remark कॉलम का साइज़ सेट करें (Set Remark Column Width/Height)", expanded=False):
                            size_c1, size_c2 = st.columns(2)
                            with size_c1:
                                remark_width_px = st.number_input(
                                    "↔️ Remark कॉलम की चौड़ाई (Width in px):",
                                    min_value=60, max_value=500, value=st.session_state.get("p2_remark_width_px", 180),
                                    step=10, key="p2_remark_width_px"
                                )
                            with size_c2:
                                remark_height_px = st.number_input(
                                    "↕️ Remark के लिए अतिरिक्त ऊँचाई (Extra Height in px — 0 = कोई खाली जगह नहीं, सिर्फ़ प्रिंट में लागू होगी):",
                                    min_value=0, max_value=100, value=st.session_state.get("p2_remark_height_px", 0),
                                    step=4, key="p2_remark_height_px"
                                )
                    else:
                        remark_width_px = st.session_state.get("p2_remark_width_px", 180)
                        remark_height_px = st.session_state.get("p2_remark_height_px", 0)

                    # 🔠 Print Table Font Size + 🔤 Font Family — print/preview table ke text ka format
                    p2_fs_c1, p2_fs_c2 = st.columns(2)
                    with p2_fs_c1:
                        p2_print_font_px = st.number_input(
                            "🔠 Print Table Font Size (px) — Print Sheet ke text ka size:",
                            min_value=6, max_value=24, value=int(st.session_state.get("p2_print_font_px", 11)),
                            step=1, key="p2_print_font_px"
                        )
                    with p2_fs_c2:
                        p2_font_choice = st.selectbox("🔤 Table Text Font Family:", list(PRINT_FONT_FAMILIES.keys()), key="p2_print_font_family")
                    p2_print_font_family = PRINT_FONT_FAMILIES[p2_font_choice]

                    # 🌟 स्क्रीन की एकमात्र मुख्य ग्रिड तालिका — "Remark" कॉलम यहीं से लिखा/एडिट किया जा सकता है
                    lockable_cols = [c for c in final_p2_render.columns if c != remark_display_label]
                    if remark_display_label in final_p2_render.columns:
                        # स्क्रीन ग्रिड में Remark कॉलम की चौड़ाई लागू करना (small/medium/large के रूप में मैप करके)
                        remark_width_bucket = "small" if remark_width_px < 130 else ("large" if remark_width_px > 280 else "medium")
                        try:
                            remark_col_config = {
                                remark_display_label: st.column_config.TextColumn(remark_display_label, width=remark_width_bucket)
                            }
                        except Exception:
                            remark_col_config = None

                        edited_p2_render = st.data_editor(
                            final_p2_render,
                            use_container_width=True,
                            hide_index=True,
                            disabled=lockable_cols,
                            column_config=remark_col_config,
                            key="p2_remark_live_editor_grid"
                        )
                        if st.button("💾 Remark सुरक्षित करें (Save Remarks)", key="p2_save_remark_btn", use_container_width=True):
                            try:
                                app_no_col = "Admission Application Number" if "Admission Application Number" in edited_p2_render.columns \
                                    else ("Application Number" if "Application Number" in edited_p2_render.columns else None)
                                if app_no_col is None:
                                    st.error("Remark सेव करने के लिए 'Application Number' कॉलम चुना होना ज़रूरी है (ऊपर 'Select Columns to Display & Print' में जोड़ें).")
                                else:
                                    remark_sync_counter = 0
                                    for _, r_row in edited_p2_render.iterrows():
                                        target_app_no = str(r_row[app_no_col]).strip()
                                        remark_val = str(r_row[remark_display_label]).strip()
                                        idx_matches = live_db[live_db["Admission Application Number"].astype(str).str.strip() == target_app_no].index
                                        if not idx_matches.empty:
                                            if "Remark" not in live_db.columns:
                                                live_db["Remark"] = ""
                                            for match_idx in idx_matches:
                                                live_db.at[match_idx, "Remark"] = remark_val
                                                remark_sync_counter += 1
                                    save_live_data(live_db)
                                    st.success(f"🎉 {remark_sync_counter} छात्र रिकॉर्ड्स की Remark मुख्य डेटाबेस में सुरक्षित हो गई है।")
                                    st.rerun()
                            except Exception as remark_err:
                                st.error(f"Remark सेव करने में समस्या आई: {remark_err}")
                        final_p2_render = edited_p2_render
                    else:
                        st.dataframe(final_p2_render, use_container_width=True, hide_index=True)

                    # ==================================================================
                    # 📥 Excel Download — ऊपर चुने गए कॉलम्स + Sort Order + Filters के अनुसार ही (जैसा ग्रिड में दिख रहा है)
                    # ==================================================================
                    if not final_p2_render.empty:
                        try:
                            p2_excel_bytes = dataframe_to_excel_bytes(final_p2_render, "Admission List")
                            st.download_button(
                                label="📥 Download Excel File (.xlsx) — चुने हुए कॉलम्स के साथ",
                                data=p2_excel_bytes,
                                file_name=f"admission_list_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx",
                                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                use_container_width=True,
                                key="p2_download_excel_btn"
                            )
                        except Exception as p2_xl_err:
                            st.error(f"Excel फ़ाइल बनाने में समस्या आई: {p2_xl_err} (requirements.txt में `openpyxl` जोड़ें)")

                    # ==================================================================
                    # 🖨️ Clean Variable-Based Iframe Print Engine (Dynamic Layout Fix)
                    # ==================================================================
                    if not final_p2_render.empty:
                        columns_list = list(final_p2_render.columns)
                        records_list = final_p2_render.to_dict(orient="records")
                    
                        # 📐 Remark कॉलम के लिए तय की गई चौड़ाई यहाँ प्रिंट टेबल पर लागू होती है
                        _remark_col_style = f"width:{remark_width_px}px; max-width:{remark_width_px}px;"
                        _remark_cell_style = "word-wrap:break-word; white-space:normal;"

                        # 🟢 फिक्स: सभी रो का साइज़ एक-समान (compact) रखने के लिए कम padding + line-height,
                        # और हर <tr> को "page-break-inside: avoid" ताकि कोई रो बीच में कटे नहीं
                        _uniform_row_style = "padding:3px 5px; line-height:1.25; page-break-inside:avoid;"

                        # 🟢 फिक्स: सिर्फ़ Remark सेल पर "min-height" लगाने पर कई प्रिंट/iframe इंजन में
                        # रो की ऊँचाई नहीं बढ़ती थी। अब जब स्लाइडर 0 से ज़्यादा हो, तो पूरी <tr> और उसके
                        # हर सेल पर सीधे "height" लगाया जाता है — यह हर ब्राउज़र में भरोसेमंद तरीक़े से काम करता है।
                        _row_height_style = f"height:{remark_height_px}px;" if remark_height_px > 0 else ""

                        def _th_style(col_name):
                            base = f"border:1px solid #111; {_uniform_row_style} background:#f2f2f2; font-weight:bold; text-align:center; vertical-align:top;"
                            return base + (" " + _remark_col_style if col_name == remark_display_label else "")

                        # 🟢 नया: जिस भी सेल की वैल्यू सिर्फ़ एक नंबर (जैसे "13", "8319564700") हो,
                        # वह अपने आप बीच में (center) दिखेगी — बाकी टेक्स्ट वाली सेल्स पहले जैसे left में ही रहेंगी
                        def _is_pure_number(v):
                            v = v.strip()
                            return v != "" and v.replace(".", "", 1).replace("-", "", 1).isdigit()

                        def _td_style(col_name, cell_val=""):
                            align = "center" if (col_name == "S. No." or _is_pure_number(cell_val)) else "left"
                            base = f"border:1px solid #111; {_uniform_row_style} {_row_height_style} text-align:{align}; vertical-align:top;"
                            return base + (" " + _remark_col_style + " " + _remark_cell_style if col_name == remark_display_label else "")

                        headers_html = "".join([f"<th style='{_th_style(col)}'>{col}</th>" for col in columns_list])
                    
                        rows_html = ""
                        for row in records_list:
                            rows_html += f"<tr style='page-break-inside: avoid; {_row_height_style}'>"
                            for col in columns_list:
                                val = str(row.get(col, "")).replace("`", "'").replace("\n", " ")
                                rows_html += f"<td style='{_td_style(col, val)}'>{val}</td>"
                            rows_html += "</tr>"
                    
                        clean_table_html = f"""
                        <html>
                        <head>
                            <style>
                                @page {{
                                    size: A4 {orientation_css};
                                    margin: 8mm 8mm 14mm 8mm;
                                }}
                                /* 🔢 पेज नंबर — पेज के नीचे बीच में (सपोर्टेड ब्राउज़र्स में अपने-आप हर पेज पर दिखेगा) */
                                @page {{
                                    @bottom-center {{
                                        content: "Page No. " counter(page) " / " counter(pages);
                                        font-size: 10px;
                                        font-family: Arial, sans-serif;
                                        color: #333;
                                    }}
                                }}
                                body {{ font-family: Arial, sans-serif; margin: 0; padding: 0; color: #000; }}
                                .custom-print-header {{
                                    width: 100%; border: 2px solid #0F2A4A; background-color: #EEF2F8;
                                    padding: 15px; margin-bottom: 20px; border-radius: 6px;
                                    box-sizing: border-box; text-align: center;
                                }}
                                {header_style_css}
                                table {{ width: 100%; border-collapse: collapse; font-size: {p2_print_font_px}px; font-family: {p2_print_font_family}; margin-top: 10px; page-break-inside: auto; }}
                                thead {{ display: table-header-group; }}
                                tr {{ page-break-inside: avoid; page-break-after: auto; }}
                            </style>
                        </head>
                        <body>
                            <div class="custom-print-header">
                                <div class="h-line-1">{custom_header_1}</div>
                                {f'<div class="h-line-ugpg">{custom_header_ugpg}</div>' if custom_header_ugpg and custom_header_ugpg.strip() else ''}
                                <div class="h-line-2">{custom_header_2}</div>
                                <div class="h-line-3">{custom_header_3}</div>
                                {f'<div class="h-line-4">{custom_header_4}</div>' if custom_header_4 and custom_header_4.strip() else ''}
                            </div>
                            <table>
                                <thead><tr>{headers_html}</tr></thead>
                                <tbody>{rows_html}</tbody>
                            </table>
                        </body>
                        </html>
                        """
                    
                        safe_html_string = clean_table_html.replace("\\", "\\\\").replace("`", "'").replace("\n", " ").replace("\r", "")
                    
                        # 🟢 यहाँ इंडेंटेशन फिक्स किया गया है (16 Spaces / 4 Tabs)
                        st.markdown('<div class="print-hide" style="margin-top: 20px;"></div>', unsafe_allow_html=True)
                    
                        # प्रिंट बटन जो सीधे बैकएंड से कनेक्टेड है
                        components.html(
                            f"""
                            <html>
                            <body>
                                <script>
                                function printAdmissionList() {{
                                    var iframe = window.parent.document.createElement('iframe');
                                    iframe.style.position = 'fixed'; iframe.style.right = '0'; iframe.style.bottom = '0';
                                    iframe.style.width = '0'; iframe.style.height = '0'; iframe.style.border = '0';
                                    window.parent.document.body.appendChild(iframe);
                                
                                    var doc = iframe.contentWindow.document;
                                    doc.open(); doc.write(`{safe_html_string}`); doc.close();
                                    iframe.contentWindow.focus(); iframe.contentWindow.print();
                                
                                    setTimeout(function() {{ window.parent.document.body.removeChild(iframe); }}, 1000);
                                }}
                                </script>
                                <button onclick="printAdmissionList()" style="
                                    width: 100%; background-color: #0F2A4A; color: white; padding: 14px; 
                                    border: none; border-radius: 6px; font-weight: bold; cursor: pointer; font-size: 16px;
                                    font-family: sans-serif; box-shadow: 0 4px 6px rgba(20, 101, 222, 0.2);">
                                    🖨️ Click Here to Print Admission & Payment Report Sheet
                                </button>
                            </body>
                            </html>
                            """,
                            height=70
                        )

        # ----------------------------------------------------------------------
        # P7: PANEL CCE DESK (Strict 22-Cols Selection, Map & Custom Foil System)
        # ----------------------------------------------------------------------
        elif current_panel_id == "P7":
            st.header(f"📋 {get_panel_title('P7')} (Complete CCE Management & Foil Desk)")
            
            # सुनिश्चित करें कि मार्क्स वाले कॉलम डेटाबेस स्कीमा में मौजूद हों
            for f in ["CCE Marks Obtained", "CCE Attendance Status"]:
                if f not in live_db.columns: 
                    live_db[f] = ""
            
            p7_authorized_db = live_db.copy()

            # 🗂️ Sidebar me chuna gaya sub-panel (None = sirf P7 => Data Entry Desk; S7.1..S7.7 => us Foil Format ka generator)
            _p7_sub = st.session_state.get("p7_sub_panel_choice")
            if st.session_state.get("p7_last_sub_seen") != _p7_sub:
                st.session_state["p7_last_sub_seen"] = _p7_sub
                st.session_state.cce_foil_generated = False   # sub-panel badalne par naya format "Generate" dabane par hi banega

            if p7_authorized_db.empty: 
                st.warning("⚠️ इस पैनल के लिए कोई अधिकृत स्वीकृत (Approved) डेटा उपलब्ध नहीं है।")
            else:
                # ------------------------------------------------------------------
                # भाग 1: 22-कॉलम छात्र सूची और लाइव असेसमेंट एंट्री ग्रिड
                # ------------------------------------------------------------------
                if _p7_sub is None:
                    st.markdown('<div class="print-hide">', unsafe_allow_html=True)
                    st.subheader("📝 1. CCE Data Entry Desk & 22-Columns Student List")
                
                    st.markdown(
                        '<div style="background-color: #f1f8e9; border-left: 5px solid #558b2f; padding: 10px; border-radius: 4px; margin-bottom: 15px;">'
                        '📌 <b>डेटा एंट्री निर्देश:</b> नीचे दी गयी तालिका में छात्र के नाम के आगे सीधे <b>CCE Marks Obtained</b> और <b>CCE Attendance Status</b> भरें। बदलाव करने के बाद <b>Save Grid Changes</b> बटन को ज़रूर दबाएं।'
                        '</div>', 
                        unsafe_allow_html=True
                    )
                    st.markdown('</div>', unsafe_allow_html=True)
                
                # आपके द्वारा मांगे गए सटीक 22 कॉलम का फ़्रेमवर्क
                cce_requested_cols = [
                    "Admission Year", "Admission Session", "Eligibility Name", "Admission Application Number", 
                    "Admission Date", "Unique ID", "Roll No.", "Application Enrollment No.", "Enrollment No.", 
                    "Student Name", "Father Name", "Mother Name", "Date of Birth", "Category", "Subject",
                    "Branch", "Minor Subjects", "Vocational Subjects", "MDC Subjects", "PW/Ap/CE Subjects",
                    "Duration", "Mobile Number", "Email ID", "Address", "Current Year", "Status",
                    "CCE Marks Obtained", "CCE Attendance Status"
                ]

                # स्पेलिंग्स और विसंगतियों को ठीक करने के लिए ट्रांसलेशन मैप
                column_mapping_fixes = {
                    "Unique Id": "Unique ID", "Student Abc Id": "Unique ID", "Unique ID": "Unique ID",
                    "Date Of Birth": "Date of Birth", "Date of Birth": "Date of Birth",
                    "Duretion": "Duration", "Duration": "Duration",
                    "Email Id": "Email ID", "Email ID": "Email ID", 
                    "Year": "Current Year", "Current Year": "Current Year",
                    "Application Number": "Admission Application Number", "Admission Application Number": "Admission Application Number",
                    "Enrollment No": "Enrollment No.", "Enrollment No.": "Enrollment No."
                }
                
                filtered_cce = p7_authorized_db.copy()
                filtered_cce = filtered_cce.rename(columns=column_mapping_fixes)

                if "Application Number" in filtered_cce.columns and "Admission Application Number" not in filtered_cce.columns:
                    filtered_cce["Admission Application Number"] = filtered_cce["Application Number"]
                if "Year" in filtered_cce.columns and "Current Year" not in filtered_cce.columns:
                    filtered_cce["Current Year"] = filtered_cce["Year"]

                for col in cce_requested_cols:
                    if col not in filtered_cce.columns: 
                        filtered_cce[col] = ""
                
                # केवल वही 22 कॉलम छाँटें
                render_df = filtered_cce[cce_requested_cols].copy()
                render_df = render_df.loc[:, ~render_df.columns.duplicated()].copy()

                # 🎓 render_df me "Degree" column nahi hota, isliye Format 4 ke Degree filter ke liye alag se bacha ke rakho
                _fc_unique = filtered_cce.loc[:, ~filtered_cce.columns.duplicated()]
                if "Degree" in _fc_unique.columns:
                    p7_degree_series = _fc_unique["Degree"].reindex(render_df.index)
                else:
                    p7_degree_series = pd.Series("", index=render_df.index)
                
                # डिस्प्ले रीनेम मैप
                display_rename_map = {
                    "Unique ID": "Unique Id",
                    "Email ID": "Email Id",
                    "Duration": "Duretion",
                    "Current Year": "Year"
                }
                render_df = render_df.rename(columns=display_rename_map)
                
                if "S. No." in render_df.columns: 
                    render_df = render_df.drop(columns=["S. No."])
                render_df.insert(0, "S. No.", range(1, len(render_df) + 1))
                
                if _p7_sub is None:
                    # CCE लाइव डेटा एडिटर ग्रिड
                    st.markdown('<div class="print-hide">', unsafe_allow_html=True)
                    if role in ["full_admin", "p7_role"]:
                        disabled_cols = [c for c in render_df.columns if c not in ["CCE Marks Obtained", "CCE Attendance Status"]]
                        st.info("🔓 **डेटा एंट्री मोड एक्टिव:** आप CCE Marks और Attendance Status बदल सकते हैं।")
                    else:
                        disabled_cols = [c for c in render_df.columns]
                        st.warning("🔒 **रीड-ओनली मोड:** आपके पास बदलाव का अधिकार नहीं है।")
                    
                    edited_cce = st.data_editor(
                        render_df, 
                        use_container_width=True, 
                        disabled=disabled_cols, 
                        column_config={
                            "CCE Marks Obtained": st.column_config.TextColumn("CCE Marks (Max 20)"),
                            "CCE Attendance Status": st.column_config.SelectboxColumn("Attendance Status", options=["Present", "Absent", "Detained"], required=True)
                        }, 
                        key="cce_live_entry_grid_p7_desk_final", 
                        hide_index=True
                    )
                
                    if role in ["full_admin", "p7_role"]:
                        if st.button("💾 Save Grid Changes to Master Database", type="primary", use_container_width=True, key="p7_save_grid_btn"):
                            try:
                                clean_edited = edited_cce.drop(columns=["S. No."], errors="ignore")
                                cce_sync_counter = 0
                                for _, r_edit in clean_edited.iterrows():
                                    app_num = str(r_edit["Admission Application Number"]).strip()
                                    idx_matches = pd.Index([])
                                    if "Application Number" in live_db.columns:
                                        idx_matches = live_db[live_db["Application Number"].astype(str).str.strip() == app_num].index
                                    if idx_matches.empty and "Admission Application Number" in live_db.columns:
                                        idx_matches = live_db[live_db["Admission Application Number"].astype(str).str.strip() == app_num].index
                                
                                    if not idx_matches.empty:
                                        for match_idx in idx_matches:
                                            live_db.at[match_idx, "CCE Marks Obtained"] = str(r_edit["CCE Marks Obtained"]).strip()
                                            live_db.at[match_idx, "CCE Attendance Status"] = str(r_edit["CCE Attendance Status"]).strip()
                                            cce_sync_counter += 1
                                save_live_data(live_db)
                                st.success(f"🎉 सफलता! कुल {cce_sync_counter} छात्रों के CCE मार्क्स सुरक्षित सेव हो गए हैं!")
                                st.rerun()
                            except Exception as e:
                                st.error(f"डेटाबेस सिंक चक्र में तकनीकी समस्या: {e}")
                    st.markdown('</div>', unsafe_allow_html=True)

                # ----------------------------------------------------------------------
                # भाग 2: ब्लैंक फ़ॉयल जनरेटर (P7 लिस्ट से सिंक और डायनेमिक फ़िल्टर)
                # ----------------------------------------------------------------------
                st.markdown("---")
                st.markdown('<div class="print-hide">', unsafe_allow_html=True)
                if _p7_sub is None:
                    st.info("📄 **Foil Sheets (F1 se F7):** sidebar me P7 ke theek niche **S7.1 se S7.8** me se jo format chahiye wo chunein — har sub-panel me ek Foil Format ka generator hai.")

                    # ==========================================================
                    # 📊 Saved CCE Marks Database — Subject-wise (long) + Student-wise (wide) view + Excel
                    # ==========================================================
                    with st.expander("💾 CCE Mark Backup (Excel — Session-wise, har Year/Semester ki alag sheet)", expanded=False):
                        _bk_df = cce_marks_load()
                        _bk_sess = cce_backup_sessions(_bk_df)
                        if not _bk_sess:
                            st.info("अभी कोई marks सेव नहीं हुए, इसलिए Backup भी नहीं बना।")
                        else:
                            _bk_pick = st.selectbox("🗓️ Session:", _bk_sess, key="p7_cce_backup_session",
                                                    format_func=lambda s: s or "(Session दर्ज नहीं — पुराने marks)")
                            st.caption("हर बार marks Save करते ही इस Session की Excel अपने आप अपडेट होती है (फ़ोल्डर: cce_mark_backups/)।")
                            try:
                                st.download_button(f"📥 CCE Mark Backup - {_bk_pick or 'Session not recorded'}.xlsx",
                                                   data=cce_backup_bytes(_bk_pick, _bk_df),
                                                   file_name=os.path.basename(cce_backup_path(_bk_pick)),
                                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                   key="p7_cce_backup_dl", use_container_width=True)
                            except Exception as _bk_e:
                                st.error(f"Backup Excel बनाने में समस्या: {_bk_e}")

                    with st.expander("♻️ CCE Mark Restore (Backup Excel upload karke marks wapas bharein)", expanded=False):
                        if role not in ["full_admin", "p7_role"]:
                            st.info("Restore sirf Admin / P7 role ke liye hai।")
                        else:
                            st.caption("ऊपर से download की हुई 'CCE Mark Backup' Excel यहाँ upload करें — हर sheet के marks Application No. + Semester + Paper से अपने-आप सही जगह भर जाएँगे (foil खोलते ही दिखेंगे)।")
                            _rs_file = st.file_uploader("📤 CCE Mark Backup (.xlsx) upload karein", type=["xlsx"], key="p7_cce_restore_file")
                            _rs_over = st.checkbox("Pehle se saved marks ko bhi upload wale marks se badal do (nahi chunenge to sirf khali jagah bharegi)", value=False, key="p7_cce_restore_over")
                            if _rs_file is not None:
                                try:
                                    _rs_parsed = cce_restore_parse(_rs_file.getvalue(), str(st.session_state.get("p7_session_pick", "") or "").strip())
                                    st.dataframe(pd.DataFrame([{
                                        "Sheet": _p["sheet"], "Examination": _p["exam"], "Session": _p["session"] or "-",
                                        "Scope": _p["scope"] or "-", "Students": _p["students"],
                                        "Marks entries": len(_p["updates"]), "Note": _p["warn"]} for _p in _rs_parsed]),
                                        use_container_width=True, hide_index=True)
                                    if st.button("♻️ Restore karo (marks bhar do)", type="primary", key="p7_cce_restore_btn"):
                                        _rs_sh, _rs_mk, _rs_sk = cce_restore_apply(_rs_parsed, _rs_over)
                                        st.success(f"🎉 {_rs_sh} sheet se {_rs_mk} marks entries restore ho gayi।" + (f" ({_rs_sk} entries chhodi gayi kyunki unke marks pehle se saved the.)" if _rs_sk else ""))
                                except Exception as _rs_e:
                                    st.error(f"Restore file padhne me samasya: {_rs_e}")

                    with st.expander("🗑️ CCE Mark Backup Delete", expanded=False):
                        if role not in ["full_admin", "p7_role"]:
                            st.info("Delete sirf Admin / P7 role ke liye hai।")
                        else:
                            _dl_files = dict(cce_backup_files())
                            _dl_all = sorted(set(list(_dl_files.keys()) + cce_backup_sessions(cce_marks_load())), reverse=True)
                            if not _dl_all:
                                st.info("Delete karne ke liye koi Backup / Session nahi mila।")
                            else:
                                _dl_pick = st.selectbox("🗓️ Session:", _dl_all, key="p7_cce_backup_del_session",
                                                        format_func=lambda s: s or "(Session दर्ज नहीं — पुराने marks)")
                                _dl_mode = st.radio("Kya delete karna hai?", [
                                    "Sirf Backup Excel file (marks Database safe rahenge)",
                                    "Backup file + is Session ke saare saved marks (Database se bhi hata do)"],
                                    key="p7_cce_backup_del_mode")
                                _dl_marks = _dl_mode.startswith("Backup file +")
                                if _dl_marks:
                                    st.warning("⚠️ Is Session ke saare saved CCE marks aur student list Database se hamesha ke liye hat jaayenge। Pehle ऊपर 'CCE Mark Backup' se Excel download kar lein।")
                                    _dl_ok = st.text_input("Confirm ke liye DELETE likhein:", key="p7_cce_backup_del_confirm").strip() == "DELETE"
                                else:
                                    st.caption("Backup file ab bhi dobara ban jaayegi jab agli baar marks Save honge।")
                                    _dl_ok = st.checkbox("Haan, is Session ki Backup file delete karo", key="p7_cce_backup_del_ok")
                                if st.button("🗑️ Delete karo", type="primary", disabled=not _dl_ok, key="p7_cce_backup_del_btn"):
                                    try:
                                        _fd, _rd = cce_backup_delete(_dl_pick, _dl_marks)
                                        st.success(("✅ Backup file delete ho gayi। " if _fd else "ℹ️ Backup file pehle se nahi thi। ") + (f"🗑️ {_rd} marks rows Database se hata di गईं।" if _dl_marks else ""))
                                    except Exception as _dl_e:
                                        st.error(f"Delete me samasya: {_dl_e}")

                    with st.expander("📊 Saved CCE Marks Database (Subject-wise)", expanded=False):
                        _db_all = cce_marks_load()
                        if _db_all.empty:
                            st.info("अभी तक कोई Subject-wise CCE marks सेव नहीं हुए हैं।")
                        else:
                            _sc_opts = ["All"] + sorted(_db_all["Semester/Year"].unique().tolist())
                            _sel_sc = st.selectbox("📅 Semester/Year:", _sc_opts, key="p7_cce_db_scope_view")
                            _db_v = _db_all if _sel_sc == "All" else _db_all[_db_all["Semester/Year"] == _sel_sc]
                            _pp = sorted(_db_v["Paper/Subject"].unique().tolist())
                            _sel_pp = st.multiselect("📚 Subject/Paper:", _pp, default=_pp, key="p7_cce_db_paper_view")
                            _db_v = _db_v[_db_v["Paper/Subject"].isin(_sel_pp)]
                            st.caption(f"कुल {len(_db_v)} rows (हर row = एक छात्र का एक Subject)")
                            st.dataframe(_db_v, use_container_width=True, hide_index=True)
                            # Wide: ek student ek row, har Subject ke CCE-I/II/III/Total alag columns me
                            _wide = _db_v[["Application Number", "Student Name", "Roll No.", "Semester/Year"]].drop_duplicates(["Application Number", "Semester/Year"])
                            for _pn in _sel_pp:
                                _sub = _db_v[_db_v["Paper/Subject"] == _pn][["Application Number", "Semester/Year", "CCE-I", "CCE-II", "CCE-III", "CCE Total"]].copy()
                                _sub.columns = ["Application Number", "Semester/Year"] + [f"{_pn} | {_c}" for _c in ("CCE-I", "CCE-II", "CCE-III", "Total")]
                                _wide = _wide.merge(_sub, on=["Application Number", "Semester/Year"], how="left")
                            _wide = _wide.fillna("")
                            if not _wide.empty:
                                try:
                                    st.download_button("📥 Subject-wise Marks (Excel — हर Subject अलग row)",
                                                       data=dataframe_to_excel_bytes(_db_v, "CCE Marks"),
                                                       file_name=f"cce_marks_subjectwise_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx",
                                                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                       key="p7_cce_db_dl_long", use_container_width=True)
                                    st.download_button("📥 Student-wise Marks (Excel — एक छात्र एक row, सब Subjects columns में)",
                                                       data=dataframe_to_excel_bytes(_wide, "CCE Marks Wide"),
                                                       file_name=f"cce_marks_studentwise_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx",
                                                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                       key="p7_cce_db_dl_wide", use_container_width=True)
                                except Exception as _xl_e:
                                    st.error(f"Excel बनाने में समस्या: {_xl_e}")

                    st.stop()   # P15 elif hai aur uske baad koi code nahi, isliye yahin rukna surakshit hai
                st.subheader(f"📄 {_p7_sub.replace('↳ ', '')}")
                
                # Format ab sidebar ke sub-panel (S7.1..S7.7) se tay hota hai
                foil_format_type = _P7_SUB_FORMATS[_p7_sub]
                p7_is_sig_format = (foil_format_type == "CCE List - Signature Format (CCE-1 to CCE-4 + Total)")

                # 🔠 Font Resize — sabhi 5 print formats ke table/data text par lagu hota hai
                p7_font_scale = st.number_input(
                    "🔠 Print Font Size (%) — 100% = default size:",
                    min_value=60, max_value=160, value=int(st.session_state.get("p7_print_font_scale", 100)),
                    step=5, key="p7_print_font_scale"
                )
                _p7fs = lambda px: round(px * p7_font_scale / 100.0, 1)
                p7_font_choice = st.selectbox("🔤 Table Text Font Family:", list(PRINT_FONT_FAMILIES.keys()), key="p7_print_font_family")
                p7_ff = PRINT_FONT_FAMILIES[p7_font_choice]

                # 🆕 Format 4: sab se pehle Degree puchho (Class Line me aayega)
                p7_sig_class_line = ""
                p7_sig_paper_line = ""
                if p7_is_sig_format:
                    p7_sig_degree_choice = st.selectbox(
                        "🎓 Degree चुनें (Class Line में आएगा):",
                        options=["B. SC.", "B. A.", "B. COM.", "M. SC.", "M. A.", "M. COM.", "BBA", "BCA", "Other (खुद लिखें)"],
                        key="p7_sig_degree_choice"
                    )
                    if p7_sig_degree_choice.startswith("Other"):
                        p7_sig_class_line = st.text_input("✍️ Degree खुद लिखें:", key="p7_sig_degree_custom").strip()
                    else:
                        p7_sig_class_line = p7_sig_degree_choice

                # 🆕 Format 5: Examination line ke liye Class/Degree (jaise B.A. LL.B.)
                p7_is_f5_format = (foil_format_type == "CCE Foil - Code No. Format (CCE-I, II, III + Total + In Words)")
                p7_f5_class_line = ""
                if p7_is_f5_format:
                    # Semester ke hisab se Paper list: 1st-6th Sem => Paper 1-6 ; 7th Sem aur usse upar (7,8,9,10...) => Paper 1-5
                    import re as _re_pp
                    _pp_sem_txt = str(st.session_state.get("p7_foil_year_filter", "All Years"))
                    _pp_m = _re_pp.match(r"(?i)\s*(\d+)\s*(?:st|nd|rd|th)?\s*sem", _pp_sem_txt)
                    if _pp_m and int(_pp_m.group(1)) >= 7:
                        _pp_count = 5
                    else:
                        _pp_count = 6
                    _pp_options = [""] + [f"Paper {_i}" for _i in range(1, _pp_count + 1)]
                    # purani chuni hui Paper agar nayi list me nahi hai (jaise Paper 6, ab 7th Sem ya upar) to reset
                    if st.session_state.get("p7_f5_paper_select", "") not in _pp_options:
                        st.session_state["p7_f5_paper_select"] = ""
                    p7_f5_class_line = st.selectbox(
                        "📚 Subject / Paper चुनें — Examination line नीचे के Filter और Semester/Year Scope से अपने-आप बनेगी:",
                        options=_pp_options,
                        format_func=lambda _p: _p if _p else "— Paper चुनें —",
                        key="p7_f5_paper_select"
                    ).strip()

                # 🎓 Degree ke hisab se list chhantne ke helper (Format 4)
                import re as _re_deg
                def _p7_degree_key(raw):
                    n = _re_deg.sub(r"[^a-z]", "", str(raw).lower())
                    if not n or n == "nan":
                        return ""
                    long_names = [
                        ("bachelorofscience", "bsc"), ("bachelorofarts", "ba"), ("bachelorofcommerce", "bcom"),
                        ("bachelorofbusiness", "bba"), ("bachelorofcomputer", "bca"),
                        ("masterofscience", "msc"), ("masterofarts", "ma"), ("masterofcommerce", "mcom"),
                    ]
                    for _full, _k in long_names:
                        if n.startswith(_full):
                            return _k
                    for _k in ("bsc", "bcom", "bba", "bca", "msc", "mcom", "ba", "ma"):
                        if n.startswith(_k):
                            return _k
                    return ""

                def _p7_deg_keys(df_in):
                    # Degree column se key nikalo; khali/na-pehchani ho to Subject column ("M.Sc. (Chemistry)") se
                    src = p7_degree_series.reindex(df_in.index).fillna("").astype(str)
                    keys = src.map(_p7_degree_key)
                    if "Subject" in df_in.columns:
                        _sk = df_in["Subject"].fillna("").astype(str).map(_p7_degree_key)
                        keys = keys.where(keys != "", _sk)
                    return keys

                def _p7_apply_degree(df_in, key):
                    if not key:
                        return df_in
                    _keys = _p7_deg_keys(df_in)
                    if not (_keys != "").any():
                        return df_in   # data me Degree pehchana nahi gaya => filter nahi lagega
                    return df_in[_keys == key]

                p7_deg_key = _p7_degree_key(p7_sig_class_line) if p7_is_sig_format else ""
                p7_deg_df = _p7_apply_degree(render_df, p7_deg_key) if p7_is_sig_format else render_df
                if p7_is_sig_format and p7_deg_key:
                    if (_p7_deg_keys(render_df) != "").any():
                        st.caption(f"🎓 {p7_sig_class_line} के कुल {len(p7_deg_df)} students मिले (बाकी degrees की list नहीं आएगी)")
                    else:
                        st.warning("⚠️ Data में Degree पहचानी नहीं गई, इसलिए Degree filter नहीं लग पाया — सभी degrees के students दिखेंगे।")

                # 🟢 P7: Subject Filter se pehle "Column Scroll List" — user pehle yeh chunega
                # ki kis column (Subject / Branch / Minor Subjects / MDC Subjects /
                # Vocational Subjects / PW/Ap/CE Subjects) ke aadhar par filter karna hai,
                # us column ke unique values ki list neeche dropdown me aa jaayegi.
                p7_filter_column_options = [
                    "Subject", "Branch", "Minor Subjects", "Vocational Subjects",
                    "MDC Subjects", "PW/Ap/CE Subjects"
                ]
                # UG degree (B.A./B.Sc./B.Com./BBA/BCA) => Branch/Minor/MDC/Vocational/PW-Ap-CE ; PG degree (M.A./M.Sc./M.Com.) => sirf Subject
                if p7_is_sig_format and p7_deg_key in ("ba", "bsc", "bcom", "bba", "bca"):
                    p7_filter_column_options = [c for c in p7_filter_column_options if c != "Subject"]
                elif p7_is_sig_format and p7_deg_key in ("ma", "msc", "mcom"):
                    p7_filter_column_options = ["Subject"]
                p7_available_filter_columns = [c for c in p7_filter_column_options if c in render_df.columns]
                if not p7_available_filter_columns:
                    p7_available_filter_columns = ["Subject"]

                selected_filter_column = st.selectbox(
                    "🗂️ Select Column to Filter By (Subject / Branch / Minor / MDC / Vocational / PW-Ap-CE):",
                    options=p7_available_filter_columns,
                    format_func=lambda c: "Branch (Major)" if c == "Branch" else c,
                    key="p7_foil_filter_column_select"
                )

                col_p7_1, col_p7_2 = st.columns(2)
                with col_p7_1:
                    if selected_filter_column in p7_deg_df.columns:
                        unique_subjects = sorted(list(set(p7_deg_df[selected_filter_column].dropna().astype(str).str.strip())))
                    else:
                        unique_subjects = []
                    selected_subject = st.selectbox(f"📚 Select {'Branch (Major)' if selected_filter_column == 'Branch' else selected_filter_column} Filter:", options=["All Subjects"] + [s for s in unique_subjects if s != ""], key="p7_foil_subject_filter")
                with col_p7_2:
                    custom_year_options = [
                        "All Years", "1st Sem.", "2nd Sem.", "3rd Sem.", "4th Sem.", "5th Sem.", "6th Sem.", 
                        "7th Sem.", "8th Sem.", "9th Sem.", "10th Sem.", "11th Sem.", "12th Sem.",
                        "1st Year", "2nd Year", "3rd Year", "4th Year", "5th Year", "6th Year"
                    ]
                    chosen_option = st.selectbox("📅 Select Semester / Year Scope:", options=custom_year_options, key="p7_foil_year_filter")

                # 🗓️ Session (S7.1 se S7.8 sab me): scroll karke chunein. Foil par sirf S7.6 (F5), S7.7 (F6), S7.8 (F7) me "FOIL" ke upar dikhega, baaki me dikhega nahi.
                import datetime as _dt_sess
                _sess_today = _dt_sess.date.today()
                _sess_y0 = _sess_today.year if _sess_today.month >= 6 else _sess_today.year - 1
                _p7_sess_opts = [f"{_y}-{str(_y + 1)[-2:]}" for _y in range(2018, 2041)]
                _p7_sess_def = f"{_sess_y0}-{str(_sess_y0 + 1)[-2:]}"
                if st.session_state.get("p7_session_pick") not in _p7_sess_opts:
                    st.session_state["p7_session_pick"] = _p7_sess_def if _p7_sess_def in _p7_sess_opts else _p7_sess_opts[-1]
                st.selectbox("🗓️ Session चुनें:", options=_p7_sess_opts, key="p7_session_pick")
                    
                # 🆕 Format 4: Paper Line — chune hue Column ke hisab se scroll list (Major - I, II, III / Minor - I, II ...)
                if p7_is_sig_format:
                    # ✏️ yahan list badal sakte hain: {column: (prefix, [paper numbers])}
                    p7_paper_kind_map = {
                        "Branch": ("MAJOR", ["I", "II", "III"]),
                        "Minor Subjects": ("MINOR", ["I", "II"]),
                        "MDC Subjects": ("MDC", []),
                        "Vocational Subjects": ("VOCATIONAL", []),
                        "PW/Ap/CE Subjects": ("PW/Ap/CE Subjects", []),
                    }
                    _kind, _nums = p7_paper_kind_map.get(selected_filter_column, ("", []))
                    _auto_opt = "Auto (बिना Paper No.)"
                    _custom_opt = "Custom (खुद लिखें)"
                    if _nums:
                        _paper_opts = [_auto_opt] + [f"{_kind} - {n}" for n in _nums] + [_custom_opt]
                    elif _kind:
                        _paper_opts = [_kind, _custom_opt]  # bina number wali list (MDC / VOCATIONAL / PW/Ap/CE Subjects)
                    else:
                        _paper_opts = [_auto_opt, _custom_opt]
                    _paper_pick = st.selectbox(
                        "📘 Paper Line चुनें:",
                        options=_paper_opts,
                        key=f"p7_sig_paper_sel_{selected_filter_column}"
                    )
                    if _paper_pick == _custom_opt:
                        p7_sig_paper_line = st.text_input(
                            "✍️ Paper Line खुद लिखें (जैसे: MAJOR - III ( CHEMISTRY )):",
                            key="p7_sig_paper_line"
                        ).strip()
                    elif _paper_pick == _auto_opt:
                        p7_sig_paper_line = ""
                    else:
                        _sub_part = "" if selected_subject == "All Subjects" else f" ( {selected_subject.upper()} )"
                        p7_sig_paper_line = f"{_paper_pick}{_sub_part}"

                max_marks = "20"

                if st.button("🔄 Generate Foil Sheet Now", type="primary", use_container_width=True, key="p7_foil_generate_btn"):
                    st.session_state.cce_foil_generated = True
                st.markdown('</div>', unsafe_allow_html=True)
                        
                if st.session_state.get("cce_foil_generated", False):
                    foil_data_df = render_df.copy()
                    if p7_is_sig_format:
                        foil_data_df = _p7_apply_degree(foil_data_df, p7_deg_key).copy()
                    
                    # 📚 सेमेस्टर-टू-ईयर लाइव मैपिंग इंजन
                    sem_to_year_map = {
                        "1st Sem.": "1st Year", "2nd Sem.": "1st Year",
                        "3rd Sem.": "2nd Year", "4th Sem.": "2nd Year",
                        "5th Sem.": "3rd Year", "6th Sem.": "3rd Year",
                        "7th Sem.": "4th Year", "8th Sem.": "4th Year",
                        "9th Sem.": "5th Year", "10th Sem.": "5th Year",
                        "11th Sem.": "6th Year", "12th Sem.": "6th Year"
                    }
                    target_db_year = sem_to_year_map.get(chosen_option, chosen_option)
                    
                    # 1. पहले चुने गए Column (Subject / Branch / Minor / MDC / Vocational / PW-Ap-CE) के आधार पर फ़िल्टर करें
                    if selected_subject != "All Subjects" and selected_filter_column in foil_data_df.columns:
                        foil_data_df = foil_data_df[foil_data_df[selected_filter_column].astype(str).str.strip() == selected_subject]
                    
                    # 🟢 2. Semester / Year Scope के आधार पर फ़िल्टर करें
                    # 🟢 Fix: पहले यहाँ "Year == साल" के साथ "Status == 'Regular Student'" (exact match)
                    # की भी जरूरत पड़ती थी, और EX-STUDENT वाली condition कभी सही मैच ही नहीं करती थी
                    # (EX-STUDENT का Year हमेशा सीधा "EX-STUDENT" सेट होता है, "2nd Year" जैसा नहीं) —
                    # यही वजह थी कि P10 जैसा ही यह Semester/Year Scope सिस्टम भी काम नहीं कर रहा था।
                    # अब सीधा सिर्फ "Year" कॉलम से मैच किया जाता है।
                    if chosen_option != "All Years":
                        foil_data_df = foil_data_df[
                            foil_data_df["Year"].astype(str).str.strip().str.upper() ==
                            str(target_db_year).strip().upper()
                        ]
                    
                    # 🆕 Asli Roll No. pehle hi bacha lo (Signature Format me khali roll khali hi dikhega)
                    if "Roll No." in foil_data_df.columns:
                        foil_data_df["_orig_roll"] = foil_data_df["Roll No."].fillna("").astype(str).str.strip().replace({"nan": "", "None": ""})
                    else:
                        foil_data_df["_orig_roll"] = ""

                    # 🟢 3. रोल नंबर खाली होने पर स्टूडेंट नेम रिप्लेसमेंट नियम (ONLY FOR 1st YEAR FILTER)
                    if not foil_data_df.empty and "Roll No." in foil_data_df.columns:
                        def apply_roll_name_rule(row):
                            roll_val = str(row.get("Roll No.", "")).strip()
                            is_in_first_year_scope = (target_db_year == "1st Year")
                            
                            if is_in_first_year_scope and (roll_val == "" or roll_val.lower() == "nan"):
                                return str(row.get("Student Name", "")).strip().upper()
                            return roll_val

                        foil_data_df["Roll No."] = foil_data_df.apply(apply_roll_name_rule, axis=1)

                    # 🔢 4. शॉर्टिंग इंजन: नाम और रोल नंबर दोनों को वर्णानुक्रम/बढ़ते क्रम में व्यवस्थित रखना
                    if not foil_data_df.empty and "Roll No." in foil_data_df.columns:
                        foil_data_df["_sort_key"] = pd.to_numeric(foil_data_df["Roll No."], errors='coerce')
                        foil_data_df = foil_data_df.sort_values(
                            by=["_sort_key", "Roll No."], 
                            ascending=[True, True]
                        ).drop(columns=["_sort_key"]).reset_index(drop=True)
                        
                    records_list = foil_data_df.to_dict(orient="records")

                    if len(records_list) == 0:
                        st.warning(f"🔍 चयनित {selected_filter_column} और '{chosen_option}' ({target_db_year}) के आधार पर कोई डेटा नहीं मिला।")
                    else:
                        def num_to_words(m_str):
                            m_str = str(m_str).strip()
                            if not m_str or m_str.lower() == "nan": return ""
                            words_dict = {
                                "0": "ZERO", "1": "ONE", "2": "TWO", "3": "THREE", "4": "FOUR", "5": "FIVE",
                                "6": "SIX", "7": "SEVEN", "8": "EIGHT", "9": "NINE", "10": "TEN",
                                "11": "ELEVEN", "12": "TWELVE", "13": "THIRTEEN", "14": "FOURTEEN", "15": "FIFTEEN",
                                "16": "SIXTEEN", "17": "SEVENTEEN", "18": "EIGHTEEN", "19": "NINETEEN", "20": "TWENTY"
                            }
                            return words_dict.get(m_str, m_str) + " ONLY"

                        # --- फ़ॉर्मेट 1: Standard Side-By-Side Blank Foil (Vertical Half-Split Pagination) ---
                        if foil_format_type == "University Official Blank Foil Sheets (Side-by-Side)":
                            
                            chunk_size = 35 # प्रति फॉयल ब्लॉक की सटीक रोल नंबर सीमा
                            total_students = len(records_list)
                            
                            # 🟢 चेक करें कि क्या लिस्ट में वास्तव में किसी छात्र का नाम रोल नंबर वाले कॉलम में आया है
                            # यदि कोई रोल नंबर खाली था और उसकी जगह टेक्स्ट (नाम) आया है, तो यह True हो जाएगा
                            has_names_in_roll_col = any(not str(row.get("Roll No.", "")).strip().isdigit() for row in records_list if str(row.get("Roll No.", "")).strip() != "")
                            
                            # 🟢 यदि नाम आया है तभी हेडर "Roll No./ Student Name" होगा, अन्यथा केवल "Roll No." रहेगा
                            column_header_text = "Roll No./ Student Name" if has_names_in_roll_col else "Roll No."
                            
                            # 🎯 ड्रॉपडाउन विकल्प के टेक्स्ट को कस्टमाइज़ करने का आंतरिक इंजन
                            def format_scope_label(raw_opt):
                                raw_str = str(raw_opt).strip().lower()
                                if "sem" in raw_str:
                                    num_part = raw_str.split("sem")[0].strip()
                                    return f"{num_part} Sem."
                                elif "year" in raw_str:
                                    num_part = raw_str.split("year")[0].strip()
                                    return f"{num_part} Year"
                                return raw_opt

                            formatted_scope = format_scope_label(chosen_option)
                            
                            # 🔄 कुल छात्रों की संख्या के आधार पर आवश्यक कुल पेजों की गणना (Vertical Split Logic)
                            import math
                            total_pages_needed = math.ceil(total_students / (chunk_size * 2))
                            if total_pages_needed == 0:
                                total_pages_needed = 1
                                
                            half_total_capacity = total_pages_needed * chunk_size
                            left_side_students = records_list[0:half_total_capacity]
                            right_side_students = records_list[half_total_capacity:]
                            
                            pages_html = ""
                            
                            # प्रत्येक लूप एक पूरा A4 पेज (बायां + दायां ब्लॉक) जनरेट करेगा
                            for p_num in range(total_pages_needed):
                                
                                # ⬅️ वर्तमान पेज का बायां हिस्सा (Left Side Vertical Slice)
                                l_start = p_num * chunk_size
                                l_end = l_start + chunk_size
                                current_left_chunk = left_side_students[l_start:l_end]
                                
                                # ➡️ वर्तमान पेज का दायां हिस्सा (Right Side Vertical Slice)
                                r_start = p_num * chunk_size
                                r_end = r_start + chunk_size
                                current_right_chunk = right_side_students[r_start:r_end]
                                
                                # 🛠️ फंक्शन: सिंगल ब्लॉक (लेफ्ट या राइट) की टेबल रो रेंडर करना
                                def generate_vertical_rows(absolute_start_idx, data_subset):
                                    html_rows = ""
                                    for i in range(chunk_size):
                                        if i < len(data_subset):
                                            row = data_subset[i]
                                            roll_no = str(row.get("Roll No.", "")).strip()
                                            s_no = absolute_start_idx + i + 1
                                        else:
                                            # खाली रो ताकि टेबल का ढांचा (Height) छोटा-बड़ा न हो
                                            roll_no = "&nbsp;"
                                            s_no = absolute_start_idx + i + 1
                                            
                                        # 🟢 डायनेमिक स्टाइलिंग इंजन: 
                                        # यदि शुद्ध नंबर (Roll No) है, तो Center align रहेगा।
                                        # यदि रोल नंबर गायब है और नाम आया है, तो Left align हो जाएगा।
                                        is_numeric_roll = roll_no.isdigit() or roll_no == "&nbsp;"
                                        
                                        if is_numeric_roll:
                                            td_style = f"font-family: {p7_ff}; font-size: {_p7fs(11)}px; text-align: center; letter-spacing: 0.5px; padding: 4px 2px;"
                                        else:
                                            td_style = f"font-family: {p7_ff}; font-size: {_p7fs(10)}px; text-align: left !important; padding: 4px 2px 4px 6px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 140px; letter-spacing: 0px;"
                                            
                                        html_rows += f"""
                                        <tr>
                                            <td style='border: 1px solid #000; padding: 4px; font-weight: bold; text-align: center;'>{s_no}</td>
                                            <td style='border: 1px solid #000; {td_style}'>{roll_no}</td>
                                            <td style='border: 1px solid #000; padding: 4px;'>&nbsp;</td>
                                            <td style='border: 1px solid #000; padding: 4px;'>&nbsp;</td>
                                        </tr>
                                        """
                                    return html_rows

                                # 📄 सिंगल A4 पेज टेम्पलेट विथ कस्टमाइज्ड वर्टिकल अलाइनमेंट रूल्स
                                pages_html += f"""
                                <div class='a4-page-wrapper' style='page-break-after: always; box-sizing: border-box; width: 100%; display: flex; justify-content: space-between; gap: 2%; margin-bottom: 30px; background: #fff;'>
                                    
                                    <!-- ⬅️ लेफ्ट फॉयल ब्लॉक -->
                                    <div class='foil-block' style='width: 49%; border: 1px solid #000; padding: 12px; box-sizing: border-box; display: flex; flex-direction: column;'>
                                        <div class='top-meta' style='display: flex; flex-direction: column; align-items: flex-end; font-size: 11px; font-weight: bold; margin-bottom: 5px; width: 100%; text-align: right;'>
                                            <div style='margin-bottom: 2px;'>Paper Code...................</div>
                                            <div>Bundle No.....................</div>
                                        </div>
                                        <div class='header-block' style='text-align: center; border-top: 1.5px solid #000; border-bottom: 1.5px solid #000; padding-top: 6px; padding-bottom: 6px; margin-top: 5px; margin-bottom: 8px;'>
                                            <h2 style='margin: 0; font-size: 16px; font-weight: bold;'>GOVT. K.R.G. POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)</h2>
                                        </div>
                                        <div class='info-row' style='display: flex; justify-content: space-between; font-size: 11px; font-weight: bold; border-bottom: 1px solid #000; padding-bottom: 4px; margin-bottom: 4px;'>
                                            <span>Examination :- CCE</span>
                                            <span>{selected_subject.upper()} {formatted_scope}</span>
                                        </div>
                                        <div class='info-row' style='font-size: 11px; font-weight: bold; border-bottom: 1px solid #000; padding-bottom: 4px; margin-bottom: 4px; display: flex; justify-content: space-between;'>
                                            <span>Subject: ..........................</span>
                                            <span>Paper: ............................</span>                                            
                                        </div>
                                        <div class='info-row' style='display: flex; justify-content: space-between; font-size: 11px; font-weight: bold; border-bottom: 1px solid #000; padding-bottom: 4px; margin-bottom: 4px;'>
                                            <span>Maximum Marks: ........................</span>
                                            <span>Min Pass Marks: ............</span>
                                        </div>
                                        <div class='foil-label' style='text-align: center; font-weight: bold; font-size: 12px; margin-bottom: 5px; letter-spacing: 2px;'>FOIL</div>
                                        <table style='width: 100%; border-collapse: collapse; font-family: {p7_ff}; font-size: {_p7fs(10)}px; margin-bottom: 8px;'>
                                            <thead>
                                                <tr>
                                                    <th colspan='2' style='border: 1px solid #000; text-align: center; font-weight: bold; padding: 2px;'>1</th>
                                                    <th colspan='2' style='border: 1px solid #000; text-align: center; font-weight: bold; padding: 2px;'>2</th>
                                                </tr>
                                                <tr>
                                                    <th rowspan='2' style='border: 1px solid #000; text-align: center; width: 15%; padding: 2px;'>Code No.</th>
                                                    <th rowspan='2' style='border: 1px solid #000; text-align: center; width: 35%; padding: 2px;'>{column_header_text}</th>
                                                    <th colspan='2' style='border: 1px solid #000; text-align: center; padding: 2px;'>Marks Obtained</th>
                                                </tr>
                                                <tr>
                                                    <th style='border: 1px solid #000; text-align: center; width: 20%; padding: 2px;'>In Fig</th>
                                                    <th style='border: 1px solid #000; text-align: center; width: 30%; padding: 2px;'>In Words</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {generate_vertical_rows(l_start, current_left_chunk)}
                                            </tbody>
                                        </table>
                                        <div class='note-box' style='border: 1px solid #000; padding: 5px; font-size: 9px; line-height: 1.2; margin-bottom: 10px; text-align: justify;'>
                                            <b>Note:</b> Roll Number and Marks awarded to the candidate may be entered under respective columns very carefully. Marks and Roll Number should be legible.
                                        </div>
                                        <div class='footer-sign' style='font-size: 10px; line-height: 1.6; font-weight: bold;'>
                                            <div>Signature of Examiner........................................................</div>
                                            <div>Name of Examiner...........................................................</div>
                                            <div style='display: flex; justify-content: space-between; margin-top: 3px;'>
                                                <span>Place............................................</span>
                                                <span style='padding: 2px; font-size: 9px;'>Date: ____/____/________</span>
                                            </div>
                                        </div>
                                    </div>

                                    <!-- ➡️ राइट फॉयल ब्लॉक (वर्टिकल क्रम में लेफ्ट साइड की पूरी सिरीज़ खत्म होने के बाद के रोल नंबर) -->
                                    <div class='foil-block' style='width: 49%; border: 1px solid #000; padding: 12px; box-sizing: border-box; display: flex; flex-direction: column;'>
                                        <div class='top-meta' style='display: flex; flex-direction: column; align-items: flex-end; font-size: 11px; font-weight: bold; margin-bottom: 5px; width: 100%; text-align: right;'>
                                            <div style='margin-bottom: 2px;'>Paper Code...................</div>
                                            <div>Bundle No.....................</div>
                                        </div>
                                        <div class='header-block' style='text-align: center; border-top: 1.5px solid #000; border-bottom: 1.5px solid #000; padding-top: 6px; padding-bottom: 6px; margin-top: 5px; margin-bottom: 8px;'>
                                            <h2 style='margin: 0; font-size: 16px; font-weight: bold;'>GOVT. K.R.G. POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)</h2>
                                        </div>
                                        <div class='info-row' style='display: flex; justify-content: space-between; font-size: 11px; font-weight: bold; border-bottom: 1px solid #000; padding-bottom: 4px; margin-bottom: 4px;'>
                                            <span>Examination :- CCE</span>
                                            <span>{selected_subject.upper()} {formatted_scope}</span>
                                        </div>
                                        <div class='info-row' style='font-size: 11px; font-weight: bold; border-bottom: 1px solid #000; padding-bottom: 4px; margin-bottom: 4px; display: flex; justify-content: space-between;'>
                                            <span>Subject: ..........................</span>
                                            <span>Paper: ............................</span>
                                        </div>
                                        <div class='info-row' style='display: flex; justify-content: space-between; font-size: 11px; font-weight: bold; border-bottom: 1px solid #000; padding-bottom: 4px; margin-bottom: 4px;'>
                                            <span>Maximum Marks: ........................</span>
                                            <span>Min Pass Marks: ............</span>
                                        </div>
                                        <div class='foil-label' style='text-align: center; font-weight: bold; font-size: 12px; margin-bottom: 5px; letter-spacing: 2px;'>FOIL</div>
                                        <table style='width: 100%; border-collapse: collapse; font-family: {p7_ff}; font-size: {_p7fs(10)}px; margin-bottom: 8px;'>
                                            <thead>
                                                <tr>
                                                    <th colspan='2' style='border: 1px solid #000; text-align: center; font-weight: bold; padding: 2px;'>1</th>
                                                    <th colspan='2' style='border: 1px solid #000; text-align: center; font-weight: bold; padding: 2px;'>2</th>
                                                </tr>
                                                <tr>
                                                    <th rowspan='2' style='border: 1px solid #000; text-align: center; width: 15%; padding: 2px;'>Code No.</th>
                                                    <th rowspan='2' style='border: 1px solid #000; text-align: center; width: 35%; padding: 2px;'>{column_header_text}</th>
                                                    <th colspan='2' style='border: 1px solid #000; text-align: center; padding: 2px;'>Marks Obtained</th>
                                                </tr>
                                                <tr>
                                                    <th style='border: 1px solid #000; text-align: center; width: 20%; padding: 2px;'>In Fig</th>
                                                    <th style='border: 1px solid #000; text-align: center; width: 30%; padding: 2px;'>In Words</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {generate_vertical_rows(half_total_capacity + r_start, current_right_chunk)}
                                            </tbody>
                                        </table>
                                        <div class='note-box' style='border: 1px solid #000; padding: 5px; font-size: 9px; line-height: 1.2; margin-bottom: 10px; text-align: justify;'>
                                            <b>Note:</b> Roll Number and Marks awarded to the candidate may be entered under respective columns very carefully. Marks and Roll Number should be legible.
                                        </div>
                                        <div class='footer-sign' style='font-size: 10px; line-height: 1.6; font-weight: bold;'>
                                            <div>Signature of Examiner........................................................</div>
                                            <div>Name of Examiner...........................................................</div>
                                            <div style='display: flex; justify-content: space-between; margin-top: 3px;'>
                                                <span>Place............................................</span>
                                                <span style='padding: 2px; font-size: 9px;'>Date: ____/____/________</span>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                """

                            # 🏛️ 3. पूर्ण एकीकृत एचटीएमएल संरचना (A4 Portrait Frame)
                            clean_foil_template = f"""
                            <html>
                            <head>
                                <style>
                                    @page {{ 
                                        size: A4 portrait; 
                                        margin: 8mm; 
                                    }}
                                    body {{ 
                                        font-family: Arial, sans-serif; 
                                        margin: 0; 
                                        padding: 20px; 
                                        background-color: #f0f2f5; 
                                        display: flex;
                                        flex-direction: column;
                                        align-items: center;
                                    }}
                                    .a4-page-wrapper {{ 
                                        box-sizing: border-box; 
                                        width: 210mm; 
                                        min-height: 297mm; 
                                        padding: 15mm; 
                                        margin-bottom: 30px; 
                                        background: #ffffff !important; 
                                        box-shadow: 0 4px 12px rgba(0,0,0,0.15); 
                                        display: flex; 
                                        justify-content: space-between; 
                                        gap: 3%;
                                        page-break-after: always; 
                                    }}
                                    .foil-block {{ 
                                        width: 48.5%; 
                                        border: 1px solid #000; 
                                        padding: 12px; 
                                        box-sizing: border-box; 
                                        display: flex; 
                                        flex-direction: column; 
                                        background: #ffffff !important;
                                    }}
                                    
                                    /* 🟢 कॉलेज के नाम के ऊपर और नीचे एक जैसी समान मजबूत बॉर्डर रेखा का नियम */
                                    .header-block {{
                                        text-align: center; 
                                        border-top: 1.5px solid #000 !important; 
                                        border-bottom: 1.5px solid #000 !important; 
                                        padding-top: 6px !important;
                                        padding-bottom: 6px !important; 
                                        margin-top: 5px !important;
                                        margin-bottom: 8px !important;
                                    }}
                                    
                                    @media print {{
                                        body {{ 
                                            background-color: #fff; 
                                            padding: 0; 
                                        }}
                                        .a4-page-wrapper {{ 
                                            width: 100%; 
                                            min-height: auto; 
                                            padding: 0; 
                                            margin-bottom: 0; 
                                            box-shadow: none; 
                                            page-break-after: always !important; 
                                        }}
                                    }}
                                </style>
                            </head>
                            <body>
                                {pages_html}
                            </body>
                            </html>
                            """
                            
                            safe_html_string = clean_foil_template.replace("\\", "\\\\").replace("`", "'").replace("\n", " ").replace("\r", "")
                            
                            # स्क्रीन प्रीव्यू के लिए स्वतंत्र आईफ्रेम (स्वच्छ सैंडबॉक्स व्यू)
                            st.components.v1.html(_p7_pdf_inject(clean_foil_template), height=800, scrolling=True)
                            
                            st.markdown("<div style='margin-top: 15px;'></div>", unsafe_allow_html=True)
                            
                            # 🖨️ मुख्य सुरक्षित प्रिंटर गेटवे बटन
                            components.html(
                                f"""
                                <html>
                                <body>
                                    <script>
                                    function printFoilSheet() {{
                                        var iframe = window.parent.document.createElement('iframe');
                                        iframe.style.position = 'fixed'; iframe.style.right = '0'; iframe.style.bottom = '0';
                                        iframe.style.width = '0'; iframe.style.height = '0'; iframe.style.border = '0';
                                        window.parent.document.body.appendChild(iframe);
                                        
                                        var doc = iframe.contentWindow.document;
                                        doc.open(); doc.write(`{safe_html_string}`); doc.close();
                                        iframe.contentWindow.focus(); iframe.contentWindow.print();
                                        
                                        setTimeout(function() {{ window.parent.document.body.removeChild(iframe); }}, 1000);
                                    }}
                                    </script>
                                    <button onclick="printFoilSheet()" style="
                                        width: 100%; background-color: #28a745; color: white; padding: 14px; 
                                        border: none; border-radius: 6px; font-weight: bold; cursor: pointer; font-size: 16px;
                                        font-family: sans-serif; box-shadow: 0 4px 6px rgba(40, 167, 69, 0.2);">
                                        🖨️ Click Here to Print Official Blank Foil Sheet (A4 Size)
                                    </button>
                                </body>
                                </html>
                                """,
                                height=60
                            )

                        elif foil_format_type == "University Entry Foil (Side-by-Side + Marks Entry)":
                            import html as _h_u
                            import re as _re_u
                            import hashlib as _hl_u
                            import math as _math_u
                            UEF_ROWS = 35      # ✏️ ek block me rows (F1 jaisa)
                            UEF_TOPN = 2       # ✏️ 3 CCE me se sabse zyada kitne jodkar Total banta hai (F5/F6/F7 jaisa)
                            _u_clean = lambda v: "" if str(v).strip().lower() in ("nan", "none") else str(v).strip()
                            _u_norm = lambda v: _cce_mark_fmt(v)

                            def _u_valid(v):
                                if v in ("", "AB"):
                                    return True
                                try:
                                    float(v)
                                    return True
                                except ValueError:
                                    return False

                            def _u_total(vals):
                                # F5/F6/F7 wala hi rule: teeno bhare ho tabhi; 2/3 AB => "2 AB"/"3 AB"; warna top-N ka jod
                                if any(v == "" for v in vals):
                                    return ""
                                _ab = sum(1 for v in vals if v == "AB")
                                if _ab >= 2:
                                    return f"{_ab} AB"
                                _nums = sorted([float(v) for v in vals if v != "AB"], reverse=True)[:int(UEF_TOPN)]
                                _t = round(sum(_nums), 2)
                                return str(int(_t)) if _t == int(_t) else str(_t)

                            # ---------- Header ke liye inputs: Examination (CCE-1/2/3), Subject (type), Paper (scroll list), Min Pass Marks (type) ----------
                            _u_raw = str(chosen_option).strip().lower()
                            if chosen_option == "All Years":
                                _u_scope_lbl = ""
                            elif "sem" in _u_raw:
                                _u_scope_lbl = _u_raw.split("sem")[0].strip() + " Sem."
                            elif "year" in _u_raw:
                                _u_scope_lbl = _u_raw.split("year")[0].strip() + " Year"
                            else:
                                _u_scope_lbl = str(chosen_option)
                            # 1-6 Sem / 1-3 Year => Paper-1..6 ; 7-10 Sem / 4-5 Year => Paper-1..5 ; baaki => khud type karein
                            _u_m = _re_u.match(r"(?i)\s*(\d+)\s*(?:st|nd|rd|th)?\s*(sem|year)", str(chosen_option))
                            _u_np = None
                            if _u_m:
                                _u_n = int(_u_m.group(1))
                                _u_is_sem = _u_m.group(2).lower() == "sem"
                                if (_u_is_sem and 1 <= _u_n <= 6) or ((not _u_is_sem) and 1 <= _u_n <= 3):
                                    _u_np = 6
                                elif (_u_is_sem and 7 <= _u_n <= 10) or ((not _u_is_sem) and 4 <= _u_n <= 5):
                                    _u_np = 5
                            _u_custom_opt = "Custom (खुद लिखें)"
                            _u_paper_opts = ([f"Paper-{_k}" for _k in range(1, _u_np + 1)] if _u_np else []) + [_u_custom_opt]
                            if st.session_state.get("p7_uef_paper_sel") not in _u_paper_opts:
                                st.session_state["p7_uef_paper_sel"] = _u_paper_opts[0]

                            _u_c1, _u_c2 = st.columns(2)
                            with _u_c1:
                                _u_cce = st.selectbox("📝 Examination :- ये कौन सा CCE है?", ["CCE-1", "CCE-2", "CCE-3"], key="p7_uef_cce")
                                # Subject har (Year/Sem + Paper) ke liye alag yaad rahega; Paper badalne par us Paper ka purana Subject aa jayega
                                _u_sel0 = st.session_state.get("p7_uef_paper_sel", _u_paper_opts[0])
                                if _u_sel0 == _u_custom_opt:
                                    _u_pk0 = str(st.session_state.get("p7_uef_paper_custom", "")).strip()
                                else:
                                    _u_pk0 = str(_u_sel0).replace("Paper-", "Paper ")
                                _u_ctx0 = _p7_subj_ctx(chosen_option, _u_pk0)
                                if st.session_state.get("p7_uef_subj_ctx") != _u_ctx0 or "p7_uef_subject" not in st.session_state:
                                    st.session_state["p7_uef_subj_ctx"] = _u_ctx0
                                    st.session_state["p7_uef_subject"] = _p7_subj_get(chosen_option, _u_pk0)
                                _u_subject = st.text_input("📚 Subject (type करें):", key="p7_uef_subject").strip()
                                if _u_pk0:
                                    _p7_subj_set(chosen_option, _u_pk0, _u_subject)
                            with _u_c2:
                                _u_paper_sel = st.selectbox("📘 Paper:", _u_paper_opts, key="p7_uef_paper_sel")
                                if _u_paper_sel == _u_custom_opt:
                                    _u_paper_txt = st.text_input("✍️ Paper खुद लिखें:", key="p7_uef_paper_custom").strip()
                                    _u_paper_label, _u_paper_key = _u_paper_txt, _u_paper_txt
                                else:
                                    _u_paper_label, _u_paper_key = _u_paper_sel, _u_paper_sel.replace("Paper-", "Paper ")
                                _u_min_txt = st.text_input("🎯 Min Pass Marks (जैसे 8):", key="p7_uef_minpass").strip()
                            _u_min_show = ""
                            if _u_min_txt:
                                try:
                                    _u_mv = float(_u_min_txt)
                                    _u_min_show = str(int(_u_mv)) if _u_mv == int(_u_mv) else str(_u_mv)
                                except ValueError:
                                    st.warning("⚠️ Min Pass Marks में सिर्फ़ नंबर लिखें (जैसे 8)।")
                            st.caption("ℹ️ Maximum Marks अपने-आप भरेगा: जो marks आप डालेंगे उनमें से सबसे बड़ा। Min Pass Marks से कम marks लाल (red) दिखेंगे।")
                            if not _u_paper_key:
                                st.warning("⚠️ Paper चुनें/लिखें — तभी marks Database में सेव और वहाँ से लोड होंगे (हर Paper के CCE marks अलग सेव होते हैं)।")
                            if st.session_state.get("p7_uef_flash"):
                                st.success(st.session_state.pop("p7_uef_flash"))
                            if st.session_state.get("p7_uef_err"):
                                st.error(st.session_state.pop("p7_uef_err"))

                            # ---------- Data ----------
                            _u_cidx = ["CCE-1", "CCE-2", "CCE-3"].index(_u_cce)
                            _u_scope_key = str(chosen_option).strip()
                            _u_total_n = len(records_list)
                            _u_apps = [_u_clean(_r.get("Admission Application Number", "")) for _r in records_list]
                            _u_rolls = [_u_clean(_r.get("Roll No.", "")) for _r in records_list]
                            _u_store = cce_marks_index(cce_marks_load())
                            _u_marks = []
                            for _i in range(_u_total_n):
                                _v3 = _u_store.get(_cce_key(_u_apps[_i], _u_scope_key, _u_paper_key)) if (_u_apps[_i] and _u_paper_key) else None
                                _u_marks.append(_u_norm(_v3[_u_cidx]) if _v3 else "")
                            _u_has_names = any(not _r.isdigit() for _r in _u_rolls if _r != "")
                            _u_roll_hdr = "Roll No./ Student Name" if _u_has_names else "Roll No."
                            _u_right_span = _h_u.escape(f"{selected_subject.upper()} {_u_scope_lbl}".strip())

                            # ---------- Foil pages (F1 jaisa: har A4 par left + right block) ----------
                            def _u_block(idx_start, subset, editable):
                                rows = ""
                                for _k in range(UEF_ROWS):
                                    _ix = idx_start + _k
                                    if _k < len(subset):
                                        _rv = _h_u.escape(_u_rolls[_ix])
                                        _cls = "" if (_rv.isdigit() or not _rv) else " class='l'"
                                        if editable:
                                            _cells = f"<td class='ed' data-i='{_ix}'>{_h_u.escape(_u_marks[_ix])}</td><td class='wd'></td>"
                                        else:
                                            _cells = "<td></td><td></td>"
                                        rows += f"<tr><td class='b'>{_ix + 1}</td><td{_cls}>{_rv}</td>{_cells}</tr>"
                                    else:
                                        rows += f"<tr><td class='b'>{_ix + 1}</td><td>&nbsp;</td><td></td><td></td></tr>"
                                return (
                                    "<div class='blk'>"
                                    "<div class='meta'><div>Paper Code...................</div><div>Bundle No.....................</div></div>"
                                    "<div class='clg'>GOVT. K.R.G. POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)</div>"
                                    f"<div class='ir'><span>Examination :- <b class='h-exam'></b></span><span>{_u_right_span}</span></div>"
                                    "<div class='ir'><span>Subject: <b class='h-subj'></b></span><span>Paper: <b class='h-paper'></b></span></div>"
                                    "<div class='ir'><span>Maximum Marks: <b class='h-max'></b></span><span>Min Pass Marks: <b class='h-min'></b></span></div>"
                                    "<div class='fl'>FOIL</div>"
                                    "<table><colgroup><col style='width:15%'><col style='width:35%'><col style='width:20%'><col style='width:30%'></colgroup>"
                                    "<thead>"
                                    "<tr><th colspan='2'>1</th><th colspan='2'>2</th></tr>"
                                    f"<tr><th rowspan='2'>Code No.</th><th rowspan='2'>{_u_roll_hdr}</th><th colspan='2'>Marks Obtained</th></tr>"
                                    "<tr><th>In Fig</th><th>In Words</th></tr>"
                                    "</thead>"
                                    f"<tbody>{rows}</tbody></table>"
                                    "<div class='note'><b>Note:</b> Roll Number and Marks awarded to the candidate may be entered under respective columns very carefully. Marks and Roll Number should be legible.</div>"
                                    "<div class='sg'><div>Signature of Examiner........................................................</div>"
                                    "<div>Name of Examiner...........................................................</div>"
                                    "<div style='display:flex;justify-content:space-between;margin-top:3px;'><span>Place............................................</span>"
                                    "<span style='font-size:9px;'>Date: ____/____/________</span></div></div>"
                                    "</div>"
                                )

                            _u_pages_n = max(1, _math_u.ceil(_u_total_n / (UEF_ROWS * 2)))
                            _u_half = _u_pages_n * UEF_ROWS
                            _u_left, _u_right = records_list[0:_u_half], records_list[_u_half:]
                            _u_pages, _u_blank_pages = "", ""
                            for _p in range(_u_pages_n):
                                _ls, _rs = _p * UEF_ROWS, _u_half + _p * UEF_ROWS
                                _lc, _rc = _u_left[_p * UEF_ROWS:(_p + 1) * UEF_ROWS], _u_right[_p * UEF_ROWS:(_p + 1) * UEF_ROWS]
                                _u_pages += "<div class='pg'>" + _u_block(_ls, _lc, True) + _u_block(_rs, _rc, True) + "</div>"
                                _u_blank_pages += "<div class='pg'>" + _u_block(_ls, _lc, False) + _u_block(_rs, _rc, False) + "</div>"

                            _u_css = """body { font-family: Arial, sans-serif; margin: 8px; background:#f0f2f5; color:#000; }
                        .bar { text-align:right; margin-bottom:8px; background:#fff; padding:6px; }
                        .bar button { padding:6px 14px; font-weight:bold; cursor:pointer; margin-left:6px; }
                        .bar #modeLbl { font-size:12px; font-weight:bold; margin-right:8px; }
                        #statusLbl { font-size:12px; font-weight:bold; margin-right:8px; color:#1b5e20; }
                        .pg { box-sizing:border-box; width:210mm; max-width:100%; margin:0 auto 18px auto; padding:10mm; background:#fff; display:flex; justify-content:space-between; gap:3%; page-break-after:always; box-shadow:0 2px 8px rgba(0,0,0,.15); }
                        .blk { width:48.5%; border:1px solid #000; padding:10px; box-sizing:border-box; display:flex; flex-direction:column; background:#fff; }
                        .meta { display:flex; flex-direction:column; align-items:flex-end; font-size:11px; font-weight:bold; margin-bottom:5px; }
                        .clg { text-align:center; border-top:1.5px solid #000; border-bottom:1.5px solid #000; padding:6px 0; margin:5px 0 8px 0; font-size:14px; font-weight:bold; }
                        .ir { display:flex; justify-content:space-between; gap:6px; font-size:11px; font-weight:bold; border-bottom:1px solid #000; padding-bottom:4px; margin-bottom:4px; }
                        .fl { text-align:center; font-weight:bold; font-size:12px; margin-bottom:5px; letter-spacing:2px; }
                        table { width:100%; border-collapse:collapse; table-layout:fixed; font-family:__FF__; font-size:__FS10__px; margin-bottom:8px; }
                        th, td { border:1px solid #000; padding:3px 2px; text-align:center; overflow:hidden; }
                        td.b { font-weight:bold; }
                        td.l { text-align:left; padding-left:5px; white-space:nowrap; text-overflow:ellipsis; font-size:__FS9__px; }
                        td.ed { height:20px; font-weight:bold; color:#0b3d91; }
                        td.wd { font-size:__FS8__px; text-align:left; padding-left:4px; }
                        td.ab { color:#d00; }
                        td.low { color:#d00 !important; background:#ffd6d6; font-weight:bold; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
                        body.entry td.ed { outline:1px dashed #c9a400; outline-offset:-2px; background:#fffde7; }
                        body.entry td.ed:focus { outline:2px solid #0b57d0; }
                        .note { border:1px solid #000; padding:5px; font-size:9px; line-height:1.2; margin-bottom:10px; text-align:justify; }
                        .sg { font-size:10px; line-height:1.6; font-weight:bold; }
                        #blankSet { display:none; }
                        body.blankmode #blankSet { display:block; }
                        body.blankmode #marksSet { display:none; }
                        @page { size:A4 portrait; margin:8mm; }
                        @media print { .bar { display:none; } body { margin:0; background:#fff; } .pg { width:100%; padding:0; margin:0; box-shadow:none; } }"""
                            _u_css = (_u_css.replace("__FF__", str(p7_ff)).replace("__FS10__", str(_p7fs(10)))
                                      .replace("__FS9__", str(_p7fs(9))).replace("__FS8__", str(_p7fs(8))))
                            _u_data_sig = _hl_u.md5(("|".join(_u_apps) + "##" + _u_scope_key.upper() + "##" + _u_cce + "##" + _cce_norm_paper(_u_paper_key)).encode("utf-8")).hexdigest()[:12]
                            _u_dom_sig = _hl_u.md5((_u_css + _u_pages + _u_blank_pages).encode("utf-8")).hexdigest()[:12]
                            _u_can_edit = role in ["full_admin", "p7_role"]
                            _u_hdr = {"exam": _u_cce, "subject": _u_subject, "paper": _u_paper_label, "minpass": _u_min_show}

                            _u_comp = _p7_get_foil_component_uef()
                            if _u_comp is None:
                                st.error("⚠️ Foil component बन नहीं पाया (फ़ाइल लिखने की अनुमति नहीं)। कृपया सुनिश्चित करें कि app वाला folder writable है।")
                            else:
                                _u_fill = st.session_state.get("p7_uef_fill")
                                _u_ret = _u_comp(
                                    css=_u_css, marks_html=_u_pages, blank_html=_u_blank_pages, hdr=_u_hdr, total=int(_u_total_n),
                                    data_sig=_u_data_sig, dom_sig=_u_dom_sig, can_save=bool(_u_can_edit and _u_paper_key),
                                    status=st.session_state.get("p7_uef_status", ""),
                                    fill=(_u_fill if (_u_fill or {}).get("sig") == _u_data_sig else None),
                                    key="p7_uef_foil_component", default=None
                                )
                                # 📤 Image upload se aaya hua data -> OCR -> cells me bharne ke liye wapas bhejo
                                if isinstance(_u_ret, dict) and _u_ret.get("action") == "ocr" and _u_can_edit:
                                    _u_nonce_o = str(_u_ret.get("nonce"))
                                    if st.session_state.get("p7_uef_last_ocr_nonce") != _u_nonce_o:
                                        st.session_state["p7_uef_last_ocr_nonce"] = _u_nonce_o
                                        if _u_ret.get("sig") != _u_data_sig:
                                            st.session_state["p7_uef_status"] = "⚠️ List बदल गई थी, दोबारा Upload करें"
                                            st.rerun()
                                        else:
                                            with st.spinner("🔍 Image से numbers पढ़े जा रहे हैं..."):
                                                _u_ocr_rows, _u_ocr_err = _p7_uef_ocr_image(_u_ret.get("image"))
                                            if _u_ocr_err:
                                                st.session_state["p7_uef_status"] = "❌ Upload fail"
                                                st.session_state["p7_uef_err"] = _u_ocr_err
                                                st.rerun()
                                            else:
                                                _u_nr = lambda v: _re_u.sub(r"\s+", "", str(v)).lower()
                                                _u_by_roll, _u_by_sno = {}, {}
                                                for _o in _u_ocr_rows:
                                                    if not isinstance(_o, dict):
                                                        continue
                                                    if _u_nr(_o.get("roll", "")):
                                                        _u_by_roll.setdefault(_u_nr(_o.get("roll", "")), _o)
                                                    if _u_nr(_o.get("s_no", "")):
                                                        _u_by_sno.setdefault(_u_nr(_o.get("s_no", "")), _o)
                                                _u_fill_marks, _u_hit = [], 0
                                                for _i in range(_u_total_n):
                                                    _o = _u_by_roll.get(_u_nr(_u_rolls[_i])) if _u_nr(_u_rolls[_i]) else None
                                                    if _o is None:
                                                        _o = _u_by_sno.get(str(_i + 1))
                                                    _mv = ""
                                                    if _o is not None:
                                                        _u_hit += 1
                                                        _cv = _u_norm(_o.get("marks", ""))
                                                        if _u_valid(_cv):
                                                            _mv = _cv
                                                    _u_fill_marks.append(_mv)
                                                _u_filled_n = sum(1 for _v in _u_fill_marks if _v != "")
                                                _u_msg_o = f"✅ Image se {_u_hit}/{_u_total_n} students के {_u_filled_n} numbers भरे — जाँचकर 💾 Save करें"
                                                st.session_state["p7_uef_fill"] = {"nonce": _u_nonce_o, "sig": _u_data_sig, "marks": _u_fill_marks, "msg": _u_msg_o}
                                                st.session_state["p7_uef_status"] = ""
                                                st.rerun()
                                # 💾 "Save to Database" -> Marks Database (Paper + Semester ke hisab se; sirf chuna hua CCE-1/2/3 badalta hai)
                                if isinstance(_u_ret, dict) and _u_ret.get("action") == "save" and _u_can_edit:
                                    _u_nonce = str(_u_ret.get("nonce"))
                                    if st.session_state.get("p7_uef_last_nonce") != _u_nonce:
                                        st.session_state["p7_uef_last_nonce"] = _u_nonce
                                        _u_mk = _u_ret.get("marks") or []
                                        if not _u_paper_key:
                                            st.session_state["p7_uef_status"] = "⚠️ Paper चुनें"
                                            st.warning("⚠️ Paper चुनें/लिखें, फिर Save करें।")
                                        elif _u_ret.get("sig") != _u_data_sig or len(_u_mk) != _u_total_n:
                                            st.session_state["p7_uef_status"] = "⚠️ List बदल गई थी, दोबारा Save करें"
                                            st.warning("⚠️ फ़ॉयल की list और अभी चुने Filters की list अलग हैं। कृपया पेज को ताज़ा करके दोबारा Save करें।")
                                        else:
                                            try:
                                                _u_fresh = cce_marks_index(cce_marks_load())
                                                _u_upd, _u_bad, _u_nomatch, _u_stu = [], [], 0, 0
                                                for _i, _val in enumerate(_u_mk):
                                                    _val = _u_norm(_val)
                                                    if not _u_valid(_val):
                                                        _u_bad.append(str(_i + 1))
                                                        continue
                                                    if not _u_apps[_i]:
                                                        _u_nomatch += 1
                                                        continue
                                                    _trip = list(_u_fresh.get(_cce_key(_u_apps[_i], _u_scope_key, _u_paper_key), ["", "", ""]))
                                                    _trip = (_trip + ["", "", ""])[:3]
                                                    _trip[_u_cidx] = _val
                                                    _u_stu += 1
                                                    _u_upd.append({
                                                        "app": _u_apps[_i], "scope": _u_scope_key, "paper": _u_paper_key,
                                                        "exam": cce_exam_name(selected_subject, chosen_option, records_list),
                                                        "name": _u_clean(records_list[_i].get("Student Name", "")),
                                                        "roll": _u_clean(records_list[_i].get("_orig_roll", "")),
                                                        "vals": _trip, "total": _u_total(_trip),
                                                    })
                                                cce_marks_save(_u_upd, roster={"exam": cce_exam_name(selected_subject, chosen_option, records_list), "scope": _u_scope_key, "rows": cce_roster_from_records(records_list)})
                                                _u_msg = f"🎉 '{_u_scope_key}' · {_u_paper_label} · {_u_cce} के {_u_stu} छात्रों के marks Marks Database में सेव हो गए।"
                                                if _u_nomatch:
                                                    _u_msg += f" ({_u_nomatch} रिकॉर्ड्स का Application Number खाली था, वे छोड़ दिए गए।)"
                                                if _u_bad:
                                                    _u_msg += " ⚠️ नंबर/AB के अलावा कुछ और लिखा होने से ये Code No. सेव नहीं हुए: " + ", ".join(_u_bad)
                                                st.session_state["p7_uef_status"] = f"✅ {_u_stu} saved"
                                                st.session_state["p7_uef_flash"] = _u_msg
                                                st.rerun()
                                            except Exception as _u_err:
                                                st.session_state["p7_uef_status"] = "❌ Save नहीं हुआ"
                                                st.error(f"Marks सेव करने में तकनीकी समस्या: {_u_err}")

                        # --- फ़ॉर्मेट 2: DETAILED MARKS VIEW (Display Fixed विथ Iframe) ---
                        elif foil_format_type == "CCE Mark Entry (Detailed Marks View)":
                            f2_rows_per_page = 35
                            f2_total_pages = max(1, -(-len(records_list) // f2_rows_per_page))
                            f2_pages_html = ""
                            for _pi, _ps in enumerate(range(0, len(records_list), f2_rows_per_page), start=1):
                                _chunk = records_list[_ps:_ps + f2_rows_per_page]
                                f2_pages_html += f"""
                                <div class="wrapper">
                                    <div class="title">GOVT. K.R.G. POST-GRADUATE (AUTO.) COLLEGE, GWALIOR (M.P.)</div>
                                    <div class="meta-row">
                                        <span>Examination: CCE</span>
                                        <span>SCOPE: {chosen_option.upper()} ({target_db_year.upper()})</span>
                                    </div>
                                    <div class="sub-row">Subject: {selected_subject.upper()}</div>
                                    <table>
                                        <thead>
                                            <tr>
                                                <th style="width: 10%;">Code No.</th>
                                                <th style="width: 20%;">Roll Number</th>
                                                <th style="width: 15%;">CCE Marks</th>
                                                <th style="width: 15%;">Attendance</th>
                                                <th style="width: 40%;">In Words</th>
                                            </tr>
                                        </thead>
                                        <tbody>"""
                                for _j, row in enumerate(_chunk):
                                    idx = _ps + _j
                                    tot = str(row.get("CCE Marks Obtained", "")).strip()
                                    att = str(row.get("CCE Attendance Status", "")).strip()
                                    f2_pages_html += f"""
                                            <tr>
                                                <td style="font-weight: bold;">{idx + 1}</td>
                                                <td style="font-size: {_p7fs(13)}px;">{row.get("Roll No.", "")}</td>
                                                <td style="font-weight: bold; color: blue;">{tot if tot else "&nbsp;"}</td>
                                                <td>{att if att else "&nbsp;"}</td>
                                                <td style="text-align: left; padding-left: 10px;">{num_to_words(tot) if tot else ""}</td>
                                            </tr>"""
                                f2_pages_html += f"""
                                        </tbody>
                                    </table>
                                    <div class="pgno">Page {_pi} of {f2_total_pages}</div>
                                </div>"""
                            mark_entry_html = f"""
                            <html>
                            <head>
                                <meta charset="utf-8">
                                <style>
                                    body {{ font-family: Arial, sans-serif; margin: 10px; background-color: #fff; color: #000; }}
                                    .bar {{ text-align: right; margin-bottom: 8px; }}
                                    .bar button {{ padding: 6px 14px; font-weight: bold; cursor: pointer; }}
                                    .wrapper {{ width: 100%; max-width: 850px; margin: 0 auto 20px auto; border: 1px solid #000; padding: 15px; box-sizing: border-box; page-break-after: always; }}
                                    .wrapper:last-child {{ page-break-after: auto; }}
                                    .title {{ text-align: center; border-bottom: 1px solid #000; padding-bottom: 5px; margin-bottom: 5px; font-weight: bold; font-size: 14px; }}
                                    .meta-row {{ display: flex; justify-content: space-between; font-size: 12px; font-weight: bold; padding: 3px 0; }}
                                    .sub-row {{ font-size: 12px; font-weight: bold; padding: 3px 0; border-bottom: 1px solid #000; margin-bottom: 8px; }}
                                    table {{ width: 100%; border-collapse: collapse; font-size: {_p7fs(12)}px; font-family: {p7_ff}; text-align: center; }}
                                    th, td {{ border: 1px solid #000; padding: 5px; }}
                                    th {{ background-color: #f2f2f2; font-weight: bold; }}
                                    .pgno {{ text-align: center; font-size: 11px; font-weight: bold; margin-top: 8px; }}
                                    @page {{ size: A4; margin: 10mm; }}
                                    @media print {{ .bar {{ display: none; }} body {{ margin: 0; }} .wrapper {{ margin: 0 auto; }} }}
                                </style>
                            </head>
                            <body>
                                <div class="bar"><button onclick="window.print()">🖨️ Print</button></div>
                                {f2_pages_html}
                            </body>
                            </html>
                            """
                            st.components.v1.html(_p7_pdf_inject(mark_entry_html), height=650, scrolling=True)

                        # --- फ़ॉर्मेट 3: MULTI-PAPER ASSESSMENT LIST (Display Fixed विथ Iframe) ---
                        elif foil_format_type == "CCE List (Internal Evaluation - Multi Paper)":
                            f3_rows_per_page = 30
                            f3_total_pages = max(1, -(-len(records_list) // f3_rows_per_page))
                            f3_pages_html = ""
                            for _pi, _ps in enumerate(range(0, len(records_list), f3_rows_per_page), start=1):
                                _chunk = records_list[_ps:_ps + f3_rows_per_page]
                                f3_pages_html += f"""
                                <div class="wrapper">
                                    <div class="center-txt">GOVT. K.R.G. POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)</div>
                                    <div class="center-txt" style="font-size: 13px;">Scope: {chosen_option.upper()} | Mapped Year: {target_db_year}</div>
                                    <div class="border-bottom">CCE List (Internal Evaluation Master Log)</div>
                                    <table>
                                        <thead>
                                            <tr style="font-weight: bold;">
                                                <th style="width: 8%;">S. No.</th>
                                                <th style="width: 16%;">Roll No.</th>
                                                <th style="width: 24%; text-align: left;">Name</th>
                                                <th style="width: 24%; text-align: left;">Father Name</th>
                                                <th style="width: 14%;">CCE Obtained</th>
                                                <th style="width: 14%;">Status</th>
                                                <th style="width: 14%;">Sign</th>
                                            </tr>
                                        </thead>
                                        <tbody>"""
                                for _j, row in enumerate(_chunk):
                                    idx = _ps + _j
                                    s_name = str(row.get("Student Name", "")).upper()
                                    f_name = str(row.get("Father Name", "")).upper()
                                    cce_live = str(row.get("CCE Marks Obtained", "")).strip()
                                    att_live = str(row.get("CCE Attendance Status", "")).strip()
                                    f3_pages_html += f"""
                                            <tr>
                                                <td style="font-weight: bold;">{idx + 1}</td>
                                                <td>{row.get("_orig_roll", "")}</td>
                                                <td style="text-align: left;">{s_name}</td>
                                                <td style="text-align: left;">{f_name}</td>
                                                <td style="font-weight: bold; color: blue;">{cce_live if cce_live else "&nbsp;"}</td>
                                                <td>{att_live if att_live else "&nbsp;"}</td>
                                                <td>&nbsp;</td>
                                            </tr>"""
                                f3_pages_html += f"""
                                        </tbody>
                                    </table>
                                    <div class="pgno">Page {_pi} of {f3_total_pages}</div>
                                </div>"""
                            multi_paper_html = f"""
                            <html>
                            <head>
                                <meta charset="utf-8">
                                <style>
                                    body {{ font-family: Arial, sans-serif; margin: 10px; background-color: #fff; color: #000; }}
                                    .bar {{ text-align: right; margin-bottom: 8px; }}
                                    .bar button {{ padding: 6px 14px; font-weight: bold; cursor: pointer; }}
                                    .wrapper {{ width: 100%; max-width: 950px; margin: 0 auto 20px auto; border: 1px solid #000; padding: 15px; box-sizing: border-box; page-break-after: always; }}
                                    .wrapper:last-child {{ page-break-after: auto; }}
                                    .center-txt {{ text-align: center; font-weight: bold; font-size: 14px; margin-bottom: 4px; }}
                                    .border-bottom {{ text-align: center; font-weight: bold; font-size: 13px; margin-bottom: 4px; border-bottom: 1px solid #000; padding-bottom: 5px; }}
                                    table {{ width: 100%; border-collapse: collapse; font-size: {_p7fs(12)}px; font-family: {p7_ff}; text-align: center; table-layout: fixed; }}
                                    th, td {{ border: 1px solid #000; padding: 5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
                                    th {{ background-color: #f2f2f2; font-weight: bold; }}
                                    .pgno {{ text-align: center; font-size: 11px; font-weight: bold; margin-top: 8px; }}
                                    @page {{ size: A4; margin: 10mm; }}
                                    @media print {{ .bar {{ display: none; }} body {{ margin: 0; }} .wrapper {{ margin: 0 auto; }} }}
                                </style>
                            </head>
                            <body>
                                <div class="bar"><button onclick="window.print()">🖨️ Print</button></div>
                                {f3_pages_html}
                            </body>
                            </html>
                            """
                            st.components.v1.html(_p7_pdf_inject(multi_paper_html), height=650, scrolling=True)

                        # --- फ़ॉर्मेट 4: CCE LIST - SIGNATURE FORMAT (CCE-1..CCE-4 + TOTAL) ---
                        elif foil_format_type == "CCE List - Signature Format (CCE-1 to CCE-4 + Total)":
                            import html as _html_mod
                            _roman = {"1st Year": "I", "2nd Year": "II", "3rd Year": "III",
                                      "4th Year": "IV", "5th Year": "V", "6th Year": "VI"}
                            _yr_txt = _roman.get(str(target_db_year), str(target_db_year).upper())
                            _deg = ""
                            for _c in ("Degree", "Eligibility Name"):
                                if _c in foil_data_df.columns and not foil_data_df[_c].dropna().empty:
                                    _deg = str(foil_data_df[_c].dropna().astype(str).iloc[0]).strip()
                                    if _deg: break
                            _deg_in = p7_sig_class_line.strip().upper()
                            if not _deg_in:
                                _deg_in = _deg.upper()
                            if chosen_option != "All Years":
                                sig_class_line = f"{_deg_in} {_yr_txt} YEAR".strip()
                            else:
                                sig_class_line = _deg_in
                            if p7_sig_paper_line.strip():
                                sig_paper_line = p7_sig_paper_line.strip()
                            else:
                                _subj_txt = "" if selected_subject == "All Subjects" else selected_subject.upper()
                                _paper_kind = {
                                    "Branch": "MAJOR", "Minor Subjects": "MINOR", "MDC Subjects": "MDC",
                                    "Vocational Subjects": "VOCATIONAL", "PW/Ap/CE Subjects": "PW/Ap/CE Subjects"
                                }.get(selected_filter_column, "")
                                if _subj_txt:
                                    sig_paper_line = f"{_paper_kind} ( {_subj_txt} )".strip()
                                else:
                                    sig_paper_line = _paper_kind
                            sig_title_line = f"CCE LIST - {sig_paper_line}".strip(" -") if sig_paper_line else "CCE LIST"

                            sig_rows_per_page = 30
                            sig_max_each = "10"
                            sig_max_total = "30"
                            _esc = lambda v: _html_mod.escape(str(v if v is not None else "").strip())
                            _nan = lambda v: "" if str(v).strip().lower() == "nan" else _esc(v)

                            # Agar Roll No. column me data hai to Admission No. column nahi aayega
                            sig_has_roll = any(str(_r.get("_orig_roll", "")).strip() not in ("", "nan", "None") for _r in records_list)
                            sig_show_adm = not sig_has_roll
                            _adm_th = '<th rowspan="2" class="c-adm" style="width:11%;">Admission No.</th>' if sig_show_adm else ""
                            _name_w = "19%" if sig_show_adm else "25%"
                            _tbl_cls = "sg" if sig_show_adm else "sg noadm"

                            def _sig_table(chunk, start_idx, page_no, total_pages, sign=False):
                                # sign=True => Sign. List: TOTAL nahi, CCE columns chaude, rows double unchi
                                # Dono lists ki columns ki chaudai ek jaisi (marks list me TOTAL ke liye 6% nikalkar barabar ghataai gayi)
                                _b_sno, _b_adm, _b_roll, _b_nm = 4.0, 9.0, 9.0, 14.0
                                _b_cce = 12.5 if sig_show_adm else 14.75
                                _tot_w = 6.0
                                _k = 100.0 / (100.0 + _tot_w)
                                _pc = lambda v: f"{round(v, 2)}%"
                                if sign:
                                    _w_sno, _w_adm, _w_roll, _w_nm = _pc(_b_sno), _pc(_b_adm), _pc(_b_roll), _pc(_b_nm)
                                    _w_cce = _pc(_b_cce)
                                    _grp_txt = "SIGNATURE"
                                    _tot_th = ""
                                    _cls = "page pg-sign"
                                else:
                                    _w_sno, _w_adm, _w_roll, _w_nm = _pc(_b_sno * _k), _pc(_b_adm * _k), _pc(_b_roll * _k), _pc(_b_nm * _k)
                                    _w_cce = _pc(_b_cce * _k)
                                    _grp_txt = "MARKS"
                                    _tot_th = f'<th rowspan="2" class="c-tot" style="width:{_pc(_tot_w * _k)};">TOTAL<br>({sig_max_total})</th>'
                                    _cls = "page pg-marks"
                                _adm_head = f'<th rowspan="2" style="width:{_w_adm};">Admission No.</th>' if sig_show_adm else ""
                                _cce_head = "".join(
                                    f'<th style="width:{_w_cce};">CCE-{k}<br>({sig_max_each})</th>' for k in (1, 2, 3, 4)
                                )
                                t = f"""
                                <div class="{_cls}">
                                <div class="c1">GOVT. KAMLARAJA GIRLS POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)</div>
                                <div class="c2">{_esc(sig_class_line)}</div>
                                <div class="c2">{_esc(sig_title_line)}</div>
                                <table class="sg">
                                  <thead>
                                    <tr>
                                      <th rowspan="2" style="width:{_w_sno};">S. No.</th>
                                      {_adm_head}
                                      <th rowspan="2" style="width:{_w_roll};">Roll No.</th>
                                      <th rowspan="2" style="width:{_w_nm};">Student Name</th>
                                      <th rowspan="2" style="width:{_w_nm};">Father Name</th>
                                      <th colspan="4">{_grp_txt}</th>
                                      {_tot_th}
                                    </tr>
                                    <tr>
                                      {_cce_head}
                                    </tr>
                                  </thead>
                                  <tbody>"""
                                for j, r in enumerate(chunk):
                                    adm_td = f"<td>{_nan(r.get('Admission Application Number', ''))}</td>" if sig_show_adm else ""
                                    if sign:
                                        _blank_cells = '<td></td><td></td><td></td><td></td>'
                                    else:
                                        _blank_cells = '<td class="ed"></td><td class="ed"></td><td class="ed"></td><td class="ed"></td><td class="tot"></td>'
                                    t += f"""
                                    <tr>
                                      <td>{start_idx + j + 1}</td>
                                      {adm_td}
                                      <td>{_nan(r.get("_orig_roll", ""))}</td>
                                      <td class="l">{_nan(r.get("Student Name", ""))}</td>
                                      <td class="l">{_nan(r.get("Father Name", ""))}</td>
                                      {_blank_cells}
                                    </tr>"""
                                t += f"""
                                  </tbody>
                                </table>
                                <div class="pgno">Page {page_no} of {total_pages}</div>
                                </div>"""
                                return t

                            sig_pages_html = ""
                            _sig_total_pages = max(1, -(-len(records_list) // sig_rows_per_page))
                            for _pi, _ps in enumerate(range(0, len(records_list), sig_rows_per_page), start=1):
                                sig_pages_html += _sig_table(records_list[_ps:_ps + sig_rows_per_page], _ps, _pi, _sig_total_pages)

                            # 📝 Sign. List pages: rows double unchi hone se ek page par kam rows (14)
                            sign_rows_per_page = 14
                            sign_pages_html = ""
                            _sign_total_pages = max(1, -(-len(records_list) // sign_rows_per_page))
                            for _pi, _ps in enumerate(range(0, len(records_list), sign_rows_per_page), start=1):
                                sign_pages_html += _sig_table(records_list[_ps:_ps + sign_rows_per_page], _ps, _pi, _sign_total_pages, sign=True)

                            sig_full_html = f"""
                            <html>
                            <head>
                              <meta charset="utf-8">
                              <style>
                                body {{ font-family: Arial, sans-serif; margin: 8px; background:#fff; color:#000; }}
                                .bar {{ text-align:right; margin-bottom:8px; }}
                                .bar button {{ padding:6px 14px; font-weight:bold; cursor:pointer; margin-left:6px; }}
                                .bar #modeLbl {{ font-size:12px; font-weight:bold; margin-right:8px; }}
                                body.entry td.ed {{ background:#fffbe0; outline:1px dashed #c9a400; outline-offset:-2px; }}
                                body.entry td.ed:focus {{ background:#fff3b0; outline:2px solid #0b57d0; }}
                                td.tot {{ font-weight:bold; }}
                                /* 📝 Sign. List: alag pages — marks wale aur sign wale sets me se ek hi dikhta hai */
                                #signSet {{ display:none; }}
                                body.signmode #signSet {{ display:block; }}
                                body.signmode #marksSet {{ display:none; }}
                                .pg-sign td {{ height:50px; }}
                                .page {{ max-width: 900px; margin: 0 auto 20px auto; }}
                                .page + .page {{ page-break-before: always; }}
                                .c1 {{ text-align:center; font-weight:bold; font-size:15px; }}
                                .c2 {{ text-align:center; font-weight:bold; font-size:13px; margin-top:3px; }}
                                table {{ width:100%; border-collapse:collapse; margin-top:8px; font-size:{_p7fs(11)}px; font-family:{p7_ff}; text-align:center; table-layout:fixed; }}
                                th, td {{ border:1px solid #000; padding:4px 3px; height:20px; overflow:hidden; word-wrap:break-word; }}
                                th {{ font-weight:bold; }}
                                td.l {{ text-align:left; }}
                                .pgno {{ text-align:center; font-size:11px; font-weight:bold; margin-top:8px; }}
                                @page {{ size: A4; margin: 10mm; }}
                                @media print {{ .bar {{ display:none; }} body {{ margin:0; }} .page {{ margin:0; }} }}
                              </style>
                            </head>
                            <body>
                              <div class="bar">
                                <span id="modeLbl">Mode: 🖨️ Print Ready</span>
                                <button id="modeBtn" type="button">✏️ Data Entry Mode</button>
                                <button id="signBtn" type="button">📝 Sign. List</button>
                                <button type="button" onclick="window.print()">🖨️ Print</button>
                              </div>
                              <div id="marksSet">{sig_pages_html}</div>
                              <div id="signSet">{sign_pages_html}</div>
                              <script>
                                var cells = Array.prototype.slice.call(document.querySelectorAll('td.ed'));
                                var btn = document.getElementById('modeBtn');
                                var lbl = document.getElementById('modeLbl');
                                var editing = false;
                                var signing = false;
                                var signBtn = document.getElementById('signBtn');
                                function setSign(on) {{
                                  if (on && editing) {{ setMode(false); }}
                                  signing = on;
                                  document.body.classList.toggle('signmode', on);
                                  signBtn.textContent = on ? '↩️ Marks List (वापस)' : '📝 Sign. List';
                                  btn.disabled = on;
                                  lbl.textContent = on ? 'Mode: 📝 Sign. List' : 'Mode: 🖨️ Print Ready';
                                }}
                                signBtn.addEventListener('click', function() {{ setSign(!signing); }});
                                  function normMark(t) {{ t = (t || '').trim(); if (/^a(b)?$/i.test(t)) {{ return 'AB'; }} if (/^[0-9]+([.][0-9]+)?$/.test(t)) {{ var r = Math.floor(parseFloat(t) + 0.5); return (r < 10 ? '0' : '') + r; }} return t; }}
                                  function normCell(td) {{ var o = td.textContent || ''; var n = normMark(o); if (n !== o) {{ td.textContent = n; }} return n; }}
                                function setMode(on) {{
                                  editing = on;
                                  cells.forEach(function(td) {{ td.contentEditable = on ? 'true' : 'false'; }});
                                  if (!on) {{ cells.forEach(function(td) {{ normCell(td); }}); cells.forEach(function(td) {{ calcTotal(td.parentElement); }}); }}
                                  document.body.classList.toggle('entry', on);
                                  btn.textContent = on ? '✅ Done (Print ke liye)' : '✏️ Data Entry Mode';
                                  lbl.textContent = on ? 'Mode: ✏️ Data Entry' : 'Mode: 🖨️ Print Ready';
                                  if (on && cells.length) {{ cells[0].focus(); }}
                                }}
                                btn.addEventListener('click', function() {{ setMode(!editing); }});
                                cells.forEach(function(td, i) {{
                                  td.addEventListener('keydown', function(e) {{
                                    if (e.key === 'Enter') {{
                                      e.preventDefault();
                                      var nxt = cells[i + 4];   // ek row neeche, usi column me
                                      if (nxt) {{ nxt.focus(); }}
                                    }}
                                  }});
                                  td.addEventListener('input', function() {{ calcTotal(td.parentElement); }});
                                  td.addEventListener('blur', function() {{ normCell(td); calcTotal(td.parentElement); }});
                                }});
                                // TOTAL = CCE-1..CCE-4 me se sabse zyada 3 marks ka jod (khud nikalta hai)
                                function calcTotal(tr) {{
                                  var eds = tr.querySelectorAll('td.ed');
                                  var tot = tr.querySelector('td.tot');
                                  var nums = [];
                                  eds.forEach(function(c) {{
                                    var v = parseFloat((c.textContent || '').trim());
                                    if (!isNaN(v)) {{ nums.push(v); }}
                                  }});
                                  if (!nums.length) {{ tot.textContent = ''; return; }}
                                  nums.sort(function(a, b) {{ return b - a; }});
                                  var sum = nums.slice(0, 3).reduce(function(a, b) {{ return a + b; }}, 0);
                                  tot.textContent = String(Math.round(sum * 100) / 100);
                                }}
                                window.addEventListener('beforeprint', function() {{ if (editing) {{ setMode(false); }} }});
                              </script>
                            </body>
                            </html>
                            """
                            st.components.v1.html(_p7_pdf_inject(sig_full_html), height=650, scrolling=True)                

                        # --- फ़ॉर्मेट 5: CCE FOIL - CODE NO. FORMAT (CCE-I, CCE-II, CCE-III + Total + In Words) ---
                        elif foil_format_type == "CCE Foil - Code No. Format (CCE-I, II, III + Total + In Words)":
                            import html as _html_f5
                            import re as _re_f5
                            if not records_list:
                                st.warning("⚠️ चुने गए Filters से कोई record नहीं मिला।")
                            else:
                                F5_ROWS_PER_PAGE = 35        # ✏️ एक पेज पर कितनी rows
                                F5_PREFILL = ""              # ✏️ Total/In Words शुरू में खाली रहते हैं (यहाँ कुछ लिखने पर शुरू से वही दिखेगा)
                                F5_TOPN = 2                  # ✏️ CCE-I/II/III में से सबसे ज़्यादा कितने marks green होंगे और Total में जुड़ेंगे
                                F5_SIGN_ROWS_PER_PAGE = 14   # ✏️ Sign. List के एक पेज पर कितनी rows
                                import json as _json_f5
                                _f5_scope = ""
                                if chosen_option != "All Years":
                                    _f5_scope = _re_f5.sub(r"(?i)\bsem\.?", "Semester", str(chosen_option).strip())
                                    _f5_scope = _re_f5.sub(r"(?i)\byear\b", "Year", _f5_scope)
                                # Examination line = chuna hua Branch/Subject Filter + Semester/Year Scope (ek hi line me)
                                _f5_filter_txt = "" if selected_subject == "All Subjects" else str(selected_subject).strip()
                                _f5_exam = f"{_f5_filter_txt} {_f5_scope}".strip()
                                # Subject line = jo upar text box me likha gaya
                                _f5_subj_typed = _p7_subj_get(chosen_option, p7_f5_class_line) if p7_f5_class_line else ""
                                _f5_subject = (f"{p7_f5_class_line} ({_f5_subj_typed})" if (_f5_subj_typed and p7_f5_class_line) else (p7_f5_class_line or _f5_subj_typed))
                                _f5_exam_h = _html_f5.escape(_f5_exam)
                                _f5_subj_h = _html_f5.escape(_f5_subject)
                                _f5_fill = _html_f5.escape(F5_PREFILL)
                                _f5_fill_html = _f5_fill.replace("AB", "<span class='ab'>AB</span>")
                                _f5_nan = lambda v: "" if str(v).strip().lower() in ("nan", "none") else _html_f5.escape(str(v).strip())
                                # Format 1 jaisa: Roll No. column me Roll No. (ya Roll No. na ho to Student Name) data se aayega
                                _f5_has_names = any(
                                    not str(_r.get("Roll No.", "")).strip().isdigit()
                                    for _r in records_list if str(_r.get("Roll No.", "")).strip() not in ("", "nan", "None")
                                )
                                _f5_roll_hdr = "Roll No./ Student Name" if _f5_has_names else "Roll No."
                                _w_code, _w_roll, _w_cce, _w_tot, _w_wd = (9, 31, 11, 9, 18) if _f5_has_names else (11, 17, 13, 11, 22)
                                _f5_total = len(records_list)
                                # 🆕 Jab Roll No. ki jagah Name aa raha ho, tab Code No. ke right me "Unique ID" ka alag column judta hai
                                _f5_show_uid = bool(_f5_has_names)
                                _f5_uid_th = '<th rowspan="2">Unique ID</th>' if _f5_show_uid else ""
                                _f5_c_foil = 8 if _f5_show_uid else 7
                                _f5_c_one = 3 if _f5_show_uid else 2

                                # ==========================================================
                                # 💾 CCE-I / II / III MARKS — Database se bharte hain, yahin edit karke Save karein
                                # ==========================================================
                                for _c in ("CCE-I", "CCE-II", "CCE-III", "CCE Total"):
                                    if _c not in live_db.columns:
                                        live_db[_c] = ""
                                _f5_clean = lambda v: "" if str(v).strip().lower() in ("nan", "none") else str(v).strip()

                                def _f5_norm(v):
                                    return _cce_mark_fmt(v)

                                def _f5_valid(v):
                                    if v in ("", "AB"):
                                        return True
                                    try:
                                        float(v)
                                        return True
                                    except ValueError:
                                        return False

                                def _f5_calc_total(vals):
                                    # JS wale rule jaisa hi: teeno bhare ho tabhi; 2/3 AB => "2 AB"/"3 AB"; warna top-N ka jod
                                    if any(v == "" for v in vals):
                                        return ""
                                    _ab = sum(1 for v in vals if v == "AB")
                                    if _ab >= 2:
                                        return f"{_ab} AB"
                                    _nums = sorted([float(v) for v in vals if v != "AB"], reverse=True)[:int(F5_TOPN)]
                                    _t = round(sum(_nums), 2)
                                    return str(int(_t)) if _t == int(_t) else str(_t)

                                # Application Number se Database ki rows dhundhne ka lookup (Application Number pehle, phir Admission Application Number)
                                _f5_lk1, _f5_lk2 = {}, {}
                                for _col, _lk in (("Application Number", _f5_lk1), ("Admission Application Number", _f5_lk2)):
                                    if _col in live_db.columns:
                                        for _ix, _v in live_db[_col].astype(str).str.strip().items():
                                            if _v:
                                                _lk.setdefault(_v, []).append(_ix)
                                _f5_find = lambda app: _f5_lk1.get(app) or _f5_lk2.get(app) or []

                                # Subject-wise Marks Database se is Subject/Paper + Semester ke marks foil me bharo
                                import hashlib as _hashlib_f5
                                _f5_paper = str(p7_f5_class_line).strip()
                                _f5_scope_key = str(chosen_option).strip()
                                _f5_store_idx = cce_marks_index(cce_marks_load())
                                _f5_vals, _f5_apps = [], []
                                for _r in records_list:
                                    _app = _f5_clean(_r.get("Admission Application Number", ""))
                                    _f5_vals.append(
                                        [_f5_norm(_x) for _x in _f5_store_idx.get(_cce_key(_app, _f5_scope_key, _f5_paper), ["", "", ""])] if (_app and _f5_paper) else ["", "", ""]
                                    )
                                    _f5_apps.append(_app)
                                _f5_can_edit = role in ["full_admin", "p7_role"]
                                _f5_data_sig = _hashlib_f5.md5(("|".join(_f5_apps) + "##" + _f5_scope_key.upper() + "##" + _cce_norm_paper(_f5_paper)).encode("utf-8")).hexdigest()[:12]
                                if not _f5_paper:
                                    st.warning("⚠️ marks save karne ke liye upar 'Subject लिखें' box me Subject/Paper ka naam (जैसे: Hindi) ज़रूर लिखें — हर Subject के CCE marks अलग-अलग save होते हैं।")
                                if st.session_state.get("p7_f5_flash"):
                                    st.success(st.session_state.pop("p7_f5_flash"))

                                _f5_head = (
                                    '<div class="clg">GOVT. K.R.G. POST-GRADUATE (AUTO.) COLLEGE, GWALIOR (M.P.)</div>'
                                    f'<div class="meta" style="display:flex;justify-content:space-between;gap:12px;"><span><b>Examination:</b> {_f5_exam_h}</span><span><b>Session:</b> {_html_f5.escape(str(st.session_state.get("p7_session_pick", "")))}</span></div>'
                                    f'<div class="meta"><b>Subject:</b> {_f5_subj_h}</div>'
                                )

                                # 📄 Marks pages (Code No. foil)
                                f5_pages_html = ""
                                for _pstart in range(0, _f5_total, F5_ROWS_PER_PAGE):
                                    _rows_html = ""
                                    for _code in range(_pstart + 1, min(_pstart + F5_ROWS_PER_PAGE, _f5_total) + 1):
                                        _rv = _f5_nan(records_list[_code - 1].get("Roll No.", ""))
                                        _rcls = "" if (_rv.isdigit() or not _rv) else " class='l nm'"
                                        _uid_td = ""
                                        if _f5_show_uid:
                                            _uid_raw = records_list[_code - 1].get("Unique Id", records_list[_code - 1].get("Unique ID", ""))
                                            _uid_td = f"<td>{_f5_nan(_uid_raw)}</td>"
                                        _rows_html += (
                                            f"<tr><td class='b'>{_code}</td>{_uid_td}<td{_rcls}>{_rv}</td>"
                                            + "".join(f"<td class='ed'>{_html_f5.escape(_mv)}</td>" for _mv in _f5_vals[_code - 1])
                                            + f"<td class='f tot'>{_f5_fill_html}</td><td class='f wd'>{_f5_fill_html}</td></tr>"
                                        )
                                    f5_pages_html += f"""
                                    <div class="page">
                                      {_f5_head}
                                      <table>
                                        <thead>
                                          <tr><th colspan="{_f5_c_foil}" class="foil">FOIL</th></tr>
                                          <tr><th colspan="{_f5_c_one}">1</th><th colspan="5">2</th></tr>
                                          <tr>
                                            <th rowspan="2">Code No.</th>
                                            {_f5_uid_th}
                                            <th rowspan="2">{_f5_roll_hdr}</th>
                                            <th colspan="5">Marks Obtained</th>
                                          </tr>
                                          <tr>
                                            <th>CCE-I</th><th>CCE-II</th>
                                            <th>CCE-III</th><th>Total</th>
                                            <th>In Words</th>
                                          </tr>
                                        </thead>
                                        <tbody>{_rows_html}</tbody>
                                      </table>
                                      <div class="note">नोट: Total = CCE-I, CCE-II, CCE-III में से सबसे अधिक (Highest) {int(F5_TOPN)} अंकों का योग।</div>
                                    </div>
                                    """

                                # 📝 Sign. List pages (Code No. ke saath Roll No./Name/Father Name + Signature)
                                f5_sign_html = ""
                                for _pstart in range(0, _f5_total, F5_SIGN_ROWS_PER_PAGE):
                                    _srows = ""
                                    for _k, _r in enumerate(records_list[_pstart:_pstart + F5_SIGN_ROWS_PER_PAGE]):
                                        _srows += (
                                            f"<tr><td class='b'>{_pstart + _k + 1}</td>"
                                            f"<td>{_f5_nan(_r.get('_orig_roll', ''))}</td>"
                                            f"<td class='l'>{_f5_nan(_r.get('Student Name', ''))}</td>"
                                            f"<td class='l'>{_f5_nan(_r.get('Father Name', ''))}</td>"
                                            f"<td></td></tr>"
                                        )
                                    f5_sign_html += f"""
                                    <div class="page pg-sign">
                                      {_f5_head}
                                      <table>
                                        <thead>
                                          <tr><th colspan="5" class="foil">SIGNATURE LIST</th></tr>
                                          <tr>
                                            <th>Code No.</th><th>Roll No.</th>
                                            <th>Student Name</th><th>Father Name</th>
                                            <th>Signature</th>
                                          </tr>
                                        </thead>
                                        <tbody>{_srows}</tbody>
                                      </table>
                                    </div>
                                    """

                                _f5_css = """body { font-family: Arial, sans-serif; margin: 8px; background:#fff; color:#000; }
.bar { text-align:right; margin-bottom:8px; }
.bar button { padding:6px 14px; font-weight:bold; cursor:pointer; margin-left:6px; }
.bar #modeLbl { font-size:12px; font-weight:bold; margin-right:8px; }
.page { max-width: 760px; margin: 0 auto 20px auto; }
.page + .page { page-break-before: always; }
.clg { text-align:center; font-weight:bold; font-size:__FS12__px; border:1px solid #000; border-bottom:none; padding:4px; font-family:__FF__; }
.meta { font-size:__FS12__px; border:1px solid #000; border-bottom:none; padding:3px 4px; font-family:__FF__; }
table { width:100%; border-collapse:collapse; font-size:__FS10__px; font-family:__FF__; text-align:center; table-layout:auto; }
th, td { border:1px solid #000; padding:2px 6px; height:17px; white-space:nowrap; }
td.ed { min-width:48px; }
td.tot { min-width:40px; }
td.wd { min-width:110px; white-space:normal; }
th { font-weight:bold; }
th.foil { font-size:__FS12__px; letter-spacing:2px; }
td.b { font-weight:bold; }
td.l { text-align:left; }
td.nm { white-space:nowrap; padding-left:6px; }
.ab, td.ab { color:#e00000; font-weight:bold; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
td.f { font-size:__FS8__px; }
td.tot.has, td.wd.has { font-size:__FS10__px; font-weight:bold; }
td.hi { background:#92d050; -webkit-print-color-adjust:exact; print-color-adjust:exact; font-weight:bold; }
body.entry td.ed { outline:1px dashed #c9a400; outline-offset:-2px; }
body.entry td.ed:focus { outline:2px solid #0b57d0; }
#signSet { display:none; }
body.signmode #signSet { display:block; }
body.signmode #marksSet { display:none; }
.pg-sign td { height:50px; }
@page { size: A4; margin: 10mm; }
.note { display:none; }
@media print { .bar { display:none; } body { margin:0; } .page { margin:0; } .note { display:block; text-align:left; font-size:15px; font-weight:bold; color:#d00; -webkit-print-color-adjust:exact; print-color-adjust:exact; margin-top:6px; } }
#statusLbl { font-size:12px; font-weight:bold; margin-right:8px; color:#1b5e20; }"""
                                _f5_css = (
                                    _f5_css.replace("__FS12__", str(_p7fs(12))).replace("__FS10__", str(_p7fs(10)))
                                    .replace("__FS8__", str(_p7fs(8))).replace("__FF__", str(p7_ff))
                                )
                                _f5_dom_sig = _hashlib_f5.md5((_f5_css + f5_pages_html + f5_sign_html).encode("utf-8")).hexdigest()[:12]

                                _f5_comp = _p7_get_foil_component()
                                if _f5_comp is None:
                                    st.error("⚠️ Foil component बन नहीं पाया (फ़ाइल लिखने की अनुमति नहीं)। कृपया सुनिश्चित करें कि app वाला folder writable है।")
                                else:
                                    _f5_ret = _f5_comp(
                                        css=_f5_css, marks_html=f5_pages_html, sign_html=f5_sign_html,
                                        prefill_html=_f5_fill_html, topn=int(F5_TOPN), data_sig=_f5_data_sig,
                                        dom_sig=_f5_dom_sig, can_save=bool(_f5_can_edit and _f5_paper),
                                        status=st.session_state.get("p7_f5_status", ""),
                                        key="p7_f5_foil_component", default=None
                                    )
                                    # 💾 Foil ke "Save to Database" button se aaya hua data -> Master Database
                                    if isinstance(_f5_ret, dict) and _f5_ret.get("action") == "save" and _f5_can_edit:
                                        _nonce = str(_f5_ret.get("nonce"))
                                        if st.session_state.get("p7_f5_last_nonce") != _nonce:
                                            st.session_state["p7_f5_last_nonce"] = _nonce
                                            _mk = _f5_ret.get("marks") or []
                                            if _f5_ret.get("sig") != _f5_data_sig or len(_mk) != _f5_total:
                                                st.session_state["p7_f5_status"] = "⚠️ List बदल गई थी, दोबारा Save करें"
                                                st.warning("⚠️ फ़ॉयल की list और अभी चुने Filters की list अलग हैं। कृपया पेज को ताज़ा करके दोबारा Save करें।")
                                            else:
                                                try:
                                                    _saved_n, _bad, _nomatch = 0, [], 0
                                                    _upd = []
                                                    for _i, _row in enumerate(_mk):
                                                        _vals = [_f5_norm(_v) for _v in (list(_row) + ["", "", ""])[:3]]
                                                        if not all(_f5_valid(_v) for _v in _vals):
                                                            _bad.append(str(_i + 1))
                                                            continue
                                                        if not _f5_apps[_i]:
                                                            _nomatch += 1
                                                            continue
                                                        _upd.append({
                                                            "app": _f5_apps[_i], "scope": _f5_scope_key, "paper": _f5_paper,
                                                            "exam": _f5_exam,
                                                            "name": _f5_nan(records_list[_i].get("Student Name", "")),
                                                            "roll": _f5_nan(records_list[_i].get("_orig_roll", "")),
                                                            "vals": _vals, "total": _f5_calc_total(_vals),
                                                        })
                                                        _saved_n += 1
                                                    cce_marks_save(_upd, roster={"exam": _f5_exam, "scope": _f5_scope_key, "rows": cce_roster_from_records(records_list)})
                                                    _msg = f"🎉 '{_f5_paper}' ({_f5_scope_key}) के {_saved_n} छात्रों के CCE-I/II/III marks इस Subject के नाम से Marks Database में सेव हो गए (दूसरे Subjects के marks सुरक्षित हैं)।"
                                                    if _nomatch:
                                                        _msg += f" ({_nomatch} रिकॉर्ड्स का Application Number खाली था, वे छोड़ दिए गए।)"
                                                    if _bad:
                                                        _msg += " ⚠️ नंबर/AB के अलावा कुछ और लिखा होने से ये Code No. सेव नहीं हुए: " + ", ".join(_bad)
                                                    st.session_state["p7_f5_status"] = f"✅ {_saved_n} saved"
                                                    st.session_state["p7_f5_flash"] = _msg
                                                    st.rerun()
                                                except Exception as _f5_err:
                                                    st.session_state["p7_f5_status"] = "❌ Save नहीं हुआ"
                                                    st.error(f"Marks सेव करने में तकनीकी समस्या: {_f5_err}")

                        # --- फ़ॉर्मेट 6: CCE LIST (Internal Evaluation) — Paper-wise P-1..P-6 marks ---
                        elif foil_format_type == "CCE List - Paper-wise (P-1 to P-6)":
                            import html as _html_f6
                            import re as _re_f6
                            F6_ROWS_PER_PAGE = 35   # ✏️ ek page par kitni rows
                            F6_TOPN = 2             # ✏️ 3 CCE marks me se sabse zyada kitne jodkar Paper ka total banega
                            _f6_roman = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII", 9: "IX", 10: "X", 11: "XI", 12: "XII"}
                            _f6_scope, _f6_n = "", 6
                            if chosen_option != "All Years":
                                _f6_m = _re_f6.match(r"(?i)\s*(\d+)\s*(?:st|nd|rd|th)?\s*(sem|year)", str(chosen_option))
                                if _f6_m:
                                    _f6_num = int(_f6_m.group(1))
                                    _f6_kind = "Semester" if _f6_m.group(2).lower() == "sem" else "Year"
                                    _f6_scope = f"{_f6_roman.get(_f6_num, str(_f6_num))} {_f6_kind}"
                                    if _f6_kind == "Semester" and _f6_num >= 7:
                                        _f6_n = 5   # 7th Sem aur usse upar => P-1 se P-5
                                else:
                                    _f6_scope = str(chosen_option).strip()
                            _f6_filter_txt = "" if selected_subject == "All Subjects" else str(selected_subject).strip()
                            _f6_exam = _html_f6.escape(f"{_f6_filter_txt} {_f6_scope}".strip())
                            _f6_clean = lambda v: "" if str(v).strip().lower() in ("nan", "none") else str(v).strip()

                            def _f6_total(vals):
                                vals = [_f6_clean(v) for v in vals]
                                if any(v == "" for v in vals):
                                    return ""
                                _ab = sum(1 for v in vals if v.upper() == "AB")
                                if _ab >= 2:
                                    return f"{_ab} AB"
                                _nums = []
                                for v in vals:
                                    if v.upper() != "AB":
                                        try:
                                            _nums.append(float(v))
                                        except ValueError:
                                            pass
                                _t = round(sum(sorted(_nums, reverse=True)[:int(F6_TOPN)]), 2)
                                return str(int(_t)) if _t == int(_t) else str(_t)

                            _f6_idx = cce_marks_index(cce_marks_load())
                            _f6_scope_key = str(chosen_option).strip()
                            _f6_papers = [f"Paper {_k}" for _k in range(1, _f6_n + 1)]
                            _f6_cells = []
                            for _r in records_list:
                                _app = _f6_clean(_r.get("Admission Application Number", ""))
                                _row_cells = []
                                for _pn in _f6_papers:
                                    _vals = _f6_idx.get(_cce_key(_app, _f6_scope_key, _pn)) if _app else None
                                    _row_cells.append(_f6_total(_vals) if _vals else "")
                                _f6_cells.append(_row_cells)
                            st.caption("ℹ️ P-1..P-%d ke marks F5 me 'Paper 1..Paper %d' chunkar save kiye gaye CCE marks ka Total hain (sabse zyada %d marks ka jod)." % (_f6_n, _f6_n, F6_TOPN))

                            _f6_head = (
                                '<div class="clg">GOVT. K.R.G. POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)</div>'
                                f'<div class="exam" style="display:flex;justify-content:space-between;gap:12px;"><span><b>Examination:</b> {_f6_exam}</span><span><b>Session:</b> {_html_f6.escape(str(st.session_state.get("p7_session_pick", "")))}</span></div>'
                                '<div class="ttl">CCE List (Internal Evaluation)</div>'
                                '<div class="foil">FOIL</div>'
                            )
                            _f6_th = "".join(f"<th>P-{_k}</th>" for _k in range(1, _f6_n + 1))
                            _f6_total_rows = len(records_list)
                            # Fixed widths => Name / Father Name lambe hone par agli line me wrap honge
                            _f6_pw = round(33.0 / _f6_n, 2)
                            _f6_colgroup = (
                                "<colgroup><col style='width:6%'><col style='width:12%'><col style='width:21%'><col style='width:21%'>"
                                + "".join(f"<col style='width:{_f6_pw}%'>" for _ in range(_f6_n)) + "<col style='width:7%'></colgroup>"
                            )
                            # Agar kisi bhi student ka Roll No. khali hai (Unique ID dikhegi) to heading badal jaati hai
                            _f6_roll_hdr = "Roll No. / Unique ID" if any(
                                not _f6_clean(_r.get("_orig_roll", _r.get("Roll No.", ""))) for _r in records_list
                            ) else "Roll No."
                            _f6_pages = ""
                            for _ps in range(0, _f6_total_rows, F6_ROWS_PER_PAGE):
                                _rows = ""
                                for _i in range(_ps, min(_ps + F6_ROWS_PER_PAGE, _f6_total_rows)):
                                    _rec = records_list[_i]
                                    # Roll No. khali ho to uski jagah Unique ID aayegi (Roll No. ki jagah Student Name nahi)
                                    _roll = _f6_clean(_rec.get("_orig_roll", _rec.get("Roll No.", "")))
                                    if not _roll:
                                        _roll = _f6_clean(_rec.get("Unique Id", _rec.get("Unique ID", "")))
                                    _tds = ""
                                    for _cv in _f6_cells[_i]:
                                        _cv_h = _html_f6.escape(_cv).replace("AB", "<span class='ab'>AB</span>")
                                        _tds += f"<td class='mk'>{_cv_h}</td>"
                                    # Right side ka Total = P-1..P-n ka jod (AB wale Paper ka 0 ginte hain); sab Paper ke marks bhare hon tabhi dikhega
                                    _f6_rc = _f6_cells[_i]
                                    _f6_gt = ""
                                    if _f6_rc and all(_c != "" for _c in _f6_rc):
                                        _f6_sum = 0.0
                                        for _c in _f6_rc:
                                            if "AB" not in _c.upper():
                                                try:
                                                    _f6_sum += float(_c)
                                                except ValueError:
                                                    pass
                                        _f6_sum = round(_f6_sum, 2)
                                        _f6_gt = str(int(_f6_sum)) if _f6_sum == int(_f6_sum) else str(_f6_sum)
                                    _tds += f"<td class='mk b'>{_f6_gt}</td>"
                                    _rows += (
                                        f"<tr><td class='b'>{_i + 1}</td><td>{_html_f6.escape(_roll)}</td>"
                                        f"<td class='l nm'>{_html_f6.escape(_f6_clean(_rec.get('Student Name', '')).upper())}</td>"
                                        f"<td class='l'>{_html_f6.escape(_f6_clean(_rec.get('Father Name', '')).upper())}</td>"
                                        f"{_tds}</tr>"
                                    )
                                _f6_pages += f"""
                                <div class="page">
                                  {_f6_head}
                                  <table>
                                    {_f6_colgroup}
                                    <thead><tr><th>S. No.</th><th>{_f6_roll_hdr}</th><th>Name</th><th>Father Name</th>{_f6_th}<th>Total</th></tr></thead>
                                    <tbody>{_rows}</tbody>
                                  </table>
                                </div>"""
                            _f6_html = f"""
                            <html><head><meta charset="utf-8"><style>
                              body {{ font-family: Arial, sans-serif; margin: 8px; background:#fff; color:#000; }}
                              .bar {{ text-align:right; margin-bottom:8px; }}
                              .bar button {{ padding:6px 14px; font-weight:bold; cursor:pointer; }}
                              .page {{ width:100%; max-width:950px; margin:0 auto 18px auto; page-break-after:always; }}
                              .page:last-child {{ page-break-after:auto; }}
                              .clg {{ border:1px solid #000; text-align:center; font-weight:bold; font-size:16px; padding:5px; }}
                              .exam {{ border:1px solid #000; border-top:none; text-align:center; font-size:16px; padding:5px; }}
                              .ttl {{ border:1px solid #000; border-top:none; text-align:center; font-weight:bold; font-size:17px; padding:5px; }}
                              .foil {{ border:1px solid #000; border-top:none; text-align:center; font-weight:bold; font-size:17px; padding:5px; }}
                              table {{ width:100%; border-collapse:collapse; table-layout:fixed; font-size:{_p7fs(11)}px; font-family:{p7_ff}; text-align:center; }}
                              th, td {{ border:1px solid #000; padding:2px 4px; white-space:normal; word-wrap:break-word; overflow-wrap:anywhere; vertical-align:middle; }}
                              th {{ font-weight:bold; font-size:{_p7fs(13)}px; padding:5px 4px; }}
                              td.l {{ text-align:left; }} td.b {{ font-weight:bold; }}
                              td.nm {{ white-space:normal; word-break:break-word; width:150px; max-width:150px; }}
                              td.mk {{ white-space:nowrap; }}
                              .ab {{ color:#d00; font-weight:bold; }}
                              @page {{ size:A4; margin:10mm; }}
                              @media print {{ .bar {{ display:none; }} body {{ margin:0; }} }}
                            </style></head><body>
                              <div class="bar"><button onclick="window.print()">🖨️ Print</button></div>
                              {_f6_pages}
                            </body></html>
                            """
                            st.components.v1.html(_p7_pdf_inject(_f6_html), height=650, scrolling=True)

                        # --- फ़ॉर्मेट 7: CCE LIST — har Paper (Paper-1..Paper-6) ke CCE-1, CCE-2, CCE-3, Total + Master Total ---
                        elif foil_format_type == "CCE List - Paper-wise Detail (CCE-1/2/3 + Total)":
                            import html as _html_f7
                            import re as _re_f7
                            import hashlib as _hashlib_f7
                            F7_ROWS_PER_PAGE = 30   # ✏️ ek page par kitni rows
                            F7_TOPN = 2             # ✏️ 3 CCE marks me se sabse zyada kitne jodkar Paper ka Total banega
                            _f7_roman = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII", 9: "IX", 10: "X", 11: "XI", 12: "XII"}
                            _f7_scope, _f7_n = "", 6
                            if chosen_option != "All Years":
                                _f7_m = _re_f7.match(r"(?i)\s*(\d+)\s*(?:st|nd|rd|th)?\s*(sem|year)", str(chosen_option))
                                if _f7_m:
                                    _f7_num = int(_f7_m.group(1))
                                    _f7_kind = "Semester" if _f7_m.group(2).lower() == "sem" else "Year"
                                    _f7_scope = f"{_f7_roman.get(_f7_num, str(_f7_num))} {_f7_kind}"
                                    if _f7_kind == "Semester" and _f7_num >= 7:
                                        _f7_n = 5   # 7th Sem aur usse upar (7,8,9,10...) => sirf Paper-1 se Paper-5
                                else:
                                    _f7_scope = str(chosen_option).strip()
                            _f7_filter_txt = "" if selected_subject == "All Subjects" else str(selected_subject).strip()
                            _f7_exam = _html_f7.escape(f"{_f7_filter_txt} {_f7_scope}".strip())
                            _f7_clean = lambda v: "" if str(v).strip().lower() in ("nan", "none") else str(v).strip()
                            _f7_norm = lambda v: _cce_mark_fmt(v)

                            def _f7_valid(v):
                                if v in ("", "AB"):
                                    return True
                                try:
                                    float(v)
                                    return True
                                except ValueError:
                                    return False

                            def _f7_total(vals):
                                vals = [_f7_norm(v) for v in vals]
                                if any(v == "" for v in vals):
                                    return ""
                                _ab = sum(1 for v in vals if v == "AB")
                                if _ab >= 2:
                                    return f"{_ab} AB"
                                _nums = []
                                for v in vals:
                                    if v != "AB":
                                        try:
                                            _nums.append(float(v))
                                        except ValueError:
                                            pass
                                _t = round(sum(sorted(_nums, reverse=True)[:int(F7_TOPN)]), 2)
                                return str(int(_t)) if _t == int(_t) else str(_t)

                            _f7_ab = lambda t: _html_f7.escape(t).replace("AB", "<span class='ab'>AB</span>")
                            _f7_idx = cce_marks_index(cce_marks_load())
                            _f7_scope_key = str(chosen_option).strip()
                            _f7_papers = [f"Paper {_k}" for _k in range(1, _f7_n + 1)]
                            _f7_can_edit = role in ["full_admin", "p7_role"]
                            if st.session_state.get("p7_f7_flash"):
                                st.success(st.session_state.pop("p7_f7_flash"))
                            st.caption("ℹ️ Paper-1..Paper-%d ke CCE-1/2/3 F5 me 'Paper 1..Paper %d' chunkar save kiye gaye marks se aate hain (ya yahin 'Data Entry Mode' me bharkar Save karein); Total = sabse zyada %d marks ka jod; Master Total = sab Paper ke Total ka jod." % (_f7_n, _f7_n, F7_TOPN))

                            _f7_head = (
                                '<div class="clg">GOVT. K.R.G. POST-GRADUATE AUTONOMOUS COLLEGE, GWALIOR (M.P.)</div>'
                                f'<div class="exam" style="display:flex;justify-content:space-between;gap:12px;"><span><b>Examination:</b> {_f7_exam}</span><span><b>Session:</b> {_html_f7.escape(str(st.session_state.get("p7_session_pick", "")))}</span></div>'
                                '<div class="ttl">CCE List (Internal Evaluation)</div>'
                                '<div class="foil">FOIL</div>'
                            )
                            _f7_has_alt = any(not _f7_clean(_r.get("_orig_roll", _r.get("Roll No.", ""))) for _r in records_list)
                            _f7_roll_hdr = "Roll No. / Unique ID" if _f7_has_alt else "Roll No."
                            _f7_mw = round(88.5 / (_f7_n * 4), 3)
                            _f7_colgroup = (
                                "<colgroup><col style='width:3.5%'><col style='width:8%'>"
                                + "".join(f"<col style='width:{_f7_mw}%'>" for _ in range(_f7_n * 4))
                                + "</colgroup>"
                            )
                            _f7_th1 = "".join(
                                f"<th colspan='4'>Paper-{_k}"
                                + (f"<br><span style='font-size:0.8em;font-weight:600;'>{_html_f7.escape(_p7_subj_get(_f7_scope_key, f'Paper {_k}'))}</span>"
                                   if _p7_subj_get(_f7_scope_key, f"Paper {_k}") else "")
                                + "</th>"
                                for _k in range(1, _f7_n + 1))
                            _f7_th2 = "".join("<th class='sm'>CCE-1</th><th class='sm'>CCE-2</th><th class='sm'>CCE-3</th><th class='sm'>Total</th>" for _ in range(_f7_n))
                            _f7_total_rows = len(records_list)
                            _f7_apps = [_f7_clean(_r.get("Admission Application Number", "")) for _r in records_list]

                            def _f7_page(rows_html):
                                return f"""
                                <div class="page">
                                  {_f7_head}
                                  <table>
                                    {_f7_colgroup}
                                    <thead>
                                      <tr><th rowspan="2">S. No.</th><th rowspan="2">{_f7_roll_hdr}</th>{_f7_th1}</tr>
                                      <tr>{_f7_th2}</tr>
                                    </thead>
                                    <tbody>{rows_html}</tbody>
                                  </table>
                                  <div class="note">नोट: Total = CCE-1, CCE-2, CCE-3 में से सबसे अधिक (Highest) {int(F7_TOPN)} अंकों का योग।</div>
                                </div>"""

                            _f7_pages, _f7_blank_pages = "", ""
                            _f7_rolls = [""] * _f7_total_rows
                            for _ps in range(0, _f7_total_rows, F7_ROWS_PER_PAGE):
                                _rows, _brows = "", ""
                                for _i in range(_ps, min(_ps + F7_ROWS_PER_PAGE, _f7_total_rows)):
                                    _rec = records_list[_i]
                                    _roll = _f7_clean(_rec.get("_orig_roll", _rec.get("Roll No.", "")))
                                    if not _roll:
                                        _roll = _f7_clean(_rec.get("Unique Id", _rec.get("Unique ID", "")))
                                    _app = _f7_apps[_i]
                                    _f7_rolls[_i] = _roll
                                    _tds, _btds, _ptots = "", "", []
                                    for _pn in _f7_papers:
                                        _vals = _f7_idx.get(_cce_key(_app, _f7_scope_key, _pn)) if _app else None
                                        _vals = [_f7_norm(v) for v in _vals] if _vals else ["", "", ""]
                                        _pt = _f7_total(_vals)
                                        _ptots.append(_pt)
                                        _tds += "".join(f"<td class='sm ed'>{_f7_ab(v)}</td>" for v in _vals) + f"<td class='b sm ptot'>{_f7_ab(_pt)}</td>"
                                        _btds += "<td class='sm'></td><td class='sm'></td><td class='sm'></td><td class='b sm'></td>"
                                    # Master Total = sab Paper ke Total ka jod (AB wale Paper ka 0); sab Paper bhare hon tabhi dikhega
                                    _mt = ""
                                    if _ptots and all(_t != "" for _t in _ptots):
                                        _sm = 0.0
                                        for _t in _ptots:
                                            if "AB" not in _t.upper():
                                                try:
                                                    _sm += float(_t)
                                                except ValueError:
                                                    pass
                                        _sm = round(_sm, 2)
                                        _mt = str(int(_sm)) if _sm == int(_sm) else str(_sm)
                                    _rows += (
                                        f"<tr><td class='b'>{_i + 1}</td><td>{_html_f7.escape(_roll)}</td>{_tds}"
                                        "</tr>"
                                    )
                                    _brows += (
                                        f"<tr><td class='b'>{_i + 1}</td><td>{_html_f7.escape(_roll)}</td>{_btds}</tr>"
                                    )
                                _f7_pages += _f7_page(_rows)
                                _f7_blank_pages += _f7_page(_brows)

                            _f7_css = """body { font-family: Arial, sans-serif; margin: 8px; background:#fff; color:#000; }
.bar { text-align:right; margin-bottom:8px; }
.bar button { padding:6px 14px; font-weight:bold; cursor:pointer; margin-left:6px; }
.bar #modeLbl { font-size:12px; font-weight:bold; margin-right:8px; }
#statusLbl { font-size:12px; font-weight:bold; margin-right:8px; color:#1b5e20; }
.page { width:100%; margin:0 auto 18px auto; page-break-after:always; overflow-x:auto; }
.page:last-child { page-break-after:auto; }
.clg, .exam, .ttl, .foil { border:1px solid #000; text-align:center; font-size:14px; padding:4px; font-family:__FF__; }
.clg, .ttl, .foil { font-weight:bold; }
.exam, .ttl, .foil { border-top:none; }
table { width:100%; min-width:900px; border-collapse:collapse; table-layout:fixed; font-size:__FS9__px; font-family:__FF__; text-align:center; }
th, td { border:1px solid #000; padding:2px 2px; white-space:normal; word-wrap:break-word; overflow-wrap:anywhere; vertical-align:middle; }
th { font-weight:bold; font-size:__FS9__px; }
td.b { font-weight:bold; }
th.sm, td.sm { font-size:__FS7__px; }
td:nth-child(n+3) { white-space:nowrap; }
.ab { color:#d00; font-weight:bold; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
td.ab { color:#d00; font-weight:bold; }
body.entry td.ed { outline:1px dashed #c9a400; outline-offset:-2px; }
body.entry td.ed:focus { outline:2px solid #0b57d0; }
#blankSet { display:none; }
body.blankmode #blankSet { display:block; }
body.blankmode #marksSet { display:none; }
#blankSet td { height:22px; }
@page { size:A4 landscape; margin:8mm; }
.note { display:none; }
@media print { .bar { display:none; } html, body { width:100% !important; margin:0 !important; } #sw { width:100% !important; } .page { width:100% !important; max-width:100% !important; box-sizing:border-box; overflow:visible; margin:0; } .clg, .exam, .ttl, .foil { box-sizing:border-box; width:100%; } table { width:100% !important; max-width:100% !important; min-width:0 !important; table-layout:fixed; } td:nth-child(n+3) { white-space:normal; } tr { page-break-inside:avoid; } thead { display:table-header-group; } .note { display:block; text-align:left; font-size:15px; font-weight:bold; color:#d00; -webkit-print-color-adjust:exact; print-color-adjust:exact; margin-top:6px; font-family:__FF__; } }"""
                            _f7_css = (
                                _f7_css.replace("__FS9__", str(_p7fs(9))).replace("__FS7__", str(_p7fs(7)))
                                .replace("__FF__", str(p7_ff))
                            )
                            _f7_data_sig = _hashlib_f7.md5(("|".join(_f7_apps) + "##" + _f7_scope_key.upper() + "##" + str(_f7_n)).encode("utf-8")).hexdigest()[:12]
                            _f7_dom_sig = _hashlib_f7.md5((_f7_css + _f7_pages + _f7_blank_pages).encode("utf-8")).hexdigest()[:12]

                            _f7_comp = _p7_get_foil_component_f7()
                            if _f7_comp is None:
                                st.error("⚠️ Foil component बन नहीं पाया (फ़ाइल लिखने की अनुमति नहीं)। कृपया सुनिश्चित करें कि app वाला folder writable है।")
                            else:
                                _f7_ret = _f7_comp(
                                    css=_f7_css, marks_html=_f7_pages, blank_html=_f7_blank_pages,
                                    topn=int(F7_TOPN), np=int(_f7_n), data_sig=_f7_data_sig, dom_sig=_f7_dom_sig,
                                    can_save=bool(_f7_can_edit), status=st.session_state.get("p7_f7_status", ""),
                                    fill=(st.session_state.get("p7_f7_fill") if (st.session_state.get("p7_f7_fill") or {}).get("sig") == _f7_data_sig else None),
                                    key="p7_f7_foil_component", default=None
                                )
                                # 📤 Image upload se aaya hua data -> OCR -> cells me bharne ke liye wapas bhejo
                                if isinstance(_f7_ret, dict) and _f7_ret.get("action") == "ocr" and _f7_can_edit:
                                    _nonce_o = str(_f7_ret.get("nonce"))
                                    if st.session_state.get("p7_f7_last_ocr_nonce") != _nonce_o:
                                        st.session_state["p7_f7_last_ocr_nonce"] = _nonce_o
                                        if _f7_ret.get("sig") != _f7_data_sig:
                                            st.session_state["p7_f7_status"] = "⚠️ List बदल गई थी, दोबारा Upload करें"
                                        else:
                                            with st.spinner("🔍 Image से numbers पढ़े जा रहे हैं..."):
                                                _ocr_rows, _ocr_err = _p7_f7_ocr_image(_f7_ret.get("image"), _f7_n)
                                            if _ocr_err:
                                                st.session_state["p7_f7_status"] = "❌ Upload fail"
                                                st.error(_ocr_err)
                                            else:
                                                _norm_r = lambda v: _re_f7.sub(r"\s+", "", str(v)).lower()
                                                _by_roll, _by_sno = {}, {}
                                                for _o in _ocr_rows:
                                                    if not isinstance(_o, dict):
                                                        continue
                                                    if _norm_r(_o.get("roll", "")):
                                                        _by_roll.setdefault(_norm_r(_o.get("roll", "")), _o)
                                                    if _norm_r(_o.get("s_no", "")):
                                                        _by_sno.setdefault(_norm_r(_o.get("s_no", "")), _o)
                                                _fill_marks, _hit = [], 0
                                                for _i in range(_f7_total_rows):
                                                    _o = _by_roll.get(_norm_r(_f7_rolls[_i])) if _norm_r(_f7_rolls[_i]) else None
                                                    if _o is None:
                                                        _o = _by_sno.get(str(_i + 1))
                                                    _flat = [""] * (_f7_n * 3)
                                                    if _o is not None:
                                                        _hit += 1
                                                        for _k, _pv in enumerate((_o.get("papers") or [])[:_f7_n]):
                                                            for _c, _cv in enumerate(list(_pv or [])[:3]):
                                                                _cv = _f7_norm(_cv)
                                                                if _f7_valid(_cv):
                                                                    _flat[_k * 3 + _c] = _cv
                                                    _fill_marks.append(_flat)
                                                _filled_n = sum(1 for _r in _fill_marks for _v in _r if _v != "")
                                                _msg_o = f"✅ Image se {_hit}/{_f7_total_rows} students ke {_filled_n} numbers भरे — जाँचकर 💾 Save करें"
                                                st.session_state["p7_f7_fill"] = {"nonce": _nonce_o, "sig": _f7_data_sig, "marks": _fill_marks, "msg": _msg_o}
                                                st.session_state["p7_f7_status"] = ""
                                                st.rerun()
                                # 💾 Foil ke "Save to Database" button se aaya hua data -> Marks Database (har Paper alag)
                                if isinstance(_f7_ret, dict) and _f7_ret.get("action") == "save" and _f7_can_edit:
                                    _nonce7 = str(_f7_ret.get("nonce"))
                                    if st.session_state.get("p7_f7_last_nonce") != _nonce7:
                                        st.session_state["p7_f7_last_nonce"] = _nonce7
                                        _mk7 = _f7_ret.get("marks") or []
                                        if _f7_ret.get("sig") != _f7_data_sig or len(_mk7) != _f7_total_rows:
                                            st.session_state["p7_f7_status"] = "⚠️ List बदल गई थी, दोबारा Save करें"
                                            st.warning("⚠️ फ़ॉयल की list और अभी चुने Filters की list अलग हैं। कृपया पेज को ताज़ा करके दोबारा Save करें।")
                                        else:
                                            try:
                                                _upd7, _bad7, _nomatch7, _stu7 = [], [], 0, 0
                                                for _i, _row in enumerate(_mk7):
                                                    _row = [_f7_norm(_v) for _v in list(_row)]
                                                    _row = (_row + [""] * (_f7_n * 3))[:_f7_n * 3]
                                                    if not all(_f7_valid(_v) for _v in _row):
                                                        _bad7.append(str(_i + 1))
                                                        continue
                                                    if not _f7_apps[_i]:
                                                        _nomatch7 += 1
                                                        continue
                                                    _stu7 += 1
                                                    for _k, _pn in enumerate(_f7_papers):
                                                        _v3 = _row[_k * 3:_k * 3 + 3]
                                                        _upd7.append({
                                                            "app": _f7_apps[_i], "scope": _f7_scope_key, "paper": _pn,
                                                            "exam": f"{_f7_filter_txt} {_f7_scope}".strip(),
                                                            "name": _f7_clean(records_list[_i].get("Student Name", "")),
                                                            "roll": _f7_clean(records_list[_i].get("_orig_roll", "")),
                                                            "vals": _v3, "total": _f7_total(_v3),
                                                        })
                                                cce_marks_save(_upd7, roster={"exam": f"{_f7_filter_txt} {_f7_scope}".strip(), "scope": _f7_scope_key, "rows": cce_roster_from_records(records_list)})
                                                _msg7 = f"🎉 '{_f7_scope_key}' के {_stu7} छात्रों के Paper-1 से Paper-{_f7_n} तक के CCE-1/2/3 marks Marks Database में सेव हो गए।"
                                                if _nomatch7:
                                                    _msg7 += f" ({_nomatch7} रिकॉर्ड्स का Application Number खाली था, वे छोड़ दिए गए।)"
                                                if _bad7:
                                                    _msg7 += " ⚠️ नंबर/AB के अलावा कुछ और लिखा होने से ये S. No. सेव नहीं हुए: " + ", ".join(_bad7)
                                                st.session_state["p7_f7_status"] = f"✅ {_stu7} saved"
                                                st.session_state["p7_f7_flash"] = _msg7
                                                st.rerun()
                                            except Exception as _f7_err:
                                                st.session_state["p7_f7_status"] = "❌ Save नहीं हुआ"
                                                st.error(f"Marks सेव करने में तकनीकी समस्या: {_f7_err}")
                            
        # ----------------------------------------------------------------------
        # P15: PANEL ADMIN (15 PANELS SUPREME ENGINE & NOTICE BOARD MANAGER)
        # ----------------------------------------------------------------------
        elif current_panel_id == "P15":
            st.header(f"🛠️ {get_panel_title('P15')} (Full Super-Admin Control Command)")
            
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
                        header_toggle = st.checkbox(
                            "Display Institutional Header Text Block", 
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
                            "सिस्टम में ओवरराइट करने के लिए मास्टर फ़ाइल चुनें (CSV / XLSX / XLS):", 
                            type=["csv", "xlsx", "xls"],
                            key=f"p15_master_file_widget_run_{st.session_state.p15_uploader_reset_counter}",
                            disabled=not is_password_correct
                        )
                    
                    if uploader_secure_password and not is_password_correct:
                        st.error("❌ गलत फ़ाइल अपलोडर पासवर्ड! अपलोड ब्लॉक लॉक है।")
                    elif is_password_correct:
                        st.success("🔓 पासवर्ड सत्यापित! आप फ़ाइल अपलोड कर सकते हैं।")
                        
                        if uploaded_master_file is not None:
                            st.info(f"📁ं चयनित फ़ाइल: `{uploaded_master_file.name}` प्रोसेस होने के लिए तैयार है।")
                            
                            confirm_overwrite_checkbox = st.checkbox(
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
                                        
                                        if "Target Panel Visibility" not in raw_uploaded_df.columns or raw_uploaded_df["Target Panel Visibility"].eq("").all():
                                            raw_uploaded_df["Target Panel Visibility"] = "P2"
                                        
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
                if not ordered_db_display.empty:
                    try:
                        p15_excel_bytes = dataframe_to_excel_bytes(ordered_db_view, "Master Database")
                        p15_inner_filename = f"master_database_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx"
                        # 🔒 Password-protected .zip (asli, tested AES encryption) — andar wahi .xlsx file hai
                        p15_zip_bytes = make_password_protected_zip(p15_excel_bytes, p15_inner_filename, "15081999")
                        st.download_button(
                            label=f"📥 Download Excel File (.zip, password-protected) — कुल {len(ordered_db_display)} रिकॉर्ड्स 🔒",
                            data=p15_zip_bytes,
                            file_name=f"master_database_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.zip",
                            mime="application/zip",
                            use_container_width=True,
                            key="p15_master_db_download_excel_btn"
                        )
                        st.caption("🔒 यह ZIP पासवर्ड-प्रोटेक्टेड है — extract करते समय सही पासवर्ड डालना ज़रूरी होगा, तभी अंदर की Excel फ़ाइल खुलेगी।")
                    except Exception as p15_xl_err:
                        st.error(f"Excel फ़ाइल बनाने में समस्या आई: {p15_xl_err} (requirements.txt में `openpyxl` और `pyzipper` जोड़ें)")

                if live_db.empty:
                    st.warning("💡 वर्तमान में मास्टर डेटाबेस पूरी तरह खाली है। कृपया पहले Panel 1 से नया डेटा लोड करें।")
                else:
                    if st.session_state.admin_lock_state:
                        # लॉक मोड: केवल डेटा व्यू करने के लिए (Read-Only) — हेडर और पहली रो के बीच सर्च बॉक्स के साथ
                        st.caption("🔒 लिस्ट अभी **Locked** है — रो Delete/Edit करने के लिए ऊपर **🔓 लिस्ट अनलॉक करें (Editable)** बटन दबाएं।")
                        render_inline_filter_table(ordered_db_view.drop(columns=["S.No."], errors="ignore"), height=520)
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
                                    col_to_delete = st.selectbox("हटाने के लिए कॉलम चुनें:", options=[c for c in live_db.columns if c != "Target Panel Visibility"], key="p15_col_to_delete_select")
                                    confirm_col_del = st.checkbox("हाँ, मैं इस कॉलम का पूरा डेटा नष्ट करना चाहता हूँ।", key="p15_confirm_col_del_chk")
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
                                    blank_row["Target Panel Visibility"] = "P2"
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
                                fr_case_sensitive = st.checkbox("🔠 Case Sensitive (बड़े/छोटे अक्षर का फ़र्क़ माना जाए)", value=False, key="p15_find_replace_case_sensitive")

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

                            fr_confirm = st.checkbox(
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
