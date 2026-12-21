// Graba la pantalla de una herramienta web sin ocupar tu pantalla: Chromium headless de Playwright, 1920x1080,
// cuadros por CDP (Page.startScreencast, JPEG calidad 92) armados a 30 fps con ffmpeg segun su hora real.
// Sin cursor, sin pestanas, sin barra de direcciones y sin notificaciones. Es la pantalla que va en el plano S
// (scripts/pantalla/plano_s.py) o a cuadro completo.
//
// Cada captura es un guion JSON (ver capturar_web.ejemplo.json):
//   {"clip": "panel-ventas", "url": "https://...", "perfil": false, "duracion": 12,
//    "blur_css": ["selector", ...],          // blur dentro de la pagina (sigue al scroll): nombres, telefonos, emails, IDs
//    "ocultar_css": ["selector", ...],       // lo que no va en cuadro (banners de cookies, avisos)
//    "pasos": [{"accion": "espera", "s": 2},
//              {"accion": "scroll", "y": 500, "s": 1.5},          // scroll suave de y px en s segundos
//              {"accion": "ir", "url": "https://...", "s": 1},     // otra pagina (el corte queda en el clip)
//              {"accion": "hover", "sel": "css"}, {"accion": "clic", "sel": "css"},   // clic solo para navegar
//              {"accion": "llevar", "sel": "css", "y": 200, "s": 2},   // scroll suave hasta dejar el elemento en y
//              {"accion": "cajas", "cajas": {"archivos": "css", "commits": "css"}}]}   // mide las cajas en ese momento
// Sale: <clip>.mp4 y <clip>.json ({"cajas": {nombre: [x, y, w, h]}, "blur": []}) en la carpeta de salida.
// Las cajas son las que despues se resaltan con un recuadro (plano_s.py). "duracion": la del tramo mas ~1 s.
//
// Sesiones: con "perfil": true usa un perfil propio de Playwright (work/pantalla/_perfil, nunca se sube). Donde hace
// falta iniciar sesion, la inicias tu una vez a mano en ese perfil:   node scripts/pantalla/capturar_web.cjs login <url>
// (abre una ventana; la IA nunca escribe contrasenas ni codigos). Las paginas con verificacion anti-robots no se graban
// en headless: esas van con grabar_escritorio.py desde tu navegador.
//
// Uso: node scripts/pantalla/capturar_web.cjs <guion.json> [mas guiones] [--salida carpeta]
//      node scripts/pantalla/capturar_web.cjs login <url> [mas urls]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');

const RAIZ = path.resolve(__dirname, '..', '..');
const iSal = process.argv.indexOf('--salida');
const CAP = iSal > 0 ? path.resolve(process.argv[iSal + 1]) : path.join(RAIZ, 'work', 'pantalla', 'capturas');
const PERFIL = path.join(RAIZ, 'work', 'pantalla', '_perfil');
const IDIOMA = process.env.IDIOMA_PAGINA || 'es-ES';
const FPS = 30, W = 1920, H = 1080;
const dormir = ms => new Promise(r => setTimeout(r, ms));
// una direccion web, o la ruta a un archivo local (relativa a donde se corre el comando)
const aUrl = u => /^(https?|file):/i.test(u) ? u : require('url').pathToFileURL(path.resolve(u)).href;

async function abrir(perfil, headless = true) {
  const opc = { headless, viewport: { width: W, height: H }, deviceScaleFactor: 1, locale: IDIOMA, colorScheme: 'light',
    args: ['--hide-scrollbars', '--disable-notifications'] };
  if (perfil) { const ctx = await chromium.launchPersistentContext(PERFIL, opc); return { ctx, cerrar: () => ctx.close() }; }
  const b = await chromium.launch({ headless, args: opc.args });
  const ctx = await b.newContext(opc);
  return { ctx, cerrar: () => b.close() };
}

async function estilos(page, g) {
  const css = [];
  if (g.blur_css && g.blur_css.length) css.push(`${g.blur_css.join(',')}{filter:blur(9px)!important}`);
  if (g.ocultar_css && g.ocultar_css.length) css.push(`${g.ocultar_css.join(',')}{display:none!important}`);
  css.push('*{caret-color:transparent!important} html,body{scroll-behavior:auto!important}');
  await page.addStyleTag({ content: css.join('\n') }).catch(() => {});
}

