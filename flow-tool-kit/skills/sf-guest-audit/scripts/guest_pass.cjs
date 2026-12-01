#!/usr/bin/env node
// Live guest pass, logged out: node guest_pass.cjs --plan guest-pass.json --out <folder> [--allow-submit] (references/live-pass.md).
const fs = require('fs');
const os = require('os');
const path = require('path');

// Find Playwright and a headless Chromium on any computer or cloud session (Linux, macOS, Windows).
// Install once: npx -y playwright@1.47.2 install chromium   (on Claude Code on the web, allow the npm registry first)

function loadPlaywright() {
  for (const name of ['playwright', 'playwright-core']) {
    try { return require(name); } catch (e) { /* next */ }
  }
  const cache = path.join(os.homedir(), '.npm', '_npx');
  for (const dir of fs.existsSync(cache) ? fs.readdirSync(cache) : []) {
    for (const name of ['playwright', 'playwright-core']) {
      const candidate = path.join(cache, dir, 'node_modules', name);
      if (fs.existsSync(path.join(candidate, 'package.json'))) return require(candidate);
    }
  }
  throw new Error('Playwright not found: run `npx -y playwright@1.47.2 install chromium` once');
}

function cachedShell() {
  const bases = [process.env.PLAYWRIGHT_BROWSERS_PATH, path.join(os.homedir(), '.cache', 'ms-playwright'),
    path.join(os.homedir(), 'Library', 'Caches', 'ms-playwright'), path.join(os.homedir(), 'AppData', 'Local', 'ms-playwright')].filter(Boolean);
  for (const base of bases) {
    for (const dir of (fs.existsSync(base) ? fs.readdirSync(base) : []).filter((d) => d.startsWith('chromium')).sort().reverse()) {
      for (const sub of fs.readdirSync(path.join(base, dir))) {
        for (const exe of ['chrome-headless-shell', 'chrome-headless-shell.exe', 'chrome', 'chrome.exe']) {
          const file = path.join(base, dir, sub, exe);
          if (fs.existsSync(file)) return file;
        }
      }
    }
  }
  throw new Error('No Chromium for Playwright: run `npx -y playwright@1.47.2 install chromium` once');
}

async function launch() {
  const { chromium } = loadPlaywright();
  return chromium.launch({ headless: true }).catch(() => chromium.launch({ headless: true, executablePath: cachedShell() }));
}


const DATA_PATH = /\/aura|\/sfsites\/|\/webruntime\/|\/services\/data\/|\/ui-api\/|\/apexrest\/|graphql/i;
const SF_HOST = /(?:\.force\.com|\.salesforce\.com|\.site\.com|\.salesforce-sites\.com)$/i;
const BOT_FRAME = /recaptcha|hcaptcha|challenges\.cloudflare\.com|turnstile|arkoselabs|funcaptcha/i;
const LOGIN_PATH = /\/login(\/|$|\?)|\/secur\/|CommunitiesLogin/i;
const NEXT = /^(next|next page|continue|save (and|&) continue)$/i;
const SUBMIT = /submit|finish|done|pay|donate|register|sign ?up|send|complete|confirm|apply|enrol/i;
const PAYMENT = /card|cvv|cvc|expir|iban|routing|account.?number|cc-/i;
const MAX_BODY = 5 * 1024 * 1024;
// Invented, and kept recognisable: BT_ wherever text allows it, and the one fake address no one receives mail at.
const FAKE = {
  email: 'ftk.test.recipient@example.org', url: 'https://example.org', marker: 'BT_Guest Check',
  textarea: 'BT_ test entry from a guest exposure check. Please delete.', digits: '5555550100', postal: '12345',
};

function readPlan(argv) {
  const args = { forms: [] };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--plan') args.plan = argv[++i];
    else if (argv[i] === '--out') args.out = argv[++i];
    else if (argv[i] === '--allow-submit') args.allowSubmit = true;
  }
  if (!args.plan || !args.out) throw new Error('Usage: node guest_pass.cjs --plan guest-pass.json --out <folder> [--allow-submit]');
  const plan = JSON.parse(fs.readFileSync(args.plan, 'utf8'));
  return { plan, out: args.out, allowSubmit: !!args.allowSubmit };
}

