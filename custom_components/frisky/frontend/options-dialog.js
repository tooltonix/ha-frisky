// A way back in the options dialog (CFG-12, ADR-0012).
//
// Home Assistant shows only a close button there. On the pages below the overview, this script puts a back
// button in its place, for this integration only. If the dialog is ever built differently, nothing happens
// and the close button stays.

const DOMAIN = "frisky";
const OVERVIEW = "init";
const PARENTS = {
  mood_edit: "moods",
  mood_rules: "moods",
  quiet_hours_partner_a: "quiet_hours",
  quiet_hours_partner_b: "quiet_hours",
};
const CLOSE = 'ha-icon-button[data-dialog="close"], ha-icon-button[dialogAction="close"]';
const CHEVRON = "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z";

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
    } catch (error) {
      console.warn("Frisky: no back button", error);
    }
  };
});
