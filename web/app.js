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

  const state = {
    topics: [],
    sessionId: null,
    personasById: {},
    mock: false,
    running: false,
    done: false,
    abort: null,
    currentBubble: null,
    personaLanes: [],
    turns: [],
    replaying: false,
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
  function showToast(msg, ms = 2400) {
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

  async function loadTopics() {
    try {
      const resp = await fetch('/api/topics');
      const data = await resp.json();
      state.topics = data.topics || [];
    } catch (err) {
      console.warn('loadTopics failed', err);
    }
  }

  function drawTopic() {
    if (!state.topics.length) {
      showToast('话题池还没加载好，稍等再试');
      return;
    }
    const topic = state.topics[Math.floor(Math.random() * state.topics.length)];
    $('topicInput').value = topic;
  }

  function renderPersonas(personas) {
    const box = $('personas');
    if (!personas || !personas.length) {
      state.personaLanes = [];
      box.innerHTML = '<div class="placeholder">开局后揭晓</div>';
      renderGraph();
      return;
    }
    state.personasById = {};
    state.personaLanes = personas.slice();
    box.innerHTML = personas.map((p) => {
      state.personasById[p.id] = p;
      const initial = (p.name || '?').slice(0, 2);
      return `<div class="persona" style="--c:${esc(p.color || '#7c5cff')}">
        <div class="persona-avatar" style="background:${esc(p.color || '#7c5cff')}">${esc(initial)}</div>
        <div class="persona-info">
          <div class="persona-name">${esc(p.name)}<span class="persona-style">${esc(p.style || '')}</span></div>
          <span class="persona-side ${esc(p.side)}">${SIDE_CN[p.side] || esc(p.side)}</span>
        </div>
      </div>`;
    }).join('');
    renderGraph();
  }

  function resetFeed() {
    $('feed').innerHTML = '';
    state.currentBubble = null;
    state.turns = [];
    renderGraph();
  }

  // ---------------- 论点关系图（纯 SVG 自绘） ----------------
  function truncateText(text, n) {
    const s = String(text || '');
    return s.length > n ? s.slice(0, n) + '…' : s;
  }

  function resetGraphHighlight() {
    const svg = $('graphSvg');
    const tip = $('graphTip');
    if (!svg) return;
    svg.querySelectorAll('.g-node').forEach((n) => n.classList.remove('active'));
    svg.querySelectorAll('.g-edge').forEach((e) => {
      e.classList.remove('active');
      e.setAttribute('opacity', '0.55');
    });
    if (tip) tip.textContent = '把鼠标移到节点/箭头上可以查看论点与金句。';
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
      e.setAttribute('opacity', related ? '1' : '0.18');
    });
    const stage = STAGE_CN[t.stage] || t.stage || '';
    const one = t.one_liner ? `｜金句：${t.one_liner}` : '';
    if (tip) {
      tip.textContent = `[${stage}] ${t.speaker_name}（${SIDE_CN[t.side] || t.side}）｜论点：${t.claim}${one}`;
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
      e.setAttribute('opacity', related ? '1' : '0.18');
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
      if (tip) tip.textContent = '展开后，把鼠标移到节点上可以查看论点与金句。';
      return;
    }

    const laneTurns = {};
    lanes.forEach((p) => { laneTurns[p.id] = []; });
    turns.forEach((t) => {
      if (!laneTurns[t.speaker]) laneTurns[t.speaker] = [];
      laneTurns[t.speaker].push(t);
    });

    const maxRows = Math.max(1, ...Object.values(laneTurns).map((a) => a.length));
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
        <path d="M 0 0 L 10 5 L 0 10 z" fill="#b7aaff"></path>
      </marker>
    </defs>`;

    lanes.forEach((p, li) => {
      const cx = padX + li * colW + colW / 2;
      html += `<text x="${cx}" y="12" text-anchor="middle" fill="#a9a9c4" font-size="12" font-weight="700">${esc(p.name || p.id)}</text>`;
    });

    turns.forEach((t) => {
      const target = t.rebuttal_to ? pos[t.rebuttal_to] : null;
      const src = pos[t.claim_id];
      if (!target || !src) return;
      const color = t.color || '#9a8cff';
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
      html += `<path class="g-edge" data-from="${esc(t.claim_id)}" data-to="${esc(t.rebuttal_to)}" d="${d}" fill="none" stroke="${esc(color)}" stroke-width="2" opacity="0.55" marker-end="url(#gArrow)"></path>`;
    });

    turns.forEach((t) => {
      const p = pos[t.claim_id];
      if (!p) return;
      const color = t.color || '#9a8cff';
      const label = `${t.claim_id} · ${truncateText(t.claim, 9)}`;
      html += `<g class="g-node" data-claim="${esc(t.claim_id)}">
        <rect x="${p.x - nodeW / 2}" y="${p.y - nodeH / 2}" rx="10" width="${nodeW}" height="${nodeH}" fill="#161428" stroke="${esc(color)}" stroke-width="1.5"></rect>
        <circle cx="${p.x - nodeW / 2 + 14}" cy="${p.y}" r="4" fill="${esc(color)}"></circle>
        <text x="${p.x - nodeW / 2 + 26}" y="${p.y + 4}" fill="#e6e6f5" font-size="11">${esc(label)}</text>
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
    if (tip) tip.textContent = '把鼠标移到节点/箭头上可以查看论点与金句。';
  }

  function addBubble({ name, side, color, stage }) {
    const feed = $('feed');
    const el = document.createElement('div');
    el.className = 'bubble streaming';
    el.style.setProperty('--speaker-color', color || '#7c5cff');
    el.innerHTML = `
      <div class="bubble-head">
        <span class="avatar">🎤</span>
        <span class="name">${esc(name)}</span>
        <span class="side-badge ${esc(side)}">${SIDE_CN[side] || esc(side)}</span>
        <span class="stage-tag">${esc(stage)}</span>
      </div>
      <div class="claim"></div>
      <div class="arg"></div>
      <div class="one-liner"></div>
      <div class="meta-line"></div>
    `;
    feed.appendChild(el);
    scrollFeed();
    return {
      el,
      claimEl: el.querySelector('.claim'),
      argEl: el.querySelector('.arg'),
      oneEl: el.querySelector('.one-liner'),
      metaEl: el.querySelector('.meta-line'),
    };
  }

  function addHeckleBubble(text) {
    const feed = $('feed');
    const el = document.createElement('div');
    el.className = 'bubble heckle';
    el.innerHTML = `
      <div class="bubble-head">
        <span class="avatar">📣</span>
        <span class="name">观众</span>
        <span class="stage-tag">插话</span>
      </div>
      <div class="arg">${esc(text)}</div>
    `;
    feed.appendChild(el);
    scrollFeed();
  }

  function addSystemBubble(text) {
    const feed = $('feed');
    const el = document.createElement('div');
    el.className = 'bubble system';
    el.textContent = text;
    feed.appendChild(el);
    scrollFeed();
  }

  function renderVerdict(v) {
    const feed = $('feed');
    const names = {};
    Object.values(state.personasById).forEach((p) => { names[p.id] = p.name; });
    const rows = (v.scores || []).map((s) => `
      <tr>
        <td>${esc(names[s.debater_id] || s.debater_id)}</td>
        <td>${s.logic ?? 0}</td>
        <td>${s.eloquence ?? 0}</td>
        <td>${s.humor ?? 0}</td>
        <td>${s.presence ?? 0}</td>
        <td class="total">${s.total ?? 0}</td>
      </tr>`).join('');
    const el = document.createElement('div');
    el.className = 'verdict-card';
    el.innerHTML = `
      <div class="verdict-head">
        <span>🏆 主持人点评</span>
        <span class="verdict-best">最佳辩手：${esc(names[v.best_debater] || v.best_debater || '—')}</span>
      </div>
      <table class="score-table">
        <thead>
          <tr><th>辩手</th><th>逻辑40</th><th>口才30</th><th>幽默20</th><th>控场10</th><th>总分</th></tr>
        </thead>
        <tbody>${rows}</tbody>
      </table>
      <div class="golden">${(v.golden_lines || []).map((g) => `<span class="golden-line">✨ ${esc(g)}</span>`).join('')}</div>
      ${v.verdict ? `<div class="verdict-text">🎤 ${esc(v.verdict)}</div>` : ''}
      ${v.summary ? `<div class="verdict-summary">${esc(v.summary)}</div>` : ''}
    `;
    feed.appendChild(el);
    scrollFeed();
  }

  function handleEvent(ev) {
    switch (ev.type) {
      case 'meta':
        state.mock = !!ev.mock;
        if (ev.personas) renderPersonas(ev.personas);
        break;

      case 'stage':
        $('stageLabel').textContent = ev.label || STAGE_CN[ev.stage] || ev.stage;
        break;

      case 'turn_start':
        state.currentBubble = addBubble({
          name: ev.name,
          side: ev.side,
          color: ev.color,
          stage: STAGE_CN[ev.stage] || ev.stage,
        });
        break;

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
          if (t.one_liner) {
            b.oneEl.textContent = `“${t.one_liner}”`;
          } else {
            b.oneEl.textContent = '';
          }
          const parts = [];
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

      case 'verdict':
        renderVerdict(ev.verdict || {});
        break;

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
    const topic = $('topicInput').value.trim();
    const rounds = parseInt($('roundsSelect').value, 10) || 2;
    $('startBtn').disabled = true;
    setStatus('创建中…', 'live');
    try {
      const resp = await fetch('/api/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ topic, rounds }),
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
      resetFeed();
      renderPersonas(data.personas || []);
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
      renderPersonas(snap.personas || []);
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
    loadHistory();
    $('drawBtn').addEventListener('click', drawTopic);
    $('startBtn').addEventListener('click', startDebate);
    $('heckleBtn').addEventListener('click', sendHeckle);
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
    $('newBtn').addEventListener('click', () => {
      if (state.running) return;
      state.sessionId = null;
      state.done = false;
      state.replaying = false;
      state.currentBubble = null;
      resetFeed();
      renderPersonas([]);
      $('stageLabel').textContent = '等待开场…';
      setStatus('待机', '');
      updateVotes({ pro: 0, con: 0, laugh: 0 });
      $('newBtn').classList.add('hidden');
    });
  }

  window.addEventListener('DOMContentLoaded', init);
})();
