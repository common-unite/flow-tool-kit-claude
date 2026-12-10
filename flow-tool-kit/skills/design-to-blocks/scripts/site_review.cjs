#!/usr/bin/env node
// The design review's browser checks, one file with three commands. Claude Code only.
//   node site_review.cjs check <site>/design                                  the self-contained review.html, each artboard measured at its own width
//   node site_review.cjs site <site>/design <dc-runtime.js> <screenshot folder> [--kit DIR]   every artboard as the canvas plays it
//   node site_review.cjs measure <measure.json> <heights.json>                each artboard's tree with the kit bundle (build_site_review.py runs it)
// Required as a module it exports launch(), how it finds Playwright and a headless Chromium, and kitsRoot(), where the kits are.
const fs = require('fs');
const os = require('os');
const path = require('path');

// ---------- launch: find Playwright and a headless Chromium ----------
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


// ---------- the layout measurements both checks take ----------
// Runs in the page (Playwright serializes it), so it uses nothing outside itself; one line per failure, naming the section and element
function layoutProblems({ width, tree }) {
  const SLACK = 2;
  const PHONE = 480; // below it a Repeater and a card grid are one across (flowFormRepeat's first breakpoint)
  const found = [];
  const kids = (el) => [...(el.shadowRoot ? el.shadowRoot.children : []), ...el.children];
  const up = (el) => el.parentElement || (el.getRootNode && el.getRootNode().host) || null;
  const chain = (el) => { const out = []; for (let e = el; e; e = up(e)) out.push(e); return out; };
  const all = [];
  (function walk(el) { for (const c of kids(el)) { if (/^(SCRIPT|STYLE|TEMPLATE|NOSCRIPT)$/.test(c.tagName)) continue; all.push(c); walk(c); } })(document.body);
  const squash = (s) => String(s == null ? '' : s).replace(/<[^>]*>/g, ' ').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/&#39;/g, "'").replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>')
    .replace(/\s+/g, ' ').trim();
  const text = (el) => { let s = ''; (function walk(n) { for (const c of [...(n.shadowRoot ? n.shadowRoot.childNodes : []), ...n.childNodes]) { if (c.nodeType === 3) s += c.data; else if (c.nodeType === 1 && !/^(SCRIPT|STYLE)$/.test(c.tagName)) { s += ' '; walk(c); s += ' '; } } })(el); return squash(s); };
  const where = (el) => {
    const path = chain(el);
    const section = path.find((e) => e.getAttribute && e.getAttribute('data-section-id'));
    const own = path.find((e) => e.classList && e.classList.length);
    const words = text(el).slice(0, 60);
    return `${section ? section.getAttribute('data-section-id') + ': ' : ''}${words ? `"${words}"` : (own || el).tagName.toLowerCase() + (own ? '.' + own.classList[0] : '')}`;
  };
  const shown = (el) => chain(el).every((e) => { const s = getComputedStyle(e); return s.display !== 'none' && s.visibility !== 'hidden' && Number(s.opacity) > 0.05; });
  const forReadersOnly = (el) => chain(el).some((e) => { if (e.classList && e.classList.contains('skip-to-main')) return true; const r = e.getBoundingClientRect(); const s = getComputedStyle(e); return s.position === 'absolute' && r.width <= 1.5 && r.height <= 1.5 && s.overflow === 'hidden'; });
  const CUTS = /hidden|clip/;
  const SCROLLS = /auto|scroll/;

  // 1. past the edge: not inside a box that scrolls or cuts it off (a cut-off one matters only when it cuts text, next)
  const past = [];
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const over = Math.max(r.right - width, -r.left);
    if (over <= SLACK) continue;
    if (chain(el).slice(1).some((e) => e !== document.body && e !== document.documentElement && (CUTS.test(getComputedStyle(e).overflowX) || SCROLLS.test(getComputedStyle(e).overflowX)))) continue;
    if (!shown(el) || forReadersOnly(el)) continue;
    past.push({ el, over: Math.round(over), side: r.right - width > -r.left ? 'right' : 'left' });
  }
  for (const p of past.filter((p) => !past.some((q) => q !== p && chain(q.el).slice(1).includes(p.el) && q.over >= p.over - 1)).slice(0, 8)) {
    found.push(`${where(p.el)} runs ${p.over}px past the ${p.side} edge`);
  }

  // 2. text cut off by a box that hides its overflow: partly inside it, so a carousel's waiting slide (wholly outside) passes
  const cut = new Map();
  const texts = [];
  (function walk(n) { for (const c of [...(n.shadowRoot ? n.shadowRoot.childNodes : []), ...n.childNodes]) { if (c.nodeType === 3) { if (c.data.trim()) texts.push(c); } else if (c.nodeType === 1 && !/^(SCRIPT|STYLE|TEMPLATE|NOSCRIPT|SVG)$/i.test(c.tagName)) walk(c); } })(document.body);
  for (const node of texts) {
    const el = node.parentElement || node.getRootNode().host;
    if (!el || !shown(el) || forReadersOnly(el)) continue;
    if (el.closest('.dxp-tab-bar-container')) continue; // an LWR site's tab bar shortens long tab names by itself
    const range = document.createRange();
    range.selectNodeContents(node);
    const rects = [...range.getClientRects()].filter((r) => r.width > 1 && r.height > 1);
    if (!rects.length) continue;
    let moving = false;
    for (const box of chain(el)) {
      const s = getComputedStyle(box);
      if (s.animationName !== 'none' && s.animationIterationCount === 'infinite' && s.animationPlayState === 'running') moving = true;
      const cutsX = CUTS.test(s.overflowX), cutsY = CUTS.test(s.overflowY);
      if (moving || (!cutsX && !cutsY)) { if (s.position === 'fixed') break; continue; }
      const b = box.getBoundingClientRect();
      const bad = rects.find((r) => {
        const wholly = r.right <= b.left || r.left >= b.right || r.bottom <= b.top || r.top >= b.bottom;
        if (wholly) return false;
        if (cutsX && (r.right - b.right > SLACK || b.left - r.left > SLACK)) return true;
        return cutsY && s.webkitLineClamp === 'none' && (r.bottom - b.bottom > r.height / 3 || b.top - r.top > r.height / 3);
      });
      if (bad) { const key = where(el); if (!cut.has(key)) cut.set(key, `${key} is cut off at the edge of its box`); break; }
    }
  }
  found.push(...[...cut.values()].slice(0, 8));

  // 3. one card across on a phone
  const across = (items) => Math.max(0, ...items.map((a) => items.filter((b) => Math.abs(b.getBoundingClientRect().top - a.getBoundingClientRect().top) < 4).length));
  if (width < PHONE) {
    for (const el of all) {
      const repeater = el.classList.contains('flowFormRepeater');
      const block = !repeater && chain(el).find((e) => e.getAttribute && e.getAttribute('data-section-type'));
      const grid = block && /^(cards|pricing|recordCard)$/.test(block.getAttribute('data-section-type')) && /grid|flex/.test(getComputedStyle(el).display)
        && kids(el).length > 1 && kids(el).every((k) => [...k.classList].some((c) => /(^|-)card$|-card-/.test(c)) || k.querySelector(':scope > [class*="-card"]'));
      if (!repeater && !grid) continue;
      if (chain(el).some((e) => SCROLLS.test(getComputedStyle(e).overflowX))) continue;
      const n = across(kids(el).filter((k) => k.getBoundingClientRect().width > 1));
      if (n > 1) found.push(`${where(el)}: its cards are ${n} across at ${width}px; a phone draws one`);
    }
  }

  // 4. what each component was given and did not draw
  const given = (value) => { const s = squash(value); return s && !/\{\{|\{!/.test(s) ? s : ''; };
  const list = (value) => { if (typeof value === 'string') { try { value = JSON.parse(value); } catch (e) { value = []; } } return Array.isArray(value) ? value : []; };
  const has = (root, words) => {
    const want = words.toLowerCase();
    const inside = [root].concat(all.filter((e) => e !== root && chain(e).includes(root)));
    return inside.some((e) => text(e).toLowerCase().includes(want) && kids(e).every((k) => !text(k).toLowerCase().includes(want)) && shown(e) && e.getBoundingClientRect().height > 0);
  };
  const expect = (root, sid, what, words) => {
    if (!words) return;
    if (!root || !has(root, words)) found.push(`${sid}: ${what} "${words.slice(0, 60)}" is not drawn`);
  };
  const parts = (root, sid, p, name) => {
    const hold = p.sectionType === 'actionCard' ? 'the Action Card label' : `the ${name} heading`;
    expect(root, sid, hold, given(p.heading));
    list(p.buttons).forEach((b) => expect(root, sid, `the ${name} button`, given(b && b.label)));
  };
  const visit = (node, sid, pool) => {
    if (node.c === 'SB.Block') { const p = node.p || {}; parts(pool.blocks.shift(), sid, p, p.sectionType || 'block'); return; }
    if (node.c === 'SB.Repeater') {
      const root = pool.repeaters.shift();
      const p = node.p || {};
      const cards = root ? [...root.querySelectorAll('.flowFormRepeater_item-padding')] : [];
      (p.records || []).forEach((r, i) => {
        ['title', 'value'].forEach((k) => expect(cards[i], sid, `card ${i + 1}'s ${k}`, given(r[k])));
        list(r.buttons).forEach((b) => expect(cards[i], sid, `card ${i + 1}'s button`, given(b && b.label)));
      });
      if (!(p.records || []).length) expect(root, sid, 'the empty message', given(p.emptyMessage));
      return;
    }
    if (node.c === 'SB.Tabs') {
      const tabs = (node.p || {}).tabs || [];
      const open = Math.max(0, tabs.findIndex((t) => t.tabKey === (node.p || {}).activeTab));
      if (node.k[open]) visit(node.k[open], sid, pool);
      return;
    }
    (node.k || []).forEach((k) => visit(k, sid, pool));
  };
  ((tree && tree.k) || []).forEach((wrapper) => {
    const sid = (wrapper.p || {})['data-section-id'];
    const root = sid && all.find((e) => e.getAttribute('data-section-id') === sid);
    if (!root) { if (sid) found.push(`${sid}: the section is not drawn`); return; }
    // an LWR site draws every tab's content and hides the closed ones; only the open tab is compared
    const inside = all.filter((e) => e !== root && chain(e).includes(root) && chain(e).every((x) => getComputedStyle(x).display !== 'none'));
    const pool = { blocks: inside.filter((e) => e.getAttribute('data-section-type')), repeaters: inside.filter((e) => e.tagName === 'FLOWTOOLKIT-FORM-DYNAMIC-REPEATER') };
    visit(wrapper, sid, pool);
  });
  return found;
}

// A block's entrance waits until it is scrolled to; a person reviewing scrolls the whole page, so the render does too
async function scrollThrough(tab) {
  await tab.evaluate(async () => {
    const wait = () => new Promise((done) => setTimeout(done, 60));
    for (let y = 0; y < document.documentElement.scrollHeight; y += Math.max(200, Math.round(window.innerHeight / 3))) { window.scrollTo(0, y); await wait(); }
    window.scrollTo(0, document.documentElement.scrollHeight);
    await wait();
    window.scrollTo(0, 0);
    await wait();
  });
}

// ---------- check: the self-contained design/review.html ----------
function checkReviewPage() {
  // Headless check of the self-contained design/review.html. Each artboard is rendered alone in a window of its own width, so a
  // phone artboard gets a real phone viewport, and measured: console errors, unknown components, broken images, anything past the
  // edge, cut-off text, cards side by side on a phone, and text a component was given and did not draw. Then a screenshot of
  // each. Works without the canvas runtime. Claude Code only.
  // Usage: node site_review.cjs check <site>/design

  (async () => {
    const design = path.resolve(process.argv[2] || 'design');
    const page = path.join(design, 'review.html');
    if (!fs.existsSync(page)) { console.error(`${page} not found: run build_site_review.py first`); process.exit(2); }
    const browser = await launch();
    const shots = path.join(design, 'render');
    fs.mkdirSync(shots, { recursive: true });
    let problems = 0;
    const first = await browser.newPage({ viewport: { width: 1280, height: 900 } });
    await first.goto('file://' + page + '#w=1280', { waitUntil: 'load' });
    const all = await first.evaluate(() => (window.STATIC || []).map((b) => ({ name: b.name, w: b.w || 1280, page: false }))
      .concat((window.BOARDS || []).map((b) => ({ name: b.name, w: b.w, page: true }))));
    await first.close();
    if (!all.length) { console.error(`${page} has no artboards: run build_site_review.py again`); process.exit(2); }
    for (const board of all) {
      const tab = await browser.newPage({ viewport: { width: board.w, height: board.w < 480 ? 844 : 900 }, reducedMotion: 'reduce' });
      const errors = [];
      tab.on('pageerror', (e) => errors.push(String(e).slice(0, 200)));
      tab.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(m.text().slice(0, 200)); });
      await tab.goto(`file://${page}#w=${board.w}&board=${encodeURIComponent(board.name)}`, { waitUntil: 'load' });
      await tab.evaluate(() => document.fonts.ready);
      await tab.waitForTimeout(1500);
      await scrollThrough(tab);
      const b = await tab.evaluate(() => ({
        unknown: [...document.querySelectorAll('div')].filter((d) => /^Unknown component /.test(d.textContent)).length,
        broken: [...document.images].filter((i) => i.complete && i.naturalWidth === 0).map((i) => (i.getAttribute('src') || '').slice(0, 60)),
        height: Math.ceil(document.documentElement.scrollHeight),
        drawn: !!document.querySelector('[data-board] .sr-frame > *'),
      }));
      const tree = board.page ? await tab.evaluate((name) => (window.BOARDS.find((x) => x.name === name) || {}).tree, board.name) : null;
      const lines = [].concat(
        b.drawn ? [] : ['nothing is drawn'],
        b.unknown ? [`${b.unknown} unknown components`] : [],
        b.broken.map((src) => `broken image ${src || '(empty src)'}`),
        errors.map((e) => `console error: ${e}`),
        board.page ? await tab.evaluate(layoutProblems, { width: board.w, tree }) : []);
      await tab.screenshot({ path: path.join(shots, `${board.page ? board.w + '-' : ''}${board.name.replace(/\.dc\.html$/, '')}.png`), fullPage: true });
      problems += lines.length;
      console.log(`${lines.length ? 'FIX ' : 'ok  '}${board.w}px ${board.name}: ${b.height}px tall${lines.length ? `, ${lines.length} problem(s)` : ''}`);
      lines.forEach((l) => console.log(`    ${board.name} at ${board.w}px: ${l}`));
      await tab.close();
    }
    await browser.close();
    console.log(`${problems} problem(s). 0 means every artboard passed every measurement: nothing past its edge, no cut-off text, one card across on a `
      + `phone, and every heading, button, card value and empty message drawn. Screenshots in ${shots}: look at each one.`);
    process.exit(problems ? 1 : 0);
  })().catch((e) => { console.error(e.stack || String(e)); process.exit(2); });
}

