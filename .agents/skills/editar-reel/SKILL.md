---
name: editar-reel
description: Convierte un crudo hablando a cámara en un reel o video de YouTube editado: cortado por mejor toma, con subtítulos palabra por palabra, visuales sincronizados y efectos. Usar cuando el usuario pase un video hablando a cámara y pida editarlo, cortarlo, sacarle las repeticiones, ponerle subtítulos o armar el reel. También para re-editar un proyecto ya armado o cambiar el estilo. Detecta el formato (vertical u horizontal) midiendo el video; nunca lo pregunta.
---
> **Antes de editar, lee `docs/reglas-de-edicion.md`:** es el estilo del dueño del canal. Si corrige algo, suma la regla ahí.
> Si ese archivo todavía tiene los ejemplos sin completar, o el dueño pasa videos o capturas de una edición que le gusta,
> corre antes la skill `definir-estilo`.
>
> **El dueño habla simple:** "más rápido", "sin música", "que los subtítulos se vean más", "como el video anterior". Tú
> lo traduces a los parámetros y le cuentas en palabras simples qué cambia. Nunca le pides un término técnico.


# editar-reel

Toma un crudo con errores y repeticiones y devuelve el video editado. Todo el
recorrido corre local salvo la transcripción (AssemblyAI) y las imágenes (fal.ai).

## Arrancar en un proyecto nuevo

**Si estás en el editor descargado, este paso ya está hecho:** sáltalo y ve a
"Antes de gastar". Es solo para armar un proyecto nuevo desde cero, y lo que
instala (scripts y la skill oficial de HyperFrames desde internet) se le muestra
al dueño antes y espera su OK.

```bash
python <skill>/scripts/bootstrap.py .    # estructura + scripts + .gitignore + git
npx skills add heygen-com/hyperframes    # instala la skill oficial de HyperFrames
# copiar .env.example a .env y completar las claves
# poner el crudo en input/
```

## Antes de gastar

Antes del primer paso pago, dile al dueño qué se va a usar, cuánto cuesta
aproximadamente y espera su OK. Pagan AssemblyAI (por minuto de audio):
`transcribe.py`, `refine_takes.py`, `transcribir_tramo.py` y los verificadores que
re-transcriben el corte. Paga fal.ai: `gen_texture.py`, que además reemplaza la
textura incluida (solo si el dueño quiere una nueva). Si no da el OK o no tiene
cuenta, `TRANSCRIPCION=local` en el `.env` hace todo el recorrido en su
computadora y sin costo. Instalar librerías (`pip install -r requirements.txt`,
`npm install`) también se muestra antes.

`common.py` busca la raíz del proyecto en el directorio de trabajo (o en
`EDITOR_ROOT`), así que los scripts funcionan copiados a cualquier lado.

## Antes de tocar nada

1. **Las claves van en `.env`, ignorado por git, y se leen una sola vez.** Ningún
   script las recibe por argumento ni las imprime. `.env.example` versionado y
   vacío. Verifica con `git ls-files` que nunca entraron al índice.
2. **El formato NO se pregunta.** Se deduce midiendo el video
   (`probe_source.py`): `aspect < 1` → reel vertical 1080×1920; `> 1` → YouTube
   1920×1080; `= 1` → se trata como vertical. Si el crudo no es exactamente 9:16
   o 16:9 (tolerancia 1%), se escala para entrar completo y se completa con
   **barras**. Nunca se deforma ni se recorta. La decisión queda en
   `work/source_info.json` y todo lo demás la lee de ahí.
3. **Nunca se trabaja sobre el 4K.** Proxy H.264 8-bit para todo; el original
   queda intacto en `input/` por si hace falta un master.

## El recorrido

