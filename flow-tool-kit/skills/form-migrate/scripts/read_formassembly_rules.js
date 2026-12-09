// Read only, nothing written to the page; queries go through document (the page replaces its form's querySelectorAll).
(() => {
  const all = (selector) => Array.prototype.slice.call(document.querySelectorAll(selector));
  const text = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim().slice(0, 40) : '');
  const label = (id) => text(document.querySelector('label[for="' + id + '"]') || document.getElementById(id + '-L'));
  const lines = [];
  for (const el of all('form [data-condition]')) lines.push('R ' + el.id + ' ' + el.getAttribute('data-condition'));
  for (const el of all('form input, form select, form textarea, form span.choices')) {
    if (!/^tfa_\d+$/.test(el.id) || el.closest('span.choices') !== null && el.tagName === 'INPUT') continue;
    const cls = el.getAttribute('class') || '';
    const formula = (cls.match(/formula=(.*?)(?=\s+(?:readonly|calc-[\w-]+|validate-[\w-]+|required)\b|\s*$)/) || [])[1];
    const kind = el.getAttribute('type') === 'hidden' || el.closest('.wf-acl-hidden') ? 'H' : 'Q';
    const flags = [/\brequired\b/.test(cls) || el.getAttribute('aria-required') === 'true' ? 'required' : '',
      (cls.match(/\bvalidate-[\w-]+/) || [''])[0], (cls.match(/\bcalc-[\w-]+/) || [''])[0]].filter(Boolean).join(' ');
    lines.push(kind + ' ' + el.id + ' ' + (el.getAttribute('type') || el.tagName.toLowerCase()) + ' ' + label(el.id) + (flags ? ' | ' + flags : ''));
    if (formula) lines.push('F ' + el.id + ' ' + formula);
  }
  const named = new Set(lines.filter((l) => l[0] === 'R').join(' ').match(/tfa_\d+/g) || []);
  for (const id of named) {
    const el = document.getElementById(id);
    if (el && /^(OPTION|INPUT)$/.test(el.tagName)) lines.push('C ' + id + ' ' + (label(id) || text(el) || el.getAttribute('title') || ''));
  }
  for (const script of Array.prototype.filter.call(document.scripts, (s) => !s.src)) {
    if (!/tfa_/.test(script.textContent)) continue;
    lines.push('S ' + Array.from(new Set(script.textContent.match(/tfa_[1-9]\d*/g) || [])).join(' '));
    // Chrome withholds results that look like cookie or query string data, so such strings and the word cookie are masked.
    const code = script.textContent
      .replace(/(['"`])(?:\\.|(?!\1)[^\\\n])*\1/g, (s) => (/https?:|[?&;]\s*[\w.-]+=|cookie/i.test(s) ? '"STRING"' : s))
      .replace(/cookie/gi, 'ck').replace(/\s+/g, ' ').trim();
    lines.push('J ' + (code.length > 6000 ? code.slice(0, 6000) + ' [cut at 6000 of ' + code.length + ' characters]' : code));
  }
  window.__ftkRules = lines.join('\n');
  return window.__ftkRules.length;
})();
