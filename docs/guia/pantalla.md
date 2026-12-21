# Grabaciones de pantalla

Los scripts de `scripts/pantalla/` sirven para mostrar una página web en un video: tu panel, una
herramienta, un documento armado en HTML o una página de un tercero. Graban la página cuadro por
cuadro, difuminan lo sensible, la montan en un vertical con una cámara virtual y verifican el
resultado. Todo corre local y gratis: no usa ninguna API paga.

## Antes de empezar (una sola vez por computadora)

```bash
npm install                        # Playwright, declarado en package.json
npx playwright install chromium    # el navegador que graba
```

Además: ffmpeg y Python con Pillow y numpy. Para probar todo sin tu propia página está
`scripts/pantalla/prueba/panel.html`, un panel ficticio con un contador, una barra animada, un
menú, un botón y nombres inventados para difuminar.

## Qué hay

| Script | Qué hace | Cuándo usarlo |
|---|---|---|
| `grabar_web.mjs` | Graba una página cuadro por cuadro con un reloj falso, a escala fija, con clics y difuminado | Cada vez que una página se ve en el video y se tiene que mover (animaciones, contadores, una vista que cambia en la palabra justa) |
| `grabar_en_paralelo.py` | Corre `grabar_web.mjs` partido en tramos, varios a la vez | Grabaciones largas (más de 20 o 30 segundos) |
| `difuminar.py` | Arma la lista de textos a desenfocar (a mano o sacada de tus datos) o desenfoca rectángulos de un video ya grabado | Siempre que en pantalla aparezcan nombres de clientes, montos, teléfonos o correos |
| `armar_vertical.py` | Monta el vertical 1080x1920: la pantalla arriba con una cámara virtual, los subtítulos en el medio, tu cámara abajo | Un reel donde hablas a cámara y la pantalla ilustra lo que dices |
| `verificar_versiones.py` | Formato, hoja de cuadros, temblor de la franja de pantalla y duraciones distintas entre versiones | Antes de mirar a ojo cualquier versión renderizada |
| `capturar.mjs` | Captura una lista de páginas como imágenes fijas (la cabecera o un elemento) | Piezas donde cada frase muestra una página distinta y va como tarjeta fija |
| `capturar_web.cjs` | Graba una herramienta web en segundo plano (1920x1080, sin cursor), con pasos y las cajas a resaltar; con perfil propio para las que piden sesión | La pantalla del plano S |
| `armar_fotos.py` | Une capturas de tu propio navegador en un clip, con fundidos y difuminado | Páginas que no se pueden grabar en segundo plano |
| `grabar_escritorio.py` | Graba tu escritorio con la hora real, para cortar el tramo exacto | Apps de escritorio |
| `plano_s.py` | Monta la pantalla a cuadro completo con tu cara en un cuadrado abajo a la izquierda, con recuadros y difuminado | Clases y explicativos con herramientas |

Ejemplos de configuración, para copiar: `acciones.ejemplo.json`, `difuminar.ejemplo.json`,
`vertical.ejemplo.json`, `capturas.ejemplo.json` y `capturar_web.ejemplo.json`. Todos funcionan contra la página de prueba.

## grabar_web.mjs: grabar una página cuadro por cuadro

Por qué no un grabador de pantalla común: la página corre con un reloj falso. `Date`,
`performance.now`, los temporizadores y `requestAnimationFrame` avanzan exactamente 1/30 s por
cuadro, así que la grabación sale igual cada vez, nunca saltea cuadros aunque la computadora vaya
lenta, y se puede partir en tramos (se comprobó: el cuadro 90 grabado de corrido y el grabado en un
tramo que arranca en el 90 son idénticos píxel por píxel). Las animaciones de CSS se ponen en el
tiempo virtual contadas desde que nacen, así una animación que arranca con un clic empieza en su
cero.

Se captura la pantalla entera a escala fija (1920x1080 a `--dpr 2` = 3840x2160). No recortes en el
navegador: redondea distinto en cada cuadro y la imagen tiembla 1 o 2 px en los planos quietos. El
recorte y el movimiento se hacen después, en `armar_vertical.py`.

```bash
# 6 segundos de la página de prueba, con clics y difuminado
node scripts/pantalla/grabar_web.mjs --url scripts/pantalla/prueba/panel.html \
     --dir work/pantalla/c --segundos 6 \
     --acciones scripts/pantalla/acciones.ejemplo.json --difuminar work/pantalla/lista.json

# tu panel local, abriendo la vista "Pedidos" y con la animación de la vista arrancando en el cuadro 0
node scripts/pantalla/grabar_web.mjs --url http://localhost:5173/ --dir work/pantalla/c \
     --hasta 450 --menu "Pedidos" --remontar "Inicio"

# un clic suelto en un cuadro (texto exacto o selector CSS)
node scripts/pantalla/grabar_web.mjs --url ... --dir ... --segundos 8 --clic "#enviar" --clic-cuadro 60
```