```bash
python scripts/probe_source.py       # formato          -> work/source_info.json
python scripts/extract_audio.py      # audio mono 16kHz -> work/audio/
python scripts/make_proxy.py         # copia liviana    -> work/proxy/
python scripts/contact_sheet.py      # frames para MIRAR-> work/frames/
python scripts/transcribe.py         # AssemblyAI sucia -> work/transcript/
python scripts/group_by_pauses.py    # bloques y repes  -> docs/
# ...aquí se escribe work/guion-final.txt a mano...
python scripts/select_takes.py       # mejor toma       -> work/plan_corte.json
python scripts/refine_takes.py       # saca trabas      -> reescribe el plan
python scripts/apply_cut.py          # corta y pega     -> output/reel_cortado.mp4
python scripts/verify_cut.py         # aprueba o frena  -> work/verificacion.json
python scripts/gen_texture.py        # OPCIONAL, paga fal.ai: textura nueva -> composicion/assets/img/
python scripts/build_composition.py  # HTML completo    -> composicion/index.html
cd composicion && npx hyperframes check && npx hyperframes snapshot --at ...
cd composicion && npx hyperframes render --quality high --output ../output/reel_final.mp4
python scripts/verify_deliverable.py # el MP4 final     -> work/verificacion_entregable.json
```

`refine_takes.py` va **entre** el selector y el corte. `verify_cut.py` tiene que
correr después de cada cambio del corte: es el que escribe `words_final.json`,
del que salen todos los tiempos de la composición.

## Las seis cosas que hay que saber

### 1. La transcripción va SUCIA

`disfluencies=true`, español, timestamps por palabra. **No se toca este flag.**
Un crudo real tiene la misma frase grabada hasta 13 veces; las muletillas y las
repeticiones son la señal que permite elegir qué toma sirve. Una transcripción
limpia las borra y deja el material sin material.

### 2. El ASR miente justo donde hay trabas

Este es el aprendizaje más caro del proyecto. Cuando alguien se traba, AssemblyAI:

- **colapsa el intento fallido dentro de una palabra larguísima** (visto:
  `disponibles` de 2.34 s tapando un "Las 5 están dis-" + 1.12 s de pausa),
- **no lo transcribe** (un fragmento de 0.24 s que quedó sin texto),
- **corre los timestamps** (dio `Lessie` hasta 308.185 s cuando el habla cortaba
  en 307.400 s, y el colchón se comió el intento siguiente).

Consecuencia: **los bordes de corte se sacan del AUDIO, no del texto.**
`speech_map.py` calcula RMS por ventanas de 20 ms. El umbral se fija contra el
**pico** (p99 − 22 dB), no contra el piso: un audio limpio tiene silencio digital
real de −120 dB y "piso + margen" da un umbral absurdo que marca todo como habla.

Cuando un segmento tiene un silencio interno largo, hay que **re-transcribir cada
sub-tramo por separado**: es la única forma de saber qué dice cada uno cuando los
tiempos globales están corridos.

### 3. Se corta por mejor toma, no por silencio

Se escribe a mano `work/guion-final.txt` (una línea por frase, **nombres propios
bien escritos**) y el selector busca cada línea en la transcripción.

El método es **alineación semi-global**: el guion se alinea entero: los huecos en
el guion se pagan: contra un tramo libre de la transcripción. Eso es lo que
impide que gane "media frase que calza bien". Una ventana deslizante con score
normalizado **no** tiene esa propiedad; por eso no se usa.

Los tokens **no** se comparan por igualdad sino por **similitud de caracteres**,
y esa similitud entra al score de forma continua (`2*sim − 0.8`). Por eso
"Antropic"/"Anthropic" y "cloud"/"Claude" alinean sin problema, y: lo más
importante: **nunca le conviene dejar afuera la última palabra de la frase** por
una letra de diferencia: incluir una palabra parecida siempre paga más que el
hueco de omitirla.

Reglas: ante empate gana la toma **más tardía** (se repite hasta que sale bien);
la búsqueda es **monotónica**; si una línea no aparece con la exigencia pedida,
**frena** y no escribe plan.

### 4. El que corta no aprueba

Los verificadores son independientes de verdad: no leen el plan, no importan el
módulo que cortó, y usan **otro método de comparación** para que un error del
primero no se auto-confirme. El veredicto se calcula **una sola vez** y el JSON y
la consola se imprimen del mismo objeto; si no aprueba, `sys.exit(1)`.

