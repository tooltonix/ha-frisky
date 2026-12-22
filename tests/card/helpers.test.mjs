// Pure helpers of the dashboard card. Run: node --test tests/card/*.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  acceptedKey,
  answers,
  endsMatch,
  formatMinutes,
  formatTime,
  initial,
  readableOn,
  resultActions,
  resultKey,
  setMoodMessage,
  shareLeft,
} from "../../custom_components/frisky/frontend/frisky-card.js";

const mood = { set_at: "2026-01-10T20:00:00+00:00", expires_at: "2026-01-10T21:00:00+00:00" };
const at = (time) => Date.parse(`2026-01-10T${time}Z`);
const plain = (text) => text.replaceAll(/[\u00a0\u202f]/g, " ");

test("ring shows the share that is left", () => {
  assert.equal(shareLeft(mood, at("20:15:00")), 0.75);
  assert.equal(shareLeft(mood, at("19:59:00")), 1); // clock of the phone runs behind
  assert.equal(shareLeft(mood, at("22:00:00")), 0);
  assert.equal(shareLeft({ set_at: mood.set_at, expires_at: mood.set_at }, at("20:00:00")), 0);
});

test("durations read naturally", () => {
  assert.equal(plain(formatMinutes(30, "en")), "30 min");
  assert.equal(plain(formatMinutes(80, "en")), "1 hr 20 min");
  assert.equal(plain(formatMinutes(120, "de")), "2 Std.");
  assert.equal(plain(formatMinutes(0, "en")), "0 min");
});

test("times follow the user's profile", () => {
  const locale = { language: "en", time_format: "24", time_zone: "server" };
  const now = at("20:00:00");
  assert.equal(formatTime(mood.expires_at, now, locale, "Europe/Berlin"), "22:00");
  const twelve = plain(formatTime(mood.expires_at, now, { ...locale, time_format: "12" }, "UTC"));
  assert.equal(twelve, "9:00 PM");
  // another day in that time zone: with the weekday
  assert.match(formatTime("2026-01-10T23:30:00Z", now, locale, "Europe/Berlin"), /^Sun.*00:30$/);
});

test("result line and buttons", () => {
  const view = {
    outcome: "none",
    response: "none",
    can_respond: false,
    match_accepted: false,
  };
  assert.deepEqual([resultKey(view), resultActions(view)], ["result_none", []]);
  const match = { ...view, outcome: "match", can_respond: true };
  assert.deepEqual([resultKey(match), resultActions(match)], ["result_match", ["accept", "decline"]]);
  const waiting = { ...match, response: "accepted", can_respond: false, can_withdraw: true };
  assert.deepEqual([resultKey(waiting), resultActions(waiting)], ["result_waiting", ["withdraw"]]);
  assert.equal(resultKey({ ...waiting, match_accepted: true }), "result_accepted");
  const partnerFirst = { ...match, partner_accepted: true };
  assert.deepEqual([resultKey(partnerFirst), resultActions(partnerFirst)], ["result_waiting", ["accept", "decline"]]);
  assert.deepEqual([view, match, waiting, partnerFirst, { ...waiting, match_accepted: true }].map(acceptedKey), [null, null, "waiting_for", "accepted_partner", "accepted_both"]);
});

test("message for a mood", () => {
  const type = "frisky/set_own_mood";
  assert.deepEqual(setMoodMessage("surprise_me", 30), { type, mood: "surprise_me", minutes: 30 });
  assert.deepEqual(setMoodMessage("surprise_me", "until_reset"), { type, mood: "surprise_me", until_reset: true });
  assert.deepEqual(setMoodMessage(null), { type, mood: null });
  assert.deepEqual(setMoodMessage("surprise_me"), { type, mood: "surprise_me" }, "keeps the end");
});

test("CARD-4 who has accepted, you first", () => {
  const view = { name: "Alex", partner_name: "Sam", response: "accepted", partner_accepted: false, match_accepted: false };
  assert.deepEqual(answers(view), [{ name: "Alex", accepted: true }, { name: "Sam", accepted: false }]);
  assert.ok(answers({ ...view, response: "none", match_accepted: true }).every((person) => person.accepted));
  assert.deepEqual(["alex", " Élodie", "🦊 Sam", "", undefined].map(initial), ["A", "É", "🦊", "?", "?"]);
});

test("CARD-12 only another mood or none ends the match", () => {
  const view = { outcome: "match", mood: { mood_id: "yes_please" } };
  assert.deepEqual(["yes_please", "surprise_me", null].map((id) => endsMatch(view, id)), [false, true, true]);
  assert.equal(endsMatch({ ...view, outcome: "none" }, null), false);
});

test("CARD-9 text on the main colour can be read", () => {
  assert.equal(readableOn("rgb(2, 136, 209)"), "#000");
  assert.equal(readableOn("rgb(136, 57, 239)"), "#fff"); // dark purple
  assert.equal(readableOn("rgb(203, 166, 247)"), "#000"); // light purple
  assert.equal(readableOn("color(srgb 0.05 0.1 0.4)"), "#fff");
  assert.equal(readableOn("none"), null);
});
