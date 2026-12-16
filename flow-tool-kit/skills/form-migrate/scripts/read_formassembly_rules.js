// Read only, nothing written to the page; queries go through document (the page replaces its form's querySelectorAll).
(() => {
  const all = (selector) => Array.prototype.slice.call(document.querySelectorAll(selector));
  // Whole words, never cut: the capture takes its labels and text blocks from these lines, not from Chrome's reading tools,
  // where the 2.2.51 chat's intro and two labels stopped at 100 characters (issue 511)
  const text = (el) => (el ? el.textContent.replace(/\s+/g, ' ').trim() : '');
  const label = (id) => text(document.querySelector('label[for="' + id + '"]') || document.getElementById(id + '-L'));
  const lines = [];
  for (const el of all('form [data-condition]')) lines.push('R ' + el.id + ' ' + el.getAttribute('data-condition'));
  // Each text block (an intro, a release) whole, as plain text: its words, never its markup
  for (const el of all('form div.htmlSection')) if (el.id) lines.push('T ' + el.id + ' ' + (el.innerText || el.textContent).replace(/\s+/g, ' ').trim());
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
    // Only the ids: Chrome withholds script code as cookie or query string data (issue 359), so the code is never returned.
    if (/tfa_/.test(script.textContent)) lines.push('S ' + Array.from(new Set(script.textContent.match(/tfa_[1-9]\d*/g) || [])).join(' '));
  }
  // The form's own save and resume ("Save my progress and resume later"): one P line, so the rebuilt form keeps Save Progress.
  if (document.querySelector('.saveAndResume, [id^="tfa_saveForLater"], a[href*="/forms/resume/"]')) lines.push('P save_and_resume');
  window.__ftkRules = lines.join('\n');
  return window.__ftkRules.length;
})();