function expand(plan) {
  if (plan.authorized !== true) {
    throw new Error('the plan must say "authorized": true: run this only against a site you are authorized to test for your client');
  }
  const forms = [];
  for (const form of plan.forms || []) {
    forms.push(form);
    (form.prefill || []).forEach((url, i) => forms.push({ ...form, name: `${form.name} (prefill link ${i + 1})`, url, prefill: [] }));
  }
  for (const form of forms) {
    if (!/^https:\/\//.test(form.url || '')) throw new Error(`not an https address: ${form.url}`);
  }
  return forms;
}

// Runs in the page: visible text and input values, through open shadow roots (LWR components render inside them).
function readScreen() {
  const shown = [];
  const inputs = [];
  const visible = (el) => el && el.checkVisibility && el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
  const walk = (root) => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (node.nodeType === Node.TEXT_NODE) {
        const value = node.textContent.trim();
        if (value && visible(node.parentElement)) shown.push(value);
      } else {
        if (node.shadowRoot) walk(node.shadowRoot);
        if (/^(INPUT|TEXTAREA|SELECT)$/.test(node.tagName) && visible(node) && node.type !== 'password') {
          const value = node.tagName === 'SELECT' ? (node.selectedOptions[0] || {}).textContent : node.value;
          if (value) inputs.push(String(value).trim());
        }
      }
    }
  };
  walk(document);
  return { shown, inputs, title: document.title };
}

