// Graba una página web cuadro por cuadro, a escala FIJA y con un reloj de página falso.
//
// Por qué así y no con un grabador de pantalla:
//   - Date, performance.now, setTimeout, setInterval y requestAnimationFrame avanzan exactamente
//     1/fps por cuadro. La grabación es determinística: sale igual cada vez, no salta cuadros
//     aunque la computadora esté lenta, y se puede partir en tramos que corren en paralelo.
//   - Las animaciones de CSS y de SVG se ponen en el tiempo virtual en cada cuadro, contadas desde
//     que nacieron (una animación que arranca con un clic en el cuadro 90 empieza en su cero).
//   - Se captura la pantalla entera a escala fija. El recorte y la cámara virtual se hacen después
//     (armar_vertical.py) con precisión de fracción de píxel: recortar aquí hace que el navegador
//     redondee distinto en cada cuadro y la imagen tiembla 1 o 2 px en los planos quietos.
//
// Uso:
//   node scripts/pantalla/grabar_web.mjs --url <url o archivo.html> --dir <carpeta> --segundos 6
//   node scripts/pantalla/grabar_web.mjs --url http://localhost:5173/ --dir work/pantalla/c \
//        --hasta 300 --menu "Pedidos" --acciones acciones.json --difuminar lista.json
//
// Opciones:
//   --url U            página a grabar. Un archivo local se pasa como ruta (se convierte a file://)
//   --dir D            carpeta de salida: D/<prefijo>00000.jpg ...
//   --hasta N          último cuadro (exclusivo). O --segundos S (N = S * fps)
//   --desde N          primer cuadro (para grabar por tramos en paralelo; ver grabar_en_paralelo.py)
//   --fps 30  --ancho 1920  --alto 1080  --dpr 2  --prefijo c  --calidad 95
//   --menu TEXTO       clic en el elemento con ese texto exacto antes de grabar (abre una vista)
//   --remontar TEXTO   después del calentamiento sale a la vista TEXTO y vuelve a --menu, así una
//                      vista que anima desde que se monta arranca en el cuadro 0
//   --clic Q --clic-cuadro N   un clic en el cuadro N. Q es un texto exacto o un selector CSS
//                      (si empieza con # . o [)
//   --acciones A.json  lista de acciones por cuadro (ver acciones.ejemplo.json): clic, escribir,
//                      rueda, tecla
//   --difuminar F.json lista de textos a desenfocar, u objeto {"textos": [...], "selectores": [...]}
//                      (lo arma difuminar.py). Se aplica en la página antes de cada captura; no toca
//                      el código de la página
//   --calentar 4000    milisegundos virtuales que corre la página antes del cuadro 0
//   --espera 3000      milisegundos reales de espera después de cargar (red, tipografías)
//   --png              captura en PNG en vez de JPG (más pesado, sin pérdida)
import { chromium } from 'playwright'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const args = process.argv.slice(2)
const arg = (n, def) => {
  const i = args.indexOf(`--${n}`)
  return i >= 0 && args[i + 1] !== undefined ? args[i + 1] : def
}
const bandera = (n) => args.includes(`--${n}`)

