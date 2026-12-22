// A way back and our own help in the options dialog (CFG-12, CFG-14, ADR-0012).
//
// Home Assistant shows only a close button there. On the pages below the overview, this script puts a back
// button in its place, for this integration only. If the dialog is ever built differently, nothing happens
// and the close button stays. The question mark shows a text of ours instead of leaving for the website.
// The page of the moods gets a tab for each mood (CFG-17); without it, the moods stand one below the other.

const DOMAIN = "frisky";
const OVERVIEW = "init";
const CLOSE = 'ha-icon-button[data-dialog="close"], ha-icon-button[dialogAction="close"]';
const CHEVRON = "M15.41,16.58L10.83,12L15.41,7.41L14,6L8,12L14,18L15.41,16.58Z";

const CROSS = "M19 6.41 17.59 5 12 10.59 6.41 5 5 6.41 10.59 12 5 17.59 6.41 19 12 13.41 17.59 19 19 17.59 13.41 12z";

/** Only pages of our options below the overview; not the setup, whose handler is the domain. */
export function hasWayBack(params, step) {
  return (
    params?.domain === DOMAIN &&
    ["form", "menu"].includes(step?.type) &&
    step.handler !== DOMAIN &&
    step.step_id !== OVERVIEW
  );
}

/** Every page is saved on its own and one level below the overview, so a fresh flow is the way back. */
export async function openOverview(flowConfig, hass, step) {
  const next = await flowConfig.createFlow(hass, step.handler);
  Promise.resolve(flowConfig.deleteFlow(hass, step.flow_id)).catch(() => {});
  return next;
}

/** Pages of the setup and of the options have a help text (CFG-14). */
export const hasHelp = (params, step) =>
  ["form", "menu"].includes(step?.type) && (step.handler === DOMAIN || params?.domain === DOMAIN);

/** Both partners have the same page, and the setup asks for the same things twice. */
export function helpKey(step) {
  const page = step.handler === DOMAIN ? "setup" : step.step_id;
  return `component.${DOMAIN}.common.options_help_${page}`;
}

/** One tab for each mood and a plus for a new one, or null on every other page (CFG-17). */
export function moodTabs(params, step) {
  if (!hasWayBack(params, step) || step.type !== "form" || step.step_id !== "moods") return null;
  return step.data_schema.map(({ name }) => ({ name, label: step.description_placeholders?.[name] || "+" }));
}

/** The tab with a problem, else the one that was open before, else the first one. */
export function openTab(tabs, step, before) {
  const names = tabs.map(({ name }) => name);
  const isRefused = Object.keys(step.errors ?? {}).length > 0;
  return [step.description_placeholders?.problem, isRefused && before].find((name) => names.includes(name)) ?? names[0];
}

const TABS_STYLE = `
  .frisky-tabs { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 16px; }
  .frisky-tabs button { min-width: 44px; min-height: 40px; max-width: 100%; padding: 6px 14px; border: 1px solid var(--divider-color);
    border-radius: 20px; background: none; color: var(--primary-text-color); font: inherit; overflow-wrap: anywhere; cursor: pointer; }
  .frisky-tabs button[aria-selected=true] { border-color: var(--primary-color); box-shadow: inset 0 0 0 1px var(--primary-color);
    font-weight: 500; }
  .frisky-tabs button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
`;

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
    const stepPromise = openOverview(dialog._params.flowConfig, dialog.hass, step);
    dialog.dispatchEvent(new CustomEvent("flow-update", { detail: { stepPromise } }));
  });
  return button;
}

function showTab(dialog, bar, sections, name) {
  dialog.friskyTab = name;
  for (const button of bar.querySelectorAll("button")) {
    const chosen = button.dataset.name === name;
    button.setAttribute("aria-selected", String(chosen));
    button.tabIndex = chosen ? 0 : -1;
  }
  for (const section of sections) section.toggleAttribute("frisky-hidden", section.schema.name !== name);
}

function tabBar(dialog, tabs, sections) {
  const bar = document.createElement("div");
  bar.className = "frisky-tabs";
  bar.setAttribute("role", "tablist");
  const style = document.createElement("style");
  style.textContent = TABS_STYLE;
  const buttons = tabs.map(({ name, label }, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.name = name;
    button.setAttribute("role", "tab");
    button.textContent = label;
    if (label === "+") button.title = button.ariaLabel = sections[index].computeLabel?.(sections[index].schema) ?? label;
    button.addEventListener("click", () => showTab(dialog, bar, sections, name));
    return button;
  });
  bar.addEventListener("keydown", (event) => {
    const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!move) return;
    event.preventDefault();
    const next = buttons.at((buttons.indexOf(event.target) + move) % buttons.length);
    next.click();
    next.focus();
  });
  bar.append(style, ...buttons);
  return bar;
}

function addStyle(root, css) {
  if (root.querySelector(".frisky-style")) return;
  const style = document.createElement("style");
  style.className = "frisky-style";
  style.textContent = css;
  root.append(style);
}

function prepareSection(section) {
  // The element sets its own display with !important, which only a rule inside of it can override
  addStyle(section.shadowRoot, ":host([frisky-hidden]) { display: none !important; }");
  // The name is on the tab, so the title that folds the part away is not needed
  addStyle(section.shadowRoot.querySelector("ha-expansion-panel").shadowRoot, ".top { display: none !important; }");
}

function decorateTabs(dialog, tries = 60) {
  const step = dialog._step;
  const tabs = moodTabs(dialog._params, step);
  if (!tabs || dialog.friskyTabsOf === step) return;
  const root = dialog.shadowRoot?.querySelector("step-flow-form")?.shadowRoot;
  const form = root?.querySelector("ha-form");
  const sections = [...(form?.shadowRoot?.querySelectorAll("ha-form-expandable") ?? [])];
  const isDrawn = (section) => section.shadowRoot?.querySelector("ha-expansion-panel")?.shadowRoot;
  if (sections.length !== tabs.length || !sections.every(isDrawn)) {
    // The form is drawn after the dialog
    if (tries > 0) requestAnimationFrame(() => decorateTabs(dialog, tries - 1));
    return;
  }
  dialog.friskyTabsOf = step;
  root.querySelector(".frisky-tabs")?.remove();
  const bar = tabBar(dialog, tabs, sections);
  form.before(bar);
  sections.forEach(prepareSection);
  showTab(dialog, bar, sections, openTab(tabs, step, dialog.friskyTab));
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
      decorateTabs(this);
    } catch (error) {
      console.warn("Frisky: options dialog unchanged", error);
    }
  };
});
