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
  const links = [...new Set([...document.querySelectorAll('a[href]')].map(a => a.href.split('#')[0])
    .filter(h => { try { return new URL(h).origin === location.origin; } catch (_) { return false; } }))].slice(0, 100);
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
    images: { broken, stretched },
    links,
    formats: { dates: (all.match(DATE) || []).slice(0, 20), money: (all.match(MONEY) || []).slice(0, 20) }
  };
}
