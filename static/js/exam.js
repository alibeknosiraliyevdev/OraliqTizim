(function () {
  'use strict';

  // ====================== Sozlamalar ======================
  const LOCK_SECONDS = 30;     // qulf davomiyligi (soniya)
  const LOCK_AFTER = 1;        // nechanchi chiqib ketishdan boshlab qulflansin (1 = darhol, 2 = ikkinchisidan)
  const REPORT_GAP_MS = 1500;  // bir xil turdagi jarimani qayta yozish oralig'i
  const AUTOSAVE_MS = 30000;   // avtosaqlash oralig'i (FR-12)

  // ====================== Elementlar va holat ======================
  const root = document.getElementById('exam-root');
  const D = JSON.parse(document.getElementById('exam-data').textContent);
  const UI = D.ui;
  const csrf = root.dataset.csrf;
  const qWrap = document.getElementById('questions');
  const statusEl = document.getElementById('save-status');
  const timerEl = document.getElementById('timer');
  const banner = document.getElementById('banner');
  const btnSave = document.getElementById('btn-save');
  const btnSubmit = document.getElementById('btn-submit');

  let locked = D.status !== 'draft';   // true bo'lsa: topshirilgan, tahrir yopiq
  let dirty = false;                   // saqlanmagan o'zgarish bormi
  let finishing = false;               // yakuniy topshirish ketyaptimi
  let inDialog = false;                // confirm() oynasi ochiqmi

  // Har savol uchun javob bitta matn sifatida saqlanadi: har bir qator = alohida band
  const state = D.questions.map(q => ({
    id: q.id, text: q.text, version: q.version, maxScore: q.maxScore,
    answer: q.items.join('\n'),
  }));

  // Saqlash so'rovlari navbat bilan ketadi: bir vaqtda ikkita so'rov bir xil
  // versiya bilan yuborilib, o'zimizga 409 bermasligi uchun.
  let chain = Promise.resolve();
  const enqueue = fn => (chain = chain.then(fn, fn));

  function say(msg) { statusEl.textContent = msg; }
  function showBanner(msg) { banner.textContent = msg; banner.hidden = false; }
  function t(key, fallback) { return UI[key] || fallback; }

  // confirm() ochilganda brauzer blur yuborishi mumkin; qulf ishga tushmasligi uchun belgilaymiz
  function ask(msg) {
    inDialog = true;
    const ok = confirm(msg);
    setTimeout(() => { inDialog = false; }, 300);
    return ok;
  }

  async function post(url, payload) {
    const r = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
      body: JSON.stringify(payload),
    });
    let data = {};
    try { data = await r.json(); } catch (e) { /* javob JSON emas */ }
    return { status: r.status, data };
  }

  // ====================== Buzilishlarni serverga yozish ======================
  // O'qituvchi panelida ko'rinadi. Saqlash navbatiga (chain) qo'shilmaydi.
  const lastReport = {};
  function report(kind, detail) {
    if (locked || !D.urls.violation) return;
    const now = Date.now();
    if (lastReport[kind] && now - lastReport[kind] < REPORT_GAP_MS) return;   // spamdan himoya
    lastReport[kind] = now;
    try {
      fetch(D.urls.violation, {
        method: 'POST',
        keepalive: true,
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
        body: JSON.stringify({
          kind: kind, detail: detail || '', client_time: new Date().toISOString(),
        }),
      }).catch(() => {});
    } catch (e) { /* tarmoq xatosi imtihonga xalaqit bermasin */ }
  }

  // ====================== Stillar: belgilash, chop etish, yashirish ======================
  const st = document.createElement('style');
  st.textContent =
    '#exam-root, #exam-root .card-header { user-select: none; -webkit-user-select: none; }' +
    ' #exam-root input, #exam-root textarea { user-select: text; -webkit-user-select: text; }' +
    ' @media print { body * { display: none !important; } }' +
    ' html.exam-hidden #exam-root { visibility: hidden !important; }';
  document.head.appendChild(st);

  function hideContent() { document.documentElement.classList.add('exam-hidden'); }
  function showContent() { document.documentElement.classList.remove('exam-hidden'); }

  // ====================== Nusxalash / qo'yish / o'ng tugma (FR-14) ======================
  ['copy', 'cut', 'paste', 'dragstart', 'drop'].forEach(ev =>
    document.addEventListener(ev, e => {
      if (locked) return;
      e.preventDefault();
      say(UI.paste_blocked);
      report('copy_paste', ev);
    }));
  document.addEventListener('contextmenu', e => {
    if (locked) return;
    e.preventDefault();
    say(UI.paste_blocked);
    report('shortcut', 'contextmenu');
  });

  // ====================== Skrinshot / chop etish / DevTools ======================
  function screenshotAttempt(how) {
    if (locked) return;
    hideContent();                                              // savollar vaqtincha yashiriladi
    try { navigator.clipboard.writeText(' '); } catch (e) { /* ruxsat yo'q */ }
    say(t('screenshot_blocked', 'Skrinşot taqiqlangan!'));
    report('screenshot', how);
    setTimeout(() => { if (!document.hidden && document.hasFocus()) showContent(); }, 3000);
  }

  document.addEventListener('keydown', e => {
    if (locked) return;
    const ctrl = e.ctrlKey || e.metaKey;
    if (e.key === 'PrintScreen') { screenshotAttempt('PrintScreen'); return; }
    // Windows: Win+Shift+S  |  Mac: Cmd+Shift+3/4/5
    if (e.metaKey && e.shiftKey && e.code === 'KeyS') { screenshotAttempt('Win+Shift+S'); return; }
    if (e.metaKey && e.shiftKey && ['Digit3', 'Digit4', 'Digit5'].includes(e.code)) {
      screenshotAttempt('Cmd+Shift+' + e.code.slice(-1)); return;
    }
    if (ctrl && ['KeyP', 'KeyS', 'KeyU'].includes(e.code)) {
      e.preventDefault();
      report('shortcut', (e.ctrlKey ? 'Ctrl+' : 'Cmd+') + e.code.slice(-1));
      return;
    }
    if (e.key === 'F12' || (ctrl && e.shiftKey && ['KeyI', 'KeyJ', 'KeyC'].includes(e.code))) {
      e.preventDefault();
      report('devtools', e.key === 'F12' ? 'F12' : 'Ctrl+Shift+' + e.code.slice(-1));
    }
  });
  // Windows'da PrintScreen ko'pincha faqat keyup bo'ladi
  document.addEventListener('keyup', e => {
    if (e.key === 'PrintScreen') screenshotAttempt('PrintScreen');
  });
  window.addEventListener('beforeprint', () => { hideContent(); report('print', 'beforeprint'); });
  window.addEventListener('afterprint', showContent);

  // ====================== Chizish ======================
  // Har savol uchun bitta katta maydon: javob erkin matn, Enter - oddiy yangi qator (band emas)
  function toItems(text) {
    const v = text.trim();
    return v ? [v] : [];            // butun javob bitta matn sifatida yuboriladi
  }
  function clamp(text) { return text.slice(0, D.maxChars); }

  function render() {
    qWrap.innerHTML = '';
    state.forEach((q, qi) => {
      const card = document.createElement('div');
      card.className = 'card q-card';

      const head = document.createElement('div');
      head.className = 'card-header';
      const title = document.createElement('span');
      title.textContent = (qi + 1) + '. ' + q.text;        // textContent: XSS yo'q
      head.appendChild(title);
      if (q.maxScore) {
        const pts = document.createElement('span');
        pts.className = 'q-points';
        pts.textContent = q.maxScore + ' ' + t('points_word', 'ball');
        head.appendChild(pts);
      }
      card.appendChild(head);

      const body = document.createElement('div');
      body.className = 'card-body';

      const ta = document.createElement('textarea');
      ta.className = 'answer-area';
      ta.rows = 10;
      ta.value = q.answer;
      ta.placeholder = UI.placeholder;
      ta.disabled = locked;
      ta.setAttribute('spellcheck', 'false');
      ta.setAttribute('autocomplete', 'off');
      ta.setAttribute('aria-label', q.text);

      const cnt = document.createElement('div');
      cnt.className = 'muted counter';
      const refresh = () => {
        cnt.textContent = q.answer.length + '/' + D.maxChars + ' ' + t('chars_word', 'belgi');
      };
      refresh();

      ta.addEventListener('input', () => {
        const fixed = clamp(ta.value);
        if (fixed !== ta.value) {
          ta.value = fixed;
          ta.setSelectionRange(fixed.length, fixed.length);
        }
        q.answer = ta.value;
        dirty = true;
        refresh();
      });

      body.append(ta, cnt);
      card.appendChild(body);
      qWrap.appendChild(card);
    });

    if (!locked) {
      const first = qWrap.querySelector('textarea');
      if (first) first.focus();
    }
  }

  // ====================== Saqlash (FR-09, FR-10, FR-12) ======================
  async function saveAll(silent) {
    if (locked) return false;
    dirty = false;
    say(UI.saving);
    for (const q of state) {
      const res = await post(D.urls.save, {
        question_id: q.id, version: q.version, items: toItems(q.answer),
      });
      if (res.status === 200) { q.version = res.data.version; continue; }
      dirty = true;
      if (res.status === 409) {
        showBanner(UI.conflict_msg);
        setTimeout(() => location.reload(), 1800);
      } else if (res.status === 403) {
        showBanner(UI.closed_msg);
        setTimeout(() => location.reload(), 1800);
      } else {
        say(UI.error);
      }
      return false;
    }
    say((silent ? UI.autosaved : UI.saved) + ' · ' + new Date().toLocaleTimeString());
    return true;
  }

  btnSave.onclick = () => {
    if (locked || !ask(UI.confirm_save)) return;
    enqueue(() => saveAll(false));
  };

  // ====================== Yakuniy topshirish (FR-11, FR-13) ======================
  async function finish() {
    if (finishing) return;
    finishing = true;
    await saveAll(true);
    const res = await post(D.urls.submit, {});
    if (res.status === 200) { locked = true; location.reload(); }
    else { finishing = false; say(UI.error); }
  }

  btnSubmit.onclick = () => {
    if (locked || !ask(UI.confirm_submit)) return;
    enqueue(finish);
  };

  // Avtosaqlash: o'zgarish bo'lsa, har 30 soniyada
  setInterval(() => { if (dirty && !locked) enqueue(() => saveAll(true)); }, AUTOSAVE_MS);

  // Til almashtirishdan oldin saqlab olamiz
  document.querySelectorAll('.lang-switch a').forEach(a => {
    a.addEventListener('click', e => {
      if (locked || !dirty) return;
      e.preventDefault();
      enqueue(() => saveAll(true)).then(() => { location.href = a.href; });
    });
  });

  window.addEventListener('beforeunload', e => {
    if (dirty && !locked) { e.preventDefault(); e.returnValue = ''; }
  });

  // ====================== Qulf: boshqa oyna/tabga o'tib qaytganda ======================
  // Kalitlar har oraliq uchun alohida (bir brauzerda bir nechta talaba ishlasa, aralashmasligi uchun)
  const LOCK_KEY = 'exam_lock_until:' + D.urls.save;
  const LEAVES_KEY = 'exam_leaves:' + D.urls.save;
  let leftPage = false;
  let leftAt = 0;
  let lockTimer = null;

  function lsGet(key) { try { return +localStorage.getItem(key) || 0; } catch (e) { return 0; } }
  function lsSet(key, v) { try { localStorage.setItem(key, String(v)); } catch (e) { /* ruxsat yo'q */ } }

  const overlay = document.createElement('div');
  overlay.style.cssText =
    'position:fixed;inset:0;z-index:99999;display:none;' +
    'flex-direction:column;align-items:center;justify-content:center;gap:12px;' +
    'background:rgba(0,0,0,.95);color:#fff;font:600 22px sans-serif;' +
    'text-align:center;padding:24px';
  document.body.appendChild(overlay);

  function showLock() {
    clearInterval(lockTimer);
    const update = () => {
      const left = Math.ceil((lsGet(LOCK_KEY) - Date.now()) / 1000);
      if (left <= 0 || locked) {
        clearInterval(lockTimer);
        overlay.style.display = 'none';
        return;
      }
      overlay.style.display = 'flex';
      overlay.innerHTML = '';
      const a = document.createElement('div');
      a.textContent = t('lock_title', 'Imtihon oynasidan çiqdingiz!');
      const b = document.createElement('div');
      b.textContent = t('lock_wait', 'Ekran qulflandi. Qolgan vaqt:') + ' ' + left + ' s';
      overlay.append(a, b);
    };
    update();
    lockTimer = setInterval(update, 500);
  }

  function startLock() {
    lsSet(LOCK_KEY, Date.now() + LOCK_SECONDS * 1000);
    if (dirty) enqueue(() => saveAll(true));            // javoblar yo'qolmasin
    showLock();
  }

  function onLeave() {
    if (locked || finishing || inDialog) return;
    hideContent();                                      // chiqib ketganda savollar yashirinadi
    if (!leftPage) { leftPage = true; leftAt = Date.now(); }
  }

  function onReturn() {
    if (!leftPage || locked) return;
    leftPage = false;
    const away = Math.round((Date.now() - leftAt) / 1000);
    report('tab_leave', away + ' soniya');              // o'qituvchi panelida ko'rinadi
    const leaves = lsGet(LEAVES_KEY) + 1;
    lsSet(LEAVES_KEY, leaves);
    if (leaves >= LOCK_AFTER) startLock();
    showContent();
  }

  document.addEventListener('visibilitychange', () => (document.hidden ? onLeave() : onReturn()));
  window.addEventListener('blur', onLeave);
  window.addEventListener('focus', onReturn);

  // Sahifani yangilash bilan qulfdan qutulib bo'lmasin
  if (!locked && lsGet(LOCK_KEY) > Date.now()) {
    showLock();
    report('page_reload_during_lock', '');
  }

  // ====================== Taymer (server vaqti bo'yicha) (FR-13) ======================
  const t0 = Date.now();
  function tick() {
    const left = Math.max(0, D.remaining - Math.floor((Date.now() - t0) / 1000));
    const m = String(Math.floor(left / 60)).padStart(2, '0');
    const s = String(left % 60).padStart(2, '0');
    timerEl.textContent = m + ':' + s;
    timerEl.classList.toggle('low', left <= 300);
    if (left === 0 && !locked && !finishing) enqueue(finish);
  }
  
  // ====================== To'liq ekran (v2) ======================
  console.log('exam.js: to\'liq ekran moduli yuklandi');
  const rootEl = document.documentElement;
  const fsSupported = !!(rootEl.requestFullscreen || rootEl.webkitRequestFullscreen);
  const inFullscreen = () => !!(document.fullscreenElement || document.webkitFullscreenElement);
  let gateFirst = true;

  const gate = document.createElement('div');
  gate.style.cssText =
    'position:fixed;inset:0;z-index:100000;display:none;flex-direction:column;' +
    'align-items:center;justify-content:center;gap:16px;background:rgba(15,23,42,.97);' +
    'color:#fff;text-align:center;padding:24px;font:600 22px sans-serif';
  document.body.appendChild(gate);

  function mkButton(label, primary) {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = label;
    b.style.cssText = primary
      ? 'padding:12px 26px;border:0;border-radius:6px;background:#4f6bed;color:#fff;font:600 16px sans-serif;cursor:pointer'
      : 'padding:8px 16px;border:1px solid #64748b;border-radius:6px;background:transparent;color:#cbd5e1;font:400 13px sans-serif;cursor:pointer';
    return b;
  }

  function buildGate(first, errorText) {
    gateFirst = first;
    gate.innerHTML = '';
    const title = document.createElement('div');
    title.textContent = first
      ? t('fs_title', "Oraliq to'liq ekranda o'tadi")
      : t('fs_back_title', "To'liq ekrandan chiqdingiz");
    const text = document.createElement('div');
    text.style.cssText = 'font:400 15px sans-serif;max-width:460px;line-height:1.5;opacity:.9';
    text.textContent = t('fs_text',
      "Boshlash tugmasini bosing. To'liq ekrandan chiqsangiz, bu qayd etiladi va o'qituvchiga ko'rinadi.");
    gate.append(title, text);

    if (errorText) {                                   // sabab ekranda ko'rinadi
      const err = document.createElement('div');
      err.style.cssText = 'font:400 14px sans-serif;max-width:480px;color:#fecaca;line-height:1.5';
      err.textContent = errorText;
      gate.appendChild(err);
    }

    const btn = mkButton(first ? t('fs_btn', "To'liq ekranda boshlash")
                               : t('fs_back_btn', "To'liq ekranga qaytish"), true);
    btn.addEventListener('click', enterFullscreen);
    gate.appendChild(btn);

    if (errorText) {                                   // brauzer rad etsa, talaba qolib ketmaydi, lekin qayd etiladi
      const skip = mkButton(t('fs_skip', "Baribir davom etish (qayd etiladi)"), false);
      skip.addEventListener('click', () => {
        gate.style.display = 'none';
        showContent();
        report('fullscreen_exit', 'rad etildi: ' + errorText.slice(0, 80));
      });
      gate.appendChild(skip);
    }

    gate.style.display = 'flex';
    hideContent();                                     // savollar to'liq ekranga o'tguncha yopiq
    btn.focus();
  }

  async function enterFullscreen() {
    if (!fsSupported || document.fullscreenEnabled === false) {
      buildGate(gateFirst, "Bu brauzer yoki oyna to'liq ekranga ruxsat bermaydi.");
      return;
    }
    try {
      const p = rootEl.requestFullscreen ? rootEl.requestFullscreen() : rootEl.webkitRequestFullscreen();
      if (p && p.then) await p;
      else await new Promise(r => setTimeout(r, 200));  // eski Safari: natija sinxron emas
    } catch (e) {
      console.error('to\'liq ekran xatosi:', e);
      buildGate(gateFirst, "To'liq ekranni ochib bo'lmadi: " + (e && e.message ? e.message : e));
      return;
    }
    if (!inFullscreen()) {
      buildGate(gateFirst, "To'liq ekran ochilmadi. Brauzer ruxsat bermagan bo'lishi mumkin.");
      return;
    }
    try {                                              // Esc ni qisqa bosishni ushlaydi (Chrome/Edge, HTTPS yoki localhost)
      if (navigator.keyboard && navigator.keyboard.lock) {
        navigator.keyboard.lock(['Escape']).catch(() => {});
      }
    } catch (e) { /* qo'llab-quvvatlanmaydi */ }
    gate.style.display = 'none';
    showContent();
  }

  function showGate(first) {
    if (!fsSupported || locked) return;
    buildGate(first, '');
  }

  function onFullscreenChange() {
    if (locked || finishing || inFullscreen()) return;
    report('fullscreen_exit', 'Esc/F11');              // o'qituvchi panelida ko'rinadi
    showGate(false);
  }
  document.addEventListener('fullscreenchange', onFullscreenChange);
  document.addEventListener('webkitfullscreenchange', onFullscreenChange);

  if (!locked) showGate(true);                         // oraliq ochilganda birinchi oyna

  // ====================== Ishga tushirish ======================
  if (locked) {
    showBanner(UI.submitted_msg);
    btnSave.hidden = true;
    btnSubmit.hidden = true;
    timerEl.hidden = true;
  } else {
    say(t('logging_notice', ''));       // talabaga oldindan ogohlantirish
    tick();
    setInterval(tick, 1000);
  }
  render();
})();