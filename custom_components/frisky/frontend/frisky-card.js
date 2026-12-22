// Dashboard card of Frisky (docs/specification/11-dashboard-card.md).
//
// The integration serves and loads this file itself (card.py): no resource to add, no build step,
// no external code. The card shows only what `frisky/subscribe_own` sends, which is the
// signed-in partner's own view. For everybody else it stays invisible (CARD-2).
//
// All texts come from the integration's translation files ("common", I18N-2). User content such as
// mood names is only ever set as text, never as HTML.

const DOMAIN = "frisky";
const ELEMENT = "frisky-card";
const RETRY_SECONDS = [2, 5, 15, 60];
const REFRESH_MS = 15000;

export const HELP = ["mood", "duration", "result", "nudge"];

// --- pure helpers (tests/js) -----------------------------------------------------------------

/** Minutes until the mood ends, rounded up, at least 1. */
export function minutesLeft(mood, now) {
  return Math.max(1, Math.ceil((Date.parse(mood.expires_at) - now) / 60000));
}

/** Share of the mood's time that is left, 0 … 1, for the ring. */
export function shareLeft(mood, now) {
  const start = Date.parse(mood.set_at);
  const end = Date.parse(mood.expires_at);
  return end > start ? Math.min(1, Math.max(0, (end - now) / (end - start))) : 0;
}

/** "30 min", "2 h" or "1 h 20 min" in the user's language. */
export function formatMinutes(minutes, language) {
  const unit = (value, name) =>
    new Intl.NumberFormat(language, { style: "unit", unit: name, unitDisplay: "short" }).format(value);
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return [hours && unit(hours, "hour"), (rest || !hours) && unit(rest, "minute")]
    .filter(Boolean)
    .join(" ");
}

/** Clock time as set in the user's profile; with the weekday if it is not today. */
export function formatTime(iso, now, locale, serverZone) {
  const zone = locale.time_zone === "server" ? serverZone : undefined;
  const language = locale.language;
  const options = { hour: "numeric", minute: "2-digit", timeZone: zone };
  if (locale.time_format === "24") options.hourCycle = "h23";
  if (locale.time_format === "12") options.hourCycle = "h12";
  const date = new Date(iso);
  const day = (value) => new Intl.DateTimeFormat("en-CA", { timeZone: zone }).format(value);
  if (day(date) !== day(new Date(now))) options.weekday = "short";
  const system = locale.time_format === "system" ? undefined : language;
  return new Intl.DateTimeFormat(system, options).format(date);
}

/** Translation key of the result line (CARD-4). */
export function resultKey(view) {
  if (view.match_accepted) return "result_accepted";
  if (view.outcome === "match" && view.response === "accepted") return "result_waiting";
  return `result_${view.outcome}`;
}

/** Buttons offered under the result (CARD-4). */
export function resultActions(view) {
  if (view.can_join) return ["im_in"];
  return view.can_respond ? ["accept", "decline"] : [];
}

/** Message for the chosen mood and length; `length` is minutes or "until_reset" (CARD-3). */
export function setMoodMessage(mood, length) {
  const message = { type: `${DOMAIN}/set_own_mood`, mood };
  if (mood === null) return message;
  return length === "until_reset"
    ? { ...message, until_reset: true }
    : { ...message, minutes: length };
}

// --- element -----------------------------------------------------------------------------------

/** Create an element. `on*` props are listeners, other props attributes; children are text or nodes. */
function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? "" : value);
  }
  el.append(...children.filter((child) => child !== null && child !== undefined && child !== false));
  return el;
}

function icon(path) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const shape = document.createElementNS(svg.namespaceURI, "path");
  shape.setAttribute("d", path);
  svg.append(shape);
  return svg;
}

const INFO =
  "M11 9h2V7h-2m1 13a8 8 0 1 1 0-16 8 8 0 0 1 0 16m0-18a10 10 0 1 0 0 20 10 10 0 0 0 0-20m-1 15h2v-6h-2z";

const BARS = "M3 22V8h4v14H3m7 0V2h4v20h-4m7 0v-8h4v8h-4z";

function iconButton(key, path, label, onclick) {
  const attributes = { class: `icon ${key}`, type: "button", "data-key": key, "aria-label": label, title: label };
  return h("button", { ...attributes, "aria-haspopup": "dialog", onclick }, icon(path));
}