// Variante "fotos": varias paginas fijas una detras de otra, cada una hasta su segundo ("hasta"); sirve para tramos cortos
// que nombran varias herramientas seguidas (tres paginas en 6 s, por ejemplo).
//   {"clip": "...", "duracion": 6.8, "fotos": [{"url": "...", "hasta": 3.6, "espera": 3, "cajas": {"nombre": "css"}}, ...]}
async function fotos(g) {
  const dir = path.join(CAP, '_cuadros', g.clip);
  fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  const { ctx, cerrar } = await abrir(!!g.perfil);
  const page = ctx.pages()[0] || await ctx.newPage();
  const cajas = {};
  let lista = '', t = 0;
  for (const [i, f] of g.fotos.entries()) {
    await page.goto(aUrl(f.url), { waitUntil: 'networkidle', timeout: 60000 }).catch(() => {});
    await estilos(page, { ...g, ...f });
    await dormir((f.espera || 3) * 1000);
    for (const [n, sel] of Object.entries(f.cajas || {})) {
      const b = await page.locator(sel).first().boundingBox().catch(() => null);
      if (b) cajas[n] = [b.x, b.y, b.width, b.height].map(v => Math.round(v)); else console.log('sin caja', n, sel);
    }
    const jpg = `f_${String(i).padStart(5, '0')}.png`;
    await page.screenshot({ path: path.join(dir, jpg) });
    const hasta = i + 1 < g.fotos.length ? f.hasta : g.duracion;
    lista += `file '${jpg}'
duration ${(hasta - t).toFixed(4)}
`; t = hasta;
  }
  lista += `file 'f_${String(g.fotos.length - 1).padStart(5, '0')}.png'
`;
  await cerrar();
  fs.writeFileSync(path.join(dir, 'lista.txt'), lista);
  return cajas;
}

