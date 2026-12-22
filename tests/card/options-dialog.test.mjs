// The way back in the options dialog (CFG-12, SC-70).
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import {
  hasHelp,
  hasWayBack,
  helpKey,
  moodTabs,
  openOverview,
  openTab,
} from "../../custom_components/frisky/frontend/options-dialog.js";

const params = { domain: "frisky" };
const step = { type: "form", step_id: "statistics", handler: "entry1", flow_id: "old" };

test("CFG-12 only pages below the overview, only this integration", () => {
  assert.equal(hasWayBack(params, step), true);
  assert.equal(hasWayBack(params, { ...step, type: "menu", step_id: "quiet_hours" }), true);
  assert.equal(hasWayBack(params, { ...step, type: "menu", step_id: "init" }), false);
  assert.equal(hasWayBack(params, { ...step, type: "abort" }), false);
  assert.equal(hasWayBack(params, { ...step, handler: "frisky" }), false); // setup
  assert.equal(hasWayBack({ domain: "hue" }, step), false);
  assert.equal(hasWayBack(undefined, undefined), false);
});

test("CFG-12 going back opens the overview and ends the old flow", async () => {
  const calls = [];
  const flowConfig = {
    createFlow: async (_, handler) => (calls.push(["create", handler]), { flow_id: "new", step_id: "init" }),
    deleteFlow: async (_, id) => (calls.push(["delete", id]), Promise.reject(new Error("gone"))),
  };
  assert.equal((await openOverview(flowConfig, {}, step)).step_id, "init");
  assert.deepEqual(calls.splice(0), [["create", "entry1"], ["delete", "old"]]);
});

test("SC-89 every page has a help text of ours", async () => {
  assert.equal(hasHelp(params, step), true);
  assert.equal(hasHelp(undefined, { type: "form", step_id: "partner_a", handler: "frisky" }), true);
  assert.equal(hasHelp({ domain: "hue" }, step), false);
  assert.equal(hasHelp(params, { ...step, type: "abort" }), false);
  const read = async (name) =>
    JSON.parse(await readFile(new URL(`../../custom_components/frisky/${name}.json`, import.meta.url), "utf8"));
  const pages = Object.keys((await read("strings")).options.step).map((step_id) => ({ step_id, handler: "entry1" }));
  for (const language of ["de", "en", "es", "fr", "it", "nl", "pl", "pt"]) {
    const { common } = await read(`translations/${language}`);
    for (const page of [...pages, { step_id: "partner_a", handler: "frisky" }]) {
      assert.ok(common[helpKey(page).split(".").at(-1)], `${language}: ${page.step_id}`);
    }
  }
});

test("CFG-17 a tab for each mood and a plus, the first one open", () => {
  const moods = {
    ...step,
    type: "form",
    step_id: "moods",
    errors: {},
    data_schema: [{ name: "mood_1" }, { name: "mood_2" }, { name: "new_mood" }],
    description_placeholders: { mood_1: "🧊 Not tonight", mood_2: "🔥 Yes please", mood_3: "", problem: "" },
  };
  const tabs = moodTabs(params, moods);
  assert.deepEqual(tabs.map(({ label }) => label), ["🧊 Not tonight", "🔥 Yes please", "+"]);
  assert.equal(openTab(tabs, moods, "mood_2"), "mood_1", "opened anew");
  const refused = { ...moods, errors: { base: "mood_count" } };
  assert.equal(openTab(tabs, refused, "mood_2"), "mood_2", "stays where you were");
  const problem = { ...refused, description_placeholders: { problem: "new_mood" } };
  assert.equal(openTab(tabs, problem, "mood_2"), "new_mood", "shows what to correct");
  assert.equal(moodTabs(params, { ...moods, step_id: "statistics" }), null);
  assert.equal(moodTabs({ domain: "hue" }, moods), null);
});