// ---------- site: the canvas as it will play ----------
// The kits ship in the plugin's ftk-design-system skill, beside this one as ftk-design-system/ or, where claude.ai mounts each
// skill alone, <plugin>:ftk-design-system/ (the same rule as _shared/lib/siblings.py). $FTK_DESIGN_SYSTEMS_DIR overrides it.
function kitsRoot() {
  if (process.env.FTK_DESIGN_SYSTEMS_DIR) return process.env.FTK_DESIGN_SYSTEMS_DIR;
  const skill = path.dirname(__dirname);
  const parent = path.dirname(skill);
  const own = path.basename(skill).includes(':') ? path.basename(skill).slice(0, path.basename(skill).lastIndexOf(':')) : null;
  const name = 'ftk-design-system';
  const found = (fs.existsSync(parent) ? fs.readdirSync(parent) : [])
    .filter((e) => e === name || (e.includes(':') && e.slice(e.lastIndexOf(':') + 1) === name))
    .sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  function rank(e) { return own !== null && e.slice(0, e.lastIndexOf(':')) === own ? 0 : e === name ? 1 : 2; }
  return path.join(parent, found[0] || name);
}

// The FlowToolKit Forms kit (the libraries and photos Site Blocks shares) is the plugin's own design-system/ folder, the
// same rule as _shared/lib/siblings.py forms_dir: $FTK_DESIGN_SYSTEM_DIR, else <skill>/../../design-system, else a sibling
// <plugin>:design-system or design-system folder where skills sit side by side as <plugin>:<skill>.
function formsDir(skill) {
  const parent = path.dirname(skill);
  const name = path.basename(skill);
  const places = [];
  if (process.env.FTK_DESIGN_SYSTEM_DIR) places.push(process.env.FTK_DESIGN_SYSTEM_DIR);
  places.push(path.join(path.dirname(parent), 'design-system'));
  if (name.includes(':')) places.push(path.join(parent, name.slice(0, name.lastIndexOf(':')) + ':design-system'));
  places.push(path.join(parent, 'design-system'));
  return places.find((p) => fs.existsSync(path.join(p, 'README.md')) && fs.existsSync(path.join(p, 'design-system.json'))) || places[0];
}