let url = arg('url')
const dir = arg('dir')
const FPS = Number(arg('fps', 30))
const W = Number(arg('ancho', 1920)), H = Number(arg('alto', 1080)), DPR = Number(arg('dpr', 2))
const PREFIJO = arg('prefijo', 'c')
const DESDE = Number(arg('desde', 0))
const HASTA = arg('hasta') !== undefined ? Number(arg('hasta')) : Math.round(Number(arg('segundos', NaN)) * FPS)
const MENU = arg('menu'), REMONTAR = arg('remontar')
const CALENTAR = Number(arg('calentar', 4000)), ESPERA = Number(arg('espera', 3000))
const PNG = bandera('png'), CALIDAD = Number(arg('calidad', 95))
if (!url || !dir || !Number.isFinite(HASTA)) {
  console.error('faltan --url, --dir y --hasta (o --segundos). Ver el encabezado de este archivo.')
  process.exit(2)
}
if (!/^[a-z]+:\/\//i.test(url) && existsSync(url)) url = pathToFileURL(resolve(url)).href
mkdirSync(dir, { recursive: true })

// acciones por cuadro: las de --acciones más el atajo --clic/--clic-cuadro
const acciones = arg('acciones') ? JSON.parse(readFileSync(arg('acciones'), 'utf8')) : []
if (arg('clic')) acciones.push({ cuadro: Number(arg('clic-cuadro', 0)), clic: arg('clic') })

let difu = arg('difuminar') ? JSON.parse(readFileSync(arg('difuminar'), 'utf8')) : null
if (Array.isArray(difu)) difu = { textos: difu }
difu = difu || { textos: [], selectores: [] }

const RELOJ_FALSO = `(() => {
  const RealDate = Date
  const base = RealDate.now()
  let ahora = 0
  class FDate extends RealDate {
    constructor(...a) { if (a.length === 0) super(base + ahora); else super(...a) }
    static now() { return base + ahora }
  }
  window.Date = FDate
  performance.now = () => ahora
  let sig = 1
  const cola = new Map()
  const poner = (fn, ms, a, cada) => {
    if (typeof fn !== 'function') return 0
    const id = sig++
    cola.set(id, { fn, en: ahora + Math.max(0, ms || 0), a, cada })
    return id
  }
  window.setTimeout = (fn, ms, ...a) => poner(fn, ms, a, 0)
  window.setInterval = (fn, ms, ...a) => poner(fn, ms, a, Math.max(1, ms || 0))
  window.clearTimeout = (id) => cola.delete(id)
  window.clearInterval = (id) => cola.delete(id)
  window.__rafReal = window.requestAnimationFrame.bind(window)
  // un cuadro de pantalla después, como en un navegador de verdad: con 0, una animación que se
  // vuelve a pedir en cada cuadro corre miles de veces en cada avance y el grabador se cuelga
  window.requestAnimationFrame = (fn) => poner(() => fn(ahora), 1000 / 60, [], 0)
  window.cancelAnimationFrame = (id) => cola.delete(id)
  window.__ahora = () => ahora
  window.__avanzar = (ms) => {
    const meta = ahora + ms
    for (let guardia = 0; guardia < 20000; guardia++) {
      let prox = null
      for (const [id, t] of cola) if (t.en <= meta && (!prox || t.en < prox[1].en)) prox = [id, t]
      if (!prox) break
      const [id, t] = prox
      ahora = Math.max(ahora, t.en)
      if (t.cada) t.en = ahora + t.cada; else cola.delete(id)
      try { t.fn(...t.a) } catch (e) { console.error(e) }
    }
    ahora = meta
    return ahora
  }
})()`

const navegador = await chromium.launch({ args: ['--hide-scrollbars'] })
const contexto = await navegador.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: DPR })
const pagina = await contexto.newPage()
pagina.on('pageerror', (e) => console.log('error de la página:', e.message))
await pagina.addInitScript(RELOJ_FALSO)
await pagina.goto(url, { waitUntil: 'load' })
await new Promise((r) => setTimeout(r, ESPERA))
const cdp = await contexto.newCDPSession(pagina)
// sin esto la captura por CDP sale en píxeles CSS (1920x1080) aunque el contexto tenga --dpr
await cdp.send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: DPR, mobile: false })

