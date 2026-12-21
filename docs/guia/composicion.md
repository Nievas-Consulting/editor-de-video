# Composición

Geometría, modos, mezcla de audio, gráficos, controles del build y assets.

## La composición

`build_composition.py` genera `composicion/index.html` entero. No se edita a mano.

**Ningún tiempo está escrito.** Todo sale de `words_final.json`: la transcripción
del video ya cortado. Cada línea del guion se ubica ahí por alineación, y de esa
ventana salen los subtítulos, los visuales y los efectos. Por eso nada puede
quedar desincronizado del audio.

**Para cambiar el look**: la constante `ESTILO` (`acido` · `brasa` · `hielo`).
**Para cambiar qué visual va en cada bloque**: `composicion/visuales.json`, que
está fuera del código porque cambia con cada video.

### Geometría por formato

El formato sale de `work/source_info.json` (medido, no configurado) y cada uno
trae su propia geometría porque el encuadre es otro:

| | vertical 1080×1920 | horizontal 1920×1080 |
|---|---|---|
| origen | **medido**  | **medido**  |
| no tapar | cara y 10-52%, manos y 78-100% | cara y 8-63% |
| subtítulos | y 1105-1405 px (57-73%) | y 700-784 px (65-73%) |
| gráficos | mockup sobre el video, y 232-518 px | modo escena, y 815-1030 px |

Las dos están medidas sobre frames reales. **La geometría es del encuadre, no del
formato**: si cambia el plano, hay que volver a medir antes de componer.

### El modo escena (horizontal)

En vertical hay una franja sin sujeto entre las manos y la cara, y el mockup va
ahí, encima del video. **En horizontal esa franja no existe**: el torso llega
hasta el borde de abajo. Un panel superpuesto tapa la cabeza entera.

Por eso la técnica `escena`: **el video se achica** a escala 0.58 anclado a
`y` 40 px, y la franja de abajo queda libre para los gráficos. El movimiento lo
hace GSAP sobre `#a-roll`, y el fondo que aparece detrás es el `background` de
`#root` (no una capa aparte: una capa con `z-index` negativo depende del
stacking context y se rompe sola cuando el video se mueve).

Dos modos, y alternan entre sí porque el control de alternancia mira la
**variante**, no solo la técnica:

- `chips`: tarjetas en fila, una por idea
- `panel`: una caja de terminal con filas

**Cada gráfico entra con la palabra que lo nombra.** En `visuales.json` cada
item lleva `"en": "<palabra>"` y el instante se busca en la transcripción del
cortado. Ningún tiempo se escribe a mano, igual que todo lo demás. Si la palabra
no está en el tramo, el build frena.

El control de solape del movimiento frena si la vuelta a pantalla completa de
una escena pisa el achique de la siguiente: son dos tweens sobre la misma
propiedad y el video pega un salto.

### La mezcla se calcula, no se fija

Los volúmenes de los efectos estaban fijos. Con un crudo grabado bajo, el whoosh
picaba **6,7 dB por encima de la voz**: se oía el efecto y no lo que decía.
Ahora `escalar_sfx()` mide el pico del corte y baja todos los efectos en
proporción para que el más fuerte quede `SFX_BAJO_LA_VOZ_DB` por debajo.
Medido en el hook: pico del corte −17,7 dB, pico del render −17,1 dB.

### El pico no alcanza para un sonido sostenido

`escalar_sfx()` iguala **picos**, y para un transitorio está bien. Para un
sonido sostenido no: el RMS de la voz está unos 20 dB debajo de su pico y el de
un golpe de bajo, a un par de dB. Con el pico igualado, el `impacto` del bloque
`medidor` quedaba **14.6 dB por encima de la voz** en su propia ventana y se
comía la frase. Los transitorios que ya venían sonando (`pop`, `whoosh`,
`chime`) daban entre +2.9 y +4.6 dB: eso es lo que los hace notar sin tapar.

Por eso hay una segunda pasada, `nivelar_efectos()`: mide el RMS de cada efecto
y el de la voz **en la ventana donde va a sonar**, y baja el que se pase de
`SFX_SOBRE_LA_VOZ_RMS_DB` = 5 dB. El techo es 5 y no 0 a propósito: **no toca lo
que ya sonaba bien**. En el hook 0819 bajó exactamente uno, el impacto, 9.4 dB.

La referencia nunca es el silencio: si un efecto cae en una pausa se usa el
nivel de la voz hablando menos 6 dB, para no apagarlo por haber caído en un
hueco. Y el volumen final es **por instancia**, no por tipo de efecto: el mismo
`pop` puede necesitar bajar en un tramo y no en otro.