function ring(share) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 72 72");
  svg.setAttribute("aria-hidden", "true");
  for (const name of ["track", "left"]) {
    const circle = document.createElementNS(svg.namespaceURI, "circle");
    circle.setAttribute("class", name);
    circle.setAttribute("cx", "36");
    circle.setAttribute("cy", "36");
    circle.setAttribute("r", "32");
    circle.setAttribute("pathLength", "100");
    if (name === "left") circle.setAttribute("stroke-dasharray", `${share * 100} 100`);
    svg.append(circle);
  }
  return svg;
}

const STYLE = `
  :host { display: block; }
  :host([hidden]) { display: none; }
  * { box-sizing: border-box; }
  ha-card { display: block; padding: 16px; color: var(--primary-text-color); }
  button { font: inherit; color: inherit; cursor: pointer; -webkit-tap-highlight-color: transparent; }
  button:disabled { opacity: .5; cursor: default; }
  :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  h2:focus-visible { outline: none; }
  header { display: flex; align-items: center; min-height: 40px; margin: -4px 0 8px; }
  h2 { margin: 0; font-size: 20px; font-weight: 500; line-height: 1.3; }
  h3 { margin: 16px 0 4px; font-size: 14px; font-weight: 500; color: var(--secondary-text-color); }
  .icon { flex: none; width: 40px; height: 40px; padding: 10px; border: 0; border-radius: 50%;
    background: none; color: var(--secondary-text-color); }
  .icon svg { display: block; width: 20px; height: 20px; fill: currentColor; }
  .mood { display: flex; align-items: center; gap: 16px; width: 100%; padding: 12px; text-align: start;
    border: 0; border-radius: 16px; background: var(--secondary-background-color); }
  .ring { position: relative; flex: none; width: 72px; height: 72px; }
  .ring svg { display: block; width: 100%; height: 100%; transform: rotate(-90deg); }
  .ring circle { fill: none; stroke-width: 6; }
  .ring .track { stroke: var(--divider-color); }
  .ring .left { stroke: var(--primary-color); }
  .ring span { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
    font-size: 30px; line-height: 1; }
  .texts { min-width: 0; overflow-wrap: anywhere; }
  .big { font-size: 18px; font-weight: 500; line-height: 1.3; }
  .small { font-size: 14px; line-height: 1.4; color: var(--secondary-text-color); }
  .result { padding: 16px 0 0; }
  .buttons { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; }
  .buttons button { flex: 1 1 120px; }
  .action { min-height: 48px; padding: 8px 16px; border: 1px solid var(--divider-color); border-radius: 24px;
    background: none; font-weight: 500; }
  .action.main { border-color: transparent; background: var(--primary-color);
    color: var(--text-primary-color, #fff); }
  .settings { margin-top: 24px; }
  .setting { display: flex; align-items: center; min-height: 48px; }
  .setting label { padding: 12px 0; cursor: pointer; }
  input[role=switch] { appearance: none; flex: none; position: relative; width: 44px; height: 24px; margin: 0 0 0 auto;
    border-radius: 12px; background: var(--disabled-color, #888); cursor: pointer; transition: background .15s; }
  input[role=switch]::after { content: ""; position: absolute; top: 3px; left: 3px; width: 18px; height: 18px;
    border-radius: 50%; background: #fff; transition: transform .15s; }
  input[role=switch]:checked { background: var(--primary-color); }
  input[role=switch]:checked::after { transform: translateX(20px); }
  .icon.stats { margin-inline: auto -8px; }
  .stat { display: flex; flex-direction: column; padding: 4px 0; }
  dialog { width: min(440px, calc(100vw - 32px)); max-height: calc(100vh - 32px); max-height: calc(100dvh - 32px);
    overflow: auto; padding: 24px; border: 0; border-radius: 24px;
    background: var(--card-background-color, #fff); color: var(--primary-text-color); }
  dialog::backdrop { background: rgba(0, 0, 0, .5); }
  dialog h2 { margin-bottom: 16px; }
  dialog p { margin: 0 0 12px; line-height: 1.5; }
  .moods { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .moods button { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 6px;
    min-height: 96px; padding: 12px 8px; border: 2px solid transparent; border-radius: 16px;
    background: var(--secondary-background-color); overflow-wrap: anywhere; line-height: 1.25; }
  .moods .emoji { font-size: 30px; line-height: 1; }
  .lengths { display: flex; flex-wrap: wrap; gap: 8px; }
  .lengths button { flex: 1 0 auto; min-height: 44px; padding: 8px 14px; border: 2px solid var(--divider-color);
    border-radius: 22px; background: none; }
  .moods [aria-checked=true], .lengths [aria-checked=true] { border-color: var(--primary-color); font-weight: 500; }
  .end { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 24px; }
  .end button { flex: 1 1 100px; }
  .end .wide { flex-basis: 100%; }
  .plain { min-height: 44px; padding: 8px 16px; border: 0; border-radius: 22px; background: none;
    color: var(--primary-color); font-weight: 500; }
  .plain.danger { color: var(--error-color, #db4437); }
  .error { margin: 16px 0 0; color: var(--error-color, #db4437); }
`;

