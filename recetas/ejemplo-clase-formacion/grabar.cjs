// Graba el tablero cuadro por cuadro, solo donde se ve: en los planos L a 1200x840 (cuadros/L) y en
// los P a 1920x1080 (cuadros/P). El número de cuadro es el del video final (con la apertura).
//
// Uso: node grabar.cjs                 -> todos los cuadros de tablero
//      node grabar.cjs fotos 8 15 25   -> fotos/tablero_<t>.png, al tamaño del plano de ese segundo
const { chromium } = require('playwright')
const fs = require('fs'), path = require('path'), url = require('url')
const AQUI = __dirname, FPS = 30
const TAM = { L: [1200, 840], P: [1920, 1080] }

;(async () => {
  const linea = JSON.parse(fs.readFileSync(path.join(AQUI, 'linea.json'), 'utf8'))
  const [modo, ...args] = process.argv.slice(2)
  const plano = (t) => linea.planos.find((p) => t >= p.ini && t < p.fin) || linea.planos[linea.planos.length - 1]
  const b = await chromium.launch()
  const paginas = {}
  for (const [k, [w, h]] of Object.entries(TAM)) {
    const p = await b.newPage({ viewport: { width: w, height: h } })
    p.on('pageerror', (e) => console.log('ERROR pagina:', e.message))
    await p.goto(url.pathToFileURL(path.join(AQUI, 'escenas.html')).href)
    await p.evaluate(([l, w, h]) => window.iniciar(l, w, h), [linea, w, h])
    paginas[k] = p
  }
  if (modo === 'fotos') {
    fs.mkdirSync(path.join(AQUI, 'fotos'), { recursive: true })
    for (const a of args) {
      const t = parseFloat(a), k = plano(t).plano === 'P' ? 'P' : 'L'
      await paginas[k].evaluate((t) => window.render(t), t)
      await paginas[k].screenshot({ path: path.join(AQUI, 'fotos', `tablero_${t.toFixed(2)}.png`) })
    }
  } else {
    let n = 0
    for (const p of linea.planos.filter((p) => p.plano === 'L' || p.plano === 'P')) {
      const dir = path.join(AQUI, 'cuadros', p.plano); fs.mkdirSync(dir, { recursive: true })
      for (let f = Math.floor(p.ini * FPS); f < Math.ceil(p.fin * FPS); f++) {
        await paginas[p.plano].evaluate((t) => window.render(t), f / FPS)
        await paginas[p.plano].screenshot({ path: path.join(dir, `f_${String(f).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 93 })
        if (++n % 150 === 0) console.log('cuadro', f)
      }
    }
    console.log('LISTO', n, 'cuadros de tablero')
  }
  await b.close()
})()
