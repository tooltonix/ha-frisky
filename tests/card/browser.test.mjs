// The dashboard card in a real browser, with invented data (page.html).
//
//   CHROME=/usr/bin/google-chrome node --test tests/card/*.test.mjs
//   SHOTS=<folder> …          also saves screenshots
//
// Talks to the browser over its debugging protocol, so no packages are needed (Node 22 or newer).
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { createServer } from "node:http";
import { tmpdir } from "node:os";
import { extname, join, normalize } from "node:path";
import { env } from "node:process";
import { after, before, test } from "node:test";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("../..", import.meta.url));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json" };
const { CHROME, SHOTS } = env;
const skip = CHROME ? false : "set CHROME to the path of Chrome or Chromium";

let browser;
let profile;
let server;
let socket;
let base;
let counter = 0;
const waiting = new Map();
const pause = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function command(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = ++counter;
    waiting.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params }));
  });
}

async function run(expression) {
  const reply = await command("Runtime.evaluate", {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (reply.exceptionDetails) {
    throw new Error(reply.exceptionDetails.exception?.description ?? expression);
  }
  return reply.result.value;
}

async function open(query, width = 380) {
  const size = { width, height: 800, deviceScaleFactor: 2, mobile: true };
  await command("Emulation.setDeviceMetricsOverride", size);
  await command("Page.navigate", { url: `${base}/tests/card/page.html?${query}` });
  const ready = `window.pageReady === true && location.search === ${JSON.stringify(`?${query}`)}`;
  for (let i = 0; i < 100; i++) {
    if (await run(ready).catch(() => false)) return;
    await pause(50);
  }
  throw new Error("page did not load");
}

async function shot(name) {
  if (!SHOTS) return;
  await pause(200); // let transitions finish
  const height = await run(
    `Math.max(...$$("ha-card, dialog[open]").map((el) => el.getBoundingClientRect().bottom)) + 12`,
  );
  const width = await run("innerWidth");
  const clip = { x: 0, y: 0, width, height, scale: 1 };
  const { data } = await command("Page.captureScreenshot", { format: "png", clip });
  await writeFile(join(SHOTS, `${name}.png`), Buffer.from(data, "base64"));
}

/** Elements whose content sticks out sideways. */
const overflow = () =>
  run(`[document.documentElement, ...$$("ha-card, dialog, button")]
    .filter((el) => el.scrollWidth > el.clientWidth + 1).map((el) => el.outerHTML.slice(0, 80))`);

before(async () => {
  if (skip) return;
  server = createServer(async (request, response) => {
    const path = normalize(decodeURIComponent(new URL(request.url, "http://localhost").pathname));
    try {
      const body = await readFile(join(ROOT, path));
      response.writeHead(200, { "content-type": TYPES[extname(path)] ?? "text/plain" }).end(body);
    } catch {
      response.writeHead(404).end();
    }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  base = `http://127.0.0.1:${server.address().port}`;
  profile = await mkdtemp(join(tmpdir(), "card-"));
  browser = spawn(CHROME, [
    "--headless=new",
    "--no-sandbox",
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--remote-debugging-port=0",
    `--user-data-dir=${profile}`,
    "about:blank",
  ]);
  const endpoint = await new Promise((resolve, reject) => {
    let log = "";
    browser.stderr.on("data", (chunk) => {
      log += chunk;
      const found = log.match(/DevTools listening on ws:\/\/([^/]+)/);
      if (found) resolve(`http://${found[1]}`);
    });
    browser.on("exit", () => reject(new Error(log)));
  });
  const targets = await (await fetch(`${endpoint}/json`)).json();
  socket = new WebSocket(targets.find((item) => item.type === "page").webSocketDebuggerUrl);
  await new Promise((resolve) => socket.addEventListener("open", resolve));
  socket.addEventListener("message", ({ data }) => {
    const { id, result, error } = JSON.parse(data);
    const request = waiting.get(id);
    if (!request) return;
    waiting.delete(id);
    if (error) request.reject(new Error(error.message));
    else request.resolve(result);
  });
});

after(async () => {
  if (skip) return;
  socket?.close();
  const gone = new Promise((resolve) => browser.once("exit", resolve));
  browser.kill();
  await gone;
  server.close();
  await rm(profile, { recursive: true, force: true, maxRetries: 5 });
});

test("SC-82 nothing is sent before Done", { skip }, async () => {
  await open("view=empty");
  assert.equal(await run(`$(".mood .big").textContent`), "No mood set");
  await shot("empty");
  await run(`$(".mood").click()`);
  assert.equal(await run(`$("dialog").open`), true);
  assert.equal(await run(`$("dialog .main").disabled`), true, "Done needs a mood");
  const chosen = await run(`$(".lengths [aria-checked=true]").textContent`);
  assert.match(chosen, /^15\smin$/);
  assert.equal(await run(`$(".danger")`), null, "no mood, nothing to clear");
  await run(`$$(".moods button")[1].click(); $$(".lengths button")[1].click()`);
  await shot("dialog");
  assert.deepEqual(await overflow(), []);
  assert.deepEqual(await run("sent"), []);
  await run(`$("dialog .main").click()`);
  assert.deepEqual(await run("sent"), [
    { type: "frisky/set_own_mood", mood: "yes_please", minutes: 30 },
  ]);
  assert.equal(await run(`$("dialog[open]")`), null, "closes after sending");
});

test("SC-82 cancelling sends nothing, clearing does", { skip }, async () => {
  await open("view=match");
  await run(`$(".mood").click(); $$(".moods button")[0].click()`);
  await run(`$(".end .action:not(.main)").click()`);
  assert.deepEqual(await run("sent"), []);
  await run(`$(".mood").click()`);
  const marked = `$$(".moods button").findIndex((b) => b.getAttribute("aria-checked") === "true")`;
  assert.equal(await run(marked), 1, "the current mood again");
  assert.equal(await run(`$$(".lengths button").length`), 5, "presets and the daily reset");
  await run(`$(".danger").click()`);
  assert.deepEqual(await run("sent"), [{ type: "frisky/set_own_mood", mood: null }]);
});

test("a refused command keeps the dialog open", { skip }, async () => {
  await open("view=empty");
  await run(`window.fail = true; $(".mood").click(); $$(".moods button")[1].click()`);
  await run(`$("dialog .main").click()`);
  assert.equal(await run(`$(".error").textContent`), "Refused");
  assert.equal(await run(`$("dialog .main").disabled`), false);
});

test("SC-83 result, buttons and settings", { skip }, async () => {
  await open("view=shared");
  await shot("shared");
  await run(`$(".icon.partner").click()`);
  await shot("partner");
  assert.match(await run(`$("dialog").textContent`), /^Sam🔥Yes pleaseuntil /);
  await run(`$("dialog .close").click()`);
  await pause(50);
  assert.equal(await run(`$("dialog")`), null, "the X closes it");
  await run(`$(".icon.partner").click()`);
  await run(`push({ ...baseView, show_mood: true })`);
  await pause(50);
  assert.equal(await run(`$("dialog")`), null, "closes when the mood is no longer shown");
  assert.equal(await run(`$(".icon.partner")`), null);
  assert.match(await run(`$(".result").textContent`), /^\?No match yet$/);
  await run(`$("[data-key=show_mood]").click()`);
  assert.deepEqual(await run("sent"), [
    { type: "frisky/set_own_settings", show_mood: false },
  ]);
  // refused: the switch goes back and the reason is shown
  await run(`window.fail = true; $("[data-key=count_matches]").click()`);
  assert.equal(await run("toast"), "Refused");
  assert.equal(await run(`$("[data-key=count_matches]").checked`), false);

  await open("view=match");
  assert.equal(await run(`$$(".result .action").length`), 2);
  await shot("match");
  assert.deepEqual(await overflow(), []);
  const [bar, card] = await run(`[$(".stats"), $("ha-card")].map((el) => el.getBoundingClientRect().right)`);
  assert.ok(card - bar < 20, "statistics at the top right");
  await run(`$(".stats").click()`);
  await shot("statistics");
  await pause(50);
  await run(`push({ ...baseView, ...views.match, name: "A" })`);
  assert.equal(await run(`$("dialog").open`), true, "stays open when something changes");
  const numbers = await run(`$("dialog").textContent`);
  assert.match(numbers, /Matches: 1, accepted: 1.*Matches: 5, accepted: 4/);
});

test("SC-83 every setting explains itself", { skip }, async () => {
  await open("view=empty");
  await shot("settings");
  for (const [key, text] of [["show_mood", /^Show my mood.*nobody else sees/], ["count_matches", /^Count our matches.*never your moods/], ["circle", /^What does this mean.*Half: one of you has accepted/]]) {
    await run(`$(".info-${key}").click()`);
    assert.match(await run(`$("dialog").textContent`), text);
    await run(`$("dialog").close()`);
  }
  await pause(50);
  assert.deepEqual(await run("sent"), [], "the info button does not switch anything");
  await run(`$(".info").click()`);
  assert.doesNotMatch(await run(`$("dialog").textContent`), /never your moods/);
  await run(`$("dialog").close(); $("label[for=count_matches]").click()`);
  assert.deepEqual(await run("sent"), [{ type: "frisky/set_own_settings", count_matches: true }]);
});

test("SC-83 statistics say how to turn them on", { skip }, async () => {
  await open("view=empty");
  await run(`$(".stats").click()`);
  assert.match(await run(`$("dialog").textContent`), /^Statistics.*both of you turn it on/);
});

test("SC-84 invisible for everybody else", { skip }, async () => {
  await open("refuse=not_a_partner");
  const state = await run(`[card.hidden, getComputedStyle(card).display, visible]`);
  assert.deepEqual(state, [true, "none", false]);
  await run(`card.preview = true`);
  assert.equal(await run(`card.hidden`), false, "a note while editing the dashboard");
  assert.match(await run(`$("ha-card").textContent`), /Only the two partners/);
});

test("SC-85 comes back after a restart of Home Assistant", { skip }, async () => {
  await open("view=empty");
  await run(`refuse = "unknown_command"; connection.dispatchEvent(new Event("ready"))`);
  await run(`refuse = null`);
  await pause(2300);
  assert.equal(await run("subscriptions"), 2);
  await run(`push(null)`);
  assert.match(await run(`$("ha-card").textContent`), /Loading/);
  await run(`push(baseView)`);
  assert.equal(await run(`$(".mood .big").textContent`), "No mood set");
});

test("mood names are text, never HTML", { skip }, async () => {
  await open("view=empty");
  await run(`
    const name = "<img src=x onerror='window.hacked=1'>";
    push({ ...baseView, moods: [{ mood_id: "x", name, emoji: "" }], mood: { ...views.match.mood, mood_id: "x" } });
    $(".mood").click()`);
  assert.equal(await run(`$$(".moods button").length`), 1);
  assert.equal(await run(`$$("img").length`), 0);
});

for (const lang of ["en", "de", "es", "fr", "it", "nl", "pt", "pl"]) {
  test(`fits on a narrow phone: ${lang}`, { skip }, async () => {
    await open(`view=match&lang=${lang}${lang === "de" ? "&dark" : ""}`, 320);
    await run(`$(".stats").click()`);
    assert.deepEqual(await overflow(), []);
    await shot(`match-${lang}`);
    await run(`$(".mood").click()`);
    assert.deepEqual(await overflow(), []);
    await shot(`dialog-${lang}`);
    await run(`$("dialog").close(); $(".info").click()`);
    assert.equal(await run(`$$("dialog p").length`), 3);
    assert.equal(await run(`$("dialog").scrollTop`), 0, "starts at the top");
    assert.deepEqual(await overflow(), []);
    await shot(`help-${lang}`);
  });
}