Las acciones por cuadro (`--acciones`) son una lista de objetos con `cuadro` y una de estas claves:
`clic` (texto exacto o selector), `escribir` (con `en`, el selector del campo), `tecla`
(`"Enter"`) o `rueda` (píxeles de desplazamiento, con `en` opcional). Para que una acción caiga en
una palabra, calcula el cuadro con el tiempo de la palabra: `cuadro = segundo * 30`.

Opciones útiles: `--ancho` y `--alto` (la ventana, por defecto 1920x1080), `--dpr`, `--fps`,
`--calentar` (cuánto corre la página antes del cuadro 0, por defecto 4000 ms virtuales),
`--espera` (espera real después de cargar, para la red y las tipografías), `--png`.

Límites: un video o un `<canvas>` con WebGL que no usen el reloj de la página no quedan
sincronizados; una página que pide iniciar sesión se graba con lo que ve un visitante (el
grabador abre un perfil nuevo cada vez). Para tu panel con sesión, sírvelo en local con datos de
ejemplo.

## grabar_en_paralelo.py: grabaciones largas

```bash
python scripts/pantalla/grabar_en_paralelo.py --hasta 900 --tramo 300 --procesos 3 -- \
       --url scripts/pantalla/prueba/panel.html --dir work/pantalla/c --difuminar work/pantalla/lista.json
```

Todo lo que va después de `--` pasa tal cual a `grabar_web.mjs`. En la prueba, 540 cuadros en 3
procesos tardaron 55 s.

## difuminar.py: lo sensible no se ve

Dos modos, los dos desde un JSON (copia `difuminar.ejemplo.json` como `difuminar.json`; ese nombre
no se versiona porque lleva datos de terceros):

```bash
# la lista de textos para grabar_web.mjs: escritos a mano, sacados de tus datos con una expresión
# regular, más el nombre y el apellido sueltos de cada persona
python scripts/pantalla/difuminar.py textos difuminar.json -o work/pantalla/lista.json

# rectángulos fijos sobre un video ya grabado, entre dos segundos
python scripts/pantalla/difuminar.py video difuminar.json pantalla.mp4 pantalla_difuminada.mp4
```

El modo `textos` es el preferido: el desenfoque viaja con el texto aunque la cámara se mueva o la
lista se reordene, y si cambia un nombre en tus datos la lista se rehace sola. `selectores` desenfoca
elementos enteros (por ejemplo `"#telefono"`). El aviso "ojo" marca términos cortos que también
aparecen dentro de otros textos y se difuminarían de más. El modo `video` es para lo que no es una
página web (una captura común, un celular filmando el monitor): las zonas van en píxeles del video.

Mira siempre una hoja de cuadros del resultado: el desenfoque se verifica a ojo, no se da por hecho.

## armar_vertical.py: el reel con la pantalla arriba

```
0-318      negro (para el título)
318-944    la pantalla, con la cámara virtual
944-1087   negro con los subtítulos
1087-1725  tu cámara, recortada y con esquinas redondeadas
1725-1920  negro
```

Las alturas, el recorte de tu cámara, las regiones de la página y los planos van en un JSON (copia
`vertical.ejemplo.json`). Cada región es `[x, y, ancho]` en píxeles de la página (el alto sale del
aspecto de la franja). Cada plano es `[cuándo, región]`, y "cuándo" puede ser un segundo o una
frase de la transcripción: el movimiento arranca en su primera palabra. Mientras el plano está
quieto la cámara se acerca despacio (`deriva`); entre planos viaja con una curva suave
(`transicion`).

```bash
python scripts/pantalla/armar_vertical.py --config vertical.json --cuadros work/pantalla/c \
       --camara crudo_cortado.mp4 --palabras words.json --salida output/reel_v1.mp4
# capturas sueltas para revisar los encuadres, sin render
python scripts/pantalla/armar_vertical.py ... --fotos 1,5,12
# otra versión: 4% más rápida (audio con atempo, sin cambiar el tono)
python scripts/pantalla/armar_vertical.py ... --velocidad 1.04 --salida output/reel_v2.mp4
```

Sin `--camara` la franja de abajo queda negra (sirve para probar la pantalla sola); el audio sale de
la cámara o de `--audio`. Los subtítulos usan `scripts/reel_subtitulos.py` y la tipografía de
`composicion/assets/fonts/` (cambia con `--fuente` y `--tamano`; si un subtítulo no entra en el
ancho, el script frena y avisa). Las palabras mal transcritas se corrigen en el cartel con
`correcciones` del JSON, nunca en el audio.

## verificar_versiones.py