function actionLabels(post) {
  try {
    const message = JSON.parse(new URLSearchParams(post).get('message') || '{}');
    return (message.actions || []).map((action) => {
      const params = action.params || {};
      if (params.classname && params.method) return `Apex ${params.classname}.${params.method}`;
      if (params.flowDevName || params.flowName) return `Flow ${params.flowDevName || params.flowName}`;
      return String(action.descriptor || '').split('/').pop().replace('ACTION$', '');
    }).filter(Boolean);
  } catch (error) { return []; }
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const pad = (n) => String(n).padStart(2, '0');

// A date written the way the field says it wants it: from its sample ("Format: Dec 31, 2024"), its mask (MM/DD/YYYY),
// or the page's language.
function dateText(date, hint, locale) {
  const [y, m, d] = [date.getFullYear(), date.getMonth() + 1, date.getDate()];
  if (/\b[A-Z][a-z]{2} \d{1,2}, \d{4}/.test(hint)) return `${MONTHS[m - 1]} ${d}, ${y}`;
  if (/\b\d{1,2} [A-Z][a-z]{2} \d{4}/.test(hint)) return `${d} ${MONTHS[m - 1]} ${y}`;
  if (/\b\d{1,2}-[A-Z][a-z]{2}-\d{4}/.test(hint)) return `${d}-${MONTHS[m - 1]}-${y}`;
  if (/\b\d{4}-\d{2}-\d{2}|yyyy-mm-dd/i.test(hint)) return `${y}-${pad(m)}-${pad(d)}`;
  const sample = /\b(\d{1,2})([/.-])(\d{1,2})\2\d{4}/.exec(hint);
  if (sample) return Number(sample[1]) > 12 ? [pad(d), pad(m), y].join(sample[2]) : [pad(m), pad(d), y].join(sample[2]);
  const mask = /\b(mm|dd)([/.-])(mm|dd)\2yyyy/i.exec(hint);
  if (mask) return (mask[1].toLowerCase() === 'mm' ? [pad(m), pad(d), y] : [pad(d), pad(m), y]).join(mask[2]);
  try { return new Intl.DateTimeFormat(locale || 'en-US', { dateStyle: 'medium' }).format(date); } catch (error) { return `${MONTHS[m - 1]} ${d}, ${y}`; }
}

function maskedDigits(mask) {
  let i = 0;
  return mask.replace(/[xX#_]/g, () => FAKE.digits[i++ % FAKE.digits.length]);
}

// Every fake value worth trying in a field, best first, from what the field says about itself. `info`: tag, type, label,
// name, hint (its help text, sample or mask), placeholder, inputmode, pattern, min, max, step, maxLength, locale.
function fakeValues(info) {
  const about = [info.label, info.name, info.placeholder].join(' ');
  const hint = [info.hint, info.placeholder].join(' ');
  const type = (info.type || 'text').toLowerCase();
  const locale = info.locale || 'en-US';
  const fits = (value) => (info.maxLength > 0 ? value.slice(0, info.maxLength) : value);
  const now = new Date();
  const dates = () => {
    const list = [];
    const limit = (text) => (/^\d{4}-\d{2}-\d{2}/.test(text || '') ? new Date(`${text.slice(0, 10)}T12:00`) : null);
    const [low, high] = [limit(info.min), limit(info.max)];
    if (low) list.push(low);
    if (high) list.push(high);
    if (!/birth|born/i.test(about)) list.push(new Date(now.getFullYear(), now.getMonth(), now.getDate() + 30, 12));
    list.push(new Date(2000, 0, 15, 12), new Date(now.getFullYear(), now.getMonth(), now.getDate(), 12));
    const inside = list.filter((date) => (!low || date >= low) && (!high || date <= high));
    return /birth|born/i.test(about) && !low && !high ? [new Date(2000, 0, 15, 12)] : inside;
  };
  const iso = (date) => `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
  if (type === 'date') return dates().map(iso);
  if (type === 'datetime-local') return dates().map((date) => `${iso(date)}T10:30`);
  if (type === 'month') return dates().map((date) => iso(date).slice(0, 7));
  if (type === 'week') return [`${now.getFullYear()}-W20`];
  if (type === 'time') return ['10:30'];
  if (type === 'color') return ['#336699'];
  if (type === 'url' || /\b(website|web ?site|url)\b/i.test(about)) return [FAKE.url];
  if (type === 'email' || /e-?mail/i.test(about)) return [FAKE.email];
  const dateHint = /\b[A-Z][a-z]{2} \d{1,2}, \d{4}|\b\d{1,2}[ -][A-Z][a-z]{2}[ -]\d{4}|\b\d{1,2}([/.-])\d{1,2}\1\d{4}|\b\d{4}-\d{2}-\d{2}|\b(?:mm|dd)[/.-](?:mm|dd)[/.-]yyyy|yyyy-mm-dd/i;
  if (dateHint.test(hint) || /\b(date|birthday|dob)\b/i.test(about)) {
    return dates().map((date) => dateText(date, hint, locale));
  }
  if (/\btime\b|\b\d{1,2}:\d{2} ?[AP]M\b/i.test([info.label, hint].join(' ')) && info.tag !== 'TEXTAREA' && /\btime\b/i.test(info.label || '')) return ['10:30 AM', '10:30'];
  if (type === 'tel' || /phone|mobile|\bcell\b|\bfax\b/i.test(about)) {
    const mask = /[(+]?[xX#_]{2,}[xX#_()+ .-]{3,}/.exec(hint);
    const byLocale = { 'en-GB': '020 7946 0100', 'fr-FR': '01 99 00 01 00', 'de-DE': '030 23125 100' }[locale]; // partner-clean: allow R6
    return [...(mask ? [maskedDigits(mask[0].trim())] : []), ...(byLocale ? [byLocale] : []), '(555) 555-0100', FAKE.digits, '555-555-0100', '+1 555 555 0100'];
  }
  if (/\b(zip|postal|post ?code)\b/i.test(about) && info.tag !== 'TEXTAREA') return [FAKE.postal, 'SW1A 1AA'];
  if (type === 'number' || type === 'range' || /^(numeric|decimal)$/.test(info.inputmode || '')
      || /numeric value|valid number/i.test(hint) || /\b(age|how many|number of|quantity|amount|hours?|income|total)\b/i.test(info.label || '')) {
    const [low, high] = [info.min, info.max].map((v) => (v === undefined || v === null || v === '' || Number.isNaN(Number(v)) ? null : Number(v)));
    const step = Number(info.step) > 0 ? Number(info.step) : 1;
    const first = low === null ? (high !== null && high < 1 ? high : 1) : low;
    const second = first + step;
    const list = [first, ...(high === null || second <= high ? [second] : []), ...(low === null && high === null ? [10, 18] : [])].map(String);
    return type === 'text' && !/^(numeric|decimal)$/.test(info.inputmode || '') ? [...list, fits(FAKE.marker)] : list;
  }
  if (info.tag === 'TEXTAREA') return [fits(FAKE.textarea)];
  const texts = [FAKE.marker, 'BT Guest Check', 'BTGuest', 'Guest', 'BT1', 'A1', '1'].map(fits).concat(FAKE.postal, '(555) 555-0100', FAKE.digits);
  if (info.pattern) {
    let rule = null;
    try { rule = new RegExp(`^(?:${info.pattern})$`); } catch (error) { rule = null; }
    const fit = rule ? texts.filter((value) => rule.test(value)) : [];
    if (fit.length) return [...new Set(fit)];
  }
  return [...new Set(texts.slice(0, 3))];
}

// Runs in the page, on one control: what it says about itself, through its own shadow root.
function describeField(el) {
  const root = el.getRootNode();
  const byIds = (ids) => String(ids || '').split(/\s+/).filter(Boolean).map((id) => (root.getElementById ? root.getElementById(id) : null))
    .filter(Boolean).map((node) => node.textContent.trim()).join(' ');
  const controls = (node) => [...node.querySelectorAll('*')].reduce((n, e) => n + (/^(INPUT|TEXTAREA|SELECT)$/.test(e.tagName) ? 1 : 0)
    + (e.shadowRoot ? controls(e.shadowRoot) : 0), 0);
  const box = el.closest('.slds-form-element') || el.closest('label') || el.parentElement;
  const around = [box && controls(box) <= 1 ? box.textContent : ''];
  const host = root.host || null;
  // The component around the control, up to the last shadow root that holds this one control only.
  for (let at = root; at && at.host && controls(at) === 1; at = at.host.getRootNode()) around.push(at.textContent);
  const labels = el.labels ? [...el.labels].map((l) => l.textContent.trim()).join(' ') : '';
  const label = labels || byIds(el.getAttribute('aria-labelledby')) || el.getAttribute('aria-label') || (host && (host.label || host.getAttribute('label'))) || '';
  const limit = (key) => el.getAttribute(key) || (host && host[key] !== undefined && host[key] !== null ? String(host[key]) : '') || '';
  return {
    tag: el.tagName, type: (el.type || '').toLowerCase(), role: el.getAttribute('role') || '', value: el.value || '', checked: !!el.checked,
    label: String(label).replace(/\s+/g, ' ').trim(), name: [el.name, el.id, el.autocomplete].join(' '), placeholder: el.placeholder || '',
    hint: [byIds(el.getAttribute('aria-describedby')), ...around].join(' ').replace(/\s+/g, ' ').slice(0, 600),
    inputmode: el.inputMode || '', pattern: el.getAttribute('pattern') || '', min: limit('min'), max: limit('max'), step: limit('step'),
    maxLength: el.maxLength || 0, required: el.required || el.getAttribute('aria-required') === 'true' || !!(host && host.required),
    group: el.name || '', locale: document.documentElement.lang || navigator.language,
    invalid: el.getAttribute('aria-invalid') === 'true' || !!el.closest('.slds-has-error') || (!!el.willValidate && !!el.value && !el.checkValidity()),
  };
}

// Runs in the page: what tells one page of a form from the next, and the fields that say they are wrong.
function readPage() {
  const visible = (el) => el && el.checkVisibility && el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true });
  const parts = [];
  const errors = [];
  const label = (el) => {
    const root = el.getRootNode();
    const ids = String(el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    const named = ids.map((id) => (root.getElementById ? root.getElementById(id) : null)).filter(Boolean).map((n) => n.textContent).join(' ');
    const box = el.closest('fieldset') && el.type && /radio|checkbox/.test(el.type) ? el.closest('fieldset').querySelector('legend') : null;
    return ((box && box.textContent) || (el.labels && el.labels[0] && el.labels[0].textContent) || named || el.getAttribute('aria-label')
      || (root.host && (root.host.label || root.host.getAttribute('label'))) || el.name || 'a field').replace(/\s+/g, ' ').replace(/^\*+ ?|\*/g, '').trim();
  };
  const walk = (root) => {
    for (const el of root.querySelectorAll('*')) {
      if (el.shadowRoot) walk(el.shadowRoot);
      if (/^H[1-4]$/.test(el.tagName) && visible(el)) parts.push(el.textContent.trim());
      if (!/^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName) && el.getAttribute('role') !== 'combobox') continue;
      const error = el.closest('.slds-has-error');
      if (!visible(el) && !error) continue;
      parts.push(label(el));
      if (el.getAttribute('aria-invalid') === 'true' || error || (el.willValidate && !el.checkValidity())) {
        const help = error && error.querySelector('.slds-form-element__help, [data-help-message], [role=alert]');
        errors.push(label(el) + (help && help.textContent.trim() ? ` (${help.textContent.trim()})` : ''));
      }
    }
  };
  walk(document);
  return { signature: parts.join('|'), errors: [...new Set(errors)] };
}

const SKIP_TYPES = ['password', 'file', 'hidden', 'submit', 'button', 'search', 'range', 'color', 'reset', 'image'];

async function describe(field) {
  return field.evaluate(describeField);
}

// One page, until nothing new appears (an answer can reveal another question). Only the first option of each choice.
async function fill(page) {
  let filled = 0;
  for (let round = 0; round < 3; round++) {
    let now = 0;
    const groups = new Set();
    for (const field of await page.locator('input, textarea, select, button[role="combobox"]').all()) {
      try {
        const info = await describe(field);
        if (PAYMENT.test([info.label, info.name, info.placeholder].join(' ')) || SKIP_TYPES.includes(info.type) && info.role !== 'combobox') continue;
        if (info.type === 'radio' || info.type === 'checkbox') {
          const group = `${info.type}:${info.group || info.label}`;
          if (groups.has(group)) continue;
          groups.add(group);
          const chosen = await field.evaluate((el) => {
            const set = el.closest('fieldset, [role=radiogroup], [role=group]') || el.parentElement;
            return el.checked || [...set.querySelectorAll(`input[type=${el.type}]`)].some((o) => o.checked);
          });
          if (chosen) continue;
          await field.check({ timeout: 2000, force: true }).catch(() => {});
          if (!(await field.isChecked())) await field.evaluate((el) => (el.labels && el.labels[0] ? el.labels[0] : el).click());
          if (await field.isChecked()) now++;
          continue;
        }
        if (!(await field.isVisible())) continue;
        if (info.role === 'combobox') {
          if (info.tag === 'BUTTON' ? !/^\W*(select|choose|--none--|none|$)/i.test((await field.textContent()).trim()) : info.value) continue;
          await field.click({ timeout: 2000 });
          await page.waitForTimeout(300);
          const options = await page.locator('[role="option"]:visible').all();
          let picked = false;
          for (const option of options) {
            const text = ((await option.textContent()) || '').trim();
            if (text && !/^(--none--|none|select\b)/i.test(text)) { await option.click({ timeout: 2000 }); picked = true; break; }
          }
          if (picked) now++; else await page.keyboard.press('Escape');
          continue;
        }
        if (!(await field.isEditable()) || info.value) continue;
        if (info.tag === 'SELECT') {
          const values = await field.locator('option').evaluateAll((all) => all.filter((o) => !o.disabled && o.value && !/^(--none--|select\b)/i.test(o.textContent.trim())).map((o) => o.value));
          if (!values.length) continue;
          await field.selectOption(values[0]);
        } else {
          for (const value of fakeValues(info)) {
            await field.fill(value);
            await field.blur();
            await page.waitForTimeout(80);
            if (!(await describe(field)).invalid) break;
          }
        }
        now++;
      } catch (error) { /* a field that will not take a value is skipped, and named if it then blocks the page */ }
    }
    filled += now;
    if (!now) break;
    await page.waitForTimeout(400);
  }
  return filled;
}

async function buttons(page) {
  const found = [];
  for (const button of await page.getByRole('button').all()) {
    try {
      if (!(await button.isVisible())) continue;
      found.push({ button, name: ((await button.textContent()) || (await button.getAttribute('aria-label')) || '').trim() });
    } catch (error) { /* detached */ }
  }
  return found;
}

async function settle(page) {
  await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {});
  await page.waitForTimeout(1500);
}

async function blocked(page) {
  if (LOGIN_PATH.test(new URL(page.url()).pathname)) return 'the page asks for a sign-in; the pass never signs in or works around it';
  if (page.frames().some((frame) => BOT_FRAME.test(frame.url()))) return 'the page has bot protection (a CAPTCHA); the pass never bypasses it';
  return null;
}

async function runForm(browser, form, options) {
  const context = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1280, height: 900 } });
  if (options.route) await options.route(context);
  const page = await context.newPage();
  const host = new URL(form.url).host;
  const result = { name: form.name, url: form.url, query: Object.fromEntries(new URL(form.url).searchParams),
    steps: [], responses: [], console: [], notes: [], stopped: null, blockedBy: [] };
  const actions = new Map();
  page.on('request', (request) => {
    if (request.method() === 'POST' && DATA_PATH.test(request.url())) actions.set(request, actionLabels(request.postData() || ''));
  });
  page.on('response', async (response) => {
    const url = new URL(response.url());
    const type = (response.headers()['content-type'] || '').toLowerCase();
    const kind = response.request().resourceType();
    if (!(url.host === host || SF_HOST.test(url.host))) return;
    if (!(kind === 'document' || kind === 'xhr' || kind === 'fetch')) return;
    if (!(DATA_PATH.test(url.pathname) || /json/.test(type) || kind === 'document')) return;
    let body = '';
    try { body = await response.text(); } catch (error) { return; }
    result.responses.push({ url: response.url(), status: response.status(), contentType: type, kind,
      actions: actions.get(response.request()) || [], body: body.slice(0, MAX_BODY), truncated: body.length > MAX_BODY });
  });
  page.on('console', (message) => { if (result.console.length < 200) result.console.push({ type: message.type(), text: message.text().slice(0, 300) }); });
  page.on('pageerror', (error) => result.console.push({ type: 'error', text: String(error.message || error).slice(0, 300) }));

  const step = async (label) => result.steps.push({ label, url: page.url(), ...(await page.evaluate(readScreen).catch(() => ({ shown: [], inputs: [] }))) });
  try {
    await page.goto(form.url, { waitUntil: 'load', timeout: 60000 });
  } catch (error) {
    result.stopped = `could not open the page: ${String(error.message).slice(0, 120)}`;
  }
  if (!result.stopped) {
    await settle(page);
    result.stopped = await blocked(page);
    await step('opened');
  }
  const pages = Number.isInteger(form.advance) ? form.advance : 0;
  for (let i = 0; !result.stopped && i <= pages; i++) {
    // A caller's own reader of each screen (build-template's rendered check); what it returns stops the pass
    if (options.onScreen) result.stopped = (await options.onScreen(page, form, result, i)) || null;
    if (result.stopped) break;
    if (form.fill) {
      const count = await fill(page);
      if (count) await step(`filled ${count} field(s) with fake data`);
    }
    const found = await buttons(page);
    const next = found.find((b) => NEXT.test(b.name) || (form.next || []).includes(b.name));
    const submit = found.find((b) => SUBMIT.test(b.name));
    if (next && i < pages) {
      const before = await page.evaluate(readPage).catch(() => ({ signature: '', errors: [] }));
      const from = page.url();
      await next.button.click().catch(() => {});
      await settle(page);
      result.stopped = await blocked(page);
      await step(`after ${next.name}`);
      const after = await page.evaluate(readPage).catch(() => ({ signature: '', errors: [] }));
      // A caller's own reader (above) waits for its screens and decides for itself whether the form moved on
      if (!options.onScreen && !result.stopped && page.url() === from && after.signature === before.signature) {
        result.blockedBy = after.errors;
        result.stopped = `could not leave page ${i + 1}: ${after.errors.length ? `blocked by ${after.errors.join('; ')}` : `${next.name} did nothing, and no field says why`}. The pages after it were not seen`;
      }
      continue;
    }
    if (next) result.notes.push(`stopped after ${pages} Next press(es), with more pages left: raise advance in the plan to see them`);
    if (submit && !next) {
      if (form.submit === true && options.allowSubmit) {
        await submit.button.click().catch(() => {});
        await settle(page);
        await step(`after ${submit.name}`);
        result.notes.push(`submitted with fake data (${submit.name}), as the plan and --allow-submit asked`);
      } else {
        result.stopped = `stopped at the last page without pressing ${submit.name}`;
      }
    }
    break;
  }
  if (!result.stopped && !result.notes.length) result.notes.push('pass finished');
  await context.close();
  return result;
}

async function runPass(plan, options = {}) {
  const forms = expand(plan);
  const browser = await (options.launch || launch)();
  const capture = { tool: 'guest_pass', version: 1, started: new Date().toISOString(), sandbox: plan.sandbox === true, forms: [] };
  try {
    for (const form of forms) capture.forms.push(await runForm(browser, form, options));
  } finally {
    await browser.close();
  }
  return capture;
}

if (require.main === module) {
  (async () => {
    let args;
    try { args = readPlan(process.argv.slice(2)); expand(args.plan); } catch (error) { console.error(String(error.message)); process.exit(2); }
    const capture = await runPass(args.plan, { allowSubmit: args.allowSubmit });
    fs.mkdirSync(args.out, { recursive: true });
    const file = path.join(args.out, 'capture.json');
    fs.writeFileSync(file, JSON.stringify(capture, null, 1));
    if (capture.forms.some((form) => /^could not leave page/.test(form.stopped || ''))) process.exitCode = 3;
    console.log(`capture: ${file}`);
    for (const form of capture.forms) {
      console.log(`  ${form.name}: ${form.steps.length} step(s), ${form.responses.length} response(s) kept${form.stopped ? `; ${form.stopped}` : ''}`);
    }
    console.log('Next: python3 scripts/exposure.py analyze ' + file + ' --out ' + args.out);
  })().catch((error) => { console.error(error); process.exit(1); });
}

module.exports = { runPass, expand, launch, fakeValues, FAKE };