Es la misma distinción que la cama de música: **el transitorio se mide en pico,
lo continuo en sonoridad.**

### El verificador de efectos: correlación, no energía

`verify_deliverable.py` es sordo a los efectos: re-transcribe la voz y compara
la imagen: así que un render que perdió la capa de sonido lo aprueba igual.
`verify_sfx.py` la mira: resta el audio del corte al del entregable y lo que
queda es lo que la composición agregó.

Tres cosas que costó descubrir y que hacen que el control sirva:

1. **Restar y mirar energía no alcanza.** El residuo trae también el ruido de
   recodificar la voz, que en un crudo grabado fuerte deja un piso de −25 dB.
   Un pico de 6 dB sobre ese piso puede ser el efecto o puede ser el codec. Lo
   que se hace es **correlacionar el residuo con la onda real del efecto**: el
   ruido del codec no se parece a un whoosh.
2. **El patrón no se toma del principio del archivo.** `chime.mp3` arranca con
   400 ms de silencio: un patrón sacado de ahí ES silencio, correlaciona 0.02 y
   el efecto parece ausente. Se toma el tramo más fuerte del archivo.
3. **El umbral se mide, no se inventa.** Para cada efecto se calcula la
   correlación en 200 posiciones al azar donde ese efecto no está: eso da el
   nivel de casualidad de ESTE audio. Un umbral fijo decía que `chime` no
   estaba cuando estaba 11 veces por encima del azar.

Y hay un desfase **constante** de +20 ms entre el corte y el render: es el
priming del codificador AAC, no una desincronización. Se mide como la mediana de
todos los efectos y cada uno se juzga contra esa mediana, no contra cero.

### La cama de música se mide en LUFS, no en pico

Un efecto y una cama no se miden igual. El efecto es un transitorio: lo que
molesta es su **pico**, y de ahí `SFX_BAJO_LA_VOZ_DB`. La cama es señal continua
y lo que se percibe es su **sonoridad**, así que va en LUFS.

Y la referencia tiene que ser el LUFS integrado, que trae *gating*: mide lo que
se **habla** y descarta los silencios. La media global del corte de reel1 da
−33,6 dB justamente porque la hunden las pausas: usarla como referencia dejaría
la cama inaudible. El LUFS de la misma voz es −29,8.

`preparar_cama()` recorta la música al largo del video, le **hornea** los
fundidos con ffmpeg (no van en el runtime: así el nivel que se mide es el que
suena) y calcula la ganancia para dejar la cama `MUSICA_BAJO_LA_VOZ_LU` = 15 LU
por debajo. Se declara en `visuales.json` (`musica.archivo` + `desde`); el
volumen **no** se escribe, igual que el de los efectos.

Medido en reel1: voz −29,8 LUFS → cama a −44,8 LUFS (ganancia −32,7 dB, volumen
0,0232). Aislando la cama por diferencia entre el render con música y el render
sin ella: **−43,9 LUFS**, o sea 14,1 LU por debajo de la voz. La cama sube el
total del render 0,1 LU (−27,6 → −27,7 LUFS) y el pico no se mueve (−7,2 dB):
no compite con la voz ni acerca el render al clipping.

**La constante arrancó en 18 LU y quien la escuchó la notó «muy bajita»: 15.** A oído,
18 LU es una cama que se nota solo en las pausas. Para bajarla más, 18-21; para
que se pelee con la voz, menos de 12.

`musica: {"archivo": null}` es como se declara "esta pieza no lleva cama" sin
borrar la nota que explica por qué. Antes solo se miraba si la clave existía, así
que ese `null` entraba igual a preparar la cama y reventaba al armar la ruta.

El asset original se versiona (`assets/music/`, excepción en `.gitignore` como
los efectos). La cama preparada (`_cama.mp3`) **no**: es un derivado que el build
rehace en cada corrida.

**Con cama, los controles de audio hay que correrlos sobre la voz aislada.** Es
el agujero que ya había marcado la auditoría. Por eso `build_composition.py`
acepta `--sin-musica`: arma el MISMO HTML sin la pista, se renderiza aparte y ese
render es el que va al verificador del entregable. El de música se verifica por
diferencia contra él.

```bash
python scripts/build_composition.py                  # el entregable, con cama
cd composicion && npx hyperframes render --quality high --output ../output/reel_final.mp4
cd .. && python scripts/build_composition.py --sin-musica   # gemelo para verificar
cd composicion && npx hyperframes render --quality high --output ../work/entregable/reel_sin_musica.mp4
cd .. && python scripts/verify_deliverable.py --video work/entregable/reel_sin_musica.mp4
```