```bash
python scripts/pantalla/verificar_versiones.py output/reel_v1.mp4 output/reel_v2.mp4
```

Da formato, cuadros y audio de cada uno; guarda `hoja_<nombre>.jpg` con 8 cuadros; cuenta los
pares de cuadros consecutivos en que la franja de pantalla se corre 1 px o más (en una prueba de 17
s con 6 planos dio 5 de 40, todos en los movimientos a propósito), y avisa si dos versiones duran
igual. Si cambiaste las franjas, pasa `--y-pantalla` y `--alto-pantalla`.

## capturar.mjs: páginas como imágenes fijas

```bash
node scripts/pantalla/capturar.mjs capturas.json work/capturas/
```

Por cada página: `<nombre>_entera.png` (para controlar) y `<nombre>.png`, el recorte del elemento
de `selector` o, sin selector, la cabecera con el título. Intenta cerrar sola los avisos y las
ventanas de cookies, y saca lo que pongas en `ocultar`. No inicia sesión en nada.

## El plano S: la herramienta real con tu cara en un cuadrado

Para clases, explicativos y videos horizontales donde nombras una herramienta. La pantalla va a
cuadro completo (1920x1080) y tu cara en un cuadrado de 420x420 abajo a la izquierda. Se arma en
dos pasos: primero se consigue el clip de la pantalla, después se monta con tu cámara.

**1. El clip de la pantalla.** Según dónde está la herramienta:

| Dónde está | Con qué | Ocupa tu pantalla |
|---|---|---|
| Una página web, sin sesión o con una sesión que inicias una vez | `capturar_web.cjs` | no |
| Una página que solo abre en tu navegador (verificación anti-robots, tu sesión del banco) | capturas tuyas + `armar_fotos.py` | no |
| Una app de escritorio | `grabar_escritorio.py` | sí: avísalo y déjalo para el final |

```bash
# una página web: guion con pasos (espera, scroll, llevar, clic para navegar) y las cajas a resaltar
node scripts/pantalla/capturar_web.cjs scripts/pantalla/capturar_web.ejemplo.json --salida work/pantalla/capturas

# una página con sesión: la inicias tú una vez en el perfil propio (la IA nunca escribe contraseñas)
node scripts/pantalla/capturar_web.cjs login https://la-herramienta.com
#   y en el guion: "perfil": true

# capturas de tu navegador unidas en un clip, con fundidos y lo sensible difuminado
python scripts/pantalla/armar_fotos.py work/pantalla/fotos/guion.json

# la app de escritorio: graba hasta que crees el archivo .parar, y después se corta el tramo
python scripts/pantalla/grabar_escritorio.py work/pantalla/escritorio.mkv
python scripts/pantalla/grabar_escritorio.py cortar work/pantalla/escritorio.mkv <hora_inicio> <segundos> work/pantalla/capturas/app.mp4
```

`capturar_web.cjs` y `armar_fotos.py` dejan, junto al clip, un JSON de cajas
(`{"cajas": {"nombre": [x, y, w, h]}, "blur": [...]}`): las partes de la pantalla que después se
pueden resaltar. Para un clip de `grabar_escritorio.py` (solo Windows), ese JSON se escribe a mano
midiendo sobre un cuadro.

**2. El montaje.** Con el tramo de cámara ya cortado:

```bash
python scripts/pantalla/plano_s.py --pantalla work/pantalla/capturas/prueba-panel.mp4 \
       --camara work/tramo.mp4 --salida output/plano-s.mp4 \
       --cajas work/pantalla/capturas/prueba-panel.json --recuadros work/pantalla/recuadros.json \
       --cara 300,100,500
```

- `--recuadros`: `[{"nombre": "pedidos", "ini": 1.2, "dur": 2.5}]`, en segundos del plano. El `ini`
  sale de la palabra que nombra esa parte en la transcripción del corte, nunca a ojo.
- `--cara X,Y,LADO`: el cuadrado que se recorta de tu cámara, medido sobre un cuadro
  (`contact_sheet.py`): la cara centrada a lo ancho, apenas arriba del medio, con los hombros. Fijo
  para todo el plano.
- La duración y el audio salen de la cámara. Si la pantalla es más corta, queda quieta en su último
  cuadro.
- Es lento (unas 7 veces la duración del plano en una computadora común): se arma una vez por plano.

Lo que no se muestra nunca: claves reales (si se ve un `.env`, es uno de ejemplo), nombres, mensajes,
teléfonos o montos de tus clientes (van con `blur_css` o `--blur`) y tus precios internos.

## Qué se versiona

Los scripts y los JSON de ejemplo sí. Los cuadros, las capturas, las listas a difuminar y los
videos no: van a `work/` o a la carpeta de la receta, donde el `.gitignore` ya los deja afuera.
