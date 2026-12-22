// The way back in the options dialog (CFG-12, SC-70).
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import {
  hasHelp,
  hasWayBack,
  helpKey,
  openParent,
  parentStep,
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

test("CFG-12 one level up", () => {
  assert.equal(parentStep("notifications"), "init");
  assert.equal(parentStep("quiet_hours"), "init");
  assert.equal(parentStep("quiet_hours_partner_b"), "quiet_hours");
  for (const page of ["mood", "mood_edit", "mood_delete"]) assert.equal(parentStep(page), "moods");
  assert.equal(parentStep("notification_settings"), "notifications");
  assert.equal(parentStep("notification_messages"), "notifications");
});

test("CFG-12 going back opens the page above and ends the old flow", async () => {
  const calls = [];
  const flowConfig = {
    createFlow: async (_, handler) => (calls.push(["create", handler]), { flow_id: "new", step_id: "init" }),
    handleFlowStep: async (_, id, data) => (calls.push(["step", id, data]), { flow_id: id, step_id: data.next_step_id }),
    deleteFlow: async (_, id) => (calls.push(["delete", id]), Promise.reject(new Error("gone"))),
  };
  assert.equal((await openParent(flowConfig, {}, step)).step_id, "init");
  assert.deepEqual(calls.splice(0), [["create", "entry1"], ["delete", "old"]]);
  const quiet = await openParent(flowConfig, {}, { ...step, step_id: "quiet_hours_partner_a" });
  assert.equal(quiet.step_id, "quiet_hours");
  assert.deepEqual(calls[1], ["step", "new", { next_step_id: "quiet_hours" }]);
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
