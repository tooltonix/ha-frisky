// The way back in the options dialog (CFG-12, SC-70).
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  hasWayBack,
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
  assert.equal(parentStep("mood_rules"), "moods");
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
