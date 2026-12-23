// Rendered-page colors, fonts and images (usage: references/site-scan.md); URLs lose query strings because some browser tools hide them.
(async () => {
  const abs = u => { try { const x = new URL(u, location.href); return x.protocol.startsWith('http') ? x.origin + x.pathname : null } catch (e) { return null } };
  for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 120)) }
  window.scrollTo(0, 0); await new Promise(r => setTimeout(r, 600));
  const images = new Map();
  const addImage = (url, kind, extra = {}) => { const u = abs(url); if (!u) return; if (!images.has(u)) images.set(u, { url: u, kind, ...extra }) };
  document.querySelectorAll('img').forEach(i => {
    const best = (i.srcset || '').split(',').map(s => s.trim().split(/\s+/)).filter(p => p[0]).sort((a, b) => parseInt(b[1] || 0) - parseInt(a[1] || 0))[0];
    addImage(best ? best[0] : (i.currentSrc || i.src || i.dataset.src || i.dataset.lazySrc), i.closest('header,nav') ? 'header image' : i.closest('footer') ? 'footer image' : 'image', { alt: i.alt || '', w: i.naturalWidth, h: i.naturalHeight });
  });
  document.querySelectorAll('picture source').forEach(s => (s.srcset || '').split(',').forEach(p => addImage(p.trim().split(/\s+/)[0], 'picture source')));
  document.querySelectorAll('*').forEach(e => { const b = getComputedStyle(e).backgroundImage; (b.match(/url\(["']?([^"')]+)/g) || []).forEach(m => addImage(m.replace(/url\(["']?/, ''), 'background')) });
  document.querySelectorAll('link[rel*=icon]').forEach(l => addImage(l.href, 'favicon', { sizes: l.sizes + '' }));
  const og = document.querySelector('meta[property="og:image"]'); if (og) addImage(og.content, 'share image');
  const svgs = [...document.querySelectorAll('header svg, a[class*=logo] svg')].length;

  const hex = c => { const m = c && c.match(/rgba?\((\d+),\s*(\d+),\s*(\d+)(?:,\s*([\d.]+))?\)/); if (!m || (m[4] && +m[4] < 0.5)) return null; return '#' + [m[1], m[2], m[3]].map(v => (+v).toString(16).padStart(2, '0')).join('') };
  // The words as a visitor reads them: a line break or a new block is a space, and so is "Fresh" beside "Food" in two elements.
  const words = e => { let out = '', edge = false; const walk = n => { for (const c of n.childNodes) {
    if (c.nodeType === 3) { if (edge && /[\p{Ll}\d.,!?;:)]$/u.test(out) && /^\p{Lu}/u.test(c.data)) out += ' '; if (c.data) { out += c.data; edge = false } }
    else if (c.nodeType === 1 && !/^(script|style)$/i.test(c.tagName)) { const gap = /^br$/i.test(c.tagName) || !/^(inline|contents|none)/.test(getComputedStyle(c).display) ? ' ' : '';
      out += gap; edge = true; walk(c); out += gap; edge = true } } }; walk(e); return out.replace(/\s+/g, ' ').trim() };
  // The element that holds a heading's text: a page builder often colors a span or a link inside it.
  const textOf = e => ownText(e) ? e : [...e.querySelectorAll('*')].find(ownText) || e;
  const ORDER = ['button background', 'heading text', 'link text', 'header background', 'button text', 'button border', 'footer background'], rank = w => ORDER.indexOf(w) < 0 ? ORDER.length : ORDER.indexOf(w);
  const colors = {};
  const addColor = (h, where) => { if (!h) return; const c = colors[h] = colors[h] || { hex: h, count: 0, uses: {} }; c.count++; c.uses[where] = (c.uses[where] || 0) + 1 };
  const BAR = ['class*=cookie', 'id*=cookie', 'class*=consent', 'id*=consent'].map(a => `:not(html):not(body)[${a}]`).join(',');
  // Only what a visitor sees counts: no closed menu or popup, no cookie bar, and a text color only where there is text.
  const seen = e => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && getComputedStyle(e).visibility !== 'hidden' && !e.closest(BAR) };
  const ownText = e => [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim());
  const BUTTON = 'button,input[type=submit],input[type=button],.et_pb_button,.wp-block-button__link,.wp-element-button,.elementor-button,a[class*=button],a[class*=btn]';
  document.querySelectorAll('*').forEach(e => {
    if (!seen(e)) return;
    const s = getComputedStyle(e), t = e.tagName.toLowerCase();
    const area = e.closest(BUTTON) ? 'button' : e.closest('h1,h2,h3,h4,h5,h6') ? 'heading' : e.closest('header') ? 'header' : e.closest('footer') ? 'footer' : e.closest('a') ? 'link' : 'body';
    addColor(hex(s.backgroundColor), area + ' background'); if (ownText(e) || t === 'input') addColor(hex(s.color), area + ' text');
    if (s.borderTopWidth !== '0px') addColor(hex(s.borderTopColor), area + ' border');
    (s.backgroundImage.match(/rgba?\([^)]+\)/g) || []).forEach(c => addColor(hex(c), area + ' gradient'));
    if (t === 'path' || t === 'svg' || t === 'circle') addColor(hex(s.fill), area + ' icon');
  });
  const variables = {};
  for (const sheet of document.styleSheets) { let rules; try { rules = sheet.cssRules } catch (e) { continue }
    for (const r of rules) if (r.style && /^(:root|body|html)/.test(r.selectorText || '')) for (const p of r.style) if (p.startsWith('--')) { const v = r.style.getPropertyValue(p).trim(); if (/^#[0-9a-f]{3,8}$|^rgb/i.test(v)) variables[p] = v } }

  const logoColors = [];
  const logo = document.querySelector('header img, a[class*=logo] img, img[class*=logo]');
  if (logo && logo.complete) { try {
    const c = document.createElement('canvas'), x = c.getContext('2d'); c.width = 64; c.height = 64 * logo.naturalHeight / logo.naturalWidth || 64;
    x.drawImage(logo, 0, 0, c.width, c.height); const d = x.getImageData(0, 0, c.width, c.height).data, bins = {};
    for (let i = 0; i < d.length; i += 4) { if (d[i + 3] < 200) continue; const [r, g, b] = [d[i], d[i + 1], d[i + 2]]; if (Math.max(r, g, b) - Math.min(r, g, b) < 30) continue;
      const k = [r, g, b].map(v => Math.round(v / 24) * 24).map(v => Math.min(v, 255).toString(16).padStart(2, '0')).join(''); bins[k] = (bins[k] || 0) + 1 }
    Object.entries(bins).sort((a, b) => b[1] - a[1]).slice(0, 5).forEach(([k, n]) => logoColors.push({ hex: '#' + k, pixels: n }));
  } catch (e) { logoColors.push({ error: 'logo is on another domain; sample it after download' }) } }

  // The look most of the page has, not the first element's: the first heading is often white on a photo, the first button a menu's.
  const most = list => { const n = new Map(); list.filter(Boolean).forEach(v => n.set(v, (n.get(v) || 0) + 1)); return ([...n].sort((a, b) => b[1] - a[1])[0] || [])[0] };
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const colored = h => h && Math.max(...rgb(h)) - Math.min(...rgb(h)) >= 30, nearWhite = h => h && Math.min(...rgb(h)) >= 225;
  const css = (e, k) => getComputedStyle(e)[k], shown = q => [...document.querySelectorAll(q)].filter(seen), inPage = e => !e.closest('header,footer');
  const buttons = shown(BUTTON), fill = e => hex(css(e, 'backgroundColor'));
  const main = most(buttons.map(fill).filter(colored)) || most(buttons.map(fill).filter(f => f && !nearWhite(f)));
  const same = main ? buttons.filter(e => fill(e) === main) : buttons, btn = same[0], bs = btn && getComputedStyle(btn);
  const levels = ['h2', 'h1', 'h3'].map(q => shown(q).filter(e => inPage(e) && words(e)).map(textOf)), notWhite = e => !nearWhite(hex(css(e, 'color')));
  const dark = (levels.find(l => l.some(notWhite)) || []).filter(notWhite), hs = dark.length ? dark : levels.find(l => l.length) || [];
  const paras = shown('p,li').filter(e => inPage(e) && ownText(e)), bodyOf = k => most(paras.map(e => css(e, k))) || css(document.body, k);

  // The Google fonts the page loads, by name and weight (a link's query string would be hidden by some browser tools).
  // An italic is written 400italic, the css link form (site_styles.py font_weights and link_weights read them the same way).
  const weightsIn = (s, italic) => { s = s.replace(/\b(normal|regular)\b/g, '400').replace(/\bbold(?=italic|\b)/g, '700'); const m = s.match(/\b(\d{3,4})(?:\.\.|\s+)(\d{3,4})\b/); let out = [];
    if (m) for (let w = +m[1]; w <= +m[2]; w += 100) out.push(w + ''); else out = s.match(/\b\d{3,4}(?!\d)/g) || ['400']; return out.map(w => w + (italic ? 'italic' : '')) };
  const linkWeights = axes => { const at = axes.indexOf('@'); if (at < 0) return axes.split(':')[0].split(',').flatMap(one => weightsIn(one, /\di$|italic$/.test(one.trim())));
    const names = axes.slice(0, at).split(','); return axes.slice(at + 1).split(';').flatMap(one => { const v = one.split(','), axis = n => names.includes(n) ? v[names.indexOf(n)] || '' : ''; return weightsIn(axis('wght'), axis('ital') === '1') }) };
  const google = {}, addFont = (name, weights) => { const f = (name || '').replace(/["']/g, '').trim(); if (f) google[f] = [...new Set([...(google[f] || []), ...(weights || [])])].sort() };
  const fontLink = u => { try { new URL(u, location.href).searchParams.getAll('family').forEach(v => v.split('|').forEach(p => { const [f, ...w] = p.split(':'); addFont(f, linkWeights(w.join(':'))) })) } catch (e) { /* not a link */ } };
  document.querySelectorAll('link[href*="fonts.googleapis"]').forEach(l => fontLink(l.href));
  for (const sheet of document.styleSheets) { let rules; try { rules = sheet.cssRules } catch (e) { continue }
    for (const r of rules || []) { if (/fonts\.googleapis/.test(r.href || '')) fontLink(r.href);
      else if (r.style && /^@font-face/.test(r.cssText || '') && /fonts\.gstatic/.test(r.cssText)) addFont(r.style.getPropertyValue('font-family'), weightsIn(r.style.getPropertyValue('font-weight'), /italic/.test(r.style.getPropertyValue('font-style')))) } }
  window.__scan = {
    page: abs(location.href), title: document.title,
    images: [...images.values()],
    colors: Object.values(colors).sort((a, b) => b.count - a.count).map(c => ({ hex: c.hex, count: c.count, uses: c.uses, where: Object.keys(c.uses).sort((a, b) => rank(a) - rank(b)).slice(0, 5).join(', ') })),
    variables, logoColors, inlineSvgLogos: svgs,
    fonts: { heading: most(hs.map(e => css(e, 'fontFamily'))), headingWeight: most(hs.map(e => css(e, 'fontWeight'))), headingCase: most(hs.map(e => css(e, 'textTransform'))),
      headingColor: most(dark.map(e => hex(css(e, 'color')))) || null, body: bodyOf('fontFamily'), bodyColor: hex(bodyOf('color')),
      googleFonts: Object.entries(google).map(([family, weights]) => ({ family, weights })) },
    button: bs && { text: (words(btn) || btn.value || '').slice(0, 30), radius: most(same.map(e => css(e, 'borderRadius'))), background: hex(bs.backgroundColor), color: hex(bs.color), case: bs.textTransform, weight: bs.fontWeight, border: bs.borderTopWidth + ' ' + hex(bs.borderTopColor) },
    headings: [...document.querySelectorAll('h1,h2,h3')].slice(0, 12).map(e => words(e).slice(0, 80)).filter(Boolean),
    links: [...new Set([...document.querySelectorAll('header a, nav a')].map(a => abs(a.href)).filter(u => u && u.startsWith(location.origin)))].slice(0, 40),
    footerLinks: [...new Set([...document.querySelectorAll('footer a')].map(a => abs(a.href)).filter(u => u && u.startsWith(location.origin)))].slice(0, 40)
  };
  window.__scanPart = (k, from = 0, n = 25) => JSON.stringify(Array.isArray(window.__scan[k]) ? window.__scan[k].slice(from, from + n) : window.__scan[k]);
  // One image as a small JPEG data URL, read the way this page loaded it; another site that refuses CORS gives an error line.
  window.__thumb = async (i, width = 200) => { const m = window.__scan.images[i]; if (!m) return 'error: no image ' + i;
    try { const blob = await (await fetch(m.url)).blob();
      if (/svg/.test(blob.type)) return JSON.stringify({ url: m.url, thumb: 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(await blob.text()))) });
      const b = await createImageBitmap(blob), c = document.createElement('canvas'), s = Math.min(1, width / b.width);
      c.width = Math.max(1, Math.round(b.width * s)); c.height = Math.max(1, Math.round(b.height * s)); c.getContext('2d').drawImage(b, 0, 0, c.width, c.height);
      return JSON.stringify({ url: m.url, thumb: c.toDataURL('image/jpeg', 0.7) }) } catch (e) { return 'error: ' + m.url + ': ' + e.message } };
  return JSON.stringify({ page: window.__scan.page, images: window.__scan.images.length, colors: window.__scan.colors.length, variables: Object.keys(variables).length, logoColors: logoColors.length, links: window.__scan.links.length });
})()
