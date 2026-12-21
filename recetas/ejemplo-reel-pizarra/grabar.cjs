// Graba el pizarrón cuadro por cuadro. El alto del recorte sale del spec (944: la franja de arriba).
//
// Uso: node grabar.cjs spec_cuerpo.json fotos 3.5 12 40          -> fotos/<spec>_t_3.50.png
//      node grabar.cjs spec_cuerpo.json cuadros <desde> <hasta>  -> cuadros/<spec>/f_00000.jpg ...
//      --alto=N fuerza otro alto de ventana (por ejemplo 1920, para un tramo a pantalla completa)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), url = require('url');
const AQUI = __dirname, FPS = 30;

(async () => {
  const crudos = process.argv.slice(2);
  const forzado = crudos.find(a => a.startsWith('--alto='));
  const [archivoSpec, modo, ...args] = crudos.filter(a => !a.startsWith('--'));
  const spec = JSON.parse(fs.readFileSync(path.join(AQUI, archivoSpec), 'utf8'));
  if (forzado) spec.alto = Number(forzado.split('=')[1]);
  const nombre = path.basename(archivoSpec, '.json') + (forzado ? '_' + spec.alto : '');
  const recorte = { x: 0, y: 0, width: 1080, height: spec.alto };
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  p.on('pageerror', e => console.log('ERROR pagina:', e.message));
  await p.goto(url.pathToFileURL(path.join(AQUI, 'pizarra.html')).href, { waitUntil: 'domcontentloaded' });
  await p.waitForFunction(() => window.rough && window.iniciar);
  const n = await p.evaluate(s => window.iniciar(s), spec);
  console.log(nombre, 'elementos', n, '· recorte', recorte.width + 'x' + recorte.height);
  if (modo === 'fotos') {
    const out = path.join(AQUI, 'fotos'); fs.mkdirSync(out, { recursive: true });
    for (const a of args) {
      const t = parseFloat(a);
      await p.evaluate(t => { window.render(t); }, t);
      await p.screenshot({ path: path.join(out, `${nombre}_t_${t.toFixed(2)}.png`), clip: recorte });
    }
  } else {
    const out = path.join(AQUI, 'cuadros', nombre); fs.mkdirSync(out, { recursive: true });
    const desde = +args[0], hasta = Math.min(+args[1], Math.ceil(spec.fin * FPS) + 2);
    for (let f = desde; f < hasta; f++) {
      await p.evaluate(t => { window.render(t); }, f / FPS);
      await p.screenshot({ path: path.join(out, `f_${String(f).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 93, clip: recorte });
      if (f % 300 === 0) console.log(nombre, 'cuadro', f);
    }
  }
  await b.close();
})();