function checkSiteReview() {
  // Plays every artboard of the review canvas the way the canvas will, and screenshots each one. Claude Code only.
  // Usage: node site_review.cjs site <site>/design <dc-runtime.js> <screenshot folder> [--kit <site-blocks kit>]
  //   dc-runtime.js: the canvas's own runtime, read once from the canvas (Artifact read, path artifact-type/dc-runtime.js).
  // Files come from design/project; the design system's code from design/project/ds/sb (chat mode) or the kit (code mode, where
  // the canvas copies it server side); images only from uploads (/_blob/) recorded in site.json assets. Fails an artboard with
  // console errors, missing files, broken images, an image that is not an upload, unresolved components or clipped content.

  const args = process.argv.slice(2);
  const kitAt = args.indexOf('--kit');
  const kitArg = kitAt >= 0 ? args.splice(kitAt, 2)[1] : path.join(kitsRoot(), 'site-blocks');
  const [designArg, runtimeArg, shotsArg] = args;
  if (!designArg || !runtimeArg || !shotsArg) { console.error('usage: node site_review.cjs site <design folder> <dc-runtime.js> <screenshot folder> [--kit DIR]'); process.exit(2); }
  const design = path.resolve(designArg);
  const project = path.join(design, 'project');
  const kitRoots = [path.join(path.resolve(kitArg), 'project'), formsDir(path.resolve(kitArg, '..'))];
  const ORIGIN = 'http://canvas.local/';
  const batchesFile = path.join(design, 'publish-batches.json');
  const published = new Set();
  if (fs.existsSync(batchesFile)) for (const batch of JSON.parse(fs.readFileSync(batchesFile, 'utf8')).batches || []) for (const [k, v] of Object.entries(batch)) if (v !== null) published.add(k);
  const siteFile = path.join(design, '..', 'site.json');
  const blobs = {};
  if (fs.existsSync(siteFile)) {
    for (const [name, entry] of Object.entries(JSON.parse(fs.readFileSync(siteFile, 'utf8')).assets || {})) {
      if (!entry.blob) continue;
      const own = entry.file ? path.resolve(path.dirname(siteFile), entry.file) : null;
      blobs[entry.blob] = own && fs.existsSync(own) ? own : name;
    }
  }
  const ASSET_GROUPS = [[/^Background_/, 'Backgrounds', '.jpg'], [/^People_/, 'People', '.jpg'], [/_Bear_\d+$/, 'Bears', '.png']];
  const TYPES = { '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.svg': 'image/svg+xml', '.json': 'application/json', '.html': 'text/html' };

  function inKit(rel) {
    for (const root of kitRoots) { const file = path.join(root, rel); if (file.startsWith(root) && fs.existsSync(file)) return file; }
    return null;
  }

  function blobFile(urlPath) {
    const target = blobs[urlPath];
    if (!target) return null;
    if (path.isAbsolute(target)) return target;
    if (target.startsWith('resource:')) return inKit('assets/resources/' + target.slice(9));
    for (const [rx, folder, ext] of ASSET_GROUPS) if (rx.test(target)) return inKit(`assets/${folder}/${target}${ext}`);
    return inKit(`assets/Logos/${target}.png`);
  }

  function resolve(urlPath) {
    if (urlPath === '/support.js') return path.resolve(runtimeArg);
    if (urlPath.startsWith('/_blob/')) return blobFile(urlPath);
    const local = path.join(project, urlPath);
    if (local.startsWith(project) && fs.existsSync(local)) return local;
    const ds = urlPath.match(/^\/ds\/sb\/(.+)$/);
    // Serve a design-system file only when the publish copies it to the canvas, so an image the canvas will not have shows here as missing
    if (ds && published.size && !published.has('project' + urlPath)) return null;
    return ds ? inKit(ds[1]) : null;
  }

  (async () => {
    const canvas = JSON.parse(fs.readFileSync(path.join(project, 'canvas.json'), 'utf8'));
    const heightsFile = path.join(design, 'heights.json');
    const kitRender = fs.existsSync(heightsFile) ? JSON.parse(fs.readFileSync(heightsFile, 'utf8')) : {};
    fs.mkdirSync(shotsArg, { recursive: true });
    const browser = await launch();
    let failed = 0;
    for (const file of canvas.order) {
      const frame = canvas.boards[file];
      const tab = await browser.newPage({ viewport: { width: frame.w, height: Math.min(frame.h, 4000) } });
      const errors = [];
      const missing = [];
      const notUploaded = new Set();
      tab.on('pageerror', (e) => errors.push(e.message.slice(0, 160)));
      tab.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(m.text().slice(0, 160)); });
      await tab.route('**/*', (route) => {
        const url = new URL(route.request().url());
        if (url.origin + '/' !== ORIGIN) return route.continue();
        const urlPath = decodeURIComponent(url.pathname);
        // Served here from disk, but never on the live canvas: an image that is not an upload draws broken there
        if (route.request().resourceType() === 'image' && !urlPath.startsWith('/_blob/')) notUploaded.add(urlPath);
        const local = resolve(urlPath);
        if (!local) { missing.push(urlPath); return route.fulfill({ status: 404, body: '' }); }
        return route.fulfill({ contentType: TYPES[path.extname(local)] || 'application/octet-stream', body: fs.readFileSync(local) });
      });
      await tab.goto(ORIGIN + file, { waitUntil: 'load' });
      await tab.waitForTimeout(2000);
      await scrollThrough(tab);
      const layout = file.includes('.dc.html') && kitRender[file] ? await tab.evaluate(layoutProblems, { width: frame.w, tree: null }) : [];
      const v = await tab.evaluate(() => ({
        height: Math.ceil(document.documentElement.scrollHeight),
        sections: document.querySelectorAll('[data-section-id]').length,
        sectionHeights: Object.fromEntries([...document.querySelectorAll('[data-section-id]')].map((s) => [s.getAttribute('data-section-id'), Math.ceil(s.getBoundingClientRect().height)])),
        blocks: document.querySelectorAll('[data-section-type]').length,
        placeholders: [...document.querySelectorAll('[data-dc-placeholder], .dc-placeholder')].length,
        broken: [...document.images].filter((i) => i.complete && i.naturalWidth === 0).map((i) => i.getAttribute('src')),
        notUploaded: [...document.images].map((i) => i.getAttribute('src') || '').filter((src) => {
          if (src.startsWith('data:')) return false;
          const url = new URL(src || 'about:blank', document.baseURI);
          return url.origin === location.origin ? !url.pathname.startsWith('/_blob/') : !/^https?:$/.test(url.protocol);
        }),
        text: (document.body.innerText || '').trim().length,
      }));
      await tab.screenshot({ path: path.join(shotsArg, file.replace(/\.dc\.html$/, '.png')), fullPage: true });
      const clipped = v.height > frame.h + 4;
      const expected = (kitRender[file] || {}).sections || {};
      const drift = Object.keys(expected).filter((id) => Math.abs((v.sectionHeights[id] || 0) - expected[id]) > 4).map((id) => `${id} ${v.sectionHeights[id] || 0} vs ${expected[id]}`);
      v.notUploaded.forEach((src) => notUploaded.add(src || '(empty src)'));
      const bad = errors.length || missing.length || v.broken.length || notUploaded.size || v.placeholders || clipped || !v.text || drift.length || layout.length;
      if (bad) failed++;
      console.log(`${bad ? 'FIX ' : 'ok  '}${file} ${frame.w}x${frame.h}: content ${v.height}px${clipped ? ' (CLIPPED)' : ''}, sections ${v.sections}, blocks ${v.blocks}`
        + (Object.keys(expected).length ? (drift.length ? `, differs from the kit render: ${drift.join(', ')}` : ', matches the kit render') : '')
        + (errors.length ? `, errors: ${errors.slice(0, 3).join(' | ')}` : '') + (missing.length ? `, missing: ${missing.slice(0, 4).join(' ')}` : '')
        + (v.broken.length ? `, broken images: ${v.broken.slice(0, 3).join(' ')}` : '')
        + (notUploaded.size ? `, images not uploaded to the canvas (design/uploads.json): ${[...notUploaded].slice(0, 4).join(' ')}` : '') + (v.placeholders ? `, unresolved x-imports ${v.placeholders}` : ''));
      layout.forEach((l) => console.log(`    ${file} at ${frame.w}px: ${l}`));
      await tab.close();
    }
    await browser.close();
    console.log(`${canvas.order.length} artboards, ${failed} to fix. Screenshots in ${path.resolve(shotsArg)}: look at each one.`);
    process.exit(failed ? 1 : 0);
  })().catch((e) => { console.error(e.stack || String(e)); process.exit(2); });
}

