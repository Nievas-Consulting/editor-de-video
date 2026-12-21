// Captura una lista de páginas web como imágenes fijas: la página entera (control) y un recorte
// (la cabecera con el título, o el elemento que indiques). Sirve para las piezas donde cada frase
// muestra una página distinta (un listado de herramientas, cursos, artículos) y la imagen va
// montada como tarjeta sobre la cámara.
//
// Uso: node scripts/pantalla/capturar.mjs capturas.json carpeta_salida/
//   capturas.json (ver capturas.ejemplo.json):
//     [{ "nombre": "paso01", "url": "https://...", "espera": 6000, "selector": "main h1",
//        "arriba": 110, "alto": 450, "ocultar": [".cookie-banner"] }, ...]
//   - url: una dirección o una ruta a un archivo local (relativa a la carpeta del JSON)
//   - selector: el recorte es la caja de ese elemento. Sin selector, se busca el primer h1 y se
//     toma el bloque con fondo propio que lo envuelve (la franja de la cabecera); si no hay, un
//     corte fijo de `alto` px que empieza `arriba` px antes del h1
//   - ocultar: selectores que se sacan antes de capturar (avisos, banners)
//   - Se intenta cerrar sola cualquier ventana de cookies o aviso con un botón "cerrar",
//     "aceptar", "rechazar" o similar. Ojo: rechaza o acepta en nombre de quien graba; si la página
//     pide un consentimiento que importa, ciérralo a mano y usa "ocultar".
// Opciones: --ancho 1280 --alto 800 --dpr 2 --idioma es-ES
// Sale: carpeta/<nombre>.png (recorte) y carpeta/<nombre>_entera.png (la pantalla, para controlar).
// No inicia sesión en nada: captura lo que ve cualquier visitante. No guarda cookies (perfil nuevo).
import { chromium } from 'playwright'
import { existsSync, mkdirSync, readFileSync } from 'node:fs'
import { dirname, join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const args = process.argv.slice(2)
const arg = (n, def) => { const i = args.indexOf(`--${n}`); return i >= 0 ? args[i + 1] : def }
const [listaRuta, salida] = args.filter((a, i) => !a.startsWith('--') && !(i > 0 && args[i - 1].startsWith('--')))
if (!listaRuta || !salida) { console.error('uso: node capturar.mjs capturas.json carpeta/'); process.exit(2) }
const lista = JSON.parse(readFileSync(listaRuta, 'utf8'))
const base = dirname(resolve(listaRuta))
mkdirSync(salida, { recursive: true })

const W = Number(arg('ancho', 1280)), H = Number(arg('alto', 800)), DPR = Number(arg('dpr', 2))
const IDIOMA = arg('idioma', 'es-ES')
const navegador = await chromium.launch({ args: ['--hide-scrollbars', `--lang=${IDIOMA}`] })
const contexto = await navegador.newContext({ viewport: { width: W, height: H }, deviceScaleFactor: DPR, locale: IDIOMA })
const pagina = await contexto.newPage()

for (const d of lista) {
  let url = d.url
  if (!/^[a-z]+:\/\//i.test(url) && existsSync(resolve(base, url))) url = pathToFileURL(resolve(base, url)).href
  await pagina.goto(url, { waitUntil: 'load' })
  await pagina.waitForTimeout(d.espera ?? 4000)
  const limpio = await pagina.evaluate((ocultar) => {
    const hechos = []
    for (const b of document.querySelectorAll('button, [role=button]')) {
      const t = (b.getAttribute('aria-label') || b.textContent || '').trim().toLowerCase()
      if (/^(close|cerrar|dismiss|descartar|×|✕)$/.test(t) || /^(accept|aceptar|reject|rechazar)/.test(t)) { b.click(); hechos.push(t) }
    }
    for (const sel of ocultar || []) for (const e of document.querySelectorAll(sel)) { e.remove(); hechos.push('quitado ' + sel) }
    if (document.activeElement) document.activeElement.blur()
    window.scrollTo(0, 0)
    return hechos.join(', ') || 'nada que cerrar'
  }, d.ocultar)
  await pagina.waitForTimeout(800)
  const caja = await pagina.evaluate(({ selector, arriba, alto }) => {
    if (selector) {
      const e = document.querySelector(selector)
      if (!e) return null
      const r = e.getBoundingClientRect()
      return { x: r.left, y: r.top + scrollY, w: r.width, h: r.height, titulo: e.textContent.replace(/\s+/g, ' ').trim().slice(0, 60), modo: 'selector' }
    }
    const h1 = [...document.querySelectorAll('h1')].find((h) => h.getBoundingClientRect().height > 0)
    if (!h1) return null
    const titulo = h1.textContent.replace(/\s+/g, ' ').trim().slice(0, 60)
    for (let el = h1.parentElement; el && el !== document.body; el = el.parentElement) {
      const r = el.getBoundingClientRect()
      const fondo = getComputedStyle(el).backgroundColor
      const conFondo = fondo && !/rgba\(0, 0, 0, 0\)|transparent/.test(fondo)
      if (conFondo && r.width >= window.innerWidth - 2 && r.height > 200 && r.height < 620)
        return { x: 0, y: r.top + scrollY, w: window.innerWidth, h: r.height, titulo, modo: 'franja' }
    }
    const r = h1.getBoundingClientRect()
    return { x: 0, y: Math.max(0, r.top + scrollY - arriba), w: window.innerWidth, h: alto, titulo, modo: 'corte fijo' }
  }, { selector: d.selector || null, arriba: d.arriba ?? 110, alto: d.alto ?? 450 })
  await pagina.screenshot({ path: join(salida, `${d.nombre}_entera.png`) })
  if (caja) await pagina.screenshot({ path: join(salida, `${d.nombre}.png`), fullPage: true, clip: { x: caja.x, y: caja.y, width: caja.w, height: caja.h } })
  console.log(`${d.nombre}: ${caja ? `${caja.titulo} · ${Math.round(caja.h)} px, ${caja.modo}` : 'SIN RECORTE (no hay h1 ni selector)'} · ${limpio}`)
}
await navegador.close()
