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
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".svg": "image/svg+xml" };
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

test("SC-82 closing or changing nothing sends nothing", { skip }, async () => {
  await open("view=shared");
  await run(`$(".mood").click(); $$(".moods button")[1].click()`);
  assert.equal(await run(`$$(".end button").length`), 2, "Done and End mood, no Cancel next to the X");
  await run(`$("dialog .close").click(); $(".mood").click()`);
  const marked = `$$(".moods button").findIndex((b) => b.getAttribute("aria-checked") === "true")`;
  assert.equal(await run(marked), 0, "the current mood again");
  assert.match(await run(`$("dialog").textContent`), /Runs until /);
  assert.equal(await run(`$(".lengths [aria-checked=true]")`), null, "no length picked beforehand");
  await shot("dialog-active");
  await run(`$$(".lengths button")[1].click(); $$(".lengths button")[1].click()`);
  assert.equal(await run(`$(".lengths [aria-checked=true]")`), null, "a second tap takes it back");
  await run(`$("dialog .main").click()`);
  assert.equal(await run(`$("dialog[open]")`), null);
  assert.deepEqual(await run("sent"), []);
});

test("SC-92 a running mood keeps its end unless a length is picked", { skip }, async () => {
  await open("view=shared");
  await run(`$(".mood").click(); $$(".moods button")[1].click(); $("dialog .main").click()`);
  await run(`$(".mood").click(); $$(".lengths button")[2].click(); $("dialog .main").click()`);
  await run(`$(".mood").click(); $(".danger").click()`);
  assert.deepEqual(await run("sent"), [
    { type: "frisky/set_own_mood", mood: "yes_please" },
    { type: "frisky/set_own_mood", mood: "not_tonight", minutes: 60 },
    { type: "frisky/set_own_mood", mood: null },
  ], "without a match nothing is asked");
});

test("SC-93 asks before a match ends", { skip }, async () => {
  await open("view=match");
  await run(`$(".mood").click()`);
  assert.equal(await run(`$$(".lengths button").length`), 5, "presets and the daily reset");
  await run(`$(".danger").click()`);
  assert.match(await run(`$(".confirm").textContent`), /This also ends your match.*Back.*End mood/);
  await shot("confirm");
  await run(`$(".confirm .action:not(.main)").click()`);
  assert.equal(await run(`$(".confirm")`), null);
  assert.deepEqual(await run("sent"), []);
  await run(`$$(".moods button")[2].click(); $("dialog .main").click()`);
  assert.deepEqual(await run("sent"), []);
  await run(`$(".confirm .main").click()`);
  assert.deepEqual(await run("sent"), [{ type: "frisky/set_own_mood", mood: "surprise_me" }]);
  // the same mood for longer keeps the match
  await run(`$(".mood").click(); $$(".lengths button")[3].click(); $("dialog .main").click()`);
  assert.equal(await run("sent.length"), 2);
});

test("SC-94 accepted: who is missing, and the way back", { skip }, async () => {
  const filled = `$(".result .ring .left").getAttribute("stroke-dasharray")`;
  await open("view=waiting");
  assert.match(await run(`$(".result").textContent`), /^Match accepted.*since .*lasts until .*Waiting for Sam.*Take back$/);
  assert.equal(await run(filled), "50 100", "half: one of you");
  assert.equal(await run(`$$(".result .check svg").length`), 1);
  const [since, until] = await run(`$$(".times span").map((el) => el.getBoundingClientRect().top)`);
  assert.equal(since, until, "beginning and end in one line");
  await shot("waiting");
  await run(`$("[data-key=withdraw]").click()`);
  assert.deepEqual(await run("sent"), [{ type: "frisky/own_action", action: "withdraw" }]);
  await open("view=asked&dark");
  assert.match(await run(`$(".result").textContent`), /accepted by Sam/);
  await shot("asked-dark");
  await open("view=accepted&dark");
  assert.match(await run(`$(".result").textContent`), /accepted by both of you$/);
  assert.equal(await run(filled), "100 100", "full: both of you");
  await shot("accepted-dark");
  await open("view=accepted");
  await shot("accepted");
});