const Base = globalThis.HTMLElement ?? class {};

export class FriskyCard extends Base {
  constructor() {
    super();
    this._view = undefined; // undefined: nothing received yet; null: integration is loading
    this._denied = false;
    this._attempt = 0;
    this._ready = () => this._subscribe();
  }

  setConfig(config) {
    this._config = config;
  }

  set hass(hass) {
    const before = this._hass;
    this._hass = hass;
    if (before?.connection !== hass.connection) this._connect();
    if (before?.language !== hass.language) this._loadTexts();
    else if (before.locale !== hass.locale) this._render();
  }

  set preview(value) {
    if (this._preview === value) return;
    this._preview = value;
    this._render();
  }

  connectedCallback() {
    this._timer = setInterval(() => this._tick(), REFRESH_MS);
    this._connect();
  }

  disconnectedCallback() {
    clearInterval(this._timer);
    this._disconnect();
  }

  getCardSize() {
    return 6;
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  static getStubConfig() {
    return {};
  }

  // --- data ------------------------------------------------------------------------------------

  _connect() {
    if (!this.isConnected || !this._hass) return;
    this._disconnect();
    this._connection = this._hass.connection;
    // After a restart of Home Assistant the command is missing for a moment. The connection's own
    // resubscribe would give up then, so the card does it itself.
    this._connection.addEventListener("ready", this._ready);
    this._subscribe();
  }

  _disconnect() {
    clearTimeout(this._retry);
    this._connection?.removeEventListener("ready", this._ready);
    this._connection = undefined;
    this._drop();
  }

  _drop() {
    this._token = undefined; // answers to an older subscription are ignored
    this._unsubscribe?.().catch(() => {});
    this._unsubscribe = undefined;
  }

  async _subscribe() {
    clearTimeout(this._retry);
    this._drop();
    const token = (this._token = {});
    try {
      const unsubscribe = await this._connection.subscribeMessage(
        (view) => {
          if (token === this._token) this._received(view);
        },
        { type: `${DOMAIN}/subscribe_own` },
        { resubscribe: false },
      );
      if (token !== this._token) {
        unsubscribe().catch(() => {});
        return;
      }
      this._unsubscribe = unsubscribe;
      this._attempt = 0;
    } catch (error) {
      if (token !== this._token) return;
      if (error?.code === "not_a_partner") {
        this._denied = true;
        this._view = undefined;
        this._render();
        return;
      }
      const seconds = RETRY_SECONDS[Math.min(this._attempt++, RETRY_SECONDS.length - 1)];
      this._retry = setTimeout(() => this._subscribe(), seconds * 1000);
    }
  }

  _received(view) {
    this._denied = false;
    this._view = view;
    this._render();
  }

  async _loadTexts() {
    const language = this._hass.language;
    const localize = await this._hass.loadBackendTranslation("common", DOMAIN);
    if (language !== this._hass.language) return;
    this._localize = localize ?? this._hass.localize;
    this._render();
  }

  _t(key, values) {
    return this._localize(`component.${DOMAIN}.common.card_${key}`, values);
  }

  _time(iso) {
    return formatTime(iso, Date.now(), this._hass.locale, this._hass.config.time_zone);
  }

  _minutes(minutes) {
    return formatMinutes(minutes, this._hass.locale.language);
  }

  /** Send a command; the new state arrives through the subscription. */
  async _send(message) {
    try {
      await this._hass.callWS(message);
      return null;
    } catch (error) {
      return error?.message || this._t("error");
    }
  }

  async _sendFromCard(message, control) {
    control.disabled = true;
    const error = await this._send(message);
    if (error === null) {
      control.disabled = false;
      return;
    }
    this._render(); // back to what is really set
    const detail = { message: error };
    this.dispatchEvent(new CustomEvent("hass-notification", { detail, bubbles: true, composed: true }));
  }

  // --- card ------------------------------------------------------------------------------------

  _setHidden(hidden) {
    if (this.hidden === hidden) return;
    this.hidden = hidden;
    // The dashboard then removes the empty space as well
    const detail = { value: !hidden };
    this.dispatchEvent(new CustomEvent("card-visibility-changed", { detail, bubbles: true, composed: true }));
  }

  _tick() {
    if (this._view?.mood) this._render();
  }

  _render() {
    if (!this._localize) return;
    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
      this._card = h("ha-card");
      this._dialogs = h("div");
      this.shadowRoot.append(h("style", {}, STYLE), this._card, this._dialogs);
    }
    this._setHidden(this._denied && !this._preview); // CARD-2
    if (this._denied) this._closeDialog();
    const focus = this.shadowRoot.activeElement?.dataset?.key;
    this._card.replaceChildren(...this._content());
    if (focus && !this._dialogs.contains(this.shadowRoot.activeElement)) {
      this._card.querySelector(`[data-key="${focus}"]`)?.focus();
    }
  }