**Prueba siempre el verificador en negativo.** Uno que nunca rechazó no está
probado. Fabrica el caso roto (audio mudo, video negro, video congelado, el corte
sin gráficos) y confirma que sale con error.

### 5. Un control que no puede fallar no es un control

Vale por sí solo. Ejemplos reales de este proyecto:

- "0 palabras huérfanas" contaba **cualquier** bloque visual como cobertura. Como
  hay un bloque por línea, la unión cubría todo **por construcción**. No podía
  fallar. Ahora solo cuentan los subtítulos y los visuales que tapan la banda.
- `no_tapar` estaba declarado en la geometría y **nunca se leía**: dos
  declaraciones, cero lecturas. Configuración muerta que da falsa seguridad.
- El verificador del entregable aprobaba **el corte pelado**: misma duración,
  misma resolución, mismo audio, mismo guion. Hizo falta un control que compare
  contra el corte y falle si el render perdió la capa gráfica.

Cuando escribas un control, pregúntate: **¿qué entrada lo haría fallar?** Si no
se te ocurre ninguna, no es un control.

### 6. El diseño se hace sobre el encuadre REAL

Antes de maquetar nada: saca frames repartidos, arma una hoja de contacto y
**míralos**. Anota en porcentajes dónde cae la cara, dónde caen las manos y qué
no se puede tapar. Con 4 frames puede no alcanzar (las manos aparecen y
desaparecen): si el rango no queda claro, saca 12.

Detalles del encuadre que importaron: la cara se mueve más de lo esperable en
horizontal, así que un elemento fijo pegado a un borde choca en algunas tomas; y
si el video está **espejado** (grabado con el preview de la cámara frontal), no
lo "arregles" con un flip: mueve la cara al otro lado y rompe toda la geometría.

## Composición

Se genera entera por código (`build_composition.py`); no se edita a mano.

- **Ningún tiempo escrito.** Todo sale de `words_final.json`: la transcripción
  del video **ya cortado**: que además guarda el **hash** del video del que
  salió. El generador lo verifica antes de maquetar: si el corte cambió y no se
  regeneró la transcripción, frena en vez de correr todos los subtítulos.
- **El estilo es una constante**; qué visual va en cada bloque vive en un JSON
  aparte, porque cambia con cada video.
- **Capas**: `video 0 · velo 1 · mockup 2 · subtítulos 40 · placas 60`. El velo
  atenúa el **video**, no el mockup ni los subtítulos.
- **Las pistas son solapamiento temporal, no capas visuales** (eso lo decide el
  `z-index`). Dos clips en la misma pista no pueden pisarse: un asignador que
  busca la primera pista libre resuelve solo que dos efectos seguidos no choquen.
- **Contraste**: se calcula componiendo la placa semitransparente sobre **blanco
  puro** (peor caso: video claro detrás), no sobre negro. Exigir 4.5:1 aunque AA
  pida 3:1 para texto grande, porque la compresión de video se come los
  contrastes justos.
- **Subtítulos**: de a 2-3 palabras, mayúsculas, resalte acotado a ~0.75 s y a la
  ventana visible. Los que cruzan un visual a pantalla completa se **recortan**,
  no se descartan. Un grupo que queda demasiado corto se **estira**, tampoco se
  descarta: descartarlo apaga el riel a mitad de frase.
- **Todo local**: fuente, GSAP y textura bajados al proyecto. El render no le
  pide nada a la red. Los efectos también se versionan: `*.mp3` en `.gitignore`
  barre los assets y un clone limpio renderiza mudo.

Detalles de encoding: los cortes salen con `-g 30 -keyint_min 30`. Sin eso
libx264 deja GOP de 8.3 s y el renderer avisa *"sparse keyframes → seek failures
and frame freezing"*.

### Dónde va el gráfico: depende del encuadre, no del formato

En un plano vertical suele quedar una franja sin sujeto entre las manos y la
cara: ahí va el mockup, **encima** del video.

