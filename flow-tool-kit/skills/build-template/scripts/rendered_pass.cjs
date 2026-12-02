#!/usr/bin/env node
// rendered.py's reader, inside sf-guest-audit's guest_pass.cjs: node rendered_pass.cjs <guest_pass.cjs> <pass.json> <screens.json>
const fs = require('fs');
const path = require('path');

// Every request that would save is refused: the form's upsert flow, a record or file through UI API, Aura or Apex
const WRITES = /Form_Submission_Upsert|ACTION\$(create(?!LogRecord)|update|delete|save|insert|upsert)|"method":"(save|insert|upsert|update|delete|create)/i;
const OTHER = 'Guest Check';

// Runs in the page: every field, choice, button and message a person sees, through open shadow roots
function read(stage) {
  const clean = (text) => String(text || '').replace(/\s+/g, ' ').trim();
  const shown = (el) => el.checkVisibility({ checkVisibilityCSS: true });
  const kids = (node) => [...(node.shadowRoot ? node.shadowRoot.childNodes : []), ...node.childNodes];
  const walk = (node, visit) => { for (const kid of kids(node)) if (kid.nodeType === 1 && visit(kid) !== false) walk(kid, visit); };
  const all = (node, test) => { const found = []; walk(node, (kid) => { if (test(kid)) found.push(kid); }); return found; };
  const words = (node) => {
    const out = [];
    const take = (el) => {
      for (const kid of kids(el)) {
        if (kid.nodeType === 3) { if (clean(kid.textContent)) out.push(clean(kid.textContent)); }
        else if (kid.nodeType === 1 && !/^(STYLE|SCRIPT)$/.test(kid.tagName)
          && (kid.tagName === 'SLOT' || getComputedStyle(kid).display === 'contents' || shown(kid))) take(kid);
      }
    };
    take(node);
    return out;
  };
  const said = (node) => clean(words(node).filter((word) => word !== '*').join(' '));
  const roots = all(document.body, (el) => /-form-template$/i.test(el.tagName));
  const root = roots[0] || document.body;
  if (stage) { // stages mode: press this stage's own button on the overview
    let found = false;
    let button = null;
    walk(root, (el) => {
      if (button) return false;
      if (el.classList.contains('stage-header')) found = said(el).includes(stage);
      if (found && el.classList.contains('stage-action-button')) button = all(el, (kid) => kid.tagName === 'BUTTON')[0] || el;
      return true;
    });
    if (button) button.click();
    return Boolean(button);
  }
  const label = (field) => {
    const own = all(field, (el) => /FLOW-FORM-FIELD-LABEL$/.test(el.tagName) && shown(el))[0]
      || all(field, (el) => /^(LEGEND|LABEL)$/.test(el.tagName) && shown(el))[0];
    return own ? said(own) : '';
  };
  const choice = (input, field) => {
    const named = input.id ? all(field, (el) => el.tagName === 'LABEL' && el.htmlFor === input.id)[0] : null;
    return { value: input.value, label: said(named || input.closest('label') || input.parentElement), checked: input.checked };
  };
  const fields = [];
  const addresses = [];
  walk(root, (el) => {
    if (/FLOW-FORM-FIELD-ADDRESS$/.test(el.tagName)) {
      if (shown(el) && el.getBoundingClientRect().height > 0) addresses.push(said(el));
      return false;
    }
    if (!el.hasAttribute('data-field-name') || !/FLOW-FORM-FIELD$/.test(el.tagName)) return true;
    if (!shown(el) || el.getBoundingClientRect().height < 1) return false;
    const inputs = [];
    walk(el, (kid) => {
      if (kid.tagName === 'LIGHTNING-INPUT-FIELD' && !shown(kid)) return false; // the hidden standard input behind a custom one
      if (/^(INPUT|TEXTAREA|SELECT)$/.test(kid.tagName) && kid.type !== 'hidden' && (shown(kid) || /^(radio|checkbox)$/.test(kid.type))) inputs.push(kid);
      return true;
    });
    const picks = inputs.filter((input) => /^(radio|checkbox)$/.test(input.type));
    const combo = all(el, (kid) => kid.tagName === 'BUTTON' && kid.getAttribute('role') === 'combobox' && shown(kid))[0];
    const lists = combo ? [] : all(el, (kid) => kid.getAttribute('role') === 'listbox' && shown(kid)); // a dual listbox: offered, chosen
    const items = (list) => all(list, (kid) => kid.getAttribute('role') === 'option').map((kid) => ({ value: kid.getAttribute('data-value') || '', label: said(kid) }));
    fields.push({ name: el.getAttribute('data-field-name'), label: label(el), text: said(el), choices: picks.map((input) => choice(input, el)),
      combo: combo ? said(combo) : null, offered: lists[0] ? items(lists[0]) : null, chosen: lists[1] ? items(lists[1]) : [], kinds: inputs.map((input) => input.type), file: inputs.some((input) => input.type === 'file'),
      value: inputs.filter((input) => !picks.includes(input) && input.type !== 'file').map((input) => input.value).filter(Boolean).join(' '),
      required: all(el, (kid) => kid.tagName === 'ABBR' && shown(kid)).length > 0 });
    return false;
  });
  // Each heading's words, their color and what is really behind them. null: a picture or a see-through color, not measured
  const up = (el) => el.assignedSlot || el.parentElement || (el.getRootNode() || {}).host || null;
  const behind = (el) => {
    for (let at = el; at; at = up(at)) {
      const style = getComputedStyle(at);
      if (style.backgroundImage && style.backgroundImage !== 'none') return null;
      const parts = (style.backgroundColor.match(/[\d.]+/g) || []).map(Number);
      if (parts.length > 3 && parts[3] === 0) continue;
      return parts.length > 3 && parts[3] < 1 ? null : style.backgroundColor;
    }
    return 'rgb(255, 255, 255)';
  };
  const HEADING = /(^|\s)(ftk-heading-leading|ftk-heading-subtitle|hero-header__title|title-on-border__legend|title-on-border__subtitle|divider-label)(\s|$)/;
  const headings = all(root, (el) => HEADING.test(el.getAttribute('class') || '') && shown(el) && said(el)).map((el) => {
    const style = getComputedStyle(el);
    return { text: said(el), color: style.color, behind: behind(el), size: parseFloat(style.fontSize), weight: parseInt(style.fontWeight, 10) || 400 };
  });
  return { drawn: roots.length > 0, fields, addresses, text: words(root), headings,
    headers: all(root, (el) => el.getAttribute('role') === 'columnheader').map((el) => el.getAttribute('aria-label') || said(el)).filter(Boolean),
    page: all(root, (el) => /FORM-TEMPLATE-PAGE$/.test(el.tagName) && shown(el)).length > 0,
    stages: all(root, (el) => /FORM-TEMPLATE-STAGES$/.test(el.tagName) && shown(el)).length > 0,
    boxes: all(root, (el) => /DISPLAY-ILLUSTRATION$/.test(el.tagName) && shown(el)).map(said),
    errors: all(root, (el) => /slds-form-element__help|slds-theme_error|slds-text-color_error/.test(el.getAttribute('class') || '') && shown(el)).map(said).filter(Boolean) };
}