// clic por texto exacto o por selector CSS; devuelve 'ok' o 'NO ENCONTRADO'
const clicar = (q) => pagina.evaluate((q) => {
  const el = /^[[#.]/.test(q)
    ? [...document.querySelectorAll(q)]
    : [...document.querySelectorAll('button, a, [role=button], li, div, span, td, label')]
        .filter((e) => e.children.length < 4 && e.textContent.trim() === q)
  if (!el.length) return 'NO ENCONTRADO'
  el[0].click()
  return 'ok'
}, q)

async function accion(a) {
  if (a.clic) return clicar(a.clic)
  if (a.escribir !== undefined) {
    if (a.en) await pagina.focus(a.en)
    await pagina.keyboard.type(a.escribir)
    return 'ok'
  }
  if (a.tecla) { await pagina.keyboard.press(a.tecla); return 'ok' }
  if (a.rueda) {
    return pagina.evaluate(({ dy, sel }) => {
      const el = sel ? document.querySelector(sel) : document.scrollingElement
      if (!el) return 'NO ENCONTRADO'
      el.scrollBy(0, dy)
      return 'ok'
    }, { dy: a.rueda, sel: a.en || null })
  }
  return 'acción desconocida'
}

const hechas = new Set()
async function accionesHasta(cuadro) {
  for (const [i, a] of acciones.entries()) {
    if (hechas.has(i) || a.cuadro > cuadro) continue
    const r = await accion(a)
    console.log(`cuadro ${a.cuadro}: ${JSON.stringify(a)} -> ${r}`)
    if (r !== 'ok') { await navegador.close(); process.exit(1) }
    hechas.add(i)
  }
}

if (MENU) {
  const r = await clicar(MENU)
  console.log('menú', MENU, '->', r)
  if (r !== 'ok') { await navegador.close(); process.exit(1) }
}

if (difu.textos?.length || difu.selectores?.length) {
  const n = await pagina.evaluate(({ textos, selectores }) => {
    const terminos = [...(textos || [])].sort((a, b) => b.length - a.length)
    const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    const re = terminos.length ? new RegExp('(' + terminos.map(esc).join('|') + ')', 'g') : null
    window.__difuminar = () => {
      // el desenfoque va en em, no en px: 5 px fijos sobre un número de 36 px todavía se leen
      for (const sel of selectores || []) {
        for (const e of document.querySelectorAll(sel)) e.style.filter = 'blur(0.45em)'
      }
      if (!re) return 0
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
      const nodos = []
      while (w.nextNode()) {
        const n = w.currentNode
        if (n.parentElement && n.parentElement.closest('.difu, script, style')) continue
        re.lastIndex = 0
        if (re.test(n.nodeValue)) nodos.push(n)
      }
      for (const n of nodos) {
        const frag = document.createDocumentFragment()
        for (const parte of n.nodeValue.split(re)) {
          if (!parte) continue
          if (terminos.includes(parte)) {
            const s = document.createElement('span')
            s.className = 'difu'
            s.textContent = parte
            s.style.cssText = 'display:inline-block;filter:blur(0.45em);'
            frag.appendChild(s)
          } else frag.appendChild(document.createTextNode(parte))
        }
        n.parentNode.replaceChild(frag, n)
      }
      return nodos.length
    }
    return window.__difuminar()
  }, difu)
  console.log('textos desenfocados al cargar:', n)
}

// deja la página en el tiempo virtual actual + ms: timers, animaciones de CSS y de SVG
const fijar = (ms) => pagina.evaluate(async (ms) => {
  const T = window.__avanzar(ms)
  if (window.__difuminar) window.__difuminar()
  window.__nacio = window.__nacio || new WeakMap()
  for (const a of document.getAnimations()) {
    if (!window.__nacio.has(a)) window.__nacio.set(a, T)
    a.pause()
    a.currentTime = T - window.__nacio.get(a)
  }
  for (const s of document.querySelectorAll('svg')) {
    if (s.pauseAnimations) { s.pauseAnimations(); s.setCurrentTime(T / 1000) }
  }
  await new Promise((r) => window.__rafReal(() => window.__rafReal(r)))
  return T
}, ms)

for (let t = 0; t < CALENTAR; t += 100) await fijar(100)

if (REMONTAR && MENU) {
  const fuera = await clicar(REMONTAR)
  await fijar(100)
  const vuelta = await clicar(MENU)
  console.log('remonte ->', fuera, '/', vuelta)
  if (vuelta !== 'ok') { await navegador.close(); process.exit(1) }
  await fijar(0)
}

// el reloj de la página tiene que llegar al cuadro DESDE aunque se grabe por tramos
for (let i = 0; i < DESDE; i++) { await accionesHasta(i); await fijar(1000 / FPS) }

const t0 = Date.now()
for (let i = DESDE; i < HASTA; i++) {
  await accionesHasta(i)
  await fijar(i === DESDE ? 0 : 1000 / FPS)
  const foto = await cdp.send('Page.captureScreenshot', PNG
    ? { format: 'png' }
    : { format: 'jpeg', quality: CALIDAD, optimizeForSpeed: true })
  writeFileSync(join(dir, `${PREFIJO}${String(i).padStart(5, '0')}.${PNG ? 'png' : 'jpg'}`), Buffer.from(foto.data, 'base64'))
  if ((i - DESDE) % 150 === 0) console.log(`cuadro ${i}/${HASTA} · ${((Date.now() - t0) / 1000).toFixed(0)} s reales`)
}
console.log('LISTO', HASTA - DESDE, 'cuadros en', dir)
await navegador.close()
