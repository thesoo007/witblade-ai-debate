import { spawn } from 'node:child_process';
import fs from 'node:fs';

const URL = process.argv[2] || 'http://127.0.0.1:8125/';
const OUT = process.argv[3] || 'exports/ui_debate.png';
const WAIT = parseInt(process.argv[4] || '15000', 10);
const OPEN_GRAPH = process.argv[5] === 'open';
const EDGE =
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const PORT = 9333;

const userDataDir = 'D:\\1项目\\无人系统课程设计\\_tmp\\edge_cdp';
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

const wsUrl = await getWsUrl();
const ws = new WebSocket(wsUrl);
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
await send('Page.navigate', { url: URL });
await sleep(2000);

const evalRes = await send('Runtime.evaluate', {
  expression: `(() => {
    const input = document.getElementById('topicInput');
    if (input && !input.value) input.value = '猫和狗到底谁才是人类最好的朋友？';
    const btn = document.getElementById('startBtn');
    if (btn && !btn.disabled) btn.click();
    return { hasInput: !!input, hasBtn: !!btn };
  })()`,
  returnByValue: true,
});
console.log('start clicked:', JSON.stringify(evalRes.result?.value));

await sleep(WAIT);
if (OPEN_GRAPH) {
  await send('Runtime.evaluate', {
    expression: `(() => { const d = document.getElementById('graphPanel'); if (d) d.open = true; return !!d; })()`,
    returnByValue: true,
  });
  await sleep(600);
}
const stateRes = await send('Runtime.evaluate', {
  expression: `(() => ({
    bubbles: document.querySelectorAll('.bubble').length,
    verdict: !!document.querySelector('.verdict-card'),
    graphNodes: document.querySelectorAll('.g-node').length,
    graphEdges: document.querySelectorAll('.g-edge').length,
    historyItems: document.querySelectorAll('.history-item').length,
    hostComments: document.querySelectorAll('.bubble.host-comment').length,
    audienceVotesShown: !!document.querySelector('.verdict-audience'),
    argStructures: document.querySelectorAll('.arg-structure').length,
    attackTags: Array.from(document.querySelectorAll('.meta-line')).filter((el) => el.textContent.includes('攻击：')).length,
    scoreReasons: document.querySelectorAll('.score-reason').length,
    clashRulings: document.querySelectorAll('.clash-ruling').length,
    topicCategories: document.querySelectorAll('#topicCategorySelect option').length,
    stage: document.getElementById('stageLabel')?.textContent,
    status: document.getElementById('statusText')?.textContent,
    feedText: document.getElementById('feed')?.innerText?.slice(0, 200)
  }))()`,
  returnByValue: true,
});
console.log('page state:', JSON.stringify(stateRes.result?.value));

const shot = await send('Page.captureScreenshot', { format: 'png' });
fs.writeFileSync(OUT, Buffer.from(shot.data, 'base64'));
console.log('screenshot written:', OUT, 'jsErrors=', jsErrors);

ws.close();
edge.kill();
