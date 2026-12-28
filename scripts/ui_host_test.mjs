// 主持人切换交互验收：无头 Edge + CDP，针对 mock 服务运行。
// 用法：node scripts/ui_host_test.mjs http://127.0.0.1:8125/
import { spawn } from 'node:child_process';
import fs from 'node:fs';

const BASE = process.argv[2] || 'http://127.0.0.1:8125/';
const EDGE =
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const PORT = 9336;
const userDataDir = 'D:\\1项目\\无人系统课程设计\\_tmp\\edge_host';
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
  if (cond) {
    console.log('  ok  ', message);
  } else {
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
await sleep(2000);

async function waitReady() {
  for (let i = 0; i < 40; i++) {
    const ready = await evalVal(
      `document.querySelectorAll('.roster-item').length > 0 && !!document.getElementById('hostSelect').value`,
    );
    if (ready) return;
    await sleep(200);
  }
  throw new Error('roster did not become ready');
}

async function reload() {
  await send('Page.reload', { ignoreCache: true });
  await sleep(600);
  await waitReady();
}

async function readState() {
  return evalVal(`(() => {
    const items = Array.from(document.querySelectorAll('.roster-item'));
    const selected = items.filter((el) => el.classList.contains('selected'));
    const sideOf = (el) => el.querySelector('.roster-side')?.textContent.trim() || '';
    const hostItems = items.filter((el) => el.classList.contains('is-host'));
    return {
      host: document.getElementById('hostSelect').value,
      roster: items.map((el) => el.dataset.cid),
      selected: selected.map((el) => el.dataset.cid),
      sideMap: Object.fromEntries(selected.map((el) => [el.dataset.cid, sideOf(el)])),
      pro: selected.filter((el) => sideOf(el) === '正方').length,
      con: selected.filter((el) => sideOf(el) === '反方').length,
      hostCards: hostItems.map((el) => el.dataset.cid),
      hostButtons: items
        .filter((el) => el.querySelector('.roster-host'))
        .map((el) => el.dataset.cid),
      hint: document.getElementById('rosterHint').textContent,
      hintWarn: document.getElementById('rosterHint').classList.contains('warn'),
      toast: document.getElementById('toast').textContent,
      hostTip: document.querySelector('.host-tip')?.textContent || '',
      stalePrompt: document.body.innerText.includes('先把主持人换成别人'),
    };
  })()`);
}

function validCast(s) {
  return (
    s.selected.length >= 2 &&
    s.selected.length <= 4 &&
    s.pro > 0 &&
    s.con > 0 &&
    !s.selected.includes(s.host) &&
    s.hostCards.length === 1 &&
    s.hostCards[0] === s.host &&
    s.hostButtons.length === s.roster.length - 1 &&
    !s.hintWarn
  );
}

try {
  await waitReady();
  const characters = await (await fetch(BASE + 'api/characters')).json();
  const defaultHost = characters.default_host;
  const nameOf = Object.fromEntries(
    (characters.characters || []).map((c) => [c.id, c.name]),
  );

  console.log('1) 初始阵容与操作提示');
  const s0 = await readState();
  check(s0.host === defaultHost, `默认主持人为 ${nameOf[defaultHost]}`);
  check(s0.selected.length === 4, '默认 4 位辩手');
  check(validCast(s0), '默认阵容合法，主持卡唯一且非主持角色都有 🎙 按钮');
  check(/🎙/.test(s0.hostTip) && /当前主持人/.test(s0.hostTip), '操作提示可见');
  check(!s0.stalePrompt, '不再显示旧提示文案');

  console.log('2) 直接点击当前主持人卡片');
  const oldHost = s0.host;
  await evalVal(`document.querySelector('.roster-item.is-host').click()`);
  await sleep(80);
  const s1 = await readState();
  check(s1.host !== oldHost, '主持人发生变化');
  check(s1.selected.includes(oldHost), '原主持人自动成为辩手');
  check(s1.selected.length === s0.selected.length, '辩手人数不变（满员时与末位辩手互换）');
  check(validCast(s1), '切换后阵容依然合法');
  check(s1.toast.includes('换为辩手'), 'toast 说明原主持人已换为辩手');
  check(!s1.stalePrompt, '切换后没有旧提示');

  console.log('3) 点已上场辩手的 🎙');
  const debaterForHost = s1.selected[0];
  const hostBeforeButton = s1.host;
  await evalVal(
    `document.querySelector('.roster-item[data-cid="${debaterForHost}"] .roster-host').click()`,
  );
  await sleep(80);
  const s2 = await readState();
  check(s2.host === debaterForHost, '被点 🎙 的辩手成为主持人');
  check(s2.selected.length === s1.selected.length, '辩手人数不变');
  check(s2.selected.includes(hostBeforeButton), '原主持人接替其辩手席位');
  check(!s2.selected.includes(debaterForHost), '新主持人不再占用辩手席位');
  check(s2.sideMap[hostBeforeButton] === s1.sideMap[debaterForHost], '席位立场随交换保留');
  check(s2.pro === s1.pro && s2.con === s1.con, '正反方人数不变');
  check(validCast(s2), '切换后阵容依然合法');
  check(s2.toast.includes('接替辩手席位'), 'toast 说明席位互换');
  check(!s2.stalePrompt, '切换后没有旧提示');

  console.log('4) 点未上场角色的 🎙');
  const free = s2.roster.find((id) => !s2.selected.includes(id) && id !== s2.host);
  if (free) {
    await evalVal(
      `document.querySelector('.roster-item[data-cid="${free}"] .roster-host').click()`,
    );
    await sleep(80);
    const s3 = await readState();
    check(s3.host === free, '未上场角色成为主持人');
    check(
      s3.selected.join(',') === s2.selected.join(','),
      '未上场角色当主持时不改动辩手名单',
    );
    check(!s3.selected.includes(s2.host), '原主持人回到候选席');
    check(validCast(s3), '切换后阵容依然合法');
    check(s3.toast.includes('成为主持人') && !s3.toast.includes('接替'), 'toast 简洁说明新主持');
  } else {
    console.log('  skip  没有未上场角色，跳过此分支');
  }

  console.log('5) 主持人下拉框选择当前辩手');
  const beforeSelect = await readState();
  const selectTarget = beforeSelect.selected[0];
  if (selectTarget) {
    await evalVal(`(() => {
      const sel = document.getElementById('hostSelect');
      sel.value = ${JSON.stringify(selectTarget)};
      sel.dispatchEvent(new Event('change', { bubbles: true }));
    })()`);
    await sleep(80);
    const s4 = await readState();
    check(s4.host === selectTarget, '下拉选择生效');
    check(s4.selected.length === beforeSelect.selected.length, '辩手人数不变');
    check(s4.selected.includes(beforeSelect.host), '原主持人接替其辩手席位');
    check(validCast(s4), '下拉切换后阵容依然合法');
    check(s4.toast.includes('接替辩手席位'), '下拉切换同样说明席位互换');
  }

  console.log('6) 2 人阵容时点辩手 🎙 仍保持 1v1');
  await reload();
  await evalVal(`document.querySelector('.roster-item.selected .roster-side').closest('.roster-item').click()`);
  await sleep(60);
  await evalVal(`(() => {
    const item = Array.from(document.querySelectorAll('.roster-item.selected'))
      .find((el) => el.querySelector('.roster-side')?.textContent.trim() === '反方');
    if (item) item.click();
    return !!item;
  })()`);
  await sleep(60);
  const s5 = await readState();
  check(s5.selected.length === 2 && s5.pro === 1 && s5.con === 1, '已调整为 1v1 阵容');
  const target5 = s5.selected[0];
  if (target5) {
    await evalVal(
      `document.querySelector('.roster-item[data-cid="${target5}"] .roster-host').click()`,
    );
    await sleep(80);
    const s6 = await readState();
    check(s6.selected.length === 2 && s6.pro === 1 && s6.con === 1, '1v1 人数与立场保持不变');
    check(s6.host === target5, '2 人阵容时也能直接指定主持人');
    check(s6.selected.includes(s5.host), '2 人阵容时原主持人自动接替席位');
    check(validCast(s6), '2 人阵容切换后依然合法');
  }

  console.log('7) 刷新后恢复默认，无脚本错误');
  await reload();
  const s7 = await readState();
  check(s7.host === defaultHost, '刷新后回到默认主持人');
  check(validCast(s7), '刷新后默认阵容合法');
  check(jsErrors === 0, `jsErrors = ${jsErrors}`);
} catch (err) {
  failures++;
  console.error('TEST ERROR:', err.message);
}

console.log(failures ? `\nHOST UI FAILED: ${failures} 项未通过` : '\nHOST UI OK');
ws.close();
edge.kill();
process.exitCode = failures ? 1 : 0;
