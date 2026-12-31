(() => {
  'use strict';

  const STORAGE = {
    theme: 'ipas_theme_v1',
    font: 'ipas_font_v1',
    read: 'ipas_read_chapters_v1',
    wrong: 'ipas_wrong_sims_v1',
  };

  const state = {
    manifest: null,
    volumesCache: {},
    quizBank: null,
    quizMap: {},
    officialIndex: null,
    searchIndex: null,
    view: 'home',
    vol: 'L11',
    chapterId: null,
    readSet: new Set(JSON.parse(localStorage.getItem(STORAGE.read) || '[]')),
    wrongSet: new Set(JSON.parse(localStorage.getItem(STORAGE.wrong) || '[]')),
    quizSession: null,
    tocObserver: null,
  };

  const $ = (sel, ctx = document) => ctx.querySelector(sel);
  const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));

  function saveRead() {
    localStorage.setItem(STORAGE.read, JSON.stringify(Array.from(state.readSet)));
    updateSidebarProgress();
  }
  function saveWrong() {
    localStorage.setItem(STORAGE.wrong, JSON.stringify(Array.from(state.wrongSet)));
    const el = $('#wrong-count');
    if (el) el.textContent = String(state.wrongSet.size);
  }

  // Theme & Font size
  function initPreferences() {
    const qpTheme = new URLSearchParams(location.search).get('theme');
    const savedTheme = localStorage.getItem(STORAGE.theme);
    const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    const theme = (qpTheme === 'dark' || qpTheme === 'light') ? qpTheme : (savedTheme || (prefersDark ? 'dark' : 'light'));
    document.documentElement.setAttribute('data-theme', theme);

    const savedFont = Number(localStorage.getItem(STORAGE.font) || '17');
    const clamped = Math.min(22, Math.max(14, savedFont));
    document.documentElement.style.setProperty('--reader-font-size', `${clamped}px`);
  }

  function toggleTheme() {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem(STORAGE.theme, next);
  }

  function stepFont(delta) {
    const cur = parseInt(getComputedStyle(document.documentElement).getPropertyValue('--reader-font-size'), 10) || 17;
    const next = Math.min(22, Math.max(14, cur + delta));
    document.documentElement.style.setProperty('--reader-font-size', `${next}px`);
    localStorage.setItem(STORAGE.font, String(next));
  }

  // Data loaders
  async function loadJSON(path) {
    const res = await fetch(path);
    if (!res.ok) throw new Error(`無法載入 ${path} (${res.status})`);
    return res.json();
  }

  async function ensureVolume(vol) {
    if (!state.volumesCache[vol]) {
      state.volumesCache[vol] = await loadJSON(`data/vol_${vol}.json`);
    }
    return state.volumesCache[vol];
  }

  async function ensureQuizBank() {
    if (!state.quizBank) {
      state.quizBank = await loadJSON('data/quiz_bank.json');
      state.quizMap = Object.fromEntries(state.quizBank.map(q => [q.id, q]));
    }
    return state.quizBank;
  }

  async function ensureOfficialIndex() {
    if (!state.officialIndex) {
      state.officialIndex = await loadJSON('data/official_index.json');
    }
    return state.officialIndex;
  }

  async function ensureSearchIndex() {
    if (!state.searchIndex) {
      state.searchIndex = await loadJSON('data/search_index.json');
    }
    return state.searchIndex;
  }

  // View Router
  function setView(viewName) {
    state.view = viewName;
    $$('.view-pane').forEach(el => { el.hidden = el.id !== `view-${viewName}`; });
    $$('.nav-tab').forEach(btn => {
      const active = btn.dataset.view === viewName;
      btn.classList.toggle('is-active', active);
      btn.setAttribute('aria-selected', active ? 'true' : 'false');
    });
    if (viewName !== 'reader') {
      $('#read-progress-bar').style.width = '0%';
    }
    closeMobileSidebar();
    window.scrollTo({ top: 0 });
  }

  // Sidebar
  function renderSidebar() {
    const tree = $('#sidebar-tree');
    const primary = state.manifest.volumes.filter(v => v.level === '初級');
    const inter = state.manifest.volumes.filter(v => v.level === '中級');

    const renderGroup = (label, vols) => {
      let html = `<div class="vol-group-heading">${label}</div>`;
      for (const v of vols) {
        const isPrimary = v.level === '初級';
        const isOpen = v.id === state.vol;
        html += `<div class="vol-accordion" data-vol-acc="${v.id}">
          <button type="button" class="vol-toggle ${isOpen ? 'is-open' : ''}" aria-expanded="${isOpen ? 'true' : 'false'}" data-vol-toggle="${v.id}">
            <span class="vol-pill ${isPrimary ? 'is-primary' : ''}">${v.id}</span>
            <span class="vol-toggle-title">${v.title}</span>
          </button>
          <ul class="vol-chapters" ${isOpen ? '' : 'hidden'}>`;
        for (const ch of v.chapters) {
          const key = `${v.id}/${ch.id}`;
          const done = state.readSet.has(key);
          const active = state.view === 'reader' && state.vol === v.id && state.chapterId === ch.id;
          const labelText = ch.code ? `${ch.code} ${ch.title.replace(/^第\s*\d+\s*章\s*/, '')}` : ch.title;
          html += `<li><button type="button" class="chap-link ${active ? 'is-active' : ''}" data-open-vol="${v.id}" data-open-ch="${ch.id}">
            <span>${escapeHtml(labelText)}</span>${done ? '<span class="chap-done-dot" title="已讀"></span>' : ''}
          </button></li>`;
        }
        html += `</ul></div>`;
      }
      return html;
    };

    tree.innerHTML = renderGroup('初級能力鑑定篇', primary) + renderGroup('中級能力鑑定篇', inter);
    updateSidebarProgress();
  }

  function updateSidebarProgress() {
    if (!state.manifest) return;
    const total = state.manifest.volumes.reduce((acc, v) => acc + v.chapters.filter(c => c.kind === 'chapter').length, 0);
    const done = Array.from(state.readSet).filter(k => k.includes('/ch')).length;
    const pct = total ? Math.round((done / total) * 100) : 0;
    $('#sidebar-progress').innerHTML = `<div>已研讀核心章節：<strong>${done} / ${total}</strong>（${pct}%）</div>
      <div class="sidebar-progress-bar"><div class="sidebar-progress-fill" style="width:${pct}%"></div></div>`;
  }

  function openMobileSidebar() {
    $('#sidebar').classList.add('is-open');
    $('#sidebar-backdrop').hidden = false;
    $('#btn-sidebar-toggle').setAttribute('aria-expanded', 'true');
  }
  function closeMobileSidebar() {
    $('#sidebar').classList.remove('is-open');
    $('#sidebar-backdrop').hidden = true;
    $('#btn-sidebar-toggle').setAttribute('aria-expanded', 'false');
  }

  // Home View
  function renderHome() {
    const { totals, volumes, version, reviewDate } = state.manifest;
    $('#header-ver').textContent = `${version} · 初級＋中級`;
    $('#m-volumes').textContent = `${totals.volumes} 冊`;
    $('#m-chapters').textContent = `${totals.chapters} 章`;
    $('#m-sims').textContent = `${totals.sims} 題`;
    $('#m-officials').textContent = `${totals.officials} 題`;
    $('#footer-date').textContent = `查核日：${reviewDate}`;

    const makeCard = (v) => {
      const isPrimary = v.level === '初級';
      const firstCh = v.chapters.find(c => c.kind === 'chapter') || v.chapters[0];
      return `<article class="vol-card ${isPrimary ? 'is-primary' : ''}">
        <div>
          <div class="vol-card-top">
            <span class="vol-pill ${isPrimary ? 'is-primary' : ''}">${v.id}</span>
            <span class="vol-card-track">${escapeHtml(v.track)}</span>
          </div>
          <h3>${escapeHtml(v.title)}</h3>
          <div class="vol-card-stats">
            <span>${v.chaptersCount} 章</span>
            <span>公告試題對位 ${v.officialTotal} 題</span>
            <span>模擬題 ${v.simTotal} 題</span>
          </div>
        </div>
        <div class="vol-card-actions">
          <button type="button" class="btn btn-primary" data-open-vol="${v.id}" data-open-ch="${firstCh.id}">開始閱讀</button>
          <button type="button" class="btn btn-secondary" data-quiz-vol="${v.id}">本冊測驗</button>
        </div>
      </article>`;
    };

    $('#grid-primary').innerHTML = volumes.filter(v => v.level === '初級').map(makeCard).join('');
    $('#grid-intermediate').innerHTML = volumes.filter(v => v.level === '中級').map(makeCard).join('');
  }

  // Reader View
  async function openChapter(vol, chId, anchor = '') {
    const volData = await ensureVolume(vol);
    await ensureQuizBank();
    const chIdx = volData.chapters.findIndex(c => c.id === chId);
    const ch = chIdx >= 0 ? volData.chapters[chIdx] : volData.chapters[0];

    state.vol = vol;
    state.chapterId = ch.id;
    document.documentElement.setAttribute('data-volume', vol);
    setView('reader');
    renderSidebar();

    const key = `${vol}/${ch.id}`;
    const isDone = state.readSet.has(key);
    $('#reader-breadcrumb').innerHTML = `
      <div class="crumb-path">
        <span class="vol-pill ${volData.meta.level === '初級' ? 'is-primary' : ''}">${vol}</span>
        <span>${escapeHtml(volData.meta.title)}</span>
        <span aria-hidden="true">/</span>
        <strong>${escapeHtml(ch.title)}</strong>
      </div>
      <button type="button" class="mark-read-btn ${isDone ? 'is-done' : ''}" id="btn-mark-read">${isDone ? '✓ 已標記研讀' : '標記本章已讀'}</button>
    `;

    $('#btn-mark-read').addEventListener('click', () => {
      if (state.readSet.has(key)) state.readSet.delete(key);
      else state.readSet.add(key);
      saveRead();
      const nowDone = state.readSet.has(key);
      const btn = $('#btn-mark-read');
      btn.classList.toggle('is-done', nowDone);
      btn.textContent = nowDone ? '✓ 已標記研讀' : '標記本章已讀';
      renderSidebar();
    });

    const body = $('#reader-body');
    body.innerHTML = ch.html;
    wireInlineSimCards(body);

    // On-page TOC
    const tocList = $('#page-toc-list');
    if (ch.toc && ch.toc.length) {
      tocList.innerHTML = ch.toc.map(item =>
        `<a class="toc-a lvl-${item.level}" href="#read/${vol}/${ch.id}/${item.id}" data-toc-id="${item.id}">${escapeHtml(item.text)}</a>`
      ).join('');
      setupTocObserver(ch.toc);
    } else {
      tocList.innerHTML = '<span style="font-size:12.5px;color:var(--ink-muted)">本篇無子節</span>';
    }

    // Prev/Next chapter navigation
    const prev = chIdx > 0 ? volData.chapters[chIdx - 1] : null;
    const next = chIdx < volData.chapters.length - 1 ? volData.chapters[chIdx + 1] : null;
    $('#reader-footer-nav').innerHTML = `
      ${prev ? `<button type="button" class="pager-btn" data-open-vol="${vol}" data-open-ch="${prev.id}"><span class="pager-dir">← 上一篇</span><span class="pager-label">${escapeHtml(prev.title)}</span></button>` : '<div></div>'}
      ${next ? `<button type="button" class="pager-btn is-next" data-open-vol="${vol}" data-open-ch="${next.id}"><span class="pager-dir">下一篇 →</span><span class="pager-label">${escapeHtml(next.title)}</span></button>` : '<div></div>'}
    `;

    history.replaceState(null, '', `#read/${vol}/${ch.id}${anchor ? '/' + anchor : ''}`);

    if (anchor) {
      requestAnimationFrame(() => {
        const target = document.getElementById(anchor);
        if (target) {
          target.scrollIntoView({ behavior: 'smooth', block: 'start' });
          target.classList.add('is-highlighted-target');
          setTimeout(() => target.classList.remove('is-highlighted-target'), 2600);
        }
      });
    }
  }

  function wireInlineSimCards(container) {
    $$('.sim-card[data-sim-id]', container).forEach(card => {
      const simId = card.dataset.simId;
      const item = state.quizMap[simId];
      if (!item) return;

      const hint = $('.sim-hint', card);
      if (hint) hint.textContent = '點選選項即時核對解析';

      const body = $('.sim-body', card);
      const actions = document.createElement('div');
      actions.className = 'sim-inline-actions';
      actions.innerHTML = `
        <span class="sim-hint">點擊 (A)–(D) 選項作答</span>
        <button type="button" class="btn btn-ghost" style="min-height:34px;padding:0 12px;font-size:13px" data-reveal-exp>直接查看詳解</button>
      `;
      const expBox = document.createElement('div');
      expBox.className = 'sim-inline-exp';
      expBox.hidden = true;
      body.appendChild(actions);
      body.appendChild(expBox);

      const showExplanation = (picked) => {
        const isCorrect = picked && picked === item.answer;
        $$('.sim-opt', card).forEach(optEl => {
          const ltr = $('.opt-label', optEl).textContent.replace(/[()]/g, '').trim();
          optEl.classList.remove('is-selected', 'is-correct', 'is-wrong');
          if (ltr === item.answer) optEl.classList.add('is-correct');
          else if (picked && ltr === picked) optEl.classList.add('is-wrong');
        });
        if (picked) {
          if (isCorrect) state.wrongSet.delete(simId);
          else state.wrongSet.add(simId);
          saveWrong();
        }
        const verdictHtml = picked
          ? (isCorrect
              ? `<div class="exp-verdict ok">✓ 答對了！正確答案：${item.answer}</div>`
              : `<div class="exp-verdict err">✕ 您選擇 (${picked})，正確答案為 (${item.answer})（已加入錯題本）</div>`)
          : `<div class="exp-verdict ok">正確答案：${item.answer}</div>`;
        expBox.innerHTML = verdictHtml + item.explanationHtml;
        expBox.hidden = false;
      };

      $$('.sim-opt', card).forEach(optEl => {
        optEl.setAttribute('role', 'button');
        optEl.setAttribute('tabindex', '0');
        const pick = () => {
          const ltr = $('.opt-label', optEl).textContent.replace(/[()]/g, '').trim();
          showExplanation(ltr);
        };
        optEl.addEventListener('click', pick);
        optEl.addEventListener('keydown', e => {
          if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(); }
        });
      });

      $('[data-reveal-exp]', actions).addEventListener('click', () => {
        if (!expBox.hidden) { expBox.hidden = true; return; }
        showExplanation(null);
      });
    });
  }

  function setupTocObserver(toc) {
    if (state.tocObserver) state.tocObserver.disconnect();
    const links = new Map($$('.toc-a', $('#page-toc-list')).map(a => [a.dataset.tocId, a]));
    state.tocObserver = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          links.forEach(a => a.classList.remove('is-current'));
          const hit = links.get(entry.target.id);
          if (hit) hit.classList.add('is-current');
          break;
        }
      }
    }, { rootMargin: '-72px 0px -70% 0px' });

    toc.forEach(item => {
      const el = document.getElementById(item.id);
      if (el) state.tocObserver.observe(el);
    });
  }

  // Quiz Engine
  async function initQuizView(presetVol = null) {
    await ensureQuizBank();
    const volSel = $('#q-vol');
    if (!volSel.options.length) {
      volSel.innerHTML = `<option value="ALL">全部五冊（${state.quizBank.length} 題）</option>` +
        state.manifest.volumes.map(v => `<option value="${v.id}">${v.id} ${v.title}（${v.simTotal} 題）</option>`).join('');
    }
    if (presetVol) volSel.value = presetVol;
    populateQuizChapters();
    saveWrong();
    setView('quiz');
    history.replaceState(null, '', '#quiz');
  }

  function populateQuizChapters() {
    const vol = $('#q-vol').value;
    const chSel = $('#q-chap');
    if (vol === 'ALL') {
      chSel.innerHTML = '<option value="ALL">全部章節</option>';
      return;
    }
    const vObj = state.manifest.volumes.find(v => v.id === vol);
    const chs = vObj ? vObj.chapters.filter(c => c.kind === 'chapter') : [];
    chSel.innerHTML = '<option value="ALL">本冊全部章節</option>' +
      chs.map(c => `<option value="${c.id}">${escapeHtml(c.code + ' ' + c.title)}（${c.simCount} 題）</option>`).join('');
  }

  function startQuizSession() {
    const vol = $('#q-vol').value;
    const chap = $('#q-chap').value;
    const mode = $('#q-mode').value;
    const countVal = $('#q-count').value;
    const wrongOnly = $('#q-wrong-only').checked;

    let pool = state.quizBank.filter(q => {
      if (vol !== 'ALL' && q.volume !== vol) return false;
      if (chap !== 'ALL' && q.chapter !== chap) return false;
      if (wrongOnly && !state.wrongSet.has(q.id)) return false;
      return true;
    });

    if (!pool.length) {
      const stage = $('#quiz-stage');
      stage.hidden = false;
      stage.innerHTML = `<div class="quiz-summary"><p>目前篩選條件下沒有符合的題目${wrongOnly ? '（錯題本為空）' : ''}，請調整冊別或取消「僅練習錯題本」。</p></div>`;
      return;
    }

    // Fisher-Yates shuffle
    pool = [...pool];
    for (let i = pool.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    if (countVal !== 'ALL') pool = pool.slice(0, Number(countVal));

    if (state.quizSession && state.quizSession.timerId) clearInterval(state.quizSession.timerId);
    state.quizSession = {
      mode,
      questions: pool,
      idx: 0,
      picks: {},
      submitted: false,
      startedAt: Date.now(),
      timerId: null,
    };

    const presets = $('#quiz-presets');
    if (presets) presets.hidden = true;
    $('#quiz-stage').hidden = false;
    renderQuizQuestion();

    if (mode === 'exam') {
      state.quizSession.timerId = setInterval(() => {
        const el = $('#quiz-timer');
        if (!el || !state.quizSession || state.quizSession.submitted) return;
        const sec = Math.floor((Date.now() - state.quizSession.startedAt) / 1000);
        const mm = String(Math.floor(sec / 60)).padStart(2, '0');
        const ss = String(sec % 60).padStart(2, '0');
        el.textContent = `已作答時間 ${mm}:${ss}`;
      }, 1000);
    }
  }

  function renderQuizQuestion() {
    const s = state.quizSession;
    const stage = $('#quiz-stage');
    if (s.submitted) { renderQuizSummary(); return; }

    const q = s.questions[s.idx];
    const picked = s.picks[q.id];
    const answeredCount = Object.keys(s.picks).length;
    const showImmediate = s.mode === 'practice' && Boolean(picked);

    const optHtml = ['A', 'B', 'C', 'D'].filter(k => q.options[k]).map(ltr => {
      let cls = 'sim-opt';
      if (showImmediate) {
        if (ltr === q.answer) cls += ' is-correct';
        else if (ltr === picked) cls += ' is-wrong';
      } else if (ltr === picked) {
        cls += ' is-selected';
      }
      return `<div class="${cls}" role="button" tabindex="0" data-pick="${ltr}">
        <span class="opt-label">(${ltr})</span>
        <span class="opt-text">${(q.optionsHtml && q.optionsHtml[ltr]) || escapeHtml(q.options[ltr])}</span>
      </div>`;
    }).join('');

    let expHtml = '';
    if (showImmediate) {
      const ok = picked === q.answer;
      expHtml = `<div class="sim-inline-exp">
        <div class="exp-verdict ${ok ? 'ok' : 'err'}">${ok ? '✓ 答對了！正確答案：' + q.answer : '✕ 您選擇 (' + picked + ')，正確答案為 (' + q.answer + ')（已加入錯題本）'}</div>
        ${q.explanationHtml}
      </div>`;
    }

    stage.innerHTML = `
      <div class="quiz-topbar">
        <div>第 <strong>${s.idx + 1} / ${s.questions.length}</strong> 題（已作答 ${answeredCount} 題）</div>
        <div>
          <span class="vol-pill ${q.level === '初級' ? 'is-primary' : ''}">${q.volume}</span>
          <span style="margin-left:6px;color:var(--ink-secondary)">${escapeHtml(q.chapterTitle)}</span>
        </div>
        <div id="quiz-timer">${s.mode === 'exam' ? '計時模擬中' : '即時解析模式'}</div>
      </div>
      <div class="quiz-qcard">
        <div class="sim-header" style="margin-bottom:10px">
          <h3 class="sim-title" style="margin:0;border:none;padding:0">模擬題 ${escapeHtml(q.id)}</h3>
          <div class="sim-meta">
            <span class="sim-tag">${escapeHtml(q.type)}</span>
            <span class="sim-tag">難度：${escapeHtml(q.difficulty)}</span>
            ${q.code ? `<span class="sim-tag">${escapeHtml(q.code)}</span>` : ''}
          </div>
        </div>
        <div class="prose-body" style="font-size:15.5px">${q.stemHtml}</div>
        <div class="sim-options">${optHtml}</div>
        ${expHtml}
        <div class="quiz-nav-row">
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-secondary" id="q-prev" ${s.idx === 0 ? 'disabled' : ''}>← 上一題</button>
            <button type="button" class="btn btn-secondary" id="q-next" ${s.idx === s.questions.length - 1 ? 'disabled' : ''}>下一題 →</button>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <button type="button" class="btn btn-ghost" data-open-vol="${q.volume}" data-open-ch="${q.chapter}">檢視本章教材</button>
            <button type="button" class="btn btn-primary" id="q-finish">交卷並查看總分</button>
          </div>
        </div>
      </div>
    `;

    $$('[data-pick]', stage).forEach(el => {
      const choose = () => {
        const ltr = el.dataset.pick;
        s.picks[q.id] = ltr;
        if (s.mode === 'practice') {
          if (ltr === q.answer) state.wrongSet.delete(q.id);
          else state.wrongSet.add(q.id);
          saveWrong();
        }
        renderQuizQuestion();
      };
      el.addEventListener('click', choose);
      el.addEventListener('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); choose(); }
      });
    });

    const prevBtn = $('#q-prev', stage);
    const nextBtn = $('#q-next', stage);
    if (prevBtn) prevBtn.addEventListener('click', () => { s.idx = Math.max(0, s.idx - 1); renderQuizQuestion(); });
    if (nextBtn) nextBtn.addEventListener('click', () => { s.idx = Math.min(s.questions.length - 1, s.idx + 1); renderQuizQuestion(); });
    $('#q-finish', stage).addEventListener('click', () => {
      s.submitted = true;
      if (s.timerId) clearInterval(s.timerId);
      for (const item of s.questions) {
        const p = s.picks[item.id];
        if (p && p === item.answer) state.wrongSet.delete(item.id);
        else state.wrongSet.add(item.id);
      }
      saveWrong();
      renderQuizSummary();
    });
  }

  function renderQuizSummary() {
    const s = state.quizSession;
    const total = s.questions.length;
    let correct = 0;
    const reviewItems = s.questions.map((q, idx) => {
      const picked = s.picks[q.id] || '未作答';
      const ok = picked === q.answer;
      if (ok) correct++;
      return `<details style="border:1px solid var(--hairline);border-radius:4px;padding:12px 14px;margin-bottom:10px;background:var(--bg)" ${ok ? '' : 'open'}>
        <summary style="cursor:pointer;font-weight:700;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap">
          <span>${ok ? '✓' : '✕'} 第 ${idx + 1} 題 · ${escapeHtml(q.id)}（${escapeHtml(q.volume)}）</span>
          <span style="color:${ok ? 'var(--success)' : 'var(--danger)'}">作答：${picked} ｜ 正解：${q.answer}</span>
        </summary>
        <div style="margin-top:12px">
          <div class="prose-body" style="font-size:14.5px">${q.stemHtml}</div>
          <div class="sim-inline-exp">${q.explanationHtml}</div>
          <div style="margin-top:10px"><button type="button" class="jump-btn" data-open-vol="${q.volume}" data-open-ch="${q.chapter}">前往 ${q.volume} ${escapeHtml(q.chapterTitle)}</button></div>
        </div>
      </details>`;
    }).join('');

    const pct = Math.round((correct / total) * 100);
    const passed = pct >= 70;
    $('#quiz-stage').innerHTML = `
      <div class="quiz-summary">
        <div class="score-banner">
          <div class="score-big">${pct} 分</div>
          <div>答對 <strong>${correct} / ${total}</strong> 題｜${passed ? '已達 iPAS 70 分及格門檻' : '未達 70 分門檻，錯題已自動收錄至錯題本'}</div>
        </div>
        <div style="margin-bottom:20px;display:flex;gap:10px;flex-wrap:wrap">
          <button type="button" class="btn btn-primary" id="btn-retry-quiz">重新抽題練習</button>
        </div>
        ${reviewItems}
      </div>
    `;
    $('#btn-retry-quiz').addEventListener('click', startQuizSession);
  }

  // Official Index Lookup
  async function initOfficialView(presetExam = null) {
    await ensureOfficialIndex();
    if (presetExam) $('#off-exam').value = presetExam;
    renderOfficialTable();
    setView('official');
    history.replaceState(null, '', '#official');
  }

  function renderOfficialTable() {
    if (!state.officialIndex) return;
    const q = $('#off-query').value.trim().toLowerCase();
    const exam = $('#off-exam').value;
    const vol = $('#off-vol').value;

    const filtered = state.officialIndex.filter(r => {
      if (exam !== 'ALL' && r.exam !== exam) return false;
      if (vol !== 'ALL' && r.volume !== vol) return false;
      if (q && /^l[12]\d{4}$/.test(q)) return r.code.toLowerCase() === q;
      if (q) {
        const hay = `${r.id} ${r.exam} ${r.volume} ${r.code} 舊${r.oldCode} ${r.summary} ${r.chapterTitle} ${r.section}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    $('#off-meta').textContent = `顯示 ${filtered.length} / ${state.officialIndex.length} 筆官方公告試題對位紀錄`;
    $('#off-tbody').innerHTML = filtered.map(r => `
      <tr>
        <td class="nowrap"><code>${escapeHtml(r.id)}</code></td>
        <td class="nowrap">${escapeHtml(r.exam)}</td>
        <td class="nowrap"><span class="vol-pill ${r.level === '初級' ? 'is-primary' : ''}">${r.volume}</span></td>
        <td class="nowrap"><span class="ans-pill">${escapeHtml(r.answer)}</span></td>
        <td class="nowrap">${escapeHtml(r.page)}</td>
        <td>${escapeHtml(r.summary || r.chapterTitle)}<br><small>115.12 ${escapeHtml(r.code)} · 舊${escapeHtml(r.oldCode)}</small></td>
        <td class="nowrap"><button type="button" class="jump-btn" data-open-vol="${r.volume}" data-open-ch="${r.chapter}" data-open-anchor="${r.anchor}">${escapeHtml(r.section)}</button></td>
      </tr>
    `).join('');
  }

  // Global Search Dialog
  async function openSearchDialog() {
    await ensureSearchIndex();
    const dlg = $('#search-dialog');
    dlg.showModal();
    const inp = $('#global-search-input');
    inp.focus();
    inp.select();
    renderSearchResults(inp.value);
  }

  function renderSearchResults(rawQuery) {
    const box = $('#global-search-results');
    const q = rawQuery.trim().toLowerCase();
    if (!q) {
      box.innerHTML = '<div class="search-empty">輸入關鍵字搜尋五冊教科書章節與重點，例如：<code>MCP</code>、<code>RLM</code>、<code>Context Rot</code>、<code>SKILL.md</code>、<code>TCO</code>、<code>人工智慧基本法</code>。</div>';
      return;
    }
    const tokens = q.split(/\s+/).filter(Boolean);
    const hits = [];
    for (const item of state.searchIndex) {
      const hay = `${item.v} ${item.code} ${item.t} ${item.body}`.toLowerCase();
      if (tokens.every(tok => hay.includes(tok))) {
        let score = item.t.toLowerCase().includes(q) ? 10 : 1;
        if (item.k === 'section') score += 2;
        hits.push({ item, score });
      }
    }
    hits.sort((a, b) => b.score - a.score);
    const top = hits.slice(0, 30);
    if (!top.length) {
      box.innerHTML = `<div class="search-empty">找不到符合「${escapeHtml(rawQuery)}」的段落，請嘗試縮短關鍵字或切換中英文術語。</div>`;
      return;
    }
    box.innerHTML = top.map(({ item }) => `
      <button type="button" class="search-hit" data-open-vol="${item.v}" data-open-ch="${item.c}" data-open-anchor="${item.a}">
        <div class="search-hit-head">
          <span class="vol-pill ${(item.v === 'L11' || item.v === 'L12') ? 'is-primary' : ''}">${item.v}</span>
          <span>${escapeHtml(item.t)}</span>
        </div>
        <div class="search-hit-snippet">${escapeHtml(item.s)}</div>
      </button>
    `).join('');
  }

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[ch]));
  }

  // Global Event Delegation
  function wireEvents() {
    $('#btn-theme').addEventListener('click', toggleTheme);
    $('#btn-font-inc').addEventListener('click', () => stepFont(1));
    $('#btn-font-dec').addEventListener('click', () => stepFont(-1));
    $('#btn-sidebar-toggle').addEventListener('click', () => {
      if ($('#sidebar').classList.contains('is-open')) closeMobileSidebar();
      else openMobileSidebar();
    });
    $('#btn-sidebar-close').addEventListener('click', closeMobileSidebar);
    $('#sidebar-backdrop').addEventListener('click', closeMobileSidebar);

    $('#brand-home').addEventListener('click', e => { e.preventDefault(); setView('home'); history.replaceState(null, '', '#home'); });
    $$('.nav-tab').forEach(btn => {
      btn.addEventListener('click', () => {
        const v = btn.dataset.view;
        if (v === 'home') { setView('home'); history.replaceState(null, '', '#home'); }
        else if (v === 'reader') openChapter(state.vol, state.chapterId || 'ch01');
        else if (v === 'quiz') initQuizView();
        else if (v === 'official') initOfficialView();
      });
    });

    $('#btn-start-l11').addEventListener('click', () => openChapter('L11', 'ch01'));
    $('#btn-start-quiz').addEventListener('click', () => initQuizView('L11'));
    $('#btn-start-official').addEventListener('click', () => initOfficialView('ALL'));

    $('#q-vol').addEventListener('change', populateQuizChapters);
    $('#btn-launch-quiz').addEventListener('click', startQuizSession);
    $('#btn-clear-wrong').addEventListener('click', () => {
      state.wrongSet.clear();
      saveWrong();
    });

    $('#off-query').addEventListener('input', renderOfficialTable);
    $('#off-exam').addEventListener('change', renderOfficialTable);
    $('#off-vol').addEventListener('change', renderOfficialTable);

    $('#btn-open-search').addEventListener('click', openSearchDialog);
    $('#btn-close-search').addEventListener('click', () => $('#search-dialog').close());
    $('#global-search-input').addEventListener('input', e => renderSearchResults(e.target.value));
    $('#search-dialog').addEventListener('click', e => {
      if (e.target === $('#search-dialog')) $('#search-dialog').close();
    });

    document.addEventListener('click', e => {
      const volToggle = e.target.closest('[data-vol-toggle]');
      if (volToggle) {
        const acc = volToggle.closest('.vol-accordion');
        const list = $('.vol-chapters', acc);
        const willOpen = list.hidden;
        list.hidden = !willOpen;
        volToggle.classList.toggle('is-open', willOpen);
        volToggle.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
        return;
      }
      const openTarget = e.target.closest('[data-open-vol]');
      if (openTarget) {
        if ($('#search-dialog').open) $('#search-dialog').close();
        openChapter(openTarget.dataset.openVol, openTarget.dataset.openCh, openTarget.dataset.openAnchor || '');
        return;
      }
      const quizVol = e.target.closest('[data-quiz-vol]');
      if (quizVol) {
        initQuizView(quizVol.dataset.quizVol);
        return;
      }
      const preset = e.target.closest('[data-preset-vol]');
      if (preset) {
        $('#q-vol').value = preset.dataset.presetVol;
        populateQuizChapters();
        $('#q-mode').value = preset.dataset.presetMode;
        $('#q-count').value = preset.dataset.presetCount;
        $('#q-wrong-only').checked = false;
        startQuizSession();
      }
    });

    document.addEventListener('keydown', e => {
      if ((e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) {
        e.preventDefault();
        openSearchDialog();
      } else if (e.key === 'Escape') {
        closeMobileSidebar();
      }
    });

    window.addEventListener('scroll', () => {
      if (state.view !== 'reader') return;
      const doc = document.documentElement;
      const max = doc.scrollHeight - doc.clientHeight;
      const pct = max > 0 ? Math.min(100, Math.max(0, (window.scrollY / max) * 100)) : 0;
      $('#read-progress-bar').style.width = `${pct.toFixed(1)}%`;
    }, { passive: true });
  }

  async function handleHashRoute() {
    const hash = location.hash.replace(/^#/, '');
    if (hash.startsWith('read/')) {
      const [, v, c, a] = hash.split('/');
      if (v && c) {
        if (state.view === 'reader' && state.vol === v && state.chapterId === c) {
          if (a) {
            const target = document.getElementById(a);
            if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
          }
          return;
        }
        await openChapter(v, c, a || '');
        return;
      }
    } else if (hash === 'quiz') {
      if (state.view !== 'quiz') await initQuizView();
      return;
    } else if (hash === 'official') {
      if (state.view !== 'official') await initOfficialView();
      return;
    } else if (hash === 'home' || hash === '') {
      setView('home');
    }
  }

  async function boot() {
    initPreferences();
    wireEvents();
    state.manifest = await loadJSON('data/manifest.json');
    renderHome();
    renderSidebar();

    window.addEventListener('hashchange', () => {
      handleHashRoute().catch(console.error);
    });
    await handleHashRoute();
  }

  boot().catch(err => {
    console.error(err);
    $('#main-content').innerHTML = `<div style="padding:40px;max-width:640px;margin:0 auto"><h2>載入教材資料失敗</h2><p>${escapeHtml(err.message)}</p><p>請透過本機 HTTP 伺服器或 GitHub Pages 開啟（瀏覽器安全政策不允許直接以 <code>file://</code> 讀取 JSON）。</p></div>`;
  });
})();