### El último bloque se estira solo si ya no queda nada por decir

La regla era: el último visual llega hasta el final del render, para no dejar
unas décimas de A-roll pelado al cerrar (en un reel que loopea, eso pincha en
cada vuelta). Pero estiraba **siempre**, y así se comía un cierre en cámara
deliberado: en reel1 la placa del CTA quedaba 3,9 s en pantalla y el reel
terminaba en un cartel congelado en vez de en la cara.

El criterio ahora es la **intención, no un umbral**: se estira solo si el bloque
cubre la última palabra hablada. Si corta antes, el A-roll del final no es un
sobrante: es la decisión de cerrar en cámara, y esas palabras necesitan su
subtítulo. En reel1: placa 40,83 → 42,44 s (mientras dice «comenta skills y te
comparto la guía») y 2,3 s finales en cámara con subtítulo.

### Modo PIP: el video se corre y el gráfico ocupa lo que libera

`escena` ya achicaba el video, pero siempre al mismo lugar y dejando una franja
de 215 px abajo: alcanza para una fila de chips, no para un gráfico. El modo PIP
libera **medio frame**. En `visuales.json` se declara **dónde** va el video
(`"video_en": "derecha" | "izquierda" | "arriba"`), nunca un `transform`.

El corrimiento se **deriva**: un transform de GSAP mueve el centro, así que
dx/dy salen de la distancia entre el centro de la caja pedida y el del lienzo.
`zona_pip()` además frena si la caja declarada no mide lo que mide el video a esa
escala, o si el rectángulo del gráfico se pisa con el del video: con la caja mal
puesta, el gráfico se dibuja **encima** del video en vez de al lado.

**Dos gráficos seguidos no devuelven el video a pantalla completa**: encadenan de
una posición a la otra. Volver y salir de nuevo en 0,1 s es un rebote que se lee
como un error, y son dos tweens pisándose sobre la misma propiedad. Lo único que
sigue frenando es que el movimiento siguiente arranque antes de que termine de
entrar el anterior.

Cuatro técnicas nuevas, todas PIP: `logos` (grilla de marcas), `comparacion`
(pregunta + dos tarjetas), `ecosistema` (las marcas dentro de una caja) y
`titular` (texto suelto).

**Los logos van inline, no como `<img>`.** Un `<img>` no se puede repintar sin un
filtro, y un filtro sobre un glifo fino lo ensucia; inline, el `path` hereda
`currentColor` y toma el color neutro del CSS. `svg_logo()` frena si el archivo
no trae `viewBox` (no se puede escalar sin deformarlo) o si no tiene ningún
trazo. Los cinco están en `assets/img/logos/` con su `CREDITS.md`.

### Cuatro técnicas más: `medidor`, `modelos`, `puntos` y `flecha`

Salieron del hook del video de tokens (crudo `0819`), donde el pedido fue
explícito: **que la cara aparezca y desaparezca**. Un plano fijo de 73 s con la
misma cabeza en el medio no se sostiene, y el material no tiene B-roll.

- **`medidor`**: la única a **pantalla completa**: la cara no está. Un rótulo,
  una cifra enorme y una barra que se vacía de 100 a 0. La cifra **no se anima
  con un contador**: son N cifras apiladas en el mismo lugar y solo una
  encendida, prendidas y apagadas con `tl.set`. Un contador de verdad necesita
  un plugin de GSAP y, sobre todo, un callback por frame: y el render tiene que
  dar exactamente lo mismo en cada corrida, así que nada puede depender de
  cuándo corrió el navegador. La barra baja con `ease:"none"` para que vaya al
  mismo ritmo que los pasos de la cifra.
  Constantes: `ENTRADA_MEDIDOR` (0.45 s antes de empezar a vaciarse),
  `SALIDA_MEDIDOR` (0.40 s en cero antes de cortar: sin eso el cero no se llega
  a ver) y `MIN_VACIADO` (1.20 s; menos que eso no se lee como un vaciado y el
  build frena).
- **`modelos`**: PIP. Fichas en fila con el logo **adentro** de la ficha. Es
  distinta de `logos` a propósito: allá la caja del glifo y el nombre son dos
  piezas sueltas en una grilla; aquí es una sola tarjeta, que es lo que se lee
  como "ficha de producto".
- **`puntos`**: PIP. Lista numerada **sin recuadro**, en columna. Existe para no
  poner otra grilla de tarjetas dos bloques después de los chips: la alternancia
  la controla el build por nombre de técnica, pero dos técnicas distintas que se
  ven igual pasan el control y se ven repetidas igual.