En un plano medio horizontal esa franja **no existe**: el torso llega al borde
de abajo. Superponer un panel tapa la cabeza. La salida es la técnica `escena`:
**achicar el video** y anclarlo arriba, y usar la franja que se libera abajo.
Sale más dinámico que el cutaway y no tapa nada.

- El movimiento va con GSAP sobre el `<video>`; el fondo que aparece detrás es
  el `background` del root, no una capa nueva (una capa con `z-index` negativo
  depende del stacking context y se rompe cuando el video se mueve).
- **Cada gráfico entra con la palabra que lo nombra**: en el JSON va
  `"en": "<palabra>"` y el instante se busca en la transcripción. Si la palabra
  no está en el tramo, el build frena.
- Dos escenas seguidas tienen que usar **modos distintos** (`chips` / `panel`):
  el control de alternancia mira la variante, no solo la técnica.
- Hay un control que frena si el movimiento de dos escenas se pisa: son dos
  tweens sobre la misma propiedad y el video pega un salto.

### El volumen de los efectos se calcula contra la voz

Los volúmenes fijos funcionan hasta que llega un crudo grabado bajo. Pasó: con
la voz picando en −17.7 dB, el whoosh a volumen fijo picaba **6.7 dB por
encima**: se oía el efecto y no lo que decía la persona. Ahora se mide el pico
del corte y se bajan todos los efectos en proporción para que el más fuerte
quede unos 6 dB por debajo de la voz. Se chequea comparando el pico del render
contra el del corte pelado: tienen que ser parecidos.

### Las marcas que el ASR escribe mal

«Claude» sale como «Cloud». Como los subtítulos vienen de la re-transcripción,
la corrección va en un diccionario que se aplica al **texto** de las palabras,
nunca a los tiempos. Revisar el nombre propio de la marca en pantalla antes de
dar por cerrado el render.

## Verificar de verdad

Ver `references/verificacion.md` para los controles concretos y sus umbrales.

Dos reglas que no se negocian:

1. **Un check verde no dice si el diseño se ve bien.** Después de que pase,
   saca capturas de los momentos clave y **míralas**. En este proyecto las
   capturas encontraron dos defectos que el check aprobó: el velo apagaba los
   subtítulos por un `z-index`, y los paneles de altura fija quedaban medio
   vacíos.
2. **Nunca renderices solo porque el check pasó.** Pausa en el preview y espera
   aprobación.

## Cuando el usuario reporta algo que los controles no vieron

Créele y ve a los datos. En este proyecto el usuario escuchó tres trabas que
todos los verificadores habían aprobado, y tenía razón en las tres: el ASR las
había tapado. **El oído del usuario es evidencia**; un verde no lo refuta.

## Al entregar

- **Zonas seguras:** en vertical, ningún subtítulo ni texto en el 14% de arriba, el 35% de abajo y el 6% de cada
  costado (40% abajo si es un anuncio con aviso legal). Se revisa en las capturas antes de renderizar.
- **El ángulo y el registro:** si el video salió de una idea del área de marketing, lleva el nombre corto de su
  ángulo, y se anota en el área de marketing: fecha, archivo, tipo, ángulo y dónde se publica.
  Ver "Después de editar" en `AGENTS.md`.
- **Las versiones de prueba (solo reels verticales):** con el reel aprobado, ofrécelas en dos o tres líneas, sin
  tecnicismos: qué son los reels de prueba, que cada versión cambia el color y la velocidad para que Instagram no
  la tome como el mismo video, y cómo las usamos nosotros. Lo que dices sale de `docs/reels-de-prueba.md`: léelo
  antes y no agregues nada que no esté ahí. Si dice que sí, `python scripts/versiones_prueba.py output/<reel>.mp4`
  y le dices dónde quedó cada una. Si alguna no pasa sus controles, se lo dices y no la entregas. Si ya te dijo que
  no las quiere, no vuelvas a ofrecerlas: anótalo en `docs/reglas-de-edicion.md`.
- **Publicar no es parte de esta skill:** va por las conexiones del área y solo con el OK del dueño.
- **Pregunta qué cambiaría.** Cada corrección se suma como regla en `docs/reglas-de-edicion.md`, con su porqué.
