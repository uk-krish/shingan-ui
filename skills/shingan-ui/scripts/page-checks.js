// Run in the page after dom-probe.js has been evaluated there. Returns headings, controls, the DOM probe,
// and (2.6) the style inventory per role, fonts that failed, leftover text, broken or stretched images,
// same-origin links, and date and money samples for the consistency pass.
() => {
  const visible = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
  const fam = f => (f || '').split(',')[0].trim().replace(/^["']|["']$/g, '');
  const texts = [];
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const p = n.parentElement, t = n.textContent.trim();
    if (t && p && !p.closest('script,style,noscript,template,code,pre,kbd,samp') && visible(p)) texts.push(t);
  }
  const LEFT = [/\bundefined\b/, /\bNaN\b/, /\bnull\b/, /\[object Object\]/, /Invalid Date/, /lorem ipsum/i, /\bTODO\b/, /\bFIXME\b/, /\{\{[^}]*\}\}/, /\$\{[^}]*\}/];
  const leftovers = [];
  for (const t of texts) for (const rx of LEFT) { const m = t.match(rx); if (m && leftovers.length < 30) leftovers.push({ match: m[0], text: t.slice(0, 60) }); }
  const ROLES = [['h1', 'h1'], ['h2', 'h2'], ['h3', 'h3'], ['h4', 'h4'], ['h5', 'h5'], ['h6', 'h6'], ['body', 'p,li'], ['label', 'label'],
    ['button', 'button,[role=button],input[type=submit],input[type=button],input[type=reset]'],
    ['input', 'input:not([type=hidden]):not([type=submit]):not([type=button]):not([type=reset]):not([type=checkbox]):not([type=radio]),select,textarea'],
    ['link', 'a[href]:not([role=button])'], ['icon', 'button svg,a svg,button img,a img']];
  const styles = [];
  for (const [role, sel] of ROLES) {
    let k = 0;
    for (const e of document.querySelectorAll(sel)) {
      if (k >= 25 || !visible(e)) continue;
      const s = getComputedStyle(e), r = e.getBoundingClientRect();
      if (role === 'icon' && (r.width > 48 || r.height > 48)) continue;
      k++;
      styles.push({ role, text: (e.innerText || e.value || e.getAttribute('aria-label') || '').trim().slice(0, 30), fontFamily: fam(s.fontFamily),
        fontSize: s.fontSize, fontWeight: s.fontWeight, lineHeight: s.lineHeight, letterSpacing: s.letterSpacing, color: s.color,
        bg: s.backgroundColor, radius: s.borderRadius, padding: s.padding, border: s.border, shadow: s.boxShadow,
        height: Math.round(r.height), width: Math.round(r.width) });
    }
  }
  const broken = [], stretched = [];
  for (const img of document.querySelectorAll('img')) {
    if (!visible(img) || (!img.getAttribute('src') && !img.getAttribute('srcset'))) continue;  // lazy placeholders have nothing to load yet
    const id = img.id || (img.getAttribute('src') || '').slice(0, 60), r = img.getBoundingClientRect();
    if (img.complete && img.naturalWidth === 0) { broken.push({ id, alt: img.alt }); continue; }
    const fit = getComputedStyle(img).objectFit;
    if (img.naturalWidth && !['cover', 'contain', 'scale-down'].includes(fit)) {
      const want = img.naturalWidth / img.naturalHeight, got = r.width / r.height;
      if (Math.abs(got - want) / want > 0.1) stretched.push({ id, natural: [img.naturalWidth, img.naturalHeight], shown: [Math.round(r.width), Math.round(r.height)] });
    }
  }
  // layout (2.12): text that is cut off, broken in the middle of a word, shown as a title twice, or drawn over other text
  const label = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (typeof e.className === 'string' && e.className.trim() ? '.' + e.className.trim().split(/\s+/)[0] : '');
  const own = e => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim();
  const INTER = 'a[href],button,[role=button],[role=tab],[role=link],input,select,textarea,summary';
  const clipper = e => { for (let a = e.parentElement; a && a !== document.body && a !== document.documentElement; a = a.parentElement) { const o = getComputedStyle(a); if (/(hidden|clip|auto|scroll)/.test(o.overflowX + o.overflowY)) return [a, /(auto|scroll)/.test(o.overflowX)]; } return null; };
  const W = innerWidth, pageScrolls = document.documentElement.scrollWidth > W + 1;
  const cutOff = [], seenCut = new Set();
  for (const e of document.body.querySelectorAll('*')) {
    if (cutOff.length >= 20) break;
    if (!visible(e) || e.closest('select,option,svg,script,style')) continue;
    const t = (e.matches(INTER) ? (e.innerText || e.value || e.getAttribute('aria-label') || '') : own(e)).trim();
    const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (!t || r.width <= 1 || r.height <= 1 || +cs.opacity === 0) continue;
    let why = null;
    if (/(hidden|clip)/.test(cs.overflowX) && cs.textOverflow !== 'ellipsis' && !e.children.length && e.scrollWidth > e.clientWidth + 1) why = 'the text is wider than its box and the rest is hidden';
    if (!why) { const c = clipper(e); if (c) { const ar = c[0].getBoundingClientRect();
      const partly = (r.right > ar.right + 1 && r.left < ar.right - 1) || (r.left < ar.left - 1 && r.right > ar.left + 1);
      if (partly && (!c[1] || e.matches(INTER))) why = 'partly outside ' + label(c[0]) + (c[1] ? ' (a row that scrolls)' : ' (hidden, cannot scroll)'); } }
    if (!why && !pageScrolls && ((r.right > W + 1 && r.left < W - 1) || (r.left < -1 && r.right > 1))) why = 'cut by the screen edge';
    if (why && !seenCut.has(t + why)) { seenCut.add(t + why); cutOff.push({ text: t.slice(0, 40), where: label(e), why }); }
  }
  const brokenWords = [], seenW = new Set(); let nWords = 0;
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = tw.nextNode()) && nWords < 400;) {
    const p = n.parentElement; if (!p || !visible(p) || p.closest('script,style,noscript,template,code,pre,textarea')) continue;
    const re = /\S{4,30}/g; let m;
    while ((m = re.exec(n.textContent)) && nWords < 400) {
      nWords++; const w = m[0], rg = document.createRange(); rg.setStart(n, m.index); rg.setEnd(n, m.index + w.length);
      if (rg.getClientRects().length < 2) continue;
      let prev = null, bad = false;
      for (let i = 0; i < w.length; i++) { rg.setStart(n, m.index + i); rg.setEnd(n, m.index + i + 1); const rc = rg.getClientRects()[0]; if (!rc) continue;
        if (prev !== null && rc.top - prev > 2 && !/[-\u2010-\u2014\/]/.test(w[i - 1])) bad = true; prev = rc.top; }
      if (bad && !seenW.has(w)) { seenW.add(w); brokenWords.push({ text: w, where: label(p) }); }
    }
  }
  const TITLE = e => !e.matches(INTER) && !e.closest(INTER) && visible(e) && own(e).length >= 2 && own(e).length <= 40 &&
    (/^H[1-6]$/.test(e.tagName) || e.getAttribute('role') === 'heading' || (parseFloat(getComputedStyle(e).fontSize) >= 20 && +getComputedStyle(e).fontWeight >= 600)) && e.getBoundingClientRect().top + scrollY < 320;
  const byTitle = new Map();
  for (const e of document.body.querySelectorAll('*')) if (TITLE(e)) { const k = own(e).toLowerCase().replace(/\s+/g, ' '); byTitle.set(k, [...(byTitle.get(k) || []), label(e)]); }
  const duplicateTitles = [...byTitle].filter(([, v]) => v.length > 1).slice(0, 10).map(([k, v]) => ({ text: k, where: v.join(' and ') }));
  const leaves = [...document.body.querySelectorAll('*')].filter(e => !e.children.length && own(e) && visible(e) && !e.closest('svg,select,option,script,style,[aria-hidden=true]') && +getComputedStyle(e).opacity > 0).slice(0, 300);
  const boxes = leaves.map(e => [e, e.getBoundingClientRect()]), overlaps = [];
  for (let i = 0; i < boxes.length && overlaps.length < 10; i++) for (let j = i + 1; j < boxes.length && overlaps.length < 10; j++) {
    const a = boxes[i][1], b = boxes[j][1], iw = Math.min(a.right, b.right) - Math.max(a.left, b.left), ih = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (iw > 1 && ih > 1 && iw * ih > 0.3 * Math.min(a.width * a.height, b.width * b.height)) overlaps.push({ text: own(boxes[i][0]).slice(0, 40), other: own(boxes[j][0]).slice(0, 40), where: label(boxes[i][0]) + ' and ' + label(boxes[j][0]) });
  }
  const links = [...new Set([...document.querySelectorAll('a[href]')].map(a => a.href.split('#')[0])
    .filter(h => { try { return new URL(h).origin === location.origin; } catch (_) { return false; } }))].slice(0, 100);
  // year lists (2.14): only the first and last year are reported; whether the range makes sense depends on what the field is for
  const yearLists = [];
  for (const e of document.querySelectorAll('select,[role=listbox]')) {
    const all = [...e.querySelectorAll('option,[role=option]')].map(o => o.textContent.trim()), ys = all.filter(x => /^(19|20|21)\d\d$/.test(x)).map(Number);
    if (!visible(e) || ys.length < 3 || ys.length < all.length - 1) continue;  // one other option may be a prompt such as Choose
    const l = e.labels && e.labels[0], own1 = l && [...l.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').trim();
    yearLists.push({ label: (own1 || e.getAttribute('aria-label') || e.name || e.id || 'year list').slice(0, 40), first: Math.min(...ys), last: Math.max(...ys) });
  }
  const MON = '(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*';
  const DATE = new RegExp('\\b\\d{4}-\\d{2}-\\d{2}\\b|(?<![\\d.])\\d{1,2}[/.-]\\d{1,2}[/.-]\\d{4}(?![\\d.])|(?<![\\d.])\\d{1,2}/\\d{1,2}/\\d{2}(?![\\d.])|\\b' + MON + ' \\d{1,2},? \\d{4}\\b|\\b\\d{1,2} ' + MON + ',? \\d{4}\\b', 'g');
  const MONEY = /(?:₹|Rs\.?|INR|\$|€|£)\s?\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s?(?:INR|USD|EUR)\b/g;
  const all = texts.join('\n');
  return {
    url: location.href,
    viewport: [innerWidth, innerHeight],
    probe: window.tellsProbe({ minTarget: 44 }),
    headings: [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(h => ({ level: +h.tagName[1], text: h.innerText.trim().slice(0, 40) })),
    controls: [...document.querySelectorAll('button,a[href],input,select,textarea,[role=button]')].map(e => {
      const s = getComputedStyle(e), r = e.getBoundingClientRect();
      return { tag: e.tagName.toLowerCase(), text: (e.innerText || e.value || e.placeholder || '').trim().slice(0, 30),
               w: Math.round(r.width), h: Math.round(r.height), radius: s.borderRadius, bg: s.backgroundColor, fontSize: s.fontSize, outline: s.outlineStyle };
    }),
    styles,
    fonts: { used: [...new Set(styles.map(s => s.fontFamily))], failed: [...new Set([...document.fonts].filter(f => f.status === 'error').map(f => fam(f.family)))] },
    leftovers,
    labels: [...document.querySelectorAll('label,legend,th')].filter(visible).map(e => ({ text: e.innerText.trim().replace(/\s+/g, ' ').slice(0, 40) })).filter(x => x.text),
    layout: { cutOff, brokenWords, duplicateTitles, overlaps },
    images: { broken, stretched },
    yearLists,
    links,
    formats: { dates: (all.match(DATE) || []).slice(0, 20), money: (all.match(MONEY) || []).slice(0, 20) }
  };
}
