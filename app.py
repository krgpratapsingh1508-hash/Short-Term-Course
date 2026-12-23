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
import functools
import requests  # 🟢 P10 naam-transliteration (Google Input Tools) ke liye
import streamlit.components.v1 as components

# ==========================================================
# 📄 P7 (S7.1, S7.2, S7.3, S7.4) — PDF Download system
# Har foil ke toolbar me "📄 PDF" button judta hai. Screen par jo foil dikh raha hai (Marks List / Sign. List / Blank List)
# wahi, Print wale layout me, A4 PDF ban kar download hota hai. (html2pdf.js library browser me cdnjs se aati hai)
# ==========================================================
_P7_PDF_SNIPPET = r"""
<script>
(function () {
  if (window.__p7pdf) { return; }
  window.__p7pdf = true;
  var PAGE_SEL = '.page, .pg, .wrapper, .a4-page-wrapper';
  // 🔢 Print / Save-as-PDF me har page ke neeche "Page X of N" (browser ke @page margin box se; page ke content ko nahi chhedta)
  // Agar page ke andar pehle se "Page X of N" (.pg) chhapa hai (jaise P8) to margin wala number NAHI lagana (warna 2 baar aata hai)
  function hasOwnPageNo() {
    var e = document.querySelectorAll('.pg');
    for (var i = 0; i < e.length; i++) { if (/^\s*Page\s+\d+\s+of\s+\d+/i.test(e[i].textContent || '')) { return true; } }
    return false;
  }
  function addPgStyle() {
    if (hasOwnPageNo() || document.getElementById('p7pgnostyle')) { return; }
    var ps = document.createElement('style'); ps.id = 'p7pgnostyle';
    ps.textContent = '@page { @bottom-center { content: "Page " counter(page) " of " counter(pages); font: bold 10px Arial, sans-serif; color: #000; } }';
    document.head.appendChild(ps);
  }
  function rmPgStyle() { var x = document.getElementById('p7pgnostyle'); if (x) { x.parentNode.removeChild(x); } }
  window.addEventListener('beforeprint', addPgStyle);
  window.addEventListener('afterprint', rmPgStyle);
  if (window.matchMedia) { var _mq = window.matchMedia('print'); var _h = function (m) { if (m.matches) { addPgStyle(); } else { rmPgStyle(); } }; if (_mq.addEventListener) { _mq.addEventListener('change', _h); } else if (_mq.addListener) { _mq.addListener(_h); } }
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
        window.html2pdf().set(opt).from(target).toPdf().get('pdf').then(function (pdf) {
          // 🔢 Har page ke neeche "Page X of N"
          var n = pdf.internal.getNumberOfPages(), pw = pdf.internal.pageSize.getWidth(), ph = pdf.internal.pageSize.getHeight();
          for (var i = 1; i <= n && !hasOwnPageNo(); i++) {
            pdf.setPage(i); pdf.setFontSize(9); pdf.setTextColor(0, 0, 0);
            pdf.text('Page ' + i + ' of ' + n, pw / 2, ph - 2.5, { align: 'center' });
          }
        }).save().then(done, function () { done(); alert('PDF nahi ban payi. 🖨️ Print -> Save as PDF use karein.'); });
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
  <button id="selBtn" type="button" style="display:none">☑️ Select</button>
  <button id="allBtn" type="button" style="display:none">✅ All Select</button>
  <button id="delBtn" type="button" style="display:none">⌫ Delete (0)</button>
  <button id="undoBtn" type="button" style="display:none">↩️ Undo</button>
  <button id="signBtn" type="button">📝 Sign. List</button>
  <button id="saveBtn" type="button">💾 Save to Database</button>
  <button id="uploadBtn" type="button">📤 Upload Image</button>
  <input id="imgInput" type="file" accept="image/*" style="display:none">
  <button id="camBtn" type="button">📷 Photo Khichein</button>
  <input id="camInput" type="file" accept="image/*" capture="environment" style="display:none">
  <button id="printBtn" type="button">🖨️ Print</button>
</div>
<div id="marksSet"></div>
<div id="signSet"></div>
</div>
<div id="camBox" style="display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#000;z-index:99999;flex-direction:column;align-items:center;justify-content:center;gap:10px;">
  <div style="color:#fff;font:600 13px Arial;text-align:center;padding:0 10px;">📋 Marks wali list/copy poori frame me seedhi rakhein, roshni achhi ho, phir "Photo Lo" dabayein</div>
  <video id="camVid" autoplay playsinline muted style="max-width:96%;max-height:72%;background:#111;"></video>
  <div>
    <button id="camSnap" type="button" style="padding:10px 22px;font-size:16px;font-weight:bold;cursor:pointer;">📸 Photo Lo</button>
    <button id="camFlip" type="button" style="padding:10px 14px;font-size:16px;cursor:pointer;">🔄 Camera badlein</button>
    <button id="camClose" type="button" style="padding:10px 14px;font-size:16px;cursor:pointer;">✖ Band</button>
  </div>
</div>
<script>
  var A = null, domSig = null, cells = [], editing = false, signing = false;
  var TOPN = 2, PREFILL_HTML = "";
  var btn = document.getElementById('modeBtn'), lbl = document.getElementById('modeLbl');
  var signBtn = document.getElementById('signBtn'), saveBtn = document.getElementById('saveBtn');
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

  // 📷 Direct photo: live camera kholkar photo lo (na chale to phone ka camera / file chooser khulega)
  function camSend(src, w, h) {
    var MAXD = 2000, sc = Math.min(1, MAXD / Math.max(w, h));
    var cv = document.createElement('canvas');
    cv.width = Math.round(w * sc); cv.height = Math.round(h * sc);
    var cx = cv.getContext('2d');
    cx.fillStyle = '#fff'; cx.fillRect(0, 0, cv.width, cv.height);
    cx.drawImage(src, 0, 0, cv.width, cv.height);
    post("streamlit:setComponentValue", {value: {action: "ocr", nonce: String(Date.now()), sig: A.data_sig, image: cv.toDataURL('image/jpeg', 0.88)}, dataType: "json"});
  }
  var camBtn = document.getElementById('camBtn'), camInput = document.getElementById('camInput');
  var camBox = document.getElementById('camBox'), camVid = document.getElementById('camVid');
  var camStream = null, camFacing = 'environment';
  function camStop() {
    if (camStream) { camStream.getTracks().forEach(function(t) { t.stop(); }); camStream = null; }
    camVid.srcObject = null; camBox.style.display = 'none';
  }
  function camStart() {
    if (camStream) { camStream.getTracks().forEach(function(t) { t.stop(); }); camStream = null; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { camInput.value = ''; camInput.click(); return; }
    navigator.mediaDevices.getUserMedia({video: {facingMode: camFacing, width: {ideal: 2560}, height: {ideal: 1440}}, audio: false}).then(function(st) {
      camStream = st; camVid.srcObject = st; camBox.style.display = 'flex';
      try { camVid.play(); } catch (e) {}
    }).catch(function() {
      statusLbl.textContent = '⚠️ Live camera nahi khula (permission/device) — phone camera / file se photo chunein';
      camInput.value = ''; camInput.click();
    });
  }
  camBtn.addEventListener('click', camStart);
  document.getElementById('camClose').addEventListener('click', camStop);
  document.getElementById('camFlip').addEventListener('click', function() { camFacing = (camFacing === 'environment') ? 'user' : 'environment'; camStart(); });
  document.getElementById('camSnap').addEventListener('click', function() {
    if (!camVid.videoWidth) { return; }
    statusLbl.textContent = '⏳ Photo se numbers padh raha hoon...';
    camSend(camVid, camVid.videoWidth, camVid.videoHeight);
    camStop();
  });
  camInput.addEventListener('change', function() {
    var f = camInput.files && camInput.files[0];
    if (!f) { return; }
    statusLbl.textContent = '⏳ Photo padh raha hoon...';
    var rd = new FileReader();
    rd.onload = function() {
      var im = new Image();
      im.onload = function() { camSend(im, im.width, im.height); };
      im.onerror = function() { statusLbl.textContent = '❌ Photo khul nahi payi'; };
      im.src = rd.result;
    };
    rd.readAsDataURL(f);
  });

  // 📤 Image upload: photo/screenshot chhota karke Python ko bhejte hain; wahan se padhe numbers wapas cells me bharte hain
  uploadBtn.addEventListener('click', function() { imgInput.value = ''; imgInput.click(); });
  imgInput.addEventListener('change', function() {
    var f = imgInput.files && imgInput.files[0];
    if (!f) { return; }
    statusLbl.textContent = '⏳ Image padh raha hoon...';
    var rd = new FileReader();
    rd.onload = function() {
      var im = new Image();
      im.onload = function() { camSend(im, im.width, im.height); };
      im.onerror = function() { statusLbl.textContent = '❌ Image khul nahi payi'; };
      im.src = rd.result;
    };
    rd.readAsDataURL(f);
  });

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

  function setSign(on) {
    if (on && editing) { setMode(false); }
    signing = on;
    document.body.classList.toggle('signmode', on);
    signBtn.textContent = on ? '↩️ Marks List (वापस)' : '📝 Sign. List';
    btn.disabled = on; saveBtn.disabled = on; uploadBtn.disabled = on; camBtn.disabled = on;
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
      // Cursor hamesha text ke RIGHT (end) me aaye: focus / click par caret end me
      function caretEnd() {
        if (td.contentEditable !== 'true') { return; }
        try {
          var r = document.createRange(); r.selectNodeContents(td); r.collapse(false);
          var sl = window.getSelection(); sl.removeAllRanges(); sl.addRange(r);
        } catch (e) {}
      }
      td.addEventListener('focus', function() { caretEnd(); setTimeout(caretEnd, 0); });
      td.addEventListener('mouseup', function() { setTimeout(caretEnd, 0); });
      td.addEventListener('touchend', function() { setTimeout(caretEnd, 0); });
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
    uploadBtn.style.display = a.can_save ? '' : 'none';
    camBtn.style.display = a.can_save ? '' : 'none';
    statusLbl.textContent = a.status || '';
    if (a.fill && a.fill.sig === a.data_sig && a.fill.nonce !== lastFillNonce) {
      lastFillNonce = a.fill.nonce;
      applyFill(a.fill);
    }
    post("streamlit:setFrameHeight", {height: 650});
  }

  // ☑️ Select mode + ⌨️ Ctrl+A / Ctrl+C / Backspace / Ctrl+Z
  (function() {
    var picked = [], undo = null, selecting = false;
    var selBtn = document.getElementById('selBtn'), allBtn = document.getElementById('allBtn');
    var delBtn = document.getElementById('delBtn'), undoBtn = document.getElementById('undoBtn');
    function cellsAll() { return Array.prototype.slice.call(document.querySelectorAll('#marksSet td.ed')); }
    function paint() {
      cellsAll().forEach(function(c) { c.style.backgroundColor = picked.indexOf(c) >= 0 ? '#9ec5fe' : ''; });
      delBtn.textContent = '⌫ Delete (' + picked.length + ')';
      delBtn.disabled = !picked.length;
      undoBtn.style.display = undo ? '' : 'none';
    }
    function unpick() { picked = []; paint(); }
    function touch(list) {
      list.forEach(function(c) {
        c.dispatchEvent(new Event('input', {bubbles: true}));
        c.dispatchEvent(new Event('blur'));
      });
    }
    function selectAll() {
      var all = cellsAll();
      if (!editing || !all.length || !all[0].offsetParent) { return false; }
      window.getSelection().removeAllRanges();
      if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
      picked = all; paint();
      return true;
    }
    function erase() {
      if (!picked.length) { return; }
      var list = picked.slice(); picked = [];
      undo = list.map(function(c) { return [c, c.textContent]; });
      list.forEach(function(c) { c.textContent = ''; });
      touch(list); paint();
    }
    function restore() {
      if (!undo) { return; }
      var back = undo; undo = null;
      back.forEach(function(x) { x[0].textContent = x[1]; });
      touch(back.map(function(x) { return x[0]; })); paint();
    }
    function setSelecting(on) {
      if (on && ((typeof blanking !== 'undefined' && blanking) || (typeof signing !== 'undefined' && signing))) { return; }
      if (on && !editing) { return; }
      selecting = on; picked = [];
      cellsAll().forEach(function(c) { c.contentEditable = (!on && editing) ? 'true' : 'false'; });   // select karte waqt keyboard na khule
      selBtn.textContent = on ? '✖️ Select बंद' : '☑️ Select';
      allBtn.style.display = delBtn.style.display = on ? '' : 'none';
      paint();
    }
    // Select button sirf Data Entry Mode me dikhe
    var wasEntry = false;
    new MutationObserver(function() {
      var on = document.body.classList.contains('entry');
      if (on === wasEntry) { return; }
      wasEntry = on;
      selBtn.style.display = on ? '' : 'none';
      if (!on) { undo = null; setSelecting(false); }
    }).observe(document.body, {attributes: true, attributeFilter: ['class']});
    selBtn.addEventListener('click', function() { setSelecting(!selecting); });
    allBtn.addEventListener('click', function() { if (picked.length === cellsAll().length) { unpick(); } else { selectAll(); } });
    delBtn.addEventListener('click', erase);
    undoBtn.addEventListener('click', restore);
    ['modeBtn', 'blankBtn', 'signBtn', 'saveBtn', 'printBtn'].forEach(function(id) {
      var el = document.getElementById(id);
      if (el) { el.addEventListener('click', function() { undo = null; setSelecting(false); }); }
    });
    document.addEventListener('click', function(e) {
      if (!selecting) { return; }
      var td = e.target.closest ? e.target.closest('#marksSet td.ed') : null;
      if (!td) { return; }
      var k = picked.indexOf(td);
      if (k >= 0) { picked.splice(k, 1); } else { picked.push(td); }
      paint();
    });
    document.addEventListener('keydown', function(e) {
      var k = (e.key || '').toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
      if (ctrl && k === 'a') {
        if (selectAll()) { e.preventDefault(); if (!selecting) { delBtn.style.display = ''; } }
      } else if (picked.length && (k === 'delete' || k === 'backspace')) {
        e.preventDefault(); erase();
      } else if (ctrl && k === 'z' && undo) {
        e.preventDefault(); restore();
      } else if (k === 'escape') { setSelecting(false); }
    }, true);
    document.addEventListener('copy', function(e) {
      if (!picked.length) { return; }
      var lines = [], last = null;
      cellsAll().forEach(function(c) {
        if (picked.indexOf(c) < 0) { return; }
        if (c.parentElement !== last) { last = c.parentElement; lines.push([]); }
        lines[lines.length - 1].push((c.textContent || '').trim());
      });
      e.clipboardData.setData('text/plain', lines.map(function(r) { return r.join('\t'); }).join('\n'));
      e.preventDefault();
    });
    document.addEventListener('mousedown', function(e) {
      if (!selecting && !(e.target.closest && e.target.closest('button'))) { unpick(); }
    });
  })();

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
  <button id="selBtn" type="button" style="display:none">☑️ Select</button>
  <button id="allBtn" type="button" style="display:none">✅ All Select</button>
  <button id="delBtn" type="button" style="display:none">⌫ Delete (0)</button>
  <button id="undoBtn" type="button" style="display:none">↩️ Undo</button>
  <button id="blankBtn" type="button">📄 Blank List</button>
  <button id="saveBtn" type="button">💾 Save to Database</button>
  <button id="uploadBtn" type="button">📤 Upload Image</button>
  <input id="imgInput" type="file" accept="image/*" style="display:none">
  <button id="camBtn" type="button">📷 Photo Khichein</button>
  <input id="camInput" type="file" accept="image/*" capture="environment" style="display:none">
  <button id="printBtn" type="button">🖨️ Print</button>
</div>
<div id="marksSet"></div>
<div id="blankSet"></div>
</div>
<div id="camBox" style="display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#000;z-index:99999;flex-direction:column;align-items:center;justify-content:center;gap:10px;">
  <div style="color:#fff;font:600 13px Arial;text-align:center;padding:0 10px;">📋 Marks wali list/copy poori frame me seedhi rakhein, roshni achhi ho, phir "Photo Lo" dabayein</div>
  <video id="camVid" autoplay playsinline muted style="max-width:96%;max-height:72%;background:#111;"></video>
  <div>
    <button id="camSnap" type="button" style="padding:10px 22px;font-size:16px;font-weight:bold;cursor:pointer;">📸 Photo Lo</button>
    <button id="camFlip" type="button" style="padding:10px 14px;font-size:16px;cursor:pointer;">🔄 Camera badlein</button>
    <button id="camClose" type="button" style="padding:10px 14px;font-size:16px;cursor:pointer;">✖ Band</button>
  </div>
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

  // Image/camera frame ko chhota karke Python (OCR) ko bhejna
  function sendImg(src, w, h) {
    var MAXD = 2000, sc = Math.min(1, MAXD / Math.max(w, h));
    var cv = document.createElement('canvas');
    cv.width = Math.round(w * sc); cv.height = Math.round(h * sc);
    var cx = cv.getContext('2d');
    cx.fillStyle = '#fff'; cx.fillRect(0, 0, cv.width, cv.height);
    cx.drawImage(src, 0, 0, cv.width, cv.height);
    post("streamlit:setComponentValue", {value: {action: "ocr", nonce: String(Date.now()), sig: A.data_sig, image: cv.toDataURL('image/jpeg', 0.88)}, dataType: "json"});
  }

  // 📷 Direct photo: live camera kholkar photo lo (na chale to phone ka camera / file chooser khulega)
  var camBtn = document.getElementById('camBtn'), camInput = document.getElementById('camInput');
  var camBox = document.getElementById('camBox'), camVid = document.getElementById('camVid');
  var camStream = null, camFacing = 'environment';
  function camStop() {
    if (camStream) { camStream.getTracks().forEach(function(t) { t.stop(); }); camStream = null; }
    camVid.srcObject = null; camBox.style.display = 'none';
  }
  function camStart() {
    if (camStream) { camStream.getTracks().forEach(function(t) { t.stop(); }); camStream = null; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { camInput.value = ''; camInput.click(); return; }
    navigator.mediaDevices.getUserMedia({video: {facingMode: camFacing, width: {ideal: 2560}, height: {ideal: 1440}}, audio: false}).then(function(st) {
      camStream = st; camVid.srcObject = st; camBox.style.display = 'flex';
      try { camVid.play(); } catch (e) {}
    }).catch(function() {
      statusLbl.textContent = '⚠️ Live camera nahi khula (permission/device) — phone camera / file se photo chunein';
      camInput.value = ''; camInput.click();
    });
  }
  camBtn.addEventListener('click', camStart);
  document.getElementById('camClose').addEventListener('click', camStop);
  document.getElementById('camFlip').addEventListener('click', function() { camFacing = (camFacing === 'environment') ? 'user' : 'environment'; camStart(); });
  document.getElementById('camSnap').addEventListener('click', function() {
    if (!camVid.videoWidth) { return; }
    var w = camVid.videoWidth, h = camVid.videoHeight;
    statusLbl.textContent = '⏳ Photo se numbers padh raha hoon...';
    sendImg(camVid, w, h);
    camStop();
  });
  camInput.addEventListener('change', function() {
    var f = camInput.files && camInput.files[0];
    if (!f) { return; }
    statusLbl.textContent = '⏳ Photo padh raha hoon...';
    var rd = new FileReader();
    rd.onload = function() {
      var im = new Image();
      im.onload = function() { sendImg(im, im.width, im.height); };
      im.onerror = function() { statusLbl.textContent = '❌ Photo khul nahi payi'; };
      im.src = rd.result;
    };
    rd.readAsDataURL(f);
  });

  // 📤 Image upload: photo/screenshot ko chhota karke Python ko bhejte hain; wahan se padhe hue numbers wapas cells me bharte hain
  uploadBtn.addEventListener('click', function() { imgInput.value = ''; imgInput.click(); });
  imgInput.addEventListener('change', function() {
    var f = imgInput.files && imgInput.files[0];
    if (!f) { return; }
    statusLbl.textContent = '⏳ Image padh raha hoon...';
    var rd = new FileReader();
    rd.onload = function() {
      var im = new Image();
      im.onload = function() { sendImg(im, im.width, im.height); };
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
      // Cursor hamesha text ke RIGHT (end) me aaye: focus / click par caret end me
      function caretEnd() {
        if (td.contentEditable !== 'true') { return; }
        try {
          var r = document.createRange(); r.selectNodeContents(td); r.collapse(false);
          var sl = window.getSelection(); sl.removeAllRanges(); sl.addRange(r);
        } catch (e) {}
      }
      td.addEventListener('focus', function() { caretEnd(); setTimeout(caretEnd, 0); });
      td.addEventListener('mouseup', function() { setTimeout(caretEnd, 0); });
      td.addEventListener('touchend', function() { setTimeout(caretEnd, 0); });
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

  // ☑️ Select mode + ⌨️ Ctrl+A / Ctrl+C / Backspace / Ctrl+Z
  (function() {
    var picked = [], undo = null, selecting = false;
    var selBtn = document.getElementById('selBtn'), allBtn = document.getElementById('allBtn');
    var delBtn = document.getElementById('delBtn'), undoBtn = document.getElementById('undoBtn');
    function cellsAll() { return Array.prototype.slice.call(document.querySelectorAll('#marksSet td.ed')); }
    function paint() {
      cellsAll().forEach(function(c) { c.style.backgroundColor = picked.indexOf(c) >= 0 ? '#9ec5fe' : ''; });
      delBtn.textContent = '⌫ Delete (' + picked.length + ')';
      delBtn.disabled = !picked.length;
      undoBtn.style.display = undo ? '' : 'none';
    }
    function unpick() { picked = []; paint(); }
    function touch(list) {
      list.forEach(function(c) {
        c.dispatchEvent(new Event('input', {bubbles: true}));
        c.dispatchEvent(new Event('blur'));
      });
    }
    function selectAll() {
      var all = cellsAll();
      if (!editing || !all.length || !all[0].offsetParent) { return false; }
      window.getSelection().removeAllRanges();
      if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
      picked = all; paint();
      return true;
    }
    function erase() {
      if (!picked.length) { return; }
      var list = picked.slice(); picked = [];
      undo = list.map(function(c) { return [c, c.textContent]; });
      list.forEach(function(c) { c.textContent = ''; });
      touch(list); paint();
    }
    function restore() {
      if (!undo) { return; }
      var back = undo; undo = null;
      back.forEach(function(x) { x[0].textContent = x[1]; });
      touch(back.map(function(x) { return x[0]; })); paint();
    }
    function setSelecting(on) {
      if (on && ((typeof blanking !== 'undefined' && blanking) || (typeof signing !== 'undefined' && signing))) { return; }
      if (on && !editing) { return; }
      selecting = on; picked = [];
      cellsAll().forEach(function(c) { c.contentEditable = (!on && editing) ? 'true' : 'false'; });   // select karte waqt keyboard na khule
      selBtn.textContent = on ? '✖️ Select बंद' : '☑️ Select';
      allBtn.style.display = delBtn.style.display = on ? '' : 'none';
      paint();
    }
    // Select button sirf Data Entry Mode me dikhe
    var wasEntry = false;
    new MutationObserver(function() {
      var on = document.body.classList.contains('entry');
      if (on === wasEntry) { return; }
      wasEntry = on;
      selBtn.style.display = on ? '' : 'none';
      if (!on) { undo = null; setSelecting(false); }
    }).observe(document.body, {attributes: true, attributeFilter: ['class']});
    selBtn.addEventListener('click', function() { setSelecting(!selecting); });
    allBtn.addEventListener('click', function() { if (picked.length === cellsAll().length) { unpick(); } else { selectAll(); } });
    delBtn.addEventListener('click', erase);
    undoBtn.addEventListener('click', restore);
    ['modeBtn', 'blankBtn', 'signBtn', 'saveBtn', 'printBtn'].forEach(function(id) {
      var el = document.getElementById(id);
      if (el) { el.addEventListener('click', function() { undo = null; setSelecting(false); }); }
    });
    document.addEventListener('click', function(e) {
      if (!selecting) { return; }
      var td = e.target.closest ? e.target.closest('#marksSet td.ed') : null;
      if (!td) { return; }
      var k = picked.indexOf(td);
      if (k >= 0) { picked.splice(k, 1); } else { picked.push(td); }
      paint();
    });
    document.addEventListener('keydown', function(e) {
      var k = (e.key || '').toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
      if (ctrl && k === 'a') {
        if (selectAll()) { e.preventDefault(); if (!selecting) { delBtn.style.display = ''; } }
      } else if (picked.length && (k === 'delete' || k === 'backspace')) {
        e.preventDefault(); erase();
      } else if (ctrl && k === 'z' && undo) {
        e.preventDefault(); restore();
      } else if (k === 'escape') { setSelecting(false); }
    }, true);
    document.addEventListener('copy', function(e) {
      if (!picked.length) { return; }
      var lines = [], last = null;
      cellsAll().forEach(function(c) {
        if (picked.indexOf(c) < 0) { return; }
        if (c.parentElement !== last) { last = c.parentElement; lines.push([]); }
        lines[lines.length - 1].push((c.textContent || '').trim());
      });
      e.clipboardData.setData('text/plain', lines.map(function(r) { return r.join('\t'); }).join('\n'));
      e.preventDefault();
    });
    document.addEventListener('mousedown', function(e) {
      if (!selecting && !(e.target.closest && e.target.closest('button'))) { unpick(); }
    });
  })();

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
# ==========================================================
# 📥📤 S7.1 / S7.2 / S7.3 — Excel Download / Upload (marks) helpers
# Upload ke numbers foil ke cells me "fill" ke roop me bharte hain -> jaanch karke foil ka 💾 Save dabayein.
# Matching: pehle "Application No.", na mile to Roll No. / Unique ID se.
# ==========================================================
def _p7_xl_read(upload, apps, rolls, cols):
    """Excel/CSV padhkar list ke har student ke liye [len(cols) values] banata hai.
    Return: (rows, info, err)  rows[i] = [str,...] ; info = dict(hit, nomatch, bad, cells, missing)"""
    try:
        _b = upload.getvalue()
        if upload.name.lower().endswith(".csv"):
            _df = pd.read_csv(io.BytesIO(_b), dtype=str, keep_default_na=False)
        else:
            _df = pd.read_excel(io.BytesIO(_b), dtype=str, keep_default_na=False)
    except Exception as _e:
        return None, None, f"Excel पढ़ने में समस्या: {_e}"
    _df.columns = [" ".join(str(c).split()) for c in _df.columns]
    _lc = {c.lower(): c for c in _df.columns}
    _app_c = _lc.get("application no.") or _lc.get("application no") or _lc.get("admission application number")
    _roll_c = None
    for _k in ("roll no./unique id", "roll no./ student name", "roll no.", "unique id"):
        if _k in _lc:
            _roll_c = _lc[_k]
            break
    if not (_app_c or _roll_c):
        return None, None, "Excel में 'Application No.' या Roll No./Unique ID column नहीं मिला। कृपया Download की हुई Excel का ही उपयोग करें।"
    _missing = [c for c in cols if c.lower() not in _lc]
    if len(_missing) == len(cols):
        return None, None, "Marks वाला column नहीं मिला (" + ", ".join(cols) + ")। शायद Excel किसी और CCE/फ़ॉर्मेट की है।"
    _ck = lambda v: re.sub(r"\.0+$", "", str(v).strip()).upper()
    _app_pos = {_ck(a): i for i, a in enumerate(apps) if a}
    _roll_pos = {}
    for _i, _rl in enumerate(rolls):
        if _rl:
            _roll_pos.setdefault(_ck(_rl), _i)
    _rows = [[""] * len(cols) for _ in apps]
    _hit, _nom, _bad, _cells = set(), 0, [], 0
    for _ri in range(len(_df)):
        _pos = None
        if _app_c:
            _pos = _app_pos.get(_ck(_df.iloc[_ri][_app_c]))
        if _pos is None and _roll_c:
            _pos = _roll_pos.get(_ck(_df.iloc[_ri][_roll_c]))
        if _pos is None:
            if any(str(_df.iloc[_ri][c]).strip() for c in _df.columns):
                _nom += 1
            continue
        _hit.add(_pos)
        for _j, _cn in enumerate(cols):
            _col = _lc.get(_cn.lower())
            if not _col:
                continue
            _cv = _cce_mark_fmt(_df.iloc[_ri][_col])
            if _cv == "":
                continue
            _ok = _cv == "AB"
            if not _ok:
                try:
                    float(_cv)
                    _ok = True
                except ValueError:
                    _ok = False
            if _ok:
                _rows[_pos][_j] = _cv
                _cells += 1
            else:
                _bad.append(str(_pos + 1))
    return _rows, {"hit": len(_hit), "nomatch": _nom, "bad": sorted(set(_bad), key=int), "cells": _cells, "missing": _missing}, None


def _p7_xl_panel(kp, df_cur, df_blank, fname, apps, rolls, cols, can_edit, fill_key, sig, to_marks, status_key, caption):
    """Foil ke upar 'Excel Download / Upload' expander."""
    with st.expander("📥📤 Excel से Download / Upload (marks)", expanded=False):
        st.caption(caption)
        _c1, _c2 = st.columns(2)
        with _c1:
            try:
                st.download_button("⬇️ Excel Download (अभी के marks के साथ)", data=dataframe_to_excel_bytes(df_cur, "CCE Marks"),
                                   file_name=f"{fname}.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                   key=f"{kp}_xl_dl", use_container_width=True)
                st.download_button("⬇️ खाली Excel Download (सिर्फ़ नाम, marks खाली)", data=dataframe_to_excel_bytes(df_blank, "CCE Marks"),
                                   file_name=f"{fname} - Blank.xlsx",
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                   key=f"{kp}_xl_dl_blank", use_container_width=True)
            except Exception as _e:
                st.error(f"Excel बनाने में समस्या: {_e}")
        with _c2:
            if not can_edit:
                st.info("🔒 Excel Upload सिर्फ़ Full Admin / P7 role के लिए है।")
                return
            _up = st.file_uploader("📤 भरी हुई Excel चुनें (.xlsx / .xls / .csv)", type=["xlsx", "xls", "csv"], key=f"{kp}_xl_up")
            if _up is not None and st.button("✅ Excel के numbers foil में भरें", type="primary", key=f"{kp}_xl_apply", use_container_width=True):
                _rows, _info, _err = _p7_xl_read(_up, apps, rolls, cols)
                if _err:
                    st.error("❌ " + _err)
                else:
                    _msg = f"✅ Excel से {_info['hit']}/{len(apps)} छात्रों के {_info['cells']} numbers भरे — जाँचकर 💾 Save करें"
                    if _info["nomatch"]:
                        _msg += f" (⚠️ {_info['nomatch']} Excel rows इस list में नहीं मिलीं)"
                    if _info["bad"]:
                        _msg += " (⚠️ नंबर/AB के अलावा कुछ और लिखा था — S.No.: " + ", ".join(_info["bad"][:15]) + ")"
                    st.session_state[fill_key] = {"nonce": f"xl{time.time_ns()}", "sig": sig,
                                                  "marks": [to_marks(r) for r in _rows], "msg": _msg}
                    st.session_state[status_key] = ""
                    st.success(_msg)


def _p7_get_foil_component_f7():
    """F7 ka alag two-way component (F5 wale se bilkul alag folder/naam)."""
    import tempfile
    try:
        _base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _base = os.getcwd()
    for _root in (_base, tempfile.gettempdir()):
        try:
            _d = os.path.join(_root, "_p7_foil_component_f7_v5")
            os.makedirs(_d, exist_ok=True)
            with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
                _fh.write(_p7_pdf_inject(_F7_SHELL_HTML))
            return components.declare_component("p7_foil_marks_component_f7_v5", path=_d)
        except Exception:
            continue
    return None


# ==========================================================
# 🆓 FREE Image padhna: Google Gemini API (free tier) — GEMINI_API_KEY ho to pehle yahi use hota hai,
#    nahi ho to purana Claude (ANTHROPIC_API_KEY) chalta hai.
# ==========================================================
GEMINI_OCR_MODELS = ["gemini-flash-latest", "gemini-3.5-flash-lite"]   # ✏️ sirf tab, jab Google se models ki list na mile


# 👩‍🏫 Teacher Names (P7): Class Teacher / Subject Teacher ke naam — S7.2 (Subject Teacher), S7.3 & S7.4 (Class Teacher) ki aakhri page ke Sign ke neeche
# List "Lock" hone par hi naam chhapta hai. File: p7_teacher_names.json  (P15 ke backup ZIP me bhi jaati hai)
_P7_TEACHER_ROLES = ["Class Teacher", "Subject Teacher"]
_P7_DEFAULT_DESIGNATIONS = ["Guest Faculty", "Visiting Faculty"]   # Designation scroll-list ke shuru ke options (naye 👉 UI se aur jod sakte hain)


def _p7_teacher_file():
    try:
        _b = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _b = os.getcwd()
    return os.path.join(_b, "p7_teacher_names.json")


def _p7_teacher_load():
    if "p7_teacher_data" not in st.session_state:
        _d = {}
        try:
            with open(_p7_teacher_file(), "r", encoding="utf-8") as _fh:
                _d = json.load(_fh) or {}
        except Exception:
            _d = {}
        if not isinstance(_d, dict):
            _d = {}
        _d.setdefault("locked", False)
        _d.setdefault("rows", [])
        st.session_state["p7_teacher_data"] = _d
    st.session_state["p7_teacher_data"].setdefault("designations", list(_P7_DEFAULT_DESIGNATIONS))
    return st.session_state["p7_teacher_data"]


def _p7_teacher_save(d):
    st.session_state["p7_teacher_data"] = d
    try:
        with open(_p7_teacher_file(), "w", encoding="utf-8") as _fh:
            json.dump(d, _fh, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _p7_tn_norm(v):
    return " ".join(str(v if v is not None else "").split()).upper()


def _p7_tn_paper(v):
    return re.sub(r"\s+", "", str(v if v is not None else "")).lower().replace("paper-", "paper")


def _p7_tn_year_covers(year_scope, sem_scope):
    """True agar year_scope 'Nth Year' ho aur sem_scope uske dono semester me se ek ho: Year N = Sem (2N-1) + Sem (2N).
    1st Year = 1st+2nd Sem., 2nd Year = 3rd+4th Sem., 3rd Year = 5th+6th Sem. ..."""
    _y = re.search(r"(\d+)\s*(?:st|nd|rd|th)?\s*year", str(year_scope or ""), re.I)
    _m = re.search(r"(\d+)\s*(?:st|nd|rd|th)?\s*sem", str(sem_scope or ""), re.I)
    if not _y or not _m:
        return False
    _yn, _sn = int(_y.group(1)), int(_m.group(1))
    return _sn in (2 * _yn - 1, 2 * _yn)


def _p7_teacher_row(role_label, course="", scope="", paper=""):
    """Lock ho tabhi row deta hai. Khali Branch/Semester/Paper = 'sabhi' (kam specific match). Sabse specific row jeetti hai."""
    d = _p7_teacher_load()
    if not d.get("locked"):
        return {}
    course = "" if str(course).strip().lower() in ("all subjects", "all") else course
    scope = "" if str(scope).strip().lower() == "all years" else scope
    best, best_sc = {}, -1
    for r in d.get("rows", []):
        if r.get("type") != role_label or not str(r.get("name", "")).strip():
            continue
        sc = 0
        ok = True
        for key, val, nf in (("course", course, _p7_tn_norm), ("scope", scope, _p7_tn_norm), ("paper", paper, _p7_tn_paper)):
            rv = str(r.get(key, "") or "").strip()
            if not rv:
                continue
            if key == "paper":   # ek se zyada Paper ho sakte hain: "Paper 1,Paper 3"
                _hit = nf(val) in [nf(x) for x in rv.split(",") if x.strip()]
            else:
                _hit = nf(rv) == nf(val)
            if _hit:
                sc += 1
            elif key == "scope" and role_label == "Class Teacher" and _p7_tn_year_covers(rv, val):
                sc += 0.5     # Class Teacher: "3rd Year" = 5th Sem. + 6th Sem. (exact Sem. wali row ko pehle chunenge)
            else:
                ok = False
                break
        if ok and sc > best_sc:
            best, best_sc = r, sc
    return best


def _p7_teacher_name(role_label, course="", scope="", paper=""):
    return str(_p7_teacher_row(role_label, course, scope, paper).get("name", "")).strip()


def _p7_teacher_place(role_label, course="", scope="", paper=""):
    return str(_p7_teacher_row(role_label, course, scope, paper).get("place", "")).strip()


def _p7_teacher_desig(role_label, course="", scope="", paper=""):
    return str(_p7_teacher_row(role_label, course, scope, paper).get("designation", "")).strip()


def _p7_teacher_sign_html(role_label, name, desig=""):
    import html as _h
    # Naam mile to sirf Naam + Designation chhapta hai (Class Teacher / Subject Teacher likha nahi jaata);
    # naam na ho (list Lock nahi) to sign ki line ke neeche role ka naam hi chhapta hai.
    if name:
        nm = _h.escape(name)
        if str(desig or "").strip():
            nm += "<br>" + _h.escape(str(desig).strip())
        role_label = ""
    else:
        nm = ""
    return ('<div class="tsign" style="display:flex;justify-content:flex-end;margin-top:34px;padding-right:12px;page-break-inside:avoid;break-inside:avoid;">'
            '<div style="text-align:center;min-width:230px;font:bold 12px Arial,sans-serif;color:#000;">'
            '<div style="height:38px;"></div>'
            f'<div style="border-top:1px solid #000;padding-top:3px;">{nm}{role_label}</div></div></div>')


# 📚 Paper ke hisab se Subject yaad rakhna: (Year/Sem + Paper) -> Subject  (S7.1 me type karo, S7.2 me wahi Paper ke sath aayega)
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


def _p7_subj_get(scope, paper, course=None):
    """Paper ka naam: pehle chune hue course ka (P2 me photo se daala), phir haath se likha hua."""
    m, ctx = _p7_subj_map(), _p7_subj_ctx(scope, paper)
    courses = [course] if isinstance(course, str) else list(course or [])
    courses = [c for c in courses if str(c).strip()] or [st.session_state.get("p7_active_course", "")]
    courses = [" ".join(str(c).split()).upper() for c in courses if str(c).strip()]
    for c in courses:
        if m.get(f"{c}||{ctx}"):
            return str(m[f"{c}||{ctx}"]).strip()
    if m.get(ctx):
        return str(m[ctx]).strip()
    # course nahi chuna: sabhi course me ek hi naam ho tabhi dikhao
    names = set() if courses else {str(v).strip() for k, v in m.items() if k.endswith("||" + ctx)}
    return names.pop() if len(names) == 1 else ""


def _p7_subj_set(scope, paper, subject):
    _m = _p7_subj_map()
    if str(subject).strip() == _p7_subj_get(scope, paper):
        return
    _k = _p7_subj_ctx(scope, paper)
    _c = " ".join(str(st.session_state.get("p7_active_course", "")).split()).upper()
    if _c:
        _k = f"{_c}||{_k}"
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


def _p7_gemini_models(key):
    """Is key par chalne wale stable Flash models: naye 2, phir 1 lite (tez backup)."""
    cached = st.session_state.get("p7_gemini_model_list")
    if cached:
        return cached
    try:
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                         headers={"x-goog-api-key": key}, timeout=8)
        full, lite = [], []
        for m in (r.json().get("models", []) if r.status_code == 200 else []):
            name = str(m.get("name", "")).replace("models/", "")
            mt = re.fullmatch(r"gemini-(\d+(?:\.\d+)?)-flash(-lite)?", name)   # preview / image / tts wale bahar
            if mt and "generateContent" in (m.get("supportedGenerationMethods") or []):
                (lite if mt.group(2) else full).append((float(mt.group(1)), name))
        found = [n for _, n in sorted(full, reverse=True)[:3]] + [n for _, n in sorted(lite, reverse=True)[:2]]
    except Exception:
        found = []
    if found:
        st.session_state["p7_gemini_model_list"] = found
        return found
    return list(GEMINI_OCR_MODELS)


def _p7_shrink_image(mime, b64):
    """Badi photo ko chhota (max 1800px, JPEG) karta hai -> Gemini jaldi jawab deta hai, timeout kam aata hai."""
    try:
        import base64 as _b64, io as _io
        from PIL import Image as _Im
        raw = _b64.b64decode(b64)
        if len(raw) < 350_000:
            return mime, b64
        im = _Im.open(_io.BytesIO(raw))
        im = im.convert("RGB")
        im.thumbnail((1800, 1800))
        buf = _io.BytesIO()
        im.save(buf, format="JPEG", quality=82, optimize=True)
        return "image/jpeg", _b64.b64encode(buf.getvalue()).decode()
    except Exception:
        return mime, b64


def _p7_claude_rows(mime, b64, prompt):
    """Backup: Gemini fail ho to Claude (agar ANTHROPIC_API_KEY ho). Return: (rows, error) ya (None, None) agar key nahi."""
    _key = None
    try:
        _key = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        _key = None
    _key = _key or os.environ.get("ANTHROPIC_API_KEY")
    if not _key or mime == "application/pdf":
        return None, None
    try:
        import anthropic
        _c = anthropic.Anthropic(api_key=_key, timeout=90, max_retries=1)
        _r = _c.messages.create(model=F7_OCR_MODEL, max_tokens=8000, messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}},
            {"type": "text", "text": prompt}]}])
        _t = "".join(getattr(x, "text", "") for x in _r.content if getattr(x, "type", "") == "text")
        i, j = _t.find("{"), _t.rfind("}")
        return list(json.loads(_t[i:j + 1]).get("rows", [])), None
    except Exception as e:
        return None, f"Claude backup bhi fail: {e}"


def _p7_gemini_rows(data_url, prompt):
    rows, err = _p7_gemini_rows_core(data_url, prompt)
    if rows is not None:
        return rows, None
    m = re.match(r"data:(image/[A-Za-z0-9.+-]+|application/pdf);base64,(.*)", str(data_url), re.S)
    if m:
        r2, e2 = _p7_claude_rows(m.group(1), m.group(2), prompt)
        if r2 is not None:
            return r2, None
    return None, err


def _p7_gemini_rows_core(data_url, prompt):
    """Image + prompt Gemini ko bhejta hai. Return: (rows, error). Kul intezaar lagbhag 4 minute se zyada nahi."""
    m = re.match(r"data:(image/[A-Za-z0-9.+-]+|application/pdf);base64,(.*)", str(data_url), re.S)
    if not m:
        return None, "Image पढ़ने लायक format में नहीं मिली।"
    key = _p7_gemini_key()
    is_pdf = m.group(1) == "application/pdf"
    if not is_pdf:
        _mt, _bd = _p7_shrink_image(m.group(1), m.group(2))
        m = re.match(r"(.*)", "x")   # placeholder, neeche naya match object jaisa use hoga
        class _M:
            def group(self, n, _v=(None, _mt, _bd)):
                return _v[n]
        m = _M()
    limit = 240   # badi sheet (kai paper) padhne me time lagta hai
    start = time.time()
    models = _p7_gemini_models(key)
    good = st.session_state.get("p7_gemini_good_model")   # pichhli baar jo chala, wahi pehle
    if good in models:
        models = [good] + [x for x in models if x != good]
    else:
        models = sorted(models, key=lambda n: "lite" not in n)   # tez (lite) model pehle
    last = "Gemini से जवाब नहीं मिला।"
    queue = list(models)
    rounds, busy = 1, []
    while queue or (busy and rounds < 3 and limit - (time.time() - start) > 20):
        if not queue:                 # sab busy the: thoda ruk kar dobara
            time.sleep(6 * rounds)
            rounds += 1
            queue, busy = busy, []
        model = queue.pop(0)
        left = limit - (time.time() - start)
        if left < 8:
            break
        config = {"temperature": 0, "responseMimeType": "application/json"}
        # zyada "sochna" band => jawab jaldi
        if model.startswith("gemini-2.5-flash"):
            config["thinkingConfig"] = {"thinkingBudget": 0}
        elif re.match(r"gemini-3", model):
            config["thinkingConfig"] = {"thinkingLevel": "low"}
        body = {"contents": [{"parts": [{"inline_data": {"mime_type": m.group(1), "data": m.group(2)}},
                                        {"text": prompt}]}],
                "generationConfig": config}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
        try:
            r = requests.post(url, headers=headers, json=body, timeout=min(left, 60 if not is_pdf else 150))
            if r.status_code == 400 and "thinking" in r.text.lower():
                config.pop("thinkingConfig", None)
                r = requests.post(url, headers=headers, json=body, timeout=max(8, limit - (time.time() - start)))
        except requests.exceptions.Timeout:
            last = "Gemini ने समय पर जवाब नहीं दिया (server busy) — थोड़ी देर बाद दोबारा Upload करें।"
            queue.sort(key=lambda n: "lite" not in n)   # time-out ke baad sabse tez (lite) model pehle
            continue
        except Exception as e:
            last = f"Gemini से connect नहीं हो पाया: {e}"
            continue
        if r.status_code == 200:
            try:
                parts = r.json()["candidates"][0]["content"]["parts"]
                txt = "".join(p.get("text", "") for p in parts if not p.get("thought"))
                i, j = txt.find("{"), txt.rfind("}")
                rows = list(json.loads(txt[i:j + 1]).get("rows", []))
            except Exception:
                last = "Gemini का जवाब समझ नहीं आया — साफ़ और सीधी photo दोबारा Upload करें।"
                continue
            st.session_state["p7_gemini_good_model"] = model
            return rows, None
        if r.status_code == 429:
            last = "Gemini की free limit (प्रति मिनट/दिन) पूरी हो गई — थोड़ी देर बाद कोशिश करें।"
        elif r.status_code in (400, 401, 403):
            return None, f"Gemini key/request में समस्या ({r.status_code}): {r.text[:200]}"
        else:
            if r.status_code == 404:
                st.session_state.pop("p7_gemini_model_list", None)
            last = f"Gemini error {r.status_code}: {r.text[:150]}"
            if r.status_code in (500, 502, 503, 504):
                busy.append(model)
                last = "Google ka Gemini server abhi busy hai (503). Kai baar koshish ki — 5-10 minute baad dobara Upload karein."
    return None, last


def _p7_match_ocr(ocr_rows, rolls):
    """Image se padhi rows ko list ke students se jodta hai: pehle Roll No. se, phir S. No. se.
    Jab dono taraf number wala Roll ho aur mel na khaye, to S. No. se nahi bharta (galat student me marks na jaayein)."""
    def norm(v):
        return re.sub(r"[\s./\-]+", "", re.sub(r"\.0+$", "", str(v).strip())).lower()
    rows = [o for o in ocr_rows if isinstance(o, dict)]
    by_roll, by_sno = {}, {}
    for o in rows:
        if norm(o.get("roll", "")):
            by_roll.setdefault(norm(o.get("roll", "")), o)
        if norm(o.get("s_no", "")):
            by_sno.setdefault(norm(o.get("s_no", "")), o)
    out = []
    for i, roll in enumerate(rolls):
        key = norm(roll)
        o = by_roll.get(key) if key else None
        if o is None:
            c = by_sno.get(str(i + 1))
            if c is not None:
                other = norm(c.get("roll", ""))
                if not (any(ch.isdigit() for ch in key) and any(ch.isdigit() for ch in other)):
                    o = c
        out.append(o)
    return out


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
        _client = anthropic.Anthropic(api_key=_key, timeout=90, max_retries=1)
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
# 📄 S7.1 — University Entry Foil: F1 jaisa Side-by-Side foil + F7 jaisa Data Entry / Save / Upload Image toolbar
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
  <button id="selBtn" type="button" style="display:none">☑️ Select</button>
  <button id="allBtn" type="button" style="display:none">✅ All Select</button>
  <button id="delBtn" type="button" style="display:none">⌫ Delete (0)</button>
  <button id="undoBtn" type="button" style="display:none">↩️ Undo</button>
  <button id="blankBtn" type="button">📄 Blank List</button>
  <button id="saveBtn" type="button">💾 Save to Database</button>
  <button id="uploadBtn" type="button">📤 Upload Image</button>
  <input id="imgInput" type="file" accept="image/*" style="display:none">
  <button id="camBtn" type="button">📷 Photo Khichein</button>
  <input id="camInput" type="file" accept="image/*" capture="environment" style="display:none">
  <button id="printBtn" type="button">🖨️ Print</button>
</div>
<div id="marksSet"></div>
<div id="blankSet"></div>
</div>
<div id="camBox" style="display:none;position:fixed;top:0;left:0;right:0;bottom:0;background:#000;z-index:99999;flex-direction:column;align-items:center;justify-content:center;gap:10px;">
  <div style="color:#fff;font:600 13px Arial;text-align:center;padding:0 10px;">📋 Marks wali list/copy poori frame me seedhi rakhein, roshni achhi ho, phir "Photo Lo" dabayein</div>
  <video id="camVid" autoplay playsinline muted style="max-width:96%;max-height:72%;background:#111;"></video>
  <div>
    <button id="camSnap" type="button" style="padding:10px 22px;font-size:16px;font-weight:bold;cursor:pointer;">📸 Photo Lo</button>
    <button id="camFlip" type="button" style="padding:10px 14px;font-size:16px;cursor:pointer;">🔄 Camera badlein</button>
    <button id="camClose" type="button" style="padding:10px 14px;font-size:16px;cursor:pointer;">✖ Band</button>
  </div>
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

  // 📷 Direct photo: live camera kholkar photo lo (na chale to phone ka camera / file chooser khulega)
  function camSend(src, w, h) {
    var MAXD = 2000, sc = Math.min(1, MAXD / Math.max(w, h));
    var cv = document.createElement('canvas');
    cv.width = Math.round(w * sc); cv.height = Math.round(h * sc);
    var cx = cv.getContext('2d');
    cx.fillStyle = '#fff'; cx.fillRect(0, 0, cv.width, cv.height);
    cx.drawImage(src, 0, 0, cv.width, cv.height);
    post("streamlit:setComponentValue", {value: {action: "ocr", nonce: String(Date.now()), sig: A.data_sig, image: cv.toDataURL('image/jpeg', 0.88)}, dataType: "json"});
  }
  var camBtn = document.getElementById('camBtn'), camInput = document.getElementById('camInput');
  var camBox = document.getElementById('camBox'), camVid = document.getElementById('camVid');
  var camStream = null, camFacing = 'environment';
  function camStop() {
    if (camStream) { camStream.getTracks().forEach(function(t) { t.stop(); }); camStream = null; }
    camVid.srcObject = null; camBox.style.display = 'none';
  }
  function camStart() {
    if (camStream) { camStream.getTracks().forEach(function(t) { t.stop(); }); camStream = null; }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) { camInput.value = ''; camInput.click(); return; }
    navigator.mediaDevices.getUserMedia({video: {facingMode: camFacing, width: {ideal: 2560}, height: {ideal: 1440}}, audio: false}).then(function(st) {
      camStream = st; camVid.srcObject = st; camBox.style.display = 'flex';
      try { camVid.play(); } catch (e) {}
    }).catch(function() {
      statusLbl.textContent = '⚠️ Live camera nahi khula (permission/device) — phone camera / file se photo chunein';
      camInput.value = ''; camInput.click();
    });
  }
  camBtn.addEventListener('click', camStart);
  document.getElementById('camClose').addEventListener('click', camStop);
  document.getElementById('camFlip').addEventListener('click', function() { camFacing = (camFacing === 'environment') ? 'user' : 'environment'; camStart(); });
  document.getElementById('camSnap').addEventListener('click', function() {
    if (!camVid.videoWidth) { return; }
    statusLbl.textContent = '⏳ Photo se numbers padh raha hoon...';
    camSend(camVid, camVid.videoWidth, camVid.videoHeight);
    camStop();
  });
  camInput.addEventListener('change', function() {
    var f = camInput.files && camInput.files[0];
    if (!f) { return; }
    statusLbl.textContent = '⏳ Photo padh raha hoon...';
    var rd = new FileReader();
    rd.onload = function() {
      var im = new Image();
      im.onload = function() { camSend(im, im.width, im.height); };
      im.onerror = function() { statusLbl.textContent = '❌ Photo khul nahi payi'; };
      im.src = rd.result;
    };
    rd.readAsDataURL(f);
  });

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
    btn.disabled = on; saveBtn.disabled = on; uploadBtn.disabled = on; camBtn.disabled = on;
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
      // Cursor hamesha text ke RIGHT (end) me aaye: focus / click par caret end me
      function caretEnd() {
        if (td.contentEditable !== 'true') { return; }
        try {
          var r = document.createRange(); r.selectNodeContents(td); r.collapse(false);
          var sl = window.getSelection(); sl.removeAllRanges(); sl.addRange(r);
        } catch (e) {}
      }
      td.addEventListener('focus', function() { caretEnd(); setTimeout(caretEnd, 0); });
      td.addEventListener('mouseup', function() { setTimeout(caretEnd, 0); });
      td.addEventListener('touchend', function() { setTimeout(caretEnd, 0); });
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
    camBtn.style.display = a.can_save ? '' : 'none';
    statusLbl.textContent = a.status || '';
    if (a.fill && a.fill.sig === a.data_sig && a.fill.nonce !== lastFillNonce) {
      lastFillNonce = a.fill.nonce;
      applyFill(a.fill);
    }
    post("streamlit:setFrameHeight", {height: 650});
  }

  // ☑️ Select mode + ⌨️ Ctrl+A / Ctrl+C / Backspace / Ctrl+Z
  (function() {
    var picked = [], undo = null, selecting = false;
    var selBtn = document.getElementById('selBtn'), allBtn = document.getElementById('allBtn');
    var delBtn = document.getElementById('delBtn'), undoBtn = document.getElementById('undoBtn');
    function cellsAll() { return Array.prototype.slice.call(document.querySelectorAll('#marksSet td.ed')); }
    function paint() {
      cellsAll().forEach(function(c) { c.style.backgroundColor = picked.indexOf(c) >= 0 ? '#9ec5fe' : ''; });
      delBtn.textContent = '⌫ Delete (' + picked.length + ')';
      delBtn.disabled = !picked.length;
      undoBtn.style.display = undo ? '' : 'none';
    }
    function unpick() { picked = []; paint(); }
    function touch(list) {
      list.forEach(function(c) {
        c.dispatchEvent(new Event('input', {bubbles: true}));
        c.dispatchEvent(new Event('blur'));
      });
    }
    function selectAll() {
      var all = cellsAll();
      if (!editing || !all.length || !all[0].offsetParent) { return false; }
      window.getSelection().removeAllRanges();
      if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
      picked = all; paint();
      return true;
    }
    function erase() {
      if (!picked.length) { return; }
      var list = picked.slice(); picked = [];
      undo = list.map(function(c) { return [c, c.textContent]; });
      list.forEach(function(c) { c.textContent = ''; });
      touch(list); paint();
    }
    function restore() {
      if (!undo) { return; }
      var back = undo; undo = null;
      back.forEach(function(x) { x[0].textContent = x[1]; });
      touch(back.map(function(x) { return x[0]; })); paint();
    }
    function setSelecting(on) {
      if (on && ((typeof blanking !== 'undefined' && blanking) || (typeof signing !== 'undefined' && signing))) { return; }
      if (on && !editing) { return; }
      selecting = on; picked = [];
      cellsAll().forEach(function(c) { c.contentEditable = (!on && editing) ? 'true' : 'false'; });   // select karte waqt keyboard na khule
      selBtn.textContent = on ? '✖️ Select बंद' : '☑️ Select';
      allBtn.style.display = delBtn.style.display = on ? '' : 'none';
      paint();
    }
    // Select button sirf Data Entry Mode me dikhe
    var wasEntry = false;
    new MutationObserver(function() {
      var on = document.body.classList.contains('entry');
      if (on === wasEntry) { return; }
      wasEntry = on;
      selBtn.style.display = on ? '' : 'none';
      if (!on) { undo = null; setSelecting(false); }
    }).observe(document.body, {attributes: true, attributeFilter: ['class']});
    selBtn.addEventListener('click', function() { setSelecting(!selecting); });
    allBtn.addEventListener('click', function() { if (picked.length === cellsAll().length) { unpick(); } else { selectAll(); } });
    delBtn.addEventListener('click', erase);
    undoBtn.addEventListener('click', restore);
    ['modeBtn', 'blankBtn', 'signBtn', 'saveBtn', 'printBtn'].forEach(function(id) {
      var el = document.getElementById(id);
      if (el) { el.addEventListener('click', function() { undo = null; setSelecting(false); }); }
    });
    document.addEventListener('click', function(e) {
      if (!selecting) { return; }
      var td = e.target.closest ? e.target.closest('#marksSet td.ed') : null;
      if (!td) { return; }
      var k = picked.indexOf(td);
      if (k >= 0) { picked.splice(k, 1); } else { picked.push(td); }
      paint();
    });
    document.addEventListener('keydown', function(e) {
      var k = (e.key || '').toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
      if (ctrl && k === 'a') {
        if (selectAll()) { e.preventDefault(); if (!selecting) { delBtn.style.display = ''; } }
      } else if (picked.length && (k === 'delete' || k === 'backspace')) {
        e.preventDefault(); erase();
      } else if (ctrl && k === 'z' && undo) {
        e.preventDefault(); restore();
      } else if (k === 'escape') { setSelecting(false); }
    }, true);
    document.addEventListener('copy', function(e) {
      if (!picked.length) { return; }
      var lines = [], last = null;
      cellsAll().forEach(function(c) {
        if (picked.indexOf(c) < 0) { return; }
        if (c.parentElement !== last) { last = c.parentElement; lines.push([]); }
        lines[lines.length - 1].push((c.textContent || '').trim());
      });
      e.clipboardData.setData('text/plain', lines.map(function(r) { return r.join('\t'); }).join('\n'));
      e.preventDefault();
    });
    document.addEventListener('mousedown', function(e) {
      if (!selecting && !(e.target.closest && e.target.closest('button'))) { unpick(); }
    });
  })();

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
    """S7.1 (University Entry Foil) ka alag two-way component (F5/F7 wale se bilkul alag folder/naam)."""
    import tempfile
    try:
        _base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _base = os.getcwd()
    for _root in (_base, tempfile.gettempdir()):
        try:
            _d = os.path.join(_root, "_p7_foil_component_uef_v4")
            os.makedirs(_d, exist_ok=True)
            with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
                _fh.write(_p7_pdf_inject(_UEF_SHELL_HTML))
            return components.declare_component("p7_foil_marks_component_uef_v4", path=_d)
        except Exception:
            continue
    return None


def _p7_uef_ocr_image(data_url):
    """S7.1 ki image (foil ki photo/screenshot) se sirf 'Marks Obtained (In Fig)' ke numbers padhta hai (Claude vision).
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
        _client = anthropic.Anthropic(api_key=_key, timeout=90, max_retries=1)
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
            _d = os.path.join(_root, "_p7_foil_component_v4")
            os.makedirs(_d, exist_ok=True)
            with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
                _fh.write(_p7_pdf_inject(_F5_SHELL_HTML))
            return components.declare_component("p7_foil_marks_component_v4", path=_d)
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
    # 📷 Jis column me photo (data:image...) hai, uski jagah Excel me asli photo lagegi (text nahi)
    _img_idx = [i for i in range(df_out.shape[1]) if df_out.iloc[:, i].astype(str).str.startswith("data:image").any()]
    _orig_img_vals = {_i: list(df_out.iloc[:, _i]) for _i in _img_idx}
    _df_x = df_out.copy()
    for _i in _img_idx:
        _df_x.isetitem(_i, [""] * len(_df_x))
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_out = _df_x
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
        if _img_idx:
            try:
                import base64 as _b64x
                from openpyxl.drawing.image import Image as _XlImg
                for _i in _img_idx:
                    _L = get_column_letter(_i + 1)
                    ws.column_dimensions[_L].width = 11
                    for _r, _v in enumerate(_orig_img_vals[_i], start=2):
                        if str(_v).startswith("data:image") and "," in str(_v):
                            _im = _XlImg(io.BytesIO(_b64x.b64decode(str(_v).split(",", 1)[1])))
                            _im.width, _im.height = 56, 70
                            ws.add_image(_im, f"{_L}{_r}")
                            ws.row_dimensions[_r].height = 56
            except Exception:
                pass
    return buf.getvalue()


def make_password_protected_zip(file_bytes, inner_filename, password, extra_files=None):
    """
    Diye gaye file bytes (e.g. .xlsx) ko ek AES-256 password-protected .zip me
    daal kar bytes return karta hai. Extract karte waqt sahi password na daalne par
    extraction fail ho jaata hai — yeh genuinely enforce hota hai (real, tested
    encryption; Excel-native 'open password' jaisi buggy library nahi).
    Requires: pyzipper (requirements.txt me `pyzipper` add karein).
    """
    if not password:   # password khali => normal (bina password ka) ZIP
        import zipfile as _plainzf
        _pb = io.BytesIO()
        with _plainzf.ZipFile(_pb, "w", _plainzf.ZIP_DEFLATED) as _pz:
            _pz.writestr(inner_filename, file_bytes)
            for _arc, _path in (extra_files or []):
                try:
                    _pz.write(_path, _arc, compress_type=_plainzf.ZIP_STORED if str(_arc).lower().endswith((".jpg", ".jpeg", ".png", ".webp")) else _plainzf.ZIP_DEFLATED)
                except Exception:
                    pass
        return _pb.getvalue()
    import pyzipper
    zip_buf = io.BytesIO()
    with pyzipper.AESZipFile(
        zip_buf, "w",
        compression=pyzipper.ZIP_DEFLATED,
        encryption=pyzipper.WZ_AES
    ) as zf:
        zf.setpassword(password.encode("utf-8"))
        zf.writestr(inner_filename, file_bytes)
        # 📷 extra_files = [(zip ke andar ka naam, disk path)] — photos wagairah (usi password se encrypted)
        for _arc, _path in (extra_files or []):
            try:
                zf.write(_path, _arc, compress_type=pyzipper.ZIP_STORED if str(_arc).lower().endswith((".jpg", ".jpeg", ".png", ".webp")) else pyzipper.ZIP_DEFLATED)
            except Exception:
                pass
    return zip_buf.getvalue()


def read_uploaded_file_as_csv_df(uploaded_file):
    """CSV / XLS / XLSX kuch bhi ho -> (convert to CSV if needed) -> DataFrame (sab text)."""
    name = uploaded_file.name.lower()
    if name.endswith(".zip"):
        # 📦 ZIP: andar ka pehla Excel / CSV file nikal kar wahi padhta hai (photos wagairah ignore). Password wali ZIP yahan nahi khulti.
        import zipfile as _zfr
        try:
            with _zfr.ZipFile(io.BytesIO(uploaded_file.getvalue())) as _z:
                _names = [n for n in _z.namelist() if not n.endswith("/") and not os.path.basename(n).startswith(("~$", "."))
                          and n.lower().endswith((".xlsx", ".xls", ".csv"))]
                if not _names:
                    raise ValueError("ZIP ke andar koi Excel / CSV file nahi mili")
                _inner = sorted(_names, key=lambda n: (not n.lower().endswith(".xlsx"), n))[0]
                _data = _z.read(_inner)
        except RuntimeError:
            raise ValueError("ZIP password-protected hai — pehle ZIP extract karke andar ki Excel file upload karein")
        class _InnerFile:
            def __init__(self, nm, b): self.name, self._b = nm, b
            def getvalue(self): return self._b
            def read(self): return self._b
        uploaded_file = _InnerFile(_inner, _data)
        name = _inner.lower()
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
    ("l1",   "h-line-1",    "2. कॉलेज का नाम",       18, "#E82D0A", "font-weight: bold; margin-bottom: 5px;"),
    ("l2",   "h-line-2",    "3. रिपोर्ट का टाइटल",    18, "#333333", "font-weight: bold; margin-bottom: 5px;"),
    ("l3",   "h-line-3",    "4. Subject (Current Year)", 16, "#555555", "font-style: italic;"),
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
    # 🏛️ "Institute of Law" line: college ke font se 2px bada (colour college wala hi)
    _l1_px, _l1_color = styles["l1"]
    css.append(f".h-line-inst {{ font-size: {_l1_px + 2}px; color: {_l1_color}; font-weight: bold; margin-bottom: 5px; }}")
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
    _pv = {k: (lbl, d_extra) for k, _c, lbl, _dp, _dc, d_extra in PRINT_HEADER_LINES}
    _pv_lg = _p8_logo_uri()
    _pv_img = f'<img src="{_pv_lg}" style="width:64px;height:64px;object-fit:contain;flex:none;">' if _pv_lg else ""
    _pv_sp = '<div style="width:64px;flex:none;"></div>' if _pv_lg else ""
    _l1_px, _l1_color = current_styles["l1"]
    _pv_lines = f'<div style="font-size:{_l1_px + 2}px; color:{_l1_color}; font-weight:bold; margin-bottom:5px;">Institute of Law — नमूना टेक्स्ट (Sample)</div>'
    for key in ("l1", "l3", "l2", "l4"):      # print jaisa hi order
        px, color = current_styles[key]
        label, extra = _pv[key]
        _pv_lines += f'<div style="font-size:{px}px; color:{color}; {extra}">{label} — नमूना टेक्स्ट (Sample)</div>'
    preview_html = ('<div style="border:1px dashed #C9973F; border-radius:6px; padding:10px 14px; background:#fff;">'
                    f'<div style="display:flex; align-items:center; gap:12px;">{_pv_img}'
                    f'<div style="flex:1; min-width:0; text-align:center;">{_pv_lines}</div>{_pv_sp}</div></div>')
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
P15_HIDDEN_GRID_COLUMNS = ["Application Number", "Payment Date", "Student Photo"]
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

def _college_full_name(text):
    """Kisi bhi purane/chhote college naam (KRG, Kamlaraja, PG (Auto.) ...) ko poore naam se badalta hai."""
    return re.sub(r"(?i)Govt\.?\s*(?:K\.?\s*R\.?\s*G\.?|Kamla\s*Raja(?:\s*Girls)?).*?College(?:\s*,\s*Gwalior)?(?:\s*\(M\.?\s*P\.?\))?",
                  "Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)", str(text))

DEFAULT_CREDENTIALS = {
    "admin": {"password": "admin15master", "role": "full_admin", "label": "👑 Super Admin (All 5 Panels Control)"},
    "p1_master": {"password": "mst1123", "role": "p1_role", "label": "🗄️ P1: Master List & Search"},
    "p2_lists": {"password": "lst1123", "role": "p2_role", "label": "📋 P2: List Manager"},
    "p3_admission": {"password": "adm2123", "role": "p3_role", "label": "🎓 P3: Admission Control Manager"},
    "p7_cce": {"password": "cce7123", "role": "p7_role", "label": "🖨️ P7: CCE panel & Foil Sheet Generator"},
    "p8_project": {"password": "prj8123", "role": "p8_role", "label": "🎓 P8: Project File"},
    "p9_result": {"password": "res9123", "role": "p9_role", "label": "📊 P9: Exam Result"},
}

DEFAULT_PANELS = {
    "P1": "Master List", "P2": "List Manager", "P3": "Admission panel", "P7": "CCE panel", "P8": "Project File", "P9": "Exam Result", "P14": "Leave Application", "P15": "Panel admin"
}

DEFAULT_COLUMNS = [
    "Academic Year", "Admission Year", "Admission Session", "Eligibility Name", "Admission Application Number",
    "Admission Date", "Unique ID", "Roll No.", "Application Enrollment No.",
    "Enrollment No.", "Student Name", "Father Name", "Mother Name", "Date of Birth",
    "Category", "Subject Code", "Subject", "Duration", "Mobile Number", "Mobile Number 2", "Email ID", "Address", "Status",
    "Current Year", "Application Number", "Student Abc Id", "Aadhar Card No.", "Gender", "Admission Category", "Degree",
    "Branch",
    "Admssion & Enrollment Fees", "Scholarship Name", "Payment Date", "Target Panel Visibility",
    "CCE Marks Obtained", "CCE Attendance Status", "Promotion Status", "Marks Obtained", "Result Status", "Exam Remarks",
    "Document Submit Status", "CCE-I", "CCE-II", "CCE-III", "CCE Total",
    "Student Photo"   # 📷 photo file ka naam (student_photos/ folder) — P15 grid me S.No. ke baad photo ban kar dikhta hai
]

# 🗑️ Ye 4 columns ab app se hata diye gaye hain (purani file/data me mile to chup-chaap hata diye jaate hain)
_REMOVED_OLD_COLS = ["Minor Subjects", "Vocational Subjects", "MDC Subjects", "PW/Ap/CE Subjects"]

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
            with open(CRED_FILE, "r") as f: _cr = json.load(f)
            # 🎓 P8 ka login purani saved file me na ho to memory me jod do (file nahi badalti)
            if isinstance(_cr, dict) and "p8_project" not in _cr: _cr["p8_project"] = DEFAULT_CREDENTIALS["p8_project"]
            if isinstance(_cr, dict) and "p9_result" not in _cr: _cr["p9_result"] = DEFAULT_CREDENTIALS["p9_result"]
            # 🔁 Panel renumbering (P1->P2 List Manager, P2->P3 Admission, naya P1 = Master List):
            #    purani saved file ke login (password wahi rahenge) naye panel numbers par shift kar do.
            if isinstance(_cr, dict) and "p3_admission" not in _cr:
                _old_adm = _cr.pop("p2_admission", None)
                _old_lst = _cr.pop("p1_lists", None)
                _new_cr = {}
                for _k, _v in _cr.items():
                    _new_cr[_k] = _v
                    if _k == "admin":
                        _new_cr["p1_master"] = _cr.get("p1_master", DEFAULT_CREDENTIALS["p1_master"])
                        _new_cr["p2_lists"] = dict(_old_lst or DEFAULT_CREDENTIALS["p2_lists"], role="p2_role", label=DEFAULT_CREDENTIALS["p2_lists"]["label"])
                        _new_cr["p3_admission"] = dict(_old_adm or DEFAULT_CREDENTIALS["p3_admission"], role="p3_role", label=DEFAULT_CREDENTIALS["p3_admission"]["label"])
                for _k in ("p1_master", "p2_lists", "p3_admission"):
                    if _k not in _new_cr:
                        _new_cr[_k] = DEFAULT_CREDENTIALS[_k]
                _cr = _new_cr
                try:
                    with open(CRED_FILE, "w") as _f: json.dump(_cr, _f)
                except Exception:
                    pass
            # P8 ka purana naam saved file me ho to naya naam dikhao
            if isinstance(_cr, dict) and isinstance(_cr.get("p8_project"), dict) and "Viva" in str(_cr["p8_project"].get("label", "")):
                _cr["p8_project"] = dict(_cr["p8_project"], label=DEFAULT_CREDENTIALS["p8_project"]["label"])
            return _cr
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
            # 🔁 Panel renumbering: purani file me P3 nahi hota -> purana P1 naam ab P2 ka, purana P2 naam ab P3 ka
            if isinstance(_pn, dict) and "P3" not in _pn:
                _pn_new = dict(_pn)
                _pn_new["P1"] = DEFAULT_PANELS["P1"]
                _pn_new["P2"] = _pn.get("P1", DEFAULT_PANELS["P2"])
                _pn_new["P3"] = _pn.get("P2", DEFAULT_PANELS["P3"])
                _pn = _pn_new
                try:
                    with open(PANEL_NAME_FILE, "w", encoding="utf-8") as f: json.dump(_pn, f, ensure_ascii=False, indent=4)
                except Exception:
                    pass
            for _pk, _pv in DEFAULT_PANELS.items():
                if isinstance(_pn, dict) and _pk not in _pn: _pn[_pk] = _pv
            if isinstance(_pn, dict) and _pn.get("P8") == "Project & Viva-Voce panel": _pn["P8"] = DEFAULT_PANELS["P8"]
            if isinstance(_pn, dict) and _pn.get("P14") in ("CL / OL Application", "Leave application"): _pn["P14"] = DEFAULT_PANELS["P14"]
            return _pn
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
    df = _load_live_data_cached().copy()
    for _c in DEFAULT_COLUMNS:          # purane cache me naya column (jaise Aadhar Card No.) na ho to khali bana do
        if _c not in df.columns:
            df[_c] = ""
    return df

@st.cache_data(show_spinner=False)
def _load_live_data_cached():
    if not os.path.exists(DB_FILE) or os.path.getsize(DB_FILE) == 0:
        df_empty = pd.DataFrame(columns=DEFAULT_COLUMNS)
        df_empty.to_csv(DB_FILE, index=False)
        return df_empty
    try:
        df = pd.read_csv(DB_FILE, dtype=str)
        df = df.drop(columns=[c for c in _REMOVED_OLD_COLS if c in df.columns])   # 🗑️ hataye gaye 4 columns purane data me ho to bhi na dikhein
        # 🧹 Purane test-version ke bache hue columns ("Sent To P15" / "P21 Saved") database se hamesha ke liye hatao
        _stale_cols = [c for c in ("Sent To P15", "P21 Saved") if c in df.columns]
        if _stale_cols:
            df = df.drop(columns=_stale_cols)
            df.to_csv(DB_FILE, index=False)
        for col in DEFAULT_COLUMNS:
            if col not in df.columns: df[col] = ""
        df = df.fillna("").reset_index(drop=True)
        # 🎓 Academic Year = Master DB ke "Admission Year" me sabse bada (latest) saal. Har row me wahi aata hai, apne aap nikalta hai.
        _ay_num = pd.to_numeric(df["Admission Year"], errors="coerce").dropna()
        df["Academic Year"] = str(int(_ay_num.max())) if not _ay_num.empty else ""
        df = df[[c for c in DEFAULT_COLUMNS if c in df.columns] + [c for c in df.columns if c not in DEFAULT_COLUMNS]]
        # 🔁 Panel renumbering: Admission panel ab P3 hai -> purane rows ka "Target Panel Visibility" P2 se P3 kar do (ek baar file me bhi save)
        _tpv = df["Target Panel Visibility"].astype(str).str.strip()
        if (_tpv == "P2").any():
            df.loc[_tpv == "P2", "Target Panel Visibility"] = "P3"
            try:
                df[[c for c in DEFAULT_COLUMNS if c in df.columns]].fillna("").astype(str).to_csv(DB_FILE, index=False)
            except Exception:
                pass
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
        df = sync_aadhar_by_enrollment(df)     # 🔗 same Enrollment No. -> same Aadhar
        return df
    except:
        return pd.DataFrame(columns=DEFAULT_COLUMNS)

# ---------- 🔗 Same Enrollment No. = same Aadhar No. ----------
_AAD_COL = "Aadhar Card No."

def _aad_enr_keys(df):
    """Har row ki Enrollment key. Khali / 'NA' / '-' / '0' jaise values ko joda nahi jata."""
    if "Enrollment No." not in df.columns:
        return pd.Series("", index=df.index)
    k = df["Enrollment No."].fillna("").astype(str).str.replace(r"\s+", "", regex=True).str.upper().str.replace(r"\.0+$", "", regex=True)
    return k.where(k.str.contains(r"[1-9]", regex=True), "")

def _aad_norm(df):
    """Aadhar ke sirf digits (spaces / dash ka farak nahi)."""
    return df[_AAD_COL].fillna("").astype(str).str.replace(r"\.0+$", "", regex=True).str.replace(r"\D", "", regex=True)

def sync_aadhar_by_enrollment(df, old=None):
    """Same Enrollment No. wali sabhi rows me ek hi Aadhar rakhta hai (df ko badalta aur lautata hai).
    - old diya ho aur group ki kisi row ka Aadhar abhi badla / hataya gaya ho -> wahi poore group me.
    - warna group me ek hi Aadhar ho -> khali rows me bhar do.
    - alag-alag Aadhar ho -> kuch nahi badalta (galat number apne aap copy na ho)."""
    if df.empty or _AAD_COL not in df.columns:
        return df
    keys, digs = _aad_enr_keys(df), _aad_norm(df)
    prev = {}
    if old is not None and not old.empty and _AAD_COL in old.columns and "Admission Application Number" in old.columns \
            and "Admission Application Number" in df.columns:
        def _ids(d):
            a = d["Admission Application Number"].fillna("").astype(str).str.strip()
            return list(zip(a, _aad_enr_keys(d), a.groupby([a, _aad_enr_keys(d)]).cumcount()))
        prev = dict(zip(_ids(old), _aad_norm(old)))
        now_ids = dict(zip(df.index, _ids(df)))
    for _, idx in keys[keys != ""].groupby(keys[keys != ""]).groups.items():
        if len(idx) < 2:
            continue
        changed = {digs[i] for i in idx if prev and now_ids[i] in prev and prev[now_ids[i]] != digs[i]}
        filled = {digs[i] for i in idx if digs[i]}
        if len(changed) == 1:
            d = changed.pop()
        elif not changed and len(filled) == 1:
            d = next(iter(filled))
        else:
            continue
        val = " ".join(d[k:k + 4] for k in range(0, len(d), 4))
        for i in idx:
            if digs[i] != d:
                df.at[i, _AAD_COL] = val
    return df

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

    # 🔗 Same Enrollment No. -> same Aadhar (jo abhi badla, wahi poore group me)
    try:
        _old = sync_aadhar_by_enrollment(pd.read_csv(DB_FILE, dtype=str).fillna(""))
    except Exception:
        _old = None
    df_temp = sync_aadhar_by_enrollment(df_temp, _old)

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
        df = df.drop(columns=[c for c in _REMOVED_OLD_COLS if c in df.columns])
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
# 🎓 P8 — PROJECT & VIVA-VOCE panel (Project File + Viva-Voce marks, Total auto, Absent, Print/PDF list)
# Marks yahan alag file me save hote hain (Master Database / CCE marks file ko koi chhed-chhad nahi).
# Key = (Scope [Subject | Semester/Year | Session]  +  Student Key [Application No. / Roll No.])
# ==========================================================
P8_MARKS_FILE = "project_viva_marks_database.csv"
P8_COLS = ["Scope", "Student Key", "Application Number", "Student Name", "Father Name", "Roll No.",
           "Subject", "Semester/Year", "Session", "Project", "Viva", "Total", "Exam Date", "Updated At"]

def _p8_fmt(v):
    """Marks text saaf karta hai: ''=>'' ; A/AB/Absent=>'AB' ; number=>round half-up integer ; baaki=>None (galat)."""
    v = " ".join(str(v).split())
    if v.lower() in ("", "nan", "none"):
        return ""
    if re.fullmatch(r"(?i)a(b|bs|bsent)?", v):
        return "AB"
    if re.fullmatch(r"[0-9]+(\.[0-9]+)?", v):
        from decimal import Decimal, ROUND_HALF_UP
        return str(int(Decimal(v).quantize(Decimal(1), rounding=ROUND_HALF_UP)))
    return None

def _p8_total(p, v):
    """Project + Viva = Total. Dono khali => ''. Dono AB => 'AB' (Absent)."""
    if p == "" and v == "":
        return ""
    if p == "AB" and v == "AB":
        return "AB"
    return str((int(p) if p.isdigit() else 0) + (int(v) if v.isdigit() else 0))

def p8_scope(subject, sem, session):
    return " | ".join(" ".join(str(x).split()) for x in (subject, sem, session))

def p8_default_max(subject):
    """Course ke hisaab se default max marks: (type, Project File, Viva-Voce).
    B.A. LL.B. (BALLB) => 10 + 10 = 20 | LL.M. (LLM) => 30 + 20 = 50 | baaki => 30 + 20."""
    s = re.sub(r"[^A-Z]", "", str(subject).upper())      # "B.A. LL.B." => "BALLB", "LL.M." => "LLM"
    if "BALLB" in s:
        return "BALLB", 10, 10
    if "LLM" in s:
        return "LLM", 30, 20
    return "DEFAULT", 30, 20

def p8_load():
    if not os.path.exists(P8_MARKS_FILE) or os.path.getsize(P8_MARKS_FILE) == 0:
        return pd.DataFrame(columns=P8_COLS)
    try:
        df = pd.read_csv(P8_MARKS_FILE, dtype=str).fillna("")
    except Exception:
        return pd.DataFrame(columns=P8_COLS)
    for c in P8_COLS:
        if c not in df.columns:
            df[c] = ""
    return df[P8_COLS].copy()

def p8_save(records, scope):
    """records: list of dict(key, app, name, father, roll, subject, sem, session, project, viva, total, date).
    Isi scope ke ISI student ki purani row badalti hai; dono marks khali ho to row hat jaati hai. Baaki sab jas-ka-tas."""
    df = p8_load()
    keys = {str(r["key"]) for r in records}
    df = df[~((df["Scope"] == scope) & (df["Student Key"].isin(keys)))]
    stamp = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
    new_rows = []
    for r in records:
        if r["project"] == "" and r["viva"] == "":
            continue
        new_rows.append({"Scope": scope, "Student Key": r["key"], "Application Number": r["app"],
                         "Student Name": r["name"], "Father Name": r["father"], "Roll No.": r["roll"],
                         "Subject": r["subject"], "Semester/Year": r["sem"], "Session": r["session"],
                         "Project": r["project"], "Viva": r["viva"], "Total": r["total"],
                         "Exam Date": r["date"], "Updated At": stamp})
    out = pd.concat([df, pd.DataFrame(new_rows, columns=P8_COLS)], ignore_index=True) if new_rows else df
    tmp = P8_MARKS_FILE + ".tmp"
    out.fillna("").astype(str).to_csv(tmp, index=False)
    os.replace(tmp, P8_MARKS_FILE)   # beech me band hone par bhi puri file kharab nahi hogi

def p8_excel_bytes(inst_line, date_line, class_line, rows, max_p, max_v, left_sig="Internal Examiner", right_sig="External Examiner", paper_line=""):
    """Print list jaisi hi Excel: heading, 7 columns, Absent merged, aur sabse neeche Internal / External Examiner signature."""
    from io import BytesIO
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, Border, Side
    wb = Workbook(); ws = wb.active; ws.title = "Project Viva"
    thin = Side(style="thin"); box = Border(left=thin, right=thin, top=thin, bottom=thin)
    ctr = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r_i, txt in enumerate([inst_line, "Project & Viva-Voce" + (f" ({date_line})" if date_line else ""), class_line], 1):
        ws.merge_cells(start_row=r_i, start_column=1, end_row=r_i, end_column=7)
        ws.cell(r_i, 1, txt).font = Font(bold=True, size=13 if r_i == 1 else 12)
        ws.cell(r_i, 1).alignment = ctr
    if str(paper_line or "").strip():   # 4th line: Class line ke neeche Paper name (row 4)
        ws.merge_cells(start_row=4, start_column=1, end_row=4, end_column=7)
        ws.cell(4, 1, str(paper_line).strip()).font = Font(bold=True, size=12)
        ws.cell(4, 1).alignment = ctr
    heads = ["S. No.", "Roll No.", "Name", "Father Name", f"Project File\n({max_p} Marks)", f"Viva-Voce\n({max_v} Marks)", f"Total Marks\n(Out of {max_p + max_v} Marks)"]
    hr = 5
    for ci, h in enumerate(heads, 1):
        cell = ws.cell(hr, ci, h.replace("\\n", "\n")); cell.font = Font(bold=True); cell.alignment = ctr; cell.border = box
    ws.row_dimensions[hr].height = 34
    r_i = hr
    for x in rows:
        r_i += 1
        vals = [x["sno"], x["roll"], x["name"], x["father"]]
        for ci, v in enumerate(vals, 1):
            cell = ws.cell(r_i, ci, v); cell.border = box
            cell.alignment = ctr if ci in (1, 2) else Alignment(vertical="center", wrap_text=True)
        if x["t"] == "AB":
            ws.merge_cells(start_row=r_i, start_column=5, end_row=r_i, end_column=7)
            ws.cell(r_i, 5, "Absent").alignment = ctr
            for ci in (5, 6, 7): ws.cell(r_i, ci).border = box
        else:
            for ci, v in zip((5, 6, 7), (x["p"], x["v"], x["t"])):
                cell = ws.cell(r_i, ci, int(v) if str(v).isdigit() else v); cell.alignment = ctr; cell.border = box
            ws.cell(r_i, 7).font = Font(bold=True)
    sr = r_i + 4   # list ke ant me, thodi khali jagah chhod kar signature
    ws.merge_cells(start_row=sr, start_column=1, end_row=sr, end_column=3)
    ws.merge_cells(start_row=sr, start_column=5, end_row=sr, end_column=7)
    for col, txt in ((1, left_sig), (5, right_sig)):
        cell = ws.cell(sr, col, txt); cell.font = Font(bold=True); cell.alignment = ctr
        cell.border = Border(top=thin)
    for ci, w in zip("ABCDEFG", (8, 14, 26, 28, 14, 14, 16)):
        ws.column_dimensions[ci].width = w
    ws.page_setup.orientation = "portrait"; ws.page_setup.fitToWidth = 1; ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    bio = BytesIO(); wb.save(bio); return bio.getvalue()

def _p8_paginate(rows, font_px, per_page=None, header_px=None, min_row_px=0, sig_block=True):
    """A4 page ki bachi hui jagah ke hisaab se rows baantta hai (koi fixed 20 nahi).
    Jitni rows page me aa sakti hain utni aati hain; lambe naam (2 line) ho to kam, chhote ho to zyada.
    Aakhri page par Internal/External signature ki jagah bhi bachai jaati hai."""
    f = float(font_px)
    line_h = f * 1.16                       # ek line ki ooonchai (px)
    pad = 5 * 2 + 1                         # td padding upar-neeche + border
    page_h = 277 * 96 / 25.4 - 28           # A4 (10mm margin) px me, minus .page padding
    head_h = (header_px or _p8_head_px(f)) + 12 + 4.2 * line_h + 14 + 20   # upar ka header + table header (max 4 lines) + margin
    foot_h = 8 + line_h * 0.85 + 6          # "Page x of y"
    sig_h = 46 + 6 + line_h + 4 + 10 if sig_block else 0   # signature block (Sign. List me nahi hota)
    body_h = (page_h - head_h - foot_h) * (0.93 if f <= 18 else 0.85)   # safety (browser/PDF farak ke liye)
    text_w = 670.0                          # A4 print me table ki chaudai (px)
    _aw = {**{c: 556 for c in "0123456789abdeghnopqu"}, **dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
           (667,667,722,722,667,611,778,722,278,500,667,556,833,722,778,667,778,722,667,611,722,667,944,667,667,611))),
           **{c: 500 for c in "cksvxyz"}, **{c: 278 for c in " .,:!/ft"}, **{c: 222 for c in "ijl"}, "m": 833, "w": 722, "r": 333,
           "'": 191, "-": 333, "(": 333, ")": 333}
    def _w(txt):                            # Arial ke hisaab se text ki chaudai (px); Hindi/anya akshar ~0.65em
        return sum(_aw.get(c, 650) for c in str(txt)) / 1000.0 * f
    def lines(txt, pct):
        avail = max(20.0, text_w * pct / 100.0 - 12)
        return max(1, -(-int(_w(txt) * 1.04) // int(avail)))   # 4% word-wrap ka margin
    def row_h(r):
        n = max(lines(r.get("name", ""), 22), lines(r.get("father", ""), 25), lines(r.get("roll", ""), 13))
        return max(n * line_h + pad, min_row_px)   # Sign. List ki unchi rows ka bhi hisaab
    pages, cur, used = [], [], 0.0
    for r in rows:
        h = row_h(r)
        if cur and (used + h > body_h or (per_page and len(cur) >= per_page)):
            pages.append(cur); cur, used = [], 0.0
        cur.append(r); used += h
    if cur:
        # aakhri page par signature na sama paye to kuch rows agle page par bhej do
        if len(cur) > 1 and used + sig_h > body_h:
            pages.append(cur[:-1]); cur = cur[-1:]   # last row signature ke saath agle page par
        pages.append(cur)
    return pages or [[]]

def _p8_logo_uri():
    """P8 header ke baayein taraf ka 'institute logo.jpg' (safed kinara kaat kar; nahi mila to '')."""
    try:
        f = _institute_logo_file()
        return _p8_trimmed_logo(f, os.path.getmtime(f)) if f else ""
    except Exception:
        return ""

@st.cache_data(show_spinner=False)
def _p8_trimmed_logo(path, mtime, size=360):
    """Logo ke chaaron taraf ki khali (safed) jagah hata kar square banata hai, taaki header me logo poora bada dikhe."""
    from PIL import Image, ImageOps, ImageChops
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    im = bg.convert("RGB")
    diff = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).convert("L")
    box = diff.point(lambda v: 255 if v > 24 else 0).getbbox()
    if box:
        im = im.crop(box)
    im = ImageOps.pad(im, (size, size), color=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=90)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

# header ki har line: (font size em, line-height)
_P8_HD = {"n1": (1.55, 1.2), "n2": (1.04, 1.25), "t1": (1.16, 1.3), "t2": (1.04, 1.3)}

def _p8_inst_lines(inst_line):
    t = str(inst_line or "").strip()
    m = re.match(r"(?i)^\s*institute of law\s*,\s*(.+)$", t)
    lines = ["Institute of Law", m.group(1).strip()] if m else [t]
    lines = [_college_full_name(x) for x in lines]   # purana/chhota naam ho to poora naam
    # lamba naam ajeeb jagah se na toote: sheher wala hissa agli line me
    return [y for x in lines for y in re.sub(r"(College,)\s*(Gwalior)", "\\1\n\\2", x).split("\n")]

def _p8_head_layout(font_px, inst_line="", date_line="", class_line="", paper_line=""):
    """Header ki lines, logo ka size aur kul unchai (px). Logo ka size text ki unchai ke hisaab se banta hai."""
    f = float(font_px)
    names = _p8_inst_lines(inst_line)
    items = [("n1", names[0])] + [("n2", x) for x in names[1:]]
    items.append(("t1", "Project & Viva-Voce" + (f" ({date_line})" if date_line else "")))
    items += [("t2", str(x).strip()) for x in (class_line, paper_line) if str(x or "").strip()]
    logo, text_h = 6.0 * f, 0.0
    for _ in range(2):   # logo bada hone par text ki jagah ghatti hai, isliye do baar hisaab
        logo = min(max(text_h, 6.0 * f), 112.0)
        avail = max(200.0, 680.0 - 2 * (logo + 14))
        text_h = 0.0
        for k, txt in items:
            size, lh = _P8_HD[k]
            rows_n = max(1, -(-int(len(txt) * 0.58 * size * f) // int(avail)))
            text_h += rows_n * size * f * lh
        text_h += 9   # naam aur Project line ke beech ki rekha
    logo = int(round(min(max(text_h, 6.0 * f), 112.0)))
    total = max(text_h, logo) + 8 + 4   # neeche padding + double line
    return names, items, logo, total

def _p8_head_px(font_px, inst_line="Institute of Law, Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)",
                date_line="00-00-0000", class_line="Class", paper_line=""):
    return _p8_head_layout(font_px, inst_line, date_line, class_line, paper_line)[3]

def _p8_header_html(inst_line, date_line="", class_line="", paper_line="", font_px=14, title="Project & Viva-Voce"):
    """List ke upar ka poora header: baayein logo, beech me Institute / College / Project & Viva-Voce / Class / Paper, neeche double line."""
    esc = _html_escape_lib.escape
    names, items, logo, _ = _p8_head_layout(font_px, inst_line, date_line, class_line, paper_line)
    parts = []
    for i, (k, txt) in enumerate(items):
        if k == "t1":
            txt = title + (f" ({date_line})" if date_line else "")
            parts.append('<div class="rule8"></div>')
        parts.append(f'<div class="{k}">{esc(txt)}</div>')
    lg = _p8_logo_uri()
    box = f'width:{logo}px;height:{logo}px'
    img = f'<img class="lg8" src="{lg}" alt="" style="{box}">' if lg else ''
    sp = f'<div class="sp8" style="width:{logo}px"></div>' if lg else ''
    return f'<div class="hd8">{img}<div class="ht8">' + "".join(parts) + f'</div>{sp}</div>'

def _p8_header_css():
    return (
        ".hd8{display:flex;align-items:center;justify-content:center;gap:14px;padding-bottom:8px;border-bottom:4px double #000;}"
        ".hd8 .lg8{object-fit:contain;flex:none;}.hd8 .sp8{flex:none;}.hd8 .ht8{flex:1 1 auto;min-width:0;text-align:center;font-weight:700;}"
        + "".join(f".hd8 .{k}{{font-size:{v[0]}em;line-height:{v[1]};}}" for k, v in _P8_HD.items())
        + ".hd8 .n1{text-transform:uppercase;}.hd8 .rule8{width:60%;margin:4px auto;border-top:1px solid #000;}"
    )

def p8_sign_pages(inst_line, date_line, class_line, rows, font_px=14, per_page=16,
                  left_sig="Internal Examiner", right_sig="External Examiner", paper_line=""):
    """📝 Student Sign. List: S. No. | Roll No. | Name | Father Name | Signature (marks nahi) — P7 ki Sign. List jaisi, rows unchi."""
    esc = _html_escape_lib.escape
    chunks = _p8_paginate(rows, font_px, per_page, _p8_head_px(font_px, inst_line, date_line, class_line, paper_line), min_row_px=51, sig_block=True)
    pages = []
    for pi, chunk in enumerate(chunks, 1):
        body = "".join(f'<tr><td class="c">{r["sno"]}</td><td class="c">{esc(r["roll"])}</td>'
                       f'<td>{esc(r["name"])}</td><td>{esc(r["father"])}</td><td></td></tr>' for r in chunk)
        pages.append(
            '<div class="page sg">'
            + _p8_header_html(inst_line, date_line, class_line, paper_line, font_px, "Project & Viva-Voce \u2014 Student Sign. List")
            + '<table><thead><tr><th style="width:7%">S. No.</th><th style="width:14%">Roll No.</th>'
            '<th style="width:26%">Name</th><th style="width:26%">Father Name</th><th style="width:27%">Signature</th></tr></thead>'
            f'<tbody>{body}</tbody></table>'
            + (f'<div class="sig"><span>{esc(left_sig)}</span><span>{esc(right_sig)}</span></div>' if pi == len(chunks) else '')
            + f'<div class="pg">Page {pi} of {len(chunks)}</div></div>')
    return "".join(pages)

def p8_build_html(inst_line, date_line, class_line, rows, max_p, max_v, font_px=14, per_page=None,
                  left_sig="Internal Examiner", right_sig="External Examiner", paper_line=""):
    """Photo jaisa A4 list: Institute / Project & Viva-Voce (date) / Class line, fir
    S. No. | Roll No. | Name | Father Name | Project File | Viva-Voce | Total Marks.
    Har page par jitni rows A4 me aa sakein utni (fixed 20 nahi); per_page dene par wo upper limit ban jaati hai."""
    esc = _html_escape_lib.escape
    chunks = _p8_paginate(rows, font_px, per_page, _p8_head_px(font_px, inst_line, date_line, class_line, paper_line))
    pages = []
    for pi, chunk in enumerate(chunks, 1):
        body = []
        for r in chunk:
            if r["t"] == "AB":
                marks = '<td colspan="3" class="ab">&mdash;&mdash;&mdash;&mdash; Absent &mdash;&mdash;&mdash;&mdash;</td>'
            else:
                marks = f'<td class="c">{esc(r["p"])}</td><td class="c">{esc(r["v"])}</td><td class="c b">{esc(r["t"])}</td>'
            body.append(f'<tr><td class="c">{r["sno"]}</td><td class="c">{esc(r["roll"])}</td>'
                        f'<td>{esc(r["name"])}</td><td>{esc(r["father"])}</td>{marks}</tr>')
        pages.append(
            '<div class="page">'
            + _p8_header_html(inst_line, date_line, class_line, paper_line, font_px)
            + '<table><thead><tr><th style="width:6%">S. No.</th><th style="width:13%">Roll No.</th>'
            '<th style="width:22%">Name</th><th style="width:25%">Father Name</th>'
            f'<th style="width:12%">Project File<br>({max_p} Marks)</th><th style="width:11%">Viva-Voce<br>({max_v} Marks)</th>'
            f'<th style="width:11%">Total Marks<br>(Out of {max_p + max_v} Marks)</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table>'
            + (f'<div class="sig"><span>{esc(left_sig)}</span><span>{esc(right_sig)}</span></div>' if pi == len(chunks) else '')
            + f'<div class="pg">Page {pi} of {len(chunks)}</div></div>')
    css = (
        "html,body{margin:0;padding:0;background:#fff;font-family:Arial,Helvetica,sans-serif;}"
        f".page{{box-sizing:border-box;width:100%;max-width:820px;margin:0 auto 14px;padding:14px 18px;page-break-after:always;font-size:{font_px}px;color:#000;}}"
        ".h1{font-weight:700;text-align:center;font-size:1.15em;}.h2{font-weight:700;text-align:center;font-size:1.05em;margin-top:2px;}"
        "table{width:100%;border-collapse:collapse;margin-top:12px;table-layout:fixed;}"
        "th,td{border:1px solid #000;padding:5px 6px;word-wrap:break-word;vertical-align:middle;}th{font-size:.92em;}tr{page-break-inside:avoid;}"
        "td.c,th{text-align:center;}td.b{font-weight:700;}td.ab{text-align:center;color:#c00;font-weight:600;}"
        ".sig{display:flex;justify-content:space-between;margin:46px 8px 6px;font-weight:600;}.sig span{border-top:1px solid #000;padding-top:4px;min-width:150px;text-align:center;}"
        ".pg{text-align:center;font-size:.85em;margin-top:8px;}"
        + _p8_header_css() +
        ".bar{position:sticky;top:0;z-index:50;background:#f4f4f4;padding:6px 8px;text-align:right;border-bottom:1px solid #ccc;}"
        ".bar button{padding:5px 12px;margin-left:6px;cursor:pointer;}"
        "@media print{.bar{display:none !important;}@page{size:A4 portrait;margin:10mm;}.page{max-width:none;margin:0;position:relative;box-sizing:border-box;min-height:272mm;padding-bottom:10mm !important;}.pg{position:absolute;left:0;right:0;bottom:3mm;margin:0 !important;}}"
    )
    return ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>' + css + '</style></head><body>'
            '<div class="bar"><span class="exam" style="display:none">Project and Viva-Voce</span>'
            '<button type="button" onclick="window.print()">🖨️ Print</button></div>'
            '<div id="sw">' + "".join(pages) + '</div></body></html>')

# ==========================================================
# 🎓 P8 FOIL — P7 jaisa toolbar: ✏️ Data Entry Mode | 📄 Blank List | 💾 Save to Database | 📤 Upload Image | 🖨️ Print | 📄 PDF
# Project File + Viva-Voce marks seedhe list (foil) me hi bharo; Total apne-aap; AB => Absent.
# ==========================================================
def p8_foil_css(font_px=14):
    return (
        "html,body{margin:0;padding:0;background:#fff;font-family:Arial,Helvetica,sans-serif;}"
        f".page{{box-sizing:border-box;width:100%;max-width:820px;margin:0 auto 14px;padding:14px 18px;page-break-after:always;font-size:{int(font_px)}px;color:#000;}}"
        ".h1{font-weight:700;text-align:center;font-size:1.15em;}.h2{font-weight:700;text-align:center;font-size:1.05em;margin-top:2px;}"
        "table{width:100%;border-collapse:collapse;margin-top:12px;table-layout:fixed;}"
        "th,td{border:1px solid #000;padding:5px 6px;word-wrap:break-word;vertical-align:middle;}th{font-size:.92em;}tr{page-break-inside:avoid;}"
        "td.c,th{text-align:center;}td.b{font-weight:700;}.ab{color:#c00;font-weight:700;-webkit-print-color-adjust:exact;print-color-adjust:exact;}"
        ".sig{display:flex;justify-content:space-between;margin:46px 8px 6px;font-weight:600;}.sig span{border-top:1px solid #000;padding-top:4px;min-width:150px;text-align:center;}"
        ".pg{text-align:center;font-size:.85em;margin-top:8px;}"
        + _p8_header_css() +
        ".bar{position:sticky;top:0;z-index:50;background:#f4f4f4;padding:6px 8px;text-align:right;border-bottom:1px solid #ccc;font-size:14px;}"
        ".bar button{padding:5px 12px;margin:2px 0 2px 6px;cursor:pointer;}.bar button:disabled{opacity:.45;cursor:not-allowed;}"
        "#statusLbl{margin-right:8px;font-weight:600;}#modeLbl{margin-right:8px;}"
        "body.entry td.ed{outline:1px dashed #c9a400;outline-offset:-2px;}body.entry td.ed:focus{outline:2px solid #0b57d0;}"
        "td.over{background:#ffd6d6;}"
        "#blankSet{display:none;}body.blankmode #blankSet{display:block;}body.blankmode #marksSet{display:none;}"
        "#blankSet td{height:24px;}"
        "#signSet{display:none;}body.signmode #signSet{display:block;}body.signmode #marksSet,body.signmode #blankSet{display:none;}"
        ".sg td{height:40px;}"
        "@media print{.bar{display:none !important;}@page{size:A4 portrait;margin:10mm;}html,body{overflow:visible !important;height:auto !important;}#sw{height:auto !important;overflow:visible !important;}.page{max-width:none;margin:0;position:relative;box-sizing:border-box;min-height:272mm;padding-bottom:10mm !important;}.pg{position:absolute;left:0;right:0;bottom:3mm;margin:0 !important;}td.over{background:none;}}"
    )


def p8_foil_pages(inst_line, date_line, class_line, rows, max_p, max_v, font_px=14, blank=False, per_page=None,
                  left_sig="Internal Examiner", right_sig="External Examiner", paper_line=""):
    """Foil ke pages (sirf <div class="page">...). blank=False: Project/Viva ke khane editable (td.ed) + Total;
    blank=True: wahi list par marks ke khane khali (haath se bharne ke liye)."""
    esc = _html_escape_lib.escape
    chunks = _p8_paginate(rows, font_px, per_page, _p8_head_px(font_px, inst_line, date_line, class_line, paper_line))
    pages = []
    for pi, chunk in enumerate(chunks, 1):
        body = []
        for r in chunk:
            if blank:
                marks = '<td class="c"></td><td class="c"></td><td class="c b"></td>'
            else:
                _ab_p = ' ab' if r["p"] == "AB" else ''
                _ab_v = ' ab' if r["v"] == "AB" else ''
                _tot = '<span class="ab">Absent</span>' if r["t"] == "AB" else esc(r["t"])
                marks = (f'<td class="c ed{_ab_p}">{esc(r["p"])}</td><td class="c ed{_ab_v}">{esc(r["v"])}</td>'
                         f'<td class="c b tot">{_tot}</td>')
            body.append(f'<tr><td class="c">{r["sno"]}</td><td class="c">{esc(r["roll"])}</td>'
                        f'<td>{esc(r["name"])}</td><td>{esc(r["father"])}</td>{marks}</tr>')
        pages.append(
            '<div class="page">'
            + _p8_header_html(inst_line, date_line, class_line, paper_line, font_px)
            + '<table><thead><tr><th style="width:6%">S. No.</th><th style="width:13%">Roll No.</th>'
            '<th style="width:22%">Name</th><th style="width:25%">Father Name</th>'
            f'<th style="width:12%">Project File<br>({max_p} Marks)</th><th style="width:11%">Viva-Voce<br>({max_v} Marks)</th>'
            f'<th style="width:11%">Total Marks<br>(Out of {max_p + max_v} Marks)</th></tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table>'
            + (f'<div class="sig"><span>{esc(left_sig)}</span><span>{esc(right_sig)}</span></div>' if pi == len(chunks) else '')
            + f'<div class="pg">Page {pi} of {len(chunks)}</div></div>')
    return "".join(pages)


_P8_FOIL_SHELL_HTML = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>html,body{overflow:hidden !important;}#sw{height:634px;max-height:calc(100vh - 8px);overflow-y:scroll;overflow-x:auto;box-sizing:border-box;}@media print{html,body{overflow:visible !important;height:auto !important;}#sw{height:auto !important;overflow:visible !important;}}</style>
<style id="dyn"></style>
</head>
<body>
<div id="sw">
<div class="bar">
  <span class="exam" style="display:none">Project and Viva-Voce</span>
  <span id="statusLbl"></span>
  <span id="modeLbl">Mode: 🖨️ Print Ready</span>
  <button id="modeBtn" type="button">✏️ Data Entry Mode</button>
  <button id="blankBtn" type="button">📄 Blank List</button>
  <button id="signBtn" type="button">📝 Sign. List</button>
  <button id="saveBtn" type="button">💾 Save to Database</button>
  <button id="uploadBtn" type="button">📤 Upload Image</button>
  <input id="imgInput" type="file" accept="image/*" style="display:none">
  <button id="printBtn" type="button">🖨️ Print</button>
</div>
<div id="marksSet"></div>
<div id="blankSet"></div>
<div id="signSet"></div>
</div>
<script>
  var A = null, domSig = null, cells = [], editing = false, blanking = false, lastFillNonce = null;
  var MAXP = 0, MAXV = 0;
  var btn = document.getElementById('modeBtn'), lbl = document.getElementById('modeLbl');
  var blankBtn = document.getElementById('blankBtn'), saveBtn = document.getElementById('saveBtn');
  var signBtn = document.getElementById('signBtn'), signing = false;
  var statusLbl = document.getElementById('statusLbl');
  var uploadBtn = document.getElementById('uploadBtn'), imgInput = document.getElementById('imgInput');

  function post(type, data) {
    var m = {isStreamlitMessage: true, type: type};
    for (var k in data) { m[k] = data[k]; }
    window.parent.postMessage(m, "*");
  }
  function normMark(t) {
    t = (t || '').replace(/\s+/g, ' ').trim();
    if (/^a(b|bs|bsent)?$/i.test(t)) { return 'AB'; }
    if (/^[0-9]+([.][0-9]+)?$/.test(t)) { return String(Math.floor(parseFloat(t) + 0.5)); }
    return t;
  }
  function normCell(td) { var o = td.textContent || ''; var n = normMark(o); if (n !== o) { td.textContent = n; } return n; }

  // Project + Viva = Total. Dono khali => khali. Dono AB => Absent. Max se zyada => laal khana.
  function calcRow(tr) {
    var eds = tr.querySelectorAll('td.ed'), tot = tr.querySelector('td.tot');
    if (eds.length < 2 || !tot) { return; }
    var p = (eds[0].textContent || '').trim().toUpperCase(), v = (eds[1].textContent || '').trim().toUpperCase();
    eds[0].classList.toggle('ab', p === 'AB'); eds[1].classList.toggle('ab', v === 'AB');
    var pn = parseFloat(p), vn = parseFloat(v);
    eds[0].classList.toggle('over', !isNaN(pn) && MAXP > 0 && pn > MAXP);
    eds[1].classList.toggle('over', !isNaN(vn) && MAXV > 0 && vn > MAXV);
    if (p === '' && v === '') { tot.innerHTML = ''; return; }
    if (p === 'AB' && v === 'AB') { tot.innerHTML = '<span class="ab">Absent</span>'; return; }
    var s = (isNaN(pn) ? 0 : pn) + (isNaN(vn) ? 0 : vn);
    tot.textContent = String(Math.round(s));
  }

  // 📤 Image upload: photo/screenshot chhota karke Python ko bhejte hain; wahan se padhe hue numbers wapas cells me bharte hain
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

  // OCR se aaye numbers cells me bharo (sirf non-empty values), phir Total dobara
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

  function setBlank(on) {
    if (on && editing) { setMode(false); }
    if (on && signing) { setSign(false); }
    blanking = on;
    document.body.classList.toggle('blankmode', on);
    blankBtn.textContent = on ? '↩️ Marks List (वापस)' : '📄 Blank List';
    btn.disabled = on; saveBtn.disabled = on; uploadBtn.disabled = on; signBtn.disabled = on;
    lbl.textContent = on ? 'Mode: 📄 Blank List' : 'Mode: 🖨️ Print Ready';
  }
  function setSign(on) {
    if (on && editing) { setMode(false); }
    if (on && blanking) { setBlank(false); }
    signing = on;
    document.body.classList.toggle('signmode', on);
    signBtn.textContent = on ? '↩️ Marks List (वापस)' : '📝 Sign. List';
    btn.disabled = on; saveBtn.disabled = on; uploadBtn.disabled = on; blankBtn.disabled = on;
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
  blankBtn.addEventListener('click', function() { setBlank(!blanking); });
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
    document.getElementById('blankSet').innerHTML = a.blank_html;
    document.getElementById('signSet').innerHTML = a.sign_html || '';
    MAXP = a.max_p; MAXV = a.max_v;
    cells = Array.prototype.slice.call(document.querySelectorAll('#marksSet td.ed'));
    cells.forEach(function(td, i) {
      td.addEventListener('keydown', function(e) {
        if (e.key === 'Enter') {            // Enter => usi column me ek row neeche
          e.preventDefault();
          var nxt = cells[i + 2];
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
    lbl.textContent = blanking ? 'Mode: 📄 Blank List' : (signing ? 'Mode: 📝 Sign. List' : 'Mode: 🖨️ Print Ready');
  }

  function onRender(a) {
    A = a;
    document.getElementById('dyn').textContent = a.css;
    if (a.dom_sig !== domSig) { domSig = a.dom_sig; build(a); }
    btn.style.display = a.can_save ? '' : 'none';
    saveBtn.style.display = a.can_save ? '' : 'none';
    uploadBtn.style.display = a.can_save ? '' : 'none';
    statusLbl.textContent = a.status || '';
    if (a.fill && a.fill.sig === a.data_sig && a.fill.nonce !== lastFillNonce) {
      lastFillNonce = a.fill.nonce;
      applyFill(a.fill);
    }
    post("streamlit:setFrameHeight", {height: 650});
  }

  // ⌨️ Ctrl+A = saare marks cells select, Ctrl+C = copy, Delete = khali, Ctrl+Z = wapas
  (function() {
    var picked = [], undo = null;
    function unpick() { picked.forEach(function(c) { c.style.backgroundColor = ''; }); picked = []; }
    function touch(list) {
      list.forEach(function(c) {
        c.dispatchEvent(new Event('input', {bubbles: true}));
        c.dispatchEvent(new Event('blur'));
      });
    }
    document.addEventListener('keydown', function(e) {
      var k = (e.key || '').toLowerCase(), ctrl = e.ctrlKey || e.metaKey;
      if (ctrl && k === 'a') {
        var all = Array.prototype.slice.call(document.querySelectorAll('#marksSet td.ed'));
        if (!all.length || !all[0].offsetParent) { return; }
        e.preventDefault(); unpick(); picked = all;
        window.getSelection().removeAllRanges();
        if (document.activeElement && document.activeElement.blur) { document.activeElement.blur(); }
        picked.forEach(function(c) { c.style.backgroundColor = '#9ec5fe'; });
      } else if (picked.length && (k === 'delete' || k === 'backspace')) {
        e.preventDefault();
        var list = picked.slice(); unpick();
        undo = list.map(function(c) { return [c, c.textContent]; });
        list.forEach(function(c) { c.textContent = ''; });
        touch(list);
      } else if (ctrl && k === 'z' && undo) {
        e.preventDefault();
        var back = undo; undo = null;
        back.forEach(function(x) { x[0].textContent = x[1]; });
        touch(back.map(function(x) { return x[0]; }));
      } else if (k === 'escape') { unpick(); }
    }, true);
    document.addEventListener('copy', function(e) {
      if (!picked.length) { return; }
      var lines = [], last = null;
      picked.forEach(function(c) {
        if (c.parentElement !== last) { last = c.parentElement; lines.push([]); }
        lines[lines.length - 1].push((c.textContent || '').trim());
      });
      e.clipboardData.setData('text/plain', lines.map(function(r) { return r.join('\t'); }).join('\n'));
      e.preventDefault();
    });
    document.addEventListener('mousedown', unpick);
  })();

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
def _p8_get_foil_component():
    """P8 ka alag two-way component (P7 ke components se bilkul alag folder/naam)."""
    import tempfile
    try:
        _base = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        _base = os.getcwd()
    for _root in (_base, tempfile.gettempdir()):
        try:
            _d = os.path.join(_root, "_p8_foil_component_v3")
            os.makedirs(_d, exist_ok=True)
            with open(os.path.join(_d, "index.html"), "w", encoding="utf-8") as _fh:
                _fh.write(_p7_pdf_inject(_P8_FOIL_SHELL_HTML))
            return components.declare_component("p8_foil_marks_component_v3", path=_d)
        except Exception:
            continue
    return None


def _p8_ocr_image(data_url):
    """P8 ki image (Project & Viva-Voce list ki photo/screenshot) se Project File aur Viva-Voce ke numbers padhta hai.
    Return: (rows, error). rows = [{"s_no": "1", "roll": "25360001", "project": "08", "viva": "07"}, ...]"""
    import re as _re, json as _json
    _prompt = (
        "This image is a 'Project & Viva-Voce' marks list for college students. The table has columns: S. No., Roll No., Name, Father Name, "
        "Project File marks, Viva-Voce marks and Total Marks. An absent student may show the word Absent across the marks columns.\n"
        "Read EVERY student row. For each row return the S. No., the Roll No. (or the text printed in that column), the Project File marks "
        "and the Viva-Voce marks. Do NOT return the Total column.\n"
        "Rules: marks are numbers or the text AB for absent (if the row says Absent, return AB for both project and viva). If a cell is empty or "
        "you cannot read it with certainty, use an empty string \"\" - never guess or calculate.\n"
        "Return ONLY valid JSON, no markdown, in exactly this shape:\n"
        '{"rows":[{"s_no":"1","roll":"25360001","project":"08","viva":"07"},{"s_no":"2","roll":"25360002","project":"AB","viva":"AB"}]}'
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
        _client = anthropic.Anthropic(api_key=_key, timeout=90, max_retries=1)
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
        return list(_json.loads(_txt[_a:_b2 + 1]).get("rows", [])), None
    except Exception as _e:
        return None, f"Image पढ़ने में समस्या: {_e}"


# ==========================================================
# 💾 CCE MARK BACKUP EXCEL
#   File  : cce_mark_backups/CCE Mark Backup - <Session>.xlsx   (jaise "CCE Mark Backup - 2026-27.xlsx")
#   Sheet : har Examination ki ek alag sheet, sheet ka naam = Examination ka naam (jaise "B.A. LL.B. (Law) I Semester")
#   Layout: S. No. | Admission Application No. | Student Name | Father Name | Mother Name | Unique ID | Roll No. | Paper-1..N (CCE-1, CCE-2, CCE-3, Total)  — koi column freeze nahi
# Marks save hote hi ye file apne aap ban/update ho jaati hai.
# ==========================================================
CCE_BACKUP_DIR = "cce_mark_backups"
CCE_BACKUP_COLLEGE = "Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)"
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
                subj = _p7_subj_get(scope, p, [k.split("||")[0] for k in _p7_subj_map()
                                              if "||" in k and k.split("||")[0] in " ".join(str(ex).split()).upper()])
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

def first_existing_logo_b64(*paths):
    """Diye gaye paths me se pehli maujood image ka base64 lauta deta hai (nahi mile to khaali)."""
    for _pth in paths:
        if _pth:
            _b = get_image_base64(_pth)
            if _b:
                return _b
    return ""

def law_round_logo_html(b64, size):
    """Gol logo — tap karne par bada ho jata hai, dobara tap karne par wapas apne size me (pure CSS, <details> trick)."""
    size = int(size)
    big = max(int(size * 2.4), 340)
    inner = f"<img src='{b64}' alt='logo'>" if b64 else "<span class='law-logo-fb'>⚖️</span>"
    return (f"<details class='law-logo-wrap' style='--ls:{size}px;--lb:{big}px;'>"
            f"<summary title='Tap: bada / chhota'><div class='law-logo'>{inner}</div></summary></details>")

CONFIRM_OPTIONS = ["Not Confirmation", "Confirmation"]

def confirm_select(label, key, disabled=False):
    """Har jagah ki pushti (confirmation) ke liye scroll list: 'Not Confirmation' / 'Confirmation'.
    Default hamesha 'Not Confirmation'; sirf 'Confirmation' chunne par True lautata hai."""
    _v = st.selectbox(label, CONFIRM_OPTIONS, index=0, key=key, disabled=disabled)
    return _v == "Confirmation"

# ==========================================================
# 🧠 स्टेप 3: सेशन स्टेट वेरिएबल्स इनिशियलाइज़ेशन
# ==========================================================
if "pre_login_config" not in st.session_state or not isinstance(st.session_state.pre_login_config, dict):
    st.session_state.pre_login_config = load_pre_login_config()

if "dynamic_lists" not in st.session_state:
    st.session_state.dynamic_lists = load_dynamic_lists()

if "p1_dropdown_schemas" not in st.session_state:
    # P1 List Manager aur P15 customizer dono ab ek hi dictionary (dynamic_lists) use karte hain
    st.session_state.p1_dropdown_schemas = st.session_state.dynamic_lists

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
    # Status "Dropout" / "Passout" ho to student kisi Year me nahi aata: Current Year me wahi likha rahega
    _st_n = status.str.replace(r"[^A-Z]", "", regex=True)
    res = _np_fast.where(_st_n.eq("DROPOUT").to_numpy(), "Dropout", res)
    res = _np_fast.where(_st_n.eq("PASSOUT").to_numpy(), "Passout", res)
    return pd.Series(res, index=df.index)

def with_current_year(df):
    """Master Data par "Current Year" (aur "Year") bharta hai: Admission Year + Duration se, baaki panels wala hi niyam."""
    if df is None or df.empty or "Admission Year" not in df.columns:
        return df
    years = pd.to_numeric(df["Admission Year"], errors="coerce").dropna()
    if years.empty:
        return df
    df = df.copy()
    df["Current Year"] = _vectorized_current_year(df, int(years.max()))
    if "Year" in df.columns:
        df["Year"] = df["Current Year"]
    return df

def exclude_inactive_students(df):
    """Status 'Dropout' / 'Passout' wale students ko kisi bhi panel (Admission, CCE, Year lists) se bahar rakhta hai.
    Ye sirf Master Database list (P1 / P15) me dikhte hain."""
    if df is None or df.empty or "Status" not in df.columns:
        return df
    t = df["Status"].astype(str).str.upper().str.replace(r"[^A-Z]", "", regex=True)
    return df[~t.isin(["DROPOUT", "PASSOUT"])]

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
thead th{position:sticky;background:#4F111C;z-index:2}
thead tr.h th{top:0;height:36px;font-weight:400;color:#F4E7C8;font-weight:600;cursor:pointer;user-select:none}
thead tr.h th:hover{background:#6E1F2F}
thead tr.f th{top:36px;height:40px;padding:4px 5px;background:#F3E6E9;cursor:default}
thead tr.f input{width:100%;height:30px;border:1px solid transparent;background:#fff;border-radius:6px;padding:0 8px;font-size:13px;font-family:inherit;color:#31333f;outline:none}
thead tr.f input:focus{border-color:#7A2336;background:#fff}
.ar{font-style:normal;font-size:10px;color:#E9C989}
tbody tr:hover td{background:#F7EDEF}
tbody tr.rd td{background:#F9D5D8;color:#7A1020}
tbody tr.rd:hover td{background:#F4BFC5}
tbody tr.rg td{background:#D9F0DD;color:#14532D}
tbody tr.rg:hover td{background:#C4E8CA}
tbody img{cursor:zoom-in}
#lb{display:none;position:fixed;inset:0;z-index:99;background:rgba(20,5,8,.9);flex-direction:column;align-items:center;justify-content:center;gap:14px;cursor:zoom-out}
#lb img{width:min(80vw,320px);max-height:70%;object-fit:contain;background:#fff;border:3px solid #C9A24B;border-radius:14px}
#lb a{background:#C9A24B;color:#3B0A14;font-weight:700;text-decoration:none;padding:9px 24px;border-radius:30px}
</style></head>
<body>
<div id="lb"><img id="lbi" alt=""><a id="lbd">⬇️ Download</a></div>
<div id="bar"><span id="cnt"></span><button id="clr" type="button">🧹 सर्च साफ़ करें</button></div>
<div id="wrap"><table id="tbl"><colgroup id="cg"></colgroup><thead id="thead"></thead><tbody id="tbody"></tbody></table></div>
<script>
(function(){
var D = __DATA__;
var H = D.headers, R = D.rows, W = D.widths, ST = (D.st === undefined ? -1 : D.st);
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
      var rc = '';
      if (ST >= 0) { var sv = String(row[ST]).replace(/[^a-z]/gi, '').toLowerCase(); rc = (sv === 'dropout') ? ' class="rd"' : ((sv === 'passout') ? ' class="rg"' : ''); }
      html += '<tr' + rc + '><td class="n">' + (p + 1) + '</td>';
      for (var c = 0; c < C; c++) {
        var v = row[c];
        if (v.indexOf('data:image/') === 0) { html += '<td style="padding:0 6px"><img data-r="' + view[p] + '" src="' + v + '" alt="" style="width:28px;height:28px;border-radius:50%;object-fit:cover;vertical-align:middle;border:1px solid #d9dce3"></td>'; continue; }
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

var lb = document.getElementById('lb');
var NC = -1; for (var n = 0; n < C; n++) { if (/student.*name|^name$|छात्र.*नाम/i.test(H[n])) { NC = n; break; } }
tbody.addEventListener('click', function(ev){
  var im = ev.target;
  if (im.tagName !== 'IMG') return;
  var idx = +im.getAttribute('data-r');
  var nm = (NC >= 0 ? String(R[idx][NC]) : '').replace(/[\\\\/:*?"<>|]+/g, ' ').trim() || 'Student_' + (idx + 1);
  document.getElementById('lbi').src = im.src;
  var a = document.getElementById('lbd');
  a.href = im.src;
  a.download = nm + '_photo.jpg';
  lb.style.display = 'flex';
});
lb.addEventListener('click', function(ev){ if (ev.target.id !== 'lbd') lb.style.display = 'none'; });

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
        if any(str(v).startswith("data:image/") for v in sample.iloc[:, i].tolist()[:5]):
            widths.append(90)      # 📷 photo column
            continue
        longest_cell = max([len(v) for v in sample.iloc[:, i].tolist()] or [0])
        w = max(len(h) * 8 + 40, longest_cell * 8 + 26)
        widths.append(int(min(max(w, 100), 340)))

    _st_idx = next((i for i, h in enumerate(headers) if h.strip().casefold() == "status"), -1)
    payload = json.dumps({"headers": headers, "rows": rows, "widths": widths, "st": _st_idx}, ensure_ascii=False)
    # <script> के अंदर सुरक्षित रखने के लिए
    payload = payload.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")

    html_doc = _INLINE_FILTER_TABLE_HTML.replace("__HEIGHT__", str(int(height))).replace("__DATA__", payload)
    components.html(html_doc, height=int(height) + 44, scrolling=False)



def save_p1_dropdown_schemas():
    P1_SCHEMA_FILE = "p1_dropdown_config_schema.json"
    with open(P1_SCHEMA_FILE, "w", encoding="utf-8") as f:
        json.dump(st.session_state.p1_dropdown_schemas, f, ensure_ascii=False, indent=4)

# ==========================================================
# 📋 P1: LIST MANAGER — saari dropdown lists ek jagah dikhengi + modern update functions
# Lists: File Types / Academic Years / Academic Sessions (+ aap apni nayi custom lists bhi bana sakte hain)
# Data st.session_state.dynamic_lists me rehta hai aur har change par JSON file me auto-save hota hai.
# ==========================================================
P1_LIST_META = {
    "file_types":        ("📁", "File Types",        "Upload file ke segments / types"),
    "academic_years":    ("📆", "Academic Years",    "Admission years ki list"),
    "academic_sessions": ("⏳", "Academic Sessions", "Session jaise 2025-26"),
}

_P1_CSS = """
<style>
.p1-hero{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;
  background:linear-gradient(135deg,#4F111C 0%,#6E1F2F 100%);color:#fff;border-radius:18px;
  padding:22px 26px;margin:4px 0 18px 0;box-shadow:0 8px 24px rgba(79,17,28,.30);}
.p1-eyebrow{font-size:11px;letter-spacing:.18em;color:#E9C989;font-weight:700;}
.p1-title{font-family:'Newsreader',serif;font-size:30px;font-weight:700;line-height:1.15;margin:2px 0;}
.p1-sub{font-size:13px;color:rgba(255,255,255,.75);}
.p1-pill{background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.22);border-radius:999px;
  padding:7px 14px;font-size:12px;white-space:nowrap;}
.p1-card{border:1px solid rgba(128,128,128,.28);border-radius:16px;padding:14px 16px;height:100%;
  background:rgba(128,128,128,.06);transition:transform .15s,box-shadow .15s;}
.p1-card:hover{transform:translateY(-2px);box-shadow:0 6px 18px rgba(0,0,0,.12);}
.p1-card-top{display:flex;align-items:center;gap:8px;font-size:13px;font-weight:600;opacity:.85;}
.p1-card-num{font-family:'Newsreader',serif;font-size:36px;font-weight:700;line-height:1.1;margin:4px 0 2px 0;color:#C9A24B;}
.p1-card-foot{font-size:11.5px;opacity:.65;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}
.p1-chip{display:inline-block;margin:3px 5px 3px 0;padding:4px 11px;border-radius:999px;font-size:12.5px;
  background:rgba(201,162,75,.15);border:1px solid rgba(201,162,75,.45);}
.p1-chip b{color:#C9A24B;margin-right:5px;}
.p1-sec{font-weight:700;font-size:15px;margin:2px 0 6px 0;}
.p1-muted{font-size:12px;opacity:.65;}
</style>
"""


# ---------- pure helpers (UI se alag, test karne me aasaan) ----------
def _p1_clean(items):
    """Extra spaces hatao, khali/nan hatao, duplicates (A/a same) hatao, order same rakho."""
    out, seen = [], set()
    for it in items or []:
        if it is None:
            continue
        s = re.sub(r"\s+", " ", str(it)).strip()
        if not s or s.lower() in ("nan", "none"):
            continue
        k = s.casefold()
        if k in seen:
            continue
        seen.add(k)
        out.append(s)
    return out


def _p1_split(text):
    """'a, b; c' ya alag-alag lines ko list me todo."""
    return [p for p in re.split(r"[\n,;]+", text or "") if p.strip()]


def _p1_nat_key(s):
    return [int(t) if t.isdigit() else t.casefold() for t in re.split(r"(\d+)", str(s))]


def _p1_sorted(items, mode):
    if mode == "A → Z (natural)":
        return sorted(items, key=_p1_nat_key)
    if mode == "Z → A (natural)":
        return sorted(items, key=_p1_nat_key, reverse=True)
    if mode == "Reverse current order":
        return list(reversed(items))
    return list(items)


def _p1_move(items, idx, how):
    items = list(items)
    if not (0 <= idx < len(items)):
        return items, idx
    new_idx = {"top": 0, "up": max(idx - 1, 0), "down": min(idx + 1, len(items) - 1), "bottom": len(items) - 1}[how]
    items.insert(new_idx, items.pop(idx))
    return items, new_idx


def _p1_year_range(a, b):
    lo, hi = (a, b) if a <= b else (b, a)
    return [str(y) for y in range(lo, hi + 1)]


def _p1_session_range(a, b):
    lo, hi = (a, b) if a <= b else (b, a)
    return [f"{y}-{(y + 1) % 100:02d}" for y in range(lo, hi + 1)]


def _p1_slug(name):
    s = re.sub(r"[^0-9a-zA-Zऀ-ॿ]+", "_", str(name).strip()).strip("_").lower()
    return s


def _p1_validate_import(obj):
    if not isinstance(obj, dict) or not obj:
        return None
    out = {}
    for k, v in obj.items():
        if isinstance(k, str) and isinstance(v, list):
            out[k] = _p1_clean(v)
    return out or None


# ---------- state + save ----------
def _p1_title(key):
    if key in P1_LIST_META:
        return P1_LIST_META[key][0], P1_LIST_META[key][1], P1_LIST_META[key][2]
    return "🗂️", key.replace("_", " ").title(), "Custom list"


def _p1_bump():
    st.session_state["p1_ver"] = st.session_state.get("p1_ver", 0) + 1
    st.session_state["p1_global_rev"] = st.session_state.get("p1_global_rev", 0) + 1


def _p1_persist():
    st.session_state.p1_dropdown_schemas = st.session_state.dynamic_lists   # P15 customizer ke saath sync
    save_dynamic_lists(st.session_state.dynamic_lists)
    try:
        save_p1_dropdown_schemas()
    except Exception:
        pass
    st.session_state["p1_last_saved"] = time.strftime("%d %b, %I:%M:%S %p")


def _p1_commit_all(new_lists, note):
    ss = st.session_state
    hist = ss.setdefault("p1_history", [])
    hist.append({"snap": json.loads(json.dumps(ss.dynamic_lists)), "note": note, "t": time.strftime("%d %b %I:%M:%S %p")})
    del hist[:-20]
    ss.dynamic_lists = new_lists
    _p1_persist()
    _p1_bump()


def _p1_commit(key, items, note):
    new_lists = json.loads(json.dumps(st.session_state.dynamic_lists))
    new_lists[key] = _p1_clean(items)
    _p1_commit_all(new_lists, note)


def _p1_flash(msg, icon="✅"):
    st.session_state["p1_flash"] = (msg, icon)


def _p1_chips(items, limit=60, start=1):
    shown = items[:limit]
    html_ = "".join(f"<span class='p1-chip'><b>{i}</b>{_html_escape_lib.escape(str(v))}</span>" for i, v in enumerate(shown, start))
    if len(items) > limit:
        html_ += f"<span class='p1-muted'> … +{len(items) - limit} aur</span>"
    return html_ or "<span class='p1-muted'>(list khali hai)</span>"


# ---------- ek list ka poora tab ----------
def _p1_parse_new(text):
    """'a, b, c' | '2024 to 2030' | '2025-26 to 2030-31' => items ki list"""
    t = " ".join(str(text).split())
    m = re.fullmatch(r"(\d{4})(-\d{2})?\s*(?:to|se)\s*(\d{4})(-\d{2})?", t, re.I)
    if m and bool(m[2]) == bool(m[4]) and abs(int(m[3]) - int(m[1])) <= 100:
        return (_p1_session_range if m[2] else _p1_year_range)(int(m[1]), int(m[3]))
    return _p1_split(text)


def _p1_render_list_tab(key):
    ss = st.session_state
    icon, title, desc = _p1_title(key)
    items = ss.dynamic_lists.get(key, [])
    ver = ss.get("p1_ver", 0)
    esc = _html_escape_lib.escape
    st.markdown(f"<div class='p2-listhead'><div class='ic'>{icon}</div><div><div class='nm'>{esc(title)}</div>"
                f"<div class='ds'>{esc(desc)}</div></div><div class='ct'>{len(items)}<small>items</small></div></div>",
                unsafe_allow_html=True)

    with st.form(f"p1_add_{key}", clear_on_submit=True):
        c1, c2 = st.columns([4, 1])
        text = c1.text_input("Naya item", label_visibility="collapsed",
                             placeholder="➕ Likhein:  ek item  |  a, b, c  |  2024 to 2030  |  2025-26 to 2030-31")
        if c2.form_submit_button("➕ Jodein", type="primary", use_container_width=True):
            new = _p1_clean(items + _p1_parse_new(text))
            if len(new) > len(items):
                _p1_commit(key, new, f"{title}: {len(new) - len(items)} item jode")
                _p1_flash(f"{len(new) - len(items)} item jud gaye.")
            else:
                _p1_flash("Kuch naya nahi mila (khali ya pehle se hai).", "⚠️")
            st.rerun()

    if not items:
        st.info("Ye list abhi khali hai. Upar likh kar ➕ Jodein dabayein.")
    else:
        event = st.dataframe(
            pd.DataFrame({"No.": range(1, len(items) + 1), "Value": [str(i) for i in items]}),
            use_container_width=True, hide_index=True, key=f"p1_ed_{key}_{ver}",
            height=min(420, 40 + 35 * max(len(items), 3)),
            on_select="rerun", selection_mode="multi-row")
        sel = sorted(i for i in event.selection.rows if 0 <= i < len(items))
        if not sel:
            st.info("👈 Badalne, hatane ya upar-neeche karne ke liye table me row par tick karein.")
        else:
            picked = [items[i] for i in sel]
            rest = [x for i, x in enumerate(items) if i not in sel]
            st.markdown(f"**✔ {len(sel)} item chune gaye**")
            b = st.columns(3)
            moved = None
            if b[0].button("⬆️ Sabse upar", use_container_width=True, key=f"p1_top_{key}"):
                moved = picked + rest
            if b[1].button("⬇️ Sabse neeche", use_container_width=True, key=f"p1_bot_{key}"):
                moved = rest + picked
            if b[2].button("🗑️ Hatayein", type="primary", use_container_width=True, key=f"p1_del_{key}"):
                moved = rest
            if moved is not None:
                _p1_commit(key, moved, f"{title}: {len(sel)} item badle")
                _p1_flash("Ho gaya. Galti ho to ↩️ Undo dabayein.")
                st.rerun()
            if len(sel) == 1:
                i = sel[0]
                r1, r2 = st.columns([4, 1])
                name = r1.text_input("Naya naam", value=items[i], key=f"p1_rn_{key}_{ver}_{i}",
                                     label_visibility="collapsed")
                if r2.button("✏️ Badlein", use_container_width=True, key=f"p1_rnb_{key}"):
                    name = " ".join(name.split())
                    if not name or any(j != i and x.casefold() == name.casefold() for j, x in enumerate(items)):
                        _p1_flash("Naam khali hai ya pehle se list me hai.", "⚠️")
                    else:
                        _p1_commit(key, items[:i] + [name] + items[i + 1:], f"{title}: rename")
                        _p1_flash("Naam badal gaya.")
                    st.rerun()

        s1, s2 = st.columns(2)
        for col, label, mode in ((s1, "🔼 A → Z / 1 → 9", "A → Z (natural)"), (s2, "🔽 Z → A / 9 → 1", "Z → A (natural)")):
            if col.button(label, use_container_width=True, key=f"p1_sort_{mode}_{key}"):
                _p1_commit(key, _p1_sorted(items, mode), f"{title}: sort")
                st.rerun()

    with st.expander("⚠️ Poori list khali karein / delete karein"):
        ok = confirm_select("Pushti (Confirmation) chunein:", key=f"p1_conf_{key}_{ver}")
        d1, d2 = st.columns(2)
        if d1.button("🧹 List khali karein", disabled=not (ok and items), use_container_width=True, key=f"p1_clear_{key}"):
            _p1_commit(key, [], f"{title}: khali ki")
            st.rerun()
        if key not in DEFAULT_DYNAMIC_LISTS:
            if d2.button("❌ Ye list delete karein", disabled=not ok, use_container_width=True, key=f"p1_drop_{key}"):
                _p1_commit_all({k: v for k, v in ss.dynamic_lists.items() if k != key}, f"{title}: list delete")
                st.rerun()


# ---------- History / Backup tab ----------
def _p1_render_backup_tab():
    ss = st.session_state
    lists = ss.dynamic_lists
    c1, c2 = st.columns(2, gap="large")

    with c1:
        st.markdown("<div class='p1-sec'>🕘 Change History (Undo)</div>", unsafe_allow_html=True)
        hist = ss.get("p1_history", [])
        if not hist:
            st.info("Abhi koi change nahi hua. Jaise hi aap list badlenge, yahan har badlav se pehle ka version milega.")
        for i in range(len(hist) - 1, -1, -1):
            h = hist[i]
            r1, r2 = st.columns([4, 1])
            r1.markdown(f"**{h['note']}**  \n<span class='p1-muted'>{h['t']} se pehle ka version</span>", unsafe_allow_html=True)
            if r2.button("↩️ Restore", key=f"p1_rest_{i}_{ss.get('p1_ver', 0)}", use_container_width=True):
                _p1_commit_all(json.loads(json.dumps(h["snap"])), "Restore se pehle")
                _p1_flash("Purana version wapas aa gaya.", "↩️")
                st.rerun()

        st.markdown("<div class='p1-sec' style='margin-top:14px'>♻️ Default par reset</div>", unsafe_allow_html=True)
        ok = confirm_select("Confirm: File Types / Years / Sessions default par laayein (custom lists safe rahengi)", key=f"p1_rstcfm_sel_{ss.get('p1_ver', 0)}")
        if st.button("Reset to defaults", disabled=not ok, use_container_width=True, key="p1_reset_btn"):
            nl = json.loads(json.dumps(lists))
            for k, v in DEFAULT_DYNAMIC_LISTS.items():
                nl[k] = list(v)
            _p1_commit_all(nl, "Reset to defaults")
            _p1_flash("Default lists wapas set ho gayi.", "♻️")
            st.rerun()

    with c2:
        st.markdown("<div class='p1-sec'>📤 Export</div>", unsafe_allow_html=True)
        st.download_button("⬇️ JSON backup", data=json.dumps(lists, ensure_ascii=False, indent=2).encode("utf-8"),
                           file_name="p1_lists_backup.json", mime="application/json", use_container_width=True, key="p1_dl_json")
        long_rows = [{"List": k, "Position": i, "Value": v} for k, vals in lists.items() for i, v in enumerate(vals, 1)]
        csv_bytes = pd.DataFrame(long_rows, columns=["List", "Position", "Value"]).to_csv(index=False).encode("utf-8-sig")
        st.download_button("⬇️ CSV (Excel me khulega)", data=csv_bytes, file_name="p1_lists.csv", mime="text/csv",
                           use_container_width=True, key="p1_dl_csv")
        st.markdown("<div class='p1-sec' style='margin-top:14px'>📷 Student Photos</div>", unsafe_allow_html=True)
        _p1_render_photo_backup_ui("p1_bk_ph")

        st.markdown("<div class='p1-sec' style='margin-top:14px'>📥 Import JSON</div>", unsafe_allow_html=True)
        up = st.file_uploader("Backup JSON chunein", type=["json"], key=f"p1_import_{ss.get('p1_ver', 0)}")
        how = st.radio("Kaise lagayein?", ["Merge (purane + naye)", "Replace (purane hatakar)"], horizontal=True, key="p1_import_mode")
        if up is not None:
            try:
                parsed = _p1_validate_import(json.loads(up.getvalue().decode("utf-8-sig")))
            except Exception:
                parsed = None
            if not parsed:
                st.error("File sahi format me nahi hai. Format: {\"list_name\": [\"item\", ...]}")
            else:
                st.success("File valid hai: " + ", ".join(f"{k} ({len(v)})" for k, v in parsed.items()))
                if st.button("✅ Import lagayein", type="primary", use_container_width=True, key="p1_import_btn"):
                    nl = json.loads(json.dumps(lists))
                    for k, v in parsed.items():
                        nl[k] = _p1_clean((nl.get(k, []) + v) if how.startswith("Merge") else v)
                    _p1_commit_all(nl, f"Import ({how.split()[0]})")
                    _p1_flash("Import ho gaya.")
                    st.rerun()


# ---------- New list tab ----------
def _p1_render_new_list_tab():
    ss = st.session_state
    st.markdown("<div class='p1-sec'>➕ Nayi custom list banayein</div>", unsafe_allow_html=True)
    with st.form("p1_newlist_form", clear_on_submit=True):
        name = st.text_input("List ka naam", placeholder="jaise: Scholarship Types")
        seed = st.text_area("Shuruaati items (optional)", height=110, placeholder="Har line / comma par ek item")
        if st.form_submit_button("Create list", type="primary", use_container_width=True):
            slug = _p1_slug(name)
            if not slug:
                _p1_flash("List ka naam likhein.", "⚠️")
            elif slug in ss.dynamic_lists:
                _p1_flash("Is naam ki list pehle se hai.", "⚠️")
            else:
                nl = json.loads(json.dumps(ss.dynamic_lists))
                nl[slug] = _p1_clean(_p1_split(seed))
                _p1_commit_all(nl, f"Nayi list: {name.strip()}")
                _p1_flash(f"List '{name.strip()}' ban gayi — ab uska naya tab dikhega.")
            st.rerun()


# ==========================================================
# 🔄 DATA UPDATE TAB (P1) — Master Database + CCE Marks list ka data update
#   Flow: 1) File upload  2) Preview (kya naya / kya badla)  3) Auto-backup  4) Apply
#   Master DB backup : master_db_backups/Master DB Backup - <date time>.csv
#   CCE marks backup : cce_marks_prebackups/CCE Marks DB - <date time>.csv
# ==========================================================
MASTER_BACKUP_DIR = "master_db_backups"
CCE_PREBACKUP_DIR = "cce_marks_prebackups"

_P1_UPD_CSS = """
<style>
.upd-steps{display:flex;gap:10px;flex-wrap:wrap;margin:2px 0 14px 0;}
.upd-step{flex:1 1 150px;display:flex;align-items:center;gap:10px;padding:10px 14px;border-radius:14px;
  border:1px solid rgba(233,201,137,.35);background:#4F111C;color:#F4E7C8;}
.upd-step .n{width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;
  background:#C9A24B;color:#1B2A49;font-weight:700;font-size:13px;flex:0 0 26px;}
.upd-step .t{font-size:13px;font-weight:600;line-height:1.2;}
.upd-step .s{font-size:11px;opacity:.65;font-weight:400;}
.upd-tiles{display:flex;gap:12px;flex-wrap:wrap;margin:6px 0 12px 0;}
.upd-tile{flex:1 1 130px;border-radius:16px;padding:12px 16px;border:1px solid rgba(233,201,137,.30);
  background:#4F111C;border-left:5px solid var(--tone,#C9A24B);color:#F4E7C8;}
.upd-tile .l{font-size:12px;font-weight:600;opacity:.85;}
.upd-tile .v{font-family:'Newsreader',serif;font-size:32px;font-weight:700;line-height:1.1;color:var(--tone,#E9C989);}
.upd-tile .f{font-size:11px;opacity:.65;}
.upd-banner{border-radius:16px;padding:14px 18px;margin:4px 0 12px 0;color:#fff;
  background:linear-gradient(135deg,#4F111C 0%,#6E1F2F 100%);box-shadow:0 6px 18px rgba(79,17,28,.30);}
.upd-banner b{color:#E9C989;}
div[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]){background:rgba(79,17,28,.10) !important;}
div[data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) *{color:#4F111C !important;}
.upd-banner .h{font-family:'Newsreader',serif;font-size:21px;font-weight:700;}
.upd-banner .d{font-size:12.5px;color:rgba(255,255,255,.78);}
</style>
"""

def _upd_n(v):
    s = " ".join(str(v).split())
    return "" if s.lower() in ("nan", "none") else s

def _upd_steps(active):
    items = [("Upload", "CSV / Excel file"), ("Preview", "naya / badla dekhein"), ("Backup", "apne aap banega"), ("Apply", "data update")]
    h = "".join(f"<div class='upd-step'><div class='n'>{i}</div><div class='t'>{a}<div class='s'>{b}</div></div></div>"
                for i, (a, b) in enumerate(items, 1))
    return f"<div class='upd-steps'>{h}</div>"

def _upd_tiles(items):
    """items: [(label, number, colour, foot)]"""
    h = "".join(f"<div class='upd-tile' style='--tone:{c}'><div class='l'>{_html_escape_lib.escape(str(l))}</div>"
                f"<div class='v'>{n}</div><div class='f'>{_html_escape_lib.escape(str(f))}</div></div>" for l, n, c, f in items)
    return f"<div class='upd-tiles'>{h}</div>"

_UPD_GREEN, _UPD_GOLD, _UPD_GREY, _UPD_RED, _UPD_BLUE, _UPD_ROSE = "#B5495B", "#C9A24B", "#9A8F93", "#E0785F", "#D9A066", "#C0566B"

def _upd_backup_files(folder, prefix):
    try:
        fs = [f for f in os.listdir(folder) if f.startswith(prefix) and f.endswith(".csv")]
    except Exception:
        return []
    return sorted(fs, reverse=True)

def _upd_backup_when(fn):
    """'Master DB Backup - 2026-12-11 175227.csv' => ('11 Dec 2026', '11:22 PM') Bharat ke samay (IST) me."""
    try:
        from datetime import datetime, timezone, timedelta
        t = datetime.strptime(fn[:-4][-17:], "%Y-%m-%d %H%M%S")   # server ka samay
        t = t.astimezone(timezone(timedelta(hours=5, minutes=30)))
        return t.strftime("%d %b %Y"), t.strftime("%I:%M %p")
    except ValueError:
        return fn[:-4], ""


def _upd_make_backup(src_file, folder, prefix):
    """src_file ki copy folder me timestamp ke saath. Return path ya None (file na ho to)."""
    if not os.path.exists(src_file) or os.path.getsize(src_file) == 0:
        return None
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, f"{prefix}{pd.Timestamp.now().strftime('%Y-%m-%d %H%M%S')}.csv")
    import shutil
    shutil.copy2(src_file, p)
    return p

# ---------- 📷 Student photos ka ZIP backup / restore ----------
_PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".webp")

def photos_backup_zip_bytes():
    """student_photos/ ki saari photos + Master Database ki CSV copy ek ZIP me. Return (zip_bytes, photo_count)."""
    import zipfile as _zf
    buf = io.BytesIO()
    n = 0
    with _zf.ZipFile(buf, "w", _zf.ZIP_DEFLATED) as z:
        if os.path.isdir(STUDENT_PHOTO_DIR):
            for fn in sorted(os.listdir(STUDENT_PHOTO_DIR)):
                fp = os.path.join(STUDENT_PHOTO_DIR, fn)
                if os.path.isfile(fp) and fn.lower().endswith(_PHOTO_EXTS):
                    z.write(fp, "student_photos/" + fn)
                    n += 1
        if n and os.path.exists(DB_FILE):
            z.write(DB_FILE, "master_database.csv")
    return buf.getvalue(), n

P15_ZIP_PASSWORD = "15081999"

def _photo_folder_sig():
    if not os.path.isdir(STUDENT_PHOTO_DIR):
        return ()
    out = []
    for f in sorted(os.listdir(STUDENT_PHOTO_DIR)):
        fp = os.path.join(STUDENT_PHOTO_DIR, f)
        if os.path.isfile(fp) and f.lower().endswith(_PHOTO_EXTS):
            out.append((f, int(os.path.getmtime(fp)), os.path.getsize(fp)))
    return tuple(out)

# ================= 📦 P15 ZIP: har panel ka alag folder (P<No>-<Panel Naam>) =================
_P15_S7 = [("S7.1", "University Entry Foil"), ("S7.2", "CCE Foil (Code No.)"),
           ("S7.3", "CCE List (P-1 to P-6)"), ("S7.4", "CCE List (CCE-1-2-3 Detail)")]

def _p15_safe(name):
    return re.sub(r'[\\/:*?"<>|]+', "-", str(name)).strip(" .") or "Data"

def _p15_folder(pid):
    return _p15_safe(f"P{int(pid[1:]):02d}-{get_panel_title(pid)}")   # P01, P02... taaki kram sahi rahe

def _p15_xlsx(sheets):
    """[(sheet naam, DataFrame)] => Excel bytes"""
    buf, used = io.BytesIO(), set()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        for name, d in sheets:
            base = re.sub(r"[\[\]\\/:*?]", "-", str(name))[:28] or "Sheet"
            sn, i = base, 2
            while sn.lower() in used:
                sn, i = f"{base}_{i}", i + 1
            used.add(sn.lower())
            d.to_excel(w, index=False, sheet_name=sn)
    return buf.getvalue()

def _p15_data_files():
    """(ZIP ke andar ka path bina panel folder, panel id, disk path) — restore hone wali files."""
    out = [("P2", os.path.basename(DYNAMIC_LISTS_FILE), DYNAMIC_LISTS_FILE),
           ("P7", CCE_ROSTER_FILE, CCE_ROSTER_FILE),
           ("P7", CCE_MARKS_FILE, CCE_MARKS_FILE),                    # CCE ke numbers (asli file)
           ("P7", os.path.basename(_p7_subj_file()), _p7_subj_file()),  # Paper -> Subject naam
           ("P7", os.path.basename(_p7_teacher_file()), _p7_teacher_file()),  # Class / Subject Teacher ke naam
           ("P2", "p1_dropdown_config_schema.json", "p1_dropdown_config_schema.json"),
           ("P8", P8_MARKS_FILE, P8_MARKS_FILE),
           ("P9", P9_FILE, P9_FILE), ("P9", P9_CFG_FILE, P9_CFG_FILE), ("P9", P9U_FILE, P9U_FILE)]
    out += [("P15", "settings/" + f, f) for f in (NOTICE_FILE, PRE_LOGIN_CONFIG_FILE, PANEL_NAME_FILE,
                                                 MAP_FILE, TWIN_MAP_FILE, SYLLABUS_FILE)]
    logos = {st.session_state.get("pre_login_config", {}).get("logo_path", ""), "logo pratap.png",
             "logo pratap singh.png", "pratap singh.png", "institute logo.jpg"}
    out += [("P15", "settings/" + os.path.basename(f), f) for f in sorted(x for x in logos if x)]
    if os.path.isdir(SYLLABUS_UPLOAD_DIR):
        for root, _, files in os.walk(SYLLABUS_UPLOAD_DIR):
            for f in sorted(files):
                p = os.path.join(root, f)
                out.append(("P15", p.replace("\\", "/"), p))
    return [(pid, arc, p) for pid, arc, p in out if os.path.isfile(p)]

def p15_full_master_excel():
    """ZIP ki master Excel: saare students + saare columns (P15 ke search filter / hidden columns ka asar nahi)."""
    db = load_live_data().copy()
    names = {}
    for c in db.columns:   # display naam tabhi, jab restore use wapas asli column pehchan le
        d = get_display_name(c)
        ok = list(master_normalize_headers(pd.DataFrame(columns=[d])).columns) == [c]
        names[c] = d if ok else c
    try:
        key = "Admission Application Number" if "Admission Application Number" in db.columns else "Application Number"
        extra = cce_marks_wide_columns(db[key])
    except Exception:
        extra = pd.DataFrame()
    db = db.rename(columns=names)
    if not extra.empty:
        db = db.join(extra[[c for c in extra.columns if c not in db.columns]])
    db.insert(0, "S.No.", range(1, len(db) + 1))
    return dataframe_to_excel_bytes(db, "Master Database")

def p15_panel_sig():
    paths = [p for _, _, p in _p15_data_files()] + [CCE_MARKS_FILE]
    sig = [(p, os.path.getmtime(p), os.path.getsize(p)) for p in paths if os.path.isfile(p)]
    return tuple(sig) + tuple((pid, get_panel_title(pid)) for pid in DEFAULT_PANELS)

def _p15_panel_excels():
    """Padhne ke liye panel-wise Excel: [(panel id, andar ka path, bytes)]"""
    out = []
    db = load_live_data().reset_index(drop=True).fillna("").astype(str)
    if not db.empty:
        cols = [c for c in DEFAULT_COLUMNS if c in db.columns and c not in P15_HIDDEN_GRID_COLUMNS
                and c != "Target Panel Visibility"]
        names = [get_display_name(c) for c in cols]
        view = db[cols].copy()
        if len(set(names)) == len(names):
            view.columns = names
        out.append(("P1", "Master List.xlsx", _p15_xlsx([("Master List", view)])))
        sheets = [("All Students", view)]
        if "Subject" in db.columns:
            sheets += [(s or "No Subject", view[db["Subject"] == s]) for s in sorted(db["Subject"].unique())]
        out.append(("P3", "Admission List.xlsx", _p15_xlsx(sheets)))

    lists = st.session_state.get("dynamic_lists", {})
    if lists:
        out.append(("P2", "Dropdown Lists.xlsx",
                    _p15_xlsx([(k, pd.DataFrame({k: list(v)})) for k, v in lists.items()])))

    cce = cce_marks_load()
    if not cce.empty:
        ro = _cce_roster_load()
        father = {str(r["Application Number"]).strip(): r["Father Name"] for r in ro.to_dict(orient="records")}
        cce["Father Name"] = cce["Application Number"].str.strip().map(father).fillna("")
        ids = ["Application Number", "Roll No.", "Student Name", "Father Name"]
        s7 = [[] for _ in _P15_S7]
        for (sem, sess), g in cce.groupby(["Semester/Year", "Session"], dropna=False):
            sheet = f"{sem or 'Semester not set'} ({sess or 'Session not set'})"

            def _wide(vals):
                w = g.pivot_table(index=ids, columns="Paper/Subject", values=vals, aggfunc="last").fillna("")
                if isinstance(w.columns, pd.MultiIndex):
                    w = w[sorted(w.columns, key=lambda c: (c[1], vals.index(c[0])))]
                    w.columns = [f"{p} {v}" for v, p in w.columns]
                else:
                    w.columns = [str(c) for c in w.columns]
                return w.reset_index()

            tables = [
                g[ids + ["Paper/Subject", "CCE Total"]],
                g[ids + ["Paper/Subject", "CCE-I", "CCE-II", "CCE-III", "CCE Total"]],
                _wide("CCE Total"),
                _wide(["CCE-I", "CCE-II", "CCE-III", "CCE Total"]),
            ]
            for i, t in enumerate(tables):
                s7[i].append((sheet, t))
        for (no, title), sheets7 in zip(_P15_S7, s7):   # sub-panel ka folder nahi: ek Excel, har semester ki sheet
            out.append(("P7", _p15_safe(f"{no}-{title}") + ".xlsx", _p15_xlsx(sheets7)))

    _tn_rows = _p7_teacher_load().get("rows", [])
    if _tn_rows:
        _tn_df = pd.DataFrame([{"Type": r.get("type", ""), "Branch/Subject": r.get("course", ""), "Semester/Year": r.get("scope", ""),
                                "Paper": r.get("paper", ""), "Designation": r.get("designation", ""), "Place": r.get("place", ""), "Teacher Name": r.get("name", "")} for r in _tn_rows])
        out.append(("P7", "Teacher Names.xlsx", _p15_xlsx([("Teacher Names", _tn_df)])))

    p8 = p8_load()
    if not p8.empty:
        out.append(("P8", "Project & Viva Marks.xlsx",
                    _p15_xlsx([(k or "Marks", g.drop(columns=["Student Key"])) for k, g in p8.groupby("Scope")])))

    for pid, path, label in (("P9", P9_FILE, "Exam Result Marks.xlsx"),
                             ("P9", P9U_FILE, "Uploaded Result.xlsx"),
                             ("P14", P14_FILE, "Leave Register.xlsx")):
        if os.path.isfile(path) and os.path.getsize(path):
            try:
                d = pd.read_csv(path, dtype=str, encoding="utf-8-sig").fillna("")
                out.append((pid, label, _p15_xlsx([(label[:-5], d)])))
            except Exception:
                pass
    return out

@st.cache_data(show_spinner=False, max_entries=3)
def _p15_zip_with_photos(excel_bytes, inner_name, photo_sig, db_mtime, cce_sig=(), p14_sig=(), panel_sig=()):
    """Panel-wise folders wali ZIP (har panel ka apna folder)."""
    import zipfile
    buf = io.BytesIO()
    top = {pid: _p15_folder(pid) for pid in DEFAULT_PANELS}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        def add(pid, arc, data=None, path=None):
            full = f"{top[pid]}/{arc}"
            if data is not None:
                z.writestr(full, data)
            else:
                z.write(path, full)

        files = [("P15", inner_name, excel_bytes, None)]
        files += [("P15", "student_photos/" + n, None, os.path.join(STUDENT_PHOTO_DIR, n)) for n, _, _ in photo_sig]
        files += [("P7", "cce_mark_backups/" + n, None, os.path.join(CCE_BACKUP_DIR, n)) for n, _, _ in cce_sig]
        files += [("P14", "p14_data/" + n, None, n) for n, _, _ in p14_sig]
        files += [(pid, arc, None, path) for pid, arc, path in _p15_data_files()]
        files += [(pid, arc, data, None) for pid, arc, data in _p15_panel_excels()]
        have = {f[0] for f in files}
        files += [(pid, "README.txt", "Abhi is panel ka koi data save nahi hai.", None)
                  for pid in DEFAULT_PANELS if pid not in have]
        for pid, arc, data, path in sorted(files, key=lambda f: int(f[0][1:])):   # P1, P2, P3 ... kram se
            add(pid, arc, data=data, path=path)
    return buf.getvalue()

def p15_restore_panels_from_zip(data):
    """Panel folders se P2 lists, P8, P9 aur P15 settings / syllabus wapas rakho. Return restored files count."""
    import zipfile
    simple = {os.path.basename(f): f for f in (DYNAMIC_LISTS_FILE, CCE_ROSTER_FILE, CCE_MARKS_FILE, P8_MARKS_FILE,
                                               P9_FILE, P9_CFG_FILE, P9U_FILE, _p7_subj_file(),
                                               _p7_teacher_file(), "p1_dropdown_config_schema.json")}
    settings = {os.path.basename(f): f for f in (NOTICE_FILE, PRE_LOGIN_CONFIG_FILE, PANEL_NAME_FILE,
                                                 MAP_FILE, TWIN_MAP_FILE, SYLLABUS_FILE)}
    n = 0
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            parts = info.filename.replace("\\", "/").split("/")
            if info.is_dir() or ".." in parts or "__MACOSX" in parts or parts[-1].startswith("._"):
                continue
            # ZIP extract karke dobara banayi ho to upar ek extra folder aa jata hai — P<No>- folder se padhna shuru karo
            start = next((i for i, x in enumerate(parts[:-1]) if re.match(r"P\d+-", x)), None)
            if start is None:
                continue
            parts = parts[start:]
            base, target = parts[-1], None
            if len(parts) == 2:
                target = simple.get(base)
            elif parts[1] == "settings":
                target = settings.get(base) or (base if base.lower().endswith(_PHOTO_EXTS) else None)
            elif parts[1] == SYLLABUS_UPLOAD_DIR:
                target = os.path.join(*parts[1:])
            if target:
                os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
                with open(target, "wb") as fh:
                    fh.write(z.read(info))
                n += 1
    if n:
        st.cache_data.clear()
        for k in ("dynamic_lists", "p1_dropdown_schemas", "panel_names", "notice_text",
                  "pre_login_config", "column_mappings", "p7_paper_subject_map", "p7_teacher_data"):
            st.session_state.pop(k, None)
    return n

def photos_restore_from_zip(data):
    """ZIP (P15 wali password-protected bhi chalegi) ke andar ki photos student_photos/ me wapas rakho. Return restored count."""
    try:
        import pyzipper as _zf
        _open = lambda b: _zf.AESZipFile(io.BytesIO(b))
    except Exception:
        import zipfile as _zf
        _open = lambda b: _zf.ZipFile(io.BytesIO(b))
    os.makedirs(STUDENT_PHOTO_DIR, exist_ok=True)
    n = 0
    with _open(data) as z:
        try:
            z.setpassword(P15_ZIP_PASSWORD.encode("utf-8"))
        except Exception:
            pass
        for info in z.infolist():
            name = os.path.basename(info.filename)
            if info.is_dir() or not name or name.startswith("._") or "__MACOSX" in info.filename or not name.lower().endswith(_PHOTO_EXTS) or info.file_size > 10 * 1024 * 1024 or "/settings/" in info.filename or "/syllabus_uploads/" in info.filename:
                continue
            with open(os.path.join(STUDENT_PHOTO_DIR, name), "wb") as fh:
                fh.write(z.read(info))
            n += 1
    return n

def p15_cce_sig():
    """cce_mark_backups/ ki Excel files ki (naam, mtime, size) list — ZIP cache ke liye."""
    out = []
    for _s, _p in cce_backup_files():
        try:
            out.append((os.path.basename(_p), int(os.path.getmtime(_p)), os.path.getsize(_p)))
        except Exception:
            pass
    return tuple(out)

def p15_p14_sig():
    out = []
    for _p in (P14_FILE, P14_LISTS_FILE, P14_SETTINGS_FILE):
        if os.path.exists(_p):
            out.append((_p, int(os.path.getmtime(_p)), os.path.getsize(_p)))
    return tuple(out)

def p15_restore_p14_from_zip(data):
    """ZIP ke andar p14_data/ (leave_applications.csv, p14_lists.json, p14_settings.json) ko P14 me wapas rakho. Return records count (None = zip me P14 data nahi)."""
    try:
        import pyzipper as _zf
        _open = lambda b: _zf.AESZipFile(io.BytesIO(b))
    except Exception:
        import zipfile as _zf
        _open = lambda b: _zf.ZipFile(io.BytesIO(b))
    n = None
    with _open(data) as z:
        try:
            z.setpassword(P15_ZIP_PASSWORD.encode("utf-8"))
        except Exception:
            pass
        for info in z.infolist():
            _fn = info.filename.replace("\\", "/")
            if info.is_dir() or "p14_data/" not in _fn:
                continue
            base = os.path.basename(_fn)
            raw = z.read(info)
            if base == P14_FILE:
                _d = pd.read_csv(io.BytesIO(raw), dtype=str, encoding="utf-8-sig").fillna("")
                for _c in P14_COLS:
                    if _c not in _d.columns: _d[_c] = ""
                _p14_save(_d[P14_COLS])
                n = len(_d)
            elif base in (P14_LISTS_FILE, P14_SETTINGS_FILE):
                json.loads(raw.decode("utf-8"))   # sahi JSON ho tabhi likho
                with open(base, "wb") as fh:
                    fh.write(raw)
    return n

def p15_restore_cce_from_zip(data):
    """ZIP ke andar cce_mark_backups/*.xlsx ho to unke marks P7 ke CCE Marks Database me bhar do (purane marks badal jaate hain).
    Return (sheets, marks, files)."""
    try:
        import pyzipper as _zf
        _open = lambda b: _zf.AESZipFile(io.BytesIO(b))
    except Exception:
        import zipfile as _zf
        _open = lambda b: _zf.ZipFile(io.BytesIO(b))
    n_sh = n_mk = n_fl = 0
    with _open(data) as z:
        try:
            z.setpassword(P15_ZIP_PASSWORD.encode("utf-8"))
        except Exception:
            pass
        for info in z.infolist():
            _fn = info.filename.replace("\\", "/")
            if info.is_dir() or "cce_mark_backups/" not in _fn or not _fn.lower().endswith(".xlsx") or os.path.basename(_fn).startswith(("~$", "._")):
                continue
            parsed = cce_restore_parse(z.read(info), "")
            _sh, _mk, _sk = cce_restore_apply(parsed, True)
            n_sh += _sh; n_mk += _mk; n_fl += 1
    return n_sh, n_mk, n_fl

class _P15BytesUpload:
    """Zip ke andar ki file ko uploaded-file jaisa dikhane wala chhota wrapper (read_uploaded_file_as_csv_df ke liye)."""
    def __init__(self, name, data):
        self.name, self._d = name, data
    def getvalue(self):
        return self._d

def master_normalize_headers(df):
    """Excel / CSV ke column naam ko Master DB schema ke naam me badalta hai (dot, underscore, 'Number' vs 'No.', spacing ka fark ignore).
    Jaise 'Enrollment No' / 'Enrollment Number' / 'ENROLLMENT_NO' -> 'Enrollment No.'. Schema ke bahar ke columns jaise ke taise rehte hain."""
    simp = lambda t: re.sub(r"[^a-z0-9]", "", str(t).casefold()).replace("number", "no").replace("enrolment", "enrollment")
    exact = {" ".join(c.split()).casefold(): c for c in DEFAULT_COLUMNS}
    loose = {}
    for c in DEFAULT_COLUMNS:
        loose.setdefault(simp(c), c)
    loose.update({"enrollmentid": "Enrollment No.", "enrollment": "Enrollment No.", "enrollmentno": "Enrollment No.",
                  "applicationno": "Admission Application Number", "applicationnumber": "Admission Application Number",
                  "appno": "Admission Application Number", "applicationnum": "Admission Application Number",
                  "admissionapplicationno": "Admission Application Number", "fathername": "Father Name",
                  "mothername": "Mother Name", "studentname": "Student Name", "nameofstudent": "Student Name",
                  "enrollno": "Enrollment No.", "enrolno": "Enrollment No.", "enrollmentnumber": "Enrollment No.",
                  "name": "Student Name", "mobno": "Mobile Number", "mobile": "Mobile Number", "mobileno2": "Mobile Number 2", "mobile2": "Mobile Number 2", "mobno2": "Mobile Number 2",
                  "alternatemobileno": "Mobile Number 2", "dob": "Date of Birth",
                  "aadhar": "Aadhar Card No.", "aadhaar": "Aadhar Card No.", "aadharno": "Aadhar Card No.", "aadhaarno": "Aadhar Card No.",
                  "aadharcardno": "Aadhar Card No.", "aadhaarcardno": "Aadhar Card No.", "aadharcard": "Aadhar Card No.", "aadhaarcard": "Aadhar Card No.",
                  "aadharnumber": "Aadhar Card No.", "aadhaarnumber": "Aadhar Card No."})
    ren, used = {}, set()
    for c in df.columns:
        tgt = exact.get(" ".join(str(c).split()).casefold()) or loose.get(simp(c))
        if tgt and tgt not in used:
            ren[c] = tgt
            used.add(tgt)
    return df.rename(columns=ren)

def p15_read_master_zip(data):
    """P15 wali password-protected ZIP kholo. Return (DataFrame, andar ki file ka naam).
    Pehle master_database_backup.csv (asli DB ki copy) lete hain; wo na ho to ZIP ki .xlsx / .csv."""
    try:
        import pyzipper as _zf
        _open = lambda b: _zf.AESZipFile(io.BytesIO(b))
    except Exception:
        import zipfile as _zf
        _open = lambda b: _zf.ZipFile(io.BytesIO(b))
    with _open(data) as z:
        try:
            z.setpassword(P15_ZIP_PASSWORD.encode("utf-8"))
        except Exception:
            pass
        files = [i for i in z.infolist() if not i.is_dir() and "student_photos/" not in i.filename.replace("\\", "/") and "cce_mark_backups/" not in i.filename.replace("\\", "/")]
        def _pick(pred):
            return next((i for i in files if pred(os.path.basename(i.filename).lower())), None)
        info_csv = _pick(lambda n: n in ("master_database_backup.csv", "master_database.csv"))
        info_xl = (_pick(lambda n: n.startswith("master_database") and n.endswith(".xlsx"))
                   or next((i for i in files if "/" not in i.filename and i.filename.lower().endswith(".xlsx")), None))
        info = info_xl or info_csv or next((i for i in files if "/" not in i.filename and i.filename.lower().endswith(".csv")), None)
        if info is None:
            raise ValueError("ZIP ke andar Excel / CSV file nahi mili.")
        try:
            raw = z.read(info)
            raw_csv = z.read(info_csv) if (info_csv is not None and info_csv is not info) else None
        except RuntimeError as e:
            raise ValueError("ZIP ka password galat hai ya ZIP kharab hai.") from e
    df = master_normalize_headers(read_uploaded_file_as_csv_df(_P15BytesUpload(os.path.basename(info.filename), raw)))
    # 🟢 ZIP me Excel ho to wahi (aapke badle hue data wali) file use hoti hai — pehle hamesha purani CSV copy padhi jaati thi,
    # isliye Excel me bhara Enrollment (ya koi bhi badlav) aata hi nahi tha. Excel me jo columns nahi hain, wo CSV copy se
    # Application Number match karke bhar diye jate hain.
    if raw_csv is not None and not df.empty:
        try:
            base = master_normalize_headers(read_uploaded_file_as_csv_df(_P15BytesUpload("master_database_backup.csv", raw_csv)))
            _k = "Admission Application Number"
            if _k in df.columns and _k in base.columns:
                _nk = lambda ser: ser.astype(str).str.strip().str.replace(r"\.0+$", "", regex=True)
                miss = [c for c in base.columns if c in DEFAULT_COLUMNS and c not in df.columns]
                if miss:
                    b2 = base.assign(_kk=_nk(base[_k])).drop_duplicates("_kk")[["_kk"] + miss]
                    df = df.assign(_kk=_nk(df[_k])).merge(b2, on="_kk", how="left").drop(columns="_kk").fillna("")
        except Exception:
            pass
    return df, os.path.basename(info.filename)

def _p1_render_photo_backup_ui(pfx):
    ss = st.session_state
    st.markdown("**📷 Student Photos ka Backup (ZIP)**")
    _now = len([f for f in os.listdir(STUDENT_PHOTO_DIR) if f.lower().endswith(_PHOTO_EXTS)]) if os.path.isdir(STUDENT_PHOTO_DIR) else 0
    st.caption(f"Abhi {_now} photos folder me hain. ZIP me saari photos aur Master Database ki CSV copy rakhi jaati hai.")
    b1, b2 = st.columns(2)
    if b1.button("📦 Photos ka ZIP banayein", key=f"{pfx}_mk", use_container_width=True):
        _zb, _zn = photos_backup_zip_bytes()
        if _zn:
            ss[f"{pfx}_zip"] = (_zb, _zn, pd.Timestamp.now().strftime("%Y%m%d_%H%M"))
        else:
            ss.pop(f"{pfx}_zip", None)
            st.warning("Abhi koi student photo nahi hai.")
    _z = ss.get(f"{pfx}_zip")
    if _z:
        b2.download_button(f"⬇️ Download ZIP ({_z[1]} photos)", _z[0], file_name=f"Student_Photos_Backup_{_z[2]}.zip",
                           mime="application/zip", key=f"{pfx}_dl", use_container_width=True)
    _up = st.file_uploader("♻️ Photos wapas laayein (Backup ZIP upload karein)", type=["zip"], key=f"{pfx}_up")
    if _up is not None:
        st.warning("Restore par ZIP ki photos folder me aayengi; same naam ki photo badal jayegi.")
        if confirm_select("Photos restore ki pushti chunein:", key=f"{pfx}_ok") and st.button("♻️ Photos restore karo", type="primary", key=f"{pfx}_go"):
            try:
                _rn = photos_restore_from_zip(_up.getvalue())
                _sn = student_photo_sync_from_folder()
                st.success(f"✅ {_rn} photos wapas aa gayi" + (f" aur {_sn} students ke 'Student Photo' column me darj hui." if _sn else "."))
            except Exception as e:
                st.error(f"Restore fail hua: {e}")

def _upd_table(df, height=380):
    """P15 jaisa table: header ke neeche, pehli row se pehle har column ka search box (table ke andar), S.No. 1 se."""
    render_inline_filter_table(df.fillna("").astype(str), height=height)

def _p1_render_master_view():
    full = with_current_year(load_live_data().reset_index(drop=True))
    st.markdown(
        "<div class='upd-banner'><div class='h'>🗄️ Master Database List</div>"
        "<div class='d'>Poori list yahan dikhti hai. Har column ke search box <b>header ke neeche, table ke andar</b> hain — type karte hi list filter hoti hai. "
        "Header par click karke sort karein. Badlav karne ke liye upar <b>✏️ Sudharein</b> chunein.</div></div>", unsafe_allow_html=True)
    st.markdown(_upd_tiles([("Total students", len(full), _UPD_GOLD, "Master DB me"),
                            ("Roll No. khali", int((full["Roll No."].map(_upd_n) == "").sum()), _UPD_ROSE, "bharna baaki"),
                            ("Unique ID khali", int((full["Unique ID"].map(_upd_n) == "").sum()), _UPD_BLUE, "bharna baaki")]), unsafe_allow_html=True)
    if full.empty:
        st.info("Master Database abhi khali hai.")
        return
    cols = [c for c in DEFAULT_COLUMNS if c in full.columns and c not in ("Application Number", "Payment Date", "Student Photo")]
    _tbl = full[cols].copy()
    if photo_col_toggle("photo_col_master_list"):
        _tbl.insert(0, PHOTO_GRID_NAME, p15_photo_uris(full))     # 📷 S.No. ke baad photo / Institute logo
    _upd_table(_tbl, height=560)

def _p1_render_cce_view():
    full = cce_marks_load().reset_index(drop=True)
    st.markdown(
        "<div class='upd-banner'><div class='h'>📝 CCE Marks List</div>"
        "<div class='d'>Saved CCE marks ki poori list. Search box <b>header ke neeche, table ke andar</b> hain. "
        "Badlav karne ke liye upar <b>✏️ Sudharein</b> chunein.</div></div>", unsafe_allow_html=True)
    st.markdown(_upd_tiles([("Marks entries", len(full), _UPD_GOLD, "saved"),
                            ("Roll No. khali", int((full["Roll No."].map(_upd_n) == "").sum()) if len(full) else 0, _UPD_ROSE, "bharna baaki"),
                            ("Students", full["Application Number"].nunique() if len(full) else 0, _UPD_BLUE, "marks wale")]), unsafe_allow_html=True)
    if full.empty:
        st.info("Abhi koi CCE marks saved nahi hain.")
        return
    _upd_table(full, height=560)

# ---------- MASTER DATABASE update ----------
def master_update_plan(up_df, key_col, mode, keep_old_if_blank, only_cols=None):
    """Upload ki hui file ko Master DB se Application No. (key) par match karke plan banata hai — abhi save nahi karta.
    mode: 'both' (update + naye add) | 'update_only' | 'fill_only' (sirf khali cells bharo + naye add).
    only_cols: diya ho to sirf ye columns (aur key) update hote hain — baaki columns ignore."""
    cur = load_live_data().reset_index(drop=True)
    _n = master_normalize_headers(up_df)
    _n = _n.loc[:, ~_n.columns.duplicated()]
    _known = [c for c in _n.columns if c in DEFAULT_COLUMNS]
    unknown = [str(c) for c in _n.columns if c not in DEFAULT_COLUMNS]
    if only_cols is not None:
        _known = [c for c in _known if c == key_col or c in only_cols]
    up = _n[_known].copy()
    try:
        up = apply_name_proper_case(up)
    except Exception:
        pass
    if key_col not in up.columns:
        return {"error": f"Upload file me '{key_col}' column nahi mila.", "unknown": unknown}
    up = up.fillna("").astype(str)
    up["_k"] = up[key_col].map(_upd_n)
    blank_key = int((up["_k"] == "").sum())
    up = up[up["_k"] != ""]
    dup = int(up["_k"].duplicated(keep="last").sum())
    up = up.drop_duplicates("_k", keep="last")
    pos_map = {}
    for i, k in enumerate(cur[key_col].map(_upd_n).tolist()):
        if k:
            pos_map.setdefault(k, []).append(i)
    cols = [c for c in up.columns if c not in (key_col, "_k", "Academic Year")]    # Academic Year auto-calculated hai
    changes, new_rows = [], []
    n_upd = n_same = n_skip_new = 0
    for r in up.to_dict(orient="records"):
        k = r["_k"]
        if k in pos_map:
            hit = False
            for pos in pos_map[k]:
                for c in cols:
                    nv, ov = _upd_n(r[c]), _upd_n(cur.at[pos, c])
                    if nv == "" and keep_old_if_blank:
                        continue
                    if mode == "fill_only" and ov != "":
                        continue
                    if nv != ov:
                        changes.append({"Application No.": k, "Student": _upd_n(cur.at[pos, "Student Name"]) if "Student Name" in cur.columns else "",
                                        "Column": c, "Purani value": ov, "Nayi value": nv})
                        cur.at[pos, c] = nv
                        hit = True
            n_upd += 1 if hit else 0
            n_same += 0 if hit else 1
        else:
            if mode == "update_only":
                n_skip_new += 1
            else:
                row = {c: "" for c in DEFAULT_COLUMNS}
                for c in up.columns:
                    if c in row:
                        row[c] = _upd_n(r[c])
                row[key_col] = k
                if not row.get("Target Panel Visibility"):
                    row["Target Panel Visibility"] = "P3"
                new_rows.append(row)
    result = pd.concat([cur, pd.DataFrame(new_rows, columns=DEFAULT_COLUMNS)], ignore_index=True) if new_rows else cur
    ch = pd.DataFrame(changes, columns=["Application No.", "Student", "Column", "Purani value", "Nayi value"])
    return {"error": "", "result": result, "changes": ch, "new_rows": pd.DataFrame(new_rows, columns=DEFAULT_COLUMNS),
            "n_upd": n_upd, "n_same": n_same, "n_new": len(new_rows), "n_skip_new": n_skip_new,
            "blank_key": blank_key, "dup": dup, "unknown": unknown, "cols": len(cols), "rows": len(up)}

def _p1_render_master_file_update():
    ss = st.session_state
    cur = load_live_data()
    st.markdown(
        "<div class='upd-banner'><div class='h'>🗄️ Master Database — Data Update</div>"
        "<div class='d'>Naya / sudhra hua data file se lagayein. Match <b>Application Number</b> se hota hai: purane students ka data update, "
        "naye students add. Apply se pehle <b>apne aap backup</b> ban jata hai, isliye kuch galat ho to wapas la sakte hain.</div></div>",
        unsafe_allow_html=True)
    st.markdown(_upd_tiles([("Abhi Master DB me", len(cur), _UPD_GOLD, "students (rows)"),
                            ("Columns", len(DEFAULT_COLUMNS), _UPD_BLUE, "schema"),
                            ("Backups", len(_upd_backup_files(MASTER_BACKUP_DIR, "Master DB Backup - ")), _UPD_GREEN, f"folder: {MASTER_BACKUP_DIR}/")]),
                unsafe_allow_html=True)
    st.markdown(_upd_steps(1), unsafe_allow_html=True)

    rc = ss.get("p1_upd_m_reset", 0)
    f = st.file_uploader("📤 Master Database file chunein (CSV / XLSX / XLS / ZIP)", type=["csv", "xlsx", "xls", "zip"], key=f"p1_upd_m_file_{rc}")
    o1, o2, o3 = st.columns([1.2, 1.4, 1.2])
    _mkeys = ["Admission Application Number"] + [c for c in DEFAULT_COLUMNS if c not in ("Admission Application Number", "Academic Year")]
    key_col = o1.selectbox("🔑 Master DB ka match column", _mkeys, key="p1_upd_m_key",
                           help="Master DB ka wo column jisse file ke student ko pehchana jayega.")
    mode_lbl = o2.selectbox("⚙️ Kaise update karein?", ["Update + naye students add", "Sirf update (naye add na karein)", "Sirf khali cells bharein (+ naye add)"],
                            key="p1_upd_m_mode")
    mode = {"Update + naye students add": "both", "Sirf update (naye add na karein)": "update_only"}.get(mode_lbl, "fill_only")
    keep_old = o3.checkbox("Upload me cell khali ho to purani value na hatayein", value=True, key="p1_upd_m_keep")

    if f is not None:
        try:
            up_df = read_uploaded_file_as_csv_df(f)
        except Exception as e:
            st.error(f"File padhne me samasya: {e}")
            up_df = pd.DataFrame()
        if up_df.empty:
            st.warning("File me koi valid data nahi mila.")
        else:
            _raw_cols = [str(c) for c in dict.fromkeys(up_df.columns)]
            def _guess(raw):
                g = master_normalize_headers(pd.DataFrame(columns=[raw])).columns[0]
                return g if g in DEFAULT_COLUMNS else None
            _fk = f"{rc}_{abs(hash((f.name, tuple(_raw_cols))))}"
            st.markdown("**🔗 Match: file ka kaun sa column, Master DB ke `" + key_col + "` se milana hai?**")
            _gi = next((n for n, c in enumerate(_raw_cols) if _guess(c) == key_col), 0)
            file_key = st.selectbox("File ka match column", _raw_cols, index=_gi, key=f"p1_upd_m_fkey_{_fk}")
            st.markdown("**🧩 File ke kaun se columns lene hain? Sirf wahi lagenge, baaki sab ignore.**")
            _pick = st.multiselect("File ke columns chunein", [c for c in _raw_cols if c != file_key], key=f"p1_upd_m_pick_{_fk}",
                                   help="File ke saare columns yahan hain. Jo chunenge sirf unka data Master DB me jayega.")
            if not _pick:
                st.info("👆 Upar se file ke woh column(s) chunein jo lene hain — tab tak kuch bhi update nahi hoga.")
                return
            st.caption("Har chune hue file column ke liye batayein ki wo Master DB ke kis column me jayega:")
            _tcols = [c for c in DEFAULT_COLUMNS if c not in (key_col, "Academic Year")]
            _map, _mc = {}, st.columns(min(3, len(_pick)))
            for n, raw in enumerate(_pick):
                g = _guess(raw)
                with _mc[n % len(_mc)]:
                    _map[raw] = st.selectbox(f"📄 {raw}  →  🗄️", _tcols, index=(_tcols.index(g) if g in _tcols else None),
                                             placeholder="Master DB column chunein", key=f"p1_upd_m_map_{_fk}_{raw}")
            if any(v is None for v in _map.values()):
                st.info("👆 Har chune hue column ke liye Master DB column chunein.")
                return
            if len(set(_map.values())) < len(_map):
                st.error("Do file columns ek hi Master DB column me ja rahe hain — alag-alag chunein.")
                return
            _sub = up_df[[file_key] + list(_map)].copy()
            _sub.columns = [key_col] + [_map[c] for c in _map]
            plan = master_update_plan(_sub, key_col, mode, keep_old, only_cols=None)
            if plan["error"]:
                st.error(plan["error"])
                st.caption("File ke columns: " + ", ".join(map(str, up_df.columns[:25])))
            else:
                st.markdown(_upd_steps(2), unsafe_allow_html=True)
                st.markdown(_upd_tiles([
                    ("Naye students", plan["n_new"], _UPD_GREEN, "add honge"),
                    ("Update honge", plan["n_upd"], _UPD_GOLD, "students ka data badlega"),
                    ("Koi badlav nahi", plan["n_same"], _UPD_GREY, "pehle se same"),
                    ("Cells badlenge", len(plan["changes"]), _UPD_BLUE, "total cell changes"),
                    ("Chhode gaye", plan["n_skip_new"] + plan["blank_key"], _UPD_RED, "naye (update-only) / khali key")]),
                    unsafe_allow_html=True)
                if plan["dup"]:
                    st.caption(f"ℹ️ File me {plan['dup']} duplicate Application No. the — har ek ki aakhri row li gayi.")
                if plan["unknown"]:
                    st.caption("ℹ️ Ye columns Master DB schema me nahi hain, isliye ignore hue: " + ", ".join(plan["unknown"][:15]) + (" …" if len(plan["unknown"]) > 15 else ""))
                ch = plan["changes"]
                t1, t2 = st.tabs([f"✏️ Badlav ({len(ch)})", f"➕ Naye students ({plan['n_new']})"])
                with t1:
                    if ch.empty:
                        st.info("Koi cell nahi badlega.")
                    else:
                        by_col = ch.groupby("Column").size().sort_values(ascending=False).rename("Badle cells").reset_index()
                        st.markdown("<div class='p1-sec'>Column-wise badle cells</div>", unsafe_allow_html=True)
                        _upd_table(by_col, height=240)
                        st.markdown("<div class='p1-sec'>Purani → Nayi value</div>", unsafe_allow_html=True)
                        _upd_table(ch, height=380)
                        st.download_button("⬇️ Poori badlav list (CSV)", data=ch.to_csv(index=False).encode("utf-8-sig"),
                                           file_name="master_update_changes.csv", mime="text/csv", key="p1_upd_m_dlch")
                with t2:
                    if plan["new_rows"].empty:
                        st.info("Koi naya student add nahi hoga.")
                    else:
                        show = [c for c in ("Admission Application Number", "Student Name", "Father Name", "Degree", "Branch", "Subject") if c in plan["new_rows"].columns]
                        _upd_table(plan["new_rows"][show])

                st.markdown(_upd_steps(4), unsafe_allow_html=True)
                total_work = len(ch) + plan["n_new"]
                if total_work == 0:
                    st.info("Is file se Master DB me kuch update karne layak nahi mila.")
                else:
                    ok = confirm_select("Update ki pushti (Confirmation) chunein:", key=f"p1_upd_m_ok_{rc}")
                    if st.button("✅ Backup lekar Master Database update karein", type="primary", use_container_width=True,
                                 disabled=not ok, key=f"p1_upd_m_btn_{rc}"):
                        try:
                            bp = _upd_make_backup(DB_FILE, MASTER_BACKUP_DIR, "Master DB Backup - ")
                            save_live_data(plan["result"])
                            ss["p1_upd_m_reset"] = rc + 1
                            ss["p1_flash"] = (f"Master DB update ho gaya: {plan['n_new']} naye, {plan['n_upd']} students update." +
                                              (f" Backup: {os.path.basename(bp)}" if bp else ""), "✅")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Update fail hua: {e}")

    # Backup history (restore / download)
    with st.expander("🕘 Master DB Backups (download / wapas laayein)", expanded=False):
        files = _upd_backup_files(MASTER_BACKUP_DIR, "Master DB Backup - ")
        if not files:
            st.info("Abhi koi backup nahi hai. Pehla update apply karte hi yahan dikhega.")
        for no, fn in enumerate(files[:6], 1):
            p = os.path.join(MASTER_BACKUP_DIR, fn)
            day, clock = _upd_backup_when(fn)
            latest = "<span style='background:#1e7a46;color:#fff;border-radius:10px;padding:2px 9px;font-size:12px'>Sabse naya</span>" if no == 1 else ""
            with st.container(border=True):
                st.markdown(
                    f"<div style='font-size:16px;font-weight:700;color:#5a1020'>🗄️ Backup {no} &nbsp;{latest}</div>"
                    f"<div style='font-size:15px;margin:6px 0 2px'>📅 <b>{day}</b> &nbsp;&nbsp; 🕒 <b>{clock}</b></div>"
                    f"<div class='p1-muted' style='margin-bottom:8px'>💾 {os.path.getsize(p)//1024} KB</div>",
                    unsafe_allow_html=True)
                r1, r2 = st.columns(2)
                with open(p, "rb") as fh:
                    r1.download_button("⬇️ Download", fh.read(), file_name=fn, mime="text/csv", key=f"p1_upd_m_bk_dl_{fn}", use_container_width=True)
                if r2.button("↩️ Restore", key=f"p1_upd_m_bk_rs_{fn}", use_container_width=True):
                    ss["p1_upd_m_restore_pending"] = fn
        pend = ss.get("p1_upd_m_restore_pending")
        if pend and pend in files:
            st.warning(f"{' · '.join(_upd_backup_when(pend))} wale backup se Master DB wapas set hoga (abhi ka data pehle backup ho jayega).")
            if confirm_select("Restore ki pushti chunein:", key="p1_upd_m_rs_ok") and st.button("↩️ Haan, restore karo", type="primary", key="p1_upd_m_rs_go"):
                try:
                    _upd_make_backup(DB_FILE, MASTER_BACKUP_DIR, "Master DB Backup - ")
                    old = pd.read_csv(os.path.join(MASTER_BACKUP_DIR, pend), dtype=str).fillna("")
                    for c in DEFAULT_COLUMNS:
                        if c not in old.columns:
                            old[c] = ""
                    save_live_data(old[DEFAULT_COLUMNS])
                    ss.pop("p1_upd_m_restore_pending", None)
                    ss["p1_flash"] = ("Master DB restore ho gaya.", "↩️")
                    st.rerun()
                except Exception as e:
                    st.error(f"Restore fail hua: {e}")
        st.markdown("---")
        _p1_render_photo_backup_ui("p1_upd_ph")

# ---------- CCE MARKS update ----------
def cce_update_plan(parsed, mode):
    """parsed (cce_restore_parse jaisa) ko saved CCE marks se milakar plan: har entry ka status new / changed / same / skip."""
    idx = {}
    for r in cce_marks_load().to_dict(orient="records"):
        idx[_cce_key(r["Application Number"], r["Semester/Year"], r["Paper/Subject"])] = r
    ents = []
    for pi, p in enumerate(parsed):
        for u in p["updates"]:
            old = idx.get(_cce_key(u["app"], u["scope"], u["paper"]))
            ov = [str(old[c]).strip() for c in ("CCE-I", "CCE-II", "CCE-III")] if old else ["", "", ""]
            nv = [str(x).strip() for x in u["vals"]]
            if old is None or not any(ov):
                st_ = "new"
            elif ov == nv:
                st_ = "same"
            else:
                st_ = "skip" if mode == "fill_only" else "changed"
            ents.append({"pi": pi, "status": st_, "u": u, "old": ov, "new": nv})
    return ents

def _cce_flat_to_parsed(df):
    """cce_marks_database.csv jaisi flat CSV/Excel -> parsed (ek pseudo sheet)."""
    need = ["Application Number", "Semester/Year", "Paper/Subject"]
    cols = {" ".join(str(c).split()).casefold(): c for c in df.columns}
    miss = [n for n in need if n.casefold() not in cols]
    if miss:
        return None, "Flat file me ye columns zaroori hain: " + ", ".join(miss)
    g = lambda r, n: _upd_n(r.get(cols.get(n.casefold(), ""), "")) if n.casefold() in cols else ""
    ups = []
    for r in df.to_dict(orient="records"):
        vals = [_cce_mark_fmt(g(r, c)) for c in ("CCE-I", "CCE-II", "CCE-III")]
        if not g(r, "Application Number") or all(v == "" for v in vals):
            continue
        ups.append({"app": g(r, "Application Number"), "scope": g(r, "Semester/Year"), "paper": g(r, "Paper/Subject"),
                    "exam": g(r, "Examination"), "name": g(r, "Student Name"), "roll": g(r, "Roll No."),
                    "vals": vals, "total": g(r, "CCE Total"), "session": g(r, "Session")})
    return [{"sheet": "File", "exam": "", "session": "", "scope": "x", "roster": [], "updates": ups, "students": len({u["app"] for u in ups}), "warn": ""}], ""

def _p1_render_cce_file_update():
    ss = st.session_state
    store = cce_marks_load()
    st.markdown(
        "<div class='upd-banner'><div class='h'>📝 CCE Marks — Data Update</div>"
        "<div class='d'><b>CCE Mark Backup (.xlsx)</b> ya marks ki CSV upload karein. Marks <b>Application No. + Semester + Paper</b> se match hote hain; "
        "apply se pehle abhi ka CCE marks data <b>apne aap backup</b> ho jata hai.</div></div>", unsafe_allow_html=True)
    st.markdown(_upd_tiles([("Saved marks entries", len(store), _UPD_GOLD, "Marks Database"),
                            ("Students", store["Application Number"].nunique() if len(store) else 0, _UPD_BLUE, "marks wale"),
                            ("Sessions", len(cce_backup_sessions(store)), _UPD_GREEN, "backup Excel files"),
                            ("Pre-update backups", len(_upd_backup_files(CCE_PREBACKUP_DIR, "CCE Marks DB - ")), _UPD_GREY, f"folder: {CCE_PREBACKUP_DIR}/")]),
                unsafe_allow_html=True)
    st.markdown(_upd_steps(1), unsafe_allow_html=True)

    rc = ss.get("p1_upd_c_reset", 0)
    f = st.file_uploader("📤 CCE Mark Backup (.xlsx) ya marks CSV chunein", type=["xlsx", "csv"], key=f"p1_upd_c_file_{rc}")
    mode_lbl = st.selectbox("⚙️ Kaise update karein?", ["Naye + badle hue marks update karein", "Sirf khali jagah bharein (saved marks na chhuein)"], key="p1_upd_c_mode")
    mode = "fill_only" if mode_lbl.startswith("Sirf khali") else "both"
    if f is None:
        return
    try:
        if f.name.lower().endswith(".csv"):
            flat = read_uploaded_file_as_csv_df(f)
            parsed, err = _cce_flat_to_parsed(flat)
            if err:
                st.error(err); return
        else:
            parsed = cce_restore_parse(f.getvalue(), str(ss.get("p7_session_pick", "") or "").strip())
    except Exception as e:
        st.error(f"File padhne me samasya: {e}")
        return
    ents = cce_update_plan(parsed, mode)
    cnt = lambda s: sum(1 for e in ents if e["status"] == s)
    st.markdown(_upd_steps(2), unsafe_allow_html=True)
    st.markdown(_upd_tiles([("Naye marks", cnt("new"), _UPD_GREEN, "pehle saved nahi the"),
                            ("Badlenge", cnt("changed"), _UPD_GOLD, "purane marks se alag"),
                            ("Same", cnt("same"), _UPD_GREY, "koi badlav nahi"),
                            ("Chhode gaye", cnt("skip"), _UPD_RED, "saved marks (khali-bharo mode)")]), unsafe_allow_html=True)
    _upd_table(pd.DataFrame([{"Sheet": p["sheet"], "Examination": p["exam"] or "-", "Session": p["session"] or "-", "Scope": p["scope"] if p["scope"] != "x" else "-",
                                "Students": p["students"], "Marks entries": len(p["updates"]), "Note": p["warn"]} for p in parsed]))
    show = [e for e in ents if e["status"] in ("new", "changed")]
    lbl = {"new": "➕ Naya", "changed": "✏️ Badlega"}
    if show:
        st.markdown("<div class='p1-sec'>Preview — kya update hoga</div>", unsafe_allow_html=True)
        _upd_table(pd.DataFrame([{"Status": lbl[e["status"]], "Application No.": e["u"]["app"], "Student": e["u"]["name"], "Semester": e["u"]["scope"],
                                    "Paper": e["u"]["paper"], "Purane (I|II|III)": " | ".join(x or "–" for x in e["old"]),
                                    "Naye (I|II|III)": " | ".join(x or "–" for x in e["new"])} for e in show[:500]]))
    st.markdown(_upd_steps(4), unsafe_allow_html=True)
    if not show:
        st.info("Is file se CCE marks me kuch update karne layak nahi mila.")
        return
    ok = confirm_select("Update ki pushti (Confirmation) chunein:", key=f"p1_upd_c_ok_{rc}")
    if st.button("✅ Backup lekar CCE marks update karein", type="primary", use_container_width=True, disabled=not ok, key=f"p1_upd_c_btn_{rc}"):
        try:
            bp = _upd_make_backup(CCE_MARKS_FILE, CCE_PREBACKUP_DIR, "CCE Marks DB - ")
            for pi, p in enumerate(parsed):
                ups = [e["u"] for e in ents if e["pi"] == pi and e["status"] in ("new", "changed")]
                ro = ({"exam": p["exam"], "scope": p["scope"], "rows": p["roster"], "session": p["session"]} if p["roster"] and p["scope"] else None)
                if ups or ro:
                    cce_marks_save(ups, roster=ro)
            ss["p1_upd_c_reset"] = rc + 1
            ss["p1_flash"] = (f"CCE marks update ho gaye: {len(show)} entries." + (f" Backup: {os.path.basename(bp)}" if bp else ""), "✅")
            st.rerun()
        except Exception as e:
            st.error(f"Update fail hua: {e}")
    with st.expander("🕘 Pre-update CCE backups (download)", expanded=False):
        fl = _upd_backup_files(CCE_PREBACKUP_DIR, "CCE Marks DB - ")
        if not fl:
            st.info("Abhi koi backup nahi hai.")
        for fn in fl[:8]:
            with open(os.path.join(CCE_PREBACKUP_DIR, fn), "rb") as fh:
                st.download_button(f"⬇️ {fn[:-4]}", fh.read(), file_name=fn, mime="text/csv", key=f"p1_upd_c_bk_{fn}")

def _upd_colsearch(df, cols, kp):
    """P15 jaisa: har column ke naam ke neeche search box (4 ek row me). Sab bhare boxes ki shart AND me lagti hai."""
    vals = {}
    for rs in range(0, len(cols), 4):
        chunk = cols[rs:rs + 4]
        for slot, c in zip(st.columns(len(chunk)), chunk):
            with slot:
                vals[c] = st.text_input(c, key=f"{kp}_{c}", placeholder="🔎 खोजें...")
    mask = pd.Series(True, index=df.index)
    act = []
    for c, t in vals.items():
        t = (t or "").strip()
        if t:
            act.append((c, t))
            mask &= df[c].astype(str).str.contains(t, case=False, na=False, regex=False)
    if act:
        def _clr():
            for c_ in cols:
                st.session_state[f"{kp}_{c_}"] = ""
        cap, clr = st.columns([4, 1])
        cap.caption(f"🔎 सर्च फ़िल्टर सक्रिय है — कुल `{int(mask.sum())}` रिकॉर्ड मैच हुए (पूरे `{len(df)}` रिकॉर्ड्स में से)।")
        clr.button("🧹 सर्च साफ़ करें", key=f"{kp}_clear", use_container_width=True, on_click=_clr)
    return df[mask], tuple(act)

# ---------- LIST DEKHEIN / SUDHARIN (edit) — Master Database ----------
_UPD_M_SHOW_DEFAULT = ["Admission Application Number", "Student Name", "Father Name", "Roll No.", "Unique ID",
                       "Enrollment No.", "Mobile Number", "Mobile Number 2", "Degree", "Branch", "Subject", "Status", "Current Year"]
_UPD_STATUS_OPTS = ["Regular", "EX-STUDENT", "Dropout", "Passout"]

def _upd_status_norm(v):
    """Purani alag-alag spelling ko 3 standard value me badalta hai; pehchan na ho to khali (dropdown me dikhane ke liye)."""
    t = re.sub(r"[^a-z]", "", _upd_n(v).casefold())
    if t.startswith("regular"):
        return "Regular"
    if t in ("exstudent", "exstudents"):
        return "EX-STUDENT"
    if t in ("dropout", "dropouts"):
        return "Dropout"
    if t in ("passout", "passouts", "passedout"):
        return "Passout"
    return ""

def _upd_changes(orig, edited, cols):
    """orig/edited: same index wale DataFrame (text). Return [(idx, col, old, new)]."""
    out = []
    for i in edited.index:
        if i not in orig.index:
            continue
        for c in cols:
            o, n = _upd_n(orig.at[i, c]), _upd_n(edited.at[i, c])
            if o != n:
                out.append((i, c, o, n))
    return out

def _p1_render_mobile_edit():
    """Ek student ke do Mobile No. — upar 1st, uske neeche 2nd."""
    ss = st.session_state
    full = load_live_data().reset_index(drop=True)
    if full.empty:
        return
    ver = ss.get("p1_mob_ver", 0)
    with st.expander("📞 Mobile No. bharein — 1st aur uske neeche 2nd"):
        def _label(i):
            r = full.loc[i]
            return " · ".join(x for x in (_upd_n(r.get(c, "")) for c in ("Student Name", "Father Name", "Admission Application Number", "Roll No.")) if x)
        i = st.selectbox("🔎 Student chunein", list(full.index), index=None, format_func=_label,
                         placeholder="Naam / Application No. likhkar khojein", key="p1_mob_sel")
        if i is None:
            return
        m1, m2 = _upd_n(full.at[i, "Mobile Number"]), _upd_n(full.at[i, "Mobile Number 2"])
        parts = [x.strip() for x in re.split(r"[,/;|]", m1) if x.strip()]
        d1, d2 = (parts[0], ", ".join(parts[1:])) if len(parts) > 1 and not m2 else (m1, m2)   # "a, b" ek saath likha ho to alag
        n1 = _upd_n(st.text_input("📞 Mobile No. 1", value=d1, key=f"p1_mob_1_{ver}_{i}"))
        n2 = _upd_n(st.text_input("📞 Mobile No. 2", value=d2, key=f"p1_mob_2_{ver}_{i}"))
        if st.button("💾 Mobile No. Save karein", type="primary", use_container_width=True,
                     disabled=(n1, n2) == (m1, m2), key=f"p1_mob_save_{ver}_{i}"):
            try:
                _upd_make_backup(DB_FILE, MASTER_BACKUP_DIR, "Master DB Backup - ")
                cur = load_live_data().reset_index(drop=True)
                cur.at[i, "Mobile Number"], cur.at[i, "Mobile Number 2"] = n1, n2
                save_live_data(cur)
                ss["p1_mob_ver"] = ver + 1
                ss["p1_ed_m_ver"] = ss.get("p1_ed_m_ver", 0) + 1      # neeche wali table bhi taaza ho
                ss["p1_flash"] = (f"{_upd_n(full.at[i, 'Student Name'])} ke Mobile No. save ho gaye.", "✅")
                st.rerun()
            except Exception as e:
                st.error(f"Save fail hua: {e}")

def _p1_render_master_edit():
    ss = st.session_state
    _p1_render_mobile_edit()
    full = with_current_year(load_live_data().reset_index(drop=True))
    ver = ss.get("p1_ed_m_ver", 0)
    st.markdown(
        "<div class='upd-banner'><div class='h'>🗄️ Master Database List — dekhein aur sudharein</div>"
        "<div class='d'>List yahin khuli hai. Jo cell khali hai (jaise <b>Roll No.</b>) use bharein, jo galat likha hai use theek karein, "
        "phir <b>Save</b> dabayein. Save se pehle <b>backup apne aap</b> ban jata hai.</div></div>", unsafe_allow_html=True)
    st.markdown(_upd_tiles([("Total students", len(full), _UPD_GOLD, "Master DB me"),
                            ("Roll No. khali", int((full["Roll No."].map(_upd_n) == "").sum()), _UPD_ROSE, "bharna baaki"),
                            ("Unique ID khali", int((full["Unique ID"].map(_upd_n) == "").sum()), _UPD_BLUE, "bharna baaki")]), unsafe_allow_html=True)

    f2, f3 = st.columns([2, 1])
    empty_col = f2.selectbox("🕳️ Sirf wahi dikhayein jinka ye khali hai", ["— sab —"] + [c for c in DEFAULT_COLUMNS if c != "Admission Application Number"],
                             key="p1_ed_m_empty")
    limit = f3.selectbox("Rows dikhayein", [100, 300, 1000], index=1, key="p1_ed_m_lim")
    show_cols = st.multiselect("Dikhane wale columns", DEFAULT_COLUMNS, default=[c for c in _UPD_M_SHOW_DEFAULT if c in DEFAULT_COLUMNS], key="p1_ed_m_cols")
    if empty_col != "— sab —" and empty_col not in show_cols:
        show_cols = show_cols + [empty_col]
    if "Admission Application Number" not in show_cols:
        show_cols = ["Admission Application Number"] + show_cols

    view = full
    if empty_col != "— sab —":
        view = view[view[empty_col].map(_upd_n) == ""]
    view, act = _upd_colsearch(view, show_cols, "p1_ed_m_cs")
    total_hit = len(view)
    view = view.head(int(limit))
    st.markdown(f"**📈 कुल रिकॉर्ड्स:** `{total_hit}`" + (f"  ·  पहले `{len(view)}` दिखाए (और देखने के लिए सर्च/फ़िल्टर बदलें)" if total_hit > len(view) else ""))
    if view.empty:
        st.info("Is filter me koi student nahi.")
        return
    base = view[show_cols].astype(str).copy()           # index = asli row position
    cfg = {}
    if "Status" in base.columns:
        base["Status"] = base["Status"].map(_upd_status_norm)     # sirf Regular / EX-STUDENT / Dropout
        cfg["Status"] = st.column_config.SelectboxColumn("Status", options=_UPD_STATUS_OPTS, required=False)
    sig = abs(hash((empty_col, int(limit), tuple(show_cols), act)))
    disp = base.copy()
    disp.insert(0, "S.No.", range(1, len(disp) + 1))    # serial 1 se shuru (P15 jaisa)
    edited = st.data_editor(disp, use_container_width=True, hide_index=True, num_rows="fixed", column_config=cfg,
                            disabled=["S.No.", "Admission Application Number", "Current Year"], key=f"p1_ed_m_tbl_{ver}_{sig}")
    edited = edited.drop(columns=["S.No."], errors="ignore")
    ch = _upd_changes(base, edited, [c for c in show_cols if c != "Admission Application Number"])
    if not ch:
        st.caption("✏️ Table me kisi cell par double-click karke badlein.")
        return
    st.markdown(_upd_tiles([("Badle hue cells", len(ch), _UPD_GOLD, f"{len({c[0] for c in ch})} students")]), unsafe_allow_html=True)
    with st.expander("Purani → Nayi value dekhein", expanded=True):
        _upd_table(pd.DataFrame([{"Application No.": _upd_n(full.at[i, "Admission Application Number"]), "Student": _upd_n(full.at[i, "Student Name"]),
                                    "Column": c, "Purani value": o, "Nayi value": n} for i, c, o, n in ch[:300]]))
    ok = confirm_select("Save ki pushti (Confirmation) chunein:", key=f"p1_ed_m_ok_{ver}_{sig}")
    if st.button("💾 Backup lekar Save karein", type="primary", use_container_width=True, disabled=not ok, key=f"p1_ed_m_save_{ver}_{sig}"):
        try:
            bp = _upd_make_backup(DB_FILE, MASTER_BACKUP_DIR, "Master DB Backup - ")
            cur = load_live_data().reset_index(drop=True)
            for i, c, o, n in ch:
                cur.at[i, c] = n
            save_live_data(cur)
            ss["p1_ed_m_ver"] = ver + 1
            ss["p1_flash"] = (f"{len(ch)} cells Master DB me save ho gaye." + (f" Backup: {os.path.basename(bp)}" if bp else ""), "✅")
            st.rerun()
        except Exception as e:
            st.error(f"Save fail hua: {e}")

# ---------- LIST DEKHEIN / SUDHARIN (edit) — CCE Marks ----------
def _upd_cce_total(vals, topn=2):
    v = [_cce_mark_fmt(x) for x in vals]
    if any(x == "" for x in v):
        return ""
    ab = sum(1 for x in v if x == "AB")
    if ab >= 2:
        return f"{ab} AB"
    nums = []
    for x in v:
        if x != "AB":
            try:
                nums.append(float(x))
            except ValueError:
                pass
    t = round(sum(sorted(nums, reverse=True)[:topn]), 2)
    return str(int(t)) if t == int(t) else str(t)

def _p1_render_cce_edit():
    ss = st.session_state
    full = cce_marks_load().reset_index(drop=True)
    ver = ss.get("p1_ed_c_ver", 0)
    st.markdown(
        "<div class='upd-banner'><div class='h'>📝 CCE Marks List — dekhein aur sudharein</div>"
        "<div class='d'>Saved CCE marks ki list yahin khuli hai. <b>Roll No.</b>, naam ya <b>CCE-I/II/III</b> bharein ya galat ho to theek karein. "
        "Marks badlne par <b>Total</b> apne aap ban jata hai. Save se pehle <b>backup apne aap</b> ban jata hai.</div></div>", unsafe_allow_html=True)
    if full.empty:
        st.info("Abhi koi CCE marks saved nahi hain.")
        return
    st.markdown(_upd_tiles([("Marks entries", len(full), _UPD_GOLD, "saved"),
                            ("Roll No. khali", int((full["Roll No."].map(_upd_n) == "").sum()), _UPD_ROSE, "bharna baaki"),
                            ("Students", full["Application Number"].nunique(), _UPD_BLUE, "marks wale")]), unsafe_allow_html=True)
    f1, f2, f3, f4 = st.columns(4)
    sess = f1.selectbox("🗓️ Session", ["— sab —"] + sorted({_upd_n(x) for x in full["Session"]}, reverse=True), key="p1_ed_c_sess")
    sem = f2.selectbox("📚 Semester / Year", ["— sab —"] + sorted({_upd_n(x) for x in full["Semester/Year"]}, key=_cce_nat_key), key="p1_ed_c_sem")
    pap = f3.selectbox("📄 Paper", ["— sab —"] + sorted({_upd_n(x) for x in full["Paper/Subject"]}, key=_cce_nat_key), key="p1_ed_c_pap")
    emp = f4.selectbox("🕳️ Sirf khali wale", ["— sab —", "Roll No.", "Student Name", "CCE-I", "CCE-II", "CCE-III", "CCE Total"], key="p1_ed_c_emp")
    view = full
    if sess != "— sab —":
        view = view[view["Session"].map(_upd_n) == sess]
    if sem != "— sab —":
        view = view[view["Semester/Year"].map(_upd_n) == sem]
    if pap != "— sab —":
        view = view[view["Paper/Subject"].map(_upd_n) == pap]
    if emp != "— sab —":
        view = view[view[emp].map(_upd_n) == ""]
    cols = ["Application Number", "Student Name", "Roll No.", "Semester/Year", "Paper/Subject", "CCE-I", "CCE-II", "CCE-III", "CCE Total", "Session"]
    view, act = _upd_colsearch(view, cols, "p1_ed_c_cs")
    total_hit = len(view)
    view = view
    st.markdown(f"**📈 कुल रिकॉर्ड्स:** `{total_hit}`" + ("  ·  पहले `500` दिखाए" if total_hit > 500 else ""))
    if view.empty:
        st.info("Is filter me koi entry nahi.")
        return
    edit_cols = ["Student Name", "Roll No.", "CCE-I", "CCE-II", "CCE-III", "CCE Total"]
    base = view[cols].astype(str).copy()                # index = asli row position
    sig = abs(hash((sess, sem, pap, emp, act)))
    disp = base.copy()
    disp.insert(0, "S.No.", range(1, len(disp) + 1))    # serial 1 se shuru (P15 jaisa)
    edited = st.data_editor(disp, use_container_width=True, hide_index=True, num_rows="fixed",
                            disabled=["S.No."] + [c for c in cols if c not in edit_cols], key=f"p1_ed_c_tbl_{ver}_{sig}")
    edited = edited.drop(columns=["S.No."], errors="ignore")
    ch = _upd_changes(base, edited, edit_cols)
    if not ch:
        st.caption("✏️ Table me kisi cell par double-click karke badlein.")
        return
    # marks validate + total
    rows_new, errs = {}, []
    for i in sorted({c[0] for c in ch}):
        r = {c: _upd_n(edited.at[i, c]) for c in edit_cols}
        marks = [_cce_mark_fmt(r[c]) for c in ("CCE-I", "CCE-II", "CCE-III")]
        for c, v in zip(("CCE-I", "CCE-II", "CCE-III"), marks):
            if v not in ("", "AB"):
                try:
                    float(v)
                except ValueError:
                    errs.append(f"{_upd_n(full.at[i, 'Application Number'])} · {c}: '{r[c]}' sahi marks nahi (number ya AB likhein)")
        r["CCE-I"], r["CCE-II"], r["CCE-III"] = marks
        if any(c[0] == i and c[1] in ("CCE-I", "CCE-II", "CCE-III") for c in ch) and not any(c[0] == i and c[1] == "CCE Total" for c in ch):
            r["CCE Total"] = _upd_cce_total(marks)
        rows_new[i] = r
    st.markdown(_upd_tiles([("Badli hui entries", len(rows_new), _UPD_GOLD, f"{len(ch)} cells")]), unsafe_allow_html=True)
    _upd_table(pd.DataFrame([{"Application No.": _upd_n(full.at[i, "Application Number"]), "Paper": _upd_n(full.at[i, "Paper/Subject"]),
                                "Column": c, "Purani value": o, "Nayi value": n} for i, c, o, n in ch[:300]]))
    if errs:
        for e in errs[:10]:
            st.error(e)
        return
    ok = confirm_select("Save ki pushti (Confirmation) chunein:", key=f"p1_ed_c_ok_{ver}_{sig}")
    if st.button("💾 Backup lekar Save karein", type="primary", use_container_width=True, disabled=not ok, key=f"p1_ed_c_save_{ver}_{sig}"):
        try:
            bp = _upd_make_backup(CCE_MARKS_FILE, CCE_PREBACKUP_DIR, "CCE Marks DB - ")
            cur = cce_marks_load().reset_index(drop=True)
            stamp = pd.Timestamp.now().strftime("%Y-%m-%d %H:%M")
            touched, drop = set(), []
            ro_upd = []
            for i, r in rows_new.items():
                for c in edit_cols:
                    cur.at[i, c] = r[c]
                cur.at[i, "Updated At"] = stamp
                touched.add(_upd_n(cur.at[i, "Session"]))
                if r["CCE-I"] == r["CCE-II"] == r["CCE-III"] == "":
                    drop.append(i)
                ro_upd.append((_upd_n(cur.at[i, "Session"]), _upd_n(cur.at[i, "Application Number"]), r["Roll No."], r["Student Name"]))
            if drop:
                cur = cur.drop(index=drop)
            tmp = CCE_MARKS_FILE + ".tmp"
            cur.fillna("").astype(str).to_csv(tmp, index=False)
            os.replace(tmp, CCE_MARKS_FILE)
            # roster (foil ki list) me bhi Roll No./Naam theek karo, taaki backup Excel me wahi dikhe
            try:
                ro = _cce_roster_load()
                for s_, a_, roll_, nm_ in ro_upd:
                    mk = (ro["Session"].map(_upd_n) == s_) & (ro["Application Number"].map(_upd_n) == a_)
                    if roll_:
                        ro.loc[mk, "Roll No."] = roll_
                    if nm_:
                        ro.loc[mk, "Student Name"] = nm_
                t2 = CCE_ROSTER_FILE + ".tmp"
                ro.astype(str).to_csv(t2, index=False)
                os.replace(t2, CCE_ROSTER_FILE)
            except Exception:
                pass
            try:
                for s_ in touched:
                    cce_backup_write(s_, cur.fillna("").astype(str))
            except Exception:
                pass
            ss["p1_ed_c_ver"] = ver + 1
            ss["p1_flash"] = (f"{len(rows_new)} CCE entries save ho gayi." + (f" Backup: {os.path.basename(bp)}" if bp else ""), "✅")
            st.rerun()
        except Exception as e:
            st.error(f"Save fail hua: {e}")

# ---------- 🪪 AADHAR CARD ENTRY — yahin se bharo, Master DB me save, P1 me turant dikhe ----------
def _aadhar_digits(v):
    return re.sub(r"\D", "", _upd_n(v))

def _aadhar_fmt(v):
    """12 digit ko 'XXXX XXXX XXXX' form me (Excel me number na ban jaye). Galat length ho to jaisa likha waisa."""
    d = _aadhar_digits(v)
    return " ".join(d[k:k + 4] for k in range(0, len(d), 4)) if 12 <= len(d) <= 14 else _upd_n(v)

def _p1_render_aadhar_table():
    ss = st.session_state
    COL = "Aadhar Card No."
    full = load_live_data().reset_index(drop=True)
    ver = ss.get("p1_aad_ver", 0)
    done = int((full[COL].map(_aadhar_digits) != "").sum()) if COL in full.columns else 0
    st.markdown(
        "<div class='upd-banner'><div class='h'>🪪 Aadhar Card No. — Entry</div>"
        "<div class='d'>Student khojein, <b>Aadhar Card No.</b> (12 se 14 digit) likhein aur <b>Save</b> dabayein. Number seedha <b>Master Database</b> me jata hai "
        "aur <b>P1 Master List</b> me turant dikhta hai. Save se pehle <b>backup apne aap</b> ban jata hai.</div></div>", unsafe_allow_html=True)
    st.markdown(_upd_tiles([("Total students", len(full), _UPD_GOLD, "Master DB me"),
                            ("Aadhar bhara", done, _UPD_GREEN, "entry ho chuki"),
                            ("Aadhar baaki", len(full) - done, _UPD_ROSE, "bharna baaki")]), unsafe_allow_html=True)
    if full.empty:
        st.info("Master Database abhi khali hai.")
        return

    c1, c2, c3 = st.columns([4, 2, 1])
    q = c1.text_input("🔎 Student khojein", key="p1_aad_q", placeholder="Naam, Application No., Roll No., Enrollment No., Mobile ... kuch bhi likhein")
    only_empty = c2.checkbox("Sirf Aadhar khali wale", value=True, key="p1_aad_empty")
    limit = c3.selectbox("Rows", [50, 100, 300], key="p1_aad_lim")

    show = ["Admission Application Number", "Student Name", "Father Name", "Roll No.", "Subject", "Admission Year"]
    show = [c for c in show if c in full.columns]
    view = full
    if only_empty:
        view = view[view[COL].map(_aadhar_digits) == ""]
    words = [w for w in q.casefold().split() if w]
    if words and not view.empty:
        hay = view[show[0]].astype(str)
        for c in show[1:] + [c for c in ("Enrollment No.", "Mobile Number", "Unique ID") if c in view.columns]:
            hay = hay + " " + view[c].astype(str)
        hay = hay.str.casefold()
        mask = pd.Series(True, index=view.index)
        for w in words:
            mask &= hay.str.contains(w, regex=False, na=False)
        view = view[mask]
    total_hit = len(view)
    view = view.head(int(limit))
    st.markdown(f"**📈 कुल रिकॉर्ड्स:** `{total_hit}`" + (f"  ·  पहले `{len(view)}` दिखाए (khojkar chhota karein)" if total_hit > len(view) else ""))
    if view.empty:
        st.info("Is filter me koi student nahi." if (words or not only_empty) else "🎉 Sabhi students ka Aadhar bhara ja chuka hai.")
        return

    base = view[show + [COL]].astype(str).copy()        # index = asli row position
    base[COL] = base[COL].map(_upd_n)
    sig = abs(hash((q, only_empty, int(limit))))
    disp = base.copy()
    disp.insert(0, "S.No.", range(1, len(disp) + 1))
    edited = st.data_editor(disp, use_container_width=True, hide_index=True, num_rows="fixed",
                            column_config={COL: st.column_config.TextColumn(COL, help="12 se 14 digit — spaces chalenge, jaise 1234 5678 9012", max_chars=20)},
                            disabled=["S.No."] + show, key=f"p1_aad_tbl_{ver}_{sig}")
    edited = edited.drop(columns=["S.No."], errors="ignore")
    ch = _upd_changes(base, edited, [COL])
    if not ch:
        st.caption("✏️ **Aadhar Card No.** wale cell par double-click karke number likhein.")
        return

    # --- jaanch: 12 digit + duplicate ---
    errs, new_vals = [], {}
    all_digits = full[COL].map(_aadhar_digits)
    chg_idx = {i for i, _, _, _ in ch}
    enr = _aad_enr_keys(full)
    for i, _, o, n in ch:
        who = f"{_upd_n(full.at[i, 'Admission Application Number'])} · {_upd_n(full.at[i, 'Student Name'])}"
        d = _aadhar_digits(n)
        if d == "":
            new_vals[i] = ""                              # number hata diya
            continue
        if not (12 <= len(d) <= 14):
            errs.append(f"{who}: Aadhar {len(d)} digit ka hai — kam se kam 12, zyada se zyada 14 digit chahiye.")
            continue
        other = ~((enr == enr[i]) & (enr != ""))          # same Enrollment = wahi student
        clash = all_digits[(all_digits == d) & (~all_digits.index.isin(chg_idx)) & other]
        if len(clash):
            j = clash.index[0]
            errs.append(f"{who}: ye Aadhar pehle se {_upd_n(full.at[j, 'Student Name'])} ({_upd_n(full.at[j, 'Admission Application Number'])}) ke naam par hai.")
            continue
        new_vals[i] = _aadhar_fmt(d)
    seen = {}
    for i, v in new_vals.items():                          # isi save me do students par same number
        if v:
            if v in seen and not (enr[i] and enr[i] == enr[seen[v]]):
                errs.append(f"{_upd_n(full.at[i, 'Student Name'])} aur {_upd_n(full.at[seen[v], 'Student Name'])} — dono par ek hi Aadhar ({v}).")
            seen[v] = i
    by_enr = {}
    for i, v in new_vals.items():                          # ek Enrollment par do alag number nahi
        if enr[i] and by_enr.setdefault(enr[i], v) != v:
            errs.append(f"Enrollment No. {enr[i]}: is student ki rows me alag-alag Aadhar likhe hain — ek hi number likhein.")

    st.markdown(_upd_tiles([("Naye / badle Aadhar", len(ch), _UPD_GOLD, "save hone baaki")]), unsafe_allow_html=True)
    _upd_table(pd.DataFrame([{"Application No.": _upd_n(full.at[i, "Admission Application Number"]), "Student": _upd_n(full.at[i, "Student Name"]),
                                "Purana": o, "Naya": new_vals.get(i, n)} for i, _, o, n in ch[:300]]), height=240)
    if errs:
        for e in errs[:10]:
            st.error(e)
        return
    ok = confirm_select("Save ki pushti (Confirmation) chunein:", key=f"p1_aad_ok_{ver}_{sig}")
    if st.button("💾 Backup lekar Master DB me Save karein", type="primary", use_container_width=True, disabled=not ok, key=f"p1_aad_save_{ver}_{sig}"):
        try:
            bp = _upd_make_backup(DB_FILE, MASTER_BACKUP_DIR, "Master DB Backup - ")
            cur = load_live_data().reset_index(drop=True)
            for i, v in new_vals.items():
                cur.at[i, COL] = v
            save_live_data(cur)
            ss["p1_aad_ver"] = ver + 1
            ss["p1_flash"] = (f"{len(new_vals)} Aadhar no. Master DB me save ho gaye (P1 me dikhenge)." + (f" Backup: {os.path.basename(bp)}" if bp else ""), "✅")
            st.rerun()
        except Exception as e:
            st.error(f"Save fail hua: {e}")

# ---------- 🔎 AADHAR: SEARCH KARKE BHARO (photo + poori jaankari wale cards) ----------
_P1_AAD_CSS = """
<style>
.aad-card{display:flex;gap:18px;align-items:flex-start;border-radius:18px;padding:16px 18px;margin:12px 0 6px 0;color:#F4E7C8;
  background:linear-gradient(135deg,#4F111C 0%,#6E1F2F 100%);border:1px solid rgba(233,201,137,.35);box-shadow:0 6px 18px rgba(79,17,28,.25);}
.aad-ph{flex:0 0 auto;width:128px;height:auto;min-height:64px;line-height:0;border-radius:14px;border:2px solid #C9A24B;background:#fff;overflow:hidden;}
.aad-ph details{width:100%;height:auto;margin:0;padding:0;border:0;background:transparent;}
.aad-ph summary{list-style:none;display:flex;align-items:center;justify-content:center;width:100%;height:auto;cursor:zoom-in;padding:0;margin:0;background:#fff;}
.aad-ph summary::-webkit-details-marker{display:none;}
.aad-ph summary::marker{content:'';}
.aad-ph img{width:100%;height:auto;display:block;}
.aad-ph details[open] summary{position:fixed;top:0;left:0;right:0;bottom:0;width:100vw;height:100vh;z-index:999999;
  background:rgba(20,5,8,.88);cursor:zoom-out;}
.aad-ph details[open] summary img{width:min(92vw,460px);height:auto;max-height:86vh;object-fit:contain;background:#fff;
  border-radius:16px;border:3px solid #C9A24B;box-shadow:0 10px 40px rgba(0,0,0,.6);}
.aad-ph details[open] summary::after{content:'dobara touch karein — band';position:absolute;bottom:18px;left:0;right:0;text-align:center;color:#E9C989;font-size:13px;line-height:1.4;}
.aad-ph a.aad-dl{line-height:1.4;position:fixed;bottom:48px;left:50%;transform:translateX(-50%);z-index:1000000;background:#C9A24B;color:#3B0A14 !important;
  font-weight:700;font-size:15px;text-decoration:none;padding:9px 24px;border-radius:30px;white-space:nowrap;}
.aad-bd{flex:1 1 auto;min-width:0;}
.aad-bd .nm{font-family:'Newsreader',serif;font-size:24px;font-weight:700;color:#fff;line-height:1.15;}
.aad-badge{display:inline-block;font-family:inherit;font-size:11px;font-weight:700;border-radius:20px;padding:2px 10px;margin-left:8px;vertical-align:middle;}
.aad-badge.y{background:#2F6B3E;color:#DFF5E3;} .aad-badge.n{background:#8A3A2B;color:#FFE3DC;}
.aad-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:7px 14px;margin:10px 0 4px 0;}
.aad-grid div{font-size:11px;opacity:.95;line-height:1.25;}
.aad-grid span{display:block;font-size:10px;letter-spacing:.06em;text-transform:uppercase;opacity:.6;}
.aad-grid b{font-size:13.5px;color:#fff;font-weight:600;}
.aad-no{margin-top:10px;border-radius:12px;padding:8px 14px;background:rgba(0,0,0,.24);border:1px dashed rgba(233,201,137,.55);}
.aad-no .l{font-size:10px;letter-spacing:.08em;text-transform:uppercase;opacity:.7;}
.aad-no .v{font-family:'Courier New',monospace;font-size:26px;font-weight:700;letter-spacing:4px;color:#E9C989;line-height:1.25;}
.aad-no .v.empty{font-size:14px;letter-spacing:0;color:#E0785F;font-family:inherit;font-weight:600;}
.aad-live{font-size:12.5px;margin:-6px 0 4px 2px;font-weight:600;}
.aad-live.ok{color:#3E9B54;} .aad-live.bad{color:#D9573F;} .aad-live.mid{color:#B5832E;}
.aad-meter{display:flex;align-items:center;gap:10px;margin:-4px 0 4px 2px;font-size:12px;font-weight:600;}
.aad-meter .tr{position:relative;flex:1 1 auto;max-width:260px;height:8px;border-radius:8px;background:rgba(120,80,90,.22);overflow:visible;}
.aad-meter .tr i{display:block;height:100%;border-radius:8px;background:var(--mc,#B5832E);}
.aad-meter .tr u{position:absolute;top:-3px;width:2px;height:14px;background:rgba(79,17,28,.55);}
.aad-meter .tx{color:var(--mc,#B5832E);white-space:nowrap;}
.aad-card{border-top:4px solid #C9A24B;}
.aad-hint{font-size:12.5px;color:#7A5560;margin:2px 0 4px 2px;}
@media(max-width:700px){.aad-card{flex-direction:column;}}
</style>
"""

def _photo_dl_name(name, uri):
    """Download hone wali photo ka file naam (student ke naam se)."""
    base = re.sub(r"[^\w\u0900-\u097F]+", "_", str(name)).strip("_") or "Student"
    ext = "png" if uri.startswith("data:image/png") else ("webp" if uri.startswith("data:image/webp") else "jpg")
    return f"{base}_photo.{ext}"

def photo_download_picker(df, key):
    """Streamlit grid ke liye: student chunein -> badi photo + download."""
    with st.expander("🔍 Photo badi dekhein / Download karein"):
        names = df["Student Name"].astype(str).tolist() if "Student Name" in df.columns else [""] * len(df)
        i = st.selectbox("Student chunein", range(len(df)), index=None, key=key, placeholder="Naam likh kar khojein",
                         format_func=lambda n: f"{n + 1}. {names[n]}")
        if i is None or i >= len(df):
            return
        f = student_photo_file(df.iloc[i])
        if not f:
            st.info("Is student ki photo nahi hai.")
            return
        with open(f, "rb") as fh:
            data = fh.read()
        st.image(data, width=300)
        ext = os.path.splitext(f)[1].lower() or ".jpg"
        uri = "data:image/png" if ext == ".png" else ("data:image/webp" if ext == ".webp" else "data:image/jpeg")
        st.download_button("⬇️ Download", data=data, file_name=_photo_dl_name(names[i], uri), mime=uri[5:], key=f"{key}_dl")

def _aad_card_html(r, e, photo_uri, aad_fmt):
    nm = e(_upd_n(r.get("Student Name", ""))) or "—"
    badge = "<span class='aad-badge y'>✅ Aadhar bhara</span>" if aad_fmt else "<span class='aad-badge n'>⏳ Aadhar baaki</span>"
    fields = [("Father Name", "Father"), ("Mother Name", "Mother"), ("Date of Birth", "Date of Birth"),
              ("Admission Application Number", "Application No."), ("Roll No.", "Roll No."), ("Enrollment No.", "Enrollment No."),
              ("Subject", "Subject"), ("Admission Year", "Admission Year"), ("Current Year", "Current Year"),
              ("Gender", "Gender"), ("Category", "Category"), ("Mobile Number", "Mobile")]
    def _val(c):
        v = e(_upd_n(r.get(c, "")))
        if c == "Mobile Number" and _upd_n(r.get("Mobile Number 2", "")):
            v += "<br>" + e(_upd_n(r.get("Mobile Number 2", "")))      # 2nd number neeche
        return v
    g = "".join(f"<div><span>{e(lab)}</span><b>{_val(c)}</b></div>" for c, lab in fields
                if _upd_n(r.get(c, "")) or (c == "Mobile Number" and _upd_n(r.get("Mobile Number 2", ""))))
    no_h = f"<div class='v'>{e(aad_fmt)}</div>" if aad_fmt else "<div class='v empty'>Abhi bhara nahi hai — neeche likhkar Save karein</div>"
    img = (f"<details><summary><img src='{photo_uri}'></summary>"
           f"<a class='aad-dl' href='{photo_uri}' download='{_photo_dl_name(r.get('Student Name', ''), photo_uri)}'>⬇️ Download</a></details>") if photo_uri else ""
    return (f"<div class='aad-card'><div class='aad-ph'>{img}</div><div class='aad-bd'>"
            f"<div class='nm'>{nm}{badge}</div><div class='aad-grid'>{g}</div>"
            f"<div class='aad-no'><div class='l'>🪪 Aadhar Card No.</div>{no_h}</div></div></div>")

def _p1_render_aadhar_search():
    ss = st.session_state
    e = _html_escape_lib.escape
    COL = "Aadhar Card No."
    st.markdown(_P1_AAD_CSS, unsafe_allow_html=True)
    full = load_live_data().reset_index(drop=True)
    if COL not in full.columns:
        full[COL] = ""
    ver = ss.get("p1_aad_ver", 0)
    digs = full[COL].map(_aadhar_digits)
    done = int((digs != "").sum())
    st.markdown(
        "<div class='upd-banner'><div class='h'>🪪 Aadhar Card No. — Khojein aur bharein</div>"
        "<div class='d'>Kisi bhi column ki jaankari likhein (naam, Father/Mother ka naam, Application No., Roll No., Mobile, Aadhar ...). "
        "Student ki <b>photo aur poori jaankari</b> card me aayegi — wahin <b>Aadhar No.</b> likhkar <b>Save</b> karein, seedha <b>Master Database</b> me add ho jayega "
        "(save se pehle backup apne aap).</div></div>", unsafe_allow_html=True)
    st.markdown(_upd_tiles([("Total students", len(full), _UPD_GOLD, "Master DB me"),
                            ("Aadhar bhara", done, _UPD_GREEN, "entry ho chuki"),
                            ("Aadhar baaki", len(full) - done, _UPD_ROSE, "bharna baaki")]), unsafe_allow_html=True)
    if full.empty:
        st.info("Master Database abhi khali hai.")
        return

    search_cols = [c for c in full.columns if c != PHOTO_COL]
    c1, c2, c3 = st.columns([4, 2, 1])
    q = c1.text_input("🔎 Khojein", key="p1_aadS_q", placeholder="Kuch bhi likhein — naam, pita/mata ka naam, Application No., Mobile, Aadhar ...").strip()
    where = c2.selectbox("Kis column me?", ["Sabhi columns"] + search_cols, key="p1_aadS_col")
    lim = c3.selectbox("Ek page me", [5, 10, 20], index=1, key="p1_aadS_lim")
    only_empty = st.checkbox("Sirf jinka Aadhar baaki hai", value=False, key="p1_aadS_empty")

    words = [w for w in q.casefold().split() if w]
    res = full[digs == ""] if only_empty else full
    if words:
        cols = search_cols if where == "Sabhi columns" else [where]
        hay = res[cols].astype(str).agg(" ".join, axis=1).str.casefold()
        hay_d = hay.str.replace(" ", "", regex=False)
        mask = pd.Series(True, index=res.index)
        for w in words:
            m = hay.str.contains(w, regex=False, na=False)
            if w.isdigit():
                m = m | hay_d.str.contains(w, regex=False, na=False)
            mask &= m
        res = res[mask]
        st.caption(f"🔍 {len(res)} student mile" + (f" — pehle {int(lim)} dikhaye, khoj chhoti karein." if len(res) > int(lim) else ""))
    else:
        st.caption(f"Khoj khali hai — pehle {int(lim)} students dikha rahe hain ({len(res)} total). Upar likhkar khojein.")
    if res.empty:
        st.info("Koi student nahi mila." if words else "🎉 Sabhi students ka Aadhar bhara ja chuka hai.")
        return
    per = int(lim)
    n_pages = max(1, -(-len(res) // per))
    _sig = (q, where, only_empty, per)
    if ss.get("p1_aadS_sig") != _sig:                      # khoj / filter badla to page 1 se shuru
        ss["p1_aadS_sig"] = _sig
        ss["p1_aadS_page"] = 1
    page = min(max(int(ss.get("p1_aadS_page", 1)), 1), n_pages)
    ss["p1_aadS_page"] = page
    st.markdown(f"<div class='aad-hint'>📄 Page <b>{page}</b> / {n_pages} &nbsp;·&nbsp; students {(page - 1) * per + 1}–{min(page * per, len(res))} (kul {len(res)})</div>",
                unsafe_allow_html=True)
    res = res.iloc[(page - 1) * per: page * per]

    enr = _aad_enr_keys(full)
    for i in res.index:
        row = full.loc[i]
        cur_fmt = _aadhar_fmt(row[COL]) if digs[i] else ""
        try:
            uri = student_photo_or_logo_uri(row, 480)
        except Exception:
            uri = ""
        st.markdown(_aad_card_html(row, e, uri, cur_fmt), unsafe_allow_html=True)
        k1, k2 = st.columns([3, 1.3], vertical_alignment="bottom")
        new_in = k1.text_input("✏️ Aadhar Card No. (12 se 14 digit)" if not cur_fmt else "✏️ Aadhar badalna ho to naya number likhein",
                               value=cur_fmt, key=f"p1_aadS_in_{ver}_{i}", max_chars=20, placeholder="1234 5678 9012")
        d = _aadhar_digits(new_in)
        err = None
        if re.search(r"[^\d\s-]", new_in):
            err = "Sirf number (0-9) likhein — akshar ya chinh nahi chalenge."
        elif d and len(d) < 12:
            err = f"Abhi {len(d)} digit hain — kam se kam 12 chahiye."
        elif len(d) > 14:
            err = f"{len(d)} digit ho gaye — zyada se zyada 14 digit."
        elif d:
            clash = digs[(digs == d) & (digs.index != i) & ~((enr == enr[i]) & (enr != ""))]
            if len(clash):
                j = clash.index[0]
                err = f"Ye Aadhar pehle se {_upd_n(full.at[j, 'Student Name'])} ({_upd_n(full.at[j, 'Admission Application Number'])}) par hai."
        unchanged = (d == digs[i])
        if d:
            mc = "#D9573F" if (err and len(d) > 14) or (err and len(d) >= 12) else ("#3E9B54" if not err else "#B5832E")
            pct = min(len(d), 14) / 14 * 100
            st.markdown(f"<div class='aad-meter' style='--mc:{mc};'><div class='tr'><i style='width:{pct:.0f}%'></i>"
                        f"<u style='left:{12 / 14 * 100:.1f}%' title='kam se kam 12'></u></div>"
                        f"<div class='tx'>{len(d)} digit · 12 se 14 chahiye</div></div>", unsafe_allow_html=True)
        if err:
            st.markdown(f"<div class='aad-live {'mid' if len(d) < 12 else 'bad'}'>⚠️ {e(err)}</div>", unsafe_allow_html=True)
        elif d and not unchanged:
            st.markdown(f"<div class='aad-live ok'>✔️ {e(_aadhar_fmt(d))} — sahi hai, Save kar sakte hain</div>", unsafe_allow_html=True)
        # 📞 Mobile No. 1 aur uske neeche 2nd
        m1, m2 = _upd_n(row.get("Mobile Number", "")), _upd_n(row.get("Mobile Number 2", ""))
        parts = [x.strip() for x in re.split(r"[,/;|]", m1) if x.strip()]
        d1, d2 = (parts[0], ", ".join(parts[1:])) if len(parts) > 1 and not m2 else (m1, m2)
        n1 = _upd_n(st.text_input("📞 Mobile No. 1", value=d1, key=f"p1_aadS_m1_{ver}_{i}"))
        n2 = _upd_n(st.text_input("📞 Mobile No. 2", value=d2, key=f"p1_aadS_m2_{ver}_{i}"))
        mob_changed = (n1, n2) != (m1, m2)
        # Aadhar na badla ho to uski purani galti Mobile No. save karne se na roke
        blocked = bool(err) and not (unchanged and mob_changed)
        if k2.button("💾 Save", type="primary", use_container_width=True, disabled=blocked or (unchanged and not mob_changed), key=f"p1_aadS_save_{ver}_{i}"):
            try:
                bp = _upd_make_backup(DB_FILE, MASTER_BACKUP_DIR, "Master DB Backup - ")
                cur = load_live_data().reset_index(drop=True)
                app_no = _upd_n(row.get("Admission Application Number", ""))
                tgt = i
                if "Admission Application Number" in cur.columns and (i >= len(cur) or _upd_n(cur.at[i, "Admission Application Number"]) != app_no):
                    mm = cur.index[cur["Admission Application Number"].map(_upd_n) == app_no]
                    tgt = mm[0] if len(mm) else None
                if tgt is None:
                    st.error("Student Master DB me ab nahi mila — dobara khojein.")
                    return
                if COL not in cur.columns:
                    cur[COL] = ""
                if not unchanged:
                    cur.at[tgt, COL] = _aadhar_fmt(d) if d else ""
                if mob_changed:
                    cur.at[tgt, "Mobile Number"], cur.at[tgt, "Mobile Number 2"] = n1, n2
                save_live_data(cur)
                ss["p1_aad_ver"] = ver + 1
                ss["p1_flash"] = (f"{_upd_n(row.get('Student Name', ''))} ki jaankari save ho gayi (P1 me dikhegi)."
                                  + (f" Backup: {os.path.basename(bp)}" if bp else ""), "✅")
                st.rerun()
            except Exception as ex:
                st.error(f"Save fail hua: {ex}")
        with st.expander("📷 Photo lagayein / badlein", expanded=False):
            _pk = f"p1_aadS_ph_{ss.get('p1_aadS_phv', 0)}_{i}"
            _up = st.file_uploader("Photo chunein (JPG, PNG, WEBP)", type=["jpg", "jpeg", "png", "webp"], key=_pk)
            if _up is not None:
                st.image(_up.getvalue(), width=130, caption="Nayi photo (save par chaukor ho jayegi)")
                if st.button("📷 Ye photo save karein", type="primary", key=f"p1_aadS_phsave_{ss.get('p1_aadS_phv', 0)}_{i}"):
                    try:
                        _pp = p1f_photo_path(row)
                        p1f_photo_save(_up.getvalue(), _pp)
                        student_photo_set_ref(_pp, os.path.basename(_pp))
                        _ENR_PHOTO_CACHE["sig"] = None
                        ss["p1_aadS_phv"] = ss.get("p1_aadS_phv", 0) + 1
                        ss["p1_flash"] = (f"{_upd_n(row.get('Student Name', ''))} ki photo save ho gayi.", "📷")
                        st.rerun()
                    except Exception as ex:
                        st.error(f"Photo save nahi hui: {ex}")
        st.markdown("<hr style='margin:6px 0 0 0;opacity:.15'>", unsafe_allow_html=True)

    if n_pages > 1:
        _aad_pager(page, n_pages)

def _aad_goto(p):
    st.session_state["p1_aadS_page"] = int(p)

def _aad_pager(page, n_pages):
    """Neeche page no. + Pichla / Agla buttons."""
    if n_pages <= 7:
        nums = list(range(1, n_pages + 1))
    else:
        nums = sorted({1, n_pages, page - 1, page, page + 1, page - 2, page + 2} & set(range(1, n_pages + 1)))
    items = ["first", "prev"] + nums + ["next", "last"]
    cols = st.columns([1.3, 1.3] + [0.8] * len(nums) + [1.3, 1.3], vertical_alignment="center")
    kk = 0
    for it, col in zip(items, cols):
        kk += 1
        if it == "first":
            col.button("⏮ Pehla", key=f"p1_aadS_pg_{kk}", disabled=page == 1, on_click=_aad_goto, args=(1,), use_container_width=True)
        elif it == "prev":
            col.button("◀ Pichla", key=f"p1_aadS_pg_{kk}", disabled=page == 1, on_click=_aad_goto, args=(page - 1,), use_container_width=True)
        elif it == "next":
            col.button("Agla ▶", key=f"p1_aadS_pg_{kk}", disabled=page == n_pages, on_click=_aad_goto, args=(page + 1,), use_container_width=True, type="primary")
        elif it == "last":
            col.button("Aakhri ⏭", key=f"p1_aadS_pg_{kk}", disabled=page == n_pages, on_click=_aad_goto, args=(n_pages,), use_container_width=True)
        else:
            col.button(str(it), key=f"p1_aadS_pg_{kk}", type="primary" if it == page else "secondary", disabled=it == page,
                       on_click=_aad_goto, args=(it,), use_container_width=True)
    st.caption(f"Page {page} / {n_pages}")

def _p1_render_aadhar_entry():
    ta, tb = st.tabs(["🔎 Search karke bharein", "📋 Table se bharein (ek saath kai)"])
    with ta:
        _p1_render_aadhar_search()
    with tb:
        _p1_render_aadhar_table()


def _m3_norm(v, col):
    """Match ke liye value ko ek jaisa banata hai (bade/chhote akshar, extra space, .0, date format)."""
    t = " ".join(str(_upd_n(v)).split()).casefold()
    if t.endswith(".0") and t[:-2].isdigit():
        t = t[:-2]
    if "date" in col.lower() and t:
        iso = bool(re.match(r"\d{4}-\d{1,2}-\d{1,2}", t))
        d = pd.to_datetime(t, errors="coerce", dayfirst=not iso)
        if pd.notna(d):
            t = d.strftime("%Y-%m-%d")
    return t

def _m3_raw_grid(f):
    """File ko bina heading maane, line-by-line padhta hai (sabse zyada data wali sheet)."""
    name, raw = f.name.lower(), f.getvalue()
    if name.endswith(".zip"):
        import zipfile
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            names = sorted((n for n in z.namelist() if n.lower().endswith((".xlsx", ".xls", ".csv"))
                            and not os.path.basename(n).startswith(("~$", "."))),
                           key=lambda n: (not n.lower().endswith(".xlsx"), n))
            if not names:
                raise ValueError("ZIP ke andar koi Excel / CSV file nahi mili")
            raw = z.read(names[0])
    head = raw[:4096].lstrip().lower()
    if raw[:4] == b"PK\x03\x04" or raw[:4] == b"\xd0\xcf\x11\xe0":
        engine = "openpyxl" if raw[:2] == b"PK" else "xlrd"
        frames = list(pd.read_excel(io.BytesIO(raw), engine=engine, dtype=str, header=None, sheet_name=None).values())
    elif b"urn:schemas-microsoft-com:office:spreadsheet" in raw[:8192]:
        frames = _parse_spreadsheetml(_decode_text(raw)[0])
    elif head.startswith(b"<") or b"<table" in head:
        frames = []
        for t in pd.read_html(io.StringIO(_decode_text(raw)[0])):
            if not isinstance(t.columns, pd.RangeIndex):
                top = [str(c[-1] if isinstance(c, tuple) else c) for c in t.columns]
                t = pd.concat([pd.DataFrame([top]), t.set_axis(range(t.shape[1]), axis=1)], ignore_index=True)
            frames.append(t)
    else:   # CSV / TSV: upar ki title line me kam comma hon to bhi poori line aaye
        import csv
        text = _decode_text(raw)[0]
        sample = "\n".join(text.splitlines()[:20])
        sep = max(["\t", ",", ";", "|"], key=sample.count)
        frames = [pd.DataFrame(list(csv.reader(io.StringIO(text), delimiter=sep)))]
    grids = [g.fillna("").astype(str).apply(lambda c: c.str.strip()) for g in frames]
    grids = [g for g in grids if (g != "").any().any()]
    if not grids:
        return pd.DataFrame()
    g = max(grids, key=lambda x: int((x != "").sum().sum()))
    g = g.loc[:, (g != "").any(axis=0)]
    return g.loc[(g != "").any(axis=1)]   # index = asli line no. (0 se)

def _m3_guess_header(g):
    """Heading line ka andaza: jis line me Master DB jaise column naam sabse zyada hon."""
    known = {c.casefold() for c in DEFAULT_COLUMNS}
    top = g.head(30)
    hits = [sum(v.casefold() in known for v in row) for row in top.values.tolist()]
    if max(hits) >= 2:
        return hits.index(max(hits))
    counts = (top != "").sum(axis=1).tolist()
    return next(i for i, c in enumerate(counts) if c >= max(1, max(counts) * 0.5))

def _p1_render_match3_update():
    ss = st.session_state
    cur = load_live_data().reset_index(drop=True)
    st.markdown("<div class='upd-banner'><div class='h'>🧩 3-Column Match Update</div>"
                "<div class='d'>Jab chune hue saare match column match honge tabhi data jayega.</div></div>",
                unsafe_allow_html=True)
    if ss.get("m3_wrong_last"):
        st.download_button("⬇️ Pichhle save ki galat rows (Excel)", ss["m3_wrong_last"], "galat_rows.xlsx", key="m3_wrong_last_dl")
    adm = pd.to_numeric(cur["Admission Year"], errors="coerce")
    years = sorted({int(y) for y in adm.dropna()}, reverse=True)
    if not years:
        st.info("Master Database me Admission Year nahi mila.")
        return
    y = st.selectbox("📆 1. Academic Year chunein", years, index=None, placeholder="Pehle saal chunein", key="m3_year")
    if y is None:
        return
    master_years = load_dynamic_lists().get("academic_years", [])
    all_years = sorted(set(years) | {int(v) for v in master_years if str(v).isdigit()}, reverse=True)
    ay = st.selectbox("🎓 2. Admission Year chunein", ["All Year"] + all_years, index=None,
                      placeholder="Admission saal ya All Year chunein", key="m3_adm_year")
    if ay is None:
        return
    pool = cur if ay == "All Year" else cur[adm == ay]
    if pool.empty:
        st.warning("Is Admission Year me koi student nahi mila.")
        return
    subj = pool["Subject"].fillna("").astype(str).str.strip()
    sub = st.selectbox("📚 3. Subject chunein", ["All Subject"] + sorted(set(subj) - {""}), index=None,
                       placeholder="Subject ya All Subject chunein", key="m3_subject")
    if sub is None:
        return
    if sub != "All Subject":
        pool = pool[subj == sub]
    st.caption(f"🔎 {len(pool)} students me khoj hogi.")

    rc = ss.get("m3_reset", 0)
    files = st.file_uploader("📤 4. File chunein (ek ya ek se zyada)", type=["csv", "xlsx", "xls", "zip"],
                             accept_multiple_files=True, key=f"m3_files_{rc}")
    if not files:
        return
    frames, meta = [], []   # meta: har row ka (file naam, line no., us file ke columns)
    heads = []
    for i, f in enumerate(files):
        try:
            g = _m3_raw_grid(f)
        except Exception as e:
            st.error(f"'{f.name}' padhne me samasya: {e}")
            return
        if g.empty:
            st.warning(f"'{f.name}' me koi data nahi mila.")
            continue
        opts = list(range(min(30, len(g))))
        h = st.selectbox(f"📑 '{f.name}' ki heading line chunein", opts, index=_m3_guess_header(g),
                         format_func=lambda j: f"Line {g.index[j] + 1}: " + " | ".join(v for v in g.iloc[j] if v)[:150],
                         key=f"m3_hdr_{rc}_{i}_{f.name}")
        names, seen_names = [], {}
        for k, v in enumerate(g.iloc[h], start=1):
            v = v or f"Khali heading {k}"
            seen_names[v] = seen_names.get(v, 0) + 1
            names.append(v if seen_names[v] == 1 else f"{v} ({seen_names[v]})")
        one = g.iloc[h + 1:].copy()
        one.columns = names
        one = one.replace(r"\s00:00:00$", "", regex=True)
        if one.empty:
            st.warning(f"'{f.name}' me heading ke neeche koi data nahi hai.")
            continue
        frames.append(one)
        heads.append(tuple(names))
        meta += [(f.name, n + 1, set(names)) for n in one.index]
    if not frames:
        return
    up = pd.concat(frames, ignore_index=True).fillna("")
    st.caption(f"📚 {len(frames)} file, kul {len(up)} rows.")
    raw = list(up.columns)
    fk = f"{rc}_{abs(hash((tuple(f.name for f in files), tuple(heads))))}"
    dbcols = [c for c in DEFAULT_COLUMNS if c != "Academic Year"]
    ovk = f"m3_ovr_{fk}"   # haath se kiye sudhaar: {(file row no., column): nayi value}
    ovr = ss.setdefault(ovk, {})
    for (ri, c), v in ovr.items():
        if ri < len(up) and c in up.columns:
            up.at[ri, c] = v

    st.markdown("**🔗 5. Match column chunein**")
    st.caption("Jitne column se pehchaan karni hai utne rakhein. Zyada chahiye to ➕, kam chahiye to ➖ dabayein.")
    mk = f"m3_nm_{fk}"
    ss.setdefault(mk, 3)
    pairs = []
    for i in range(ss[mk]):
        a, b = st.columns(2)
        m = a.selectbox(f"Match {i+1}: Master DB column", dbcols, index=None, placeholder="Chunein", key=f"m3_db{i}_{fk}")
        x = b.selectbox(f"Match {i+1}: apni file ki heading", raw, index=None, placeholder="Chunein", key=f"m3_f{i}_{fk}")
        pairs.append((m, x))
    ma, mb, _sp = st.columns([1, 1, 3])
    if ma.button("➕ Match column jodein", key=f"m3_madd_{fk}"):
        ss[mk] += 1
        st.rerun()
    if ss[mk] > 1 and mb.button("➖ Akhri match hatayein", key=f"m3_mdel_{fk}"):
        ss[mk] -= 1
        st.rerun()
    if any(m is None or x is None for m, x in pairs):
        return
    if len({m for m, _ in pairs}) < len(pairs) or len({x for _, x in pairs}) < len(pairs):
        st.error("Saare match column alag-alag hone chahiye.")
        return

    st.markdown("**🎯 6. Kis column ka data chahiye?**")
    st.caption("Master DB ka column chunein, phir file ka kaunsa column us me jayega. Aur column chahiye to ➕ dabayein.")
    used = {m for m, _ in pairs}
    nk = f"m3_nt_{fk}"
    ss.setdefault(nk, 1)
    src, chosen = {}, []
    for i in range(ss[nk]):
        a, b = st.columns(2)
        t = a.selectbox(f"Data {i+1}: Master DB column (jisme data jayega)",
                        [c for c in dbcols if c not in used and c not in chosen], index=None,
                        placeholder="Chunein", key=f"m3_t{i}_{fk}")
        x = b.selectbox(f"Data {i+1}: file ki heading (jahan se aayega)", raw,
                        index=raw.index(t) if t in raw else None, placeholder="Chunein",
                        key=f"m3_src{i}_{t}_{fk}")
        if t is not None:
            chosen.append(t)
            src[t] = x
    ba, bb, _sp = st.columns([1, 1, 3])
    if ba.button("➕ Ek aur column jodein", key=f"m3_add_{fk}"):
        ss[nk] += 1
        st.rerun()
    if ss[nk] > 1 and bb.button("➖ Akhri hatayein", key=f"m3_del_{fk}"):
        ss[nk] -= 1
        st.rerun()
    if len(src) < ss[nk] or any(v is None for v in src.values()):
        return
    keep = st.checkbox("File me khali ho to purani value na hatayein", value=True, key="m3_keep")

    index = {}
    for pos, r in pool.iterrows():
        k = tuple(_m3_norm(r[m], m) for m, _ in pairs)
        if all(k):
            index.setdefault(k, []).append(pos)
    seen, problems, found = {}, [], []
    status = []   # file ki har row ka (sahi?, karan)
    for (fname, n, have), r in zip(meta, up.to_dict("records")):
        k = tuple(_m3_norm(r[x], m) for m, x in pairs)
        hits = index.get(k, []) if all(k) else []
        where = {"File": fname, "File row": n}
        if len(hits) != 1:
            why = "Match value khali" if not all(k) else "Match nahi mila" if not hits else "Ek se zyada student mile"
            problems.append({**where, "Karan": why})
            status.append((False, why))
            continue
        # jis file me column hi nahi hai, us column ko chheda nahi jayega
        vals = {t: _upd_n(r[c]) for t, c in src.items() if c in have}
        if hits[0] not in seen:
            seen[hits[0]] = {}
            found.append(hits[0])
        old_vals = seen[hits[0]]
        clash = any(t in old_vals and old_vals[t] != v for t, v in vals.items())
        if clash:
            problems.append({**where, "Karan": "Student dobara, alag data"})
            status.append((False, "Student dobara, alag data (save nahi hogi)"))
            continue
        status.append((True, "Match ho gaya"))
        for t, v in vals.items():
            if not old_vals.get(t):
                old_vals[t] = v

    result, changes = cur.copy(), []
    for pos in found:
        for t, v in seen[pos].items():
            old = _upd_n(cur.at[pos, t])
            if (v == "" and keep) or v == old:
                continue
            result.at[pos, t] = v
            changes.append({"Student": _upd_n(cur.at[pos, "Student Name"]), "Column": t, "Purani value": old, "Nayi value": v})

    _fs = set(found)
    db_unmatched = [p for p in pool.index if p not in _fs]
    st.markdown(_upd_tiles([("Match hue", len(found), _UPD_GREEN, "students"),
                            ("Cells badlenge", len(changes), _UPD_GOLD, "total"),
                            ("Chhodi rows", len(problems), _UPD_RED, "file ki rows"),
                            ("DB me bina match", len(db_unmatched), _UPD_RED, f"{len(pool)} me se")]),
                unsafe_allow_html=True)
    if changes:
        _upd_table(pd.DataFrame(changes), height=320)
    # 🟢🔴 Save se pehle poori list: sahi match = hari row, galat = laal row
    st.markdown("**📋 File ki list (save karne se pehle jaanch lein)**")
    info = pd.DataFrame([{"Result": "✅ Sahi" if ok_ else "❌ Galat", "Karan": why, "File": m[0], "Line": m[1]}
                         for (ok_, why), m in zip(status, meta)])
    view = pd.concat([info, up.rename(columns={c: f"{c} (file)" for c in info.columns if c in up.columns})
                      .reset_index(drop=True)], axis=1)
    wrong = view[view["Result"] == "❌ Galat"]
    wrong_xlsx = dataframe_to_excel_bytes(wrong, "Galat Rows") if not wrong.empty else None
    if wrong_xlsx:
        st.download_button(f"⬇️ Galat rows Excel me export karein ({len(wrong)})", wrong_xlsx, "galat_rows.xlsx",
                           key=f"m3_wrong_{fk}")
    show = st.selectbox("Kaun si rows dekhni hain?", ["Sabhi", "Sirf sahi", "Sirf galat"], key=f"m3_show_{fk}")
    if show != "Sabhi":
        view = view[view["Result"] == ("✅ Sahi" if show == "Sirf sahi" else "❌ Galat")]
    pd.set_option("styler.render.max_elements", max(262144, view.size))
    st.dataframe(view.style.apply(
        lambda row: ["background-color: %s; color: #000000" % ("#c6efce" if row["Result"] == "✅ Sahi" else "#ffc7ce")] * len(row),
        axis=1), hide_index=True, use_container_width=True, height=420)
    # ✏️ Galat rows yahin sudharein: value badalte hi row dobara match hoti hai aur 💚 ho jati hai
    bad_idx = [i for i, (ok_, _) in enumerate(status) if not ok_]
    if bad_idx:
        st.markdown("**✏️ Galat rows yahin sudharein**")
        st.caption("Match wali value (naam, father name wagairah) seedha table me badal dein. Sahi match hote hi row hari ho jayegi.")
        ecols = list(dict.fromkeys([x for _, x in pairs] + [c for c in src.values()]))
        ecols = [c for c in ecols if c in up.columns]
        base = up.loc[bad_idx, ecols].copy()
        base.insert(0, "Line", [meta[i][1] for i in bad_idx])
        base.insert(0, "File", [meta[i][0] for i in bad_idx])
        base.insert(0, "Karan", [status[i][1] for i in bad_idx])
        ev = ss.get(f"m3_ev_{fk}", 0)
        edited = st.data_editor(base, key=f"m3_edit_{fk}_{ev}", disabled=["Karan", "File", "Line"],
                                use_container_width=True, height=320)
        def _s(v):
            return "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip()
        moved = False
        for i in edited.index:
            for c in ecols:
                nv = _s(edited.at[i, c])
                if nv != _s(up.at[i, c]):
                    ovr[(int(i), c)] = nv
                    moved = True
        if moved:
            ss[f"m3_ev_{fk}"] = ev + 1
            st.rerun()
    if ovr and st.button("↩️ Haath ke sudhaar hatayein", key=f"m3_ovr_clr_{fk}"):
        ss[ovk] = {}
        ss[f"m3_ev_{fk}"] = ss.get(f"m3_ev_{fk}", 0) + 1
        st.rerun()

    # 🗄️ Master DB ki list: kaun se students ka data file se match hua, kaun sa nahi
    st.markdown("**🗄️ Master DB ki list (kis student ka data match hua)**")
    matched = set(found)
    dcols = list(dict.fromkeys(["Student Name"] + [m for m, _ in pairs] + list(src.keys())))
    dbv = pool[dcols].copy()
    dbv.insert(0, "Result", ["✅ Match hua" if p in matched else "❌ File me nahi mila" for p in pool.index])
    st.caption(f"✅ {len(matched)} students match hue, ❌ {len(db_unmatched)} students ka data file me nahi mila.")
    dshow = st.selectbox("DB ki kaun si rows dekhni hain?", ["Sabhi", "Sirf match hue", "Sirf bina match"], key=f"m3_dshow_{fk}")
    if dshow != "Sabhi":
        dbv = dbv[dbv["Result"] == ("✅ Match hua" if dshow == "Sirf match hue" else "❌ File me nahi mila")]
    dun = pool.loc[db_unmatched, dcols]
    if not dun.empty:
        st.download_button(f"⬇️ DB ke bina match students Excel me ({len(dun)})",
                           dataframe_to_excel_bytes(dun, "DB bina match"), "db_bina_match.xlsx", key=f"m3_dbun_{fk}")
    pd.set_option("styler.render.max_elements", max(262144, dbv.size))
    st.dataframe(dbv.style.apply(
        lambda row: ["background-color: %s; color: #000000" % ("#c6efce" if row["Result"] == "✅ Match hua" else "#ffc7ce")] * len(row),
        axis=1), hide_index=True, use_container_width=True, height=420)

    if not changes:
        st.info("Update karne layak kuch nahi mila.")
        return
    ok = confirm_select("Update ki pushti chunein:", key=f"m3_ok_{rc}")
    if st.button(f"💾 Sahi data save karein ({len(found)} students)", type="primary", disabled=not ok, key=f"m3_go_{rc}"):
        try:
            _upd_make_backup(DB_FILE, MASTER_BACKUP_DIR, "Master DB Backup - ")
            save_live_data(result)
            ss["m3_reset"] = rc + 1
            ss["m3_wrong_last"] = wrong_xlsx
            ss["p1_flash"] = (f"{len(changes)} cells update ho gaye.", "✅")
            st.rerun()
        except Exception as e:
            st.error(f"Update fail hua: {e}")

def _p1_render_data_update_tab():
    st.markdown(_P1_UPD_CSS, unsafe_allow_html=True)
    t1, t2 = st.tabs(["🗄️ Master Database List", "📝 CCE Marks List"])
    opts = ["📋 List dekhein", "✏️ Sudharein (edit)", "📤 File se update karein"]
    with t1:
        opts_m = opts + ["🪪 Aadhar Card Entry", "🧩 3-Column Match Update"]
        m = st.radio("Kya karna hai?", opts_m, horizontal=True, key="p1_upd_m_view4")
        (_p1_render_master_view if m == opts_m[0] else _p1_render_master_edit if m == opts_m[1]
         else _p1_render_master_file_update if m == opts_m[2]
         else _p1_render_aadhar_entry if m == opts_m[3] else _p1_render_match3_update)()
    with t2:
        m = st.radio("Kya karna hai?", opts, horizontal=True, key="p1_upd_c_view3")
        (_p1_render_cce_view if m == opts[0] else _p1_render_cce_edit if m == opts[1] else _p1_render_cce_file_update)()


# ---------- 🗄️ P1: MASTER LIST & SEARCH ----------
def _p1m_clear_search():
    for _k in ("p1m_q", "p1m_in_col", "p1m_year", "p1m_subject", "p1m_status", "p1m_curyear"):
        st.session_state.pop(_k, None)

# ---------- 👤 Student Details: sundar Form + Print/PDF design ----------
_P1F_SECTIONS = [
    ("👤", "Personal Details", ["Father Name", "Mother Name", "Date of Birth", "Aadhar Card No.", "Gender", "Category", "Admission Category"]),
    ("📞", "Contact Details", ["Mobile Number", "Mobile Number 2", "Email ID", "Address"]),
    ("🎓", "Academic Details", ["Degree", "Branch", "Subject Code", "Duration", "Status"]),
    ("🗂️", "Admission Details", ["Academic Year", "Admission Year", "Admission Session", "Eligibility Name", "Admission Application Number",
                                  "Application Number", "Admission Date"]),
    ("🆔", "ID Numbers", ["Unique ID", "Roll No.", "Enrollment No.", "Application Enrollment No.", "Student Abc Id"]),
    ("💳", "Fees & Scholarship", ["Admssion & Enrollment Fees", "Payment Date", "Scholarship Name"]),
    ("📝", "Exam & Result", ["CCE-I", "CCE-II", "CCE-III", "CCE Total", "CCE Marks Obtained", "CCE Attendance Status",
                             "Marks Obtained", "Result Status", "Promotion Status", "Document Submit Status", "Exam Remarks"]),
]
_P1F_WIDE = {"Address", "Email ID", "Eligibility Name", "Scholarship Name", "Exam Remarks"}

def _p1f_sections(rec, cols, shown_names, show_empty):
    """[(icon, title, [(label, value, wide)])] — jo column kisi section me nahi, wo 'Other Details' me."""
    head = {"Student Name", "Subject", "Current Year"}
    used = {c for _, _, group in _P1F_SECTIONS for c in group} | head
    groups = _P1F_SECTIONS + [("📌", "Other Details", [c for c in cols if c not in used])]
    out = []
    for icon, title, group in groups:
        items = []
        for c in group:
            if c not in cols:
                continue
            v = str(rec[c]).strip()
            if v or show_empty:
                items.append((shown_names[c], v, c in _P1F_WIDE))
        if items:
            out.append((icon, title, items))
    return out

# ---------- 📷 Student photo (gole me) ----------
STUDENT_PHOTO_DIR = "student_photos"

def _p1f_legacy_photo_path(rec):
    """Purani tarah ka path (Application No. / Unique ID se) — pehle se lagi photos dhoondhne ke liye."""
    get = lambda c: str(rec[c]).strip() if c in rec.index else ""
    key = (get("Admission Application Number") or get("Application Number") or get("Unique ID")
           or f"{get('Student Name')}_{get('Father Name')}_{get('Date of Birth')}")
    return os.path.join(STUDENT_PHOTO_DIR, (re.sub(r"[^\w-]+", "_", key).strip("_") or "student") + ".jpg")

def p1f_photo_path(rec):
    """Photo file — Enrollment No. se (jin students ka Enrollment No. same ho, unki photo bhi same / ek hi file).
    Enrollment No. na ho to Application No. / Unique ID; dono na ho to naam + pita ka naam."""
    get = lambda c: str(rec[c]).strip() if c in rec.index else ""
    _enr = get("Enrollment No.")
    if _enr and _enr.lower() != "nan":
        return os.path.join(STUDENT_PHOTO_DIR, "ENR_" + (re.sub(r"[^\w-]+", "_", _enr).strip("_") or "student") + ".jpg")
    key = (get("Admission Application Number") or get("Application Number") or get("Unique ID")
           or f"{get('Student Name')}_{get('Father Name')}_{get('Date of Birth')}")
    return os.path.join(STUDENT_PHOTO_DIR, (re.sub(r"[^\w-]+", "_", key).strip("_") or "student") + ".jpg")

def p1f_photo_save(data, path):
    """Photo ko seedha karke, chaukor (square) kaat kar chhoti JPG banakar save karta hai."""
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    im = ImageOps.fit(im, (360, 360), centering=(0.5, 0.35))
    os.makedirs(STUDENT_PHOTO_DIR, exist_ok=True)
    im.save(path, "JPEG", quality=88)

def p1f_photo_uri(path):
    if not os.path.exists(path):
        return ""
    with open(path, "rb") as fh:
        return "data:image/jpeg;base64," + base64.b64encode(fh.read()).decode()

# ---------- 🗄️ Student Photo ↔ Master Database (P15) ----------
# Photo ki file student_photos/ me rehti hai aur Master Database ke "Student Photo" column me uska naam darj hota hai.
# Jahan bhi student ki photo chahiye (P15 grid, form, print) wahan student_photo_or_logo_uri(rec) se wahi photo wapas aati hai;
# photo na ho to Institute ka logo aata hai.
PHOTO_COL = "Student Photo"
PHOTO_GRID_NAME = "📷 Photo"

_PHOTO_BTN_CSS = """<style>
[class*="st-key-phbtn_"] button {
  border-radius:12px; padding:10px 20px; min-height:46px;
  border:2px solid #cbd2dc; background:#ffffff; color:#374151;
}
[class*="st-key-phbtn_"] button p { font-weight:700; font-size:15px; }
[class*="st-key-phbtn_"] button:hover { border-color:#1f9d63; color:#12603c; }
[class*="st-key-phbtn_"] button[kind="primary"],
[class*="st-key-phbtn_"] button[data-testid="stBaseButton-primary"] {
  background:#178a55; border-color:#178a55; color:#ffffff;
}
[class*="st-key-phbtn_"] button[kind="primary"]:hover,
[class*="st-key-phbtn_"] button[data-testid="stBaseButton-primary"]:hover {
  background:#12704a; border-color:#12704a; color:#ffffff;
}
</style>"""

def _photo_col_flip(state_key, current):
    st.session_state[state_key] = not current

def photo_col_toggle(key, default=True):
    """Student Photo column dikhane / chhupane ka button. True = column dikhana hai."""
    state_key = f"show_{key}"          # widget se alag key, isliye panel badalne par bhi choice yaad rehti hai
    show = st.session_state.get(state_key, default)
    st.markdown(_PHOTO_BTN_CSS, unsafe_allow_html=True)
    st.button("📷 Photo column: ON ✅" if show else "📷 Photo column: OFF",
              key=f"phbtn_{key}", type="primary" if show else "secondary",
              on_click=_photo_col_flip, args=(state_key, show))
    return show

def _institute_logo_file():
    """Photo na hone par dikhne wala logo: 'institute logo.jpg' (app folder me). Naam ke space/underscore/capital ka fark nahi padta."""
    try:
        for fn in sorted(os.listdir(".")):
            base, ext = os.path.splitext(fn)
            if ext.lower() in (".jpg", ".jpeg", ".png", ".webp") and re.sub(r"[\s_\-]+", "", base).lower() == "institutelogo":
                return fn
    except Exception:
        pass
    return ""

@st.cache_data(show_spinner=False)
def _photo_thumb_uri(path, mtime, size=64):
    """Photo / logo ka chhota (size x size) JPEG data-URI — grid me tez dikhane ke liye."""
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    bg.alpha_composite(im)
    im = ImageOps.pad(bg.convert("RGB"), (size, size), color=(255, 255, 255))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=80)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()

_ENR_PHOTO_CACHE = {"sig": None, "map": {}}

def _enr_key(v):
    t = re.sub(r"\s+", "", str(v or "")).upper()
    return "" if t in ("", "NAN") else t

def _own_photo_file(rec):
    """Sirf is student ki apni photo (ref / Enrollment path / purana path) — jo file maujood ho."""
    ref = str(rec[PHOTO_COL]).strip() if PHOTO_COL in rec.index else ""
    if ref and ref.lower() != "nan":
        q = os.path.join(STUDENT_PHOTO_DIR, os.path.basename(ref))
        if os.path.exists(q):
            return q
    for q in (p1f_photo_path(rec), _p1f_legacy_photo_path(rec)):
        if os.path.exists(q):
            return q
    return ""

def _enr_photo_map():
    """Enrollment No. -> us Enrollment No. wale kisi bhi student ki photo file."""
    try:
        sig = (os.path.getmtime(DB_FILE), os.path.getmtime(STUDENT_PHOTO_DIR) if os.path.isdir(STUDENT_PHOTO_DIR) else 0)
    except Exception:
        sig = None
    if sig is not None and _ENR_PHOTO_CACHE["sig"] == sig:
        return _ENR_PHOTO_CACHE["map"]
    m = {}
    try:
        db = load_live_data()
        if "Enrollment No." in db.columns:
            for _, r in db.iterrows():
                k = _enr_key(r["Enrollment No."])
                if k and k not in m:
                    f = _own_photo_file(r)
                    if f:
                        m[k] = f
    except Exception:
        pass
    _ENR_PHOTO_CACHE["sig"], _ENR_PHOTO_CACHE["map"] = sig, m
    return m

def student_photo_file(rec):
    """Student ki photo file ka path (Master DB ke 'Student Photo' column se; na mile to Application No. wale naam se). Nahi hai to ''."""
    ref = str(rec[PHOTO_COL]).strip() if PHOTO_COL in rec.index else ""
    if ref and ref.lower() != "nan":
        p = os.path.join(STUDENT_PHOTO_DIR, os.path.basename(ref))
        if os.path.exists(p):
            return p
    p = p1f_photo_path(rec)
    if os.path.exists(p):
        return p
    p = _p1f_legacy_photo_path(rec)    # purani (Application No. wali) photo
    if os.path.exists(p):
        return p
    # 🟢 Same Enrollment No. wale kisi bhi student ki photo — sabko wahi dikhti hai
    k = _enr_key(rec["Enrollment No."]) if "Enrollment No." in rec.index else ""
    return _enr_photo_map().get(k, "") if k else ""

def student_photo_or_logo_uri(rec, size=64):
    """Student ki photo (data-URI); photo na ho to Institute logo. Kisi bhi panel me photo chahiye to yahi use karein."""
    f = student_photo_file(rec) or _institute_logo_file()
    if not f:
        return ""
    try:
        return _photo_thumb_uri(f, os.path.getmtime(f), size)
    except Exception:
        return ""

def p15_photo_uris(df):
    """df ki har row ke liye photo / logo data-URI (same index)."""
    return pd.Series([student_photo_or_logo_uri(r, 240) for _, r in df.iterrows()], index=df.index, dtype=object)

def student_photo_set_ref(photo_path, ref):
    """Jis row ka photo-path 'photo_path' banta hai, uske 'Student Photo' column me ref (file naam) likho; ref='' se hata do."""
    db = load_live_data()
    if db.empty or PHOTO_COL not in db.columns:
        return 0
    match = db.apply(lambda r: p1f_photo_path(r) == photo_path, axis=1)
    if match.any() and (db.loc[match, PHOTO_COL].astype(str).str.strip() != ref).any():
        db.loc[match, PHOTO_COL] = ref
        save_live_data(db)
    return int(match.sum())

def student_photo_delete(recs):
    """Diye gaye students ki photo hatata hai (file + Master DB ka 'Student Photo' column). Same Enrollment No. wale
    students ki shared photo bhi hat jaati hai. Return: hatayi gayi files ki sankhya."""
    db = load_live_data()
    emap = _enr_photo_map()
    files = set()
    for r in recs:
        f = _own_photo_file(r)
        if f:
            files.add(os.path.abspath(f))
        k = _enr_key(r["Enrollment No."]) if "Enrollment No." in r.index else ""
        if k and emap.get(k):
            files.add(os.path.abspath(emap[k]))
    n = 0
    for f in files:
        try:
            os.remove(f)
            n += 1
        except Exception:
            pass
    if not db.empty and PHOTO_COL in db.columns:
        gone = {os.path.basename(f) for f in files}
        refs = db[PHOTO_COL].astype(str).str.strip()
        m = refs.map(lambda x: os.path.basename(x) in gone) | db.apply(
            lambda r: os.path.abspath(p1f_photo_path(r)) in files or os.path.abspath(_p1f_legacy_photo_path(r)) in files, axis=1)
        if m.any():
            db.loc[m, PHOTO_COL] = ""
            save_live_data(db)
    _ENR_PHOTO_CACHE["sig"] = None
    return n

def student_photo_sync_from_folder(dry_run=False):
    """student_photos/ me jin students ki photo file hai par Master DB ke 'Student Photo' column me naam nahi, unme bhar do."""
    db = load_live_data()
    if db.empty or PHOTO_COL not in db.columns:
        return 0
    paths = db.apply(p1f_photo_path, axis=1)
    n = 0
    for idx, p in paths.items():
        if os.path.exists(p) and str(db.at[idx, PHOTO_COL]).strip() != os.path.basename(p):
            n += 1
            if not dry_run:
                db.at[idx, PHOTO_COL] = os.path.basename(p)
    if n and not dry_run:
        save_live_data(db)
    return n

# ---------- 📝 Student Form me subject-wise CCE marks ----------
_P1F_CCE_LEGACY = ("CCE-I", "CCE-II", "CCE-III", "CCE Total")   # Master Database ke purane single CCE columns

def p1f_cce_app(rec):
    """CCE marks file me student isi number se judta hai (P7 jaisa: Admission Application Number)."""
    for c in ("Admission Application Number", "Application Number"):
        v = str(rec[c]).strip() if c in rec.index else ""
        if v and v.lower() != "nan":
            return v
    return ""

def p1f_cce_map():
    """{application no.: [saved CCE rows (dict)]} — Semester phir Paper ke kram me."""
    out = {}
    for r in cce_marks_load().to_dict(orient="records"):
        out.setdefault(str(r["Application Number"]).strip(), []).append(r)
    for rows in out.values():
        rows.sort(key=lambda r: (_cce_nat_key(r["Semester/Year"]), _cce_nat_key(r["Paper/Subject"])))
    return out

def p1f_both_sems(rows, curyear=""):
    """Year ke dono Semester ek saath: jis Semester ke CCE marks nahi hain uske khali Paper jodta hai.
    Marks hon to unke Semester ka jodidar (1-2, 3-4, ...) banta hai; marks na hon to Current Year se. Yearly course jaisa hai waisa."""
    def sem_no(v):
        m = re.match(r"(?i)\s*(\d+)\s*(?:st|nd|rd|th)?\s*sem", str(v))
        return int(m.group(1)) if m else 0
    if any(not sem_no(r["Semester/Year"]) for r in rows):
        return list(rows)
    have = {sem_no(r["Semester/Year"]) for r in rows}
    years = {(n + 1) // 2 for n in have}
    if not years:
        m = re.match(r"\s*(\d+)", str(curyear))
        years = {int(m.group(1)) if m and 1 <= int(m.group(1)) <= 6 else 1}
    out = list(rows)
    for n in sorted({s for y in years for s in (2 * y - 1, 2 * y)} - have):
        label = f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n, 'th')} Sem."
        out += [{"Semester/Year": label, "Paper/Subject": f"Paper {i}", "CCE-I": "", "CCE-II": "", "CCE-III": "", "CCE Total": ""}
                for i in range(1, _cce_n_papers(label) + 1)]
    out.sort(key=lambda r: sem_no(r["Semester/Year"]))      # stable: Paper ka kram wahi rehta hai
    return out

def p1f_cce_html(rows, curyear="", course=None):
    """CCE + Exam marks ki table. Exam Marks / Grand Total khali rehte hain (haath se bharne ke liye)."""
    esc = _html_escape_lib.escape
    cell = lambda v: esc(str(v).strip())
    rows = p1f_both_sems(rows, curyear)
    if not rows:                 # CCE marks na hon tab bhi likhne ki jagah rahe
        rows = [{"Semester/Year": "", "Paper/Subject": f"Paper {i}", "CCE-I": "", "CCE-II": "", "CCE-III": "", "CCE Total": ""}
                for i in range(1, 7)]
    # Semester har paper ke saath dobara nahi likhte: ek hi baar, uske sabhi papers ke saamne merged box me
    groups = {}
    for r in rows:
        groups.setdefault(str(r["Semester/Year"]).strip().upper(), []).append(r)
    def pname(r):
        """'Paper 1' ke saath CCE panel me likha hua Subject ka naam (usi Semester + Paper ka)."""
        paper = str(r["Paper/Subject"]).strip()
        subj = _p7_subj_get(r["Semester/Year"], paper, course)
        same = not subj or subj.casefold() == paper.casefold()
        return cell(paper) if same else f"{cell(paper)}<br>{cell(subj)}"
    res = "<div class='p1f-res'><span>Result :</span><span>Percentage :</span><span>Division :</span></div>"
    if len(groups) % 2 == 0 and all("SEM" in k for k in groups):
        # 🧩 Semester wale course: dono Semester aamne-saamne (1-2, 3-4, ...), form lamba nahi hota
        def half(grp):
            body = "".join(
                f"<tr><td class='l'>{pname(r)}</td><td>{cell(r['CCE-I'])}</td><td>{cell(r['CCE-II'])}</td>"
                f"<td>{cell(r['CCE-III'])}</td><td class='tt'>{cell(r['CCE Total'])}</td><td></td><td></td></tr>" for r in grp)
            return ("<table class='p1f-tb p1f-half'><colgroup><col style='width:31%'><col style='width:10%'><col style='width:10%'>"
                    "<col style='width:10%'><col style='width:12%'><col style='width:13%'><col style='width:14%'></colgroup>"
                    f"<thead><tr><th colspan='7' class='sh'>{cell(grp[0]['Semester/Year'])}</th></tr>"
                    "<tr><th class='l'>Paper / Subject</th><th>CCE<br>I</th><th>CCE<br>II</th><th>CCE<br>III</th>"
                    "<th>CCE<br>Total</th><th>Exam<br>Marks</th><th>Grand<br>Total</th></tr></thead>"
                    f"<tbody>{body}</tbody></table>")
        return "<div class='p1f-two'>" + "".join(half(g) for g in groups.values()) + "</div>" + res
    trs = ""
    for grp in groups.values():
        for i, r in enumerate(grp):
            sem = f"<td class='sm' rowspan='{len(grp)}'>{cell(r['Semester/Year'])}</td>" if i == 0 else ""
            trs += (f"<tr{' class=gs' if i == 0 else ''}>{sem}<td class='l'>{pname(r)}</td><td>{cell(r['CCE-I'])}</td>"
                    f"<td>{cell(r['CCE-II'])}</td><td>{cell(r['CCE-III'])}</td><td class='tt'>{cell(r['CCE Total'])}</td>"
                    "<td class='ex'></td><td class='ex'></td></tr>")
    return ("<table class='p1f-tb'><thead><tr><th>Sem. / Year</th><th class='l'>Paper / Subject</th><th>CCE-I</th><th>CCE-II</th>"
            "<th>CCE-III</th><th>CCE<br>Total</th><th class='ex'>Exam<br>Marks</th><th class='ex'>Grand<br>Total</th></tr></thead>"
            f"<tbody>{trs}</tbody></table>" + res)

# ---------- 📄 Paper ke marks (P9 Exam Result se) ----------
@functools.lru_cache(maxsize=4)
def _p1f_paper_data(stamp):
    """P9 ka data ek hi baar padhte hain (files badalne par 'stamp' badal jata hai)."""
    cfg = _p9_cfg()
    return cfg, _p9_compute(_p9_load(cfg), cfg), _p9u_load()

def p1f_paper_html(rec):
    """Student ke paper-wise marks / result ki table. Milan: Application No., ya Roll No. + Student Name dono."""
    stamp = tuple(os.path.getmtime(f) if os.path.exists(f) else 0 for f in (P9_FILE, P9U_FILE, P9_CFG_FILE))
    cfg, res, upl = _p1f_paper_data(stamp)
    esc = _html_escape_lib.escape
    norm = lambda v: re.sub(r"\.0$", "", " ".join(str(v).split()).casefold())
    get = lambda c: norm(rec[c]) if c in rec.index else ""
    roll, name, app = get("Roll No."), get("Student Name"), norm(p1f_cce_app(rec))
    same = lambda r: bool(roll) and norm(r["Roll No."]) == roll and norm(r["Student Name"]) == name
    exam = " | ".join(x for x in (str(cfg["exam"]).strip(), str(cfg["session"]).strip()) if x)
    cap = f"<div class='p1f-cap'>Paper ke marks{' — ' + esc(exam) if exam else ''}</div>"
    out = ""
    for _, r in res.iterrows():          # P9 "Paper-wise marks entry"
        if not same(r):
            continue
        subs = cfg["subjects"]
        head = "".join(f"<th>{esc(str(x['Subject']))}<br>/{esc(_p9_fmt(float(x['Max Marks'])))}</th>" for x in subs)
        vals = "".join(f"<td>{esc(str(r[x['Subject']])) or '—'}</td>" for x in subs)
        total = f"{r['Total']} / {r['Max']}" if r["Total"] else "—"
        out += (f"<table class='p1f-tb'><thead><tr>{head}<th>Total</th><th>%</th><th>Result</th></tr></thead><tbody><tr>{vals}"
                f"<td class='tt'>{esc(total)}</td><td>{esc(r['Percentage']) or '—'}</td><td class='tt'>{esc(r['Result'])}</td></tr></tbody></table>")
    for _, r in upl.iterrows():          # P9 "Result file upload"
        if not ((bool(app) and norm(r["Applicant ID"]) == app) or same(r)):
            continue
        out += ("<table class='p1f-tb'><thead><tr><th>Obtained / Total</th><th>% / AGPA</th><th>Result</th></tr></thead><tbody><tr>"
                f"<td class='tt'>{esc(r['OBT/TOT']) or '—'}</td><td>{esc(r['PER/AGPA']) or '—'}</td><td class='tt'>{esc(r['Result']) or '—'}</td></tr></tbody></table>")
    return cap + out if out else ""

# ---------- ✍️ Signature ki jagah ----------
_P1F_SIGN_CSS = (
    # har student ka form poore A4 page par; signature hamesha page ke neeche
    "#pg,.pg{display:flex;flex-direction:column;min-height:1320px}"
    ".sig{display:flex;justify-content:space-between;margin-top:auto;padding-top:110px;font-size:16px;font-weight:700;break-inside:avoid;page-break-inside:avoid}"
    ".sig div{border-top:1.5px solid #222;padding-top:6px;width:27%;text-align:center}")

def p1f_sign_html():
    return "<div class='sig'><div>Student Signature</div><div>Clerk / Incharge</div><div>Principal</div></div>"

def p1f_cce_delete_ui(rec, rows):
    """Form ke saath: is student ke CCE marks delete karna (pehle apne aap backup)."""
    app = p1f_cce_app(rec)
    legacy = [c for c in _P1F_CCE_LEGACY if c in rec.index and str(rec[c]).strip().lower() not in ("", "nan")]
    if not app or not (rows or legacy):
        return
    with st.expander("🗑️ Is student ke CCE marks delete karein"):
        opts = {}
        if rows:
            opts[f"Sabhi papers ({len(rows)})"] = list(rows)
            for r in rows:
                opts[f"{r['Semester/Year']} | {r['Paper/Subject']} | Total: {r['CCE Total'] or '—'}"] = [r]
        if legacy:
            opts["Master Database ke purane CCE columns"] = []
        pick = st.selectbox("Kya delete karna hai?", list(opts), key=f"p1m_cce_del_pick_{app}")
        ok = confirm_select("Delete ki pushti (Confirmation) chunein:", key=f"p1m_cce_del_ok_{app}_{pick}")
        if st.button("🗑️ CCE marks delete karein", type="primary", disabled=not ok, key=f"p1m_cce_del_btn_{app}"):
            try:
                if opts[pick]:
                    _upd_make_backup(CCE_MARKS_FILE, CCE_PREBACKUP_DIR, "CCE Marks DB - ")
                    cce_marks_save([{"app": app, "name": r["Student Name"], "roll": r["Roll No."], "scope": r["Semester/Year"],
                                     "paper": r["Paper/Subject"], "vals": ["", "", ""], "total": "", "session": r["Session"]}
                                    for r in opts[pick]])
                else:
                    _upd_make_backup(DB_FILE, MASTER_BACKUP_DIR, "Master DB Backup - ")
                    db = load_live_data()
                    mask = db.apply(lambda r: p1f_cce_app(r) == app, axis=1)
                    for c in legacy:
                        db.loc[mask, c] = ""
                    save_live_data(db)
                st.session_state["p1m_cce_msg"] = "CCE marks delete ho gaye. Purana data backup me surakshit hai."
                st.rerun()
            except Exception as e:
                st.error(f"Delete fail hua: {e}")

def _p1f_head(rec):
    get = lambda c: str(rec[c]).strip() if c in rec.index else ""
    return get("Student Name") or "—", get("Subject") or "—", get("Current Year") or "—"

def p1f_screen_html(rec, cols, shown_names, show_empty, photo="", cce=None):
    esc = _html_escape_lib.escape
    name, subject, curyear = _p1f_head(rec)
    initials = "".join(w[0] for w in name.split()[:2]).upper() or "—"
    css = (
        "<style>.p1f-hd{display:flex;align-items:center;gap:20px;flex-wrap:wrap;background:linear-gradient(135deg,#3B0A14,#7A2335);"
        "border-radius:18px;padding:11px 20px;margin:4px 0 2px;border-bottom:5px solid #D4A84B;}"
        ".p1f-av{transition:width .25s,height .25s,border-radius .25s;flex:none;overflow:hidden;border:3px solid #D4A84B;width:100px;height:100px;"
        "border-radius:50%;background:#D4A84B;color:#3B0A14;display:flex;align-items:center;justify-content:center;font-size:36px;font-weight:800;}"
        ".p1f-av{position:relative;}.p1f-dl{display:none;position:absolute;bottom:10px;left:50%;transform:translateX(-50%);"
        "background:#D4A84B;color:#3B0A14;font-size:15px;font-weight:700;text-decoration:none;padding:8px 20px;border-radius:30px;white-space:nowrap;}"
        "@media print{.p1f-dl{display:none!important}}"
        ".p1f-nm{color:#FFF6DC;font-size:32px;font-weight:800;line-height:1.15;text-transform:uppercase;word-break:break-word;}"
        ".p1f-chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px;}"
        ".p1f-chip{border-radius:30px;padding:5px 14px;font-size:15px;font-weight:700;background:rgba(255,255,255,.14);color:#FFF6DC;}"
        ".p1f-chip.ok{background:#DCF3E3;color:#14532D;}"
        ".p1f-t{font-size:16px;font-weight:800;color:#fff;background:#5A1422;padding:3px 10px;margin-top:5px;}"
        ".p1f-info{width:100%;border-collapse:collapse;table-layout:fixed;}"
        ".p1f-info td{border:1px solid #b9a58c;padding:2.5px 9px;line-height:1.25;font-size:15.5px;font-weight:700;color:#111;word-break:break-word;vertical-align:middle;}"
        ".p1f-info td.k{background:#F6EEDC;color:#5A1422;font-size:13.5px;}"
        ".p1f-tb{width:100%;border-collapse:collapse;font-size:15px;color:#111;}"
        ".p1f-tb th{background:#F3E6C8;color:#3B0A14;padding:6px 5px;font-size:13.5px;border:1px solid #6b4a3a;}"
        ".p1f-tb td{border:1px solid #6b4a3a;padding:3px 5px;height:28px;text-align:center;font-weight:700;}"
        ".p1f-tb .l{text-align:left;padding-left:9px;}.p1f-tb .tt{background:#FBF4E4;font-weight:800;}"
        ".p1f-tb th.ex,.p1f-tb td.ex{width:11%;}"
        ".p1f-tb td.sm{background:#FBF4E4;color:#5A1422;font-weight:800;white-space:nowrap;width:1%;padding-left:12px;padding-right:12px;}"
        ".p1f-tb tr.gs td{border-top:2.5px solid #5A1422;}"
        ".p1f-res{display:flex;border:1px solid #6b4a3a;border-top:0;font-size:15px;font-weight:800;color:#5A1422;}"
        ".p1f-res span{flex:1;padding:8px 12px;border-right:1px solid #6b4a3a;}.p1f-res span:last-child{border-right:0;}"
        ".p1f-two{display:grid;grid-template-columns:1fr 1fr;gap:8px 6px;align-items:stretch;}"
        ".p1f-half{table-layout:fixed;font-size:13.5px;}.p1f-half th{font-size:11.5px;padding:4px 1px;}"
        ".p1f-half td{padding:3px 1px;height:34px;overflow-wrap:anywhere;line-height:1.2;}.p1f-half .l{padding-left:5px;}"
        ".p1f-half th.sh{background:#5A1422;color:#FFF6DC;font-size:14px;padding:4px;}"
        ".p1f-cap{font-size:14px;font-weight:800;color:#5A1422;margin:10px 0 4px;}</style>")
    # 🔍 Photo par click / tap: usi jagah badi ho jati hai; dobara click / tap par pehli jaisi chhoti
    _zoom = ("var a=this.parentNode,b=a.getAttribute('data-big')==='1';a.setAttribute('data-big',b?'0':'1');"
             "a.style.width=a.style.height=b?'100px':'min(340px,80vw)';a.style.borderRadius=this.style.borderRadius=b?'50%':'18px';"
             "this.style.cursor=b?'zoom-in':'zoom-out';"
             "a.querySelector('.p1f-dl').style.display=b?'none':'block';")
    av = (f"<img src='{photo}' alt='' style='width:100%;height:100%;border-radius:50%;object-fit:cover;cursor:zoom-in' onclick=\"{_zoom}\">"
          f"<a class='p1f-dl' data-html2canvas-ignore href='{photo}' download='{_photo_dl_name(name, photo)}'>⬇️ Download</a>"
          if photo else esc(initials))
    body = (f"<div class='p1f-hd'><div class='p1f-av'>{av}</div><div><div class='p1f-nm'>{esc(name)}</div>"
            f"<div class='p1f-chips'><span class='p1f-chip'>📘 {esc(subject)}</span>"
            f"<span class='p1f-chip ok'>Current Year: {esc(curyear)}</span></div></div></div>")
    # Subject-wise marks maujood hon to purane khali single CCE columns dobara na dikhein
    if cce:
        cols = [c for c in cols if not (c in _P1F_CCE_LEGACY and str(rec[c]).strip() == "")]
    sections = _p1f_sections(rec, cols, shown_names, show_empty)
    if not any(x[1] == "Exam & Result" for x in sections):
        sections.append(("📝", "Exam & Result", []))
    table = p1f_cce_html(cce or [], curyear, [subject, str(rec["Branch"]) if "Branch" in rec.index else ""]) + p1f_paper_html(rec)

    def info_table(items):
        """Label | Value ki bordered table: ek line me do jodi; lambi value poori line leti hai."""
        trs, half = [], []
        kv = lambda l, v, span="": f"<td class='k'>{esc(l)}</td><td{span}>{esc(v) if v else '—'}</td>"
        def flush():
            if half:
                trs.append("<tr>" + half.pop() + "<td class='k'></td><td></td></tr>")
        for l, v, wide in items:
            if wide:
                flush()
                trs.append("<tr>" + kv(l, v, " colspan='3'") + "</tr>")
            elif half:
                trs.append("<tr>" + half.pop() + kv(l, v) + "</tr>")
            else:
                half.append(kv(l, v))
        flush()
        if not trs:
            return ""
        return ("<table class='p1f-info'><colgroup><col style='width:19%'><col style='width:31%'><col style='width:19%'><col style='width:31%'></colgroup>"
                + "".join(trs) + "</table>")

    for icon, title, items in sections:
        is_exam = title == "Exam & Result"
        if is_exam:                    # jo bhara nahi hai wo yahan nahi dikhta
            items = [x for x in items if x[1]]
        body += f"<div class='p1f-sec'><div class='p1f-t'>{title}</div>{info_table(items)}{table if is_exam else ''}</div>"
    return css + body

def p1f_print_html(rec, cols, shown_names, show_empty, photo="", logo="", cce=None):
    """Card design + alag PDF aur Print button. Poora form (signature samet) ek hi A4 page par."""
    name = _p1f_head(rec)[0]
    fname = "Student_" + (re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_") or "Details") + ".pdf"
    css = (
        "*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}"
        "body{font-family:Arial,'Noto Sans','Noto Sans Devanagari','Nirmala UI',sans-serif;color:#111;background:#fff;margin:0;padding:6px}"
        ".bar{display:flex;gap:12px;justify-content:center;margin-bottom:8px}"
        ".bar button{padding:11px 30px;border:0;border-radius:30px;color:#fff;font-size:15px;font-weight:700;cursor:pointer}"
        "#bpdf{background:#5A1422}#bprn{background:#8A6414}.bar button:disabled{opacity:.5;cursor:wait}"
        ".col0{text-align:center;font-size:21px;font-weight:900;color:#5A1422;line-height:1.25;margin-bottom:2px}"
        ".col{text-align:center;font-size:19px;font-weight:800;color:#5A1422}"
        ".col2{text-align:center;font-size:15px;font-weight:700;color:#8A6414;margin-bottom:2px}"
        ".hdr{display:flex;align-items:center;gap:14px;margin-bottom:6px}.hdr .lg{width:84px;height:84px;object-fit:contain;flex:none}"
        ".hdr .sp{width:84px;flex:none}.hdr .ht{flex:1}"
        + _P1F_SIGN_CSS +
        "#pi{display:none}@page{size:A4 portrait;margin:8mm}"
        # photo ban jaye to wahi print hoti hai (hamesha 1 page); na bane to page chhota karke print
        "@media print{.p1f-lb{display:none!important}body{padding:0}.bar{display:none}#pg{zoom:.8;width:900px}"
        "body.ready #pg{display:none}body.ready #pi{display:block;margin:0 auto;max-width:194mm;max-height:278mm}}")
    js = (
        "<script src='https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js'></script>"
        "<script src='https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js'></script>"
        "<script>var cv=null,bp=document.getElementById('bpdf'),br=document.getElementById('bprn');"
        "async function make(){"
        "if(!window.html2canvas)return;"
        "cv=await html2canvas(document.getElementById('pg'),{scale:2,backgroundColor:'#ffffff',windowWidth:940,"
        "onclone:function(d){d.getElementById('pg').style.width='900px';}});"
        "var i=document.getElementById('pi');i.src=cv.toDataURL('image/jpeg',0.95);await i.decode();document.body.classList.add('ready');}"
        "bp.onclick=function(){if(!cv||!window.jspdf){alert('PDF tool load nahi hua. Internet check karein ya Print button se Save as PDF karein.');return;}"
        "var p=new window.jspdf.jsPDF({unit:'mm',format:'a4'}),r=Math.min(194/cv.width,281/cv.height),w=cv.width*r,h=cv.height*r;"
        "p.addImage(document.getElementById('pi').src,'JPEG',(210-w)/2,8,w,h);p.save(" + json.dumps(fname) + ");};"
        "br.onclick=function(){window.print();};"
        "window.addEventListener('load',function(){make().catch(function(){}).finally(function(){bp.disabled=br.disabled=false;});});"
        "</script>")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{_html_escape_lib.escape(name)} - Student Details</title><style>{css}</style></head><body>"
            "<div class='bar'><button type='button' id='bpdf' disabled>📄 PDF Download</button>"
            "<button type='button' id='bprn' disabled>🖨️ Print</button></div><div id='pg'>"
            + (f"<div class='hdr'><img class='lg' src='{logo}' alt=''><div class='ht'>" if logo else "")
            + "<div class='col0'>Institute of Law, Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)</div>"
            "<div class='col2'>STUDENT DETAILS FORM</div>"
            + ("</div><div class='sp'></div></div>" if logo else "")
            + 
            f"{p1f_screen_html(rec, cols, shown_names, show_empty, photo, cce)}"
            + p1f_sign_html() +
            f"</div><img id='pi' alt=''>{js}</body></html>")

def render_p1_master_list():
    """P1 — poori Master Database ki list (sirf dekhne ke liye) + search.
    1) Upar ka search box: naam / application no. / roll no. / mobile — kuch bhi likho (kai shabd likhne par sabhi shabd milne chahiye).
    2) Year / Subject / Status / Current Year ke filter.
    3) Table ke andar har column ke header ke neeche apna search box + header click se sort (P15 jaisa).
    Dropout / Passout students bhi yahin dikhte hain (laal / hare rang me)."""
    st.markdown(_P1_UPD_CSS, unsafe_allow_html=True)
    st.markdown(
        f"<div class='upd-banner'><div class='h'>🗄️ {_html_escape_lib.escape(get_panel_title('P1'))}</div>"
        "<div class='d'>Poori Master Database list yahan dikhti hai. Upar ke search box se kuch bhi khojein, "
        "ya table ke andar <b>header ke neeche</b> har column ka alag search box use karein. "
        "Header par click karke sort karein.</div></div>", unsafe_allow_html=True)

    full = live_db.copy().reset_index(drop=True)
    if full.empty:
        st.info("Master Database abhi khali hai.")
        return

    hidden = set(P15_HIDDEN_GRID_COLUMNS) | {"Target Panel Visibility"}
    cols = [c for c in DEFAULT_COLUMNS if c in full.columns and c not in hidden]
    for c in cols:
        full[c] = full[c].fillna("").astype(str).str.strip().replace({"nan": ""})
    shown_names = {c: get_display_name(c) for c in cols}
    if len(set(shown_names.values())) != len(cols):
        shown_names = {c: c for c in cols}

    # ---- Search + filters ----
    q_col, in_col, clr_col = st.columns([4, 2, 1])
    q = q_col.text_input("🔎 Search", key="p1m_q", placeholder="Naam, Application No., Roll No., Mobile, Enrollment No. ... kuch bhi likhein")
    in_choice = in_col.selectbox("Kahan khojein", ["Sabhi columns"] + [shown_names[c] for c in cols], key="p1m_in_col")
    clr_col.write("")
    clr_col.write("")
    clr_col.button("🧹 Clear", key="p1m_clear_btn", use_container_width=True, on_click=_p1m_clear_search)

    def _opts(col):
        if col not in full.columns:
            return []
        return sorted({v for v in full[col].astype(str).str.strip() if v and v.lower() != "nan"}, key=_p1_nat_key)

    f1, f2, f3, f4 = st.columns(4)
    sel_year = f1.selectbox("Admission Year", ["All"] + _opts("Admission Year"), key="p1m_year")
    sel_sub = f2.selectbox("Subject", ["All"] + _opts("Subject"), key="p1m_subject")
    sel_status = f3.selectbox("Status", ["All"] + _opts("Status"), key="p1m_status")
    sel_cur = f4.selectbox("Current Year", ["All"] + _opts("Current Year"), key="p1m_curyear")

    view = full
    for col_name, val in (("Admission Year", sel_year), ("Subject", sel_sub), ("Status", sel_status), ("Current Year", sel_cur)):
        if val != "All" and col_name in view.columns:
            view = view[view[col_name].astype(str).str.strip() == val]

    words = [w for w in str(q or "").casefold().split() if w]
    if words and not view.empty:
        if in_choice == "Sabhi columns":
            hay = view[cols[0]]
            for c in cols[1:]:
                hay = hay + " " + view[c]
        else:
            src_col = next((c for c in cols if shown_names[c] == in_choice), cols[0])
            hay = view[src_col]
        hay = hay.str.casefold()
        mask = pd.Series(True, index=view.index)
        for w in words:
            mask &= hay.str.contains(w, regex=False, na=False)
        view = view[mask]

    _stat = full["Status"].astype(str).str.upper().str.replace(r"[^A-Z]", "", regex=True) if "Status" in full.columns else pd.Series("", index=full.index)
    n_inactive = int(_stat.isin(["DROPOUT", "PASSOUT"]).sum())
    st.markdown(_upd_tiles([
        ("Total students", len(full), _UPD_GOLD, "Master DB me"),
        ("Search / filter ke baad", len(view), _UPD_BLUE, "match hue"),
        ("Dropout + Passout", n_inactive, _UPD_ROSE, "list me laal / hare"),
    ]), unsafe_allow_html=True)

    if view.empty:
        st.info("Is search / filter se koi student nahi mila.")
        return
    # ---- 👤 Student Details (Form view) — search / filter ke baad kisi ek student ki poori details form ki tarah ----
    _filtered = bool(words) or any(v != "All" for v in (sel_year, sel_sub, sel_status, sel_cur))
    if True:   # 🟢 Form hamesha dikhta hai — "Student chunein" scroll me sabhi (search / filter ke baad wale) students
        _nm = "Student Name" if "Student Name" in view.columns else cols[0]
        _fa = "Father Name" if "Father Name" in view.columns else None
        _ap = "Admission Application Number" if "Admission Application Number" in view.columns else None
        _rl = "Roll No." if "Roll No." in view.columns else None
        _cand = view
        def _lbl(i):
            if i == "__ALL__":
                return f"👥 Sabhi Students ({len(_cand)}) — sabka form ek saath"
            r = _cand.loc[i]
            parts = [str(r[_nm]) or "(naam nahi)"]
            if _fa and r[_fa]: parts.append(f"S/o D/o {r[_fa]}")
            if _ap and r[_ap]: parts.append(f"App: {r[_ap]}")
            if _rl and r[_rl]: parts.append(f"Roll: {r[_rl]}")
            return " | ".join(parts)
        with st.expander(f"👤 Student Details (Form) — {len(view)} student", expanded=_filtered):
            pick = st.selectbox("Student chunein", ["__ALL__"] + list(_cand.index), index=1 if len(_cand) else 0,
                                format_func=_lbl, key="p1m_pick_v2") if len(_cand) > 1 else _cand.index[0]
            _empty_opts = ["Haan — khali fields bhi dikhayein", "Nahi — sirf bhari hui fields"]
            show_empty = st.selectbox("Khali fields:", _empty_opts, key="p1m_show_empty_sel") == _empty_opts[0]
            _lg_f = _institute_logo_file()
            try:
                _lg_uri = _photo_thumb_uri(_lg_f, os.path.getmtime(_lg_f), 200) if _lg_f else ""
            except Exception:
                _lg_uri = ""
            _cce_map = p1f_cce_map()
            _msg = st.session_state.pop("p1m_cce_msg", None)
            if _msg:
                st.success(_msg)
            if pick == "__ALL__":
                # 👥 Sabhi students ka form — har student alag page par
                _items = []
                for _i in _cand.index:
                    _r = _cand.loc[_i]
                    _items.append((_r, p1f_photo_uri(student_photo_file(_r) or p1f_photo_path(_r))))
                st.caption(f"👥 {len(_items)} students ke form neeche hain — har student print / PDF me alag page par aayega.")
                components.html(p1f_print_html_all(_items, cols, shown_names, show_empty, _lg_uri, _cce_map), height=1180, scrolling=True)
                pick = None
            if pick is not None and pick not in _cand.index:
                pick = _cand.index[0]
            if pick is not None:
                rec = _cand.loc[pick]
                # ---- Screen aur Print/PDF dono ka ek hi design ----
                _pp = p1f_photo_path(rec)
                _vk = f"p1m_photo_ver_{_pp}"
                _up = st.file_uploader("📷 Student ki photo lagayein / badlein (JPG, PNG)", type=["jpg", "jpeg", "png", "webp"],
                                       key=f"p1m_photo_{_pp}_{st.session_state.get(_vk, 0)}")
                if _up is not None:
                    try:
                        p1f_photo_save(_up.getvalue(), _pp)
                        student_photo_set_ref(_pp, os.path.basename(_pp))    # 🗄️ Master DB ke "Student Photo" column me bhi darj
                    except Exception as e:
                        st.error(f"Photo save nahi hui: {e}")
                if os.path.exists(_pp) and st.button("🗑️ Photo hatayein", key=f"p1m_photo_del_{_pp}"):
                    os.remove(_pp)
                    student_photo_set_ref(_pp, "")
                    st.session_state[_vk] = st.session_state.get(_vk, 0) + 1
                    st.rerun()
                _pf = student_photo_file(rec) or _pp
                _puri = p1f_photo_uri(_pf)
                if _puri:
                    st.caption("✅ Is student ki photo Master Database me hai: " + os.path.basename(_pf))
                else:
                    st.caption("📷 Is student ki photo abhi nahi lagi (ya folder se hat gayi) — upar se photo lagayein; tab tak form me naam ke initials dikhte hain.")
                _rows = _cce_map.get(p1f_cce_app(rec), [])
                _ph = p1f_print_html(rec, cols, shown_names, show_empty, _puri, _lg_uri, _rows)
                components.html(_ph, height=1380, scrolling=True)
                p1f_cce_delete_ui(rec, _rows)

    out = view[cols].rename(columns=shown_names)
    with st.expander("📋 Poori list (table)", expanded=not _filtered):
        out = out.copy()
        # 📷 S.No. ke turant baad photo (form se lagayi gayi photo; na ho to Institute logo)
        if photo_col_toggle("photo_col_p1_form_list"):
            out.insert(0, PHOTO_GRID_NAME, p15_photo_uris(view))
        render_inline_filter_table(out, height=560)


def p1f_print_html_all(items, cols, shown_names, show_empty, logo="", cce_map=None):
    """👥 Sabhi Students: har student ka form alag A4 page par — ek saath Print / PDF. items = [(rec, photo_uri), ...]"""
    css = (
        "*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}"
        "body{font-family:Arial,'Noto Sans','Noto Sans Devanagari','Nirmala UI',sans-serif;color:#111;background:#fff;margin:0;padding:6px}"
        ".bar{display:flex;gap:12px;justify-content:center;align-items:center;margin-bottom:8px;position:sticky;top:0;background:#fff;padding:6px 0;z-index:5}"
        ".bar button{padding:11px 30px;border:0;border-radius:30px;color:#fff;font-size:15px;font-weight:700;cursor:pointer}"
        "#bpdf{background:#5A1422}#bprn{background:#8A6414}.bar button:disabled{opacity:.5;cursor:wait}#st{font-size:13px;color:#555}"
        ".col0{text-align:center;font-size:21px;font-weight:900;color:#5A1422;line-height:1.25;margin-bottom:2px}"
        ".col2{text-align:center;font-size:15px;font-weight:700;color:#8A6414;margin-bottom:2px}"
        ".hdr{display:flex;align-items:center;gap:14px;margin-bottom:6px}.hdr .lg{width:84px;height:84px;object-fit:contain;flex:none}"
        ".hdr .sp{width:84px;flex:none}.hdr .ht{flex:1}"
        + _P1F_SIGN_CSS +
        ".pg{padding-bottom:18px;margin-bottom:22px;border-bottom:2px dashed #ccc}"
        "@page{size:A4 portrait;margin:8mm}"
        "@media print{.p1f-lb{display:none!important}body{padding:0}.bar{display:none}.pg{zoom:.8;width:900px;border:0;margin:0;padding:0;break-after:page;page-break-after:always}"
        ".pg:last-child{break-after:auto;page-break-after:auto}}")
    head = ((f"<div class='hdr'><img class='lg' src='{logo}' alt=''><div class='ht'>" if logo else "")
            + "<div class='col0'>Institute of Law, Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)</div>"
            "<div class='col2'>STUDENT DETAILS FORM</div>"
            + ("</div><div class='sp'></div></div>" if logo else ""))
    pages = "".join(
        "<div class='pg'>" + head + p1f_screen_html(rec, cols, shown_names, show_empty, photo, (cce_map or {}).get(p1f_cce_app(rec), []))
        + p1f_sign_html() + "</div>"
        for rec, photo in items)
    js = (
        "<script src='https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js'></script>"
        "<script src='https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js'></script>"
        "<script>var bp=document.getElementById('bpdf'),br=document.getElementById('bprn'),stx=document.getElementById('st');"
        "bp.onclick=async function(){if(!window.html2canvas||!window.jspdf){alert('PDF tool load nahi hua. Internet check karein ya Print button se Save as PDF karein.');return;}"
        "bp.disabled=true;var ps=document.querySelectorAll('.pg'),p=new window.jspdf.jsPDF({unit:'mm',format:'a4'});"
        "for(var k=0;k<ps.length;k++){stx.textContent='PDF ban rahi hai: '+(k+1)+' / '+ps.length;"
        "var cv=await html2canvas(ps[k],{scale:1.6,backgroundColor:'#ffffff',windowWidth:940,onclone:function(d){d.querySelectorAll('.pg').forEach(function(e){e.style.width='900px';e.style.border='0';});}});"
        "var r=Math.min(194/cv.width,281/cv.height),w=cv.width*r,h=cv.height*r;if(k)p.addPage();"
        "p.addImage(cv.toDataURL('image/jpeg',0.9),'JPEG',(210-w)/2,8,w,h);}"
        "p.save('All_Students_Details.pdf');stx.textContent='';bp.disabled=false;};"
        "br.onclick=function(){window.print();};"
        "</script>")
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>All Students - Student Details</title>"
            f"<style>{css}</style></head><body>"
            "<div class='bar'><button type='button' id='bpdf'>📄 PDF Download (sabhi)</button>"
            f"<button type='button' id='bprn'>🖨️ Print (sabhi)</button><span id='st'>{len(items)} students</span></div>"
            f"{pages}{js}</body></html>")


# ---------- MAIN PANEL ----------
# ---------- ✂️ P2: Photo Editor (crop / rotate / flip / brightness) ----------
_P2ED_DEF = {"rot": 0, "flip": False, "ang": 0, "pct": 100, "px": 0, "py": -30, "br": 100, "ct": 100}

def _p2ed_render(data, rot, flip, ang, pct, px, py, br, ct, size=360, grid=False):
    """Photo par rotate -> flip -> zoom/pan se chaukor (square) crop -> brightness/contrast. Return PIL image (size x size)."""
    from PIL import Image, ImageOps, ImageEnhance, ImageDraw
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    if flip:
        im = ImageOps.mirror(im)
    deg = (rot + ang) % 360
    if deg:
        im = im.rotate(-deg, expand=True, resample=Image.BICUBIC, fillcolor=(255, 255, 255))   # + = seedha (clockwise)
    w, h = im.size
    side = max(8.0, min(w, h) / (float(pct) / 100.0))      # 100% = poori photo, >100% = zoom in, <100% = safed kinara
    if side > min(w, h):                                    # photo chhoti karni ho to safed canvas par rakho
        W, H = int(max(w, side)) + 1, int(max(h, side)) + 1
        cv = Image.new("RGB", (W, H), (255, 255, 255))
        cv.paste(im, ((W - w) // 2, (H - h) // 2))
        im, w, h = cv, W, H
    cx = w / 2 + (px / 100.0) * (w - side) / 2
    cy = h / 2 + (py / 100.0) * (h - side) / 2
    box = (int(round(cx - side / 2)), int(round(cy - side / 2)), int(round(cx + side / 2)), int(round(cy + side / 2)))
    im = im.crop(box).resize((size, size), Image.LANCZOS)
    if br != 1.0:
        im = ImageEnhance.Brightness(im).enhance(br)
    if ct != 1.0:
        im = ImageEnhance.Contrast(im).enhance(ct)
    if grid:
        d = ImageDraw.Draw(im, "RGBA")
        for k in (1, 2):
            d.line([(size * k / 3, 0), (size * k / 3, size)], fill=(255, 255, 255, 140), width=1)
            d.line([(0, size * k / 3), (size, size * k / 3)], fill=(255, 255, 255, 140), width=1)
        d.rectangle([0, 0, size - 1, size - 1], outline=(201, 162, 75, 255), width=3)
    return im

def _p2ed_step(k, d):
    st.session_state[k + "rot"] = (st.session_state.get(k + "rot", 0) + d) % 360

def _p2ed_flip(k):
    st.session_state[k + "flip"] = not st.session_state.get(k + "flip", False)

def _p2ed_reset(k):
    for n, v in _P2ED_DEF.items():
        st.session_state[k + n] = v

_P2ED_CSS = """<style>
[class*="st-key-p2edstp"]{display:flex;justify-content:center;margin-bottom:6px;}
[class*="st-key-p2edstp"] button{border-radius:50%;width:40px;height:40px;min-height:40px;padding:0;
  background:linear-gradient(135deg,#6E1F2F,#4F111C);border:1.5px solid #C9A24B;box-shadow:0 2px 6px rgba(79,17,28,.35);
  transition:transform .12s ease,background .12s ease;}
[class*="st-key-p2edstp"] button p{font-size:24px;font-weight:700;line-height:1;color:#E9C989;margin:0;}
[class*="st-key-p2edstp"] button:hover{transform:scale(1.1);background:linear-gradient(135deg,#E9C989,#C9A24B);border-color:#4F111C;}
[class*="st-key-p2edstp"] button:hover p{color:#4F111C;}
[class*="st-key-p2edstp"] button:active{transform:scale(.94);}
[class*="st-key-p2edcard"] [data-testid="stNumberInputStepUp"],[class*="st-key-p2edcard"] [data-testid="stNumberInputStepDown"]{display:none;}
[class*="st-key-p2edcard"] input{text-align:center;font-size:24px;font-weight:800;color:#4F111C;}
.p2ed-chip{display:inline-block;padding:3px 14px;border-radius:20px;font-size:13px;font-weight:700;color:var(--c);
  background:color-mix(in srgb,var(--c) 14%,transparent);border:1px solid var(--c);margin:2px 0 6px 0;}
[class*="st-key-p2edq_"] button{border-radius:20px;min-height:32px;padding:0 6px;border:1px solid #C9A24B;}
[class*="st-key-p2edq_"] button p{font-size:13px;font-weight:700;}
</style>"""

def _p2ed_nudge(key, d, lo, hi):
    v = st.session_state.get(key, lo) + d
    st.session_state[key] = round(min(hi, max(lo, v)), 2) if isinstance(d, float) else int(min(hi, max(lo, v)))

def _p2ed_slider(k, name, label, lo, hi, step, nudge, help=None):
    """Slider ke dono taraf gol  −  /  +  button (ek-ek step ke liye)."""
    c1, c2, c3 = st.columns([1, 8, 1], vertical_alignment="bottom")
    c1.button("−", key=f"p2edstp_{k}{name}_m", on_click=_p2ed_nudge, args=(k + name, -nudge, lo, hi), help="Kam karein")
    c2.slider(label, lo, hi, step=step, key=k + name, help=help)
    c3.button("+", key=f"p2edstp_{k}{name}_p", on_click=_p2ed_nudge, args=(k + name, nudge, lo, hi), help="Badhayein")

def _p2ed_set(key, val):
    st.session_state[key] = val

def _p2ed_card(k, name, title, lo, hi, step, nudge, chip, presets):
    """Photo Size jaisa card: bada number box, dono taraf gol −/+, status chip aur quick buttons."""
    ss = st.session_state
    with st.container(border=True, key=f"p2edcard_{k}{name}"):
        st.markdown(f"**{title}**")
        col, txt = chip(int(ss[k + name]))
        n1, n2, n3 = st.columns([1, 3, 1], vertical_alignment="center")
        n1.button("−", key=f"p2edstp_{k}{name}_m", on_click=_p2ed_nudge, args=(k + name, -nudge, lo, hi), help="Kam karein")
        n2.number_input(title, lo, hi, step=step, key=k + name, label_visibility="collapsed")
        n3.button("+", key=f"p2edstp_{k}{name}_p", on_click=_p2ed_nudge, args=(k + name, nudge, lo, hi), help="Badhayein")
        st.markdown(f"<div style='text-align:center'><span class='p2ed-chip' style='--c:{col}'>● {txt}</span></div>", unsafe_allow_html=True)
        for c, (lbl, val) in zip(st.columns(len(presets)), presets):
            c.button(lbl, key=f"p2edq_{k}{name}{val}", use_container_width=True, on_click=_p2ed_set, args=(k + name, val))

def _p2ph_editor(data, pp, ver_key, tag):
    """Photo editor (full width). Save par photo pp par likhi jati hai aur Master DB ke 'Student Photo' column me darj hoti hai."""
    ss = st.session_state
    k = f"p2ed_{abs(hash((pp, tag, len(data), data[:64])))}_"
    for n, v in _P2ED_DEF.items():
        ss.setdefault(k + n, v)
    st.markdown(_P2ED_CSS, unsafe_allow_html=True)
    st.markdown("<div class='upd-banner'><div class='h'>✂️ Photo Edit</div>"
                "<div class='d'><b>Zoom</b> aur <b>Left-Right / Up-Down</b> se chehra square frame me set karein (frame me 3x3 guide lines hain). "
                "<b>Rotate</b> se photo ghumayein. Theek lage to <b>Save</b> dabayein.</div></div>", unsafe_allow_html=True)
    ctl, prev = st.columns([3, 2], gap="large")
    with ctl:
        b1, b2, b3, b4 = st.columns(4)
        b1.button("⟲ 90°", key=k + "b1", use_container_width=True, on_click=_p2ed_step, args=(k, -90), help="Ulta (left) ghumayein")
        b2.button("⟳ 90°", key=k + "b2", use_container_width=True, on_click=_p2ed_step, args=(k, 90), help="Seedha (right) ghumayein")
        b3.button("↔ Flip", key=k + "b3", use_container_width=True, on_click=_p2ed_flip, args=(k,), help="Aaina (mirror)")
        b4.button("🔄 Reset", key=k + "b4", use_container_width=True, on_click=_p2ed_reset, args=(k,))
        def _sgn(v, unit=""):
            return f"{'+' if v > 0 else ''}{v}{unit}"
        _G, _Y, _R = "#2E7D32", "#C9A24B", "#C0566B"
        t_sz, t_pos, t_rot, t_lt = st.tabs(["📏 Size", "↔ Position", "📐 Seedha", "☀️ Roshni"])
        with t_sz:
            _p2ed_card(k, "pct", "📏 Photo Size (%)", 50, 400, 5, 10,
                       lambda v: (_G, f"Normal · {v}%") if v == 100 else (_Y, f"Bada (zoom in) · {v}%") if v > 100 else (_R, f"Chhota (safed kinara) · {v}%"),
                       [("75%", 75), ("100%", 100), ("150%", 150), ("200%", 200)])
        with t_pos:
            _p2ed_card(k, "px", "⬅️➡️ Left – Right", -100, 100, 1, 5,
                       lambda v: (_G, "Beech me · 0") if v == 0 else (_Y, f"Right ➡ · {_sgn(v)}") if v > 0 else (_Y, f"⬅ Left · {_sgn(v)}"),
                       [("⬅ Left", -50), ("Beech", 0), ("Right ➡", 50)])
            _p2ed_card(k, "py", "⬆️⬇️ Up – Down", -100, 100, 1, 5,
                       lambda v: (_G, "Beech me · 0") if v == 0 else (_Y, f"⬇ Neeche · {_sgn(v)}") if v > 0 else (_Y, f"⬆ Upar · {_sgn(v)}"),
                       [("⬆ Upar", -50), ("Chehra", -30), ("Beech", 0), ("⬇ Neeche", 50)])
        with t_rot:
            _p2ed_card(k, "ang", "📐 Seedha karein (degree)", -45, 45, 1, 1,
                       lambda v: (_G, "Seedha · 0°") if v == 0 else (_Y, f"⟳ Right tilt · {_sgn(v)}°") if v > 0 else (_Y, f"⟲ Left tilt · {_sgn(v)}°"),
                       [("−10°", -10), ("−5°", -5), ("0°", 0), ("+5°", 5), ("+10°", 10)])
        with t_lt:
            _p2ed_card(k, "br", "☀️ Brightness (%)", 50, 160, 5, 5,
                       lambda v: (_G, f"Normal · {v}%") if v == 100 else (_Y, f"Zyada roshan · {v}%") if v > 100 else (_R, f"Kam roshan · {v}%"),
                       [("80%", 80), ("100%", 100), ("120%", 120)])
            _p2ed_card(k, "ct", "◐ Contrast (%)", 50, 160, 5, 5,
                       lambda v: (_G, f"Normal · {v}%") if v == 100 else (_Y, f"Zyada · {v}%") if v > 100 else (_R, f"Kam · {v}%"),
                       [("80%", 80), ("100%", 100), ("120%", 120)])
    args = tuple(ss[k + n] for n in ("rot", "flip", "ang", "pct", "px", "py"))
    args += (ss[k + "br"] / 100.0, ss[k + "ct"] / 100.0)
    try:
        pv = _p2ed_render(data, *args, size=360, grid=True)
    except Exception as e:
        st.error(f"Photo kholne me samasya: {e}")
        return
    with prev:
        st.image(pv, width=300, caption="Preview (final photo aisi dikhegi)")
        if st.button("💾 Edit ki hui photo save karein", type="primary", use_container_width=True, key=k + "save"):
            try:
                fin = _p2ed_render(data, *args, size=360, grid=False)
                os.makedirs(STUDENT_PHOTO_DIR, exist_ok=True)
                fin.save(pp, "JPEG", quality=90)
                student_photo_set_ref(pp, os.path.basename(pp))
                ss[ver_key] = ss.get(ver_key, 0) + 1
                ss["p2ph_del_msg"] = "✅ Edit ki hui photo save ho gayi — P1 list / form me dikhegi."
                st.rerun()
            except Exception as e:
                st.error(f"Photo save nahi hui: {e}")

# ---------- 📷 P2: Student Photo Update (Master Database ke "Student Photo" column me bhi darj hoti hai) ----------
def _p1_render_photo_tab():
    st.markdown("#### 📷 Student Photo Update")
    st.caption("Yahan se student ki photo lagayein / badlein / hatayein. Photo Master Database ke 'Student Photo' column me darj hoti hai — "
               "P1 list, P1 form aur P15 grid me S.No. ke baad wahi photo dikhti hai. Photo na ho to Institute logo dikhta hai.")
    db = with_current_year(load_live_data().reset_index(drop=True))
    if db.empty:
        st.info("Master Database abhi khali hai.")
        return
    key_cols = [c for c in ("Admission Application Number", "Application Number", "Unique ID", "Roll No.") if c in db.columns]
    srch_cols = [c for c in ("Student Name", "Father Name", "Mobile Number", "Enrollment No.") if c in db.columns] + key_cols
    hay = db[srch_cols].astype(str).agg(" ".join, axis=1).str.casefold()
    def _fopts(col):
        return sorted({_upd_n(v) for v in db[col] if _upd_n(v)}, key=_p1_nat_key) if col in db.columns else []
    fy, fs, fc = st.columns(3)
    sel_y = fy.selectbox("📅 Year (Admission Year)", ["All"] + _fopts("Admission Year"), key="p2ph_year")
    sel_s = fs.selectbox("🎓 Class / Subject", ["All"] + _fopts("Subject"), key="p2ph_sub")
    sel_c = fc.selectbox("📚 Current Year", ["All"] + _fopts("Current Year"), key="p2ph_cur")
    q = st.text_input("🔎 Student khojein", key="p2ph_q", placeholder="Naam, Application No., Roll No., Mobile ... kuch bhi likhein")
    mask = pd.Series(True, index=db.index)
    for _col, _v in (("Admission Year", sel_y), ("Subject", sel_s), ("Current Year", sel_c)):
        if _v != "All" and _col in db.columns:
            mask &= db[_col].map(_upd_n) == _v
    for w in [w for w in str(q or "").casefold().split() if w]:
        mask &= hay.str.contains(w, regex=False, na=False)
    cand = db[mask].head(200)
    if cand.empty:
        st.info("Is search se koi student nahi mila.")
    else:
        if len(db[mask]) > 200:
            st.caption("Pehle 200 match yahan chunne ke liye hain — search aur specific karein.")
        def _lbl(i):
            r = cand.loc[i]
            parts = [str(r.get("Student Name", "")).strip() or "(naam nahi)"]
            if str(r.get("Father Name", "")).strip(): parts.append("S/o D/o " + str(r["Father Name"]).strip())
            _ap = next((str(r[c]).strip() for c in key_cols if str(r[c]).strip()), "")
            if _ap: parts.append("ID: " + _ap)
            return " | ".join(parts)
        pick = st.selectbox("Student chunein", list(cand.index), format_func=_lbl, key="p2ph_pick")
        rec = db.loc[pick]
        _pp = p1f_photo_path(rec)
        _vk = f"p2ph_ver_{_pp}"
        c_img, c_up = st.columns([1, 3])
        with c_up:
            _up = st.file_uploader("📷 Photo lagayein / badlein (JPG, PNG)", type=["jpg", "jpeg", "png", "webp"],
                                   key=f"p2ph_up_{_pp}_{st.session_state.get(_vk, 0)}")
            _edit_src = None
            if _up is not None:
                _edit_src = (_up.getvalue(), "new")
                if st.button("⚡ Bina edit seedha save (automatic square crop)", key=f"p2ph_quick_{_pp}"):
                    try:
                        p1f_photo_save(_up.getvalue(), _pp)
                        student_photo_set_ref(_pp, os.path.basename(_pp))
                        st.session_state[_vk] = st.session_state.get(_vk, 0) + 1
                        st.session_state["p2ph_del_msg"] = "✅ Photo save ho gayi."
                        st.rerun()
                    except Exception as e:
                        st.error(f"Photo save nahi hui: {e}")
            elif student_photo_file(rec):
                if st.toggle("✂️ Maujooda photo edit karein (crop / rotate)", key=f"p2ph_edtog_{_pp}"):
                    try:
                        with open(student_photo_file(rec), "rb") as _fh:
                            _edit_src = (_fh.read(), "old")
                    except Exception as e:
                        st.error(f"Photo padh nahi paye: {e}")
            if student_photo_file(rec) and st.button("🗑️ Photo hatayein (is student ki)", key=f"p2ph_del_{_pp}"):
                student_photo_delete([rec])
                st.session_state[_vk] = st.session_state.get(_vk, 0) + 1
                st.session_state["p2ph_del_msg"] = "✅ Is student ki photo hata di gayi (same Enrollment No. wale students ki bhi)."
                st.rerun()
            _dm = st.session_state.pop("p2ph_del_msg", None)
            if _dm:
                st.success(_dm)
        with c_img:
            _pf = student_photo_file(rec)
            if _pf:
                st.image(_pf, width=140, caption="Abhi ki photo")
            elif _institute_logo_file():
                st.image(_institute_logo_file(), width=140, caption="Photo nahi — Institute logo")
            else:
                st.caption("Photo nahi lagi.")
        if _edit_src:
            _p2ph_editor(_edit_src[0], _pp, _vk, _edit_src[1])

    with st.expander("🗑️ Bulk photo hatayein — kai students ki photo ek saath", expanded=False):
        _has = [i for i in db.index if student_photo_file(db.loc[i])]
        st.caption(f"Abhi {len(_has)} students ki photo lagi hai.")
        _mode = st.selectbox("Kiski photo hatani hai?", ["Chune hue students ki", "Sabhi students ki photo"], key="p2ph_bulk_del_mode")
        def _dl(i):
            r = db.loc[i]
            _ap = next((str(r[c]).strip() for c in key_cols if str(r[c]).strip()), "")
            return " | ".join([str(r.get("Student Name", "")).strip() or "(naam nahi)"] + ([f"ID: {_ap}"] if _ap else []))
        _sel = []
        _reset_del = st.session_state.pop("p2ph_bulk_del_reset", False)
        if _reset_del:
            st.session_state["p2ph_bulk_del_sel"] = []          # hatayi gayi photo wale students list se bhi saaf (widget se PEHLE)
            st.session_state["p2ph_bulk_del_ok_sel"] = "No"
        if _mode == "Chune hue students ki":
            _sel = st.multiselect("Students chunein (jinki photo hatani hai):", _has, format_func=_dl, key="p2ph_bulk_del_sel")
            _targets = _sel
        else:
            _targets = _has
            st.warning(f"⚠️ Sabhi {len(_has)} students ki photo hat jayegi.")
        _ok = (st.selectbox("Pakka hatani hai?", ["No", "Yes"], key="p2ph_bulk_del_ok_sel") == "Yes") if _targets else False
        if st.button("🗑️ Photo hatayein", type="primary", key="p2ph_bulk_del_btn", disabled=not (_targets and _ok)):
            _n = student_photo_delete([db.loc[i] for i in _targets])
            st.session_state["p2ph_bulk_del_reset"] = True
            st.session_state["p2ph_del_msg"] = f"✅ {len(_targets)} students ki photo hata di gayi ({_n} file)."
            st.rerun()

    with st.expander("📦 Bulk photo upload — file ka naam = Application No. / Unique ID / Roll No.", expanded=False):
        st.caption("Jaise: 2025001.jpg ya 2025001.png — file ke naam se student pehchana jata hai.")
        _bv = st.session_state.get("p2ph_bulk_ver", 0)
        files = st.file_uploader("Photos chunein (kai ek saath)", type=["jpg", "jpeg", "png", "webp"],
                                 accept_multiple_files=True, key=f"p2ph_bulk_{_bv}")
        if files and st.button("💾 Sab photos save karein", type="primary", key="p2ph_bulk_save"):
            keyser = {c: db[c].astype(str).str.strip() for c in key_cols}
            ok, miss = 0, []
            for f in files:
                stem = os.path.splitext(f.name)[0].strip()
                m = pd.Series(False, index=db.index)
                if stem:
                    for ser in keyser.values():
                        m |= (ser == stem)
                if not m.any():
                    miss.append(f.name)
                    continue
                try:
                    p1f_photo_save(f.getvalue(), p1f_photo_path(db[m].iloc[0]))
                    ok += 1
                except Exception as e:
                    miss.append(f"{f.name} ({e})")
            student_photo_sync_from_folder()      # sab ke naam Master DB column me ek saath
            st.session_state["p2ph_bulk_ver"] = _bv + 1
            st.session_state["p2ph_bulk_msg"] = (ok, miss)
            st.rerun()
        _msg = st.session_state.pop("p2ph_bulk_msg", None)
        if _msg:
            st.success(f"✅ {_msg[0]} photos save ho gayi.")
            if _msg[1]:
                st.warning("Ye files kisi student se match nahi hui / save nahi hui: " + ", ".join(_msg[1][:30]))


# ==========================================================
# 🗓️ P14: CL / OL Application (Leave application banana, register, status, print)
# ==========================================================
P14_FILE = "leave_applications.csv"
P14_SETTINGS_FILE = "p14_settings.json"
P14_COLS = ["App No.", "Application Date", "Applicant Name", "Gender", "Designation", "Department", "Leave Type",
            "From Date", "To Date", "Days", "Reason", "Address During Leave", "Status", "Remark", "Created At"]
P14_STATUS = ["Pending", "Approved", "Rejected"]
P14_GENDERS = ["पुरुष", "स्त्री", "अन्य"]

def _p14_settings():
    d = {"ol_label": "Other Leave",
         "institute": "Institute of Law, Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)",
         "authority": "प्राचार्य महोदय"}
    try:
        with open(P14_SETTINGS_FILE, "r", encoding="utf-8") as fh:
            d.update({k: v for k, v in json.load(fh).items() if k in d and str(v).strip()})
    except Exception:
        pass
    d["institute"] = _college_full_name(d["institute"])
    return d

def _p14_save_settings(d):
    with open(P14_SETTINGS_FILE, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)

P14_LISTS_FILE = "p14_lists.json"
_P14_NEW = "➕ Naya jodein (type karein)"
_P14_NONE = "— chunein —"

def _p14_store():
    """Saved data (sirf Naam / Designation / Department / Kaaran): {names, desigs, depts, reasons, people[{name,desig,dept}]}."""
    out = {"names": [], "desigs": [], "depts": [], "reasons": [], "people": []}
    try:
        with open(P14_LISTS_FILE, "r", encoding="utf-8") as fh:
            _j = json.load(fh)
        for k in ("names", "desigs", "depts", "reasons"):
            out[k] = [str(x).strip() for x in _j.get(k, []) if str(x).strip()]
        out["people"] = [p for p in _j.get("people", []) if isinstance(p, dict) and str(p.get("name", "")).strip()]
    except Exception:
        pass
    return out

def _p14_store_save(d):
    with open(P14_LISTS_FILE, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)

def _p14_lists(df=None):
    """Scroll lists: saved data + (purane records ho to unse bhi)."""
    out = _p14_store()
    out.pop("people", None)
    if df is not None and not df.empty:
        for k, c in (("names", "Applicant Name"), ("desigs", "Designation"), ("depts", "Department"), ("reasons", "Reason")):
            out[k] += [str(x).strip() for x in df[c].tolist() if str(x).strip()]
    return {k: sorted(dict.fromkeys(v), key=lambda x: x.casefold()) for k, v in out.items()}

def _p14_add_to_lists(name, desig, dept, reason="", gender=""):
    cur = _p14_store()
    for k, v in (("names", name), ("desigs", desig), ("depts", dept), ("reasons", reason)):
        v = str(v).strip()
        if v and v not in cur[k]:
            cur[k].append(v)
    if str(name).strip():
        cur["people"] = [p for p in cur["people"] if p.get("name") != str(name).strip()] + \
                        [{"name": str(name).strip(), "desig": str(desig).strip(), "dept": str(dept).strip(), "gender": str(gender).strip()}]
    _p14_store_save(cur)

def _p14_pick(col, label, key, options, placeholder=""):
    """Scroll list (saved options) + 'Naya jodein' — naya chunne par type karne ka box aata hai. Value return karta hai."""
    opts = [_P14_NONE] + list(options) + [_P14_NEW]
    sel = col.selectbox(label, opts, key=key + "_sel")
    if sel == _P14_NEW:
        return col.text_input("✍️ Naya likhein", key=key + "_new", placeholder=placeholder).strip()
    return "" if sel == _P14_NONE else sel

def _p14_load():
    try:
        df = pd.read_csv(P14_FILE, dtype=str, encoding="utf-8-sig").fillna("")
    except Exception:
        df = pd.DataFrame(columns=P14_COLS)
    for c in P14_COLS:
        if c not in df.columns:
            df[c] = ""
    return df[P14_COLS].copy()

def _p14_save(df):
    df[P14_COLS].to_csv(P14_FILE, index=False, encoding="utf-8-sig")

def _p14_leave_name(code, cfg):
    return "Casual Leave (CL)" if str(code).upper() == "CL" else f"{cfg['ol_label']} (OL)"

def _p14_dmy(s):
    t = pd.to_datetime(s, errors="coerce")
    return t.strftime("%d-%m-%Y") if pd.notna(t) else str(s)

def _p14_cl_letter_html(rec, cfg):
    """CL (आकस्मिक अवकाश) ka Hindi application — Word wale format jaisa: double border, 'प्रति,' se 'भवदीय' tak."""
    esc = _html_escape_lib.escape
    _d = lambda x: (lambda t: t.strftime("%d/%m/%Y") if pd.notna(t) else str(x))(pd.to_datetime(x, errors="coerce"))
    one_day = str(rec["From Date"]) == str(rec["To Date"])
    fr, to = _d(rec["From Date"]), _d(rec["To Date"])
    on_dt = f"दिनांक <b>{fr}</b> को" if one_day else f"दिनांक <b>{fr}</b> से <b>{to}</b> तक"
    of_dt = f"दिनांक <b>{fr}</b> का" if one_day else f"दिनांक <b>{fr}</b> से <b>{to}</b> तक ({esc(rec['Days'])} दिन) का"
    name = esc(rec["Applicant Name"])
    _g = str(rec.get("Gender", "")).strip()
    rahunga = "रहूँगी" if _g == "स्त्री" else ("रहूँगा/रहूँगी" if _g == "अन्य" else "रहूँगा")
    bhavdiya = "भवदीया" if _g == "स्त्री" else ("भवदीय/भवदीया" if _g == "अन्य" else "भवदीय")
    desig = str(rec["Designation"]).strip() or "अतिथि विद्वान"
    reason = str(rec["Reason"]).strip()
    why = f"{esc(reason)} के" if reason else "अतिआवश्यक कार्य होने"
    sig2 = esc(desig) + (f" ({esc(rec['Department'])})" if str(rec["Department"]).strip() else "")
    css = ("*{box-sizing:border-box}body{font-family:'Noto Sans Devanagari','Nirmala UI',Mangal,Arial,sans-serif;color:#111;background:#fff;margin:0;padding:8px}"
           ".bar{text-align:center;margin-bottom:8px}.bar button{padding:9px 28px;border:0;border-radius:24px;background:#5A1422;color:#fff;font-size:15px;font-weight:700;cursor:pointer}"
           ".pg{max-width:780px;margin:0 auto;border:3px double #333;padding:14mm 12mm;min-height:150mm;font-size:16px;line-height:1.9}"
           ".ad{margin-left:34px}.sb{margin:12px 0}.sg{display:flex;justify-content:space-between;margin-top:42px}.sg .r{text-align:left}"
           "p{margin:8px 0;text-align:justify}"
           "@page{size:A4 portrait;margin:10mm}@media print{.bar{display:none}body{padding:0}.pg{max-width:none}}")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>"
            "<div class='bar'><button type='button' onclick='window.print()'>🖨️ Print / PDF</button></div><div class='pg'>"
            f"<div>प्रति,</div><div class='ad'>{esc(cfg['authority'])}<br>शा.के.आर.जी. महाविद्यालय<br>ग्वालियर, मध्यप्रदेश</div>"
            "<div class='sb'>विषय :- आकस्मिक अवकाश स्वीकृत करने बावत्।</div>"
            "<div>महोदय,</div>"
            f"<p>उपरोक्त विषयान्तर्गत निवेदन है कि मैं (<b>{name}</b>) महाविद्यालय के विधि संस्थान में {esc(desig)} के रूप में कार्यरत हूँ। "
            f"{on_dt} {why} कारण मैं कार्यालय में उपस्थित होने में असमर्थ हूँ।</p>"
            f"<p>अतः माननीय प्राचार्य महोदय से विनम्रतापूर्वक निवेदन है कि मुझे {of_dt} आकस्मिक अवकाश प्रदान करने की कृपा करें। "
            f"इस कार्य हेतु मैं आपका आभारी {rahunga}।</p><p>धन्यवाद</p>"
            f"<div class='sg'><div>स्थान: ग्वालियर<br>दिनांक: {_d(rec['Application Date'])}</div>"
            f"<div class='r'>{bhavdiya}<br><b>{name}</b><br>{sig2}</div></div>"
            "</div></body></html>")

def _p14_letter_html(rec, cfg):
    """A4 par chhapne layak Hindi application (Principal ke naam) + anushansa / aadesh ka box."""
    esc = _html_escape_lib.escape
    if str(rec["Leave Type"]).upper() == "CL":
        return _p14_cl_letter_html(rec, cfg)
    lname = _p14_leave_name(rec["Leave Type"], cfg)
    _g = str(rec.get("Gender", "")).strip()
    bhavdiya = "भवदीया" if _g == "स्त्री" else ("भवदीय" if _g == "पुरुष" else "भवदीय / भवदीया")
    dept = f", {esc(rec['Department'])}" if str(rec["Department"]).strip() else ""
    addr = (f"<p>अवकाश अवधि में मेरा पता / संपर्क: {esc(rec['Address During Leave'])}</p>"
            if str(rec["Address During Leave"]).strip() else "")
    one_day = str(rec["From Date"]) == str(rec["To Date"])
    period = (f"दिनांक <b>{_p14_dmy(rec['From Date'])}</b>" if one_day else
              f"दिनांक <b>{_p14_dmy(rec['From Date'])}</b> से <b>{_p14_dmy(rec['To Date'])}</b> तक")
    css = ("*{box-sizing:border-box}body{font-family:'Noto Sans Devanagari','Nirmala UI',Arial,sans-serif;color:#111;background:#fff;margin:0;padding:8px}"
           ".bar{text-align:center;margin-bottom:8px}.bar button{padding:9px 28px;border:0;border-radius:24px;background:#5A1422;color:#fff;font-size:15px;font-weight:700;cursor:pointer}"
           ".pg{max-width:780px;margin:0 auto;border:1px solid #bbb;padding:18mm 16mm;min-height:270mm;position:relative;font-size:16px;line-height:1.75}"
           ".in{text-align:center;font-weight:800;font-size:19px;color:#5A1422}.ref{display:flex;justify-content:space-between;font-size:14px;margin:6px 0 14px}"
           ".sb{font-weight:700;margin:14px 0 10px}.sg{margin-top:36px;margin-left:55%;text-align:left;font-weight:600}"
           ".bx{position:absolute;left:16mm;right:16mm;bottom:14mm;border:1px solid #000;padding:8px 12px;font-size:14px;line-height:1.6}"
           ".bx .r{display:flex;justify-content:space-between;margin-top:26px;font-weight:600}"
           "@page{size:A4 portrait;margin:10mm}@media print{.bar{display:none}body{padding:0}.pg{border:0;max-width:none;min-height:272mm;padding:10mm 8mm}.bx{left:8mm;right:8mm;bottom:8mm}}")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{css}</style></head><body>"
            "<div class='bar'><button type='button' onclick='window.print()'>🖨️ Print / PDF</button></div><div class='pg'>"
            f"<div class='in'>{esc(cfg['institute'])}</div>"
            f"<div class='ref'><span>आवेदन क्र.: {esc(rec['App No.'])}</span><span>दिनांक: {_p14_dmy(rec['Application Date'])}</span></div>"
            f"<p>सेवा में,<br>{esc(cfg['authority'])},<br>{esc(cfg['institute'])}.</p>"
            f"<div class='sb'>विषय: {esc(lname)} हेतु आवेदन।</div>"
            f"<p>महोदय / महोदया,<br>सविनय निवेदन है कि मुझे {period} (कुल <b>{esc(rec['Days'])}</b> दिन) का <b>{esc(lname)}</b> प्रदान करने की कृपा करें।</p>"
            f"<p>कारण: {esc(rec['Reason'])}</p>{addr}<p>अतः आपसे निवेदन है कि उक्त अवकाश स्वीकृत करने की कृपा करें।</p>"
            f"<div class='sg'>{bhavdiya},<br><br>{esc(rec['Applicant Name'])}<br>{esc(rec['Designation'])}{dept}</div>"
            "<div class='bx'><b>कार्यालयीन टीप</b><br>अनुशंसा (विभागाध्यक्ष): ..........................................................<br>"
            "आदेश: &nbsp;स्वीकृत / अस्वीकृत &nbsp;&nbsp;&nbsp; दिनांक: ....................."
            "<div class='r'><span>विभागाध्यक्ष</span><span>लिपिक / प्रभारी</span><span>प्राचार्य</span></div></div>"
            "</div></body></html>")

def render_p14_leave():
    cfg = _p14_settings()
    df = _p14_load()
    st.header(f"🗓️ {get_panel_title('P14')}")
    tabs = st.tabs(["📝 Naya Application", "📋 Record", "⚙️ Settings"])
    _pl = _p14_lists(df)

    # ---------- 1. Naya application ----------
    with tabs[0]:
        c1, cg, c2, c3 = st.columns([2, 1, 2, 2])
        def _p14_autofill():   # naam chunte hi uski pichhli designation / department chun do
            _n = st.session_state.get("p14_name_sel")
            _m = [p for p in _p14_store()["people"] if p.get("name") == _n]
            if _n and _m:
                if _m[-1].get("gender") in P14_GENDERS: st.session_state["p14_gender"] = _m[-1]["gender"]
                if _m[-1].get("desig") in _pl["desigs"]: st.session_state["p14_desig_sel"] = _m[-1]["desig"]
                if _m[-1].get("dept") in _pl["depts"]: st.session_state["p14_dept_sel"] = _m[-1]["dept"]
        _nopts = [_P14_NONE] + _pl["names"] + [_P14_NEW]
        _nsel = c1.selectbox("👤 Applicant ka naam", _nopts, key="p14_name_sel", on_change=_p14_autofill)
        name = (c1.text_input("✍️ Naya likhein", key="p14_name_new").strip() if _nsel == _P14_NEW
                else ("" if _nsel == _P14_NONE else _nsel))
        gender = cg.selectbox("⚧ Gender", P14_GENDERS, key="p14_gender")
        desig = _p14_pick(c2, "🏷️ Designation", "p14_desig", _pl["desigs"], "Jaise: अतिथि विद्वान")
        dept = _p14_pick(c3, "🏛️ Department / Subject", "p14_dept", _pl["depts"], "Jaise: विधि")
        d1, d2, d3, d4 = st.columns(4)
        ltype = d1.selectbox("Leave Type", ["CL", "OL"], format_func=lambda c: _p14_leave_name(c, cfg), key="p14_type")
        f_dt = d2.date_input("📅 From Date", value=pd.Timestamp.now().date(), key="p14_from", format="DD/MM/YYYY")
        t_dt = d3.date_input("📅 To Date", value=pd.Timestamp.now().date(), key="p14_to", format="DD/MM/YYYY")
        a_dt = d4.date_input("🗒️ Application Date", value=pd.Timestamp.now().date(), key="p14_adate", format="DD/MM/YYYY")
        days = (t_dt - f_dt).days + 1
        if days < 1:
            st.error("To Date, From Date se pehle nahi ho sakti.")
        else:
            st.caption(f"Kul din: **{days}**")
        _rsel = st.selectbox("✍️ Avkash ka kaaran", [_P14_NONE] + _pl["reasons"] + [_P14_NEW], key="p14_reason_sel")
        reason = (st.text_area("✍️ Naya kaaran likhein", key="p14_reason_new", height=90).strip() if _rsel == _P14_NEW
                  else ("" if _rsel == _P14_NONE else _rsel))
        addr = st.text_input("📍 Avkash avadhi me pata / sampark (optional)", key="p14_addr")
        st.caption("💾 Save karne par sirf Naam, Designation, Department/Subject aur Kaaran yaad rakhe jaate hain (dates / poori application save nahi hoti).")
        if st.button("💾 Naam / Designation / Department / Kaaran save karein aur Application banayein", type="primary", key="p14_save_btn"):
            if not name.strip():
                st.error("Applicant ka naam likhein.")
            elif days < 1:
                st.error("Dates sahi karein.")
            elif not reason.strip():
                st.error("Avkash ka kaaran likhein.")
            else:
                _p14_add_to_lists(name, desig, dept, reason, gender)
                st.session_state["p14_last_rec"] = {
                    "App No.": "", "Application Date": a_dt.isoformat(), "Applicant Name": name.strip(), "Gender": gender,
                    "Designation": desig.strip(), "Department": dept.strip(), "Leave Type": ltype,
                    "From Date": f_dt.isoformat(), "To Date": t_dt.isoformat(), "Days": str(days),
                    "Reason": reason.strip(), "Address During Leave": addr.strip(), "Status": "", "Remark": "", "Created At": ""}
                st.rerun()
        _lr = st.session_state.get("p14_last_rec")
        if _lr:
            st.success("✅ Naam / Designation / Department / Kaaran save ho gaye. Application neeche taiyaar hai (print kar lein).")
            components.html(_p14_letter_html(pd.Series(_lr), cfg), height=1100, scrolling=True)


    # ---------- 2. Register ----------
    with tabs[1]:
        _st = _p14_store()
        st.markdown("##### 💾 Saved Record (sirf Naam / Designation / Department / Kaaran)")
        if _st["people"]:
            st.dataframe(pd.DataFrame([{"Naam": p.get("name", ""), "Designation": p.get("desig", ""),
                                        "Department / Subject": p.get("dept", "")} for p in _st["people"]]),
                         use_container_width=True, hide_index=True)
        else:
            st.caption("Abhi koi naam save nahi hai.")
        if _st["reasons"]:
            st.markdown("**Avkash ke kaaran:** " + " • ".join(_st["reasons"]))
        _kinds = {"Naam": "names", "Designation": "desigs", "Department / Subject": "depts", "Avkash ka kaaran": "reasons"}
        if any(_st[k] for k in _kinds.values()):
            with st.expander("🗑️ Saved data me se hatayein", expanded=False):
                _dk = st.selectbox("Kya hatana hai?", list(_kinds), key="p14_rec_del_kind")
                _dv = st.selectbox("Chunein", _st[_kinds[_dk]] or ["—"], key="p14_rec_del_val")
                if confirm_select("Delete ki pushti chunein:", key="p14_rec_del_ok") and st.button("🗑️ Hata do", key="p14_rec_del_btn"):
                    _st[_kinds[_dk]] = [x for x in _st[_kinds[_dk]] if x != _dv]
                    if _dk == "Naam":
                        _st["people"] = [p for p in _st["people"] if p.get("name") != _dv]
                    _p14_store_save(_st)
                    st.rerun()
        if not df.empty:
            st.markdown("---")
            st.markdown("##### 📋 Purane saved applications")
        if not df.empty:
            f1, f2, f3 = st.columns(3)
            ft = f1.selectbox("Leave Type", ["All", "CL", "OL"], key="p14_f_type")
            fs = f2.selectbox("Status", ["All"] + P14_STATUS, key="p14_f_status")
            fq = f3.text_input("🔎 Naam / App No.", key="p14_f_q")
            v = df.copy()
            if ft != "All": v = v[v["Leave Type"] == ft]
            if fs != "All": v = v[v["Status"] == fs]
            if fq.strip(): v = v[(v["Applicant Name"] + " " + v["App No."]).str.casefold().str.contains(fq.strip().casefold(), regex=False)]
            show = v.copy()
            for c in ("Application Date", "From Date", "To Date"):
                show[c] = show[c].map(_p14_dmy)
            st.dataframe(show.drop(columns=["Created At"]), use_container_width=True, hide_index=True)
            st.download_button("⬇️ Register CSV", df.to_csv(index=False).encode("utf-8-sig"),
                               file_name="leave_applications.csv", mime="text/csv", key="p14_dl_csv")

            st.markdown("##### 🔧 Ek application chunein (print / status / delete)")
            if v.empty:
                st.info("Is filter me koi application nahi.")
            else:
                pick = st.selectbox("Application", list(v["App No."]), key="p14_pick",
                                    format_func=lambda a: " | ".join([a, v.loc[v["App No."] == a, "Applicant Name"].iloc[0],
                                                                      v.loc[v["App No."] == a, "Leave Type"].iloc[0]]))
                rec = df[df["App No."] == pick].iloc[0]
                s1, s2 = st.columns([1, 2])
                new_status = s1.selectbox("Status", P14_STATUS, index=P14_STATUS.index(rec["Status"]) if rec["Status"] in P14_STATUS else 0,
                                          key=f"p14_status_{pick}")
                new_remark = s2.text_input("Remark", value=rec["Remark"], key=f"p14_remark_{pick}")
                if st.button("💾 Status save karein", key=f"p14_status_save_{pick}"):
                    df.loc[df["App No."] == pick, ["Status", "Remark"]] = [new_status, new_remark.strip()]
                    _p14_save(df)
                    st.success("Status update ho gaya.")
                    st.rerun()
                with st.expander("🖨️ Application dekhein / Print", expanded=False):
                    components.html(_p14_letter_html(rec, cfg), height=1100, scrolling=True)
                if confirm_select("Delete ki pushti chunein:", key=f"p14_del_ok_{pick}") and st.button("🗑️ Ye application delete karein", key=f"p14_del_{pick}"):
                    _p14_save(df[df["App No."] != pick])
                    st.session_state.pop("p14_last", None)
                    st.rerun()

            st.markdown("##### 📊 Saal-wise Summary (sirf Approved)")
            ap = df[df["Status"] == "Approved"].copy()
            if ap.empty:
                st.caption("Abhi koi Approved application nahi.")
            else:
                ap["Year"] = pd.to_datetime(ap["From Date"], errors="coerce").dt.year.astype("Int64").astype(str)
                ap["Days"] = pd.to_numeric(ap["Days"], errors="coerce").fillna(0).astype(int)
                yr = st.selectbox("Saal", sorted(ap["Year"].unique(), reverse=True), key="p14_sum_year")
                piv = ap[ap["Year"] == yr].pivot_table(index="Applicant Name", columns="Leave Type", values="Days", aggfunc="sum", fill_value=0)
                for c in ("CL", "OL"):
                    if c not in piv.columns: piv[c] = 0
                piv = piv[["CL", "OL"]]
                piv["Total"] = piv.sum(axis=1)
                st.dataframe(piv.reset_index(), use_container_width=True, hide_index=True)

    # ---------- 3. Settings ----------
    with tabs[2]:
        st.caption("Application me aane wale naam / line yahan se badlein.")
        ol = st.text_input("OL ka poora naam (CL = Casual Leave)", value=cfg["ol_label"], key="p14_set_ol")
        inst = st.text_input("Institute ka naam (application ke upar)", value=cfg["institute"], key="p14_set_inst")
        auth = st.text_input("Kisko sambodhit (Sewa me)", value=cfg["authority"], key="p14_set_auth")
        if st.button("💾 Settings save karein", key="p14_set_save"):
            _p14_save_settings({"ol_label": ol.strip() or cfg["ol_label"], "institute": inst.strip() or cfg["institute"],
                                "authority": auth.strip() or cfg["authority"]})
            st.success("Settings save ho gayi.")
            st.rerun()


# ==========================================================
# 📊 P9: Exam Result (apni alag marks entry — P7 / P8 ke record se koi lena-dena nahi)
# ==========================================================
P9_FILE = "p9_results.csv"
P9_CFG_FILE = "p9_config.json"
P9_BASE = ["Roll No.", "Student Name", "Father Name"]

def _p9_cfg():
    d = {"institute": "Institute of Law, Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)",
         "exam": "", "course": "", "session": "",
         "subjects": [{"Subject": f"Paper {i}", "Max Marks": 100, "Pass Marks": 33} for i in range(1, 5)],
         "grades": [{"Min %": 90, "Grade": "O"}, {"Min %": 80, "Grade": "A+"}, {"Min %": 70, "Grade": "A"},
                    {"Min %": 60, "Grade": "B+"}, {"Min %": 50, "Grade": "B"}, {"Min %": 40, "Grade": "C"},
                    {"Min %": 0, "Grade": "D"}],
         "first": 60, "second": 48, "locked": False}
    try:
        with open(P9_CFG_FILE, "r", encoding="utf-8") as fh:
            j = json.load(fh)
        d.update({k: v for k, v in j.items() if k in d})
    except Exception:
        pass
    d["institute"] = _college_full_name(d["institute"])
    return d

def _p9_save_cfg(d):
    with open(P9_CFG_FILE, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=2)

def _p9_cols(cfg):
    return P9_BASE + [s["Subject"] for s in cfg["subjects"]] + ["Remark"]

def _p9_load(cfg):
    try:
        df = pd.read_csv(P9_FILE, dtype=str, encoding="utf-8-sig").fillna("")
    except Exception:
        df = pd.DataFrame(columns=_p9_cols(cfg))
    for c in _p9_cols(cfg):
        if c not in df.columns:
            df[c] = ""
    return df[_p9_cols(cfg)].copy().reset_index(drop=True)

def _p9_parse(v):
    t = str(v).strip().upper()
    if t == "":
        return ("blank", None)
    if t in ("AB", "A", "ABS", "ABSENT"):
        return ("ab", None)
    try:
        x = float(t)
        if x < 0 or x != x:
            return ("bad", None)
        return ("num", x)
    except ValueError:
        return ("bad", None)

def _p9_fmt(x):
    return str(int(x)) if float(x) == int(x) else f"{x:.2f}".rstrip("0").rstrip(".")

def _p9_grade(pct, cfg):
    for g in sorted(cfg["grades"], key=lambda g: -float(g["Min %"])):
        if pct >= float(g["Min %"]):
            return str(g["Grade"])
    return ""

def _p9_compute(df, cfg):
    """Saved marks se: Total, Max, %, Grade, Result (Pass/Fail/Absent/Incomplete/Check), Division, Rank."""
    subs = [s["Subject"] for s in cfg["subjects"]]
    maxm = {s["Subject"]: float(s["Max Marks"]) for s in cfg["subjects"]}
    passm = {s["Subject"]: float(s["Pass Marks"]) for s in cfg["subjects"]}
    max_total = sum(maxm.values())
    rows, totals = [], []
    for i, r in df.iterrows():
        total, n_ab, n_blank, n_bad, failed = 0.0, 0, 0, 0, False
        cells = []
        for s in subs:
            kind, x = _p9_parse(r[s])
            if kind == "num":
                total += x
                failed = failed or x < passm[s]
                cells.append(_p9_fmt(x))
            elif kind == "ab":
                n_ab += 1; failed = True; cells.append("AB")
            elif kind == "blank":
                n_blank += 1; cells.append("")
            else:
                n_bad += 1; cells.append(str(r[s]))
        if n_bad: res = "Check"
        elif n_blank: res = "Incomplete"
        elif n_ab == len(subs): res = "Absent"
        elif failed: res = "Fail"
        else: res = "Pass"
        pct = (total / max_total * 100) if (max_total > 0 and res in ("Pass", "Fail")) else None
        grade = {"Pass": _p9_grade(pct, cfg) if pct is not None else "", "Fail": "F", "Absent": "AB"}.get(res, "")
        div = ""
        if res == "Pass":
            div = "First" if pct >= float(cfg["first"]) else ("Second" if pct >= float(cfg["second"]) else "Third")
        row = {"S. No.": i + 1}
        for c, v in zip(P9_BASE, [r["Roll No."], r["Student Name"], r["Father Name"]]):
            row[c] = v
        row.update(dict(zip(subs, cells)))
        row.update({"Total": _p9_fmt(total) if res in ("Pass", "Fail") else "", "Max": _p9_fmt(max_total),
                    "Percentage": f"{pct:.2f}" if pct is not None else "", "Grade": grade, "Result": res,
                    "Division": div, "Rank": "", "Remark": r["Remark"]})
        rows.append(row)
        totals.append(total if res == "Pass" else None)
    out = pd.DataFrame(rows)
    if not out.empty:
        s = pd.Series(totals, dtype="float64")
        rk = s.rank(method="min", ascending=False)
        out["Rank"] = [str(int(x)) if pd.notna(x) else "" for x in rk]
    return out

def _p9_summary(res):
    if res.empty:
        return {"students": 0, "appeared": 0, "pass": 0, "fail": 0, "absent": 0, "pending": 0, "pass_pct": "-", "topper": "-"}
    n_pass = int((res["Result"] == "Pass").sum()); n_fail = int((res["Result"] == "Fail").sum())
    app = n_pass + n_fail
    top = res[res["Rank"] == "1"]
    return {"students": len(res), "appeared": app, "pass": n_pass, "fail": n_fail,
            "absent": int((res["Result"] == "Absent").sum()),
            "pending": int(res["Result"].isin(["Incomplete", "Check"]).sum()),
            "pass_pct": f"{n_pass / app * 100:.2f}%" if app else "-",
            "topper": ", ".join(top["Student Name"].tolist()) if not top.empty else "-"}

def _p9_list_cols(cfg, show_remark):
    return (["S. No.", "Roll No.", "Student Name", "Father Name"] + [s["Subject"] for s in cfg["subjects"]] +
            ["Total", "Percentage", "Grade", "Result", "Division", "Rank"] + (["Remark"] if show_remark else []))

def _p9_excel(res, cfg, show_remark):
    buf = io.BytesIO()
    cols = _p9_list_cols(cfg, show_remark)
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        res[cols].to_excel(w, index=False, sheet_name="Result", startrow=4)
        ws = w.sheets["Result"]
        from openpyxl.styles import Font
        ws["A1"] = cfg["institute"]; ws["A1"].font = Font(bold=True, size=13)
        ws["A2"] = cfg["exam"] or "Examination Result"; ws["A2"].font = Font(bold=True)
        ws["A3"] = " | ".join(x for x in (cfg["course"], cfg["session"]) if str(x).strip())
        for c in ws[5]:
            c.font = Font(bold=True)
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(34, max(8, max(len(str(c.value or "")) for c in col[4:]) + 2))
    return buf.getvalue()

_P9_CSS = ("*{box-sizing:border-box}body{font-family:'Noto Sans Devanagari','Nirmala UI',Arial,sans-serif;color:#111;background:#fff;margin:0;padding:8px}"
           ".bar{text-align:center;margin-bottom:8px}.bar button{padding:9px 28px;border:0;border-radius:24px;background:#5A1422;color:#fff;font-size:15px;font-weight:700;cursor:pointer}"
           ".ttl{text-align:center;font-weight:800;color:#5A1422}.sub{text-align:center;font-weight:600;margin:2px 0}"
           "table{border-collapse:collapse;width:100%;margin-top:10px}th,td{border:1px solid #333;padding:4px 6px;font-size:13px;text-align:center}"
           "th{background:#f1e6e8}td.l{text-align:left}.sm{margin-top:10px;font-size:13px}.sig{display:flex;justify-content:space-between;margin-top:46px;font-weight:600}"
           ".pg{page-break-after:always;max-width:780px;margin:0 auto 14px;border:3px double #333;padding:12mm;min-height:130mm;font-size:15px;line-height:1.8}.pg:last-child{page-break-after:auto}"
           ".f{color:#b00020;font-weight:700}")

def _p9_list_html(res, cfg, show_remark, summ):
    esc = _html_escape_lib.escape
    cols = _p9_list_cols(cfg, show_remark)
    head = "".join(f"<th>{esc(c)}</th>" for c in cols)
    body = ""
    for _, r in res.iterrows():
        tds = "".join(f"<td class='{'l' if c in ('Student Name', 'Father Name', 'Remark') else ('f' if r['Result'] == 'Fail' and c == 'Result' else '')}'>{esc(str(r[c]))}</td>" for c in cols)
        body += f"<tr>{tds}</tr>"
    sm = (f"कुल: {summ['students']} &nbsp;|&nbsp; उपस्थित: {summ['appeared']} &nbsp;|&nbsp; Pass: {summ['pass']} &nbsp;|&nbsp; Fail: {summ['fail']} "
          f"&nbsp;|&nbsp; Absent: {summ['absent']} &nbsp;|&nbsp; Pass %: {summ['pass_pct']} &nbsp;|&nbsp; Topper: {esc(summ['topper'])}")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{_P9_CSS}@page{{size:A4 landscape;margin:8mm}}@media print{{.bar{{display:none}}body{{padding:0}}}}</style></head><body>"
            "<div class='bar'><button type='button' onclick='window.print()'>🖨️ Print / PDF</button></div>"
            f"<div class='ttl' style='font-size:18px'>{esc(cfg['institute'])}</div><div class='sub'>{esc(cfg['exam'] or 'Examination Result')}</div>"
            f"<div class='sub'>{esc(' | '.join(x for x in (cfg['course'], cfg['session']) if str(x).strip()))}</div>"
            f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table><div class='sm'>{sm}</div>"
            "<div class='sig'><span>तैयार करने वाले</span><span>परीक्षा प्रभारी</span><span>प्राचार्य</span></div></body></html>")

def _p9_marksheet_html(rows, cfg):
    esc = _html_escape_lib.escape
    pages = ""
    for r in rows:
        trs = ""
        for n, s in enumerate(cfg["subjects"], 1):
            v = str(r[s["Subject"]]); kind, x = _p9_parse(v)
            st_ = "Absent" if kind == "ab" else ("" if kind != "num" else ("Fail" if x < float(s["Pass Marks"]) else "Pass"))
            trs += (f"<tr><td>{n}</td><td class='l'>{esc(s['Subject'])}</td><td>{_p9_fmt(float(s['Max Marks']))}</td>"
                    f"<td>{_p9_fmt(float(s['Pass Marks']))}</td><td><b>{esc(v)}</b></td><td class='{'f' if st_ in ('Fail', 'Absent') else ''}'>{st_}</td></tr>")
        pages += ("<div class='pg'>"
                  f"<div class='ttl' style='font-size:17px'>{esc(cfg['institute'])}</div><div class='sub'>{esc(cfg['exam'] or 'Examination')} — परिणाम पत्रक / Marksheet</div>"
                  f"<div class='sub'>{esc(' | '.join(x for x in (cfg['course'], cfg['session']) if str(x).strip()))}</div>"
                  f"<p style='margin-top:14px'>Roll No.: <b>{esc(r['Roll No.'])}</b><br>Student Name: <b>{esc(r['Student Name'])}</b><br>Father's Name: <b>{esc(r['Father Name'])}</b></p>"
                  f"<table><thead><tr><th>S.No.</th><th>Subject</th><th>Max</th><th>Pass</th><th>Obtained</th><th>Status</th></tr></thead><tbody>{trs}</tbody></table>"
                  f"<p class='sm'>Total: <b>{esc(r['Total'])} / {esc(r['Max'])}</b> &nbsp;|&nbsp; Percentage: <b>{esc(r['Percentage'])}</b> &nbsp;|&nbsp; Grade: <b>{esc(r['Grade'])}</b><br>"
                  f"Result: <b>{esc(r['Result'])}</b> &nbsp;|&nbsp; Division: <b>{esc(r['Division'] or '—')}</b> &nbsp;|&nbsp; Rank: <b>{esc(r['Rank'] or '—')}</b></p>"
                  "<div class='sig'><span>तैयार करने वाले</span><span>परीक्षा प्रभारी</span><span>प्राचार्य</span></div></div>")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{_P9_CSS}@page{{size:A4 portrait;margin:10mm}}@media print{{.bar{{display:none}}body{{padding:0}}.pg{{border:2px solid #333;margin:0 auto}}}}</style></head><body>"
            "<div class='bar'><button type='button' onclick='window.print()'>🖨️ Print / PDF</button></div>" + pages + "</body></html>")

def _p9_validate_and_clean(ed, cfg):
    """Editor ke rows ko saaf karo. Return (clean_df, errors)."""
    subs = [s["Subject"] for s in cfg["subjects"]]
    maxm = {s["Subject"]: float(s["Max Marks"]) for s in cfg["subjects"]}
    ed = ed.fillna("").astype(str).apply(lambda col: col.str.strip())
    ed = ed[~(ed == "").all(axis=1)].reset_index(drop=True)
    errs, seen = [], {}
    for i, r in ed.iterrows():
        tag = f"S. No. {i + 1} ({r['Student Name'] or r['Roll No.'] or '?'})"
        if not r["Student Name"]:
            errs.append(f"{tag}: Student Name likhein")
        if r["Roll No."]:
            if r["Roll No."] in seen:
                errs.append(f"{tag}: Roll No. {r['Roll No.']} dobara aaya (S. No. {seen[r['Roll No.']]} par bhi hai)")
            seen[r["Roll No."]] = i + 1
        for s in subs:
            kind, x = _p9_parse(r[s])
            if kind == "bad":
                errs.append(f"{tag}: {s} — sirf number ya AB likhein")
            elif kind == "num":
                if x > maxm[s]:
                    errs.append(f"{tag}: {s} — {_p9_fmt(x)} > max {_p9_fmt(maxm[s])}")
                else:
                    ed.at[i, s] = _p9_fmt(x)
            elif kind == "ab":
                ed.at[i, s] = "AB"
    return ed, errs

# ----------------------------------------------------------
# 📁 P9 (File Upload mode): taiyaar Result file (Excel / CSV) upload karke list banana
#    Columns: S.No., Applicant ID, Roll No., Enroll No., Student Name, Father Name, Mother Name,
#             Caste, Mob No., OBT/TOT, PER/AGPA, Result
# ----------------------------------------------------------
P9U_FILE = "p9_upload.csv"
P9U_COLS = ["Applicant ID", "Roll No.", "Enroll No.", "Student Name", "Father Name", "Mother Name",
            "Caste", "Mob No.", "OBT/TOT", "PER/AGPA", "Result", "Remark"]
_P9U_ALIAS = {
    "applicantid": "Applicant ID", "applicationid": "Applicant ID", "applicationno": "Applicant ID", "applicantno": "Applicant ID",
    "rollno": "Roll No.", "rollnumber": "Roll No.", "roll": "Roll No.",
    "enrollno": "Enroll No.", "enrollmentno": "Enroll No.", "enrollmentnumber": "Enroll No.", "enrolno": "Enroll No.", "enrollmentid": "Enroll No.",
    "studentname": "Student Name", "name": "Student Name", "candidatename": "Student Name", "nameofstudent": "Student Name",
    "fathername": "Father Name", "fathersname": "Father Name",
    "mothername": "Mother Name", "mothersname": "Mother Name",
    "caste": "Caste", "category": "Caste",
    "mobno": "Mob No.", "mobileno": "Mob No.", "mobile": "Mob No.", "mobilenumber": "Mob No.", "contactno": "Mob No.",
    "obttot": "OBT/TOT", "obtmarks": "OBT/TOT", "obttotal": "OBT/TOT",
    "peragpa": "PER/AGPA", "per": "PER/AGPA", "percentage": "PER/AGPA", "agpa": "PER/AGPA",
    "result": "Result", "status": "Result",
    "remark": "Remark", "remarks": "Remark",
}

def _p9u_norm(x):
    return re.sub(r"[^a-z0-9]", "", str(x).lower())

def _p9u_clean_df(df):
    df = df.fillna("").astype(str).apply(lambda c: c.str.strip())
    for c in ("Applicant ID", "Roll No.", "Enroll No.", "Mob No."):
        df[c] = df[c].str.replace(r"^(\d+)\.0$", r"\1", regex=True)
    df = df[~(df == "").all(axis=1)]
    return df.reset_index(drop=True)

def _p9u_read(upl):
    """Uploaded Excel/CSV se Student list nikalo (title rows ho to bhi header row khud dhundh leta hai)."""
    nm = str(getattr(upl, "name", "")).lower()
    if nm.endswith(".csv"):
        raw = pd.read_csv(upl, header=None, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    else:
        raw = pd.read_excel(upl, header=None, dtype=str, engine="openpyxl" if nm.endswith((".xlsx", ".xlsm")) else None)
    raw = raw.fillna("")
    hdr = None
    for i in range(min(30, len(raw))):
        hits = {_P9U_ALIAS[_p9u_norm(c)] for c in raw.iloc[i] if _p9u_norm(c) in _P9U_ALIAS}
        if "Student Name" in hits and len(hits) >= 3:
            hdr = i
            break
    if hdr is None:
        return None, "File me 'Student Name' wali header row nahi mili. Columns: Applicant ID, Roll No., Enroll No., Student Name, Father Name, Mother Name, Caste, Mob No., OBT/TOT, PER/AGPA, Result."
    colmap = {}
    for j, c in enumerate(raw.iloc[hdr]):
        t = _P9U_ALIAS.get(_p9u_norm(c))
        if t and t not in colmap.values():
            colmap[j] = t
    body = raw.iloc[hdr + 1:, list(colmap.keys())].copy()
    body.columns = [colmap[j] for j in colmap.keys()]
    for c in P9U_COLS:
        if c not in body.columns:
            body[c] = ""
    body = _p9u_clean_df(body[P9U_COLS])
    body = body[body["Student Name"] != ""].reset_index(drop=True)
    return body, ""

def _p9u_load():
    try:
        df = pd.read_csv(P9U_FILE, dtype=str, encoding="utf-8-sig").fillna("")
    except Exception:
        df = pd.DataFrame(columns=P9U_COLS)
    for c in P9U_COLS:
        if c not in df.columns:
            df[c] = ""
    return df[P9U_COLS].copy().reset_index(drop=True)

def _p9u_num(v):
    m = re.match(r"\s*([0-9]+(?:\.[0-9]+)?)", str(v))
    return float(m.group(1)) if m else None

def _p9u_is_pass(v):
    t = str(v).strip().casefold()
    return t.startswith("pass") or t in ("p", "उत्तीर्ण")

P9U_SHOW = ["S. No.", "Applicant ID", "Roll No.", "Enroll No.", "Student Name", "Father Name", "Mother Name",
            "Caste", "Mob No.", "OBT/TOT", "PER/AGPA", "Result", "Division", "Rank"]

def _p9u_compute(df, cfg):
    out = df.copy().reset_index(drop=True)
    out.insert(0, "S. No.", range(1, len(out) + 1))
    if out.empty:
        out["Division"] = ""; out["Rank"] = ""
        return out
    passm = out["Result"].map(_p9u_is_pass)
    obt = out["OBT/TOT"].map(_p9u_num).where(passm)
    rk = obt.rank(method="min", ascending=False)
    out["Rank"] = [str(int(x)) if pd.notna(x) else "" for x in rk]
    first, second = float(cfg["first"]), float(cfg["second"])
    def _div(p, ok):
        x = _p9u_num(p)
        if not ok or x is None or x <= 10:      # <=10 ho to AGPA maana jata hai, Division nahi nikalta
            return ""
        return "First" if x >= first else ("Second" if x >= second else "Third")
    out["Division"] = [_div(p, ok) for p, ok in zip(out["PER/AGPA"], passm)]
    return out

def _p9u_summary(res):
    n = len(res)
    if n == 0:
        return {"n": 0, "pass": 0, "pass_pct": "-", "by": "-", "topper": "-"}
    n_pass = int(res["Result"].map(_p9u_is_pass).sum())
    vc = res["Result"].replace("", "(khaali)").str.strip().str.title().value_counts()
    top = res[res["Rank"] == "1"]
    return {"n": n, "pass": n_pass, "pass_pct": f"{n_pass / n * 100:.2f}%",
            "by": " | ".join(f"{k}: {v}" for k, v in vc.items()),
            "topper": ", ".join(top["Student Name"].tolist()) if not top.empty else "-"}

def _p9u_excel(v, cfg, show_remark):
    cols = P9U_SHOW + (["Remark"] if show_remark else [])
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        v[cols].to_excel(w, index=False, sheet_name="Result", startrow=4)
        ws = w.sheets["Result"]
        from openpyxl.styles import Font
        ws["A1"] = cfg["institute"]; ws["A1"].font = Font(bold=True, size=13)
        ws["A2"] = cfg["exam"] or "Examination Result"; ws["A2"].font = Font(bold=True)
        ws["A3"] = " | ".join(x for x in (cfg["course"], cfg["session"]) if str(x).strip())
        for c in ws[5]:
            c.font = Font(bold=True)
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(34, max(8, max(len(str(c.value or "")) for c in col[4:]) + 2))
    return buf.getvalue()

def _p9u_html(v, cfg, show_remark, sm):
    esc = _html_escape_lib.escape
    cols = P9U_SHOW + (["Remark"] if show_remark else [])
    head = "".join(f"<th>{esc(c)}</th>" for c in cols)
    body = "".join("<tr>" + "".join(f"<td class='{'l' if c in ('Student Name', 'Father Name', 'Mother Name', 'Remark') else ''}'>{esc(str(r[c]))}</td>" for c in cols) + "</tr>"
                   for _, r in v.iterrows())
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{_P9_CSS}@page{{size:A4 landscape;margin:8mm}}@media print{{.bar{{display:none}}body{{padding:0}}}}</style></head><body>"
            "<div class='bar'><button type='button' onclick='window.print()'>🖨️ Print / PDF</button></div>"
            f"<div class='ttl' style='font-size:18px'>{esc(cfg['institute'])}</div><div class='sub'>{esc(cfg['exam'] or 'Examination Result')}</div>"
            f"<div class='sub'>{esc(' | '.join(x for x in (cfg['course'], cfg['session']) if str(x).strip()))}</div>"
            f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
            f"<div class='sm'>कुल: {sm['n']} &nbsp;|&nbsp; Pass: {sm['pass']} &nbsp;|&nbsp; Pass %: {sm['pass_pct']} &nbsp;|&nbsp; {esc(sm['by'])}</div>"
            "<div class='sig'><span>तैयार करने वाले</span><span>परीक्षा प्रभारी</span><span>प्राचार्य</span></div></body></html>")

def _p9u_render(cfg, locked):
    ss = st.session_state
    ver = ss.get("p9u_ver", 0)
    df = _p9u_load()
    t1, t2 = st.tabs(["📁 File Upload / Entry", "📊 Result List"])
    with t1:
        st.caption("Taiyaar Result file (Excel / CSV) upload karein. Columns: **Applicant ID, Roll No., Enroll No., Student Name, Father Name, Mother Name, Caste, Mob No., OBT/TOT, PER/AGPA, Result**. S. No. apne-aap lagta hai; file me title / khaali rows ho to bhi chalega.")
        if not locked:
            upl = st.file_uploader("📤 Result file chunein", type=["xlsx", "xlsm", "xls", "csv"], key=f"p9u_file_{ver}")
            mode = st.radio("Import ka tareeka", ["Purani list hatakar nayi list banayein", "Purani list me jodein"], horizontal=True, key="p9u_mode")
            if upl is not None and st.button("⬆️ File se import karein", type="primary", key="p9u_import"):
                try:
                    new, err = _p9u_read(upl)
                except Exception as e:
                    new, err = None, f"File padhne me samasya: {e}"
                if new is None:
                    st.error("❌ " + err)
                elif new.empty:
                    st.warning("File me koi student nahi mila.")
                else:
                    out = new if mode.startswith("Purani list hatakar") else pd.concat([df, new], ignore_index=True)
                    out[P9U_COLS].to_csv(P9U_FILE, index=False, encoding="utf-8-sig")
                    ss["p9u_ver"] = ver + 1
                    ss["p9u_flash"] = f"✅ {len(new)} students import ho gaye (ab list me kul {len(out)})."
                    st.rerun()
        if ss.get("p9u_flash"):
            st.success(ss.pop("p9u_flash"))
        base = df if not df.empty else pd.DataFrame([[""] * len(df.columns)] * 5, columns=df.columns)
        ed = st.data_editor(base, use_container_width=True, hide_index=True, disabled=locked,
                            num_rows="fixed" if locked else "dynamic", key=f"p9u_editor_{ver}")
        if not locked:
            b1, b2 = st.columns(2)
            if b1.button("💾 Save list", type="primary", key="p9u_save", use_container_width=True):
                clean = _p9u_clean_df(ed)
                if (clean["Student Name"] == "").any():
                    st.error("❌ Har row me Student Name likhein (naam ke bina row save nahi hogi).")
                else:
                    clean[P9U_COLS].to_csv(P9U_FILE, index=False, encoding="utf-8-sig")
                    ss["p9u_ver"] = ver + 1
                    ss["p9u_flash"] = f"✅ {len(clean)} students save ho gaye."
                    st.rerun()
            with b2:
                _c = confirm_select("Poori list hatane ki pushti chunein:", key="p9u_del_conf_sel")
                if st.button("🗑️ Poori list hatayein", key="p9u_del", disabled=not _c, use_container_width=True):
                    try:
                        os.remove(P9U_FILE)
                    except Exception:
                        pass
                    ss["p9u_ver"] = ver + 1
                    st.rerun()
    res = _p9u_compute(df, cfg)
    with t2:
        if res.empty:
            st.info("Abhi list khaali hai. Pehle file upload karke import karein.")
        else:
            sm = _p9u_summary(res)
            m = st.columns(3)
            m[0].metric("Kul students", sm["n"]); m[1].metric("Pass", sm["pass"]); m[2].metric("Pass %", sm["pass_pct"])
            st.caption(f"Result: {sm['by']} &nbsp;|&nbsp; 🏆 Topper: **{sm['topper']}**")
            f1, f2, f3 = st.columns([3, 2, 2])
            q = f1.text_input("🔎 Search (naam / roll no. / enroll no.)", key="p9u_q").strip().casefold()
            fr = f2.selectbox("Result", ["All"] + sorted(set(res["Result"].replace("", "(khaali)"))), key="p9u_fres")
            so = f3.selectbox("Sort", ["Entry order", "Rank"], key="p9u_sort")
            show_remark = st.checkbox("📝 Remark print / Excel me dikhayein", key="p9u_show_remark")
            v = res.copy()
            if q:
                v = v[(v["Student Name"] + " " + v["Roll No."] + " " + v["Enroll No."]).str.casefold().str.contains(q, regex=False)]
            if fr != "All":
                v = v[v["Result"].replace("", "(khaali)") == fr]
            if so == "Rank":
                v = v.assign(_k=v["Rank"].apply(lambda x: int(x) if x else 10 ** 9)).sort_values(["_k", "S. No."]).drop(columns="_k")
            st.dataframe(v[P9U_SHOW + ["Remark"]], use_container_width=True, hide_index=True)
            d1, d2 = st.columns(2)
            d1.download_button("📥 Excel (.xlsx) Download", data=_p9u_excel(v, cfg, show_remark),
                               file_name=f"exam_result_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               key="p9u_dl", use_container_width=True)
            if d2.button("🖨️ Print / PDF list banayein", key="p9u_print_btn", use_container_width=True):
                ss["p9u_print"] = True
            if ss.get("p9u_print"):
                components.html(_p9u_html(v, cfg, show_remark, sm), height=800, scrolling=True)
            st.caption("ℹ️ Rank sirf Pass students ko (OBT ke hisaab se) milta hai. Division tab nikalta hai jab PER/AGPA percentage ho (10 se zyada); AGPA hone par Division khaali rehta hai. Division ke % (First / Second) paper-wise mode ki Settings me badle ja sakte hain.")


def render_p9_result():
    cfg = _p9_cfg()
    ss = st.session_state
    st.header(f"📊 {get_panel_title('P9')}")
    locked = bool(cfg.get("locked"))
    lk1, lk2 = st.columns([1, 3])
    if lk1.button("🔓 Unlock list" if locked else "🔒 Lock list", key="p9_lock_btn", use_container_width=True):
        cfg["locked"] = not locked
        _p9_save_cfg(cfg)
        st.rerun()
    lk2.caption("🔒 Lock hone par marks / naam edit aur delete band rehte hain." if locked else "Lock karne par list edit / delete nahi ho sakegi.")
    _src = st.radio("Data kahan se?", ["📁 Result file upload (Excel / CSV)", "✍️ Paper-wise marks entry"], horizontal=True, key="p9_src")
    if _src.startswith("📁"):
        _p9u_render(cfg, locked)
        return
    tabs = st.tabs(["✍️ Marks Entry", "📊 Result List", "🧾 Marksheet", "⚙️ Settings"])
    df = _p9_load(cfg)
    ver = ss.get("p9_ver", 0)

    # ---------- 1. Marks entry ----------
    with tabs[0]:
        st.caption("Student ka Roll No., naam, Father ka naam aur har paper ke marks likhein (absent ho to **AB**). Excel se copy-paste bhi kar sakte hain. Total, %, Grade, Result, Division aur Rank apne-aap bante hain.")
        base = df if not df.empty else pd.DataFrame([[""] * len(df.columns)] * 5, columns=df.columns)
        colcfg = {s["Subject"]: st.column_config.TextColumn(f"{s['Subject']} (/{_p9_fmt(float(s['Max Marks']))})", help="Number ya AB") for s in cfg["subjects"]}
        ed = st.data_editor(base, use_container_width=True, hide_index=True, disabled=locked,
                            num_rows="fixed" if locked else "dynamic", column_config=colcfg, key=f"p9_editor_{ver}")
        if not locked:
            sv1, sv2 = st.columns([2, 2])
            if sv1.button("💾 Save marks", type="primary", key="p9_save_btn", use_container_width=True):
                clean, errs = _p9_validate_and_clean(ed, cfg)
                if errs:
                    for e in errs:
                        st.error("❌ " + e)
                    st.warning("ऊपर की गलतियाँ ठीक करके दोबारा Save दबाएँ (अभी कुछ सेव नहीं हुआ)।")
                else:
                    clean[_p9_cols(cfg)].to_csv(P9_FILE, index=False, encoding="utf-8-sig")
                    ss["p9_ver"] = ver + 1
                    ss["p9_flash"] = f"✅ {len(clean)} students ke marks save ho gaye."
                    st.rerun()
            with sv2:
                _conf = confirm_select("Saara result data hatane ki pushti chunein:", key="p9_del_conf_sel")
                if st.button("🗑️ Saara data hatayein", key="p9_del_btn", disabled=not _conf, use_container_width=True):
                    try:
                        os.remove(P9_FILE)
                    except Exception:
                        pass
                    ss["p9_ver"] = ver + 1
                    st.rerun()
        if ss.get("p9_flash"):
            st.success(ss.pop("p9_flash"))

    res = _p9_compute(df, cfg)

    # ---------- 2. Result list ----------
    with tabs[1]:
        if res.empty:
            st.info("Abhi koi marks save nahi hain. Pehle 'Marks Entry' tab me marks bharkar Save karein.")
        else:
            sm = _p9_summary(res)
            m = st.columns(6)
            for col, (lbl, val) in zip(m, [("Kul", sm["students"]), ("उपस्थित", sm["appeared"]), ("Pass", sm["pass"]),
                                           ("Fail", sm["fail"]), ("Absent", sm["absent"]), ("Pass %", sm["pass_pct"])]):
                col.metric(lbl, val)
            st.caption(f"🏆 Topper: **{sm['topper']}**" + (f" &nbsp;|&nbsp; ⚠️ {sm['pending']} student ke marks adhure / galat hain (Result me 'Incomplete' / 'Check')" if sm["pending"] else ""))
            f1, f2, f3 = st.columns([3, 2, 2])
            q = f1.text_input("🔎 Search (naam / roll no.)", key="p9_q").strip().casefold()
            fr = f2.selectbox("Result", ["All", "Pass", "Fail", "Absent", "Incomplete", "Check"], key="p9_fres")
            so = f3.selectbox("Sort", ["Entry order", "Rank"], key="p9_sort")
            show_remark = st.checkbox("📝 Remark print / Excel me dikhayein", key="p9_show_remark")
            v = res.copy()
            if q:
                v = v[(v["Student Name"] + " " + v["Roll No."] + " " + v["Father Name"]).str.casefold().str.contains(q, regex=False)]
            if fr != "All":
                v = v[v["Result"] == fr]
            if so == "Rank":
                v = v.assign(_k=v["Rank"].apply(lambda x: int(x) if x else 10 ** 9)).sort_values(["_k", "S. No."]).drop(columns="_k")
            st.dataframe(v[_p9_list_cols(cfg, True)], use_container_width=True, hide_index=True)
            d1, d2 = st.columns(2)
            d1.download_button("📥 Excel (.xlsx) Download", data=_p9_excel(v, cfg, show_remark),
                               file_name=f"exam_result_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                               key="p9_dl_xlsx", use_container_width=True)
            if d2.button("🖨️ Print / PDF list banayein", key="p9_print_btn", use_container_width=True):
                ss["p9_print_list"] = True
            if ss.get("p9_print_list"):
                components.html(_p9_list_html(v, cfg, show_remark, sm), height=800, scrolling=True)

    # ---------- 3. Marksheet ----------
    with tabs[2]:
        ok = res[res["Result"].isin(["Pass", "Fail", "Absent"])] if not res.empty else res
        if ok.empty:
            st.info("Marksheet ke liye kam se kam ek student ke poore marks save hone chahiye.")
        else:
            allm = st.checkbox("Sabhi students ki marksheet ek saath (print ke liye)", key="p9_ms_all")
            if allm:
                rows = [r for _, r in ok.iterrows()]
            else:
                lbl = {i: f"{r['Roll No.'] or '-'} | {r['Student Name']}" for i, r in ok.iterrows()}
                pick = st.selectbox("Student chunein", list(lbl.keys()), format_func=lambda i: lbl[i], key="p9_ms_pick")
                rows = [ok.loc[pick]]
            components.html(_p9_marksheet_html(rows, cfg), height=900, scrolling=True)

    # ---------- 4. Settings ----------
    with tabs[3]:
        cv = ss.get("p9_cfg_ver", 0)
        s1, s2 = st.columns(2)
        inst = s1.text_input("Institute", value=cfg["institute"], key=f"p9_inst_{cv}")
        exam = s2.text_input("Exam ka naam (jaise: LL.B. Semester I Examination 2026)", value=cfg["exam"], key=f"p9_exam_{cv}")
        s3, s4 = st.columns(2)
        course = s3.text_input("Class / Course", value=cfg["course"], key=f"p9_course_{cv}")
        session = s4.text_input("Session", value=cfg["session"], key=f"p9_session_{cv}")
        st.markdown("##### 📚 Papers (Subject, Max Marks, Pass Marks)")
        st.caption("⚠️ Paper ka naam badalne par us paper ke purane marks khaali ho jaate hain.")
        sub_ed = st.data_editor(pd.DataFrame(cfg["subjects"]), num_rows="dynamic", use_container_width=True, hide_index=True,
                                disabled=locked, key=f"p9_sub_ed_{cv}",
                                column_config={"Max Marks": st.column_config.NumberColumn(min_value=1, step=1),
                                               "Pass Marks": st.column_config.NumberColumn(min_value=0, step=1)})
        g1, g2 = st.columns(2)
        with g1:
            st.markdown("##### 🎖️ Grade (Minimum % → Grade)")
            gr_ed = st.data_editor(pd.DataFrame(cfg["grades"]), num_rows="dynamic", use_container_width=True, hide_index=True,
                                   key=f"p9_gr_ed_{cv}",
                                   column_config={"Min %": st.column_config.NumberColumn(min_value=0, max_value=100)})
        with g2:
            st.markdown("##### 🏅 Division (Minimum %)")
            first = st.number_input("First Division", 0, 100, int(cfg["first"]), key=f"p9_first_{cv}")
            second = st.number_input("Second Division", 0, 100, int(cfg["second"]), key=f"p9_second_{cv}")
            st.caption("Isse neeche (lekin Pass) = Third Division. Fail ya Absent ko Division / Rank nahi milta.")
        if st.button("💾 Settings save karein", type="primary", key="p9_cfg_save"):
            subs_new = [{"Subject": str(r["Subject"]).strip(), "Max Marks": float(r["Max Marks"]), "Pass Marks": float(r["Pass Marks"])}
                        for _, r in sub_ed.dropna(subset=["Subject", "Max Marks", "Pass Marks"]).iterrows() if str(r["Subject"]).strip()]
            gr_new = [{"Min %": float(r["Min %"]), "Grade": str(r["Grade"]).strip()}
                      for _, r in gr_ed.dropna(subset=["Min %", "Grade"]).iterrows() if str(r["Grade"]).strip()]
            names = [s["Subject"] for s in subs_new]
            if not subs_new:
                st.error("Kam se kam ek paper chahiye.")
            elif len(set(names)) != len(names):
                st.error("Paper ke naam alag-alag hone chahiye.")
            elif set(names) & set(P9_BASE + ["Remark", "Total", "Max", "Percentage", "Grade", "Result", "Division", "Rank", "S. No."]):
                st.error("Paper ka naam reserved hai (Roll No., Total, Result, Rank... jaise naam nahi chalenge).")
            elif any(s["Pass Marks"] > s["Max Marks"] for s in subs_new):
                st.error("Pass Marks, Max Marks se zyada nahi ho sakte.")
            elif not gr_new:
                st.error("Kam se kam ek Grade chahiye (Min % = 0 wala bhi rakhein).")
            elif second > first:
                st.error("Second Division %, First Division % se zyada nahi ho sakta.")
            else:
                cfg.update({"institute": inst.strip() or cfg["institute"], "exam": exam.strip(), "course": course.strip(),
                            "session": session.strip(), "subjects": subs_new, "grades": gr_new,
                            "first": first, "second": second})
                _p9_save_cfg(cfg)
                ss["p9_cfg_ver"] = cv + 1
                ss["p9_ver"] = ver + 1
                st.success("Settings save ho gayi.")
                st.rerun()


_P2_CSS = """
<style>
.p2-hero{position:relative;overflow:hidden;border-radius:22px;padding:24px 28px 20px;margin:4px 0 18px;color:#FFF6DC;
  background:radial-gradient(circle at 88% -20%,rgba(233,201,137,.38),transparent 46%),linear-gradient(125deg,#3B0A14 0%,#5A1422 55%,#7A2335 100%);
  border-bottom:5px solid #D4A84B;box-shadow:0 14px 34px rgba(59,10,20,.32);}
.p2-top{display:flex;align-items:center;gap:18px;flex-wrap:wrap;}
.p2-medal{width:68px;height:68px;border-radius:18px;flex:none;display:flex;align-items:center;justify-content:center;
  font:700 26px 'Newsreader',serif;color:#3B0A14;background:linear-gradient(145deg,#F6E2AE,#C9A24B);box-shadow:0 6px 16px rgba(0,0,0,.35);}
.p2-head{flex:1 1 260px;}
.p2-title{font:700 34px/1.12 'Newsreader',serif;color:#FFF6DC;}
.p2-sub{font-size:13.5px;color:rgba(255,246,220,.78);margin-top:3px;}
.p2-saved{font-size:12px;padding:8px 14px;border-radius:999px;background:rgba(255,255,255,.12);border:1px solid rgba(233,201,137,.45);}
.p2-stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-top:18px;}
.p2-stat{display:flex;align-items:center;gap:12px;padding:12px 14px;border-radius:14px;background:rgba(255,255,255,.09);border:1px solid rgba(233,201,137,.28);}
.p2-stat i{font-style:normal;font-size:24px;}
.p2-stat b{display:block;font:700 26px/1.05 'Newsreader',serif;color:#F6E2AE;}
.p2-stat span{font-size:12px;color:rgba(255,246,220,.75);}
/* kaam chunne wale bade tabs */
.st-key-p2_job [data-testid="stWidgetLabel"]{display:none;}
.st-key-p2_job [role="radiogroup"]{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;width:100%;}
.st-key-p2_job,.st-key-p2_job>div,.st-key-p2_list,.st-key-p2_list>div{width:100%!important;}
@media (max-width:720px){.st-key-p2_job [role="radiogroup"]{grid-template-columns:repeat(2,minmax(0,1fr));}}
.st-key-p2_job [role="radiogroup"] label,.st-key-p2_list [role="radiogroup"] label{margin:0!important;width:100%;cursor:pointer;
  background:#FBF6EA!important;border:1.5px solid #E6D3A6;border-radius:14px;padding:13px 14px!important;transition:transform .14s,box-shadow .14s,background .14s;}
.st-key-p2_job [role="radiogroup"] label{justify-content:center;}
.st-key-p2_job [role="radiogroup"] label:hover,.st-key-p2_list [role="radiogroup"] label:hover{transform:translateY(-2px);box-shadow:0 8px 18px rgba(90,20,34,.18);}
.st-key-p2_job label>div:first-child:not(:only-child),.st-key-p2_list label>div:first-child:not(:only-child),
.st-key-p2_job label div:has(+[data-testid="stMarkdownContainer"]),.st-key-p2_list label div:has(+[data-testid="stMarkdownContainer"]){display:none!important;}
.st-key-p2_job label>div:has([data-testid="stMarkdownContainer"]),.st-key-p2_list label>div:has([data-testid="stMarkdownContainer"]){display:flex!important;}
.st-key-p2_job [role="radiogroup"]>div,.st-key-p2_list [role="radiogroup"]>div{width:100%;display:flex;}
.st-key-p2_job label p{white-space:nowrap;}
.st-key-p2_job label p,.st-key-p2_list label p{color:#3B0A14!important;font-weight:700;font-size:14.5px;}
.st-key-p2_job label:has(input:checked),.st-key-p2_list label:has(input:checked){background:linear-gradient(135deg,#5A1422,#7A2335)!important;
  border-color:#D4A84B;box-shadow:0 8px 20px rgba(90,20,34,.32);}
.st-key-p2_job label:has(input:checked) p,.st-key-p2_list label:has(input:checked) p{color:#FFF6DC!important;}
.st-key-p2_list [data-testid="stWidgetLabel"] p{font-weight:800;}
.st-key-p2_list [role="radiogroup"]{gap:8px;width:100%;}
.p2-listhead{display:flex;align-items:center;gap:14px;padding:14px 18px;border-radius:16px;margin-bottom:12px;
  background:#FBF6EA;border:1.5px solid #E6D3A6;border-left:6px solid #7A2335;color:#3B0A14;}
.p2-listhead .ic{font-size:30px;}
.p2-listhead .nm{font:700 24px/1.15 'Newsreader',serif;color:#3B0A14;}
.p2-listhead .ds{font-size:12.5px;color:#6b5a45;}
.p2-listhead .ct{margin-left:auto;text-align:center;background:#5A1422;color:#F6E2AE;border-radius:12px;padding:6px 16px;font:700 24px/1.1 'Newsreader',serif;}
.p2-listhead .ct small{display:block;font:600 10.5px 'Public Sans',sans-serif;color:#FFF6DC;opacity:.8;}
.st-key-p2_undo button{border-radius:14px;min-height:50px;border:1.5px solid #C9A24B;font-weight:700;}
</style>
"""

def _p2_stats(lists):
    """Hero ke andar chaar chhote number."""
    try:
        n_students = len(load_live_data())
    except Exception:
        n_students = 0
    n_photos = len([f for f in os.listdir(STUDENT_PHOTO_DIR) if f.lower().endswith(_PHOTO_EXTS)]) if os.path.isdir(STUDENT_PHOTO_DIR) else 0
    return [("🎓", n_students, "Students (Master DB)"), ("📷", n_photos, "Student photos"),
            ("📝", len(cce_marks_load()), "CCE marks entries"),
            ("🗂️", len(lists), f"Lists · {sum(len(v) for v in lists.values())} items")]

# ==========================================================
# 📸 P2: Paper ke naam — Course chuno, photo daalo, naam apne aap Semester/Paper par baith jaate hain
# Data p7_paper_subjects.json me: "COURSE||SEMESTER|paperN" -> Paper ka naam
# ==========================================================
def _pn_course(c):
    return " ".join(str(c).split()).upper()

def _pn_scope(n, kind):
    n = int(n)
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf} " + ("Year" if str(kind).lower().startswith("y") else "Sem.")

def _pn_rows_from_ai(raw, default_scope=""):
    """AI ke jawab ko table rows me badalta hai. Galat / adhuri rows chhod di jaati hain."""
    out = []
    for r in raw or []:
        if not isinstance(r, dict):
            continue
        name = " ".join(str(r.get("name") or "").split())
        num = re.search(r"\d+", str(r.get("paper") or ""))
        sem = re.search(r"\d+", str(r.get("semester") or ""))
        scope = _pn_scope(sem.group(), r.get("kind", "sem")) if sem and 1 <= int(sem.group()) <= 12 else default_scope
        if name:
            out.append({"Semester/Year": scope, "Paper No.": int(num.group()) if num else None, "Paper ka Naam": name})
    # jinka Paper number photo me nahi tha, unhe us Semester me kram se number do
    for row in out:
        if row["Paper No."] is None:
            used = {x["Paper No."] for x in out if x["Semester/Year"] == row["Semester/Year"]}
            row["Paper No."] = next(i for i in range(1, 100) if i not in used)
    return out

def _pn_read_image(file_bytes):
    """Photo ya PDF se Semester / Paper number / Paper naam padhta hai (Gemini, warna Claude). Return: (rows, error)."""
    if file_bytes[:1024].find(b"%PDF") >= 0:
        if len(file_bytes) > 14 * 1024 * 1024:
            return None, "PDF 14 MB se badi hai — sirf paper list wale pages ki PDF banakar daalein."
        media, data = "application/pdf", file_bytes
    else:
        from PIL import Image, ImageOps
        try:
            im = ImageOps.exif_transpose(Image.open(io.BytesIO(file_bytes))).convert("RGB")
        except Exception as e:
            return None, f"File khul nahi payi: {e}"
        im.thumbnail((2200, 2200))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=90)
        media, data = "image/jpeg", buf.getvalue()
    b64 = base64.b64encode(data).decode()
    prompt = (
        "This file (an image or a PDF; read every page) lists the papers (subjects) of a college course, for example a syllabus page or an examination scheme. "
        "It may cover one or several semesters or years, in English or Hindi.\n"
        "Return every paper. For each: semester = the semester or year number as a plain number (convert Roman numerals; "
        "empty string if the image does not say), kind = \"sem\" or \"year\", paper = the paper number within that semester "
        "(empty string if not printed), name = the paper name exactly as printed, without the paper number, code or marks.\n"
        "Never invent or complete a name you cannot read.\n"
        'Return ONLY valid JSON: {"rows":[{"semester":"1","kind":"sem","paper":"1","name":"Law of Contract"}]}'
    )
    if _p7_gemini_key():
        return _p7_gemini_rows(f"data:{media};base64," + b64, prompt)
    try:
        key = st.secrets.get("ANTHROPIC_API_KEY")
    except Exception:
        key = None
    key = key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return None, "Photo padhne ke liye Streamlit Secrets me GEMINI_API_KEY (free) jodein — aistudio.google.com se milti hai."
    try:
        import anthropic
        resp = anthropic.Anthropic(api_key=key).messages.create(
            model=F7_OCR_MODEL, max_tokens=8000,
            messages=[{"role": "user", "content": [
                {"type": "document" if media == "application/pdf" else "image",
                 "source": {"type": "base64", "media_type": media, "data": b64}},
                {"type": "text", "text": prompt}]}])
        txt = "".join(getattr(x, "text", "") for x in resp.content if getattr(x, "type", "") == "text")
        return list(json.loads(txt[txt.find("{"):txt.rfind("}") + 1]).get("rows", [])), None
    except Exception as e:
        return None, f"Photo padhne me samasya: {e}"

def _pn_save(course, rows):
    """rows ko course ke naam se save karta hai. Jo Semester table me hai, uske purane naam badal jaate hain.
    Return: (kitne naam save hue, error)."""
    clean, seen = [], set()
    for r in rows:
        name = " ".join(str(r.get("Paper ka Naam") or "").split())
        if not name or name.lower() in ("nan", "none"):
            continue
        scope = str(r.get("Semester/Year") or "").strip()
        num = r.get("Paper No.")
        if not scope or scope.lower() in ("nan", "none"):
            return 0, f"'{name}' ka Semester/Year chunein."
        if num is None or pd.isna(num) or int(num) < 1:
            return 0, f"'{name}' ka Paper No. likhein."
        key = _p7_subj_ctx(scope, f"Paper {int(num)}")
        if key in seen:
            return 0, f"{scope} me Paper {int(num)} do baar hai — number theek karein."
        seen.add(key)
        clean.append((key, name))
    if not clean:
        return 0, "Save karne ke liye koi naam nahi hai."
    m = _p7_subj_map()
    prefixes = tuple({f"{_pn_course(course)}||{k.split('|')[0]}|" for k, _ in clean})
    for k in [k for k in m if k.startswith(prefixes)]:
        m.pop(k)
    for k, name in clean:
        m[f"{_pn_course(course)}||{k}"] = name
    tmp = _p7_subj_file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(m, fh, ensure_ascii=False)
    os.replace(tmp, _p7_subj_file())
    st.session_state.pop("p7_uef_subj_ctx", None)
    return len(clean), None

def _p2_render_paper_name_tab():
    st.markdown("#### 📸 Paper ke Naam — photo / PDF se apne aap")
    st.caption("Course chunein aur syllabus / paper list ki saaf photo ya PDF daalein. Naam jaanch kar Save karein — "
               "wo P7 foil aur marks form me apne-apne Semester aur Paper par dikhenge.")
    db = load_live_data()
    courses = sorted({" ".join(str(v).split()) for c in ("Subject", "Branch") if c in db.columns for v in db[c]
                      if str(v).strip() and str(v).strip().lower() not in ("nan", "none")})
    other = "✍️ Naya naam likhein"
    pick = st.selectbox("📘 1. Subject / Course chunein:", [""] + courses + [other], key="p2_pn_course",
                        format_func=lambda x: x or "— chunein —")
    course = st.text_input("Course ka naam:", key="p2_pn_course_new").strip() if pick == other else pick
    if not course:
        st.info("Pehle Subject / Course chunein.")
        return
    scopes = [_pn_scope(i, "sem") for i in range(1, 13)] + [_pn_scope(i, "year") for i in range(1, 7)]
    default_scope = st.selectbox("Semester / Year (sirf tab chunein jab photo me likha na ho):", [""] + scopes,
                                 format_func=lambda x: x or "— photo se padho —", key="p2_pn_scope")
    ups = st.file_uploader("📤 2. Photo ya PDF daalein (ek ya kai)", type=["jpg", "jpeg", "png", "webp", "pdf"],
                           accept_multiple_files=True, key="p2_pn_files")
    if ups:
        import hashlib
        sig = hashlib.md5(b"".join(f.getvalue() for f in ups) + f"{course}|{default_scope}".encode()).hexdigest()
        if st.session_state.get("p2_pn_sig") != sig:
            raw, err = [], None
            with st.spinner("File se paper ke naam padhe ja rahe hain..."):
                for f in ups:
                    got, err = _pn_read_image(f.getvalue())
                    if err:
                        break
                    raw += got or []
            st.session_state["p2_pn_sig"] = sig
            st.session_state["p2_pn_rows"] = [] if err else _pn_rows_from_ai(raw, default_scope)
            st.session_state["p2_pn_err"] = err
        err = st.session_state.get("p2_pn_err")
        if err:
            st.error(err)
            if st.button("🔁 Dobara koshish karein", key="p2_pn_retry"):
                st.session_state.pop("p2_pn_sig", None)
                st.rerun()
        rows = st.session_state.get("p2_pn_rows", [])
        if not rows and not err:
            st.warning("File se koi paper naam nahi padha gaya. Saaf photo / PDF daalein ya neeche khud likhein.")
        st.markdown("**3. Jaanch karein** — galat ho to yahin theek karein, naya paper neeche jod sakte hain:")
        edited = st.data_editor(
            pd.DataFrame(rows, columns=["Semester/Year", "Paper No.", "Paper ka Naam"]),
            num_rows="dynamic", hide_index=True, use_container_width=True, key=f"p2_pn_ed_{sig}",
            column_config={"Semester/Year": st.column_config.SelectboxColumn("Semester/Year", options=scopes),
                           "Paper No.": st.column_config.NumberColumn("Paper No.", min_value=1, max_value=20, step=1)})
        if st.button("💾 Save karein", type="primary", use_container_width=True, key="p2_pn_save"):
            n, msg = _pn_save(course, edited.to_dict(orient="records"))
            if msg:
                st.error(msg)
            else:
                st.success(f"✅ {course}: {n} paper ke naam save ho gaye.")

    prefix = _pn_course(course) + "||"
    saved = [(k[len(prefix):].split("|"), v) for k, v in _p7_subj_map().items() if k.startswith(prefix)]
    if saved:
        with st.expander(f"📋 {course} ke save kiye hue naam ({len(saved)})"):
            saved.sort(key=lambda x: (_cce_nat_key(x[0][0]), _cce_nat_key(x[0][1])))
            st.dataframe(pd.DataFrame([{"Semester/Year": s.title(), "Paper": p.replace("paper", "Paper "), "Naam": v}
                                       for (s, p), v in saved]), hide_index=True, use_container_width=True)

def render_p1_list_manager():
    ss = st.session_state
    for k, v in DEFAULT_DYNAMIC_LISTS.items():
        if not isinstance(ss.dynamic_lists.get(k), list):
            ss.dynamic_lists[k] = list(v)
    lists = ss.dynamic_lists

    st.markdown(_P1_CSS + _P2_CSS, unsafe_allow_html=True)
    tiles = "".join(f"<div class='p2-stat'><i>{i}</i><div><b>{v}</b><span>{_html_escape_lib.escape(t)}</span></div></div>"
                    for i, v, t in _p2_stats(lists))
    st.markdown(
        "<div class='p2-hero'><div class='p2-top'><div class='p2-medal'>P2</div>"
        f"<div class='p2-head'><div class='p2-title'>{_html_escape_lib.escape(get_panel_title('P2'))}</div>"
        "<div class='p2-sub'>Pehle neeche se kaam chunein. Har badlav turant save hota hai.</div></div>"
        f"<div class='p2-saved'>💾 {_html_escape_lib.escape(str(ss.get('p1_last_saved', 'Abhi koi badlav nahi')))}</div></div>"
        f"<div class='p2-stats'>{tiles}</div></div>", unsafe_allow_html=True)
    flash = ss.pop("p1_flash", None)
    if flash:
        st.toast(flash[0], icon=flash[1])

    menu = ["📋 Lists", "🔄 Data Update", "📷 Student Photo", "🕘 History / Backup", "📸 Paper Naam"]
    m1, m2 = st.columns([7, 1], vertical_alignment="center")
    job = m1.radio("Kya karna hai?", menu, horizontal=True, key="p2_job")
    hist = ss.get("p1_history", [])
    if m2.button("↩️ Undo", disabled=not hist, use_container_width=True, key="p2_undo",
                 help="Lists ka aakhri badlav wapas lein"):
        ss.dynamic_lists = hist.pop()["snap"]
        _p1_persist()
        _p1_bump()
        _p1_flash("Aakhri badlav wapas ho gaya.", "↩️")
        st.rerun()
    st.write("")

    if job == menu[1]:
        _p1_render_data_update_tab()
    elif job == menu[2]:
        _p1_render_photo_tab()
    elif job == menu[3]:
        _p1_render_backup_tab()
    elif job == menu[4]:
        _p2_render_paper_name_tab()
    else:
        left, right = st.columns([1, 2.4], gap="large")
        with left:
            q = st.text_input("🔎 Sabhi lists me khojein", key="p1_global_search").strip()
            keys = [k for k in lists if not q or any(q.casefold() in str(v).casefold() for v in lists[k])]
            if not keys:
                st.info("Kisi list me ye nahi mila.")
            key = st.radio("📂 List chunein", keys or list(lists),
                           format_func=lambda k: f"{_p1_title(k)[0]} {_p1_title(k)[1]}  ({len(lists.get(k, []))})",
                           key="p2_list")
            if q and keys:
                st.caption("Mile: " + ", ".join(str(v) for v in lists[key] if q.casefold() in str(v).casefold()))
            with st.expander("➕ Nayi list banayein"):
                _p1_render_new_list_tab()
        with right:
            with st.container(border=True):
                _p1_render_list_tab(key)


# ==========================================================
# 🎨 स्टेप 4: डायनेमिक सीएसएस (CSS) रेंडरिंग इंजन (परफेक्ट स्क्रीन हाइड फिक्स)
# ==========================================================
b_color = st.session_state.pre_login_config.get("notice_board_border_color", "#FF5733")
bg_color = st.session_state.pre_login_config.get("notice_board_bg_color", "#f9f9f9")

st.markdown("""<style>@import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,500;6..72,600;6..72,700&family=Public+Sans:wght@400;500;600;700&family=Noto+Sans+Devanagari:wght@400;500;600;700&family=Noto+Serif+Devanagari:wght@600;700&display=swap');</style>""", unsafe_allow_html=True)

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
       ⚖️ CHAMBERS THEME — Law library green + brass + stone
       Law-report jaisa "double rule" har heading ke neeche.
       Sirf screen par lagu; print layout par koi asar nahi.
       ============================================================ */
    @media screen {{
        :root {{
            --ink: #2A1015;
            --g900: #4F111C;
            --g800: #5E1626;
            --g700: #7A2336;
            --g600: #94374A;
            --brass: #B08D3C;
            --brass-dk: #8A6B22;
            --brass-lt: #DCC585;
            --paper: #F7F2F1;
            --surface: #FFFFFF;
            --rule: #DFD3D5;
            --muted: #6B5B5F;
            --seal: #8E2A2A;
            --serif: 'Newsreader', 'Noto Serif Devanagari', Georgia, 'Times New Roman', serif;
            --sans: 'Public Sans', 'Noto Sans Devanagari', 'Segoe UI', Arial, sans-serif;
            --pg-navy: var(--g700); --pg-navy-light: var(--g600); --pg-gold: var(--brass);
            --pg-gold-dark: var(--brass-dk); --pg-bg: var(--paper); --pg-surface: var(--surface);
            --pg-border: var(--rule); --pg-text: var(--ink);
        }}
        [data-testid="stAppViewContainer"], .main, body {{
            background: var(--paper) !important; color: var(--ink) !important;
            font-family: var(--sans) !important; font-size: 15px;
        }}
        [data-testid="stHeader"] {{ background: transparent !important; }}
        footer {{ visibility: hidden; }}
        .block-container {{ padding-top: 1.6rem !important; max-width: 1240px; }}
        p, li, label, span, input, textarea {{ font-family: var(--sans); }}
        :focus-visible {{ outline: 2px solid var(--brass) !important; outline-offset: 2px; }}

        /* --- Headings: serif + law-report double rule --- */
        h1, h2, h3, h4 {{ font-family: var(--serif) !important; color: var(--g900) !important; font-weight: 600 !important; letter-spacing: -0.005em; }}
        h1 {{ font-size: 2rem !important; }} h2 {{ font-size: 1.55rem !important; }} h3 {{ font-size: 1.25rem !important; }}
        .stMarkdown h1, .stMarkdown h2, .stMarkdown h3,
        div[data-testid="stHeadingWithActionElements"] h1, div[data-testid="stHeadingWithActionElements"] h2,
        div[data-testid="stHeadingWithActionElements"] h3 {{
            display: block; padding-bottom: 8px; border-bottom: 4px double var(--brass) !important; margin-bottom: 16px !important;
        }}
        hr {{ border: 0 !important; border-top: 1px solid var(--rule) !important; margin: 1.4rem 0 !important; }}
        a {{ color: var(--g600); }}

        /* --- Notice board: court-notice jaisa --- */
        .notice-board {{
            background: var(--surface) !important; border: 1px solid var(--rule) !important;
            border-top: 4px double var(--brass) !important; border-left: 1px solid var(--rule) !important;
            border-radius: 3px !important; box-shadow: none !important; padding: 16px 22px 10px !important;
        }}
        .notice-title {{ font-family: var(--serif) !important; font-size: 20px !important; color: var(--g800) !important; margin-bottom: 10px !important; }}
        .notice-board p {{ margin: 0 0 8px 0; line-height: 1.6; }}
        .notice-board a {{ color: var(--g600); font-weight: 600; text-decoration: underline; text-underline-offset: 3px; }}

        /* --- Login hero: chamber door --- */
        .law-hero {{
            position: relative; overflow: hidden; text-align: center; margin-bottom: 18px;
            padding: 34px 20px 26px; border-radius: 3px; background: var(--g800);
            background-image: linear-gradient(180deg, var(--g800) 0%, var(--g900) 100%);
            border: 0; box-shadow: 0 10px 30px rgba(79,17,28,0.22);
        }}
        .law-hero::before {{ content: ""; position: absolute; inset: 9px; border: 1px solid var(--brass-lt); border-radius: 1px; pointer-events: none; }}
        .law-hero::after {{ content: ""; position: absolute; inset: 14px; border: 1px solid rgba(220,197,133,0.35); border-radius: 1px; pointer-events: none; }}
        .law-hero-logo {{ display: flex; justify-content: center; position: relative; z-index: 2; }}
        .law-hero .law-logo-wrap {{ margin: 0 auto; }}
        .law-hero .law-logo {{
            width: var(--ls); height: var(--ls); display: flex; align-items: center; justify-content: center; overflow: hidden;
            border-radius: 4px; border: 2px solid var(--brass-lt); background: var(--g900);
            box-shadow: 0 0 0 6px rgba(220,197,133,0.14); transition: width .25s ease, height .25s ease;
        }}
        .law-hero .law-logo-wrap[open] .law-logo {{ width: min(var(--lb), 92vw); height: min(var(--lb), 92vw); }}
        .law-hero .law-logo img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
        .law-hero-mantra {{ position: relative; z-index: 1; margin-top: 20px; color: var(--brass-lt); font-family: var(--serif); font-weight: 600; letter-spacing: 0.02em; line-height: 1.3; }}
        .law-hero-title {{ position: relative; z-index: 1; margin: 8px auto 0; max-width: 88%; color: #FFFFFF; font-family: var(--serif); font-weight: 600; line-height: 1.2; }}
        .law-hero-divider {{ position: relative; z-index: 1; display: flex; align-items: center; justify-content: center; gap: 14px; margin: 18px auto 10px; max-width: 360px; }}
        .law-hero-divider span {{ flex: 1; height: 1px; background: linear-gradient(90deg, transparent, var(--brass-lt)); }}
        .law-hero-divider span:last-child {{ background: linear-gradient(270deg, transparent, var(--brass-lt)); }}
        .law-hero-divider i {{ font-style: normal; font-size: 20px; color: var(--brass-lt); line-height: 1; }}
        .law-hero-tag {{ position: relative; z-index: 1; color: rgba(255,255,255,0.72); font-size: 13px; letter-spacing: 0.14em; }}

        /* --- Panel banner (login ke baad, har panel ke upar) --- */
        .law-banner {{
            display: flex; flex-wrap: wrap; align-items: center; gap: 18px; margin-bottom: 16px; position: relative;
            background: var(--surface); border: 1px solid var(--rule); border-top: 4px double var(--g700);
            border-left: 1px solid var(--rule); border-radius: 3px; padding: 14px 22px; box-shadow: none; overflow: visible;
        }}
        .law-banner::after {{ content: none; }}
        .law-logo-wrap {{ flex-shrink: 0; margin: 0; padding: 0; border: none !important; background: transparent !important; position: relative; z-index: 2; }}
        .law-logo-wrap summary {{ list-style: none; cursor: zoom-in; outline: none; padding: 0; display: block; }}
        .law-logo-wrap summary::-webkit-details-marker {{ display: none; }}
        .law-logo-wrap[open] summary {{ cursor: zoom-out; }}
        .law-banner .law-logo {{
            width: var(--ls); height: var(--ls); display: flex; align-items: center; justify-content: center; overflow: hidden;
            border-radius: 4px; border: 2px solid var(--brass); background: var(--g900); transition: width .25s ease, height .25s ease;
        }}
        .law-logo-wrap[open] .law-logo {{ width: min(var(--lb), 92vw); height: min(var(--lb), 92vw); }}
        .law-banner .law-logo img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
        .law-banner .law-logo-fb {{ font-size: 36px; }}
        .law-banner .law-mantra {{ margin: 0; color: var(--brass-dk) !important; font-family: var(--serif) !important; font-weight: 600 !important; border: 0 !important; }}
        .law-banner .law-title {{ margin: 2px 0 0; color: var(--g900) !important; font-family: var(--serif) !important; font-weight: 600 !important; line-height: 1.2; }}
        .law-banner .law-tag {{ margin-top: 4px; color: var(--muted); font-size: 12px; letter-spacing: 0.1em; }}

        /* --- Sidebar logo --- */
        .sb-logo-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }}
        .sb-logo-wrap {{ flex-shrink: 0; margin: 0; padding: 0; border: none !important; background: transparent !important; }}
        .sb-logo-wrap summary {{ list-style: none; cursor: zoom-in; outline: none; padding: 0; display: block; }}
        .sb-logo-wrap summary::-webkit-details-marker {{ display: none; }}
        .sb-logo-wrap[open] summary {{ cursor: zoom-out; }}
        .sb-logo-sq {{ width: 54px; height: 54px; border-radius: 4px; overflow: hidden; background: var(--g900); border: 2px solid var(--brass-lt);
            display: flex; align-items: center; justify-content: center; font-size: 24px; transition: width .25s ease, height .25s ease; }}
        .sb-logo-sq img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
        .sb-logo-wrap[open] .sb-logo-sq {{ width: 210px; height: 210px; max-width: 80vw; max-height: 80vw; }}

        /* --- Login card --- */
        .law-login-head {{ text-align: center; padding: 4px 10px 14px; margin-bottom: 10px; border-bottom: 4px double var(--brass); }}
        .law-login-head .seal {{ width: 54px; height: 54px; margin: 0 auto 8px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
            font-size: 24px; background: var(--g800); color: var(--brass-lt); border: 2px solid var(--brass); }}
        .law-login-head .t {{ font-family: var(--serif); font-size: 23px; font-weight: 600; color: var(--g900); }}
        .law-login-head .s {{ font-size: 13px; color: var(--muted); letter-spacing: 0.08em; margin-top: 3px; }}
        div[data-testid="stVerticalBlock"]:has(> div.element-container .law-login-marker) {{
            background: var(--surface); border: 1px solid var(--rule); border-top: 4px solid var(--g700);
            border-radius: 3px; padding: 20px 24px 24px; box-shadow: 0 8px 24px rgba(79,17,28,0.10);
        }}

        /* --- Buttons --- */
        .stButton > button, .stDownloadButton > button {{
            border-radius: 3px !important; font-weight: 600 !important; font-family: var(--sans) !important;
            padding: 0.55rem 1.2rem !important; transition: background .15s ease, box-shadow .15s ease !important; transform: none !important;
        }}
        .stButton > button[kind="primary"] {{ background: var(--g700) !important; background-image: none !important; border: 1px solid var(--g700) !important; color: #fff !important; }}
        .stButton > button[kind="primary"]:hover {{ background: var(--g800) !important; box-shadow: 0 3px 10px rgba(79,17,28,0.28) !important; }}
        .stButton > button[kind="secondary"] {{ background: var(--surface) !important; color: var(--g700) !important; border: 1.5px solid var(--g700) !important; }}
        .stButton > button[kind="secondary"]:hover {{ background: #F3E6E9 !important; }}
        .stDownloadButton > button {{ background: var(--brass) !important; background-image: none !important; color: #1E1704 !important; border: 1px solid var(--brass-dk) !important; }}
        .stDownloadButton > button:hover {{ background: var(--brass-lt) !important; box-shadow: none !important; }}

        /* --- Inputs --- */
        .stTextInput input, .stNumberInput input, .stTextArea textarea, .stDateInput input,
        .stSelectbox div[data-baseweb="select"] > div, .stMultiSelect div[data-baseweb="select"] > div {{
            background: var(--surface) !important; border-color: var(--rule) !important; border-radius: 3px !important;
        }}
        .stTextInput input:focus, .stNumberInput input:focus, .stTextArea textarea:focus {{
            border-color: var(--g700) !important; box-shadow: 0 0 0 2px rgba(122,35,54,0.18) !important;
        }}
        label[data-testid="stWidgetLabel"] p {{ font-weight: 600; color: var(--g800); }}

        /* --- Tables, alerts, tabs, expanders --- */
        div[data-testid="stDataFrame"], div[data-testid="stDataEditor"] {{
            border: 1px solid var(--rule) !important; border-radius: 3px !important; overflow: hidden !important; box-shadow: none !important;
        }}
        div[data-testid="stDataFrame"] [role="columnheader"], div[data-testid="stDataEditor"] [role="columnheader"] {{ background: var(--g800) !important; color: #fff !important; font-weight: 600 !important; }}
        div[data-testid="stAlert"] {{ border-radius: 3px !important; border-left-width: 5px !important; }}
        button[data-baseweb="tab"] {{ font-weight: 600 !important; font-family: var(--sans) !important; }}
        button[data-baseweb="tab"][aria-selected="true"] {{ color: var(--g700) !important; }}
        div[data-baseweb="tab-highlight"] {{ background-color: var(--brass) !important; height: 3px !important; }}
        details {{ border-radius: 3px !important; border: 1px solid var(--rule) !important; background: var(--surface); }}
        details > summary {{ font-weight: 600; }}

        /* --- Sidebar: law-library spine --- */
        [data-testid="stSidebar"] {{ background: var(--g900) !important; background-image: none !important; border-right: 3px double var(--brass) !important; }}
        [data-testid="stSidebar"] * {{ color: #E9EFEC !important; }}
        [data-testid="stSidebar"] hr {{ border-top: 1px solid rgba(255,255,255,0.14) !important; }}
        [data-testid="stSidebar"] label[data-testid="stWidgetLabel"] p {{
            font-family: var(--serif) !important; font-size: 18px !important; font-weight: 600 !important; color: var(--brass-lt) !important;
            padding-bottom: 10px !important; margin-bottom: 4px !important; border-bottom: 1px solid rgba(220,197,133,0.35) !important;
        }}
        [data-testid="stSidebar"] div[role="radiogroup"] {{ display: flex !important; flex-direction: column !important; gap: 2px !important; margin-top: 8px !important; }}
        [data-testid="stSidebar"] div[role="radiogroup"] label {{
            background: transparent !important; border: 0 !important; border-left: 3px solid transparent !important; border-radius: 0 !important;
            padding: 11px 14px !important; margin: 0 !important; width: 100% !important; cursor: pointer !important; transition: background .15s ease !important; transform: none !important;
        }}
        [data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background: rgba(255,255,255,0.07) !important; }}
        [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{ background: rgba(220,197,133,0.14) !important; border-left-color: var(--brass-lt) !important; box-shadow: none !important; }}
        [data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {{ color: #FFFFFF !important; font-weight: 700 !important; }}
        [data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {{ display: none !important; }}
        [data-testid="stSidebar"] .stButton > button[kind="primary"] {{ background: var(--brass) !important; border-color: var(--brass-dk) !important; }}
        [data-testid="stSidebar"] .stButton > button[kind="primary"] * {{ color: #1E1704 !important; }}
    }}
    @media screen and (max-width: 640px) {{
        .block-container {{ padding-left: 0.9rem !important; padding-right: 0.9rem !important; }}
        .law-banner {{ padding: 12px 14px; gap: 12px; }}
        .law-hero {{ padding: 26px 12px 20px; }}
        h1 {{ font-size: 1.6rem !important; }} h2 {{ font-size: 1.3rem !important; }}
    }}
    @media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; }} }}
    /* ===== INSTITUTE OF LAW — structure: pediment masthead, notice board, top bar ===== */
    @media screen {{
        .il-masthead {{ background: var(--g900); border-bottom: 5px solid var(--brass); border-radius: 3px 3px 0 0; margin-bottom: 20px; color: #fff; text-align: center; box-shadow: 0 12px 30px rgba(79,17,28,0.22); overflow: hidden; }}
        .il-ped {{ display: block; width: min(560px, 90%); height: auto; margin: 26px auto 0; }}
        .il-frieze {{ font-family: var(--serif); font-size: clamp(13px, 3.4vw, 17px); letter-spacing: 0.38em; color: var(--brass-lt); padding: 12px 8px 12px 0.38em; border-top: 1px solid rgba(220,197,133,0.55); border-bottom: 1px solid rgba(220,197,133,0.55); background: rgba(255,255,255,0.03); }}
        .il-columns {{ height: 34px; border-bottom: 3px solid rgba(220,197,133,0.5); background: repeating-linear-gradient(90deg, rgba(220,197,133,0.30) 0 10px, transparent 10px 34px); }}
        .il-mast-body {{ display: flex; align-items: center; justify-content: center; gap: 26px; padding: 30px 28px 28px; text-align: left; flex-wrap: wrap; }}
        .il-mast-body .law-logo-wrap {{ flex-shrink: 0; margin: 0; }}
        .il-mast-body .law-logo {{ width: var(--ls); height: var(--ls); display: flex; align-items: center; justify-content: center; overflow: hidden; border-radius: 4px; border: 2px solid var(--brass-lt); background: var(--g800); box-shadow: 0 0 0 6px rgba(220,197,133,0.14); transition: width .25s ease, height .25s ease; }}
        .il-mast-body .law-logo-wrap[open] .law-logo {{ width: min(var(--lb), 92vw); height: min(var(--lb), 92vw); }}
        .il-mast-body .law-logo img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
        .il-mast-body .law-logo-fb {{ font-size: 44px; }}
        .il-mast-text {{ max-width: 640px; }}
        .il-mantra {{ color: var(--brass-lt); font-family: var(--serif); font-weight: 600; line-height: 1.3; }}
        .il-title {{ color: #fff; font-family: var(--serif); font-weight: 600; line-height: 1.18; margin-top: 6px; }}
        .il-pillars {{ display: grid; grid-template-columns: repeat(3, 1fr); border-top: 1px solid rgba(220,197,133,0.35); background: var(--g800); }}
        .il-pillars > div {{ padding: 16px 12px 18px; border-right: 1px solid rgba(220,197,133,0.25); }}
        .il-pillars > div:last-child {{ border-right: 0; }}
        .il-pillars b {{ display: block; font-family: var(--serif); font-size: 19px; font-weight: 600; color: #fff; }}
        .il-pillars span {{ display: block; margin-top: 2px; font-size: 13px; color: var(--brass-lt); }}

        /* Notice board */
        .notice-board {{ padding: 0 !important; overflow: hidden; border-top: 1px solid var(--rule) !important; }}
        .notice-board .notice-title {{ display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin: 0 !important; padding: 12px 22px; background: var(--g800); border-bottom: 3px solid var(--brass); }}
        .notice-title span {{ font-family: var(--serif); font-size: 21px; font-weight: 600; color: #fff; }}
        .notice-title small {{ font-size: 12px; letter-spacing: 0.08em; color: var(--brass-lt); }}
        .notice-board p {{ position: relative; margin: 0 !important; padding: 12px 22px 12px 40px; border-bottom: 1px solid var(--rule); }}
        .notice-board p:last-child {{ border-bottom: 0; }}
        .notice-board p::before {{ content: ""; position: absolute; left: 22px; top: 20px; width: 7px; height: 7px; background: var(--brass); }}
        .notice-board p:nth-child(even) {{ background: #F8FAF8; }}

        /* Post-login top bar */
        .il-topbar {{ display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; margin-bottom: 14px; padding: 12px 22px 18px; background: var(--g900); border-bottom: 4px solid var(--brass); border-radius: 3px; position: relative; }}
        .il-topbar::after {{ content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 9px; background: repeating-linear-gradient(90deg, rgba(220,197,133,0.45) 0 6px, transparent 6px 18px); }}
        .il-top-left {{ display: flex; align-items: center; gap: 16px; }}
        .il-topbar .law-logo-wrap {{ margin: 0; }}
        .il-topbar .law-logo {{ width: var(--ls); height: var(--ls); display: flex; align-items: center; justify-content: center; overflow: hidden; border-radius: 4px; border: 2px solid var(--brass-lt); background: var(--g800); transition: width .25s ease, height .25s ease; }}
        .il-topbar .law-logo-wrap[open] .law-logo {{ width: min(var(--lb), 92vw); height: min(var(--lb), 92vw); }}
        .il-topbar .law-logo img {{ width: 100%; height: 100%; object-fit: contain; display: block; }}
        .il-top-mantra {{ color: var(--brass-lt); font-family: var(--serif); font-weight: 600; }}
        .il-top-title {{ color: #fff; font-family: var(--serif); font-weight: 600; line-height: 1.2; }}
        /* 🔍 Logo par tap => poori screen par; dobara tap => wapas */
        .law-logo-wrap[open] {{ z-index: 1000002 !important; }}
        .law-logo-wrap[open] summary {{ position: fixed !important; top: 0; left: 0; right: 0; bottom: 0; z-index: 1000002; display: flex !important; align-items: center; justify-content: center; background: rgba(25,5,9,0.95); }}
        .law-logo-wrap[open] summary .law-logo {{ width: min(92vw, 88vh) !important; height: min(92vw, 88vh) !important; border-radius: 8px !important; box-shadow: none !important; }}
        .il-loginbar {{ flex-direction: column; align-items: flex-start; gap: 18px; padding: 18px 22px 24px; margin-bottom: 0; }}
        .il-loginbar .il-top-title {{ margin-top: 4px; }}
        .il-login-law {{ font-family: var(--serif); font-size: clamp(14px, 3.6vw, 22px); letter-spacing: 0.22em; color: var(--brass-lt); }}
        .il-top-right {{ font-family: var(--serif); font-size: 17px; letter-spacing: 0.22em; color: var(--brass-lt); }}
        .il-session {{ display: flex; align-items: center; gap: 10px; height: 100%; min-height: 44px; padding: 8px 16px; background: var(--surface); border: 1px solid var(--rule); border-left: 4px solid var(--g600); border-radius: 3px; font-size: 14px; }}
        .il-session i {{ width: 9px; height: 9px; border-radius: 50%; background: #2E9E6B; flex-shrink: 0; }}
        .il-session b {{ color: var(--g800); }}
    }}
    @media screen and (max-width: 640px) {{
        .il-pillars {{ grid-template-columns: 1fr; }}
        .il-pillars > div {{ border-right: 0; border-bottom: 1px solid rgba(220,197,133,0.25); padding: 12px; }}
        .il-mast-body {{ flex-direction: column; text-align: center; padding: 22px 14px; }}
        .il-top-right {{ display: none; }}
        .il-topbar {{ padding: 12px 14px 18px; }}
    }}
    </style>
""", unsafe_allow_html=True)

def nyay_taraju_html(logo_b64=""):
    """⚖️ Login page: "न्याय क्या है" — 20 second ki chalti kahani, ek sunehre taraju se. Sirf SVG + CSS (koi image file nahi)."""
    T = "20s"
    def pan(x, load, cls):
        return (f'<g class="ny-pan" style="transform-origin:{x}px 92px">'
                f'<path d="M{x} 92L{x-74} 262M{x} 92L{x+74} 262M{x} 92L{x-26} 270M{x} 92L{x+26} 270" stroke="url(#nyChain)" stroke-width="1.6" fill="none"/>'
                f'<circle cx="{x}" cy="92" r="6" fill="url(#nyGold)"/>'
                f'<ellipse cx="{x}" cy="262" rx="78" ry="13" fill="#3A2608"/>'
                f'<g class="{cls}">{load}</g>'
                f'<path d="M{x-78} 262C{x-66} 296 {x-30} 304 {x} 304S{x+66} 296 {x+78} 262C{x+50} 278 {x-50} 278 {x-78} 262Z" fill="url(#nyGold)"/>'
                f'<path d="M{x-78} 262C{x-50} 278 {x+50} 278 {x+78} 262" stroke="#FFF6D5" stroke-width="2" fill="none"/></g>')
    # Baayan palda: taqat aur daulat (sikkon ke dher)
    coins = "".join(f'<ellipse cx="{x}" cy="{266 - i*8}" rx="19" ry="6" fill="url(#nyGold)" stroke="#6E4C14" stroke-width="1"/>'
                    for x, n in ((112, 4), (146, 7), (178, 3)) for i in range(n))
    # Daayan palda: sach ka diya
    diya = ('<circle class="ny-aura" cx="580" cy="232" r="56" fill="url(#nyFlameGlow)"/>'
            '<path class="ny-flame" d="M580 206C594 226 598 240 580 252C562 240 566 226 580 206Z" fill="url(#nyFlame)"/>'
            '<path d="M548 252Q580 262 612 252Q604 272 580 272Q556 272 548 252Z" fill="#9A4F28" stroke="#E0A468" stroke-width="1.5"/>')
    dust = "".join(f'<circle class="ny-dust" cx="{x}" cy="{y}" r="{r}" fill="#FFE9B0" style="animation-delay:-{d}s"/>'
                   for x, y, r, d in ((96,330,1.6,1), (190,180,1.1,6), (262,300,1.8,3), (318,150,1.2,9), (405,260,1.5,2),
                                      (452,130,1.1,7), (505,335,1.7,4), (622,170,1.3,8), (668,300,1.6,5), (60,210,1.0,11)))
    captions = (("पलड़े में <b>ताक़त और दौलत</b> हो, तो दुनिया अक्सर उधर झुक जाती है…", "Power and wealth often tilt the world."),
                ("पर दूसरी ओर एक अकेले इंसान का <b>सच</b> भी जलता है।", "On the other side burns one person's truth."),
                ("<b>न्याय</b> वज़न धन का नहीं, <b>सत्य</b> का करता है।", "Justice weighs truth, not money."),
                ("कानून के सामने <b>सब बराबर</b> — यही न्याय है।", "Equality before law — Article 14."))
    css = ('.ny-box{position:relative;overflow:hidden;background:radial-gradient(ellipse at 25% 40%,#732435 0%,#5E1626 50%,#4F111C 100%);'
           'display:grid;grid-template-columns:minmax(0,44%) minmax(0,1fr);align-items:center;gap:10px;padding:16px 14px;}'
           '.ny-text{position:relative;text-align:center;}'
           '.ny-head{font-family:Georgia,"Noto Serif Devanagari",serif;color:#F6E3B0;font-size:clamp(20px,4.6vw,32px);font-weight:700;text-shadow:0 0 24px rgba(255,205,110,.45);}'
           '.ny-sub{color:#D9C595;font-size:clamp(9px,1.8vw,12px);letter-spacing:.2em;}'
           '.ny-svg{display:block;width:100%;height:auto;overflow:visible;}'
           f'.ny-beam{{transform-origin:360px 92px;animation:ny-tip {T} ease-in-out infinite;}}'
           f'.ny-pan{{animation:ny-level {T} ease-in-out infinite;}}'
           '@keyframes ny-tip{0%,4%{transform:rotate(0)}18%,44%{transform:rotate(-11deg)}58%,70%{transform:rotate(11deg)}80%,100%{transform:rotate(0)}}'
           '@keyframes ny-level{0%,4%{transform:rotate(0)}18%,44%{transform:rotate(11deg)}58%,70%{transform:rotate(-11deg)}80%,100%{transform:rotate(0)}}'
           f'.ny-coins{{animation:ny-coins {T} infinite;}}.ny-truth{{animation:ny-truth {T} infinite;}}'
           '@keyframes ny-coins{0%,3%{opacity:0;transform:translateY(-70px)}13%,96%{opacity:1;transform:translateY(0)}100%{opacity:0}}'
           '@keyframes ny-truth{0%,25%{opacity:0}40%,96%{opacity:1}100%{opacity:0}}'
           '.ny-flame{transform-box:fill-box;transform-origin:50% 100%;animation:ny-flicker 1.3s ease-in-out infinite;}'
           '@keyframes ny-flicker{0%,100%{transform:scale(1,1)}30%{transform:scale(.9,1.12) skewX(3deg)}65%{transform:scale(1.07,.93) skewX(-3deg)}}'
           '.ny-aura{animation:ny-breathe 3s ease-in-out infinite;}@keyframes ny-breathe{0%,100%{opacity:.55}50%{opacity:1}}'
           '.ny-rays{transform-origin:360px 92px;animation:ny-turn 90s linear infinite;}@keyframes ny-turn{to{transform:rotate(360deg)}}'
           '.ny-dust{animation:ny-float 12s linear infinite;}@keyframes ny-float{0%{opacity:0;transform:translateY(20px)}30%,70%{opacity:.8}100%{opacity:0;transform:translateY(-60px)}}'
           '.ny-caps{display:grid;margin-top:10px;}'
           f'.ny-cap{{grid-area:1/1;opacity:0;animation:ny-say {T} infinite;color:#F4EBD8;font-family:Georgia,"Noto Serif Devanagari",serif;font-size:clamp(13px,2.7vw,19px);line-height:1.5;}}'
           '.ny-cap b{color:#FFD779;}.ny-cap small{display:block;color:#D9C595;font-size:clamp(10px,2vw,13px);font-style:italic;margin-top:2px;}'
           '@keyframes ny-say{0%{opacity:0;transform:translateY(8px)}4%,21%{opacity:1;transform:translateY(0)}25%,100%{opacity:0;transform:translateY(0)}}'
           '.ny-pre{margin-top:10px;border-top:1px solid rgba(220,197,133,.35);padding-top:8px;color:#D9C595;font-size:clamp(10px,2.1vw,13px);line-height:1.7;}'
           '@media (prefers-reduced-motion:reduce){.ny-box *{animation:none!important}.ny-cap:last-child{opacity:1}}'
           '.ny-inst{grid-column:1/-1;display:flex;align-items:center;justify-content:center;gap:14px;border-bottom:1px solid rgba(220,197,133,.45);padding-bottom:10px;}'
           '.ny-inst b{font-family:Georgia,serif;font-size:clamp(16px,3.8vw,27px);letter-spacing:.2em;color:#F6E3B0;}'
           '.ny-inst .law-logo{width:var(--ls);height:var(--ls);display:flex;align-items:center;justify-content:center;overflow:hidden;border-radius:50%;border:2px solid #DCC585;}'
           '.ny-inst .law-logo img{width:100%;height:100%;object-fit:contain;display:block;}'
           '.ny-motto{grid-column:1/-1;text-align:center;border-top:1px solid rgba(220,197,133,.45);padding-top:10px;color:#FFD779;font-weight:700;font-family:Georgia,"Noto Serif Devanagari",serif;font-size:clamp(14px,3.2vw,22px);line-height:1.6;}'
           '@media print{.ny-box{display:none}}')
    p = [f'<style>{css}</style>',
         '<div class="ny-box">',
         '<div class="ny-inst"><b>INSTITUTE OF LAW</b></div>',
         '<svg class="ny-svg" viewBox="56 8 608 402" role="img" aria-label="A golden balance scale weighing wealth against the flame of truth">',
         '<defs>',
         '<linearGradient id="nyGold" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF4C9"/><stop offset=".3" stop-color="#E3B75A"/><stop offset=".62" stop-color="#8A5F1B"/><stop offset=".82" stop-color="#D9AE55"/><stop offset="1" stop-color="#5E3F0E"/></linearGradient>',
         # userSpaceOnUse: seedhi (vertical) rekhaon par bhi gradient dikhe
         '<linearGradient id="nyPost" gradientUnits="userSpaceOnUse" x1="346" y1="0" x2="374" y2="0"><stop offset="0" stop-color="#5E3F0E"/><stop offset=".35" stop-color="#FFEFB8"/><stop offset=".6" stop-color="#C69A41"/><stop offset="1" stop-color="#4A310A"/></linearGradient>',
         '<linearGradient id="nyChain" gradientUnits="userSpaceOnUse" x1="0" y1="90" x2="0" y2="270"><stop offset="0" stop-color="#FFF0BE"/><stop offset="1" stop-color="#A67C2E"/></linearGradient>',
         '<radialGradient id="nyFlame" cx=".5" cy=".75" r=".6"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".45" stop-color="#FFD45A"/><stop offset="1" stop-color="#FF6A13"/></radialGradient>',
         '<radialGradient id="nyFlameGlow"><stop offset="0" stop-color="#FFC45A" stop-opacity=".7"/><stop offset="1" stop-color="#FFC45A" stop-opacity="0"/></radialGradient>',
         '<radialGradient id="nyRay" gradientUnits="userSpaceOnUse" cx="360" cy="92" r="330"><stop offset="0" stop-color="#FFDC8C" stop-opacity=".22"/><stop offset="1" stop-color="#FFDC8C" stop-opacity="0"/></radialGradient>',
         '</defs>',
         '<g class="ny-rays">' + "".join(f'<path d="M360 92L330 -240H390Z" fill="url(#nyRay)" transform="rotate({a} 360 92)"/>' for a in range(0, 360, 30)) + '</g>',
         '<ellipse cx="360" cy="398" rx="190" ry="16" fill="#000" opacity=".55"/>',
         # stambh (khambha) aur aadhaar
         '<path d="M352 96L346 360H374L368 96Z" fill="url(#nyPost)"/>',
         '<path d="M338 130H382M336 344H384" stroke="url(#nyGold)" stroke-width="9" stroke-linecap="round"/>',
         '<path d="M330 360H390L404 376H316Z" fill="url(#nyGold)"/><rect x="282" y="376" width="156" height="14" rx="4" fill="url(#nyGold)"/><rect x="258" y="390" width="204" height="14" rx="4" fill="url(#nyGold)"/>',
         '<path d="M360 28L370 54L360 78L350 54Z" fill="url(#nyGold)"/><circle cx="360" cy="22" r="7" fill="url(#nyGold)"/>',
         # jhukne wali dandi + dono palde
         '<g class="ny-beam">',
         '<path d="M140 89C230 92 300 80 360 80S490 92 580 89V96C490 100 420 106 360 106S230 100 140 96Z" fill="url(#nyGold)"/>',
         pan(140, coins, "ny-coins"), pan(580, diya, "ny-truth"),
         '</g>',
         '<circle cx="360" cy="92" r="17" fill="url(#nyGold)" stroke="#3A2608" stroke-width="2"/><circle cx="360" cy="92" r="5" fill="#2A1A06"/>',
         dust,
         '</svg>',
         '<div class="ny-text"><div class="ny-head">न्याय क्या है?</div><div class="ny-sub">WHAT IS JUSTICE</div>',
         '<div class="ny-caps">' + "".join(f'<div class="ny-cap" style="animation-delay:{i*5}s">{hi}<small>{en}</small></div>' for i, (hi, en) in enumerate(captions)) + '</div>',
         '<div class="ny-pre">भारत का संविधान हर नागरिक को वचन देता है<br><b style="color:#FFD779">न्याय — सामाजिक, आर्थिक और राजनीतिक</b></div>',
         '</div>',
         '<div class="ny-motto">“यहाँ कानून सिर्फ़ पढ़ा नहीं जाता, न्याय को जीना सीखा जाता है।”</div>',
         '</div>']
    return "".join(p)   # ek hi line: markdown ise code-block na samjhe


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
        
        # ⚖️ Law Department HERO header — logo (square), mantra, title aur taraju divider ek hi saaf card me
        _hero_size = max(int(logo_w), 170)
        header_html = f"""
        <div class="il-topbar il-loginbar">
            <div class="il-top-left">
                {law_round_logo_html(first_existing_logo_b64("logo pratap singh.png", "pratap singh.png", logo_file_path), min(int(logo_w), 96))}
                <div style="min-width:0;"><div class="il-top-mantra" style="font-size: clamp(14px, 4.2vw, {mantra_font_px}px);">{mantra}</div>
                <div class="il-top-title" style="font-size: clamp(17px, 5vw, {title_font_px}px);">{sys_title}</div></div>
            </div>
        </div>
        <div class="il-masthead">
            {nyay_taraju_html(first_existing_logo_b64("logo pratap singh.png", "pratap singh.png", logo_file_path))}
            <div class="il-pillars"><div><b>Justice</b><span>न्याय</span></div><div><b>Integrity</b><span>सत्यनिष्ठा</span></div><div><b>Confidentiality</b><span>गोपनीयता</span></div></div>
        </div>
        """
        st.markdown(header_html, unsafe_allow_html=True)

    # 📢 कॉलेज सूचना पटल (Official Notice Board)
    # 🟢 FIX: ab har line ke andar agar koi link (http/https/www) hai to use HTML-escape karne
    # ke baad clickable <a> tag me convert kar dete hain — Notice Board par click/touch karte hi
    # user seedhe us link ke page par (naye tab me) pahunch jaayega.
    formatted_notice = "".join([f"<p>{linkify_notice_line(line.strip())}</p>" for line in st.session_state.notice_text.split('\n') if line.strip()])
    st.markdown(f"""
        <div class="notice-board">
            <div class="notice-title"><span>सूचना पटल</span><small>Official Notice Board</small></div>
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
        with st.container():
            st.markdown(
                '<div class="law-login-marker"></div>'
                '<div class="law-login-head"><div class="seal">⚖️</div>'
                '<div class="t">Enter Secure Gateway Credentials</div>'
                '<div class="s">Authorized Access Only</div></div>',
                unsafe_allow_html=True
            )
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
        
        # ⚖️ Panel ke andar bhi Law Department style compact banner
        panel_header_html = f"""
        <div class="print-hide il-topbar">
            <div class="il-top-left">
                {law_round_logo_html(first_existing_logo_b64("logo pratap singh.png", "pratap singh.png", logo_file_path), min(int(logo_w), 72))}
                <div><div class="il-top-mantra" style="font-size: {mantra_font_px}px;">{mantra}</div>
                <div class="il-top-title" style="font-size: {title_font_px}px;">{sys_title}</div></div>
            </div>
            <div class="il-top-right">⚖ INSTITUTE OF LAW</div>
        </div>
        """
        st.markdown(panel_header_html, unsafe_allow_html=True)

    # 🚪 सक्रिय सत्र और लॉगआउट ब्लॉक
    st.markdown('<div class="print-hide">', unsafe_allow_html=True)
    col_top1, col_top2 = st.columns(2)
    with col_top1:
        st.markdown(f'<div class="il-session"><i></i><span>सक्रिय सत्र: <b>{username.upper()}</b> &nbsp;|&nbsp; भूमिका: <b>{role.upper()}</b></span></div>', unsafe_allow_html=True)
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
    elif role == "p1_role": allowed_panels = ["P1"]
    elif role == "p2_role": allowed_panels = ["P2"]
    elif role == "p3_role": allowed_panels = ["P3"]
    elif role == "p7_role": allowed_panels = ["P7"]
    elif role == "p8_role": allowed_panels = ["P8"]
    elif role == "p9_role": allowed_panels = ["P9"]

    active_tabs_names = [f"{p} : {get_panel_title(p)}" for p in allowed_panels if not st.session_state.get(f"hide_panel_{p}", False) or role == "full_admin"]
    
    if not active_tabs_names:
        st.warning("⚠️ वर्तमान में आपकी भूमिका के लिए कोई भी पैनल एक्टिव नहीं किया गया है।")
    else:
        _sb_logo_b64 = first_existing_logo_b64("logo pratap.png", logo_file_path)
        _sb_logo_inner = (f"<img src='{_sb_logo_b64}' alt='logo'>" if _sb_logo_b64 else "🏛️")
        st.sidebar.markdown(
            f"""
            <div class="sb-logo-row" style="padding:2px 2px 14px 2px; margin-bottom:10px; border-bottom:1px solid rgba(255,255,255,0.15);">
                <details class="sb-logo-wrap"><summary title="Tap: bada / chhota"><div class="sb-logo-sq">{_sb_logo_inner}</div></summary></details>
                <div style="line-height:1.25;">
                    <div style="font-size:13px; color:#E9C989; font-weight:700;">{username.upper()}</div>
                    <div style="font-size:11px; color:rgba(242,245,250,0.65);">{role.upper()} · {len(active_tabs_names)} Module{'s' if len(active_tabs_names) != 1 else ''} Active</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )
        # 🗂️ P7 ke 4 sub-panels (S7.1, S7.2, S7.3, S7.4) — har ek ek Foil Format hai, P7 ke THEEK niche
        _P7_SUB_FORMATS = {
            "↳ S7.1 : F1 - University Entry Foil": "University Entry Foil (Side-by-Side + Marks Entry)",
            "↳ S7.2 : F2 - CCE Foil (Code No.)": "CCE Foil - Code No. Format (CCE-I, II, III + Total + In Words)",
            "↳ S7.3 : F3 - CCE List (P-1 to P-6)": "CCE List - Paper-wise (P-1 to P-6)",
            "↳ S7.4 : F4 - CCE List (CCE-1/2/3 Detail)": "CCE List - Paper-wise Detail (CCE-1/2/3 + Total)",
        }
        _P7_SUBS = list(_P7_SUB_FORMATS.keys())
        # Sub-panels tabhi dikhenge jab unka parent panel (ya uska koi sub-panel) chuna ho
        _cur_nav = st.session_state.get("main_nav_choice") or (active_tabs_names[0] if active_tabs_names else "")
        _cur_pid = "P7" if _cur_nav in _P7_SUBS else str(_cur_nav).split(" : ")[0]
        _nav_options = []
        for _t in active_tabs_names:
            _nav_options.append(_t)
            _tid = _t.split(" : ")[0]
            if _tid == "P7" and _cur_pid == "P7":
                _nav_options.extend(_P7_SUBS)

        st.sidebar.markdown(
            "<style>"
            "section[data-testid='stSidebar'] .st-key-main_nav_choice label p{font-size:0.95rem !important;}"
            "</style>",
            unsafe_allow_html=True,
        )
        selected_tab_ui = st.sidebar.radio("🧭 Navigate Active Modules:", options=_nav_options, key="main_nav_choice")

        if selected_tab_ui in _P7_SUBS:
            # S7.x chuna -> panel P7 hi hai, sub-panel (Foil Format) yaad rakho
            current_panel_id = "P7"
            st.session_state["p7_sub_panel_choice"] = selected_tab_ui
        else:
            current_panel_id = selected_tab_ui.split(" : ")[0]
            if current_panel_id == "P7":
                st.session_state["p7_sub_panel_choice"] = None   # sirf P7 -> Data Entry Desk

        # ----------------------------------------------------------------------
        # P2: PANEL ADMISSION MODULE (Displays Only Content Explicitly Approved for P2)
        # ----------------------------------------------------------------------
        if current_panel_id == "P1":
            render_p1_master_list()

        elif current_panel_id == "P2":
            render_p1_list_manager()

        elif current_panel_id == "P3":
            st.header(f"🎓 {get_panel_title('P3')} (Admission Control & Payment Tracker)")
            
            # 🗄️ P3 ka data seedha Master Database (live_db) se aata hai — "Target Panel Visibility" ka koi filter nahi.
            #    (Sirf Dropout / Passout status wale students pehle ki tarah bahar rahenge.)
            # 🟢 Ab sabhi Status wale students (Regular, EX-STUDENT, Dropout, Passout) P3 me aate hain.
            #    Dropout / Passout default list me chhupe rehte hain — sirf "Status" filter me unhe chunne par dikhte hain.
            p2_authorized_db = live_db.copy()

            
            if p2_authorized_db.empty: 
                st.warning("⚠️ मास्टर डेटाबेस वर्तमान में खाली है, इसलिए P3 में दिखाने के लिए कोई डेटा उपलब्ध नहीं है।")
            else:
                if True:  # S3.2 ab seedha P3 hai (sub-panel nahi)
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
                
                    col_p2_0, col_p2_1, col_p2_2, col_p2_3, col_p2_4 = st.columns(5)

                    # 🎓 1. Academic Year scroll — 2020 se le kar Master DB ke sabse bade (latest) Admission Year tak.
                    #    Default = latest saal. Koi purana saal chunne par "Current Year" usi saal ke hisab se
                    #    dobara nikalta hai (Admission Year + Duration wala hi niyam), aur us saal ke BAAD
                    #    admission lene wale students list me nahi aate.
                    _p2_adm_num = pd.to_numeric(p2_authorized_db["Admission Year"], errors="coerce") if "Admission Year" in p2_authorized_db.columns else pd.Series(dtype=float)
                    _p2_adm_valid = _p2_adm_num.dropna()
                    _p2_ay_max = max(int(_p2_adm_valid.max()), 2020) if not _p2_adm_valid.empty else 2020
                    ay_list = [str(_y) for _y in range(2020, _p2_ay_max + 1)]
                    if st.session_state.get("p2_scroll_filter_academic_year_v2") not in ay_list:
                        st.session_state["p2_scroll_filter_academic_year_v2"] = ay_list[-1]
                    with col_p2_0:
                        p2_filter_ay = st.selectbox("1. Select Academic Year:", options=ay_list, key="p2_scroll_filter_academic_year_v2")
                    _p2_ay_int = int(p2_filter_ay)
                    # 🗓️ Academic Session = chuna gaya Academic Year + agla saal (2026 -> 2026-27, 2024 -> 2024-25)
                    p2_academic_session = f"{_p2_ay_int}-{str(_p2_ay_int + 1)[-2:]}"
                    if not _p2_adm_valid.empty:
                        if _p2_ay_int != int(_p2_adm_valid.max()):
                            p2_authorized_db = p2_authorized_db[~(_p2_adm_num > _p2_ay_int)].copy()
                            p2_authorized_db["Current Year"] = _vectorized_current_year(p2_authorized_db, _p2_ay_int).astype(str)
                        p2_authorized_db["Academic Year"] = p2_filter_ay
                    # Semester/Year filter ke liye saal Status ko chhod kar nikalta hai, taaki Dropout / Passout
                    # student bhi apne (Admission Year + Duration wale) year me mil sakein.
                    try:
                        p2_year_for_filter = _vectorized_current_year(p2_authorized_db.assign(Status=""), _p2_ay_int).astype(str)
                    except Exception:
                        p2_year_for_filter = p2_authorized_db.get("Current Year", pd.Series("", index=p2_authorized_db.index)).astype(str)
                    _p2_stat_col = p2_authorized_db["Status"] if "Status" in p2_authorized_db.columns else pd.Series("", index=p2_authorized_db.index)
                    p2_status_norm = _p2_stat_col.map(_upd_status_norm)

                    # 📚 2. Select Subject (Admission Year wala scroll hata diya gaya hai)
                    with col_p2_1:
                        subject_list = ["All Subjects"] + sorted([s for s in p2_authorized_db["Subject"].unique() if s and s.lower() != "nan"])
                        p2_filter_subject = st.selectbox("2. Select Subject:", options=subject_list, key="p2_scroll_filter_subject_v18")

                    temp_db_for_sem = p2_authorized_db.copy()
                    if p2_filter_subject != "All Subjects":
                        temp_db_for_sem = temp_db_for_sem[temp_db_for_sem["Subject"] == p2_filter_subject]

                    # 📅 3. Select Semester / Year — "Current Year" me 1st Year se le kar jo sabse bada year ho wahan tak,
                    #    aur har Year ke neeche uske 2 Semester (1st Year -> 1st Sem., 2nd Sem.; 2nd Year -> 3rd Sem., 4th Sem. ...)
                    def _p2_ord(_n):
                        return f"{_n}{'th' if 10 <= _n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(_n % 10, 'th')}"
                    _p2_cy_nums = []
                    if True:
                        for _v in p2_year_for_filter.reindex(temp_db_for_sem.index).astype(str):
                            _m = re.match(r"(?i)^\s*(\d+)\s*(?:st|nd|rd|th)\s*year\s*$", _v)
                            if _m:
                                _p2_cy_nums.append(int(_m.group(1)))
                    _p2_cy_max = max(_p2_cy_nums) if _p2_cy_nums else 0
                    p2_sem_to_year = {}
                    sem_year_list = ["All Semesters / Years"]
                    for _n in range(1, _p2_cy_max + 1):
                        _yl = f"{_p2_ord(_n)} Year"
                        sem_year_list.append(_yl)
                        for _s in (2 * _n - 1, 2 * _n):
                            _sl = f"{_p2_ord(_s)} Semester"
                            sem_year_list.append(_sl)
                            p2_sem_to_year[_sl] = _yl
                    if st.session_state.get("p2_scroll_filter_sem_year_v1") not in sem_year_list:
                        st.session_state["p2_scroll_filter_sem_year_v1"] = sem_year_list[0]
                    with col_p2_2:
                        p2_filter_sy = st.selectbox(
                            "3. Select Semester / Year:", options=sem_year_list, key="p2_scroll_filter_sem_year_v1",
                            format_func=lambda o: f"   ↳ {o}" if o in p2_sem_to_year else o,
                        )
                    # Semester chuna ho to uska Year (1st/2nd Semester -> 1st Year) se filter hota hai
                    p2_filter_cy = p2_sem_to_year.get(p2_filter_sy, p2_filter_sy)

                    with col_p2_3:
                        # 🟢 Fix: "Subject" ko yahan se hata diya gaya hai kyunki uska apna dedicated
                        # dropdown (2. Select Subject) upar hi maujood hai — dono jagah Subject rakhne se
                        # confusing double-filtering hoti thi. Ab "Subject" ki jagah is dropdown mein
                        # nahi dikhega (jab bhi "All Subjects" ho ya na ho, "Column Filter Target" hamesha
                        # baaki dusre columns hi dikhayega).
                        ignore_cols = ["Target Panel Visibility", "Uploaded File Name", "Uploaded File Type", "Subject"]
                        available_cols = [c for c in p2_authorized_db.columns if c not in ignore_cols]
                        p2_selected_col = st.selectbox("4. Select Column Filter Target:", options=available_cols, key="p2_scroll_filter_column_name_v18")
                
                    dependent_db = p2_authorized_db.copy()
                    if p2_filter_subject != "All Subjects":
                        dependent_db = dependent_db[dependent_db["Subject"] == p2_filter_subject]
                    if p2_filter_cy != "All Semesters / Years":
                        dependent_db = dependent_db[p2_year_for_filter.reindex(dependent_db.index) == p2_filter_cy]

                    with col_p2_4:
                        if p2_selected_col == "Status":
                            # Status me hamesha chaaron value dikhengi: Regular, EX-STUDENT, Dropout, Passout
                            # (data me koi aur alag likhi value ho to woh bhi neeche aa jayegi)
                            _p2_extra = sorted({str(v).strip() for v, n in zip(p2_authorized_db["Status"], p2_status_norm)
                                                if not n and str(v).strip() and str(v).strip().lower() != "nan"})
                            val_list = ["All Values"] + list(_UPD_STATUS_OPTS) + _p2_extra
                        else:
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
                
                    if p2_filter_subject != "All Subjects":
                        admission_display_db = admission_display_db[admission_display_db["Subject"] == p2_filter_subject]

                    if p2_filter_cy != "All Semesters / Years":
                        admission_display_db = admission_display_db[p2_year_for_filter.reindex(admission_display_db.index) == p2_filter_cy]

                    _p2_status_pick = p2_selected_col == "Status" and p2_selected_val != "All Values"
                    if _p2_status_pick and p2_selected_val in _UPD_STATUS_OPTS:
                        # "Regular" chunne par "Regular Student" jaisi spelling bhi aati hai
                        admission_display_db = admission_display_db[p2_status_norm.reindex(admission_display_db.index) == p2_selected_val]
                    elif p2_selected_val != "All Values":
                        admission_display_db = admission_display_db[admission_display_db[p2_selected_col] == p2_selected_val]
                    if not _p2_status_pick:
                        # Default (Status filter na chuna ho): Dropout / Passout pehle ki tarah list se bahar
                        admission_display_db = admission_display_db[~p2_status_norm.reindex(admission_display_db.index).isin(["Dropout", "Passout"])]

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
                    # 📚 Header line: "Subject (Current Year)" — Current Year list me dikhne wale students ka (jaise 1st Year)
                    _cy_vals = []
                    if "Current Year" in admission_display_db.columns:
                        _cy_vals = sorted({str(v).strip() for v in admission_display_db["Current Year"] if str(v).strip() and str(v).strip().lower() != "nan"})
                    _cy_txt = " / ".join(_cy_vals)
                    if p2_filter_sy in p2_sem_to_year:   # Semester chuna ho to header me wahi (jaise "1st Semester")
                        _cy_txt = p2_filter_sy
                    default_header_3 = f"{p2_filter_subject} ({_cy_txt})" if _cy_txt else f"{p2_filter_subject}"
                    default_header_4 = f"{p2_selected_col}: {p2_selected_val}" if p2_selected_val != "All Values" else ""

                    _h3_track_key = "_p2_h3_last_filters"
                    if st.session_state.get(_h3_track_key) != (p2_filter_ay, p2_filter_subject, p2_filter_sy, _cy_txt):
                        st.session_state["p2_custom_head_line_3_final_fixed"] = default_header_3
                        st.session_state[_h3_track_key] = (p2_filter_ay, p2_filter_subject, p2_filter_sy, _cy_txt)

                    _h4_track_key = "_p2_h4_last_filters"
                    if st.session_state.get(_h4_track_key) != (p2_selected_col, p2_selected_val):
                        st.session_state["p2_custom_head_line_4_final_fixed"] = default_header_4
                        st.session_state[_h4_track_key] = (p2_selected_col, p2_selected_val)

                    if st.session_state.p2_show_header_customizer_section:
                        st.caption("नीचे दिए गए बॉक्स में आप जो भी लिखेंगे, वह प्रिंट रिपोर्ट के पहले पेज पर सबसे ऊपर दिखाई देगा। "
                                    "बॉक्स 4 और 5 अपने आप ऊपर चुने गए Subject (और Current Year) तथा Column Filter Target/Filter Value के हिसाब से अपडेट होते हैं "
                                    "(बॉक्स 5 सिर्फ तभी दिखेगा जब 'Filter Value for...' में 'All Values' के अलावा कोई खास वैल्यू चुनी गई हो — जरूरत न हो तो वो print में गायब रहेगा, और उसकी जगह खाली रो नहीं बनेगी, बाकी लाइनें अपने आप ऊपर खिसक आएँगी)।")

                        col_tb0, col_tb1, col_tb2, col_tb3, col_tb4 = st.columns(5)
                        with col_tb0:
                            custom_header_inst = st.text_input("1. Institute का नाम (College नाम के ऊपर):", value="Institute of Law", key="p2_custom_head_line_inst_final_fixed")
                        with col_tb1:
                            custom_header_1 = st.text_input("2. हेडर लाइन 1 (उदा. कॉलेज का नाम):", value="Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)", key="p2_custom_head_line_1_final_fixed")
                        with col_tb2:
                            custom_header_2 = st.text_input("3. हेडर लाइन 2 (उदा. रिपोर्ट का प्रकार):", value="ADMISSION LIST", key="p2_custom_head_line_2_final_fixed")
                            st.caption(f"🗓️ Print me iske baad apne aap: Academic Session {p2_academic_session}")
                        with col_tb3:
                            custom_header_3 = st.text_input("4. Subject (Current Year):", value=default_header_3, key="p2_custom_head_line_3_final_fixed")
                        with col_tb4:
                            custom_header_4 = st.text_input(f"5. Select Column Filter Target: (Filter Value for '{p2_selected_col}'):", value=default_header_4, key="p2_custom_head_line_4_final_fixed")

                        render_print_header_style_controls()
                    else:
                        st.caption("🙈 यह सेक्शन फ़िलहाल छुपा हुआ है। (Unhide करने पर पिछली सेटिंग बनी रहेगी)")

                    custom_header_inst = st.session_state.get("p2_custom_head_line_inst_final_fixed", "Institute of Law")
                    custom_header_1 = st.session_state.get("p2_custom_head_line_1_final_fixed", "Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)")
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
                    p2_default_cols = [
                        "Application Number", "Student Abc Id", "Unique ID", "Roll No.", "Student Name", "Father Name", "Mother Name",
                        "Date of Birth", "Category", "Admission Category", "Subject", "Degree", "Branch",
                        "Mobile Number", "Email ID", "Address", "Enrollment No.", "Admssion & Enrollment Fees",
                        "Scholarship Name", "Payment Date", "Document Submit Status", "Remark"
                    ]
                    # 🆕 Ab Master DB ka har column (aur aapke jode hue Extra columns) yahan options me aata hai;
                    # pehle wali list hi default selected rehti hai.
                    all_possible_p2_cols = list(p2_default_cols)
                    for _c in [c for c in admission_display_db.columns if not str(c).startswith("_")] + list(st.session_state.get("p2_extra_cols", [])):
                        if _c not in all_possible_p2_cols:
                            all_possible_p2_cols.append(_c)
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

                    # 🔧 Multiselect ki value pehle hi tay: options me na bache column hata do (DB badalne / extra remove ke baad)
                    st.session_state[_ms_key] = [c for c in st.session_state.get(_ms_key, p2_default_cols) if c in all_possible_p2_cols]

                    if st.session_state.p2_show_columns_section:
                        # ➕ Extra Columns: kitne bhi naye (khali) column jodein — ye grid me type bhi kar sakte hain, print/Excel me aate hain
                        with st.expander("➕ Extra Column Jodein / Hatayein (Add / Remove Extra Columns)", expanded=False):
                            with st.form("p2_add_extra_col_form", clear_on_submit=True):
                                _p2_new_names = st.text_input(
                                    "नए Column का नाम (एक साथ कई जोड़ने हों तो comma , से अलग करें):",
                                    key="p2_extra_col_name_input"
                                )
                                _p2_add_clicked = st.form_submit_button("➕ Column Add Karein", use_container_width=True)
                            if _p2_add_clicked:
                                _p2_cur_extra = list(st.session_state.get("p2_extra_cols", []))
                                _p2_sel_now = list(st.session_state.get(_ms_key, []))
                                _p2_added, _p2_existing = [], []
                                for _nm in str(_p2_new_names).split(","):
                                    _nm = re.sub(r"[<>`\\]", "", _nm).strip()
                                    if not _nm:
                                        continue
                                    if _nm in _p2_cur_extra or _nm in _p2_added:
                                        continue
                                    if _nm in all_possible_p2_cols:
                                        _p2_existing.append(_nm)      # ye column pehle se list me hai — bas select kar do
                                        if _nm not in _p2_sel_now:
                                            _p2_sel_now.append(_nm)
                                        continue
                                    _p2_cur_extra.append(_nm)
                                    _p2_added.append(_nm)
                                    _p2_sel_now.append(_nm)
                                st.session_state["p2_extra_cols"] = _p2_cur_extra
                                st.session_state[_ms_key] = _p2_sel_now
                                st.session_state["_p2_extra_msg"] = (
                                    (f"✅ जोड़े गए: {', '.join(_p2_added)}. " if _p2_added else "")
                                    + (f"ℹ️ ये Column पहले से मौजूद थे (सिर्फ़ select किए गए): {', '.join(_p2_existing)}" if _p2_existing else "")
                                ).strip() or "⚠️ Column का नाम लिखें।"
                                st.rerun()
                            if st.session_state.get("_p2_extra_msg"):
                                st.info(st.session_state.pop("_p2_extra_msg"))
                            _p2_extra_now = list(st.session_state.get("p2_extra_cols", []))
                            if _p2_extra_now:
                                st.caption("आपके जोड़े हुए Extra Columns: " + " | ".join(_p2_extra_now))
                                if st.button("🗑️ Saare Extra Columns Hatao (Remove All Extra)", key="p2_remove_extra_cols_btn", use_container_width=True):
                                    _p2_rn_map = st.session_state.get("p2_grid_rename_map", {})
                                    for _xc in _p2_extra_now:
                                        _p2_rn_map.pop(_xc, None)
                                        st.session_state.pop(f"p2_grid_rename_{_xc}", None)
                                    st.session_state[_ms_key] = [c for c in st.session_state.get(_ms_key, []) if c not in _p2_extra_now]
                                    st.session_state["p2_extra_cols"] = []
                                    st.session_state.pop("p2_remark_live_editor_grid", None)
                                    st.rerun()
                            else:
                                st.caption("अभी कोई Extra Column नहीं जोड़ा गया है।")

                        # ड्रॉपडाउन लिस्ट जो स्क्रीन और प्रिंट दोनों को कंट्रोल करेगी (DB ke saare columns + aapke Extra columns)
                        chosen_render_cols = st.multiselect(
                            "रिपोर्ट में देखने के लिए आवश्यक कॉलम्स चुनें:",
                            options=all_possible_p2_cols,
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

                    chosen_render_cols = st.session_state.get("p2_columns_multiselect_dropdown_v20", p2_default_cols)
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

                    # 📷 "Student Photo" column me file ka naam/number nahi — asli photo dikhao (screen, print aur Excel me)
                    if not photo_col_toggle("photo_col_p2_list", PHOTO_COL in final_p2_render.columns):
                        final_p2_render = final_p2_render.drop(columns=[PHOTO_COL], errors="ignore")
                    else:
                        if PHOTO_COL not in final_p2_render.columns:
                            final_p2_render.insert(0, PHOTO_COL, "")
                        def _p3_photo_uri(_rec):
                            try:
                                _pf = student_photo_file(_rec)
                                return _photo_thumb_uri(_pf, os.path.getmtime(_pf), 240) if _pf else ""
                            except Exception:
                                return ""
                        final_p2_render[PHOTO_COL] = [_p3_photo_uri(_r) for _, _r in admission_display_db.iterrows()]
                        # 📷 Photo hamesha S. No. ke theek baad
                        final_p2_render = final_p2_render[[PHOTO_COL] + [c for c in final_p2_render.columns if c != PHOTO_COL]]
                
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
                    _p2_rn = st.session_state.get("p2_grid_rename_map", {})
                    _p2_extra_disp = [_p2_rn.get(c, c) for c in st.session_state.get("p2_extra_cols", []) if _p2_rn.get(c, c) in final_p2_render.columns]
                    lockable_cols = [c for c in final_p2_render.columns if c != remark_display_label and c not in _p2_extra_disp]
                    _p2_has_remark = remark_display_label in final_p2_render.columns
                    _p2_photo_label = _p2_rn.get(PHOTO_COL, PHOTO_COL)
                    _p2_img_cfg = {_p2_photo_label: st.column_config.ImageColumn(_p2_photo_label, width="small")} if _p2_photo_label in final_p2_render.columns else {}
                    if _p2_photo_label in final_p2_render.columns:
                        photo_download_picker(admission_display_db, "photo_pick_p2")
                    if _p2_has_remark or _p2_extra_disp:
                        # ✏️ Remark aur aapke jode hue Extra columns grid me hi type kiye ja sakte hain (baaki columns locked)
                        remark_col_config = None
                        if _p2_has_remark:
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
                            column_config={**(remark_col_config or {}), **_p2_img_cfg} or None,
                            key="p2_remark_live_editor_grid"
                        )
                        if _p2_has_remark:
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
                        st.dataframe(final_p2_render, use_container_width=True, hide_index=True, column_config=_p2_img_cfg or None)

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

                        # 📷 Student Photo column: header "Student Photo" apne aap 2 lines me wrap hota hai aur column photo jitna hi patla rehta hai
                        _p3_photo_label = st.session_state.get("p2_grid_rename_map", {}).get(PHOTO_COL, PHOTO_COL)
                        _photo_col_style = "width:56px; max-width:56px; white-space:normal; word-wrap:break-word; overflow-wrap:break-word;"

                        def _th_style(col_name):
                            base = f"border:1px solid #111; {_uniform_row_style} background:#f2f2f2; font-weight:bold; text-align:center; vertical-align:top;"
                            if col_name == _p3_photo_label:
                                return base + " " + _photo_col_style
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
                                if col == _p3_photo_label and val.startswith("data:image"):
                                    rows_html += f"<td style='border:1px solid #111; text-align:center; vertical-align:middle; padding:2px; {_photo_col_style}'><img src='{val}' style='width:42px; height:52px; object-fit:cover; display:block; margin:0 auto;'></td>"
                                else:
                                    rows_html += f"<td style='{_td_style(col, val)}'>{val}</td>"
                            rows_html += "</tr>"
                    
                        _p3_logo_uri = _p8_logo_uri()      # 🏛️ Institute logo (header ke left me)
                        _p3_logo_img = f'<img class="hd-logo" src="{_p3_logo_uri}" alt="">' if _p3_logo_uri else ""
                        _p3_logo_sp = '<div class="hd-sp"></div>' if _p3_logo_uri else ""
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
                                .hd-wrap {{ display: flex; align-items: center; gap: 12px; }}
                                .hd-logo {{ width: 85px; height: 85px; object-fit: contain; flex: none; }}
                                .hd-sp {{ width: 85px; flex: none; }}
                                .hd-text {{ flex: 1 1 auto; min-width: 0; text-align: center; }}
                                {header_style_css}
                                table {{ width: 100%; border-collapse: collapse; font-size: {p2_print_font_px}px; font-family: {p2_print_font_family}; margin-top: 10px; page-break-inside: auto; }}
                                thead {{ display: table-header-group; }}
                                tr {{ page-break-inside: avoid; page-break-after: auto; }}
                            </style>
                        </head>
                        <body>
                            <div class="custom-print-header">
                                <div class="hd-wrap">
                                    {_p3_logo_img}
                                    <div class="hd-text">
                                        {f'<div class="h-line-inst">{custom_header_inst}</div>' if custom_header_inst and custom_header_inst.strip() else ''}
                                        <div class="h-line-1">{custom_header_1}</div>
                                        <div class="h-line-3">{custom_header_3}</div>
                                        <div class="h-line-2">{custom_header_2}{' &ndash; ' if custom_header_2 and custom_header_2.strip() else ''}Academic Session {p2_academic_session}</div>
                                        {f'<div class="h-line-4">{custom_header_4}</div>' if custom_header_4 and custom_header_4.strip() else ''}
                                    </div>
                                    {_p3_logo_sp}
                                </div>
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
            
            p7_authorized_db = exclude_inactive_students(live_db).copy()

            # 🗂️ Sidebar me chuna gaya sub-panel (None = sirf P7 => Data Entry Desk; S7.x => us Foil Format ka generator)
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
                    with st.expander("👩‍🏫 Teacher Names — Class Teacher / Subject Teacher (Sign के नीचे छपेंगे)", expanded=bool(st.session_state.get("p7_teacher_open") or _p7_teacher_load().get("locked"))):
                        _tn = _p7_teacher_load()
                        _tn_locked = bool(_tn.get("locked"))
                        _tn_can = role in ["full_admin", "p7_role"]
                        st.caption("📌 **Class Teacher** का sign S7.3 व S7.4 की आख़िरी page पर, और **Subject Teacher** का sign S7.2 की आख़िरी page पर छपेगा (Print/PDF दोनों में)। "
                                   "Branch / Semester खाली छोड़ने का मतलब 'सभी'। **Class Teacher** उस Semester के सभी Papers पर लागू होता है; Class Teacher के लिए **3rd Year** चुनने पर वह 5th Sem. और 6th Sem. दोनों पर लागू होगा (1st Year = 1st+2nd Sem., 2nd Year = 3rd+4th Sem.)। **Subject Teacher** के लिए नीचे **Papers** बॉक्स में Paper का **नाम** चुनें — एक से ज़्यादा भी चुन सकते हैं (कुछ नहीं चुना = सभी Paper)। "
                                   "**Designation** (Guest Faculty / Visiting Faculty ...) नाम के नीचे छपेगी। नाम तभी छपेगा जब list 🔒 **Lock** होगी।")
                        _tn_sub_opts = [""]
                        for _c in ("Subject", "Branch"):
                            if _c in p7_authorized_db.columns:
                                _tn_sub_opts += sorted({" ".join(str(x).split()) for x in p7_authorized_db[_c].dropna().astype(str) if str(x).strip() and str(x).strip().lower() != "nan"} - set(_tn_sub_opts))
                        _tn_scope_opts = [""] + ["1st Sem.", "2nd Sem.", "3rd Sem.", "4th Sem.", "5th Sem.", "6th Sem.", "7th Sem.", "8th Sem.", "9th Sem.", "10th Sem.", "11th Sem.", "12th Sem.",
                                                 "1st Year", "2nd Year", "3rd Year", "4th Year", "5th Year", "6th Year"]
                        _tn_ver = st.session_state.get("p7_teacher_ver", 0)
                        _tn_dis = bool(_tn_locked or not _tn_can)
                        _tn_confirm_opts = ["Not Confirmation", "Confirmation"]

                        def _tn_paper_n(_scope):
                            _m = re.search(r"(\d+)", str(_scope))
                            if not _m:
                                return 6
                            _n = int(_m.group(1))
                            if "sem" in str(_scope).lower():
                                return 6 if _n <= 6 else 5
                            if "year" in str(_scope).lower():
                                return 6 if _n <= 3 else 5
                            return 6

                        def _tn_paper_labels(_course, _scope):
                            """{Paper ka NAAM: 'Paper k'} — naam wahi jo S7.1 me likha gaya; naam na mile to hi 'Paper k'."""
                            _out = {}
                            for _k in range(1, _tn_paper_n(_scope) + 1):
                                _nm = " ".join(str(_p7_subj_get(_scope, f"Paper {_k}", _course or None) or "").split())
                                _lab = _nm or f"Paper {_k}"
                                if _lab in _out:
                                    _lab = f"{_lab} (Paper {_k})"
                                _out[_lab] = f"Paper {_k}"
                            return _out

                        _tn_wk_key = f"p7_tn_work_{_tn_ver}"
                        if _tn_wk_key not in st.session_state:
                            st.session_state[_tn_wk_key] = [dict(_r, _id=_i) for _i, _r in enumerate(_tn.get("rows", []))]
                            st.session_state[_tn_wk_key + "_next"] = len(st.session_state[_tn_wk_key])
                        _tn_wk = st.session_state[_tn_wk_key]
                        st.session_state["p7_teacher_open"] = True
                        _tn_desig_opts = list(_tn.get("designations") or _P7_DEFAULT_DESIGNATIONS)

                        # ✏️ Jin rows ka form abhi khula hai (Edit dabaya ya naya Teacher joda) — Save/Cancel ke baad band
                        _tn_ed_key = f"p7_tn_edit_{_tn_ver}"
                        _tn_ed = st.session_state.setdefault(_tn_ed_key, [])
                        _tn_saved = _tn.get("rows", [])

                        # 📋 Saved list: S.No | ✏️ Edit | Type | Branch/Subject | Semester/Year | Papers | Designation | Teacher का नाम | Place
                        if _tn_saved:
                            _tn_w = [0.55, 0.85, 1.1, 1.3, 1.0, 1.4, 1.1, 1.5, 0.9]
                            _tn_hc = st.columns(_tn_w)
                            for _hcol, _ht in zip(_tn_hc, ["S.No", "✏️ Edit", "Type", "Branch/Subject", "Semester/Year", "Papers", "Designation", "Teacher का नाम", "Place"]):
                                _hcol.markdown(f"**{_ht}**")
                            for _si, _x in enumerate(_tn_saved):
                                _ps = [_q.strip() for _q in str(_x.get("paper", "") or "").split(",") if _q.strip()]
                                _pn = [next((_l for _l, _v in _tn_paper_labels(_x.get("course", ""), _x.get("scope", "")).items() if _p7_tn_paper(_v) == _p7_tn_paper(_q)), _q) for _q in _ps]
                                _rc = st.columns(_tn_w)
                                _rc[0].write(str(_si + 1))
                                if _tn_locked or not _tn_can:
                                    _rc[1].button("🔒", key=f"p7tn_edit_{_tn_ver}_{_si}", disabled=True, use_container_width=True)
                                elif _si in _tn_ed:
                                    _rc[1].caption("✏️ खुला है")
                                else:
                                    if _rc[1].button("✏️ Edit", key=f"p7tn_edit_{_tn_ver}_{_si}", use_container_width=True):
                                        if any(_w_["_id"] == _si for _w_ in _tn_wk):
                                            _tn_ed.append(_si)
                                        st.rerun()
                                _rc[2].write(_x.get("type", ""))
                                _rc[3].write(_x.get("course", "") or "सभी")
                                _rc[4].write(_x.get("scope", "") or "सभी")
                                _rc[5].write(", ".join(_pn) if _pn else ("सभी" if _x.get("type") == "Subject Teacher" else "—"))
                                _rc[6].write(_x.get("designation", ""))
                                _rc[7].write(_x.get("name", ""))
                                _rc[8].write(_x.get("place", ""))

                        _tn_del = None
                        for _r in ([] if _tn_locked else [_w_ for _w_ in _tn_wk if _w_["_id"] in _tn_ed]):
                            _i = _r["_id"]
                            _kp = f"p7tn_{_tn_ver}_{_i}"
                            with st.container(border=True):
                                st.markdown(f"**✏️ S.No {_i + 1} बदल रहे हैं**" if _i < len(_tn_saved) else "**➕ नया Teacher**")
                                _c1, _c2, _c3 = st.columns([1, 1.4, 1])
                                _r["type"] = _c1.selectbox("Type", _P7_TEACHER_ROLES, index=(_P7_TEACHER_ROLES.index(_r.get("type")) if _r.get("type") in _P7_TEACHER_ROLES else 1), key=_kp + "_type", disabled=_tn_dis)
                                _co = _tn_sub_opts + ([_r.get("course")] if _r.get("course") and _r.get("course") not in _tn_sub_opts else [])
                                _r["course"] = _c2.selectbox("Branch/Subject (खाली = सभी)", _co, index=_co.index(_r.get("course") or ""), key=_kp + "_course", disabled=_tn_dis)
                                _so = _tn_scope_opts + ([_r.get("scope")] if _r.get("scope") and _r.get("scope") not in _tn_scope_opts else [])
                                _r["scope"] = _c3.selectbox("Semester/Year (खाली = सभी)", _so, index=_so.index(_r.get("scope") or ""), key=_kp + "_scope", disabled=_tn_dis)

                                if _r["type"] == "Subject Teacher":
                                    _lab = _tn_paper_labels(_r["course"], _r["scope"])
                                    _have = {_p7_tn_paper(_x) for _x in str(_r.get("paper", "") or "").split(",") if _x.strip()}
                                    _dflt = [_l for _l, _v in _lab.items() if _p7_tn_paper(_v) in _have]
                                    _pick = st.multiselect("Papers (Paper का नाम चुनें — कुछ नहीं चुना = सभी Paper)",
                                                           list(_lab.keys()), default=_dflt, key=f"{_kp}_pap_{abs(hash((_r['course'], _r['scope'])))}", disabled=_tn_dis)
                                    _r["paper"] = ",".join(_lab[_l] for _l in _pick)
                                else:
                                    _r["paper"] = ""
                                    st.caption("Class Teacher उस Semester के सभी Papers पर लागू होता है।")

                                _d1, _d2, _d2b, _d3 = st.columns([1.1, 1.5, 1.1, 0.9])
                                _do = [""] + _tn_desig_opts + ([_r.get("designation")] if _r.get("designation") and _r.get("designation") not in _tn_desig_opts else [])
                                _r["designation"] = _d1.selectbox("Designation", _do, index=_do.index(_r.get("designation") or ""), key=_kp + "_desig", disabled=_tn_dis)
                                _r["name"] = _d2.text_input("Teacher का नाम", value=_r.get("name", ""), key=_kp + "_name", disabled=_tn_dis)
                                _r["place"] = _d2b.text_input("Place (S7.1 में छपेगा)", value=_r.get("place", ""), key=_kp + "_place", disabled=_tn_dis)
                                _rm = _d3.selectbox("🗑️ Row हटाएँ", _tn_confirm_opts, key=_kp + "_del", disabled=_tn_dis)
                                if _rm == "Confirmation" and not _tn_dis:
                                    _tn_del = _i
                        if _tn_del is not None:
                            st.session_state[_tn_wk_key] = [_x for _x in _tn_wk if _x["_id"] != _tn_del]
                            if _tn_del in _tn_ed:
                                _tn_ed.remove(_tn_del)
                            st.rerun()
                        if not _tn_saved and not _tn_ed and not _tn_locked:
                            st.info("अभी कोई Teacher नहीं जुड़ा। नीचे '➕ नया Teacher जोड़ें' दबाएँ।")

                        def _tn_rows_from(_rows):
                            _o = []
                            for _r in _rows:
                                _nm = " ".join(str(_r.get("name", "") or "").split())
                                if _r.get("type") in _P7_TEACHER_ROLES and _nm:
                                    _o.append({"type": _r["type"], "course": _r.get("course", "") or "", "scope": _r.get("scope", "") or "",
                                               "paper": _r.get("paper", "") if _r["type"] == "Subject Teacher" else "",
                                               "designation": _r.get("designation", "") or "", "place": " ".join(str(_r.get("place", "") or "").split()), "name": _nm})
                            return _o

                        if not _tn_can:
                            st.info("🔒 Teacher list सिर्फ़ Full Admin / P7 role बदल सकते हैं।")
                        else:
                            if not _tn_locked:
                                _a1, _a2 = st.columns([1, 1.4])
                                with _a1:
                                    if st.button("➕ नया Teacher जोड़ें", key="p7_teacher_addrow", use_container_width=True):
                                        _nid = st.session_state.get(_tn_wk_key + "_next", len(_tn_wk))
                                        st.session_state[_tn_wk_key + "_next"] = _nid + 1
                                        _tn_wk.append({"_id": _nid, "type": "Subject Teacher", "course": "", "scope": "", "paper": "", "designation": "", "place": "", "name": ""})
                                        _tn_ed.append(_nid)
                                        st.rerun()
                                with _a2:
                                    _nd_c1, _nd_c2 = st.columns([2, 1])
                                    _nd = _nd_c1.text_input("नई Designation जोड़ें", key=f"p7_tn_newdesig_{_tn_ver}", placeholder="जैसे: Guest Lecturer", label_visibility="collapsed")
                                    if _nd_c2.button("➕ Designation", key="p7_tn_adddesig", use_container_width=True):
                                        _ndv = " ".join(str(_nd).split())
                                        if _ndv and _ndv.lower() not in [_x.lower() for _x in _tn_desig_opts]:
                                            _tn["designations"] = _tn_desig_opts + [_ndv]
                                            _p7_teacher_save(_tn)
                                        st.rerun()
                            _tn_c1, _tn_c2 = st.columns(2)
                            with _tn_c1:
                                if not _tn_locked and _tn_ed:
                                    _sv1, _sv2 = st.columns([2, 1])
                                    if _sv1.button("💾 List Save करें", key="p7_teacher_save", use_container_width=True):
                                        _tn["rows"] = _tn_rows_from(_tn_wk)
                                        _p7_teacher_save(_tn)
                                        st.session_state["p7_teacher_ver"] = _tn_ver + 1
                                        st.rerun()
                                    if _sv2.button("↩️ Cancel", key="p7_teacher_cancel", use_container_width=True):
                                        st.session_state["p7_teacher_ver"] = _tn_ver + 1   # bina save kiye badlav hata do
                                        st.rerun()
                            with _tn_c2:
                                if _tn_locked:
                                    if st.button("🔓 Unlock करें (बदलाव के लिए)", key="p7_teacher_unlock", use_container_width=True):
                                        _tn["locked"] = False
                                        _p7_teacher_save(_tn)
                                        st.rerun()
                                else:
                                    if st.button("🔒 List Lock करें (नाम छपने लगेंगे)", key="p7_teacher_lock", type="primary", use_container_width=True):
                                        _tn["rows"] = _tn_rows_from(_tn_wk)
                                        _tn["locked"] = True
                                        _p7_teacher_save(_tn)
                                        st.session_state["p7_teacher_ver"] = _tn_ver + 1
                                        st.rerun()
                        st.caption("🔒 **Locked** — नाम Sign के नीचे छप रहे हैं।" if _tn_locked else "🔓 **Unlocked** — नाम अभी नहीं छपेंगे (सिर्फ़ Sign की लाइन)। बदलाव के लिए list में ✏️ Edit दबाएँ; Lock करने पर नाम छपेंगे और Edit बंद हो जाएगा।")
                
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
                    "Branch",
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
                    st.info("📄 **Foil Sheets:** sidebar me P7 ke theek niche **S7.1, S7.2, S7.3, S7.4** me se jo format chahiye wo chunein — har sub-panel me ek Foil Format ka generator hai.")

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
                            _rs_over = confirm_select("Pehle se saved marks ko bhi upload wale marks se badal do? (Confirmation = badal do; Not Confirmation = sirf khali jagah bharegi)", key="p7_cce_restore_over_sel")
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
                                    _dl_ok = confirm_select("Delete ki pushti (Confirmation) chunein:", key="p7_cce_backup_del_sel_v2")
                                else:
                                    st.caption("Backup file ab bhi dobara ban jaayegi jab agli baar marks Save honge।")
                                    _dl_ok = confirm_select("Is Session ki Backup file delete karni hai? (Confirmation chunein)", key="p7_cce_backup_del_ok_sel_v2")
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
                
                # Format ab sidebar ke sub-panel (S7.x) se tay hota hai
                foil_format_type = _P7_SUB_FORMATS[_p7_sub]

                # 🔠 Font Resize — sabhi 5 print formats ke table/data text par lagu hota hai
                p7_font_scale = st.number_input(
                    "🔠 Print Font Size (%) — 100% = default size:",
                    min_value=60, max_value=160, value=int(st.session_state.get("p7_print_font_scale", 100)),
                    step=5, key="p7_print_font_scale"
                )
                _p7fs = lambda px: round(px * p7_font_scale / 100.0, 1)
                p7_font_choice = st.selectbox("🔤 Table Text Font Family:", list(PRINT_FONT_FAMILIES.keys()), key="p7_print_font_family")
                p7_ff = PRINT_FONT_FAMILIES[p7_font_choice]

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



                # 🟢 P7: Subject Filter se pehle "Column Scroll List" — user pehle yeh chunega
                # ki kis column (Subject / Branch) ke aadhar par filter karna hai,
                # us column ke unique values ki list neeche dropdown me aa jaayegi.
                p7_filter_column_options = [
                    "Subject", "Branch"
                ]
                p7_available_filter_columns = [c for c in p7_filter_column_options if c in render_df.columns]
                if not p7_available_filter_columns:
                    p7_available_filter_columns = ["Subject"]

                selected_filter_column = st.selectbox(
                    "🗂️ Select Column to Filter By (Subject / Branch):",
                    options=p7_available_filter_columns,
                    format_func=lambda c: "Branch (Major)" if c == "Branch" else c,
                    key="p7_foil_filter_column_select"
                )

                col_p7_1, col_p7_2 = st.columns(2)
                with col_p7_1:
                    if selected_filter_column in render_df.columns:
                        unique_subjects = sorted(list(set(render_df[selected_filter_column].dropna().astype(str).str.strip())))
                    else:
                        unique_subjects = []
                    selected_subject = st.selectbox(f"📚 Select {'Branch (Major)' if selected_filter_column == 'Branch' else selected_filter_column} Filter:", options=["All Subjects"] + [s for s in unique_subjects if s != ""], key="p7_foil_subject_filter")
                    st.session_state["p7_active_course"] = "" if selected_subject == "All Subjects" else selected_subject
                with col_p7_2:
                    custom_year_options = [
                        "All Years", "1st Sem.", "2nd Sem.", "3rd Sem.", "4th Sem.", "5th Sem.", "6th Sem.", 
                        "7th Sem.", "8th Sem.", "9th Sem.", "10th Sem.", "11th Sem.", "12th Sem.",
                        "1st Year", "2nd Year", "3rd Year", "4th Year", "5th Year", "6th Year"
                    ]
                    chosen_option = st.selectbox("📅 Select Semester / Year Scope:", options=custom_year_options, key="p7_foil_year_filter")

                # 🗓️ Session (sab sub-panels me): scroll karke chunein. Foil par sirf S7.2 (F2), S7.3 (F3), S7.4 (F4) me "FOIL" ke upar dikhega, baaki me dikhega nahi.
                import datetime as _dt_sess
                _sess_today = _dt_sess.date.today()
                _sess_y0 = _sess_today.year if _sess_today.month >= 6 else _sess_today.year - 1
                _p7_sess_opts = [f"{_y}-{str(_y + 1)[-2:]}" for _y in range(2018, 2041)]
                _p7_sess_def = f"{_sess_y0}-{str(_sess_y0 + 1)[-2:]}"
                if st.session_state.get("p7_session_pick") not in _p7_sess_opts:
                    st.session_state["p7_session_pick"] = _p7_sess_def if _p7_sess_def in _p7_sess_opts else _p7_sess_opts[-1]
                st.selectbox("🗓️ Session चुनें:", options=_p7_sess_opts, key="p7_session_pick")
                    
                max_marks = "20"

                if st.button("🔄 Generate Foil Sheet Now", type="primary", use_container_width=True, key="p7_foil_generate_btn"):
                    st.session_state.cce_foil_generated = True
                st.markdown('</div>', unsafe_allow_html=True)
                        
                if st.session_state.get("cce_foil_generated", False):
                    foil_data_df = render_df.copy()
                    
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
                    
                    # 1. पहले चुने गए Column (Subject / Branch) के आधार पर फ़िल्टर करें
                    if selected_subject != "All Subjects" and selected_filter_column in foil_data_df.columns:
                        foil_data_df = foil_data_df[foil_data_df[selected_filter_column].astype(str).str.strip() == selected_subject]
                    
                    # 🟢 2. Semester / Year Scope के आधार पर फ़िल्टर करें
                    # 🟢 Fix: पहले यहाँ "Year == साल" के साथ "Status == 'Regular Student'" (exact match)
                    # की भी जरूरत पड़ती थी, और EX-STUDENT वाली condition कभी सही मैच ही नहीं करती थी
                    # (EX-STUDENT का Year हमेशा सीधा "EX-STUDENT" सेट होता है, "2nd Year" जैसा नहीं) —
                    # यही वजह थी कि P10 जैसा ही यह Semester/Year Scope सिस्टम भी काम नहीं कर रहा था।
                    # अब सीधा सिर्फ "Year" कॉलम से मैच किया जाता है।
                    # 🆕 EX-STUDENT rule (sirf CCE / P7 me): Master Data ke "Status" column me EX-STUDENT likha ho to
                    # student apne current year me nahi, ek year PICHHLE year (aur uske 2 Sem.) me dikhega.
                    # Jaise: Current Year = 2nd Year + Status EX-STUDENT  =>  1st Year / 1st Sem. / 2nd Sem. me dikhega, 2nd Year me nahi.
                    # Jinka course Duration poora ho chuka hai (Year = "EX-STUDENT") wo apne aakhri year me dikhenge.
                    # 1st Year wale ex-student pichhla year hone ki wajah se 1st Year me hi rahenge.
                    # Master Database / baaki panels ka "Current Year" waisa hi rahta hai — badlav sirf CCE list ke filter me hai.
                    def _p7_cce_effective_year(_yr, _stt, _dur):
                        _yr_s = str(_yr).strip()
                        if re.sub(r"[^A-Z]", "", str(_stt).upper()) != "EXSTUDENT":
                            return _yr_s
                        _ord = {1: "1st Year", 2: "2nd Year", 3: "3rd Year", 4: "4th Year", 5: "5th Year", 6: "6th Year"}
                        _m = re.match(r"(?i)^\s*(\d+)\s*(?:st|nd|rd|th)\s*year\s*$", _yr_s)
                        if _m:
                            _n = max(int(_m.group(1)) - 1, 1)
                            return _ord.get(_n, f"{_n}th Year")
                        if _yr_s.upper() == "EX-STUDENT":
                            try:
                                _n = int(float(str(_dur).strip()))
                                return _ord.get(_n, f"{_n}th Year")
                            except Exception:
                                return _yr_s
                        return _yr_s

                    if not foil_data_df.empty and "Status" in foil_data_df.columns:
                        _dur_col = "Duretion" if "Duretion" in foil_data_df.columns else ("Duration" if "Duration" in foil_data_df.columns else None)
                        foil_data_df["Year"] = [
                            _p7_cce_effective_year(_y, _s, (foil_data_df[_dur_col].iloc[_i] if _dur_col else ""))
                            for _i, (_y, _s) in enumerate(zip(foil_data_df["Year"], foil_data_df["Status"]))
                        ]

                    if chosen_option != "All Years":
                        foil_data_df = foil_data_df[
                            foil_data_df["Year"].astype(str).str.strip().str.upper() ==
                            str(target_db_year).strip().upper()
                        ]
                    
                    # 🆕 Asli Roll No. pehle hi bacha lo (khali roll khali hi dikhega)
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

                        if foil_format_type == "University Entry Foil (Side-by-Side + Marks Entry)":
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
                                _u_ctx0 = f"{st.session_state.get('p7_active_course', '')}|{_p7_subj_ctx(chosen_option, _u_pk0)}"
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
                            # 👩‍🏫 Name of Examiner = Subject Teacher "Naam (Designation)" ; Place = Teacher list ka Place (list Lock hone par)
                            _u_tn_nm = _p7_teacher_name("Subject Teacher", selected_subject, chosen_option, _u_paper_key)
                            _u_tn_ds = _p7_teacher_desig("Subject Teacher", selected_subject, chosen_option, _u_paper_key)
                            _u_tn_pl = _p7_teacher_place("Subject Teacher", selected_subject, chosen_option, _u_paper_key)
                            _u_exam_txt = (_h_u.escape(_u_tn_nm) + (f" ({_h_u.escape(_u_tn_ds)})" if _u_tn_ds else "")) if _u_tn_nm else ""
                            _u_exam_html = (f"<div>Name of Examiner: <b style='border-bottom:1px solid #000;'>{_u_exam_txt}</b></div>" if _u_exam_txt
                                            else "<div>Name of Examiner...........................................................</div>")
                            _u_place_html = (f"<span>Place: <b style='border-bottom:1px solid #000;'>{_h_u.escape(_u_tn_pl)}</b></span>" if _u_tn_pl
                                             else "<span>Place............................................</span>")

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
                                    "<div class='clg'>Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)</div>"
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
                                    + _u_exam_html +
                                    "<div style='display:flex;justify-content:space-between;margin-top:3px;'>" + _u_place_html +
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
body.entry td.ed { text-align:right !important; padding-right:8px !important; direction:ltr; unicode-bidi:plaintext; }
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

                            # 📥📤 Excel Download / Upload (chuna hua CCE ke marks)
                            _u_xcol = f"{_u_cce} Marks"
                            _u_xrows = [{"S.No.": _i + 1, "Roll No./Unique ID": _u_rolls[_i], "Student Name": _u_clean(records_list[_i].get("Student Name", "")),
                                         "Application No.": _u_apps[_i], _u_xcol: _u_marks[_i]} for _i in range(_u_total_n)]
                            _u_xdf = pd.DataFrame(_u_xrows, columns=["S.No.", "Roll No./Unique ID", "Student Name", "Application No.", _u_xcol])
                            _u_xdf_b = _u_xdf.copy(); _u_xdf_b[_u_xcol] = ""
                            _u_xname = _p15_safe(f"S7.1 {_u_cce} {_u_paper_label} - {selected_subject} {_u_scope_lbl} - {st.session_state.get('p7_session_pick', '')}".replace("  ", " "))
                            _p7_xl_panel("p7_uef", _u_xdf, _u_xdf_b, _u_xname, _u_apps, _u_rolls, [_u_xcol], bool(_u_can_edit and _u_paper_key),
                                         "p7_uef_fill", _u_data_sig, lambda r: r[0], "p7_uef_status",
                                         f"1️⃣ Excel Download करें → 2️⃣ '{_u_xcol}' column में numbers भरें (नंबर या AB) → 3️⃣ यहाँ Upload करके 'foil में भरें' दबाएँ → 4️⃣ जाँचकर foil का 💾 Save दबाएँ। (Application No. / Roll No. column बदलें नहीं; सिर्फ़ चुने हुए {_u_cce} के marks सेव होते हैं।)")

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
                                                st.session_state["p7_uef_status"] = f"❌ {pd.Timestamp.now(tz='Asia/Kolkata').strftime('%I:%M %p')} Upload fail: {_u_ocr_err}"
                                                st.session_state["p7_uef_err"] = _u_ocr_err
                                                st.rerun()
                                            else:
                                                _u_match = _p7_match_ocr(_u_ocr_rows, _u_rolls)
                                                _u_fill_marks, _u_hit = [], 0
                                                for _i in range(_u_total_n):
                                                    _o = _u_match[_i]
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
                                _f5_n_roll = sum(1 for _r in records_list if str(_r.get("_orig_roll", "")).strip() not in ("", "nan", "None"))
                                _f5_first_hdr = "Roll No." if _f5_n_roll > 0 else "Unique ID"
                                _f5_uid_th = f'<th rowspan="2">{_f5_first_hdr}</th>' if _f5_show_uid else ""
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
                                    '<div class="clg">Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)</div>'
                                    f'<div class="meta" style="display:flex;justify-content:space-between;gap:12px;"><span><b>Examination:</b> {_f5_exam_h}</span><span><b>Session:</b> {_html_f5.escape(str(st.session_state.get("p7_session_pick", "")))}</span></div>'
                                    f'<div class="meta"><b>Subject:</b> {_f5_subj_h}</div>'
                                )

                                # 📄 Marks pages (Code No. foil)
                                f5_pages_html = ""
                                _f5_sign_html = _p7_teacher_sign_html("Subject Teacher", _p7_teacher_name("Subject Teacher", selected_subject, chosen_option, _f5_paper), _p7_teacher_desig("Subject Teacher", selected_subject, chosen_option, _f5_paper))
                                for _pstart in range(0, _f5_total, F5_ROWS_PER_PAGE):
                                    _rows_html = ""
                                    for _code in range(_pstart + 1, min(_pstart + F5_ROWS_PER_PAGE, _f5_total) + 1):
                                        _rv = _f5_nan(records_list[_code - 1].get("Roll No.", ""))
                                        _rcls = "" if (_rv.isdigit() or not _rv) else " class='l nm'"
                                        _uid_td = ""
                                        if _f5_show_uid:
                                            # Pehla column: asli Roll No. (khali ho to Unique ID); doosra column: sirf Student Name
                                            _rec5 = records_list[_code - 1]
                                            _uid_raw = _rec5.get("Unique Id", _rec5.get("Unique ID", ""))
                                            _roll5 = _f5_nan(_rec5.get("_orig_roll", ""))
                                            _uid_td = f"<td>{_roll5 if _f5_first_hdr == 'Roll No.' else _f5_nan(_uid_raw)}</td>"
                                            _rv = _f5_nan(_rec5.get("Student Name", "")).upper()
                                            _rcls = " class='l nm'"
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
                                            <th rowspan="2">{"Student Name" if _f5_show_uid else _f5_roll_hdr}</th>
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
                                      {_f5_sign_html if (_pstart + F5_ROWS_PER_PAGE >= _f5_total) else ""}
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
body.entry td.ed { text-align:right !important; padding-right:8px !important; direction:ltr; unicode-bidi:plaintext; }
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

                                # 📥📤 Excel Download / Upload (CCE-I / II / III)
                                _f5_rolls = []
                                for _r in records_list:
                                    if _f5_show_uid:
                                        _f5_rolls.append(_f5_clean(_r.get("_orig_roll", "")) if _f5_first_hdr == "Roll No." else _f5_clean(_r.get("Unique Id", _r.get("Unique ID", ""))))
                                    else:
                                        _f5_rolls.append(_f5_clean(_r.get("Roll No.", "")))
                                _f5_xc = ["CCE-I", "CCE-II", "CCE-III"]
                                _f5_xrows = []
                                for _i, _r in enumerate(records_list):
                                    _d = {"S.No.": _i + 1, "Roll No./Unique ID": _f5_rolls[_i], "Student Name": _f5_clean(_r.get("Student Name", "")), "Application No.": _f5_apps[_i]}
                                    for _c, _cn in enumerate(_f5_xc):
                                        _d[_cn] = _f5_vals[_i][_c]
                                    _d["Total (auto)"] = _f5_calc_total(_f5_vals[_i])
                                    _f5_xrows.append(_d)
                                _f5_xdf = pd.DataFrame(_f5_xrows, columns=["S.No.", "Roll No./Unique ID", "Student Name", "Application No."] + _f5_xc + ["Total (auto)"])
                                _f5_xdf_b = _f5_xdf.copy()
                                for _cn in _f5_xc + ["Total (auto)"]:
                                    _f5_xdf_b[_cn] = ""
                                _f5_xname = _p15_safe(f"S7.2 {_f5_paper} - {_f5_exam} - {st.session_state.get('p7_session_pick', '')}".replace("  ", " "))
                                _p7_xl_panel("p7_f5", _f5_xdf, _f5_xdf_b, _f5_xname, _f5_apps, _f5_rolls, _f5_xc, bool(_f5_can_edit and _f5_paper),
                                             "p7_f5_fill", _f5_data_sig, lambda r: r, "p7_f5_status",
                                             "1️⃣ Excel Download करें → 2️⃣ CCE-I / CCE-II / CCE-III में numbers भरें (नंबर या AB) → 3️⃣ यहाँ Upload करके 'foil में भरें' दबाएँ → 4️⃣ जाँचकर foil का 💾 Save दबाएँ। (Total अपने-आप बनता है; Application No. / Roll No. column बदलें नहीं। Save के लिए ऊपर Subject/Paper चुनना ज़रूरी है।)")
                                _f5_comp = _p7_get_foil_component()
                                if _f5_comp is None:
                                    st.error("⚠️ Foil component बन नहीं पाया (फ़ाइल लिखने की अनुमति नहीं)। कृपया सुनिश्चित करें कि app वाला folder writable है।")
                                else:
                                    _f5_ret = _f5_comp(
                                        css=_f5_css, marks_html=f5_pages_html, sign_html=f5_sign_html,
                                        prefill_html=_f5_fill_html, topn=int(F5_TOPN), data_sig=_f5_data_sig,
                                        dom_sig=_f5_dom_sig, can_save=bool(_f5_can_edit and _f5_paper),
                                        status=st.session_state.get("p7_f5_status", ""),
                                        fill=(st.session_state.get("p7_f5_fill") if (st.session_state.get("p7_f5_fill") or {}).get("sig") == _f5_data_sig else None),
                                        key="p7_f5_foil_component", default=None
                                    )
                                    # 📤 / 📷 Image se aaya hua data -> OCR -> cells me bharne ke liye wapas bhejo
                                    if isinstance(_f5_ret, dict) and _f5_ret.get("action") == "ocr" and _f5_can_edit:
                                        _f5_nonce_o = str(_f5_ret.get("nonce"))
                                        if st.session_state.get("p7_f5_last_ocr_nonce") != _f5_nonce_o:
                                            st.session_state["p7_f5_last_ocr_nonce"] = _f5_nonce_o
                                            if _f5_ret.get("sig") != _f5_data_sig:
                                                st.session_state["p7_f5_status"] = "⚠️ List बदल गई थी, दोबारा Upload करें"
                                                st.rerun()
                                            else:
                                                with st.spinner("🔍 Image से numbers पढ़े जा रहे हैं..."):
                                                    _f5_ocr_rows, _f5_ocr_err = _p7_f7_ocr_image(_f5_ret.get("image"), 1)
                                                if _f5_ocr_err:
                                                    st.session_state["p7_f5_status"] = f"❌ {pd.Timestamp.now(tz='Asia/Kolkata').strftime('%I:%M %p')} Upload fail: {_f5_ocr_err}"
                                                    st.rerun()
                                                else:
                                                    _f5_match = _p7_match_ocr(_f5_ocr_rows, _f5_rolls)
                                                    _f5_fm, _f5_hit = [], 0
                                                    for _i in range(_f5_total):
                                                        _o = _f5_match[_i]
                                                        _flat = ["", "", ""]
                                                        if _o is not None:
                                                            _f5_hit += 1
                                                            _pv = ((_o.get("papers") or [[]])[0]) or []
                                                            for _c, _cv in enumerate(list(_pv)[:3]):
                                                                _cv = _f5_norm(_cv)
                                                                if _f5_valid(_cv):
                                                                    _flat[_c] = _cv
                                                        _f5_fm.append(_flat)
                                                    _f5_fn = sum(1 for _r2 in _f5_fm for _v in _r2 if _v != "")
                                                    _f5_msg_o = f"✅ Image se {_f5_hit}/{_f5_total} students के {_f5_fn} numbers भरे — जाँचकर 💾 Save करें"
                                                    st.session_state["p7_f5_fill"] = {"nonce": _f5_nonce_o, "sig": _f5_data_sig, "marks": _f5_fm, "msg": _f5_msg_o}
                                                    st.session_state["p7_f5_status"] = ""
                                                    st.rerun()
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
                            st.caption("ℹ️ P-1..P-%d ke marks F2 me 'Paper 1..Paper %d' chunkar save kiye gaye CCE marks ka Total hain (sabse zyada %d marks ka jod)." % (_f6_n, _f6_n, F6_TOPN))

                            _f6_head = (
                                '<div class="clg">Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)</div>'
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
                            # Ek bhi student ka Roll No. ho => header "Roll No." aur column me sirf Roll No.; koi roll na ho => header "Unique ID" aur sirf Unique ID
                            _f6_has_roll = any(
                                _f6_clean(_r.get("_orig_roll", _r.get("Roll No.", ""))) for _r in records_list
                            )
                            _f6_roll_hdr = "Roll No." if _f6_has_roll else "Unique ID"
                            _f6_pages = ""
                            _f6_sign_html = _p7_teacher_sign_html("Class Teacher", _p7_teacher_name("Class Teacher", selected_subject, chosen_option), _p7_teacher_desig("Class Teacher", selected_subject, chosen_option))
                            for _ps in range(0, _f6_total_rows, F6_ROWS_PER_PAGE):
                                _rows = ""
                                for _i in range(_ps, min(_ps + F6_ROWS_PER_PAGE, _f6_total_rows)):
                                    _rec = records_list[_i]
                                    # Roll No. khali ho to uski jagah Unique ID aayegi (Roll No. ki jagah Student Name nahi)
                                    if _f6_has_roll:
                                        _roll = _f6_clean(_rec.get("_orig_roll", _rec.get("Roll No.", "")))
                                    else:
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
                                  {_f6_sign_html if (_ps + F6_ROWS_PER_PAGE >= _f6_total_rows) else ""}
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
                            # 📥 Excel Download (isi list ki)
                            try:
                                _f6_xrows = []
                                for _i, _rec in enumerate(records_list):
                                    _rl = _f6_clean(_rec.get("_orig_roll", _rec.get("Roll No.", ""))) if _f6_has_roll else _f6_clean(_rec.get("Unique Id", _rec.get("Unique ID", "")))
                                    _d = {"S.No.": _i + 1, _f6_roll_hdr: _rl, "Name": _f6_clean(_rec.get("Student Name", "")).upper(),
                                          "Father Name": _f6_clean(_rec.get("Father Name", "")).upper()}
                                    _rc = _f6_cells[_i]
                                    for _k, _cv in enumerate(_rc, start=1):
                                        _d[f"P-{_k}"] = _cv
                                    _gt = ""
                                    if _rc and all(_c != "" for _c in _rc):
                                        _sm = 0.0
                                        for _c in _rc:
                                            if "AB" not in _c.upper():
                                                try:
                                                    _sm += float(_c)
                                                except ValueError:
                                                    pass
                                        _sm = round(_sm, 2)
                                        _gt = str(int(_sm)) if _sm == int(_sm) else str(_sm)
                                    _d["Total"] = _gt
                                    _f6_xrows.append(_d)
                                _f6_xname = _p15_safe(f"S7.3 CCE List - {_f6_filter_txt} {_f6_scope} - {st.session_state.get('p7_session_pick', '')}".replace("  ", " "))
                                st.download_button("⬇️ Excel Download (यही list)", data=dataframe_to_excel_bytes(pd.DataFrame(_f6_xrows), "CCE List"),
                                                   file_name=f"{_f6_xname}.xlsx",
                                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                   key="p7_f6_xl_dl")
                            except Exception as _f6_xe:
                                st.error(f"Excel बनाने में समस्या: {_f6_xe}")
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
                            st.caption("ℹ️ Paper-1..Paper-%d ke CCE-1/2/3 F2 me 'Paper 1..Paper %d' chunkar save kiye gaye marks se aate hain (ya yahin 'Data Entry Mode' me bharkar Save karein); Total = sabse zyada %d marks ka jod; Master Total = sab Paper ke Total ka jod." % (_f7_n, _f7_n, F7_TOPN))

                            _f7_head = (
                                '<div class="clg">Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)</div>'
                                f'<div class="exam" style="display:flex;justify-content:space-between;gap:12px;"><span><b>Examination:</b> {_f7_exam}</span><span><b>Session:</b> {_html_f7.escape(str(st.session_state.get("p7_session_pick", "")))}</span></div>'
                                '<div class="ttl">CCE List (Internal Evaluation)</div>'
                                '<div class="foil">FOIL</div>'
                            )
                            # Ek bhi student ka Roll No. ho => header "Roll No." aur sirf Roll No.; koi roll na ho => header "Unique ID" aur sirf Unique ID
                            _f7_has_roll = any(_f7_clean(_r.get("_orig_roll", _r.get("Roll No.", ""))) for _r in records_list)
                            _f7_roll_hdr = "Roll No." if _f7_has_roll else "Unique ID"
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

                            _f7_sign_html = _p7_teacher_sign_html("Class Teacher", _p7_teacher_name("Class Teacher", selected_subject, chosen_option), _p7_teacher_desig("Class Teacher", selected_subject, chosen_option))

                            def _f7_page(rows_html, last=False):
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
                                  {_f7_sign_html if last else ""}
                                </div>"""

                            _f7_pages, _f7_blank_pages = "", ""
                            _f7_rolls = [""] * _f7_total_rows
                            for _ps in range(0, _f7_total_rows, F7_ROWS_PER_PAGE):
                                _rows, _brows = "", ""
                                for _i in range(_ps, min(_ps + F7_ROWS_PER_PAGE, _f7_total_rows)):
                                    _rec = records_list[_i]
                                    if _f7_has_roll:
                                        _roll = _f7_clean(_rec.get("_orig_roll", _rec.get("Roll No.", "")))
                                    else:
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
                                _f7_lastp = (_ps + F7_ROWS_PER_PAGE >= _f7_total_rows)
                                _f7_pages += _f7_page(_rows, _f7_lastp)
                                _f7_blank_pages += _f7_page(_brows, _f7_lastp)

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
body.entry td.ed { text-align:right !important; padding-right:8px !important; direction:ltr; unicode-bidi:plaintext; }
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

                            # ==========================================================
                            # 📥📤 S7.4 (F4): Excel se Download / Upload (CCE-1/2/3 marks)
                            # Download = isi list (Filters + Semester/Year) ki Excel, jisme abhi ke saved marks bhi hain.
                            # Upload   = Excel me bhare numbers foil ke cells me aa jaate hain -> jaanch kar foil ke "💾 Save" se Database me jaate hain.
                            # Matching: pehle "Application No.", na mile to Roll No. / Unique ID se.
                            # ==========================================================
                            def _f7_xl_cols():
                                _c = ["S.No.", _f7_roll_hdr, "Student Name", "Application No."]
                                for _k in range(1, _f7_n + 1):
                                    _c += [f"Paper-{_k} CCE-1", f"Paper-{_k} CCE-2", f"Paper-{_k} CCE-3", f"Paper-{_k} Total (auto)"]
                                return _c

                            def _f7_xl_build(_blank=False):
                                _rows = []
                                for _i, _rec in enumerate(records_list):
                                    _r = {"S.No.": _i + 1, _f7_roll_hdr: _f7_rolls[_i], "Student Name": _f7_clean(_rec.get("Student Name", "")),
                                          "Application No.": _f7_apps[_i]}
                                    for _k, _pn in enumerate(_f7_papers, start=1):
                                        _vals = _f7_idx.get(_cce_key(_f7_apps[_i], _f7_scope_key, _pn)) if _f7_apps[_i] else None
                                        _vals = ([_f7_norm(v) for v in _vals] if (_vals and not _blank) else ["", "", ""])
                                        _vals = (list(_vals) + ["", "", ""])[:3]
                                        for _c, _v in enumerate(_vals, start=1):
                                            _r[f"Paper-{_k} CCE-{_c}"] = _v
                                        _r[f"Paper-{_k} Total (auto)"] = _f7_total(_vals)
                                    _rows.append(_r)
                                return dataframe_to_excel_bytes(pd.DataFrame(_rows, columns=_f7_xl_cols()), "CCE Marks")

                            _f7_xl_name = _p15_safe(f"CCE List F4 - {_f7_filter_txt} {_f7_scope} - {st.session_state.get('p7_session_pick', '')}".replace("  ", " "))
                            with st.expander("📥📤 Excel से Download / Upload (CCE-1/2/3 marks)", expanded=False):
                                st.caption("1️⃣ नीचे से Excel Download करें  →  2️⃣ उसमें सिर्फ़ CCE-1/2/3 के numbers भरें (नंबर या AB)  →  3️⃣ वही Excel यहाँ Upload करें  →  4️⃣ foil में numbers आ जाएँगे, जाँचकर foil का 💾 Save दबाएँ।  (Total अपने-आप बनता है; 'Application No.' / Roll No. / Unique ID column बदलें नहीं।)")
                                _xl_c1, _xl_c2 = st.columns(2)
                                with _xl_c1:
                                    try:
                                        st.download_button("⬇️ Excel Download (अभी के marks के साथ)", data=_f7_xl_build(False),
                                                           file_name=f"{_f7_xl_name}.xlsx",
                                                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                           key="p7_f7_xl_dl", use_container_width=True)
                                        st.download_button("⬇️ खाली Excel Download (सिर्फ़ नाम, marks खाली)", data=_f7_xl_build(True),
                                                           file_name=f"{_f7_xl_name} - Blank.xlsx",
                                                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                                           key="p7_f7_xl_dl_blank", use_container_width=True)
                                    except Exception as _xl_e:
                                        st.error(f"Excel बनाने में समस्या: {_xl_e}")
                                with _xl_c2:
                                    if not _f7_can_edit:
                                        st.info("🔒 Excel Upload सिर्फ़ Full Admin / P7 role के लिए है।")
                                    else:
                                        _xl_up = st.file_uploader("📤 भरी हुई Excel चुनें (.xlsx / .xls / .csv)", type=["xlsx", "xls", "csv"],
                                                                  key=f"p7_f7_xl_up_{st.session_state.get('p7_f7_xl_ver', 0)}")
                                        if _xl_up is not None and st.button("✅ Excel के numbers foil में भरें", type="primary",
                                                                            key="p7_f7_xl_apply", use_container_width=True):
                                            try:
                                                _xl_bytes = _xl_up.getvalue()
                                                if _xl_up.name.lower().endswith(".csv"):
                                                    _xdf = pd.read_csv(io.BytesIO(_xl_bytes), dtype=str, keep_default_na=False)
                                                else:
                                                    _xdf = pd.read_excel(io.BytesIO(_xl_bytes), dtype=str, keep_default_na=False)
                                                _xdf.columns = [" ".join(str(c).split()) for c in _xdf.columns]
                                                _lc = {c.lower(): c for c in _xdf.columns}
                                                _app_c = _lc.get("application no.") or _lc.get("application no") or _lc.get("admission application number")
                                                _roll_c = _lc.get(_f7_roll_hdr.lower()) or _lc.get("roll no.") or _lc.get("unique id")
                                                _need = [f"Paper-{_k} CCE-{_c}" for _k in range(1, _f7_n + 1) for _c in (1, 2, 3)]
                                                _miss = [c for c in _need if c.lower() not in _lc]
                                                if not (_app_c or _roll_c):
                                                    st.error("❌ Excel में 'Application No.' या Roll No./Unique ID column नहीं मिला। कृपया Download की हुई Excel का ही उपयोग करें।")
                                                elif len(_miss) == len(_need):
                                                    st.error(f"❌ CCE columns नहीं मिले (जैसे 'Paper-1 CCE-1')। शायद Excel किसी और Semester/Paper-count की है (अभी Paper-1 से Paper-{_f7_n} चाहिए)।")
                                                else:
                                                    _clean_key = lambda v: re.sub(r"\.0+$", "", str(v).strip())
                                                    _app_pos = {_clean_key(a).upper(): i for i, a in enumerate(_f7_apps) if a}
                                                    _roll_pos = {}
                                                    for _i, _rl in enumerate(_f7_rolls):
                                                        if _rl:
                                                            _roll_pos.setdefault(_clean_key(_rl).upper(), _i)
                                                    _fill_x = [[""] * (_f7_n * 3) for _ in range(_f7_total_rows)]
                                                    _hit_x, _nom_x, _bad_x, _cells_x = set(), 0, [], 0
                                                    for _ri in range(len(_xdf)):
                                                        _pos = None
                                                        if _app_c:
                                                            _pos = _app_pos.get(_clean_key(_xdf.iloc[_ri][_app_c]).upper())
                                                        if _pos is None and _roll_c:
                                                            _pos = _roll_pos.get(_clean_key(_xdf.iloc[_ri][_roll_c]).upper())
                                                        if _pos is None:
                                                            if any(str(_xdf.iloc[_ri][c]).strip() for c in _xdf.columns):
                                                                _nom_x += 1
                                                            continue
                                                        _hit_x.add(_pos)
                                                        for _k in range(1, _f7_n + 1):
                                                            for _c in (1, 2, 3):
                                                                _col = _lc.get(f"paper-{_k} cce-{_c}")
                                                                if not _col:
                                                                    continue
                                                                _cv = _f7_norm(_xdf.iloc[_ri][_col])
                                                                if _cv == "":
                                                                    continue
                                                                if _f7_valid(_cv):
                                                                    _fill_x[_pos][(_k - 1) * 3 + (_c - 1)] = _cv
                                                                    _cells_x += 1
                                                                else:
                                                                    _bad_x.append(f"{_pos + 1}")
                                                    _msg_x = f"✅ Excel से {len(_hit_x)}/{_f7_total_rows} छात्रों के {_cells_x} numbers भरे — जाँचकर 💾 Save करें"
                                                    if _nom_x:
                                                        _msg_x += f" (⚠️ {_nom_x} Excel rows इस list में नहीं मिलीं)"
                                                    if _bad_x:
                                                        _msg_x += " (⚠️ नंबर/AB के अलावा कुछ और लिखा था — S.No.: " + ", ".join(sorted(set(_bad_x), key=int)[:15]) + ")"
                                                    st.session_state["p7_f7_fill"] = {"nonce": f"xl{time.time_ns()}", "sig": _f7_data_sig,
                                                                                      "marks": _fill_x, "msg": _msg_x}
                                                    st.session_state["p7_f7_status"] = ""
                                                    if _miss:
                                                        st.warning("⚠️ ये columns Excel में नहीं थे (छोड़े गए): " + ", ".join(_miss[:6]) + (" ..." if len(_miss) > 6 else ""))
                                                    st.success(_msg_x)
                                            except Exception as _xl_up_e:
                                                st.error(f"Excel पढ़ने में समस्या: {_xl_up_e}")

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
                                            st.rerun()
                                        else:
                                            with st.spinner("🔍 Image से numbers पढ़े जा रहे हैं..."):
                                                _ocr_rows, _ocr_err = _p7_f7_ocr_image(_f7_ret.get("image"), _f7_n)
                                            if _ocr_err:
                                                st.session_state["p7_f7_status"] = f"❌ {pd.Timestamp.now(tz='Asia/Kolkata').strftime('%I:%M %p')} Upload fail: {_ocr_err}"
                                                st.rerun()
                                            else:
                                                _match7 = _p7_match_ocr(_ocr_rows, _f7_rolls)
                                                _fill_marks, _hit = [], 0
                                                for _i in range(_f7_total_rows):
                                                    _o = _match7[_i]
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
        # P8: PROJECT & VIVA-VOCE PANEL (Project File + Viva-Voce marks desk)
        # ----------------------------------------------------------------------
        elif current_panel_id == "P8":
            import zlib as _p8_zlib
            st.header(f"🎓 {get_panel_title('P8')}")
            p8_can_edit = role in ["full_admin", "p8_role"]
            # 📄 CCE foil jaisa hi: Passout / Dropout bahar; Status EX-STUDENT => ek year PICHHLE year me ginti
            p8_db = exclude_inactive_students(live_db).copy()
            p8_db = p8_db.loc[:, ~p8_db.columns.duplicated()].copy()
            _p8_ycol = "Current Year" if "Current Year" in p8_db.columns else "Year"
            _p8_dcol = "Duretion" if "Duretion" in p8_db.columns else ("Duration" if "Duration" in p8_db.columns else None)
            for _c in ["Subject", _p8_ycol, "Status", "Roll No.", "Student Name", "Father Name"]:
                if _c not in p8_db.columns:
                    p8_db[_c] = ""
            def _p8_eff_year(_yr, _stt, _dur):
                _yr_s = str(_yr).strip()
                if re.sub(r"[^A-Z]", "", str(_stt).upper()) != "EXSTUDENT":
                    return _yr_s
                _ord = {1: "1st Year", 2: "2nd Year", 3: "3rd Year", 4: "4th Year", 5: "5th Year", 6: "6th Year"}
                _m = re.match(r"(?i)^\s*(\d+)\s*(?:st|nd|rd|th)\s*year\s*$", _yr_s)
                if _m:
                    _n = max(int(_m.group(1)) - 1, 1)
                    return _ord.get(_n, f"{_n}th Year")
                if _yr_s.upper() == "EX-STUDENT":
                    try:
                        _n = int(float(str(_dur).strip()))
                        return _ord.get(_n, f"{_n}th Year")
                    except Exception:
                        return _yr_s
                return _yr_s
            p8_db["_eff_year"] = [_p8_eff_year(_y, _s_, (p8_db[_p8_dcol].iloc[_i] if _p8_dcol else ""))
                                  for _i, (_y, _s_) in enumerate(zip(p8_db[_p8_ycol], p8_db["Status"]))]
            _p8_app_col = "Admission Application Number" if "Admission Application Number" in p8_db.columns else "Application Number"
            if _p8_app_col not in p8_db.columns:
                p8_db[_p8_app_col] = ""

            _p8_flash = st.session_state.pop("p8_flash", None)
            if _p8_flash:
                st.success(_p8_flash)

            if p8_db.empty:
                st.warning("⚠️ इस पैनल के लिए कोई छात्र डेटा उपलब्ध नहीं है।")
            else:
                st.markdown('<div class="print-hide">', unsafe_allow_html=True)
                st.markdown(
                    '<div style="background-color:#f1f8e9;border-left:5px solid #558b2f;padding:10px;border-radius:4px;margin-bottom:12px;">'
                    '📌 <b>निर्देश:</b> पहले Subject / Semester-Year / Session चुनें, फिर <b>Project File</b> और <b>Viva-Voce</b> के marks भरें। '
                    '<b>Total अपने-आप</b> बनेगा। Absent छात्र के दोनों खानों में <b>AB</b> (या A) लिखें — सूची में "Absent" दिखेगा। '
                    'अंत में <b>💾 Save Marks</b> दबाएँ।</div>', unsafe_allow_html=True)

                def _p8_opts(col):
                    return sorted({str(x).strip() for x in p8_db[col].fillna("") if str(x).strip() and str(x).lower() != "nan"}, key=_cce_nat_key)
                _f1, _f2, _f3 = st.columns(3)
                p8_subject = _f1.selectbox("📚 Subject / Course:", ["— सभी —"] + _p8_opts("Subject"), key="p8_subject")
                # P7 jaisi hi list: 1st Sem. - 12th Sem. aur 1st Year - 6th Year (Semester => uska Year Master DB se match hota hai)
                p8_sem = _f2.selectbox("🗓️ Semester / Year:", ["— सभी —"] + [f"{_n}{_sf} Sem." for _n, _sf in zip(range(1, 13), ["st", "nd", "rd"] + ["th"] * 9)] + [f"{_n}{_sf} Year" for _n, _sf in zip(range(1, 7), ["st", "nd", "rd", "th", "th", "th"])], key="p8_sem")
                # Session = sirf label: sheet par likha jaata hai, student filter nahi karta
                import datetime as _p8_dt
                _p8_td = _p8_dt.date.today()
                _p8_y0 = _p8_td.year if _p8_td.month >= 6 else _p8_td.year - 1
                _p8_sess_opts = [f"{_y}-{str(_y + 1)[-2:]}" for _y in range(2018, 2041)]
                p8_session = _f3.selectbox("🗓️ Session:", _p8_sess_opts, index=_p8_sess_opts.index(f"{_p8_y0}-{str(_p8_y0 + 1)[-2:]}") if f"{_p8_y0}-{str(_p8_y0 + 1)[-2:]}" in _p8_sess_opts else 0, key="p8_session")

                p8_f = p8_db
                if p8_subject != "— सभी —":
                    p8_f = p8_f[p8_f["Subject"].astype(str).str.strip() == p8_subject]
                p8_year_no = None   # 1st Year => roll khali ho to naam roll ki jagah (P7 jaisa)
                if p8_sem != "— सभी —":
                    _p8_m = re.match(r"(?i)^\s*(\d+)\s*(?:st|nd|rd|th)\s*sem", p8_sem)
                    p8_year_no = ((int(_p8_m.group(1)) + 1) // 2) if _p8_m else int(re.match(r"\d+", p8_sem).group(0))
                    _p8_yl = {1: "1st Year", 2: "2nd Year", 3: "3rd Year"}.get(p8_year_no, f"{p8_year_no}th Year")
                    p8_f = p8_f[p8_f["_eff_year"].astype(str).str.strip().str.upper() == _p8_yl.upper()]
                # 🔢 Order bilkul CCE foil (P7) jaisa: Roll No. numeric badhte kram me; 1st Year me roll khali ho to naam (CAPITAL) roll ki jagah
                p8_f = p8_f.copy()
                p8_f["Roll No."] = p8_f["Roll No."].fillna("").astype(str).str.strip().replace({"nan": "", "None": ""})
                if p8_year_no == 1:
                    _p8_blank = p8_f["Roll No."] == ""
                    p8_f.loc[_p8_blank, "Roll No."] = p8_f.loc[_p8_blank, "Student Name"].astype(str).str.strip().str.upper()
                p8_f["_sk"] = pd.to_numeric(p8_f["Roll No."], errors="coerce")
                p8_f["_nm"] = p8_f["Student Name"].astype(str).str.strip().str.upper()
                p8_f = p8_f.sort_values(by=["_sk", "Roll No.", "_nm"], ascending=[True, True, True]).drop(columns=["_sk", "_nm"]).reset_index(drop=True)

                p8_scope_key = p8_scope(p8_subject if p8_subject != "— सभी —" else "ALL",
                                        p8_sem if p8_sem != "— सभी —" else "ALL",
                                        p8_session if p8_session != "— सभी —" else "ALL")
                _sh = _p8_zlib.crc32(p8_scope_key.encode("utf-8"))

                with st.expander("⚙️ Heading / Max Marks / Date (print list ke liye)", expanded=False):
                    _s1, _s2 = st.columns(2)
                    p8_inst = _s1.text_input("🏛️ Institute line:", value="Institute of Law, Govt. Kamla Raja Girls Post Graduate (Autonomous) College, Gwalior (M.P.)", key="p8_inst")
                    p8_date = _s2.text_input("📆 Exam Date (jaise 14-05-2026):", key=f"p8_date_{_sh}")
                    _auto_cls = " ".join(x for x in [
                        p8_subject if p8_subject != "— सभी —" else "",
                        p8_sem if p8_sem != "— सभी —" else "",
                        (f"(SESSION: {p8_session})" if p8_session != "— सभी —" else "")] if x)
                    p8_class = st.text_input("🎓 Class line (jaise LL.M. II Semester (SESSION: 2025-26)):", value=_auto_cls, key=f"p8_class_{_sh}")
                    # 📘 Paper line: P7 jaisa scroll list — Semester ke hisaab se Paper 1..N (1-6 Sem / 1-3 Year => 6 ; 7-10 Sem / 4-5 Year => 5)
                    #    Chuni hui Paper Class line (LL.M. wali) ke NEECHE chhapegi. Kuch na chunein to extra line nahi aayegi.
                    _p8pm = re.match(r"(?i)^\s*(\d+)\s*(?:st|nd|rd|th)\s*(sem|year)", str(p8_sem))
                    _p8np = 0
                    if _p8pm:
                        _p8n = int(_p8pm.group(1)); _p8is_sem = _p8pm.group(2).lower() == "sem"
                        if (_p8is_sem and 1 <= _p8n <= 6) or ((not _p8is_sem) and 1 <= _p8n <= 3):
                            _p8np = 6
                        elif (_p8is_sem and 7 <= _p8n <= 10) or ((not _p8is_sem) and 4 <= _p8n <= 5):
                            _p8np = 5
                    _p8_cust = "Custom (खुद लिखें)"
                    _p8_popts = [""] + [f"Paper {_k}" for _k in range(1, _p8np + 1)] + [_p8_cust]
                    _p8_pkey = f"p8_paper_sel_{_sh}"
                    if st.session_state.get(_p8_pkey, "") not in _p8_popts:
                        st.session_state[_p8_pkey] = ""
                    _p8_pick = st.selectbox("📘 Paper चुनें (Class line के नीचे छपेगा):", _p8_popts,
                                            format_func=lambda _p: _p if _p else "— Paper चुनें (ज़रूरी नहीं) —", key=_p8_pkey)
                    if _p8_pick == _p8_cust:
                        p8_paper = st.text_input("✍️ Paper का नाम खुद लिखें:", value="", key=f"p8_paper_txt_{_sh}").strip()
                    else:
                        p8_paper = _p8_pick
                    # 🎯 Course dekh kar Max Marks apne-aap: BALLB => 10 + 10 | LLM => 30 + 20 (chahe to yahin badal sakte hain)
                    _p8_subs = [p8_subject] if p8_subject != "— सभी —" else sorted({str(x).strip() for x in p8_f["Subject"].fillna("") if str(x).strip()})
                    _p8_types = {p8_default_max(_x)[0] for _x in _p8_subs} or {"DEFAULT"}
                    if len(_p8_types) == 1:
                        _p8_ct = next(iter(_p8_types))
                        _, _p8_dp, _p8_dv = p8_default_max({"BALLB": "BALLB", "LLM": "LLM"}.get(_p8_ct, ""))
                    else:
                        _p8_ct, _p8_dp, _p8_dv = "MIX", 30, 20
                        st.warning("⚠️ अलग-अलग course एक साथ चुने हैं (BALLB/LLM) — कृपया Subject चुनें, ताकि सही Max Marks लगें।")
                    st.caption(f"🎯 Course: {_p8_ct} → Project {_p8_dp} + Viva {_p8_dv} = {_p8_dp + _p8_dv} (auto)")
                    _m1, _m2, _m3 = st.columns(3)
                    p8_max_p = int(_m1.number_input("Project File — Max Marks", min_value=1, max_value=200, value=_p8_dp, step=1, key=f"p8_max_p_{_p8_ct}"))
                    p8_max_v = int(_m2.number_input("Viva-Voce — Max Marks", min_value=1, max_value=200, value=_p8_dv, step=1, key=f"p8_max_v_{_p8_ct}"))
                    p8_font = int(_m3.number_input("Print font size (px)", min_value=9, max_value=22, value=14, step=1, key="p8_font"))

                if p8_f.empty:
                    st.info("इस चयन में कोई छात्र नहीं मिला।")
                else:
                    store = p8_load()
                    store = store[store["Scope"] == p8_scope_key].drop_duplicates("Student Key", keep="last").set_index("Student Key")
                    def _p8_key(r):
                        a = str(r[_p8_app_col]).strip()
                        k = a if a and a.lower() != "nan" else str(r["Roll No."]).strip()
                        return k if k and k.lower() != "nan" else str(r["Student Name"]).strip()
                    p8_keys = [_p8_key(r) for _, r in p8_f.iterrows()]
                    import hashlib as _p8_hl
                    p8_rows = []
                    for _i, (_k, (_, _src)) in enumerate(zip(p8_keys, p8_f.iterrows()), 1):
                        _pv = _p8_fmt(store["Project"].get(_k, "")) if _k in store.index else ""
                        _vv = _p8_fmt(store["Viva"].get(_k, "")) if _k in store.index else ""
                        _pv = _pv or ""; _vv = _vv or ""
                        p8_rows.append({"sno": _i, "roll": str(_src["Roll No."]).strip(), "name": str(_src["Student Name"]).strip(),
                                        "father": str(_src["Father Name"]).strip(), "p": _pv, "v": _vv, "t": _p8_total(_pv, _vv)})
                    _ent = sum(1 for x in p8_rows if x["t"] not in ("", "AB"))
                    _abs = sum(1 for x in p8_rows if x["t"] == "AB")
                    st.caption(f"👥 कुल {len(p8_rows)} छात्र — Scope: {p8_scope_key}")
                    st.caption(f"✅ Marks भरे: {_ent} | 🚫 Absent: {_abs} | ⏳ बाकी: {len(p8_rows) - _ent - _abs}")
                    if not p8_can_edit:
                        st.info("🔒 आपके पास सिर्फ़ देखने (view) की अनुमति है।")
                    st.markdown('</div>', unsafe_allow_html=True)

                    # 🖨️ Foil: ✏️ Data Entry Mode | 📄 Blank List | 💾 Save to Database | 📤 Upload Image | 🖨️ Print | 📄 PDF
                    st.subheader("🖨️ Marks List — Data Entry / Print / PDF")
                    _p8_css = p8_foil_css(p8_font)
                    _p8_pages = p8_foil_pages(p8_inst, p8_date, p8_class, p8_rows, p8_max_p, p8_max_v, p8_font, paper_line=p8_paper)
                    _p8_blank = p8_foil_pages(p8_inst, p8_date, p8_class, p8_rows, p8_max_p, p8_max_v, p8_font, blank=True, paper_line=p8_paper)
                    _p8_sign = p8_sign_pages(p8_inst, p8_date, p8_class, p8_rows, p8_font, paper_line=p8_paper)
                    _p8_data_sig = _p8_hl.md5(("|".join(p8_keys) + "##" + p8_scope_key.upper() + f"##{p8_max_p}/{p8_max_v}").encode("utf-8")).hexdigest()[:12]
                    _p8_dom_sig = _p8_hl.md5((_p8_css + _p8_pages + _p8_blank + _p8_sign).encode("utf-8")).hexdigest()[:12]
                    _p8_comp = _p8_get_foil_component()
                    if _p8_comp is None:
                        st.error("⚠️ Foil component बन नहीं पाया (फ़ाइल लिखने की अनुमति नहीं)। कृपया सुनिश्चित करें कि app वाला folder writable है।")
                    else:
                        _p8_ret = _p8_comp(
                            css=_p8_css, marks_html=_p8_pages, blank_html=_p8_blank, sign_html=_p8_sign,
                            max_p=int(p8_max_p), max_v=int(p8_max_v), data_sig=_p8_data_sig, dom_sig=_p8_dom_sig,
                            can_save=bool(p8_can_edit), status=st.session_state.get("p8_status", ""),
                            fill=(st.session_state.get("p8_fill") if (st.session_state.get("p8_fill") or {}).get("sig") == _p8_data_sig else None),
                            key="p8_foil_component", default=None
                        )
                        # 📤 Upload Image -> OCR -> cells me bharne ke liye wapas bhejo
                        if isinstance(_p8_ret, dict) and _p8_ret.get("action") == "ocr" and p8_can_edit:
                            _p8_n_o = str(_p8_ret.get("nonce"))
                            if st.session_state.get("p8_last_ocr_nonce") != _p8_n_o:
                                st.session_state["p8_last_ocr_nonce"] = _p8_n_o
                                if _p8_ret.get("sig") != _p8_data_sig:
                                    st.session_state["p8_status"] = "⚠️ List बदल गई थी, दोबारा Upload करें"
                                    st.rerun()
                                else:
                                    with st.spinner("🔍 Image से numbers पढ़े जा रहे हैं..."):
                                        _p8_ocr_rows, _p8_ocr_err = _p8_ocr_image(_p8_ret.get("image"))
                                    if _p8_ocr_err:
                                        st.session_state["p8_status"] = f"❌ {pd.Timestamp.now(tz='Asia/Kolkata').strftime('%I:%M %p')} Upload fail: {_p8_ocr_err}"
                                        st.rerun()
                                    else:
                                        _p8_match = _p7_match_ocr(_p8_ocr_rows, [_r["roll"] for _r in p8_rows])
                                        _p8_fill_marks, _p8_hit = [], 0
                                        for _i, _r in enumerate(p8_rows):
                                            _o = _p8_match[_i]
                                            _pair = ["", ""]
                                            if _o is not None:
                                                _p8_hit += 1
                                                for _c, _fk in enumerate(("project", "viva")):
                                                    _cv = _p8_fmt(_o.get(_fk, ""))
                                                    _lim = p8_max_p if _c == 0 else p8_max_v
                                                    if _cv and not (_cv.isdigit() and int(_cv) > _lim):
                                                        _pair[_c] = _cv
                                            _p8_fill_marks.append(_pair)
                                        _p8_filled_n = sum(1 for _r in _p8_fill_marks for _v in _r if _v != "")
                                        st.session_state["p8_fill"] = {"nonce": _p8_n_o, "sig": _p8_data_sig, "marks": _p8_fill_marks,
                                                                       "msg": f"✅ Image se {_p8_hit}/{len(p8_rows)} students ke {_p8_filled_n} numbers भरे — जाँचकर 💾 Save करें"}
                                        st.session_state["p8_status"] = ""
                                        st.rerun()
                        # 💾 Save to Database -> project_viva_marks_database.csv
                        if isinstance(_p8_ret, dict) and _p8_ret.get("action") == "save" and p8_can_edit:
                            _p8_n_s = str(_p8_ret.get("nonce"))
                            if st.session_state.get("p8_last_nonce") != _p8_n_s:
                                st.session_state["p8_last_nonce"] = _p8_n_s
                                _p8_mk = _p8_ret.get("marks") or []
                                if _p8_ret.get("sig") != _p8_data_sig or len(_p8_mk) != len(p8_rows):
                                    st.session_state["p8_status"] = "⚠️ List बदल गई थी, दोबारा Save करें"
                                    st.warning("⚠️ Foil की list और अभी चुने Filters की list अलग हैं। कृपया पेज को ताज़ा करके दोबारा Save करें।")
                                else:
                                    _p8_errs, _p8_recs, _p8_e, _p8_a = [], [], 0, 0
                                    for _i, (_k, _row) in enumerate(zip(p8_keys, _p8_mk)):
                                        _row = (list(_row) + ["", ""])[:2]
                                        _p = _p8_fmt(_row[0]); _v = _p8_fmt(_row[1])
                                        _nm = p8_rows[_i]["name"]
                                        if _p is None or _v is None:
                                            _p8_errs.append(f"S. No. {_i + 1} ({_nm}): सिर्फ़ number या AB लिखें"); continue
                                        if _p.isdigit() and int(_p) > p8_max_p:
                                            _p8_errs.append(f"S. No. {_i + 1} ({_nm}): Project {_p} > {p8_max_p}"); continue
                                        if _v.isdigit() and int(_v) > p8_max_v:
                                            _p8_errs.append(f"S. No. {_i + 1} ({_nm}): Viva {_v} > {p8_max_v}"); continue
                                        _t = _p8_total(_p, _v)
                                        if _t == "AB": _p8_a += 1
                                        elif _t != "": _p8_e += 1
                                        _p8_recs.append(dict(key=_k, app=str(p8_f.iloc[_i][_p8_app_col]).strip(), name=_nm,
                                                             father=p8_rows[_i]["father"], roll=p8_rows[_i]["roll"], subject=p8_subject,
                                                             sem=p8_sem, session=p8_session, project=_p, viva=_v, total=_t, date=p8_date))
                                    if _p8_errs:
                                        st.session_state["p8_status"] = "❌ Save नहीं हुआ"
                                        for _e in _p8_errs:
                                            st.error("❌ " + _e)
                                        st.warning("ऊपर की गलतियाँ ठीक करके दोबारा 💾 Save to Database दबाएँ (अभी कुछ सेव नहीं हुआ)।")
                                    else:
                                        try:
                                            p8_save(_p8_recs, p8_scope_key)
                                            st.session_state["p8_status"] = f"✅ {_p8_e} saved"
                                            st.session_state["p8_flash"] = f"🎉 {_p8_e} छात्रों के marks और {_p8_a} Absent सेव हो गए।"
                                            st.rerun()
                                        except Exception as _p8e:
                                            st.session_state["p8_status"] = "❌ Save नहीं हुआ"
                                            st.error(f"Marks सेव करने में समस्या: {_p8e}")

                    st.download_button("📥 Excel (.xlsx) Download — list + Internal/External Examiner", data=p8_excel_bytes(p8_inst, p8_date, p8_class, p8_rows, p8_max_p, p8_max_v, paper_line=p8_paper),
                                       file_name=f"project_viva_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx",
                                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                       key=f"p8_dl_{_sh}", use_container_width=True)
                st.markdown("", unsafe_allow_html=True)

        # ----------------------------------------------------------------------
        # P9: EXAM RESULT (alag marks entry + result list + marksheet)
        # ----------------------------------------------------------------------
        elif current_panel_id == "P9":
            render_p9_result()

        # ----------------------------------------------------------------------
        # P14: CL / OL APPLICATION (Leave application + register)
        # ----------------------------------------------------------------------
        elif current_panel_id == "P14":
            render_p14_leave()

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
                st.markdown("पैनल 2 (List Manager) में दिखने वाली तीनों स्क्रॉल सूचियों के विकल्पों को यहाँ से लाइव कस्टमाइज़ करें:")
                
                col_drop1, col_drop2, col_drop3 = st.columns(3)
                with col_drop1:
                    st.markdown("##### 📁 1. File Segments / Types")
                    edited_file_types = st.text_area("File Types (एक प्रति लाइन):", value="\n".join(st.session_state.p1_dropdown_schemas["file_types"]), height=140, key=f"p15_custom_file_types_text_{st.session_state.get('p1_global_rev', 0)}")
                with col_drop2:
                    st.markdown("##### 📆 2. Academic Years")
                    edited_years = st.text_area("Admission Years (एक प्रति लाइन):", value="\n".join(st.session_state.p1_dropdown_schemas["academic_years"]), height=140, key=f"p15_custom_years_text_{st.session_state.get('p1_global_rev', 0)}")
                with col_drop3:
                    st.markdown("##### ⏳ 3. Academic Sessions")
                    edited_sessions = st.text_area("Admission Sessions (एक प्रति line):", value="\n".join(st.session_state.p1_dropdown_schemas["academic_sessions"]), height=140, key=f"p15_custom_sessions_text_{st.session_state.get('p1_global_rev', 0)}")
                
                if st.button("💾 Apply & Update Master Dropdown Framework", type="primary", use_container_width=True, key="p15_save_dropdowns_btn"):
                    st.session_state.p1_dropdown_schemas["file_types"] = [line.strip() for line in edited_file_types.split("\n") if line.strip()]
                    st.session_state.p1_dropdown_schemas["academic_years"] = [line.strip() for line in edited_years.split("\n") if line.strip()]
                    st.session_state.p1_dropdown_schemas["academic_sessions"] = [line.strip() for line in edited_sessions.split("\n") if line.strip()]
                    st.session_state.dynamic_lists = st.session_state.p1_dropdown_schemas
                    save_dynamic_lists(st.session_state.dynamic_lists)
                    save_p1_dropdown_schemas()
                    st.session_state["p1_global_rev"] = st.session_state.get("p1_global_rev", 0) + 1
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

            if st.session_state.get("p15_zip_restore_msg"):
                st.success("✅ ZIP se restore ho gaya: " + st.session_state.pop("p15_zip_restore_msg"))
            for _p15_e in st.session_state.pop("p15_zip_restore_errors", []):
                st.error("⚠️ " + _p15_e)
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
                            "सिस्टम में ओवरराइट करने के लिए P15 से डाउनलोड की गई ZIP फ़ाइल चुनें (Excel + Photos Backup):", 
                            type=["zip", "xlsx", "xls", "csv"],
                            key=f"p15_master_file_widget_run_{st.session_state.p15_uploader_reset_counter}",
                            disabled=not is_password_correct
                        )
                    
                    if uploader_secure_password and not is_password_correct:
                        st.error("❌ गलत फ़ाइल अपलोडर पासवर्ड! अपलोड ब्लॉक लॉक है।")
                    elif is_password_correct:
                        st.success("🔓 पासवर्ड सत्यापित! आप फ़ाइल अपलोड कर सकते हैं।")
                        
                        if uploaded_master_file is not None:
                            st.info(f"📁ं चयनित फ़ाइल: `{uploaded_master_file.name}` प्रोसेस होने के लिए तैयार है।")
                            
                            st.markdown("मैं प्रमाणित करता हूँ कि मैं पुराना मास्टर डेटा डिलीट करके इस नई फ़ाइल को लाइव डेटाबेस बनाना चाहता हूँ।")
                            confirm_overwrite_checkbox = confirm_select(
                                "✅ पुष्टि (Confirmation) चुनें:",
                                key=f"p15_master_confirm_sel_run_{st.session_state.p15_uploader_reset_counter}"
                            )
                            if confirm_overwrite_checkbox:
                                st.success("✅ पुष्टि मिल गई — अब नीचे का बटन दबा सकते हैं।")
                            
                            if st.button("💥 FORCE OVERWRITE COMPLETE MASTER DATABASE NOW", type="primary", use_container_width=True, disabled=not confirm_overwrite_checkbox):
                                try:
                                    _p15_is_zip = uploaded_master_file.name.lower().endswith(".zip")
                                    if _p15_is_zip:
                                        raw_uploaded_df, _p15_zip_inner = p15_read_master_zip(uploaded_master_file.getvalue())
                                    else:
                                        # 🟢 Seedha Excel / CSV bhi chalega (aapne jo Excel badli, wahi) — ZIP me dobara daalne ki zaroorat nahi
                                        raw_uploaded_df = master_normalize_headers(read_uploaded_file_as_csv_df(uploaded_master_file))
                                        _p15_zip_inner = uploaded_master_file.name
                                    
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
                                            raw_uploaded_df["Target Panel Visibility"] = "P3"
                                        
                                        finalized_uploaded_master = raw_uploaded_df[DEFAULT_COLUMNS].copy()
                                        save_live_data(finalized_uploaded_master)
                                        # 📷 ZIP ke andar ki student_photos/ wapas student_photos folder me
                                        try:
                                            _p15_ph_back = photos_restore_from_zip(uploaded_master_file.getvalue()) if _p15_is_zip else 0
                                        except Exception as _p15_ph_err:
                                            _p15_ph_back = 0
                                            st.session_state.setdefault("p15_zip_restore_errors", []).append(f"Photos restore nahi ho payin: {_p15_ph_err}")
                                        try:
                                            student_photo_sync_from_folder()
                                        except Exception:
                                            pass
                                        # 📝 ZIP ke andar ki P7 CCE Mark Backup Excel se marks wapas P7 me
                                        _p15_cce_msg = ""
                                        try:
                                            _cs, _cm, _cf = p15_restore_cce_from_zip(uploaded_master_file.getvalue()) if _p15_is_zip else (0, 0, 0)
                                            if _cf:
                                                _p15_cce_msg = f" P7 CCE marks: {_cf} Excel se {_cm} entries restore ho gayin."
                                        except Exception as _p15_cce_err:
                                            st.session_state.setdefault("p15_zip_restore_errors", []).append(f"P7 CCE marks restore nahi ho paye: {_p15_cce_err}")
                                        _p15_p14_msg = ""
                                        try:
                                            _p14n = p15_restore_p14_from_zip(uploaded_master_file.getvalue()) if _p15_is_zip else None
                                            if _p14n is not None:
                                                _p15_p14_msg = f" P14 Leave Application: {_p14n} records (aur naam/designation/department lists) restore ho gayin."
                                        except Exception as _p15_p14_err:
                                            st.session_state.setdefault("p15_zip_restore_errors", []).append(f"P14 data restore nahi ho paya: {_p15_p14_err}")
                                        _p15_pn_msg = ""
                                        try:
                                            _pn = p15_restore_panels_from_zip(uploaded_master_file.getvalue()) if _p15_is_zip else 0
                                            if _pn:
                                                _p15_pn_msg = f" Panel folders se {_pn} files (lists, P8, P9, settings) restore ho gayin."
                                        except Exception as _p15_pn_err:
                                            st.session_state.setdefault("p15_zip_restore_errors", []).append(f"Panel data restore nahi ho paya: {_p15_pn_err}")
                                        st.session_state["p15_zip_restore_msg"] = f"{len(finalized_uploaded_master)} records (`{_p15_zip_inner}`) aur {_p15_ph_back} photos restore ho gayin." + _p15_cce_msg + _p15_p14_msg + _p15_pn_msg
                                        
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

                # 📷 Photo column: folder me jin students ki photo hai par Master DB column me naam nahi, unko ek click me bhar do
                _ph_pending = student_photo_sync_from_folder(dry_run=True)
                if _ph_pending:
                    _phc1, _phc2 = st.columns([3, 1])
                    _phc1.info(f"📷 {_ph_pending} students ki photo folder me hai par Master DB ke 'Student Photo' column me darj nahi hai (grid me photo phir bhi dikhti hai).")
                    if _phc2.button("🔄 Photo column sync", use_container_width=True, key="p15_photo_sync_btn"):
                        _ph_done = student_photo_sync_from_folder()
                        st.session_state["p15_photo_sync_msg"] = f"{_ph_done} students ki photo Master DB me darj ho gayi."
                        st.rerun()
                if st.session_state.get("p15_photo_sync_msg"):
                    st.success("✅ " + st.session_state.pop("p15_photo_sync_msg"))
                if len(ordered_db_view.columns) > len(ordered_db_display.columns) - 0 and any(" | CCE-" in str(c) for c in ordered_db_view.columns):
                    st.caption("📊 हर Subject के CCE-I / II / III / Total अलग columns में दिख रहे हैं (P7 Format 5 से सेव हुए marks)। ये columns सिर्फ़ 🔒 Locked view और Excel download में आते हैं।")

                # ==================================================================
                # 📥 P15 Master Database — Excel (.xlsx) Download System
                # जो भी रिकॉर्ड्स अभी ग्रिड में दिख रहे हैं (सर्च फ़िल्टर लगा हो तो सिर्फ़ वही),
                # उन्हीं को उसी कॉलम-ऑर्डर में फॉर्मेटेड .xlsx फ़ाइल में डाउनलोड कर देता है।
                # ==================================================================
                if not ordered_db_display.empty:
                    try:
                        p15_inner_filename = f"master_database_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.xlsx"
                        _p15_ph_sig = _photo_folder_sig()
                        # 🔑 ZIP par password nahi hai; download ke liye password dena padta hai.
                        # Sahi password ke baad password box hat jaata hai; download ke baad dobara lock ho jaata hai.
                        def _p15_zip_relock():
                            st.session_state["p15_zip_unlocked"] = False
                            st.session_state.pop("p15_zip_download_pass", None)
                        if st.session_state.get("p15_zip_unlocked"):
                            p15_excel_bytes = p15_full_master_excel()
                            try:   # P7 ki sabhi sessions ki CCE Mark Backup Excel taza bana lo (ZIP me jaayengi)
                                _p15_cdf = cce_marks_load()
                                for _p15_cs in cce_backup_sessions(_p15_cdf):
                                    cce_backup_write(_p15_cs, _p15_cdf)
                            except Exception:
                                pass
                            p15_zip_bytes = _p15_zip_with_photos(p15_excel_bytes, p15_inner_filename, _p15_ph_sig,
                                                                 os.path.getmtime(DB_FILE) if os.path.exists(DB_FILE) else 0,
                                                                 p15_cce_sig(), p15_p14_sig(), p15_panel_sig())
                            st.download_button(
                                label=f"📥 Download Excel + Photos Backup (.zip) — कुल {len(live_db)} रिकॉर्ड्स, {len(_p15_ph_sig)} photos",
                                data=p15_zip_bytes,
                                file_name=f"Law Master Database {pd.Timestamp.now(tz='Asia/Kolkata').strftime('%d.%m.%Y %I.%M')} {'am' if pd.Timestamp.now(tz='Asia/Kolkata').hour < 12 else 'pm'}.zip",   # IST
                                mime="application/zip",
                                use_container_width=True,
                                key="p15_master_db_download_excel_btn",
                                on_click=_p15_zip_relock
                            )
                            st.button("🔒 वापस लॉक करें", key="p15_zip_relock_btn", on_click=_p15_zip_relock)
                            st.caption("ZIP के अंदर हर Panel का अलग folder (P01-<Panel का नाम>, P02-...) है; P7 में S7.1 से S7.4 की Excel हैं (हर semester की अलग sheet)।")
                        else:
                            _p15_dl_pass = st.text_input("🔑 ZIP download karne ke liye password dalein:", type="password", key="p15_zip_download_pass")
                            if _p15_dl_pass == P15_ZIP_PASSWORD:
                                st.session_state["p15_zip_unlocked"] = True
                                st.rerun()
                            elif _p15_dl_pass:
                                st.error("❌ गलत पासवर्ड — ZIP डाउनलोड लॉक है।")
                            else:
                                st.info(f"🔒 डाउनलोड बटन देखने के लिए पासवर्ड डालें। ({len(ordered_db_display)} रिकॉर्ड्स, {len(_p15_ph_sig)} photos तैयार हैं)")
                    except Exception as p15_xl_err:
                        st.error(f"Excel फ़ाइल बनाने में समस्या आई: {p15_xl_err} (requirements.txt में `openpyxl` और `pyzipper` जोड़ें)")

                if live_db.empty:
                    st.warning("💡 वर्तमान में मास्टर डेटाबेस पूरी तरह खाली है। कृपया पहले Panel 2 (Data Update) से नया डेटा लोड करें।")
                else:
                    _p15_show_photo = photo_col_toggle("photo_col_p15_list")
                    if st.session_state.admin_lock_state:
                        # लॉक मोड: केवल डेटा व्यू करने के लिए (Read-Only) — हेडर और पहली रो के बीच सर्च बॉक्स के साथ
                        st.caption("🔒 लिस्ट अभी **Locked** है — रो Delete/Edit करने के लिए ऊपर **🔓 लिस्ट अनलॉक करें (Editable)** बटन दबाएं।")
                        _p15_lock_df = ordered_db_view.drop(columns=["S.No."], errors="ignore").copy()
                        # 📷 S.No. ke turant baad photo (photo na ho to Institute logo)
                        if _p15_show_photo:
                            _p15_lock_df.insert(0, PHOTO_GRID_NAME, p15_photo_uris(live_db_for_display.loc[_p15_lock_df.index]))
                        render_inline_filter_table(_p15_lock_df, height=520)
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
                                    confirm_col_del = confirm_select("इस कॉलम का पूरा डेटा नष्ट करने की पुष्टि (Confirmation) चुनें:", key="p15_confirm_col_del_sel_v2")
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
                                    blank_row["Target Panel Visibility"] = "P3"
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
                            # 🗄️ "Student Photo" (file naam) chhupa hua saath chalta hai taaki Save par Master DB me bana rahe
                            _photo_ref_disp = get_display_name(PHOTO_COL)
                            select_source_df[_photo_ref_disp] = live_db_for_display[PHOTO_COL].astype(str).values if PHOTO_COL in live_db_for_display.columns else ""
                            edit_disabled_fields = list(dict.fromkeys(disabled_fields + ["_row_id", _photo_ref_disp, PHOTO_GRID_NAME]))
                            # 📷 S.No. ke turant baad photo (photo na ho to Institute logo) — sirf dikhane ke liye
                            select_view_df = select_source_df.copy()
                            select_view_df.insert(select_view_df.columns.get_loc("S.No.") + 1 if "S.No." in select_view_df.columns else 1, PHOTO_GRID_NAME, p15_photo_uris(live_db_for_display).values)
                            _photo_cfg = {PHOTO_GRID_NAME: st.column_config.ImageColumn(PHOTO_GRID_NAME, width="small")}
                            visible_columns_order = [c for c in select_view_df.columns if c not in ("_row_id", _photo_ref_disp)
                                                     and (_p15_show_photo or c != PHOTO_GRID_NAME)]

                            if _p15_show_photo:
                                photo_download_picker(live_db_for_display, "photo_pick_p15")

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
                                    select_view_df,
                                    use_container_width=True,
                                    hide_index=True,
                                    column_order=visible_columns_order,
                                    column_config=_photo_cfg,
                                    disabled=edit_disabled_fields,
                                    key=f"p15_master_editor_{st.session_state.get('p15_delete_selector_version', 0)}"
                                )
                                edited_master_db = edited_select_df.drop(columns=["_row_id", PHOTO_GRID_NAME], errors="ignore")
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
                                    select_view_df,
                                    use_container_width=True,
                                    hide_index=True,
                                    column_order=visible_columns_order,
                                    column_config=_photo_cfg,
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

                            st.session_state.setdefault("p15_fr_confirm_ver", 0)
                            fr_confirm = confirm_select(
                                f"`{fr_target_col}` कॉलम में `{fr_find_val}` को `{fr_replace_val}` से बदलने की पुष्टि (Confirmation) चुनें:",
                                key=f"p15_find_replace_confirm_sel_{st.session_state['p15_fr_confirm_ver']}",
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
                                    st.session_state["p15_fr_confirm_ver"] += 1  # agli baar dropdown wapas "Not Confirmation" se shuru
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
