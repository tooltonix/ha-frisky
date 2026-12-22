// A way back and our own help in the options dialog (CFG-12, CFG-14, ADR-0012).
//
// Home Assistant shows only a close button there. On the pages below the overview, this script puts a back
// button in its place, for this integration only. If the dialog is ever built differently, nothing happens
// and the close button stays. The question mark shows a text of ours instead of leaving for the website.

const DOMAIN = "frisky";
const OVERVIEW = "init";
const PARENTS = {
  mood: "moods",
  mood_edit: "moods",
  mood_delete: "moods",
  notification_settings: "notifications",
  notification_messages: "notifications",
  quiet_hours_partner_a: "quiet_hours",
  quiet_hours_partner_b: "quiet_hours",
};
const CLOSE = 'ha-icon-button[data-dialog="close"], ha-icon-button[dialogAction="close"]';
const CHEVRON = "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z";

const CROSS = "M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z";

export const parentStep = (stepId) => PARENTS[stepId] ?? OVERVIEW;

/** Only pages of our options below the overview; not the setup, whose handler is the domain. */
export function hasWayBack(params, step) {
  return (
    params?.domain === DOMAIN &&
    ["form", "menu"].includes(step?.type) &&
    step.handler !== DOMAIN &&
    step.step_id !== OVERVIEW
  );
}

/** Every page is saved on its own, so a fresh flow at the right page is the way back. */
export async function openParent(flowConfig, hass, step) {
  const target = parentStep(step.step_id);
  let next = await flowConfig.createFlow(hass, step.handler);
  if (target !== OVERVIEW) {
    next = await flowConfig.handleFlowStep(hass, next.flow_id, { next_step_id: target });
  }
  Promise.resolve(flowConfig.deleteFlow(hass, step.flow_id)).catch(() => {});
  return next;
}

/** Pages of the setup and of the options have a help text (CFG-14). */
export const hasHelp = (params, step) =>
  ["form", "menu"].includes(step?.type) && (step.handler === DOMAIN || params?.domain === DOMAIN);

/** Both partners have the same page, and the setup asks for the same things twice. */
export function helpKey(step) {
  const page = step.handler === DOMAIN ? "setup" : step.step_id.replace(/_partner_[ab]$/, "");
  return `component.${DOMAIN}.common.options_help_${page}`;
}

const HELP_STYLE = `
  .frisky-help { box-sizing: border-box; width: min(440px, calc(100vw - 32px)); max-height: calc(100dvh - 56px); overflow: auto;
    margin: max(40px, env(safe-area-inset-top)) auto auto; padding: 24px; border: 0; border-radius: 24px;
    background: var(--card-background-color, #fff); color: var(--primary-text-color); font-family: inherit; }
  .frisky-help::backdrop { background: rgba(0, 0, 0, .5); }
  .frisky-help header { display: flex; align-items: center; gap: 8px; margin: -12px 0 12px; margin-inline-end: -12px; }
  .frisky-help h2 { flex: 1; min-width: 0; margin: 0; font-size: 20px; font-weight: 500; overflow-wrap: anywhere; outline: none; }
  .frisky-help p { margin: 0 0 12px; line-height: 1.5; }
  .frisky-help button { flex: none; width: 40px; height: 40px; padding: 8px; border: 0; border-radius: 50%;
    background: none; color: var(--secondary-text-color); cursor: pointer; }
  .frisky-help svg { display: block; width: 24px; height: 24px; fill: currentColor; }
`;

export async function openHelp(dialog) {
  const localize = await dialog.hass.loadBackendTranslation("common", DOMAIN);
  const text = localize(helpKey(dialog._step));
  if (!text) return;
  const help = document.createElement("dialog");
  help.className = "frisky-help";
  help.innerHTML = `<style>${HELP_STYLE}</style><header><h2 tabindex="-1" autofocus></h2><button type="button">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="${CROSS}"/></svg></button></header>`;
  help.querySelector("h2").textContent = dialog.shadowRoot.querySelector('[slot="headerTitle"]')?.textContent.trim() || "Frisky";
  for (const paragraph of text.split("\n\n")) {
    const p = document.createElement("p");
    p.textContent = paragraph;
    help.append(p);
  }
  const close = help.querySelector("button");
  close.ariaLabel = dialog.hass.localize("ui.common.close");
  close.addEventListener("click", () => help.close());
  help.addEventListener("click", (event) => event.target === help && event.detail && !inside(help, event) && help.close());
  // Escape closes only the help, not the options below it
  const onKey = (event) => {
    if (event.key !== "Escape") return;
    event.preventDefault();
    event.stopImmediatePropagation();
    help.close();
  };
  window.addEventListener("keydown", onKey, true);
  help.addEventListener("close", () => {
    window.removeEventListener("keydown", onKey, true);
    help.remove();
  });
  document.body.append(help);
  help.showModal();
}

function inside(element, { clientX, clientY }) {
  const box = element.getBoundingClientRect();
  return clientX >= box.left && clientX <= box.right && clientY >= box.top && clientY <= box.bottom;
}

function decorateHelp(dialog) {
  const link = dialog.shadowRoot?.querySelector("a.help");
  if (!link || !hasHelp(dialog._params, dialog._step)) return;
  link.removeAttribute("href");
  link.style.cursor = "pointer";
  if (link.friskyHelp) return;
  link.friskyHelp = true;
  link.addEventListener("click", (event) => {
    if (!hasHelp(dialog._params, dialog._step)) return;
    event.preventDefault();
    openHelp(dialog).catch((error) => console.warn("Frisky: no help", error));
  });
}

function backButton(dialog) {
  const known = customElements.get("ha-icon-button-prev");
  const button = document.createElement(known ? "ha-icon-button-prev" : "ha-icon-button");
  if (!known) button.path = CHEVRON;
  button.className = "frisky-back";
  button.addEventListener("click", (event) => {
    event.stopPropagation();
    const step = dialog._step;
    if (!hasWayBack(dialog._params, step) || button.disabled) return;
    button.disabled = true;
    const stepPromise = openParent(dialog._params.flowConfig, dialog.hass, step);
    dialog.dispatchEvent(new CustomEvent("flow-update", { detail: { stepPromise } }));
  });
  return button;
}

export function decorate(dialog) {
  const close = dialog.shadowRoot?.querySelector(CLOSE);
  if (!close) return;
  let back = dialog.shadowRoot.querySelector(".frisky-back");
  const wanted = hasWayBack(dialog._params, dialog._step);
  if (wanted && !back) {
    back = backButton(dialog);
    if (close.slot) back.slot = close.slot;
    close.before(back);
  }
  if (!back) return;
  back.hass = dialog.hass;
  back.label = dialog.hass.localize("ui.common.back");
  back.disabled = false;
  back.style.display = wanted ? "" : "none";
  close.style.display = wanted ? "none" : "";
}

globalThis.customElements?.whenDefined("dialog-data-entry-flow").then((Dialog) => {
  const { updated } = Dialog.prototype;
  Dialog.prototype.updated = function (...args) {
    updated?.apply(this, args);
    try {
      decorate(this);
      decorateHelp(this);
    } catch (error) {
      console.warn("Frisky: options dialog unchanged", error);
    }
  };
});
