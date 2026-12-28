// 深度论证 UI 验收：无头 Edge + CDP，针对 mock 服务运行。
// 用法：node scripts/ui_argument_test.mjs <base> <argumentOutPng> <verdictOutPng>
import { spawn } from 'node:child_process';
import fs from 'node:fs';

const BASE = process.argv[2] || 'http://127.0.0.1:8125/';
const OUT_ARG = process.argv[3] || 'docs/assets/ui_argument.png';
const OUT_VERDICT = process.argv[4] || 'docs/assets/ui_verdict.png';
const EDGE =
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const PORT = 9337;
const userDataDir = 'D:\\1项目\\无人系统课程设计\\_tmp\\edge_depth';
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
let failures = 0;
function check(cond, message) {
  if (cond) console.log('  ok  ', message);
  else {
    failures++;
    console.error('  FAIL', message);
  }
}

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
const evalVal = async (expression) => {
  const res = await send('Runtime.evaluate', {
    expression,
    returnByValue: true,
  });
  return res.result?.value;
};

await send('Page.enable');
await send('Runtime.enable');
await send('Page.navigate', { url: BASE });
await sleep(2200);

try {
  await evalVal(`(() => {
    const input = document.getElementById('topicInput');
    if (input && !input.value) input.value = '猫和狗到底谁才是人类最好的朋友？';
    document.getElementById('startBtn').click();
    return true;
  })()`);
  let ready = false;
  for (let i = 0; i < 80; i++) {
    ready = await evalVal(
      `!!document.querySelector('.verdict-card') && document.querySelectorAll('.clash-ruling').length > 0`,
    );
    if (ready) break;
    await sleep(300);
  }
  check(ready, 'mock 辩论完成并渲染结算卡');

  console.log('1) 论证拆解展示');
  const before = await evalVal(`(() => ({
    bubbles: document.querySelectorAll('.bubble').length,
    argStructures: document.querySelectorAll('.arg-structure').length,
    attackTags: Array.from(document.querySelectorAll('.meta-line')).filter((el) => el.textContent.includes('攻击：')).length,
    scoreReasons: document.querySelectorAll('.score-reason').length,
    clashRulings: document.querySelectorAll('.clash-ruling').length,
  }))()`);
  console.log('  counts:', JSON.stringify(before));
  check(before.argStructures === 16, '16 个辩手气泡都有论证拆解');
  check(before.attackTags === 8, '8 条自由辩论发言显示攻击类型');
  check(before.scoreReasons === 4, '4 位辩手都有评分依据');
  check(before.clashRulings >= 1, '结算卡展示焦点裁决');
  const argText = await evalVal(`(() => {
    const bubble = Array.from(document.querySelectorAll('.bubble')).find(
      (el) => (el.querySelector('.meta-line')?.textContent || '').includes('攻击：')
    );
    if (!bubble) return '';
    const details = bubble.querySelector('.arg-structure');
    if (!details) return '';
    details.open = true;
    const feed = document.getElementById('feed');
    if (feed) feed.style.scrollBehavior = 'auto';
    bubble.scrollIntoView({ block: 'start', behavior: 'instant' });
    return details.innerText;
  })()`);
  check(
    argText.includes('论据') && argText.includes('推理') && argText.includes('影响'),
    '展开后的论证拆解包含论据 / 推理 / 影响',
  );
  await sleep(400);
  const shot1 = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(OUT_ARG, Buffer.from(shot1.data, 'base64'));
  console.log('  screenshot:', OUT_ARG);

  console.log('2) 焦点裁决与评分依据展示');
  const verdictSummary = await evalVal(`(() => {
    const card = document.querySelector('.verdict-card');
    if (!card) return { rulings: 0, reasons: 0, refs: 0 };
    const feed = document.getElementById('feed');
    if (feed) feed.style.scrollBehavior = 'auto';
    card.scrollIntoView({ block: 'start', behavior: 'instant' });
    return {
      rulings: card.querySelectorAll('.clash-ruling').length,
      reasons: card.querySelectorAll('.score-reason').length,
      refs: card.querySelectorAll('.claim-ref').length,
      rulingsText: (card.querySelector('.clash-rulings')?.innerText || '').slice(0, 120),
    };
  })()`);
  console.log('  verdict:', JSON.stringify(verdictSummary));
  check(verdictSummary.rulings >= 1, '焦点裁决条目已渲染');
  check(verdictSummary.reasons === 4, '评分依据条目已渲染');
  check(verdictSummary.refs >= 4, '评分依据引用了论点 id');
  check(jsErrors === 0, `jsErrors = ${jsErrors}`);
  await sleep(400);
  const shot2 = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(OUT_VERDICT, Buffer.from(shot2.data, 'base64'));
  console.log('  screenshot:', OUT_VERDICT);
} catch (err) {
  failures++;
  console.error('TEST ERROR:', err.message);
}

console.log(failures ? `\nDEPTH UI FAILED: ${failures} 项未通过` : '\nDEPTH UI OK');
ws.close();
edge.kill();
process.exitCode = failures ? 1 : 0;