- **`flecha`**: **no mueve el video y no tapa nada**. Es una chapa chica en la
  columna libre del encuadre. Nació de la otra mitad del pedido: *"en la parte
  final donde invito al grupo privado quiero estar en pantalla completa"*. O sea
  que ahí no se puede achicar el video ni meter un panel, y lo único que cabe es
  un rótulo apoyado encima.

### Los gráficos PIP entran con su palabra, si la tienen

`escena` ya anclaba cada gráfico a la palabra que lo nombra; los PIP entraban en
cascada de tiempo fijo. La cascada existe por una razón real: cinco logos de
marcas que la frase no enumera no tienen palabra a la cual engancharse: pero
cuando la frase **sí** los nombra ("si usas Claude, Gemini, Codex"), una cascada
de 0.13 s los mete a los tres antes de que diga el primero.

Ahora, si los items declaran `"en": "<palabra>"`, cada uno entra cuando se dice.
**O todos o ninguno**: media cascada y media ancla se ve como un error de
sincronía. Y si las palabras ancla quedan desordenadas respecto del audio, el
build frena: entrarían al revés de como se dicen.

### El video no puede recibir dos movimientos a la vez

`escena` y `pip` mueven **la misma propiedad** de `#a-roll`. Los controles que ya
había miraban cada familia por separado (escena contra escena, PIP contra PIP)
así que una escena que todavía estaba volviendo a pantalla completa cuando
arrancaba el achique de un PIP pasaba los dos controles y el video pegaba un
salto en el render.

Ahora se miden los intervalos de movimiento reales (bloque ± entrada/salida) de
**todas** las técnicas juntas y se frena si dos de familias distintas se pisan.
En el hook 0819 pasó de verdad: los chips terminan en 37.94 s y vuelven a
pantalla completa a las 38.28; los tres puntos tuvieron que empezar en 39.16
(`palabras: [6, null]`) en vez de en 38.20.

### El encuadre lo declara la pieza, no el formato

`GEOMETRIAS["horizontal"]` traía el encuadre medido sobre el hook del 0812: cara
de `y` 10% a 62%. El crudo `0819` está filmado **mucho más cerca**: cara de 3% a
66%, y manos gesticulando abajo en el tramo final: así que esos números ya no
describen el plano.

La geometría sigue trayendo el encuadre por defecto, pero una pieza puede
declarar el suyo en `visuales.json`:

```json
"encuadre": {
  "origen": "docs/encuadre-0819.md",
  "no_tapar": [["cara", 0.03, 0.66], ["manos", 0.88, 1.0]]
}
```

**Sin `origen` no se acepta**: un rango sin una medición atrás es un número
inventado, y todo el diseño cuelga de él. Los dos encuadres medidos están en
un documento de análisis interno (no incluido) (0812) y
un documento de análisis interno (no incluido).

### Sin subtítulos: los controles de la banda se declaran NO APLICABLE

Ya estaba escrito para el control de cobertura. Faltaba el otro: dónde cae la
banda de subtítulos se seguía evaluando aunque no hubiera ni un subtítulo. Con
el encuadre cerrado del `0819` eso frenaba el build por un choque **imaginario**
la banda del modo escena (`y` 64.8-72.6%) contra un mentón que llega al 66%,
de una caja que nunca se iba a dibujar.

Un control que mide una caja inexistente no protege nada: con `--sin-subtitulos`
los tres controles de la banda salen del paso y el reporte los deja escritos
como `no aplica (--sin-subtitulos)`, no como `ok`.

### `--sin-efectos`: la mezcla queda con la voz sola

Los efectos entran solos con cada gráfico. Suman producción y están medidos
(`escalar_sfx`), pero en una pieza donde lo único que se pidió es la animación
son una decisión que nadie tomó: y en una prueba se marcó justamente un
sonido que no le gustó. Con el flag, la única pista de audio es la voz.

### Mirar antes de renderizar: `vista_previa.py`

Un render de 73 s son ~2200 frames y varios minutos. Ver si un gráfico tapa la
cara o si un texto se sale de su caja son segundos: el script abre el HTML en
Chromium, **planta el frame real del video debajo** (extraído con ffmpeg),
emula el clipping del runtime (un elemento con `data-start` solo se ve dentro de
su ventana) y mueve la línea de tiempo de GSAP al instante pedido.

