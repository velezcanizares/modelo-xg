// Alturas por bloque a 390 px. Uso: node design/sitio-x10/medir.js 01-previa.html
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 390, height: 800 } });
  await p.goto('file://' + path.join(__dirname, process.argv[2] || '01-previa.html'));
  const r = await p.evaluate(() => [...document.querySelectorAll('header,.hero,.mini,main>section,main>p,footer,.k,.fig,details.g,.fm,.h2h')]
    .map(e => [e.tagName + '.' + e.className + '#' + e.id, Math.round(e.getBoundingClientRect().top + scrollY), Math.round(e.getBoundingClientRect().height)]));
  r.forEach(x => console.log(x.join('  ')));
  await b.close();
})();
