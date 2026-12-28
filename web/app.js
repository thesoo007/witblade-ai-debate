(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);

  const SIDE_CN = { pro: '正方', con: '反方' };
  const STAGE_CN = {
    opening: '开篇立论',
    debate: '自由辩论',
    closing: '结辩陈词',
    verdict: '主持人点评',
  };
  const ATTACK_CN = {
    challenge_premise: '质疑前提',
    weaken_evidence: '削弱论据',
    flawed_reasoning: '指出推理漏洞',
    concede_rebut: '让步反驳',
    counter_impact: '反打影响',
  };
  const WINNER_CN = {
    pro: '正方占优',
    con: '反方占优',
    draw: '势均力敌',
  };

  const state = {
    topics: [],
    topicCategories: {},
    characters: [],
    charById: {},
    charactersLoaded: false,
    charDraft: null,
    debaterIds: [],
    sides: {},
    hostId: '',
    sessionId: null,
    personasById: {},
    personaLanes: [],
    host: null,
    mock: false,
    running: false,
    done: false,
    replaying: false,
    abort: null,
    currentBubble: null,
    turns: [],
    votes: { pro: 0, con: 0, laugh: 0 },
  };

  function esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, (ch) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    }[ch]));
  }

  let toastTimer = null;
  function showToast(msg, ms = 2600) {
    const t = $('toast');
    t.textContent = msg;
    t.classList.remove('hidden');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.add('hidden'), ms);
  }

  function setStatus(text, kind) {
    $('statusText').textContent = text;
    $('statusDot').className = 'dot' + (kind ? ' ' + kind : '');
  }

  function scrollFeed() {
    const feed = $('feed');
    feed.scrollTop = feed.scrollHeight;
  }

  function updateVotes(votes) {
    state.votes = { ...state.votes, ...(votes || {}) };
    $('vPro').textContent = state.votes.pro ?? 0;
    $('vCon').textContent = state.votes.con ?? 0;
    $('vLaugh').textContent = state.votes.laugh ?? 0;
  }

  function truncateText(text, n) {
    const s = String(text || '');
    return s.length > n ? s.slice(0, n) + '…' : s;
  }

  // ---------------- 本地 SVG 头像（Q 版大头） ----------------
  let avatarSeq = 0;

  function avatarSvg(avatar, size = 64) {
    const a = avatar || {};
    const bg = a.bg || '#ffe9c7';
    const skin = a.skin || '#ffd9b8';
    const hairColor = a.hair_color || '#2b2b3a';
    const outfit = a.outfit || '#7c5cff';
    const hair = a.hair || 'short';
    const beard = a.beard || 'none';
    const mustache = !!a.mustache;
    const glasses = !!a.glasses;
    const access = a.accessory || 'none';
    const expression = a.expression || 'smile';
    const ink = '#1d1a2f';
    const cid = 'av' + ++avatarSeq;
    const p = [];

    p.push(`<circle cx="60" cy="60" r="56" fill="${bg}" stroke="${ink}" stroke-width="4"/>`);
    p.push(`<clipPath id="${cid}"><circle cx="60" cy="60" r="54"/></clipPath>`);
    p.push(`<g clip-path="url(#${cid})">`);
    p.push(`<path d="M16 122 Q28 88 60 88 Q92 88 104 122 Z" fill="${outfit}" stroke="${ink}" stroke-width="4"/>`);
    p.push(`<rect x="50" y="78" width="20" height="16" rx="6" fill="${skin}" stroke="${ink}" stroke-width="4"/>`);
    p.push(`<circle cx="28" cy="58" r="7" fill="${skin}" stroke="${ink}" stroke-width="4"/>`);
    p.push(`<circle cx="92" cy="58" r="7" fill="${skin}" stroke="${ink}" stroke-width="4"/>`);
    p.push(`<ellipse cx="60" cy="56" rx="31" ry="33" fill="${skin}" stroke="${ink}" stroke-width="4"/>`);

    if (hair === 'curly') {
      p.push(`<path d="M29 50 Q26 26 46 20 Q60 10 78 20 Q92 26 91 50 Q84 40 78 44 Q74 30 60 32 Q46 30 42 44 Q36 40 29 50 Z" fill="${hairColor}" stroke="${ink}" stroke-width="4"/>`);
      p.push(`<circle cx="31" cy="48" r="7" fill="${hairColor}" stroke="${ink}" stroke-width="3"/>`);
      p.push(`<circle cx="89" cy="48" r="7" fill="${hairColor}" stroke="${ink}" stroke-width="3"/>`);
    } else if (hair === 'bun') {
      p.push(`<circle cx="60" cy="18" r="11" fill="${hairColor}" stroke="${ink}" stroke-width="4"/>`);
      p.push(`<path d="M29 50 Q28 22 60 20 Q92 22 91 50 Q84 36 60 36 Q36 36 29 50 Z" fill="${hairColor}" stroke="${ink}" stroke-width="4"/>`);
    } else if (hair === 'wild') {
      p.push(`<path d="M27 50 Q14 34 32 26 Q28 8 48 18 Q54 2 66 16 Q84 6 80 24 Q100 26 92 44 Q96 52 90 54 Q86 40 76 38 Q76 28 64 32 Q56 26 44 36 Q36 32 27 50 Z" fill="${hairColor}" stroke="${ink}" stroke-width="4"/>`);
      p.push(`<path d="M28 44 Q18 52 24 62" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`);
      p.push(`<path d="M92 44 Q102 52 96 62" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`);
    } else {
      p.push(`<path d="M29 52 Q26 20 60 18 Q94 20 91 52 Q84 38 76 40 Q68 28 52 34 Q40 30 34 42 Q31 46 29 52 Z" fill="${hairColor}" stroke="${ink}" stroke-width="4"/>`);
    }

    if (beard === 'full') {
      p.push(`<path d="M36 68 Q40 98 60 100 Q80 98 84 68 Q78 80 60 80 Q42 80 36 68 Z" fill="${hairColor}" stroke="${ink}" stroke-width="3"/>`);
    } else if (beard === 'goatee') {
      p.push(`<path d="M53 84 Q60 98 67 84 Q60 88 53 84 Z" fill="${hairColor}" stroke="${ink}" stroke-width="3"/>`);
    }
    if (mustache) {
      p.push(`<path d="M45 72 Q52 66 60 72 Q68 66 75 72" fill="none" stroke="${ink}" stroke-width="5" stroke-linecap="round"/>`);
    }

    if (expression === 'smile' || expression === 'grin') {
      p.push(`<path d="M44 54 Q49 48 54 54" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`);
      p.push(`<path d="M66 54 Q71 48 76 54" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`);
    } else if (expression === 'smirk') {
      p.push(`<circle cx="49" cy="55" r="4" fill="${ink}"/>`);
      p.push(`<circle cx="71" cy="55" r="4" fill="${ink}"/>`);
      p.push(`<path d="M42 45 Q49 41 56 45" fill="none" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>`);
      p.push(`<path d="M64 44 Q71 40 78 45" fill="none" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>`);
    } else if (expression === 'serious') {
      p.push(`<circle cx="49" cy="55" r="4" fill="${ink}"/>`);
      p.push(`<circle cx="71" cy="55" r="4" fill="${ink}"/>`);
      p.push(`<path d="M42 44 L56 47" fill="none" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>`);
      p.push(`<path d="M78 44 L64 47" fill="none" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>`);
    } else {
      p.push(`<circle cx="49" cy="55" r="4" fill="${ink}"/>`);
      p.push(`<circle cx="71" cy="55" r="4" fill="${ink}"/>`);
      p.push(`<path d="M43 45 Q49 42 55 45" fill="none" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>`);
      p.push(`<path d="M65 45 Q71 42 77 45" fill="none" stroke="${ink}" stroke-width="3" stroke-linecap="round"/>`);
    }

    p.push(`<ellipse cx="40" cy="66" rx="6" ry="3.5" fill="#ff9aa2" opacity="0.7"/>`);
    p.push(`<ellipse cx="80" cy="66" rx="6" ry="3.5" fill="#ff9aa2" opacity="0.7"/>`);

    if (expression === 'smile') {
      p.push(`<path d="M51 76 Q60 84 69 76" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`);
    } else if (expression === 'grin') {
      p.push(`<path d="M49 74 Q60 90 71 74 Z" fill="#ff6b81" stroke="${ink}" stroke-width="4" stroke-linejoin="round"/>`);
    } else if (expression === 'smirk') {
      p.push(`<path d="M52 77 Q60 82 70 74" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`);
    } else if (expression === 'serious') {
      p.push(`<path d="M52 78 L68 78" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`);
    } else {
      p.push(`<path d="M53 77 Q60 80 67 77" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round"/>`);
    }

    if (glasses) {
      p.push(`<rect x="38" y="48" width="22" height="16" rx="7" fill="none" stroke="${ink}" stroke-width="3.5"/>`);
      p.push(`<rect x="60" y="48" width="22" height="16" rx="7" fill="none" stroke="${ink}" stroke-width="3.5"/>`);
    }

    if (access === 'question') {
      p.push(`<text x="94" y="36" font-size="34" font-weight="900" fill="#3b82f6" stroke="${ink}" stroke-width="1.5" text-anchor="middle">?</text>`);
    } else if (access === 'butterfly') {
      p.push(`<g transform="translate(94 28) rotate(15)"><ellipse cx="-6" cy="0" rx="8" ry="6" fill="#ffb3d1" stroke="${ink}" stroke-width="2.5"/><ellipse cx="6" cy="0" rx="8" ry="6" fill="#ffb3d1" stroke="${ink}" stroke-width="2.5"/><ellipse cx="-4" cy="8" rx="5" ry="4" fill="#ffd6e7" stroke="${ink}" stroke-width="2.5"/><ellipse cx="4" cy="8" rx="5" ry="4" fill="#ffd6e7" stroke="${ink}" stroke-width="2.5"/></g>`);
    } else if (access === 'book') {
      p.push(`<g transform="translate(98 72) rotate(8)"><rect x="-10" y="-8" width="20" height="16" rx="2" fill="#fff6d6" stroke="${ink}" stroke-width="3"/><line x1="0" y1="-8" x2="0" y2="8" stroke="${ink}" stroke-width="2.5"/></g>`);
    } else if (access === 'formula') {
      p.push(`<text x="96" y="32" font-size="14" font-weight="800" fill="#7c5cff" stroke="${ink}" stroke-width="1" text-anchor="middle" transform="rotate(12 96 32)">E=mc²</text>`);
    } else if (access === 'mic') {
      p.push(`<g transform="translate(96 80) rotate(-18)"><rect x="-5" y="-18" width="10" height="20" rx="5" fill="#c7ccd8" stroke="${ink}" stroke-width="3"/><line x1="0" y1="2" x2="0" y2="16" stroke="${ink}" stroke-width="4"/><line x1="-6" y1="16" x2="6" y2="16" stroke="${ink}" stroke-width="4" stroke-linecap="round"/></g>`);
    }

    p.push('</g>');
    p.push(`<circle cx="60" cy="60" r="56" fill="none" stroke="${ink}" stroke-width="4"/>`);
    return `<svg class="avatar-svg" width="${size}" height="${size}" viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">${p.join('')}</svg>`;
  }

  // ---------------- 角色库 / 阵容选择 ----------------
  async function loadCharacters(preserve = false, autoSelectId = null) {
    try {
      const resp = await fetch('/api/characters');
      const data = await resp.json();
      state.characters = data.characters || [];
      state.charById = {};
      state.characters.forEach((c) => { state.charById[c.id] = c; });
      state.charactersLoaded = true;

      if (preserve && state.debaterIds.length) {
        state.debaterIds = state.debaterIds.filter((id) => state.charById[id]);
        if (!state.charById[state.hostId]) {
          state.hostId = state.charById[data.default_host]
            ? data.default_host
            : (state.characters[0] ? state.characters[0].id : '');
        }
        state.debaterIds = state.debaterIds.filter((id) => id !== state.hostId);
        state.debaterIds.forEach((id) => {
          if (state.sides[id] !== 'pro' && state.sides[id] !== 'con') {
            state.sides[id] = 'pro';
          }
        });
        if (autoSelectId) addDebaterLocal(autoSelectId);
      } else {
        const defaults = (data.default_debaters || []).filter((id) => state.charById[id]);
        state.debaterIds = defaults.length
          ? defaults.slice()
          : state.characters.slice(0, 3).map((c) => c.id);
        state.hostId = state.charById[data.default_host]
          ? data.default_host
          : (state.characters[0] ? state.characters[0].id : '');
        state.debaterIds = state.debaterIds.filter((id) => id !== state.hostId);
        state.sides = {};
        autoAssignAll();
      }

      renderRoster();
      renderHostSelect();
      renderRosterHint();
      state.host = state.charById[state.hostId] || null;
      renderLineup(selectionPersonas(), state.host);
    } catch (err) {
      $('roster').innerHTML = '<div class="placeholder">角色加载失败</div>';
    }
  }

  function addDebaterLocal(id) {
    if (
      !state.charById[id] ||
      state.debaterIds.includes(id) ||
      state.hostId === id ||
      state.debaterIds.length >= 4
    ) {
      return false;
    }
    state.debaterIds.push(id);
    const pro = state.debaterIds.filter((x) => x !== id && state.sides[x] === 'pro').length;
    const con = state.debaterIds.filter((x) => x !== id && state.sides[x] === 'con').length;
    state.sides[id] = pro <= con ? 'pro' : 'con';
    return true;
  }

  function autoAssignAll() {
    const n = state.debaterIds.length;
    const proCount = Math.ceil(n / 2);
    state.debaterIds.forEach((id, i) => {
      state.sides[id] = i < proCount ? 'pro' : 'con';
    });
  }

  function selectionPersonas() {
    return state.debaterIds
      .map((id) => {
        const c = state.charById[id];
        return c ? { ...c, side: state.sides[id] || 'pro' } : null;
      })
      .filter(Boolean);
  }

  function renderRoster() {
    const box = $('roster');
    if (!state.characters.length) {
      box.innerHTML = '<div class="placeholder">角色加载中…</div>';
      return;
    }
    box.innerHTML = state.characters.map((c) => {
      const selected = state.debaterIds.includes(c.id);
      const isHost = c.id === state.hostId;
      const side = state.sides[c.id] || 'pro';
      const sideBtn = selected
        ? `<button class="roster-side ${side}" data-side="${esc(c.id)}" title="点击切换正反方">${SIDE_CN[side]}</button>`
        : '';
      const hostTag = isHost ? '<span class="host-tag">主持</span>' : '';
      const hostBtn = isHost
        ? ''
        : `<button class="roster-host" data-host="${esc(c.id)}" title="设为主持人">🎙</button>`;
      const delBtn =
        c.source === 'custom'
          ? `<button class="roster-del" data-del="${esc(c.id)}" title="删除自定义角色">✕</button>`
          : '';
      return `<div class="roster-item ${selected ? 'selected' : ''} ${isHost ? 'is-host' : ''}" data-cid="${esc(c.id)}">
        <div class="roster-avatar">${avatarSvg(c.avatar, 46)}</div>
        <div class="roster-info">
          <div class="roster-name">${esc(c.name)}<span class="roster-nick">${c.nickname ? esc(c.nickname) : ''}</span>${hostTag}</div>
          <div class="roster-title">${esc(c.era || '')} · ${esc(c.title || '')}</div>
        </div>
        ${sideBtn}
        ${hostBtn}
        ${delBtn}
      </div>`;
    }).join('');

    box.querySelectorAll('.roster-item').forEach((el) => {
      el.addEventListener('click', (ev) => {
        if (
          ev.target.closest('.roster-side') ||
          ev.target.closest('.roster-host') ||
          ev.target.closest('.roster-del')
        ) {
          return;
        }
        toggleDebater(el.dataset.cid);
      });
    });
    box.querySelectorAll('.roster-side').forEach((btn) => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        toggleSide(btn.dataset.side);
      });
    });
    box.querySelectorAll('.roster-host').forEach((btn) => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        setHost(btn.dataset.host);
      });
    });
    box.querySelectorAll('.roster-del').forEach((btn) => {
      btn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        deleteCustomCharacter(btn.dataset.del);
      });
    });
  }

  function renderHostSelect() {
    const sel = $('hostSelect');
    if (!sel) return;
    if (!state.characters.length) {
      sel.innerHTML = '';
      return;
    }
    if (!state.charById[state.hostId]) state.hostId = state.characters[0].id;
    sel.innerHTML = state.characters.map((c) => {
      const label = `${c.name}${c.nickname ? '（' + c.nickname + '）' : ''}`;
      return `<option value="${esc(c.id)}"${c.id === state.hostId ? ' selected' : ''}>${esc(label)}</option>`;
    }).join('');
  }

  function renderRosterHint() {
    const el = $('rosterHint');
    if (!el) return;
    const pro = state.debaterIds.filter((id) => state.sides[id] === 'pro').length;
    const con = state.debaterIds.filter((id) => state.sides[id] === 'con').length;
    const n = state.debaterIds.length;
    if (n < 2) {
      el.textContent = '至少选择 2 位辩手（1v1）';
      el.className = 'roster-hint warn';
      return;
    }
    if (n > 4) {
      el.textContent = '最多选择 4 位辩手（2v2）';
      el.className = 'roster-hint warn';
      return;
    }
    if (!pro || !con) {
      el.textContent = `当前：正方 ${pro} · 反方 ${con}，两方都至少需要 1 位`;
      el.className = 'roster-hint warn';
      return;
    }
    el.textContent = `已选 ${n} 位：正方 ${pro} · 反方 ${con}（${pro}v${con}）`;
    el.className = 'roster-hint';
  }

  function toggleDebater(id) {
    if (state.running) {
      showToast('辩论进行中，结束后再改阵容');
      return;
    }
    if (state.hostId === id) {
      promoteHostToDebater();
      return;
    }
    const idx = state.debaterIds.indexOf(id);
    if (idx >= 0) {
      state.debaterIds.splice(idx, 1);
      delete state.sides[id];
    } else {
      if (!addDebaterLocal(id)) {
        showToast('最多选 4 位辩手（2v2）');
        return;
      }
    }
    renderRoster();
    renderRosterHint();
    renderLineup(selectionPersonas(), state.charById[state.hostId] || null);
  }

  function toggleSide(id) {
    if (state.running) {
      showToast('辩论进行中，结束后再调整立场');
      return;
    }
    if (!state.debaterIds.includes(id)) return;
    state.sides[id] = state.sides[id] === 'pro' ? 'con' : 'pro';
    renderRoster();
    renderRosterHint();
    renderLineup(selectionPersonas(), state.charById[state.hostId] || null);
  }

  function setHost(id) {
    if (state.running) {
      showToast('辩论进行中，结束后再换主持人');
      renderHostSelect();
      return;
    }
    const target = state.charById[id];
    if (!target || id === state.hostId) return;
    const oldHostId = state.hostId;
    const oldHost = state.charById[oldHostId];
    const idx = state.debaterIds.indexOf(id);
    let swapped = false;
    if (idx >= 0) {
      if (oldHost) {
        // 指定一位已上场辩手当主持：与现任主持人互换席位，保持阵容人数与立场
        const side = state.sides[id] || 'pro';
        state.debaterIds.splice(idx, 1, oldHostId);
        delete state.sides[id];
        state.sides[oldHostId] = side;
        swapped = true;
      } else {
        state.debaterIds.splice(idx, 1);
        delete state.sides[id];
      }
    }
    state.hostId = id;
    state.host = target;
    renderRoster();
    renderHostSelect();
    renderRosterHint();
    renderLineup(selectionPersonas(), state.host);
    showToast(
      swapped && oldHost
        ? `${target.name} 成为主持人，${oldHost.name} 接替辩手席位`
        : `${target.name} 成为主持人`
    );
  }

  function onHostChange() {
    const sel = $('hostSelect');
    if (sel) setHost(sel.value);
  }

  function promoteHostToDebater() {
    if (state.running) {
      showToast('辩论进行中，结束后再改阵容');
      return;
    }
    const oldHostId = state.hostId;
    const oldHost = state.charById[oldHostId];
    if (!oldHost) return;
    let newHostId = '';

    if (state.debaterIds.length < 4) {
      const candidate = state.characters.find(
        (c) => c.id !== oldHostId && !state.debaterIds.includes(c.id)
      );
      if (candidate) {
        state.debaterIds.push(oldHostId);
        const pro = state.debaterIds.filter(
          (x) => x !== oldHostId && state.sides[x] === 'pro'
        ).length;
        const con = state.debaterIds.filter(
          (x) => x !== oldHostId && state.sides[x] === 'con'
        ).length;
        state.sides[oldHostId] = pro <= con ? 'pro' : 'con';
        newHostId = candidate.id;
      }
    }

    if (!newHostId) {
      const swapId = state.debaterIds[state.debaterIds.length - 1];
      if (!swapId) {
        showToast('没有可交换的辩手');
        return;
      }
      const swapSide = state.sides[swapId] || 'pro';
      state.debaterIds = state.debaterIds.filter((x) => x !== swapId);
      delete state.sides[swapId];
      if (!state.debaterIds.includes(oldHostId)) {
        state.debaterIds.push(oldHostId);
        state.sides[oldHostId] = swapSide;
      }
      newHostId = swapId;
    }

    state.hostId = newHostId;
    state.host = state.charById[newHostId] || null;
    renderRoster();
    renderHostSelect();
    renderRosterHint();
    renderLineup(selectionPersonas(), state.host);
    showToast(
      `已把 ${oldHost.name} 换为辩手，${state.host ? state.host.name : ''} 成为新主持人`
    );
  }

  // ---------------- 开放角色：生成 / 编辑 / 保存 ----------------
  function hideFormError(id) {
    const el = $(id);
    if (!el) return;
    el.textContent = '';
    el.classList.add('hidden');
  }

  function showFormError(id, msg) {
    const el = $(id);
    if (!el) return;
    el.textContent = msg;
    el.classList.remove('hidden');
  }

  function openCharModal() {
    if (state.running) {
      showToast('辩论进行中，结束后再添加角色');
      return;
    }
    state.charDraft = null;
    $('charModal').classList.remove('hidden');
    $('charStep1').classList.remove('hidden');
    $('charStep2').classList.add('hidden');
    $('charNameInput').value = '';
    $('charNotesInput').value = '';
    $('charReferenceInput').value = '';
    $('charConfirm').checked = false;
    hideFormError('charGenError');
    hideFormError('charSaveError');
    $('charNameInput').focus();
  }

  function closeCharModal() {
    $('charModal').classList.add('hidden');
  }

  async function generateCharDraft() {
    const name = $('charNameInput').value.trim();
    const notes = $('charNotesInput').value.trim();
    const reference = $('charReferenceInput').value.trim();
    if (!name) {
      showToast('请先输入角色名');
      return;
    }
    hideFormError('charGenError');
    const btn = $('charGenBtn');
    btn.disabled = true;
    btn.textContent = '✨ 正在生成人设卡…';
    try {
      const resp = await fetch('/api/characters/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, notes, reference }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        showFormError('charGenError', data.detail || ('生成失败：' + resp.status));
        return;
      }
      if (!data.supported) {
        showFormError(
          'charGenError',
          data.reason || '这个角色暂时不支持（仅支持已故 / 公有领域角色，禁止在世真人）'
        );
        return;
      }
      state.charDraft = data.character || {};
      renderCharDraft(data.character || {}, data.reason || '');
      $('charStep1').classList.add('hidden');
      $('charStep2').classList.remove('hidden');
    } catch (err) {
      showFormError('charGenError', '生成失败：' + err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = '✨ 生成人设卡';
    }
  }

  function currentDraftAvatar() {
    const draft = state.charDraft || {};
    const a = draft.avatar || {};
    return {
      bg: a.bg || '#ffe9c7',
      skin: a.skin || '#ffd9b8',
      hair: $('dHair').value,
      hair_color: a.hair_color || '#2b2b3a',
      beard: $('dBeard').value,
      mustache: $('dMustache').checked,
      glasses: $('dGlasses').checked,
      outfit: $('dOutfit').value,
      accessory: $('dAccessory').value,
      expression: $('dExpression').value,
    };
  }

  function previewDraftAvatar() {
    if (!state.charDraft) return;
    $('charAvatarPreview').innerHTML = avatarSvg(currentDraftAvatar(), 100);
  }

  function renderCharDraft(draft, reason) {
    const a = draft.avatar || {};
    $('dName').value = draft.name || '';
    $('dNickname').value = draft.nickname || '';
    $('dTitle').value = draft.title || '';
    $('dEra').value = draft.era || '';
    $('dTagline').value = draft.tagline || '';
    $('dStyle').value = draft.style || '';
    $('dCatchphrase').value = draft.catchphrase || '';
    $('dTraits').value = draft.traits || '';
    $('dCoreIdeas').value = draft.core_ideas || '';
    $('dTendency').value = draft.debate_tendency || '';
    $('dWeakness').value = draft.weakness || '';
    $('dColor').value = /^#[0-9a-fA-F]{6}$/.test(draft.color || '') ? draft.color : '#7c5cff';
    $('dOutfit').value = /^#[0-9a-fA-F]{6}$/.test(a.outfit || '') ? a.outfit : '#7c5cff';
    $('dHair').value = a.hair || 'short';
    $('dAccessory').value = a.accessory || 'none';
    $('dExpression').value = a.expression || 'smile';
    $('dBeard').value = a.beard || 'none';
    $('dMustache').checked = !!a.mustache;
    $('dGlasses').checked = !!a.glasses;
    const ref = ($('charReferenceInput') && $('charReferenceInput').value.trim()) || '';
    $('dSourceNote').value =
      draft.source_note || (ref ? 'AI 生成（参考用户提供资料）' : 'AI 生成（纯模型知识）');
    $('charAvatarPreview').innerHTML = avatarSvg(a, 100);
    $('charDraftReason').textContent = reason
      ? `人设草稿（${reason}）—— 请确认或修改后保存。`
      : '以下为 AI 生成的人设草稿，请确认或修改后保存。';
    $('charConfirm').checked = false;
    hideFormError('charSaveError');
  }

  async function saveCharDraft() {
    if (!state.charDraft) return;
    if (!$('charConfirm').checked) {
      showFormError(
        'charSaveError',
        '请先勾选确认：该角色已故 / 属于公有领域虚构角色 / 为已故名人，且不是仍在世的真人'
      );
      return;
    }
    const payload = {
      name: $('dName').value.trim(),
      nickname: $('dNickname').value.trim(),
      title: $('dTitle').value.trim(),
      era: $('dEra').value.trim(),
      tagline: $('dTagline').value.trim(),
      style: $('dStyle').value.trim(),
      catchphrase: $('dCatchphrase').value.trim(),
      traits: $('dTraits').value.trim(),
      core_ideas: $('dCoreIdeas').value.trim(),
      debate_tendency: $('dTendency').value.trim(),
      weakness: $('dWeakness').value.trim(),
      source_note: $('dSourceNote').value.trim(),
      color: $('dColor').value,
      avatar: currentDraftAvatar(),
    };
    if (!payload.name) {
      showFormError('charSaveError', '角色名不能为空');
      return;
    }
    hideFormError('charSaveError');
    const btn = $('charSaveBtn');
    btn.disabled = true;
    btn.textContent = '💾 正在保存…';
    try {
      const resp = await fetch('/api/characters', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ character: payload, confirmed: true }),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        showFormError('charSaveError', data.detail || ('保存失败：' + resp.status));
        return;
      }
      const saved = data.character || {};
      closeCharModal();
      showToast('角色已加入角色库');
      await loadCharacters(true, saved.id || null);
    } catch (err) {
      showFormError('charSaveError', '保存失败：' + err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = '💾 保存并加入角色库';
    }
  }

  async function deleteCustomCharacter(id) {
    if (state.running) {
      showToast('辩论进行中，结束后再删除角色');
      return;
    }
    if (!window.confirm('确定从角色库删除这个自定义角色吗？')) return;
    try {
      const resp = await fetch(`/api/characters/${encodeURIComponent(id)}`, {
        method: 'DELETE',
      });
      if (!resp.ok) {
        showToast('删除失败');
        return;
      }
      state.debaterIds = state.debaterIds.filter((x) => x !== id);
      delete state.sides[id];
      if (state.hostId === id) state.hostId = '';
      await loadCharacters(true);
      showToast('已删除自定义角色');
    } catch (err) {
      showToast('删除失败：' + err.message);
    }
  }

  function validateSelection() {
    if (!state.charactersLoaded) return '角色还没加载好，稍等再试';
    const pro = state.debaterIds.filter((id) => state.sides[id] === 'pro').length;
    const con = state.debaterIds.filter((id) => state.sides[id] === 'con').length;
    if (state.debaterIds.length < 2) return '至少选择 2 位辩手（1v1）';
    if (state.debaterIds.length > 4) return '最多选择 4 位辩手（2v2）';
    if (!pro || !con) return '正方和反方都至少需要 1 位辩手';
    if (!state.hostId) return '请选择主持人';
    if (state.debaterIds.includes(state.hostId)) return '主持人不能同时担任辩手';
    return '';
  }

  // ---------------- 舞台阵容（Q 版角色席） ----------------
  function lineupCard(p, isHost) {
    const side = p.side || '';
    const badge = isHost
      ? '<span class="side-badge host">主持</span>'
      : `<span class="side-badge ${esc(side)}">${SIDE_CN[side] || ''}</span>`;
    return `<div class="lineup-card ${isHost ? 'host' : esc(side)}" data-id="${esc(p.id)}" style="--speaker-color:${esc(p.color || '#7c5cff')}">
      <div class="lineup-avatar">${avatarSvg(p.avatar, 62)}</div>
      <div class="lineup-name">${esc(p.name)}${badge}</div>
      <div class="lineup-title">${esc(p.title || p.era || '')}</div>
    </div>`;
  }

  function renderLineup(personas, host) {
    const box = $('lineup');
    if (!box) return;
    const list = (personas || []).filter(Boolean);
    state.personaLanes = list.slice();
    state.personasById = {};
    list.forEach((p) => { state.personasById[p.id] = p; });
    state.host = host || null;
    if (!list.length && !host) {
      box.innerHTML = '';
      box.classList.add('hidden');
      return;
    }
    box.classList.remove('hidden');
    const html = list.map((p) => lineupCard(p, false));
    if (host) html.push(lineupCard(host, true));
    box.innerHTML = html.join('');
  }

  function highlightSpeaker(id) {
    document.querySelectorAll('.lineup-card').forEach((card) => {
      card.classList.toggle('active', card.dataset.id === id);
    });
  }

  // ---------------- 话题 ----------------
  async function loadTopics() {
    try {
      const resp = await fetch('/api/topics');
      const data = await resp.json();
      state.topics = data.topics || [];
      state.topicCategories = data.categories || {};
      const sel = $('topicCategorySelect');
      if (sel) {
        const current = sel.value || '全部';
        const cats = Object.keys(state.topicCategories);
        sel.innerHTML =
          '<option value="全部">全部</option>' +
          cats.map((c) => `<option value="${esc(c)}">${esc(c)}</option>`).join('');
        if (current === '全部' || cats.includes(current)) sel.value = current;
      }
    } catch (err) {
      console.warn('loadTopics failed', err);
    }
  }

  function drawTopic() {
    const sel = $('topicCategorySelect');
    const cat = sel ? sel.value : '全部';
    const pool =
      cat && cat !== '全部' && state.topicCategories[cat]
        ? state.topicCategories[cat]
        : state.topics;
    if (!pool || !pool.length) {
      showToast('话题池还没加载好，稍等再试');
      return;
    }
    const topic = pool[Math.floor(Math.random() * pool.length)];
    $('topicInput').value = topic;
  }

  function randomCast() {
    if (state.running) {
      showToast('辩论进行中，结束后再随机阵容');
      return;
    }
    const chars = state.characters.slice();
    if (chars.length < 3) {
      showToast('角色太少，先添加几个角色');
      return;
    }
    for (let i = chars.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [chars[i], chars[j]] = [chars[j], chars[i]];
    }
    const maxD = Math.min(4, chars.length - 1);
    const minD = Math.min(2, maxD);
    if (minD < 2) {
      showToast('至少需要 3 个角色才能随机');
      return;
    }
    const count = minD + Math.floor(Math.random() * (maxD - minD + 1));
    const debaters = chars.slice(0, count);
    const rest = chars.slice(count);
    const host = rest.length ? rest[Math.floor(Math.random() * rest.length)] : chars[0];
    state.debaterIds = debaters.map((c) => c.id);
    state.hostId = host.id;
    state.sides = {};
    const proCount = Math.ceil(state.debaterIds.length / 2);
    state.debaterIds.forEach((id, i) => {
      state.sides[id] = i < proCount ? 'pro' : 'con';
    });
    renderRoster();
    renderHostSelect();
    renderRosterHint();
    state.host = state.charById[state.hostId] || null;
    renderLineup(selectionPersonas(), state.host);
    const names = state.debaterIds
      .map((id) => (state.charById[id] || {}).name)
      .filter(Boolean)
      .join('、');
    showToast(
      `随机阵容：${proCount}v${state.debaterIds.length - proCount} · ${names} · 主持 ${state.host ? state.host.name : ''}`
    );
  }

  // ---------------- 发言 / 结算 ----------------
  function resetFeed() {
    $('feed').innerHTML = '';
    state.currentBubble = null;
    state.turns = [];
    renderGraph();
  }

  function argumentStructureHtml(t) {
    const items = [
      ['evidence', '论据', t.evidence],
      ['warrant', '推理', t.warrant],
      ['impact', '影响', t.impact],
    ].filter(([, , text]) => String(text || '').trim());
    if (!items.length) return '';
    return `<details class="arg-structure">
      <summary>🔍 论证拆解</summary>
      <dl class="arg-grid">
        ${items.map(([, label, text]) => `<div class="arg-row">
          <dt>${label}</dt>
          <dd>${esc(text)}</dd>
        </div>`).join('')}
      </dl>
    </details>`;
  }

  function addBubble({ name, side, color, stage, persona }) {
    const feed = $('feed');
    const p = persona || {};
    const el = document.createElement('div');
    el.className = 'bubble streaming';
    el.style.setProperty('--speaker-color', color || '#7c5cff');
    el.innerHTML = `
      <div class="bubble-avatar">${avatarSvg(p.avatar, 66)}</div>
      <div class="bubble-body">
        <div class="bubble-head">
          <span class="name">${esc(name)}</span>
          <span class="bubble-title">${esc(p.title || p.era || '')}</span>
          <span class="side-badge ${esc(side)}">${SIDE_CN[side] || esc(side)}</span>
          <span class="stage-tag">${esc(stage)}</span>
        </div>
        <div class="claim"></div>
        <div class="arg"></div>
        <div class="arg-structure-slot"></div>
        <div class="one-liner"></div>
        <div class="meta-line"></div>
      </div>
    `;
    feed.appendChild(el);
    scrollFeed();
    return {
      el,
      claimEl: el.querySelector('.claim'),
      argEl: el.querySelector('.arg'),
      structEl: el.querySelector('.arg-structure-slot'),
      oneEl: el.querySelector('.one-liner'),
      metaEl: el.querySelector('.meta-line'),
    };
  }

  function addHeckleBubble(text) {
    const feed = $('feed');
    const el = document.createElement('div');
    el.className = 'bubble heckle';
    el.innerHTML = `
      <div class="bubble-avatar heckle-avatar">📣</div>
      <div class="bubble-body">
        <div class="bubble-head">
          <span class="name">观众</span>
          <span class="stage-tag">插话</span>
        </div>
        <div class="arg">${esc(text)}</div>
      </div>
    `;
    feed.appendChild(el);
    scrollFeed();
  }

  function addHostCommentBubble(text, round) {
    const feed = $('feed');
    const host = state.host || {};
    const el = document.createElement('div');
    el.className = 'bubble host-comment';
    el.innerHTML = `
      <div class="bubble-avatar">${avatarSvg(host.avatar, 66)}</div>
      <div class="bubble-body">
        <div class="bubble-head">
          <span class="name">${esc(host.name || '主持人')}</span>
          <span class="bubble-title">${esc(host.title || host.era || '主持人')}</span>
          <span class="side-badge host">主持</span>
          <span class="stage-tag">${round ? `半场点评 · 第${esc(round)}轮` : '半场点评'}</span>
        </div>
        <div class="arg">${esc(text)}</div>
      </div>
    `;
    feed.appendChild(el);
    scrollFeed();
  }

  function addSystemBubble(text) {
    const feed = $('feed');
    const el = document.createElement('div');
    el.className = 'bubble system';
    el.innerHTML = `<div class="bubble-body"><div class="arg">${esc(text)}</div></div>`;
    feed.appendChild(el);
    scrollFeed();
  }

  function renderVerdict(v) {
    const feed = $('feed');
    const names = {};
    Object.values(state.personasById).forEach((p) => { names[p.id] = p.name; });
    const host = state.host || {};
    const best = state.personasById[v.best_debater] || null;
    const rows = (v.scores || []).map((s) => `
      <tr>
        <td>${esc(names[s.debater_id] || s.debater_id)}</td>
        <td>${s.logic ?? 0}</td>
        <td>${s.eloquence ?? 0}</td>
        <td>${s.humor ?? 0}</td>
        <td>${s.presence ?? 0}</td>
        <td class="total">${s.total ?? 0}</td>
      </tr>`).join('');
    const rulingsHtml = (v.clash_rulings || []).map((r) => {
      const ws = ['pro', 'con', 'draw'].includes(r.winner_side) ? r.winner_side : 'draw';
      return `<div class="clash-ruling ${ws}">
        <div class="clash-head">
          <span class="clash-question">${esc(r.question || '焦点交锋')}</span>
          <span class="clash-id">${esc(r.attack_id || '')}</span>
          <span class="clash-badge ${ws}">${esc(WINNER_CN[ws])}</span>
        </div>
        <div class="clash-reason">${esc(r.reason || '')}</div>
      </div>`;
    }).join('');
    const reasonsHtml = (v.scores || []).filter((s) => s.reason).map((s) => {
      const refs = (s.claim_refs || []).filter(Boolean);
      return `<div class="score-reason">
        <span class="score-reason-name">${esc(names[s.debater_id] || s.debater_id)}</span>
        <span class="score-reason-text">${esc(s.reason)}</span>
        ${refs.length ? `<span class="score-reason-refs">依据${refs.map((r) => `<span class="claim-ref">${esc(r)}</span>`).join('')}</span>` : ''}
      </div>`;
    }).join('');
    const el = document.createElement('div');
    el.className = 'verdict-card';
    el.innerHTML = `
      <div class="verdict-host">
        <div class="verdict-avatar">${avatarSvg(host.avatar, 64)}</div>
        <div class="verdict-host-info">
          <div class="verdict-host-name">${esc(host.name || '主持人')} <span class="host-tag">主持</span></div>
          <div class="verdict-host-title">${esc(host.title || host.era || '主持人点评')}</div>
        </div>
      </div>
      <div class="verdict-head">
        <span>🏆 主持人点评</span>
        <span class="verdict-best">${best ? avatarSvg(best.avatar, 34) : ''} 最佳辩手：${esc(names[v.best_debater] || v.best_debater || '—')}</span>
      </div>
      <div class="verdict-audience">📊 观众投票：😤 支持正方 ${state.votes.pro ?? 0} · 🤬 支持反方 ${state.votes.con ?? 0} · 😂 笑死 ${state.votes.laugh ?? 0}</div>
      ${rulingsHtml ? `<div class="clash-rulings"><div class="verdict-subhead">⚖️ 焦点裁决</div>${rulingsHtml}</div>` : ''}
      <table class="score-table">
        <thead>
          <tr><th>辩手</th><th>逻辑40</th><th>口才30</th><th>幽默20</th><th>控场10</th><th>总分</th></tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
      ${reasonsHtml ? `<div class="score-reasons"><div class="verdict-subhead">📝 评分依据</div>${reasonsHtml}</div>` : ''}
      <div class="golden">${(v.golden_lines || []).map((g) => `<span class="golden-line">✨ ${esc(g)}</span>`).join('')}</div>
      ${v.verdict ? `<div class="verdict-text">🎤 ${esc(v.verdict)}</div>` : ''}
      ${v.summary ? `<div class="verdict-summary">${esc(v.summary)}</div>` : ''}
    `;
    feed.appendChild(el);
    scrollFeed();
  }

  // ---------------- 论点关系图（纯 SVG 自绘） ----------------
  function resetGraphHighlight() {
    const svg = $('graphSvg');
    const tip = $('graphTip');
    if (!svg) return;
    svg.querySelectorAll('.g-node').forEach((n) => n.classList.remove('active'));
    svg.querySelectorAll('.g-edge').forEach((e) => {
      e.classList.remove('active');
      e.setAttribute('opacity', '0.7');
    });
    if (tip) tip.textContent = '把鼠标移到节点/箭头上可以查看论点、论据与攻击类型。';
  }

  function focusNode(claimId, byId) {
    const svg = $('graphSvg');
    const tip = $('graphTip');
    const t = byId[claimId];
    if (!svg || !t) return;
    svg.querySelectorAll('.g-node').forEach((n) => {
      n.classList.toggle('active', n.getAttribute('data-claim') === claimId);
    });
    svg.querySelectorAll('.g-edge').forEach((e) => {
      const related =
        e.getAttribute('data-from') === claimId || e.getAttribute('data-to') === claimId;
      e.classList.toggle('active', related);
      e.setAttribute('opacity', related ? '1' : '0.15');
    });
    const stage = STAGE_CN[t.stage] || t.stage || '';
    const one = t.one_liner ? `｜金句：${t.one_liner}` : '';
    const type = t.attack_type ? `｜攻击：${ATTACK_CN[t.attack_type] || t.attack_type}` : '';
    const evidence = t.evidence ? `｜论据：${truncateText(t.evidence, 42)}` : '';
    if (tip) {
      tip.textContent = `[${stage}] ${t.speaker_name}（${SIDE_CN[t.side] || t.side}）｜论点：${t.claim}${type}${evidence}${one}`;
    }
  }

  function highlightPair(from, to) {
    const svg = $('graphSvg');
    if (!svg) return;
    svg.querySelectorAll('.g-node').forEach((n) => {
      const cid = n.getAttribute('data-claim');
      n.classList.toggle('active', cid === from || cid === to);
    });
    svg.querySelectorAll('.g-edge').forEach((e) => {
      const related =
        e.getAttribute('data-from') === from && e.getAttribute('data-to') === to;
      e.classList.toggle('active', related);
      e.setAttribute('opacity', related ? '1' : '0.15');
    });
  }

  function renderGraph() {
    const svg = $('graphSvg');
    const tip = $('graphTip');
    if (!svg) return;
    const turns = state.turns || [];
    const lanes =
      state.personaLanes && state.personaLanes.length
        ? state.personaLanes
        : Object.values(state.personasById);
    if (!turns.length || !lanes.length) {
      svg.innerHTML = '';
      svg.removeAttribute('viewBox');
      svg.removeAttribute('width');
      svg.removeAttribute('height');
      svg.style.width = '';
      svg.style.maxWidth = '';
      svg.style.height = '';
      if (tip) tip.textContent = '展开后，把鼠标移到节点上可以查看论点、论据与攻击类型。';
      return;
    }

    const laneTurns = {};
    lanes.forEach((p) => { laneTurns[p.id] = []; });
    turns.forEach((t) => {
      if (!laneTurns[t.speaker]) laneTurns[t.speaker] = [];
      laneTurns[t.speaker].push(t);
    });

    const maxRows = Math.max(1, ...Object.values(laneTurns).map((arr) => arr.length));
    const colW = 240;
    const padX = 30;
    const padY = 16;
    const rowH = 56;
    const nodeW = 190;
    const nodeH = 34;
    const width = padX * 2 + lanes.length * colW;
    const height = padY * 2 + (maxRows - 1) * rowH + nodeH + 14;

    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.setAttribute('width', width);
    svg.setAttribute('height', height);
    svg.style.width = width + 'px';
    svg.style.maxWidth = '100%';
    svg.style.height = 'auto';

    const pos = {};
    lanes.forEach((p, li) => {
      const cx = padX + li * colW + colW / 2;
      (laneTurns[p.id] || []).forEach((t, ri) => {
        pos[t.claim_id] = { x: cx, y: padY + ri * rowH + nodeH / 2, turn: t };
      });
    });

    let html = `<defs>
      <marker id="gArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
        <path d="M 0 0 L 10 5 L 0 10 z" fill="#1d1a2f"></path>
      </marker>
    </defs>`;

    lanes.forEach((p, li) => {
      const cx = padX + li * colW + colW / 2;
      html += `<text x="${cx}" y="12" text-anchor="middle" fill="#4a4664" font-size="12" font-weight="800">${esc(p.name || p.id)}</text>`;
    });

    turns.forEach((t) => {
      const target = t.rebuttal_to ? pos[t.rebuttal_to] : null;
      const src = pos[t.claim_id];
      if (!target || !src) return;
      const color = t.color || '#7c5cff';
      let sy;
      let ty;
      if (target.y >= src.y) {
        sy = src.y + nodeH / 2;
        ty = target.y - nodeH / 2;
      } else {
        sy = src.y - nodeH / 2;
        ty = target.y + nodeH / 2;
      }
      const sx = src.x;
      const tx = target.x;
      let d;
      if (Math.abs(sx - tx) < 1) {
        const bulge = 46;
        d = `M ${sx} ${sy} C ${sx + bulge} ${sy}, ${tx + bulge} ${ty}, ${tx} ${ty}`;
      } else {
        const midY = (sy + ty) / 2;
        d = `M ${sx} ${sy} C ${sx} ${midY}, ${tx} ${midY}, ${tx} ${ty}`;
      }
      html += `<path class="g-edge" data-from="${esc(t.claim_id)}" data-to="${esc(t.rebuttal_to)}" d="${d}" fill="none" stroke="${esc(color)}" stroke-width="2.4" opacity="0.7" marker-end="url(#gArrow)"></path>`;
    });

    turns.forEach((t) => {
      const p = pos[t.claim_id];
      if (!p) return;
      const color = t.color || '#7c5cff';
      const label = `${t.claim_id} · ${truncateText(t.claim, 9)}`;
      html += `<g class="g-node" data-claim="${esc(t.claim_id)}">
        <rect x="${p.x - nodeW / 2}" y="${p.y - nodeH / 2}" rx="10" width="${nodeW}" height="${nodeH}" fill="#ffffff" stroke="${esc(color)}" stroke-width="2.4"></rect>
        <circle cx="${p.x - nodeW / 2 + 14}" cy="${p.y}" r="4.5" fill="${esc(color)}"></circle>
        <text x="${p.x - nodeW / 2 + 26}" y="${p.y + 4}" fill="#1d1a2f" font-size="11" font-weight="700">${esc(label)}</text>
      </g>`;
    });
    svg.innerHTML = html;

    const byId = {};
    turns.forEach((t) => { byId[t.claim_id] = t; });
    svg.querySelectorAll('.g-node').forEach((node) => {
      const cid = node.getAttribute('data-claim');
      node.addEventListener('mouseenter', () => focusNode(cid, byId));
      node.addEventListener('click', () => focusNode(cid, byId));
    });
    svg.querySelectorAll('.g-edge').forEach((edge) => {
      edge.addEventListener('mouseenter', () => {
        highlightPair(edge.getAttribute('data-from'), edge.getAttribute('data-to'));
      });
    });
    svg.onmouseleave = resetGraphHighlight;
    if (tip) tip.textContent = '把鼠标移到节点/箭头上可以查看论点、论据与攻击类型。';
  }

  // ---------------- SSE 事件处理 ----------------
  function handleEvent(ev) {
    switch (ev.type) {
      case 'meta': {
        state.mock = !!ev.mock;
        const hostObj =
          ev.host && typeof ev.host === 'object' ? ev.host : state.host;
        if (hostObj && typeof hostObj === 'object') state.host = hostObj;
        if (ev.personas) renderLineup(ev.personas, hostObj);
        renderGraph();
        break;
      }

      case 'stage':
        $('stageLabel').textContent = ev.label || STAGE_CN[ev.stage] || ev.stage;
        break;

      case 'turn_start': {
        const p = state.personasById[ev.speaker] || {};
        state.currentBubble = addBubble({
          name: ev.name || p.name || '辩手',
          side: ev.side || p.side || 'pro',
          color: ev.color || p.color || '#7c5cff',
          stage: STAGE_CN[ev.stage] || ev.stage,
          persona: p,
        });
        highlightSpeaker(ev.speaker);
        break;
      }

      case 'turn_token':
        if (state.currentBubble) {
          state.currentBubble.argEl.textContent += ev.text || '';
          scrollFeed();
        }
        break;

      case 'turn_reset':
        if (state.currentBubble) {
          state.currentBubble.argEl.textContent = '';
          state.currentBubble.claimEl.textContent = '';
          state.currentBubble.structEl.innerHTML = '';
          state.currentBubble.oneEl.textContent = '';
          state.currentBubble.metaEl.textContent = '质量检测触发，重新生成中…';
        }
        break;

      case 'turn_done': {
        const t = ev.turn || {};
        const b = state.currentBubble;
        if (b) {
          b.el.classList.remove('streaming');
          b.claimEl.textContent = t.claim || '';
          b.argEl.textContent = t.argument || '';
          b.structEl.innerHTML = argumentStructureHtml(t);
          b.oneEl.textContent = t.one_liner ? `“${t.one_liner}”` : '';
          const parts = [];
          if (t.attack_type) {
            parts.push(`攻击：${ATTACK_CN[t.attack_type] || t.attack_type}`);
          }
          if (t.rebuttal_to) parts.push(`回应 ${t.rebuttal_to}`);
          parts.push(`置信度 ${Math.round((t.confidence ?? 0) * 100)}%`);
          b.metaEl.textContent = parts.join(' · ');
          state.currentBubble = null;
        }
        state.turns.push(t);
        renderGraph();
        scrollFeed();
        break;
      }

      case 'vote_update':
        updateVotes(ev.votes);
        break;

      case 'heckle_new':
        addHeckleBubble(ev.text);
        break;

      case 'host_comment':
        addHostCommentBubble(ev.text || '', ev.round || null);
        if (state.host && state.host.id) highlightSpeaker(state.host.id);
        break;

      case 'verdict': {
        renderVerdict(ev.verdict || {});
        highlightSpeaker((ev.verdict || {}).best_debater || null);
        break;
      }

      case 'error':
        showToast('出错了：' + (ev.message || '未知错误'), 5000);
        addSystemBubble('⚠️ ' + (ev.message || '未知错误'));
        if (state.currentBubble) {
          state.currentBubble.el.classList.remove('streaming');
          state.currentBubble = null;
        }
        break;

      case 'done':
        state.done = true;
        if (state.replaying) {
          $('stageLabel').textContent = '回放结束';
          setStatus('回放结束', 'done');
        } else {
          $('stageLabel').textContent = '本局结束';
          setStatus('已结束', 'done');
        }
        loadHistory();
        break;

      default:
        break;
    }
  }

  async function streamDebate(sid, replay = false) {
    state.abort = new AbortController();
    try {
      const url = replay
        ? `/api/session/${sid}/stream?replay=1`
        : `/api/session/${sid}/stream`;
      const resp = await fetch(url, {
        headers: { Accept: 'text/event-stream' },
        signal: state.abort.signal,
      });
      if (!resp.ok || !resp.body) {
        throw new Error('SSE 连接失败：' + resp.status);
      }
      const reader = resp.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let sep;
        while ((sep = buffer.indexOf('\n\n')) !== -1) {
          const chunk = buffer.slice(0, sep);
          buffer = buffer.slice(sep + 2);
          const dataLine = chunk.split('\n').find((line) => line.startsWith('data:'));
          if (!dataLine) continue;
          const payload = dataLine.slice(5).trim();
          if (!payload) continue;
          let ev;
          try {
            ev = JSON.parse(payload);
          } catch (err) {
            continue;
          }
          handleEvent(ev);
          if (state.done) {
            try { await reader.cancel(); } catch (err) { /* ignore */ }
            return;
          }
        }
      }
    } catch (err) {
      if (err && err.name !== 'AbortError') {
        showToast('连接中断：' + err.message, 5000);
      }
    } finally {
      state.running = false;
      $('startBtn').disabled = false;
      if (!state.done) {
        setStatus('已中断', 'error');
      }
    }
  }

  async function startDebate() {
    if (state.running) return;
    const invalid = validateSelection();
    if (invalid) {
      showToast(invalid);
      return;
    }
    const topic = $('topicInput').value.trim();
    const rounds = parseInt($('roundsSelect').value, 10) || 2;
    const payload = {
      topic,
      rounds,
      debater_ids: state.debaterIds.slice(),
      sides: state.debaterIds.map((id) => state.sides[id] || 'pro'),
      host_id: state.hostId,
      semantic_check: $('semanticToggle').checked,
    };
    $('startBtn').disabled = true;
    setStatus('创建中…', 'live');
    try {
      const resp = await fetch('/api/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      const data = await resp.json().catch(() => ({}));
      if (!resp.ok) {
        showToast('创建失败：' + (data.detail || resp.status), 5000);
        setStatus('失败', 'error');
        return;
      }
      state.sessionId = data.session_id;
      state.done = false;
      state.replaying = false;
      state.running = true;
      state.personasById = {};
      state.turns = [];
      resetFeed();
      renderLineup(data.personas || [], data.host || null);
      if (data.topic) $('topicInput').value = data.topic;
      $('modeBadge').classList.toggle('hidden', !data.mock);
      $('modeBadge').textContent = data.mock ? '离线演示模式' : 'DeepSeek 实时';
      $('newBtn').classList.remove('hidden');
      updateVotes({ pro: 0, con: 0, laugh: 0 });
      setStatus('辩论中…', 'live');
      await streamDebate(state.sessionId);
    } catch (err) {
      showToast('网络错误：' + err.message, 5000);
      setStatus('失败', 'error');
    } finally {
      state.running = false;
      $('startBtn').disabled = false;
    }
  }

  async function castVote(choice) {
    if (!state.sessionId) {
      showToast('先开始一局辩论再投票');
      return;
    }
    if (state.replaying) {
      showToast('回放模式不能投票');
      return;
    }
    try {
      const resp = await fetch(`/api/session/${state.sessionId}/vote`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ choice }),
      });
      if (!resp.ok) {
        showToast('投票失败');
        return;
      }
      const data = await resp.json();
      if (data.votes) updateVotes(data.votes);
    } catch (err) {
      showToast('投票失败：' + err.message);
    }
  }

  async function sendHeckle() {
    const input = $('heckleInput');
    const text = input.value.trim();
    if (!text) return;
    if (!state.sessionId) {
      showToast('先开始一局辩论再插话');
      return;
    }
    if (state.replaying) {
      showToast('回放模式不能插话');
      return;
    }
    try {
      const resp = await fetch(`/api/session/${state.sessionId}/heckle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      });
      if (!resp.ok) {
        const data = await resp.json().catch(() => ({}));
        showToast('插话失败：' + (data.detail || resp.status));
        return;
      }
      input.value = '';
    } catch (err) {
      showToast('插话失败：' + err.message);
    }
  }

  // ---------------- 历史回放 ----------------
  async function loadHistory() {
    const box = $('historyList');
    if (!box) return;
    try {
      const resp = await fetch('/api/sessions?limit=8');
      const data = await resp.json();
      const sessions = data.sessions || [];
      if (!sessions.length) {
        box.innerHTML = '<div class="placeholder">暂无记录</div>';
        return;
      }
      box.innerHTML = sessions.map((s) => {
        const time = s.created_at
          ? new Date(s.created_at * 1000).toLocaleString()
          : '';
        const best = s.best_debater ? ` · 最佳：${esc(s.best_debater)}` : '';
        const done = s.done ? '' : ' · 进行中';
        return `<button class="history-item" data-sid="${esc(s.session_id)}">
          <span class="h-topic">${esc(s.topic)}</span>
          <span class="h-meta">${esc(time)}${done}${best}</span>
        </button>`;
      }).join('');
      box.querySelectorAll('.history-item').forEach((btn) => {
        btn.addEventListener('click', () => replaySession(btn.dataset.sid));
      });
    } catch (err) {
      box.innerHTML = '<div class="placeholder">历史加载失败</div>';
    }
  }

  async function replaySession(sid) {
    if (state.running) {
      showToast('正在辩论或回放中，稍等再切换');
      return;
    }
    try {
      const resp = await fetch(`/api/session/${sid}/state`);
      if (!resp.ok) {
        showToast('该历史场次不存在');
        return;
      }
      const snap = await resp.json();
      state.sessionId = sid;
      state.done = false;
      state.replaying = true;
      state.running = true;
      state.personasById = {};
      state.turns = [];
      $('startBtn').disabled = true;
      resetFeed();
      const hostObj =
        snap.host && typeof snap.host === 'object' ? snap.host : null;
      renderLineup(snap.personas || [], hostObj);
      if (snap.topic) $('topicInput').value = snap.topic;
      updateVotes(snap.votes || { pro: 0, con: 0, laugh: 0 });
      $('modeBadge').classList.remove('hidden');
      $('modeBadge').textContent = '历史回放';
      $('newBtn').classList.remove('hidden');
      setStatus('回放中…', 'live');
      $('stageLabel').textContent = '历史回放';
      await streamDebate(sid, true);
    } catch (err) {
      showToast('回放失败：' + err.message);
    } finally {
      state.running = false;
      $('startBtn').disabled = false;
    }
  }

  function download(filename, content) {
    const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }

  async function exportRecord(format) {
    if (!state.sessionId) {
      showToast('先开始一局辩论再导出');
      return;
    }
    try {
      const resp = await fetch(`/api/session/${state.sessionId}/export?format=${format}`);
      const data = await resp.json();
      if (format === 'json') {
        download(`辞锋Witblade_${state.sessionId}.json`, JSON.stringify(data, null, 2));
      } else {
        download(data.filename || `辞锋Witblade_${state.sessionId}.md`, data.content || '');
      }
      showToast('已导出');
    } catch (err) {
      showToast('导出失败：' + err.message);
    }
  }

  function init() {
    loadTopics();
    loadCharacters();
    loadHistory();
    $('drawBtn').addEventListener('click', drawTopic);
    $('startBtn').addEventListener('click', startDebate);
    $('heckleBtn').addEventListener('click', sendHeckle);
    $('hostSelect').addEventListener('change', onHostChange);
    $('heckleInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') sendHeckle();
    });
    $('topicInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') startDebate();
    });
    document.querySelectorAll('.vote-btn').forEach((btn) => {
      btn.addEventListener('click', () => castVote(btn.dataset.vote));
    });
    $('exportMd').addEventListener('click', () => exportRecord('md'));
    $('exportJson').addEventListener('click', () => exportRecord('json'));
    $('addCharBtn').addEventListener('click', openCharModal);
    $('randomCastBtn').addEventListener('click', randomCast);
    $('charCloseBtn').addEventListener('click', closeCharModal);
    $('charGenBtn').addEventListener('click', generateCharDraft);
    $('charBackBtn').addEventListener('click', () => {
      $('charStep2').classList.add('hidden');
      $('charStep1').classList.remove('hidden');
    });
    $('charRegenBtn').addEventListener('click', generateCharDraft);
    $('charSaveBtn').addEventListener('click', saveCharDraft);
    ['dHair', 'dAccessory', 'dExpression', 'dBeard', 'dMustache', 'dGlasses', 'dOutfit'].forEach((id) => {
      $(id).addEventListener('change', previewDraftAvatar);
    });
    $('charNameInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') generateCharDraft();
    });
    $('charModal').addEventListener('click', (e) => {
      if (e.target === $('charModal')) closeCharModal();
    });
    $('newBtn').addEventListener('click', () => {
      if (state.running) return;
      state.sessionId = null;
      state.done = false;
      state.replaying = false;
      state.currentBubble = null;
      resetFeed();
      state.host = state.charById[state.hostId] || null;
      renderLineup(selectionPersonas(), state.host);
      $('stageLabel').textContent = '等待开场…';
      setStatus('待机', '');
      updateVotes({ pro: 0, con: 0, laugh: 0 });
      $('newBtn').classList.add('hidden');
      $('modeBadge').classList.add('hidden');
    });
  }

  window.addEventListener('DOMContentLoaded', init);
})();
