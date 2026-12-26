// One screenshot of a page, taken by headless Chromium over its devtools socket.
//
//   bun tools/shot.mjs '{"url","width","height","scale","js","wait","out"}'
//
// `js` runs in the page once it has loaded and may return a promise; what it
// returns, if it is {x, y, width, height}, is the part of the page kept.
import { mkdtempSync, rmSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

const o = JSON.parse(process.argv[2]);
const home = mkdtempSync(join(homedir(), '.cache', 'shot-'));
const chrome = Bun.spawn(['chromium', '--headless=new', '--remote-debugging-port=0',
  `--user-data-dir=${home}`, '--no-first-run', '--hide-scrollbars',
  '--allow-file-access-from-files', 'about:blank'], { stderr: 'pipe', stdout: 'ignore' });
try {
  let seen = '', port = '';
  for await (const chunk of chrome.stderr) {
    seen += new TextDecoder().decode(chunk);
    port = seen.match(/127\.0\.0\.1:(\d+)/)?.[1] || '';
    if (port) break;
  }
  if (!port) throw new Error(`chromium did not start: ${seen}`);
  const tab = (await (await fetch(`http://127.0.0.1:${port}/json`)).json())
    .find(t => t.type === 'page');
  const ws = new WebSocket(tab.webSocketDebuggerUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
  let n = 0;
  const waiting = {}, heard = {};
  ws.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.id) waiting[d.id]?.(d);
    else heard[d.method]?.();
  };
  const send = (method, params = {}) => new Promise((ok, no) => {
    waiting[++n] = d => d.error ? no(new Error(d.error.message)) : ok(d.result);
    ws.send(JSON.stringify({ id: n, method, params }));
  });
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: o.width, height: o.height,
    deviceScaleFactor: o.scale || 1, mobile: false });
  const loaded = new Promise(ok => { heard['Page.loadEventFired'] = ok; });
  await send('Page.navigate', { url: o.url });
  await loaded;
  const r = await send('Runtime.evaluate', { expression: o.js || 'null',
    awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails));
  await Bun.sleep(o.wait || 500);
  const box = r.result.value;
  const shot = await send('Page.captureScreenshot', { format: 'png',
    ...(box?.width ? { clip: { ...box, scale: 1 }, captureBeyondViewport: true } : {}) });
  await Bun.write(o.out, Buffer.from(shot.data, 'base64'));
  ws.close();
} finally {
  chrome.kill();
  await chrome.exited;
  rmSync(home, { recursive: true, force: true });
}