  _content() {
    const header = h(
      "header",
      {},
      h("h2", {}, this._t("title")),
      iconButton("info", INFO, this._t("help"), () => this._openHelp()),
      this._view && iconButton("stats", BARS, this._t("statistics"), () => this._openStatistics()),
    );
    if (this._denied) return [header, h("div", { class: "small" }, this._t("only_partners"))];
    if (!this._view) return [header, h("div", { class: "small" }, this._t("loading"))];
    return [header, this._moodButton(), this._result(), ...this._settings()];
  }

  _moodButton() {
    const { mood, moods } = this._view;
    const now = Date.now();
    const known = mood && moods.find((item) => item.mood_id === mood.mood_id);
    const texts = mood
      ? [
          h("div", { class: "big" }, known?.name ?? mood.mood_id),
          h("div", { class: "small" }, this._t("left", { time: this._minutes(minutesLeft(mood, now)) })),
          h("div", { class: "small" }, this._t("until", { time: this._time(mood.expires_at) })),
        ]
      : [
          h("div", { class: "big" }, this._t("no_mood")),
          h("div", { class: "small" }, this._t("tap_to_choose")),
        ];
    return h(
      "button",
      { class: "mood", type: "button", "data-key": "mood", "aria-haspopup": "dialog", onclick: () => this._openMoods() },
      h("span", { class: "ring" }, ring(mood ? shareLeft(mood, now) : 0), h("span", { "aria-hidden": "true" }, mood ? (known?.emoji ?? "") : "+")),
      h("span", { class: "texts" }, ...texts),
    );
  }

  _result() {
    const view = this._view;
    const actions = resultActions(view).map((action) =>
      h(
        "button",
        {
          class: action === "decline" ? "action" : "action main",
          type: "button",
          "data-key": action,
          onclick: (event) => this._sendFromCard({ type: `${DOMAIN}/own_action`, action }, event.currentTarget),
        },
        this._t(action),
      ),
    );
    return h(
      "div",
      { class: "result", "aria-live": "polite" },
      h("div", { class: "big" }, this._t(resultKey(view))),
      view.outcome_since && h("div", { class: "small" }, this._t("since", { time: this._time(view.outcome_since) })),
      actions.length > 0 && h("div", { class: "buttons" }, ...actions),
    );
  }

  _settings() {
    const toggle = (key) => {
      const input = h("input", {
        type: "checkbox",
        role: "switch",
        id: key,
        "data-key": key,
        onchange: (event) => {
          const { currentTarget } = event;
          this._sendFromCard({ type: `${DOMAIN}/set_own_settings`, [key]: currentTarget.checked }, currentTarget);
        },
      });
      input.checked = this._view[key];
      const label = `${this._t(key)}: ${this._t("help")}`;
      return h(
        "div",
        { class: "setting" },
        h("label", { for: key }, this._t(key)),
        iconButton(`info-${key}`, INFO, label, () => this._explain(this._t(key), [`help_${key}`])),
        input,
      );
    };
    return [h("div", { class: "settings" }, toggle("show_mood"), toggle("count_matches"))];
  }

  // --- dialogs ---------------------------------------------------------------------------------

  _closeDialog() {
    this._dialogs.querySelector("dialog")?.close();
  }

