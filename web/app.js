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
      box.innerHTML = '<div class="placeholder">开局后揭晓</div>';
      return;
    }
    state.personasById = {};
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
  }

  function resetFeed() {
    $('feed').innerHTML = '';
    state.currentBubble = null;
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
        $('stageLabel').textContent = '本局结束';
        setStatus('已结束', 'done');
        break;

      default:
        break;
    }
  }

  async function streamDebate(sid) {
    state.abort = new AbortController();
    try {
      const resp = await fetch(`/api/session/${sid}/stream`, {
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
    try {
      const resp = await fetch(`/api/session/${state.sessionId}/heckle`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      });
      if (!resp.ok) {
        showToast('插话失败');
        return;
      }
      input.value = '';
    } catch (err) {
      showToast('插话失败：' + err.message);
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
