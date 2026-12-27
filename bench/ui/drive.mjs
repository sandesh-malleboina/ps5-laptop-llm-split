// Drive the Llama Chat page through Chrome's debugging port: small helper for testing the UI.
//   node drive.mjs text                      print the page's visible text
//   node drive.mjs shot FILE.png             screenshot
//   node drive.mjs send "message"            type into the chat box and press Enter
//   node drive.mjs click "regex"             click the first button whose text matches
//   node drive.mjs buttons                   list button texts
//   node drive.mjs eval "js expression"
import { writeFileSync } from 'node:fs';
const [cmd, arg] = process.argv.slice(2);
const targets = await (await fetch('http://127.0.0.1:9222/json')).json();
const page = targets.find(t => t.type === 'page' && t.url.startsWith('http://127.0.0.1:8080'));
if (!page) { console.log('no chat page open'); process.exit(1); }
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(r => ws.addEventListener('open', r));
let id = 0; const waiting = new Map();
ws.addEventListener('message', e => { const m = JSON.parse(e.data); if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); } });
const call = (method, params = {}) => new Promise(r => { const i = ++id; waiting.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => (await call('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result?.result?.value;

if (cmd === 'text') console.log(await ev('document.body.innerText'));
else if (cmd === 'buttons') console.log(await ev(`[...document.querySelectorAll('button,[role=button],[role=switch],[role=menuitem]')].map(b => (b.innerText || b.getAttribute('aria-label') || b.title || '').trim().replace(/\\s+/g,' ')).filter(Boolean).join(' | ')`));
else if (cmd === 'eval') console.log(await ev(arg));
else if (cmd === 'shot') { const r = await call('Page.captureScreenshot', { format: 'png' }); writeFileSync(arg, Buffer.from(r.result.data, 'base64')); console.log('saved', arg); }
else if (cmd === 'click') {
  console.log(await ev(`(() => { const re = new RegExp(${JSON.stringify(arg)}, 'i'); const b = [...document.querySelectorAll('button,[role=button],[role=switch],[role=menuitem],label')].find(b => re.test((b.innerText || b.getAttribute('aria-label') || b.title || '').trim())); if (!b) return 'no match'; b.click(); return 'clicked: ' + (b.innerText || b.getAttribute('aria-label') || b.title).trim().slice(0, 60); })()`));
} else if (cmd === 'send') {
  console.log(await ev(`(() => { const t = document.querySelector('textarea'); if (!t) return 'no text box'; t.focus(); return 'focused'; })()`));
  await call('Input.insertText', { text: arg });
  await new Promise(r => setTimeout(r, 400));
  await call('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13 });
  await call('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, nativeVirtualKeyCode: 13 });
  console.log('sent');
}
ws.close();
