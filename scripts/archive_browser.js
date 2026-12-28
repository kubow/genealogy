#!/usr/bin/env node
// Visible browser for reading archive scans together: the agent opens the window, the user does
// everything inside it (verification, paging, zooming), the agent only takes pictures of it.
//
//   node scripts/archive_browser.js open <url>              open the window (or a new tab) at one address
//   node scripts/archive_browser.js tabs                    list the open tabs
//   node scripts/archive_browser.js shot <text> <out.png>   picture of the tab whose address contains <text>
//
// There is deliberately no command to page, zoom, click, reload or download.
// Needs Node 22+. Browser: $ARCHIVE_BROWSER, or the newest Chromium that Playwright keeps in ~/.cache.
// The window has its own profile, separate from the user's normal browser. Use it for archives only.
"use strict";
const fs = require("fs"), os = require("os"), path = require("path");
const { spawn } = require("child_process");

const PORT = process.env.ARCHIVE_PORT || "9333";
const BASE = `http://127.0.0.1:${PORT}`;
const PROFILE = process.env.ARCHIVE_PROFILE || path.join(os.homedir(), ".cache", "genealogy-archive-browser");

const request = (p, method = "GET") => fetch(BASE + p, { method }).then(r => r.json());
const running = () => request("/json/version").then(() => true, () => false);
const tabs = async () => (await request("/json/list")).filter(t => t.type === "page");

function findBrowser() {
  if (process.env.ARCHIVE_BROWSER) return process.env.ARCHIVE_BROWSER;
  const cache = path.join(os.homedir(), ".cache", "ms-playwright");
  const builds = (fs.existsSync(cache) ? fs.readdirSync(cache) : [])
    .filter(d => /^chromium-\d+$/.test(d)).sort((a, b) => b.split("-")[1] - a.split("-")[1]);
  for (const b of builds) for (const d of ["chrome-linux64", "chrome-linux"]) {
    const exe = path.join(cache, b, d, "chrome");
    if (fs.existsSync(exe)) return exe;
  }
  throw Error("no Chromium found; set ARCHIVE_BROWSER to its path");
}

async function open(url) {
  if (!/^https?:\/\//.test(url || "")) throw Error("give one http(s) address");
  if (await running()) {
    await request("/json/new?" + encodeURIComponent(url), "PUT");
    return console.log("opened a new tab in the running window");
  }
  spawn(findBrowser(), [`--remote-debugging-port=${PORT}`, `--user-data-dir=${PROFILE}`, "--no-first-run",
    "--no-default-browser-check", "--window-size=1500,1000", url], { detached: true, stdio: "ignore" }).unref();
  for (let i = 0; i < 40; i++) {
    await new Promise(ok => setTimeout(ok, 500));
    if (await running()) return console.log(`window opened (port ${PORT})`);
  }
  throw Error("the browser did not start");
}

async function shot(text, out) {
  if (!text || !out) throw Error("usage: shot <text in address> <out.png>");
  const all = await tabs(), hits = all.filter(t => t.url.includes(text));
  if (hits.length !== 1)
    throw Error(`${hits.length} tabs match "${text}"; open tabs:\n` + all.map(t => "  " + t.url).join("\n"));
  const ws = new WebSocket(hits[0].webSocketDebuggerUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(Error("cannot connect to the tab")); });
  let id = 0;
  const send = (method, params = {}) => new Promise((ok, no) => {
    const n = ++id;
    const timer = setTimeout(() => no(Error(method + " timed out")), 20000);
    ws.addEventListener("message", e => {
      const m = JSON.parse(e.data);
      if (m.id !== n) return;
      clearTimeout(timer);
      m.error ? no(Error(m.error.message)) : ok(m.result);
    });
    ws.send(JSON.stringify({ id: n, method, params }));
  });
  await send("Page.bringToFront");
  console.log(hits[0].title, "\n" + hits[0].url);
  if (new URL(hits[0].url).hostname.endsWith("mza.cz")) {  // reads the viewer's scan number, changes nothing
    const r = await send("Runtime.evaluate",
      { expression: "window.viewer && viewer.currentPage ? viewer.currentPage() + 1 : null", returnByValue: true });
    console.log("scan", r.result.value ?? "unknown");
  }
  const { data } = await send("Page.captureScreenshot", { format: "png" });
  fs.writeFileSync(out, Buffer.from(data, "base64"));
  console.log("saved", out);
  ws.close();
}

(async () => {
  const [cmd, ...args] = process.argv.slice(2);
  if (cmd === "open") await open(args[0]);
  else if (cmd === "tabs") for (const t of await tabs()) console.log(t.title, "|", t.url);
  else if (cmd === "shot") await shot(...args);
  else throw Error("usage: archive_browser.js open <url> | tabs | shot <text in address> <out.png>");
})().catch(e => { console.error(e.message); process.exitCode = 1; });