Un detalle que costó una lectura equivocada: el `<video>` se cambia por un
`<img>` **antes** de cargar la página, no después. GSAP resuelve sus targets al
crear el tween, así que un reemplazo posterior deja los tweens del video
apuntando a un elemento que ya no está en el documento: y el achique del PIP no
se ve. La primera captura mostraba el gráfico encima de la cara y el bug estaba
en la vista previa, no en la composición.

### El estilo `neutro`: jerarquía por luminancia

Nace de un pedido explícito: **no usar los colores de la marca** (el teal
el color de la marca). Pero además el video muestra logos de cinco marcas
distintas, y cualquier acento fuerte compite con ellos y "brandea" el frame con
una de las cinco. Así que no hay color: grafito, blanco y un gris frío. El
"acento" es un blanco apenas más frío: destaca por **brillo**, no por matiz.
Por eso la comparación contento/frustrado se distingue por luminancia y por el
**largo de una barra**, no por verde y rojo.

### Sin subtítulos

`--sin-subtitulos` para piezas donde el texto lo ponen los gráficos. Dos
consecuencias que no se tapan:

1. El control de cobertura de palabras se declara **no aplicable**: sin
   subtítulos solo quedarían los visuales, y como hay un bloque por línea la
   unión cubriría todo siempre. Un control que no puede fallar no es un control.
2. En el entregable, la gráfica pasa a ser **intermitente**: solo está donde hay
   un gráfico. El piso del 70% de `verify_deliverable` asume subtítulos casi
   permanentes; con `--sin-subtitulos` baja a 25%. No es aflojar: lo que ese
   control busca es una capa gráfica **ausente**, y eso da 0-5%, no 25%.
   Medido en el hook 0812: 67%.

### Las marcas mal oídas se corrigen en pantalla

El ASR escribe «Cloud Code». Los subtítulos salen de la re-transcripción, así
que la corrección va en `CORRECCIONES` y se aplica sobre el texto de las
palabras, **sin tocar los tiempos**.

### Capas

`video 0 · velo 1 · mockup 2 · subtítulos 40 · placas 60`. El velo atenúa el
**video**, no el mockup ni los subtítulos: si queda por encima, apaga
justamente el texto que tiene que leerse siempre.

### Controles que frenan el build

No avisan: frenan.

1. **Alternancia**: la misma técnica no puede caer en dos bloques seguidos.
2. **Sin dos pantallas completas a la vez**: si `visuales.json` queda mal
   armado y se pisan, falla en vez de renderizar cualquier cosa.
2b. **Un solo movimiento del video a la vez**: `escena` y `pip` mueven la misma
   propiedad; si los intervalos de movimiento de dos bloques se pisan, el video
   salta. Se mide entre familias distintas, que es donde no había control.
3. **Cobertura**: cada palabra hablada tiene que tener subtítulo o visual
   encima; si alguna queda huérfana, no se escribe el HTML.
4. **Lienzo = geometría**: el `data-width`/`data-height` tiene que coincidir
   con la medida para la que se maquetó.
5. **Contraste**: se calcula componiendo la placa semitransparente sobre
   **blanco puro** (el peor caso: video claro detrás), no sobre negro. Exige
   4.5:1, más que el 3:1 que pide AA para texto grande, porque la compresión de
   video se come los contrastes justos. Mínimo actual: **12.98:1**.

Los subtítulos que se cruzan con un visual a pantalla completa se **recortan**,
no se descartan: la frase no se pierde por un cruce de milésimas.
El resalte de cada palabra se acota a `MAX_RESALTE` (0.75 s) y a la ventana
visible del subtítulo, así ninguna queda encendida mucho más de lo que tarda en
decirse.

### Assets: todo local, el render no toca la red

- **Tipografía**: Bricolage Grotesque (SIL OFL, licencia incluida), variable,
  bajada a `assets/fonts/`. GSAP también está local.
- **Textura de las placas**: generada con fal.ai (`gen_texture.py`, flux/schnell,
  seed 7 fijo para que sea reproducible). Se valida midiendo luminancia y desvío
  una textura sin varianza es un rectángulo de color, no una textura.
- **Efectos**: los 19 que trae la skill `media-use`, bajo **Pixabay Content
  License** (uso comercial, sin atribución obligatoria, redistribución dentro de
  videos permitida). `CREDITS.md` copiado junto a los archivos.

### Pistas de audio

En HyperFrames la pista es solapamiento **temporal**, no capa visual (eso lo
decide el `z-index`). Dos clips en la misma pista no pueden pisarse, así que la
clase `Pistas` asigna a cada efecto la primera pista libre según su ventana:
por eso dos efectos seguidos caen en pistas distintas solos.