async function grabar(archivo) {
  const g = JSON.parse(fs.readFileSync(archivo, 'utf8'));
  if (g.fotos) {
    const cajas = await fotos(g);
    const dir = path.join(CAP, '_cuadros', g.clip);
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'lista.txt', '-vf', `fps=${FPS},scale=${W}:${H},format=yuv420p`,
      '-t', String(g.duracion), '-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-movflags', '+faststart', path.join(CAP, `${g.clip}.mp4`)], { cwd: dir });
    fs.writeFileSync(path.join(CAP, `${g.clip}.json`), JSON.stringify({ cajas, blur: [], nota: g.nota || '' }, null, 1));
    console.log('LISTO', g.clip, '(fotos)', Object.keys(cajas).join(' '));
    return;
  }
  const dir = path.join(CAP, '_cuadros', g.clip);
  fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  const { ctx, cerrar } = await abrir(!!g.perfil);
  const page = ctx.pages()[0] || await ctx.newPage();
  page.on('load', () => estilos(page, g));
  await page.goto(aUrl(g.url), { waitUntil: 'networkidle', timeout: 60000 }).catch(() => {});
  await estilos(page, g);
  await dormir(1500);

  const cdp = await ctx.newCDPSession(page);
  const cuadros = [];
  cdp.on('Page.screencastFrame', async f => {
    const n = cuadros.length;
    fs.writeFileSync(path.join(dir, `f_${String(n).padStart(5, '0')}.jpg`), Buffer.from(f.data, 'base64'));
    cuadros.push(f.metadata.timestamp);
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: W, maxHeight: H, everyNthFrame: 1 });
  const t0 = Date.now() / 1000;
  const cajas = {};
  for (const p of g.pasos || []) {
    if (p.accion === 'espera') await dormir(p.s * 1000);
    else if (p.accion === 'scroll') {
      await page.evaluate(([y, s]) => new Promise(r => {
        const el = document.scrollingElement, y0 = el.scrollTop, t0 = performance.now();
        const paso = now => { const u = Math.min(1, (now - t0) / (s * 1000)); el.scrollTop = y0 + y * (u * u * (3 - 2 * u));
          u < 1 ? requestAnimationFrame(paso) : r(); };
        requestAnimationFrame(paso);
      }), [p.y, p.s]);
    } else if (p.accion === 'llevar') {
      // scroll suave hasta que el elemento quede con su borde de arriba en y px (aunque la pagina cambie de alto al cargar)
      await page.evaluate(([sel, y, s]) => new Promise(r => {
        const el = document.scrollingElement, e = document.querySelector(sel);
        if (!e) return r();
        const y0 = el.scrollTop, d = e.getBoundingClientRect().top - y, t0 = performance.now();
        const paso = now => { const u = Math.min(1, (now - t0) / (s * 1000)); el.scrollTop = y0 + d * (u * u * (3 - 2 * u));
          u < 1 ? requestAnimationFrame(paso) : r(); };
        requestAnimationFrame(paso);
      }), [p.sel, p.y, p.s]);
      await dormir(400);
      const fino = await page.evaluate(([sel, y]) => { const e = document.querySelector(sel); return e ? e.getBoundingClientRect().top - y : 0; }, [p.sel, p.y]);
      if (Math.abs(fino) > 2) await page.evaluate(d => { document.scrollingElement.scrollTop += d; }, fino);
    } else if (p.accion === 'ir') {
      await page.goto(aUrl(p.url), { waitUntil: 'networkidle', timeout: 60000 }).catch(() => {});
      await estilos(page, g); await dormir((p.s || 1) * 1000);
    } else if (p.accion === 'clic') await page.click(p.sel).catch(e => console.log('clic', p.sel, e.message));   // solo para navegar: nunca guardar, crear ni borrar
    else if (p.accion === 'hover') await page.hover(p.sel).catch(e => console.log('hover', p.sel, e.message));
    else if (p.accion === 'cajas') {
      await dormir(250);                 // que termine de asentarse el scroll o la carga antes de medir
      for (const [n, sel] of Object.entries(p.cajas)) {
        // un selector, o [selector, cuantos]: la union de los primeros elementos que coinciden
        const [css, cuantos] = Array.isArray(sel) ? sel : [sel, 1];
        const bs = [];
        for (let i = 0; i < cuantos; i++) { const x = await page.locator(css).nth(i).boundingBox().catch(() => null); if (x) bs.push(x); }
        if (!bs.length) { console.log('sin caja', n, css); continue; }
        const x0 = Math.min(...bs.map(b => b.x)), y0 = Math.min(...bs.map(b => b.y));
        const x1 = Math.max(...bs.map(b => b.x + b.width)), y1 = Math.max(...bs.map(b => b.y + b.height));
        cajas[n] = [x0, y0, x1 - x0, y1 - y0].map(v => Math.round(v));
      }
    }
  }
  const falta = g.duracion - (Date.now() / 1000 - t0);
  if (falta > 0) await dormir(falta * 1000);
  await cdp.send('Page.stopScreencast');
  await dormir(300);
  if (!cuadros.length) { await cerrar(); throw new Error(`no llegó ningún cuadro de ${g.url}: revisa la dirección o la sesión`); }
  const tfin = cuadros[0] + g.duracion;
  await cerrar();

  // los cuadros llegan cuando la pantalla cambia: cada uno dura hasta el siguiente (concat de ffmpeg con su duracion)
  const lista = cuadros.map((t, i) => `file 'f_${String(i).padStart(5, '0')}.jpg'\nduration ${Math.max(0.001, ((i + 1 < cuadros.length ? cuadros[i + 1] : tfin) - t)).toFixed(4)}\n`).join('')
    + `file 'f_${String(cuadros.length - 1).padStart(5, '0')}.jpg'\n`;
  fs.writeFileSync(path.join(dir, 'lista.txt'), lista);
  const mp4 = path.join(CAP, `${g.clip}.mp4`);
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', 'lista.txt', '-vf', `fps=${FPS},scale=${W}:${H},format=yuv420p`,
    '-t', String(g.duracion), '-c:v', 'libx264', '-preset', 'slow', '-crf', '14', '-movflags', '+faststart', mp4], { cwd: dir });
  const lado = path.join(CAP, `${g.clip}.json`);
  const previo = fs.existsSync(lado) ? JSON.parse(fs.readFileSync(lado, 'utf8')) : {};
  fs.writeFileSync(lado, JSON.stringify({ cajas, blur: previo.blur || [], nota: previo.nota || g.nota || '' }, null, 1));
  console.log('LISTO', g.clip, cuadros.length, 'cuadros,', Object.keys(cajas).join(' '));
}

(async () => {
  const a = process.argv.slice(2);
  if (!a.length) { console.log('uso: node scripts/pantalla/capturar_web.cjs <guion.json> [--salida carpeta] | login <url>'); return; }
  if (a[0] === 'login') {
    const { ctx } = await abrir(true, false);
    // una pestana por URL
    const urls = a.slice(1);
    for (const [i, u] of urls.entries()) {
      const page = i === 0 ? (ctx.pages()[0] || await ctx.newPage()) : await ctx.newPage();
      await page.goto(u).catch(() => {});
    }
    console.log('VENTANA ABIERTA:', urls.length, 'pestanas. Inicia sesion en cada una y cierra la ventana al terminar; la sesion queda en', PERFIL);
    await new Promise(r => ctx.on('close', r));
    return;
  }
  fs.mkdirSync(CAP, { recursive: true });
  for (const f of a.filter((x, i) => x !== '--salida' && a[i - 1] !== '--salida')) await grabar(f);
})();
