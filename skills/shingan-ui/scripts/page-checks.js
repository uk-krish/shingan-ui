// Run in the page after dom-probe.js has been evaluated there. Returns the headings, the controls and the DOM probe result for the current viewport.
() => ({
  url: location.href,
  viewport: [innerWidth, innerHeight],
  probe: window.tellsProbe({ minTarget: 44 }),
  headings: [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].map(h => ({ level: +h.tagName[1], text: h.innerText.trim().slice(0, 40) })),
  controls: [...document.querySelectorAll('button,a[href],input,select,textarea,[role=button]')].map(e => {
    const s = getComputedStyle(e), r = e.getBoundingClientRect();
    return { tag: e.tagName.toLowerCase(), text: (e.innerText || e.value || e.placeholder || '').trim().slice(0, 30),
             w: Math.round(r.width), h: Math.round(r.height), radius: s.borderRadius, bg: s.backgroundColor, fontSize: s.fontSize, outline: s.outlineStyle };
  })
})
