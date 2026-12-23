// Read only, nothing written; only what the FormAssembly reader needs, in capture_public.py's short form (--chrome, issue 517).
// Run as the second action of one browser_batch, after navigate (capture_public.py prints the whole batch, issue 557).
(() => {
  const TAGS = /^(div|fieldset|legend|label|span|select|option|input|textarea|table|thead|tbody|tr|th|td|h2|h3|p|ul|ol|li)$/;
  const SKIP = /^(script|style|noscript|svg|iframe|img|button|template|link|meta|object|canvas|br)$/;
  const CLASSES = /^(section|pageSection|repeat|oneField|choices|htmlSection|group|inline|column|validate-[\w-]+|calc-[\w-]+|calcval-\S+|readonly|wf-acl-hidden)$/;
  const OTHER = ['data-repeatlabel', 'data-tfa-check-label-for', 'data-filter-control', 'data-filter-dependent', 'data-default-value'];
  const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/\|/g, '&#124;').replace(/\*/g, '&#42;');
  const words = (el) => el.textContent.replace(/\s+/g, ' ').trim();
  const short = (el, tag, cls) => {
    const at = (a) => el.getAttribute(a) || '';
    const t = [];
    const tfa = (mark, name) => { const v = at(name); if (v) t.push(/^tfa_[\w-]+$/.test(v) ? mark + v.slice(4) : name + '="' + esc(v) + '"'); };
    if (!(tag === 'label' && el.hasAttribute('for'))) tfa('#', 'id');
    tfa('@', 'for');
    if (at('aria-required') === 'true') t.push('!');
    if (el.hasAttribute('required')) t.push('required');
    if (el.hasAttribute('readonly')) t.push('readonly');
    if (at('type')) t.push(':' + at('type'));
    const kept = cls.split(/\s+/).filter((c) => CLASSES.test(c) || c === 'required' && tag === 'span');
    // A formula and a custom validation's regular expression (issue 544) ride in the class, spaces and all: kept whole
    if (cls.indexOf('formula=') >= 0 || cls.indexOf('validate-custom') >= 0) t.push('class="' + esc(cls) + '"'); else if (kept.length) t.push(kept.some((c) => c.indexOf('.') >= 0) ? 'class="' + esc(kept.join(' ')) + '"' : '.' + kept.join('.'));
    const cond = at('data-condition');
    if (cond) t.push(/^`#tfa_\d+`$/.test(cond) ? '?' + cond.slice(6, -1) : 'data-condition="' + esc(cond) + '"');
    tfa('^', 'data-tfa-parent-id');
    if (/^(radio|checkbox)$/.test(at('type')) && at('title')) t.push('title="' + esc(at('title')) + '"');
    for (const a of OTHER) if (el.hasAttribute(a)) t.push(a + '="' + esc(at(a)) + '"');
    return '<' + tag + (t.length ? ' ' + t.join(' ') : '') + '>';
  };
  // A select's plain choices as runs: "412:01*31" is tfa_412 to tfa_442 labelled 01 to 31
  const choices = (select, out) => {
    let runs = [];
    const flush = () => {
      if (runs.length) out.push('<o>' + runs.map((r) => r.id + ':' + (r.n ? r.label + (r.n > 1 ? '*' + r.n : '') : esc(r.label))).join('|') + '</o>');
      runs = [];
    };
    for (const o of document.querySelectorAll('select[id="' + select.id + '"] option')) {
      if (!/^tfa_\d+$/.test(o.id)) continue;
      if (o.hasAttribute('data-condition')) {
        flush();
        out.push(short(o, 'option', '') + esc(words(o)) + '</option>');
        continue;
      }
      const id = Number(o.id.slice(4)), label = words(o), last = runs[runs.length - 1];
      const numeric = /^\d+$/.test(label);
      if (numeric && last && last.n && id === last.id + last.n && Number(label) === Number(last.label) + last.n && label.length === last.label.length) last.n += 1;
      else runs.push({ id, label, n: numeric ? 1 : 0 });
    }
    flush();
  };
  const out = [];
  const walk = (node) => {
    if (node.nodeType === 3) { const w = node.nodeValue.replace(/\s+/g, ' '); if (w.trim()) out.push(esc(w)); return; }
    if (node.nodeType !== 1) return;
    const tag = node.tagName.toLowerCase();
    const cls = node.getAttribute('class') || '';
    if (SKIP.test(tag)) { out.push(' '); return; }
    // Save my progress is the Save Progress feature, never a rule: one marker, its data-condition left out (issue 517)
    if (/\bsaveAndResume\b/.test(cls)) { if (out.indexOf('<div .saveAndResume></div>') < 0) out.push('<div .saveAndResume></div>'); return; }
    if (tag === 'input' && !/^tfa_\d+$/.test(node.id)) return;
    const named = node.hasAttribute('data-condition') || /\b(section|repeat|choices|htmlSection|wf-acl-hidden)\b/.test(cls);
    // A page's own title, and a link inside a question's or a text's words (issue 656)
    const title = /^h[1-6]$/.test(tag) && /-T$/.test(node.id), href = tag === 'a' ? node.getAttribute('href') || '' : '';
    if (title || /^(https?:|mailto:)/i.test(href) && node.closest('label,.htmlSection')) {
      out.push('<' + tag + (title ? ' id="' + node.id + '"' : ' href="' + esc(href) + '"') + '>');
      Array.prototype.forEach.call(node.childNodes, walk);
      out.push('</' + tag + '>');
      return;
    }
    if (!TAGS.test(tag) || tag === 'option' || (tag === 'div' || tag === 'span') && !named) {
      out.push(' ');
      if (tag !== 'option') Array.prototype.forEach.call(node.childNodes, walk);
      out.push(' ');
      return;
    }
    out.push(short(node, tag, cls));
    if (tag === 'input') return;
    if (tag === 'select') choices(node, out); else Array.prototype.forEach.call(node.childNodes, walk);
    out.push('</' + tag + '>');
  };
  const form = document.querySelector('form');
  if (form) Array.prototype.forEach.call(form.childNodes, walk);
  // A custom script's ids only: Chrome withholds script code as cookie or query string data (issue 359)
  for (const script of Array.prototype.filter.call(document.scripts, (s) => !s.src)) {
    if (/tfa_[1-9]/.test(script.textContent)) out.push('<!-- S ' + Array.from(new Set(script.textContent.match(/tfa_[1-9]\d*/g) || [])).join(' ') + ' -->');
  }
  // The form's own name, as the fetch reads it (issue 563): its FormAssembly heading, else the page title
  const title = words(document.querySelector('.wFormTitle') || { textContent: document.title || '' });
  if (title) out.push('<!-- T ' + esc(title) + ' -->');
  // A javascript_tool result is cut at about 1,000 characters, so the read stays in the page variable and its length N is
  // returned; the same browser_batch reads it on in parts of 900 (issue 557), and capture_public.py checks the parts add up to N
  window.__ftkRules = '<form>' + out.join('').replace(/ {2,}/g, ' ').replace(/ <a /g, '&#32;<a ').replace(/<\/a> /g, '</a>&#32;').replace(/> </g, '><').replace(/> /g, '>').replace(/ </g, '<') + '</form>';
  return window.__ftkRules.length;
})();
