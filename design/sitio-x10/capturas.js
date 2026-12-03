// Capturas de los bocetos: 390 px (página completa) y 1280 px, más el PNG del 02. Uso: node design/sitio-x10/capturas.js <carpeta_salida>
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const aqui = __dirname;
const salida = process.argv[2] || '/tmp/capturas';
fs.mkdirSync(salida, { recursive: true });
(async () => {
  const b = await chromium.launch();
  const resumen = {};
  for (const f of fs.readdirSync(aqui).filter(x => /^0[1-6].*\.html$/.test(x))) {
    const url = 'file://' + path.join(aqui, f);
    const base = f.replace('.html', '');
    if (f.startsWith('02')) {
      const p = await b.newPage({ viewport: { width: 1200, height: 630 } });
      await p.goto(url);
      await p.screenshot({ path: path.join(aqui, base + '.png'), clip: { x: 0, y: 0, width: 1200, height: 630 } });
      resumen[f] = { png: '1200x630' };
      await p.close();
      continue;
    }
    const r = {};
    for (const w of [390, 1280]) {
      const p = await b.newPage({ viewport: { width: w, height: 800 } });
      await p.goto(url);
      await p.waitForTimeout(150);
      r[w] = await p.evaluate(() => ({ alto: document.documentElement.scrollHeight, sw: document.documentElement.scrollWidth, bodysw: document.body.scrollWidth }));
      await p.screenshot({ path: path.join(salida, `${base}-${w}.png`), fullPage: true });
      await p.close();
    }
    resumen[f] = r;
  }
  console.log(JSON.stringify(resumen, null, 1));
  await b.close();
})();
