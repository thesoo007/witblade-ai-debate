import { spawn } from 'node:child_process';
import fs from 'node:fs';

const BASE = process.argv[2] || 'http://127.0.0.1:8125/';
const OUT_MODAL = process.argv[3] || 'docs/assets/ui_char_modal.png';
const OUT_SAVED = process.argv[4] || 'docs/assets/ui_char_saved.png';
const EDGE =
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const PORT = 9334;
const userDataDir = 'D:\\1项目\\无人系统课程设计\\_tmp\\edge_char';
fs.mkdirSync(userDataDir, { recursive: true });

const edge = spawn(
  EDGE,
  [
    '--headless=new',
    '--disable-gpu',
    '--hide-scrollbars',
    '--no-first-run',
    `--remote-debugging-port=${PORT}`,
    `--user-data-dir=${userDataDir}`,
    '--window-size=1440,1100',
    'about:blank',
  ],
  { stdio: 'ignore' },
);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function getWsUrl() {
  for (let i = 0; i < 80; i++) {
    try {
      const res = await fetch(`http://127.0.0.1:${PORT}/json`);
      const list = await res.json();
      const page = list.find((t) => t.type === 'page');
      if (page && page.webSocketDebuggerUrl) return page.webSocketDebuggerUrl;
    } catch (e) {
      /* retry */
    }
    await sleep(250);
  }
  throw new Error('no CDP target');
}

const ws = new WebSocket(await getWsUrl());
await new Promise((res, rej) => {
  ws.onopen = res;
  ws.onerror = rej;
});

let nextId = 1;
const pending = new Map();
let jsErrors = 0;
ws.onmessage = (ev) => {
  const msg = JSON.parse(ev.data);
  if (msg.method === 'Runtime.exceptionThrown') {
    jsErrors++;
    const d = msg.params.exceptionDetails;
    console.log('JS_EXCEPTION:', d?.exception?.description || d?.text);
  }
  if (msg.id && pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.error) reject(new Error(JSON.stringify(msg.error)));
    else resolve(msg.result);
  }
};
function send(method, params = {}) {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

await send('Page.enable');
await send('Runtime.enable');
await send('Page.navigate', { url: BASE });
await sleep(2200);

const evalVal = async (expression) => {
  const res = await send('Runtime.evaluate', {
    expression,
    returnByValue: true,
  });
  return res.result?.value;
};

// 随机抽签 + 话题分类 可用性
const randomState = await evalVal(`(() => {
  document.getElementById('randomCastBtn').click();
  return {
    selected: document.querySelectorAll('.roster-item.selected').length,
    host: document.getElementById('hostSelect').value,
    hint: document.getElementById('rosterHint').textContent,
    categoryOptions: document.querySelectorAll('#topicCategorySelect option').length,
  };
})()`);
console.log('random cast:', JSON.stringify(randomState));

// 打开弹窗，输入角色名并生成
await evalVal(`(() => {
  document.getElementById('addCharBtn').click();
  document.getElementById('charNameInput').value = '李白';
  document.getElementById('charNotesInput').value = '突出浪漫与酒量';
  document.getElementById('charReferenceInput').value = '李白，唐代诗人，号青莲居士。';
  document.getElementById('charGenBtn').click();
  return true;
})()`);
await sleep(1200);

const draftState = await evalVal(`(() => ({
  modalOpen: !document.getElementById('charModal').classList.contains('hidden'),
  step2: !document.getElementById('charStep2').classList.contains('hidden'),
  genError: document.getElementById('charGenError').textContent,
  draftName: document.getElementById('dName').value,
  draftTitle: document.getElementById('dTitle').value,
  sourceNote: document.getElementById('dSourceNote').value,
  previewSvg: !!document.querySelector('#charAvatarPreview svg')
}))()`);
console.log('draft state:', JSON.stringify(draftState));

const shot1 = await send('Page.captureScreenshot', { format: 'png' });
fs.writeFileSync(OUT_MODAL, Buffer.from(shot1.data, 'base64'));
console.log('modal screenshot:', OUT_MODAL);

// 勾选确认并保存
await evalVal(`(() => {
  document.getElementById('charConfirm').checked = true;
  document.getElementById('charSaveBtn').click();
  return true;
})()`);
await sleep(1400);

const savedState = await evalVal(`(() => ({
  modalHidden: document.getElementById('charModal').classList.contains('hidden'),
  rosterHasLiBai: Array.from(document.querySelectorAll('.roster-item')).some((el) => el.textContent.includes('李白')),
  charCount: document.querySelectorAll('.roster-item').length,
  rosterHint: document.getElementById('rosterHint').textContent
}))()`);
console.log('saved state:', JSON.stringify(savedState));

const shot2 = await send('Page.captureScreenshot', { format: 'png' });
fs.writeFileSync(OUT_SAVED, Buffer.from(shot2.data, 'base64'));
console.log('saved screenshot:', OUT_SAVED, 'jsErrors=', jsErrors);

// 清理测试角色，保持数据库干净
try {
  const list = await (await fetch(BASE + 'api/characters')).json();
  const target = (list.characters || []).find(
    (c) => c.name === '李白' && c.source === 'custom',
  );
  if (target) {
    await fetch(BASE + 'api/characters/' + target.id, { method: 'DELETE' });
    console.log('cleanup: deleted', target.id);
  } else {
    console.log('cleanup: no custom 李白 found');
  }
} catch (e) {
  console.log('cleanup failed:', e.message);
}

ws.close();
edge.kill();