test("CARD-9 buttons can be told apart in light and dark", { skip }, async () => {
  const contrast = `(selector) => {
    const light = (color) => color.match(/[\\d.]+/g).slice(0, 3).map((v) => v / 255)
      .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
      .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
    const style = getComputedStyle($(selector));
    let area = style.backgroundColor;
    if (area === "rgba(0, 0, 0, 0)") area = getComputedStyle($("dialog") ?? $("ha-card")).backgroundColor;
    const [a, b] = [light(style.color), light(area)].sort((x, y) => y - x);
    return (a + 0.05) / (b + 0.05);
  }`;
  for (const mode of ["", "&dark"]) {
    await open(`view=match${mode}`);
    assert.ok((await run(`(${contrast})("[data-key=accept]")`)) >= 4.5, `Accept${mode}`);
    await open(`view=empty${mode}`);
    await run(`$(".mood").click()`);
    const disabled = await run(`(${contrast})("dialog .main")`);
    assert.ok(disabled >= 4.5, `Done, disabled${mode}: ${disabled}`);
    assert.equal(await run(`getComputedStyle($("dialog .main")).borderStyle`), "dashed");
    await shot(`disabled${mode ? "-dark" : ""}`);
  }
});

test("CARD-13 the waiting time after a choice", { skip }, async () => {
  await open("view=empty&lang=de");
  await run(`window.reply = pendingNow; $(".mood").click(); $$(".moods button")[1].click(); $("dialog .main").click()`);
  await pause(300);
  assert.equal(await run(`$("dialog h2").textContent`), "Gerne");
  assert.match(await run(`$("dialog .active-in").textContent`), /^Aktiv in (19|20) Sekunden$/, "the server's clock counts");
  assert.equal(await run(`$("dialog .close")`), null, "only one X");
  const share = `parseFloat($("dialog .count .left").getAttribute("stroke-dasharray"))`;
  const first = await run(share);
  assert.ok(first > 25 && first < 34, `a third is left, not ${first}`);
  await shot("pending");
  await pause(1200);
  assert.ok((await run(share)) < first, "gets smaller");
  assert.match(await run(`$(".mood .active-in").textContent`), /^Aktiv in 1[789] Sekunden$/, "the card counts too");
  await run(`$("dialog").close()`);
  await shot("pending-card");
  await run(`sent.length = 0; $(".mood").click()`);
  await run(`$("dialog .main").click()`);
  await run(`$("dialog")?.close(); $(".mood").click()`);
  await run(`$("dialog .ring .cancel").click()`);
  assert.deepEqual(await run("sent"), [
    { type: "frisky/own_pending", action: "apply" },
    { type: "frisky/own_pending", action: "cancel" },
  ]);
  await run(`$(".mood").click(); push(baseView)`);
  assert.equal(await run(`$("dialog[open]")`), null, "closes when the time is up");
});

for (const lang of ["de", "en", "es", "fr", "it", "nl", "pl", "pt"]) {
  test(`CARD-13 fits on a narrow phone: ${lang}`, { skip }, async () => {
    await open(`view=pending&dark&lang=${lang}`, 320);
    await run(`$(".mood").click()`);
    assert.deepEqual(await overflow(), []);
    await shot(`pending-narrow-${lang}`);
    await run(`$("dialog").close(); $(".info-choice_push").click()`);
    assert.deepEqual(await overflow(), []);
    await shot(`choice-narrow-${lang}`);
  });
}