const NOTHING = { drawn: false, page: false, stages: false, fields: [], addresses: [], headers: [], boxes: [], errors: [], text: [] };
const bare = (name) => String(name).replace(/^(\*__|FlowToolKit__)/, '');
const look = (page) => page.evaluate(read).catch(() => NOTHING);
const signature = (now) => JSON.stringify(now.fields.map((f) => [f.name, f.label])) + now.text.slice(0, 12).join('|');
const host = (page, name) => page.locator(`[data-field-name="${name}"]:not(lightning-input-field)`).filter({ visible: true }).first();

async function ready(page) {
  let now = await look(page);
  for (let i = 0; i < 20 && !(now.page || now.stages || now.boxes.length); i++) { await page.waitForTimeout(1000); now = await look(page); }
  for (let i = 0; i < 12; i++) { // sections draw one after another: wait until two looks agree
    await page.waitForTimeout(800);
    const next = await look(page);
    const same = JSON.stringify(now) === JSON.stringify(next);
    now = next;
    if (same) break;
  }
  return now;
}

const rows = (page, name) => host(page, name).locator('[role=option]');
const texts = (found) => found.evaluateAll((els) => els.map((el) => ({
  value: el.getAttribute('data-value') || '', label: (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim() })));

async function open(page, name) {
  await host(page, name).locator('button[role=combobox]').filter({ visible: true }).first().click({ timeout: 4000 });
  await page.waitForTimeout(400);
}

// A dropdown draws its options only while it is open; each is opened once
async function list(page, now, known) {
  for (const field of now.fields.filter((f) => f.combo !== null)) {
    if (!known.has(field.name)) {
      try { await open(page, field.name); known.set(field.name, await texts(rows(page, field.name))); } catch (error) { known.set(field.name, null); }
      await page.keyboard.press('Escape');
      await page.waitForTimeout(200);
    }
    field.options = known.get(field.name);
  }
  return now;
}

async function answer(page, field, wanted) {
  const values = (Array.isArray(wanted) ? wanted : [wanted]).filter((v) => v !== null && v !== false).map(String);
  const match = (item) => values.includes(item.value) || values.includes(item.label)
    || (wanted === true && /^(true|yes)$/i.test(item.value)) || (wanted === false && /^(false|no)$/i.test(item.value));
  if (field.choices.length) {
    const single = field.choices.length === 1 && field.kinds[0] === 'checkbox';
    for (const [at, item] of field.choices.entries()) {
      const on = single && typeof wanted === 'boolean' ? wanted : match(item);
      if (on === item.checked || (!on && field.kinds[at] === 'radio')) continue;
      await host(page, field.name).locator('input[type=radio], input[type=checkbox]').nth(at).evaluate((el) => el.click());
      await page.waitForTimeout(150);
    }
    if (values.length && !single && !field.choices.some(match)) throw new Error('not one of its choices');
  } else if (field.combo !== null) {
    await open(page, field.name);
    const at = (await texts(rows(page, field.name))).findIndex((item) => (values.length ? match(item) : !item.value));
    if (at >= 0) await rows(page, field.name).nth(at).click({ timeout: 4000 }); else await page.keyboard.press('Escape');
    if (at < 0 && values.length) throw new Error('not one of its choices');
  } else if (field.offered) {
    for (const item of field.offered.filter(match)) {
      await host(page, field.name).locator('[role=option]').filter({ hasText: item.label }).first().click({ timeout: 4000 });
      await host(page, field.name).locator('lightning-button-icon button').first().click({ timeout: 4000 });
    }
  } else {
    const input = host(page, field.name).locator('input:not([type=hidden]), textarea').filter({ visible: true }).first();
    await input.fill(values[0] === 'true' ? OTHER : values[0] || '', { timeout: 4000 });
    await input.press('Tab');
  }
}

function fake(field) {
  const name = `${field.name} ${field.label}`;
  if (field.kinds.includes('email') || /email/i.test(name)) return 'guest.check@example.com';
  if (field.kinds.includes('tel') || /phone|mobile|\bcell\b/i.test(name)) return '555-010-0100';
  if (field.kinds.includes('number') || /Amount|Number|Quantity|Income|Currency/i.test(field.name)) return '12';
  if (/birth|date/i.test(name)) return 'Jan 1, 2000';
  return /time/i.test(name) ? '9:00 AM' : OTHER;
}

// What the person must answer to move on. Nothing is kept: the form is never submitted
async function fillRequired(page, now, cannot) {
  for (const field of now.fields.filter((f) => f.required)) {
    try {
      const first = (field.options || []).find((o) => o.value);
      if (field.choices.length) {
        if (!field.choices.some((c) => c.checked)) await answer(page, field, field.choices.length === 1 ? true : field.choices[0].value);
      } else if (field.combo !== null) {
        if (first && !field.options.some((o) => o.value && o.label === field.combo)) await answer(page, field, first.value);
      } else if (field.offered) {
        if (field.offered.length && !field.chosen.length) await answer(page, field, [field.offered[0].value]);
      } else if (field.kinds.length) {
        if (!field.value && !field.file) await answer(page, field, fake(field));
      } else {
        const box = await host(page, field.name).locator('canvas').first().boundingBox({ timeout: 1000 }).catch(() => null);
        if (box) { // a signature pad
          await page.mouse.move(box.x + 20, box.y + 20);
          await page.mouse.down();
          await page.mouse.move(box.x + 90, box.y + 45, { steps: 5 });
          await page.mouse.up();
        }
      }
    } catch (error) { cannot.push(field.label || field.name); }
  }
  for (const input of await page.locator('lightning-input-address input, lightning-input-address textarea').all()) {
    try {
      if (!(await input.isVisible()) || !(await input.isEditable()) || (await input.inputValue())) continue;
      if ((await input.getAttribute('role')) !== 'combobox') await input.fill('12345', { timeout: 2000 });
    } catch (error) { /* a part that will not take a value is skipped */ }
  }
}

// One pass over the form, screen by screen; what it returns stops the pass
function reader(form) {
  const known = new Map();
  let before = null;
  return async (page, _form, result, at) => {
    result.screens = result.screens || [];
    result.cannot = result.cannot || [];
    let now = await ready(page);
    if (form.open && now.stages) { // opening a stage from the overview saves nothing
      await page.evaluate(read, form.open);
      await page.waitForTimeout(1500);
      now = await ready(page);
      if (now.stages) return `the stage ${form.open} did not open`;
    }
    if (at > 0 && signature(now) === before) {
      return `the form did not move on from this page${now.errors.length ? ` (${[...new Set(now.errors)].slice(0, 3).join('; ')})` : ''}`;
    }
    const keep = (when) => result.screens.push({ at, when, ...now });
    await list(page, now, known);
    keep('opened');
    if (form.readOnly) return null;
    const answered = new Set();
    for (let more = true; more;) { // an answer can show the next question a rule reads
      more = false;
      for (const field of now.fields) {
        const key = Object.keys(form.answers || {}).find((name) => bare(name) === bare(field.name));
        if (!key || answered.has(field.name)) continue;
        answered.add(field.name);
        more = true;
        try { await answer(page, field, form.answers[key]); } catch (error) { result.cannot.push(field.label || field.name); }
      }
      if (more) { await page.waitForTimeout(700); now = await list(page, await ready(page), known); }
    }
    keep('answered');
    if (at < form.advance) {
      await fillRequired(page, now, result.cannot);
      await page.waitForTimeout(700);
      now = await list(page, await look(page), known);
      keep('filled');
      before = signature(now);
    }
    return null;
  };
}

async function main([passFile, planFile, outFile]) {
  const pass = require(path.resolve(passFile));
  const plan = JSON.parse(fs.readFileSync(planFile, 'utf8'));
  const browser = await pass.launch();
  const started = Date.now();
  const out = { forms: [] };
  const queue = plan.forms.map((form, index) => ({ form, index }));
  const worker = async () => {
    for (let job = queue.shift(); job; job = queue.shift()) {
      const { form } = job;
      const entry = { name: form.name, url: form.url, open: form.open || null, read_only: Boolean(form.readOnly), screens: [], cannot: [], refused: 0, stopped: null };
      out.forms[job.index] = entry;
      if (Date.now() - started > plan.seconds * 1000) { entry.stopped = 'the time for the check ran out'; continue; }
      const route = (context) => context.route('**/*', (taken) => {
        const request = taken.request();
        let sent = request.postData() || '';
        try { sent = decodeURIComponent(sent.replace(/\+/g, ' ')); } catch (error) { /* not form-encoded: read it as it is */ }
        const saves = request.method() === 'POST' ? /ui-api\/records/.test(request.url()) || WRITES.test(sent) : /^(PUT|PATCH|DELETE)$/.test(request.method());
        if (!saves) return taken.fallback();
        entry.refused++;
        return taken.abort();
      });
      try {
        const capture = await pass.runPass({ authorized: true, sandbox: true, forms: [{ ...form, submit: false, fill: false }] },
          { route, onScreen: reader(form), launch: async () => ({ newContext: (options) => browser.newContext(options), close: async () => {} }) });
        const { screens, cannot, stopped, responses } = capture.forms[0];
        const invalid = responses.flatMap((r) => r.body.match(/Form Name is Not Valid[^"\\]{0,120}/g) || []);
        Object.assign(entry, { screens: screens || [], cannot: cannot || [], stopped, invalid: [...new Set(invalid)],
          status: (responses.find((r) => r.kind === 'document') || {}).status || null });
      } catch (error) { entry.stopped = `the pass failed: ${String(error.message || error).slice(0, 200)}`; }
    }
  };
  await Promise.all(Array.from({ length: Math.min(4, queue.length) }, worker));
  await browser.close();
  fs.writeFileSync(outFile, JSON.stringify(out, null, 1));
}

if (require.main === module) {
  main(process.argv.slice(2)).catch((error) => { console.error(String(error.message || error)); process.exit(2); });
}

module.exports = { read, reader, WRITES };