// ---------- measure: each artboard rendered with the kit bundle ----------
function measureSiteReview() {
  // Renders each review artboard's component tree with the Site Blocks bundle at its width: height, console errors, broken images.
  // Usage: node site_review.cjs measure <measure.json> <heights.json>   (build_site_review.py writes measure.json and runs this)
  // measure.json: {"roots": [kit project folders, searched in order], "boards": [{file, width, tree, fonts, assets: {name: file}}]}

  const [inFile, outFile] = process.argv.slice(2);
  const job = JSON.parse(fs.readFileSync(inFile, 'utf8'));
  const roots = job.roots.map((r) => path.resolve(r));
  const ORIGIN = 'http://site-review.local/';
  const TYPES = { '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.json': 'application/json' };

  function find(rel) {
    for (const root of roots) {
      const file = path.join(root, rel);
      if (file.startsWith(root) && fs.existsSync(file) && fs.statSync(file).isFile()) return file;
    }
    return null;
  }

  function tokensCss() {
    const tokens = JSON.parse(fs.readFileSync(find('tokens.json'), 'utf8'));
    const lines = ((tokens.color || {}).tokens || []).map((t) => `--${t.name}: ${typeof t.value === 'object' ? t.value.light : t.value};`);
    for (const family of ['spacing', 'radius', 'sizing', 'shadow']) for (const t of ((tokens[family] || {}).tokens || [])) lines.push(`--${t.name}: ${t.value};`);
    return (':root{' + lines.join('') + '}').replace(/\{([A-Za-z0-9_.-]+)\}/g, 'var(--$1)');
  }

  const LIBRARIES = ['components/lib/react.production.min.js', 'components/lib/react-dom.production.min.js', 'components/lib/slds-icons-2.30.7.js', 'components/lib/ftk-illustrations.js'];

  function page(board) {
    const client = Object.fromEntries(Object.keys(board.assets || {}).map((name) => [name, ORIGIN + 'client/' + encodeURIComponent(name)]));
    return `<!doctype html><html><head><meta charset="utf-8"><style>${tokensCss()} body{margin:0;background:#fff}</style>`
      + (board.fonts ? `<link rel="stylesheet" href="${board.fonts}">` : '')
      + (board.site === 'lwr' ? `<link id="sb-lwr-stylesheet" rel="stylesheet" href="${ORIGIN}components/bundle-lwr.css">` : `<link rel="stylesheet" href="${ORIGIN}components/bundle.css">`)
      + LIBRARIES.map((l) => `<script src="${ORIGIN}${l}"></script>`).join('')
      + `<script>window.SB = { assetBase: ${JSON.stringify(ORIGIN)} };</script><script src="${ORIGIN}components/bundle.js"></script>`
      + `<script>(function(){var c=${JSON.stringify(client)},b=SB.assetUrl;SB.assetUrl=function(n){var k=String(n||'').replace(/^FlowToolKit__/,'');return c[k]||c[n]||b(n)};window.SiteBlocksAssetUrl=SB.assetUrl;})();${board.site === 'lwr' ? 'SB.setSite("lwr");' : ''}SB.previewAt(${board.width});</script>`
      + `</head><body><div id="root"></div><script>
        var h = React.createElement;
        function el(n) {
          if (n.c === 'div') { return h.apply(null, ['div', Object.assign({}, n.p)].concat((n.k || []).map(el))); }
          var C = n.c.split('.').slice(1).reduce(function (o, k) { return o && o[k]; }, window.SB);
          if (!C) throw new Error('No component ' + n.c);
          return h.apply(null, [C, n.p].concat((n.k || []).map(el)));
        }
        ReactDOM.createRoot(document.getElementById('root')).render(el(${JSON.stringify(board.tree).replace(/</g, '\\u003c')}));
      </script></body></html>`;
  }

  (async () => {
    const browser = await launch();
    const out = {};
    for (const board of job.boards) {
      const tab = await browser.newPage({ viewport: { width: board.width, height: 900 } });
      const errors = [];
      const broken = [];
      tab.on('pageerror', (e) => errors.push(e.message));
      // a failed load is reported once, below, as a broken file; the console's own line for it is noise
      tab.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(m.text().slice(0, 200)); });
      await tab.route('**/*', (route) => {
        const url = new URL(route.request().url());
        if (url.origin + '/' !== ORIGIN) return route.continue();  // web fonts; when the network is closed, the fallback font is measured
        if (url.pathname === '/board') return route.fulfill({ contentType: 'text/html', body: page(board) });
        const name = url.pathname.startsWith('/client/') ? decodeURIComponent(url.pathname.slice(8)) : null;
        const file = name ? (board.assets || {})[name] : find(decodeURIComponent(url.pathname).replace(/^\/+/, ''));
        if (!file || !fs.existsSync(file)) { broken.push(decodeURIComponent(url.pathname)); return route.fulfill({ status: 404, body: '' }); }
        return route.fulfill({ contentType: TYPES[path.extname(file).toLowerCase()] || 'application/octet-stream', body: fs.readFileSync(file) });
      });
      await tab.goto(ORIGIN + 'board', { waitUntil: 'load' });
      await tab.waitForTimeout(1500);
      const result = await tab.evaluate(() => {
        const root = document.getElementById('root');
        const sections = {};
        document.querySelectorAll('[data-section-id]').forEach((s) => { sections[s.getAttribute('data-section-id')] = Math.ceil(s.getBoundingClientRect().height); });
        const images = [...document.images].filter((i) => i.complete && i.naturalWidth === 0).map((i) => i.getAttribute('src'));
        return { height: Math.ceil(root.scrollHeight), sections, images };
      });
      out[board.file] = { height: result.height, sections: result.sections, errors, broken: [...new Set(broken.concat(result.images))] };
      await tab.close();
    }
    await browser.close();
    fs.writeFileSync(outFile, JSON.stringify(out, null, 1) + '\n');
    const bad = Object.values(out).some((b) => b.errors.length || b.broken.length);
    console.log(Object.entries(out).map(([f, b]) => `${f} ${b.height}px${b.errors.length ? ' errors ' + b.errors.length : ''}${b.broken.length ? ' broken ' + b.broken.length : ''}`).join('\n'));
    process.exit(bad ? 1 : 0);
  })().catch((e) => { console.error(e.stack || String(e)); process.exit(2); });
}

const COMMANDS = { check: checkReviewPage, site: checkSiteReview, measure: measureSiteReview };

if (require.main === module) {
  const command = COMMANDS[process.argv[2]];
  if (!command) {
    console.error('usage: node site_review.cjs check|site|measure ... (see the comment at the top of this file)');
    process.exit(2);
  }
  // each command reads its own arguments from process.argv, as when it was a script of its own
  process.argv.splice(2, 1);
  command();
}

module.exports = { launch, kitsRoot, layoutProblems, scrollThrough };