  _show(title, ...content) {
    this._closeDialog();
    const dialog = h("dialog", { "aria-labelledby": "title" }, h("h2", { id: "title", tabindex: "-1", autofocus: true }, title), ...content);
    dialog.addEventListener("close", () => dialog.remove());
    dialog.addEventListener("click", (event) => {
      const box = dialog.getBoundingClientRect();
      const inside =
        event.clientX >= box.left && event.clientX <= box.right && event.clientY >= box.top && event.clientY <= box.bottom;
      if (event.target === dialog && !inside) dialog.close();
    });
    this._dialogs.replaceChildren(dialog);
    dialog.showModal();
    return dialog;
  }

  _explain(title, keys) {
    const close = h("button", { class: "plain", type: "button", onclick: () => this._closeDialog() }, this._t("close"));
    this._show(title, ...keys.map((key) => h("p", {}, this._t(key))), h("div", { class: "end" }, close));
  }

  _openHelp() {
    this._explain(this._t("title"), HELP.map((key) => `help_${key}`));
  }

  /** Numbers only exist while both count matches (STAT-19); otherwise say how to get them. */
  _openStatistics() {
    const { statistics } = this._view;
    const line = (key) =>
      h("div", { class: "stat" }, h("span", { class: "small" }, this._t(key)), h("span", {}, this._t("matches", { count: statistics[key].matches, accepted: statistics[key].accepted })));
    const close = h("button", { class: "plain", type: "button", onclick: () => this._closeDialog() }, this._t("close"));
    this._show(
      this._t("statistics"),
      ...(statistics ? [line("last_7_days"), line("last_30_days")] : [h("p", {}, this._t("help_count_matches"))]),
      h("div", { class: "end" }, close),
    );
  }

  /** Mood and length are only sent with "Done" (CARD-3). */
  _openMoods() {
    const view = this._view;
    let mood = view.mood?.mood_id;
    let length = view.default_duration;

    const choices = (label, className, items, isChosen, choose) => {
      const group = h("div", { class: className, role: "radiogroup", "aria-label": label });
      const mark = () => {
        [...group.children].forEach((button, index) => {
          button.setAttribute("aria-checked", String(isChosen(items[index].value)));
        });
      };
      group.append(
        ...items.map(({ value, content }) =>
          h("button", { type: "button", role: "radio", onclick: () => { choose(value); mark(); done.disabled = !mood; } }, ...content),
        ),
      );
      mark();
      return group;
    };

    const error = h("p", { class: "error", role: "alert", hidden: true });
    const send = async (message) => {
      const buttons = [...dialog.querySelectorAll("button")];
      buttons.forEach((button) => { button.disabled = true; });
      const problem = await this._send(message);
      if (problem === null) {
        dialog.close();
        return;
      }
      buttons.forEach((button) => { button.disabled = false; });
      error.textContent = problem;
      error.hidden = false;
    };
    const done = h("button", { class: "action main", type: "button", onclick: () => send(setMoodMessage(mood, length)) }, this._t("done"));
    done.disabled = !mood;
    const cancel = h("button", { class: "action", type: "button", onclick: () => dialog.close() }, this._t("cancel"));
    const clear = h("button", { class: "plain danger wide", type: "button", onclick: () => send(setMoodMessage(null)) }, this._t("clear"));

    const moods = view.moods.map((item) => ({
      value: item.mood_id,
      content: [item.emoji && h("span", { class: "emoji", "aria-hidden": "true" }, item.emoji), item.name],
    }));
    const lengths = view.durations.map((minutes) => ({ value: minutes, content: [this._minutes(minutes)] }));
    if (view.until_reset) {
      lengths.push({ value: "until_reset", content: [this._t("until", { time: this._time(view.until_reset) })] });
    }
    const dialog = this._show(
      this._t("choose_mood"),
      choices(this._t("choose_mood"), "moods", moods, (value) => value === mood, (value) => { mood = value; }),
      h("h3", {}, this._t("how_long")),
      choices(this._t("how_long"), "lengths", lengths, (value) => value === length, (value) => { length = value; }),
      error,
      h("div", { class: "end" }, cancel, done, view.mood && clear),
    );
  }
}

if (globalThis.customElements && !customElements.get(ELEMENT)) {
  customElements.define(ELEMENT, FriskyCard);
  window.customCards = window.customCards || [];
  // The card picker offers no translations for these two texts.
  window.customCards.push({
    type: ELEMENT,
    name: "Frisky",
    description: "Your own mood, the result and your settings. Only the two partners see it.",
    documentationURL: "https://github.com/tooltonix/ha-frisky#dashboard-card",
  });
}