test("lengths of any number fit", { skip }, async () => {
  for (const durations of [[15], [15, 30, 45, 60, 90, 120, 180], [75, 105, 1440]]) {
    await open("view=empty", 320);
    await run(`push({ ...baseView, until_reset: views.match.until_reset, durations: ${JSON.stringify(durations)} }); $(".mood").click()`);
    assert.deepEqual(await overflow(), []);
    await shot(`lengths-${durations.length}`);
  }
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
  const [person, area] = await run(`["[data-key=partner]", ".own .mood"].map((key) => $(key).getBoundingClientRect().toJSON())`);
  assert.ok(person.top >= area.top && person.right <= area.right && area.right - person.right < 12, "top right in the mood");
  assert.equal(await run(`$("[data-key=partner]").getAttribute("aria-label")`), "Mood: Sam");
  await run(`$("[data-key=partner]").click()`);
  await shot("partner");
  assert.match(await run(`$("dialog").textContent`), /^Mood: Sam🔥Yes pleaseuntil /);
  await run(`$("dialog .close").click()`);
  await pause(50);
  assert.equal(await run(`$("dialog")`), null, "the X closes it");
  await run(`$("[data-key=partner]").click()`);
  await run(`push({ ...baseView, show_mood: true })`);
  await pause(50);
  assert.equal(await run(`$("dialog")`), null, "closes when the mood is no longer shown");
  assert.equal(await run(`$("[data-key=partner]")`), null);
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
  assert.match(numbers, /Last 7 days.*Matches1Accepted by both of you1.*Matches5Accepted by both of you4Only matches/);
  await run(`$("dialog").close(); push({ ...baseView, count_matches: true, statistics: { last_7_days: { matches: 0, accepted: 0 }, last_30_days: { matches: 0, accepted: 0 } } }); $(".stats").click()`);
  assert.match(await run(`$("dialog").textContent`), /No match counted yet/);
  await shot("statistics-empty");
});

test("SC-83 every setting explains itself", { skip }, async () => {
  await open("view=empty");
  assert.equal(await run(`$(".settings").textContent`), "Visible to everyoneCount our matchesPush when Sam chooses", "explained only behind the info button");
  await shot("settings");
  for (const [key, text] of [["show_mood", /^Visible to everyone.*nobody else sees.*even without a match.*once you have both/], ["count_matches", /^Count our matches.*never your moods/], ["choice_push", /^Push when Sam chooses.*Sam has picked.*a no stays private.*once you have both/], ["circle", /^What does this mean.*Grey: nobody has yet.*Half: one of you.*Full: you both.*first of your two moods/]]) {
    await run(`$(".info-${key}").click()`);
    assert.match(await run(`$("dialog").textContent`), text);
    await run(`$("dialog").close()`);
  }
  await pause(50);
  assert.deepEqual(await run("sent"), [], "the info button does not switch anything");
  await run(`$(".info").click()`);
  assert.doesNotMatch(await run(`$("dialog").textContent`), /never your moods/);
  await run(`$("dialog").close(); $("label[for=count_matches]").click(); $("label[for=choice_push]").click()`);
  assert.deepEqual(await run("sent"), [
    { type: "frisky/set_own_settings", count_matches: true },
    { type: "frisky/set_own_settings", choice_push: true },
  ]);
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

test("a picture replaces the emoji and falls back to it", { skip }, async () => {
  await open("view=empty");
  const show = (image) => run(`
    push({ ...baseView, moods: [...baseView.moods, { mood_id: "x", name: "Movie night", emoji: "🎬", image: ${JSON.stringify(image)} }],
      mood: { ...views.match.mood, mood_id: "x" } })`);
  await show("/tests/card/movie-night.svg");
  await run(`$(".mood").click()`);
  await pause(200);
  assert.equal(await run(`$$(".mood .ring img").length`), 1);
  assert.equal(await run(`$$(".moods img").length`), 1);
  assert.doesNotMatch(await run(`$(".mood").textContent`), /🎬/);
  await shot("picture");
  assert.deepEqual(await overflow(), []);
  await run(`$("dialog").close()`);
  await show("/missing.svg");
  await pause(300);
  assert.equal(await run(`$$(".mood img").length`), 0);
  assert.match(await run(`$(".mood .ring").textContent`), /🎬/);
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
