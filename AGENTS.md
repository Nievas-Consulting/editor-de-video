# Editor de video

Convierte un crudo hablando a cámara en un video editado: cortado, con subtítulos palabra por
palabra, visuales sincronizados y efectos de sonido. Todo corre desde Claude Code (o Codex):
se pide con palabras y la IA corre los scripts.

**Para editar un reel o un video, usa la skill `editar-reel`.** Trae el paso a paso completo.
**Para definir cómo le gusta al dueño que queden sus videos** (con videos o capturas de referencia, o
con una entrevista corta), usa la skill `definir-estilo`.

## Regla que ordena todo lo demás

**El formato no se pregunta: se mira del video.** `scripts/probe_source.py` lee el crudo y decide:

| aspect del crudo | formato | render |
|------------------|---------|--------|
| < 1 (vertical)   | reel vertical | 1080×1920 (9:16) |
| > 1 (horizontal) | youtube horizontal | 1920×1080 (16:9) |
| = 1 (cuadrado)   | se trata como reel | 1080×1920 |

Si el crudo no es exactamente 9:16 o 16:9, se escala para entrar completo y se completa con
barras. Nunca se deforma ni se recorta. La decisión queda en `work/source_info.json` y todo lo
demás la lee de ahí.

## Antes de editar: lo que ya sabe su sistema
Este editor va dentro del área de marketing de su negocio (`negocio/<NN>-marketing/editor-de-video/`). Desde aquí, su área es `../`, su negocio es `../../` y su segundo cerebro es `../../../segundo-cerebro/`. En un sistema armado antes puede estar al lado de las dos carpetas: ahí el cerebro es `../segundo-cerebro/` y el área, `../negocio/<NN>-marketing/`. Mira cuál de las dos es y léelos antes de preguntar: su marca (colores, tipografías, logo), cómo le gusta que queden sus videos, sus guiones y lo que ya decidió de sus redes. En el área de marketing están su contexto (`contexto.md`, o los documentos de `referencias/`: a quién le habla, su tono, lo que ya probó), sus reglas (`AGENTS.md`: quién da el OK para publicar) y, si tiene varias marcas, sus fichas en `marcas/` de su negocio. Lo que encuentres lo pasas a `docs/reglas-de-edicion.md` con su OK, y le preguntas solo lo que falta. Si ese archivo todavía tiene los ejemplos sin completar, antes del primer video corre `definir-estilo`. Si hace falta conectar algo (por ejemplo, su Drive para traer los crudos o una cuenta para publicar), investiga en la documentación oficial si tiene API o conector y cómo se obtiene el acceso, y guía a la persona paso a paso; la clave la pega ella en el `.env`.

## Claves

Viven **solo** en `.env` (copia `.env.example` y complétalo). Nunca se suben ni se pegan en el
chat. `scripts/common.py::load_env()` es el único punto de lectura.

- `ASSEMBLYAI_API_KEY`: transcripción. Si no está, se transcribe en local con `TRANSCRIPCION=local`.
- `FAL_KEY`: generación de imágenes (opcional).
- `TRANSCRIPCION=local`: todo el recorrido transcribe en tu computadora, sin costo y más lento
  (`MODELO_WHISPER`: `medium` por defecto; `small` es más rápido pero eligió mal las tomas en una prueba;
  `large-v3-turbo` da la precisión de un modelo grande con una velocidad parecida a `medium`, y conviene probarlo con
  un crudo propio antes de dejarlo; `large-v3` es el más preciso y mucho más lento).
- **El modelo de AssemblyAI se nombra siempre** (`MODELO_ASSEMBLYAI` en `scripts/transcribe.py`, hoy
  `assemblyai-stt-3-7`). Sin nombrarlo, AssemblyAI usa el que tenga por defecto ese día, y hay modelos que sacan las
  muletillas: el corte se queda sin la señal para elegir tomas. Si la transcripción avisa que no trae ninguna
  muletilla, se revisa en https://www.assemblyai.com/docs/getting-started/models antes de cortar.

## Gasto: siempre con OK

Antes de cualquier llamada paga se le dice al dueño qué se va a usar, cuánto cuesta aproximadamente y
se espera su OK. Llaman a AssemblyAI (si no está `TRANSCRIPCION=local`): `transcribe.py`,
`refine_takes.py` (una vez por tramo que re-transcribe), `transcribir_tramo.py` y los verificadores que
re-transcriben el video (`verify_cut.py`, `verify_clean.py`, `verify_deliverable.py`,
`verify_frases.py`, `verify_contra_guion.py`). Se paga por minuto de audio: se suman los minutos del
crudo y de cada verificación. `gen_texture.py` llama a fal.ai y reemplaza la textura que viene incluida:
solo si el dueño quiere una nueva. Sin OK, se pone `TRANSCRIPCION=local` en el `.env` y no se gasta nada.
Instalar programas también se muestra antes y espera su OK.

## Herramientas

| Para qué | Qué se usa |
|----------|-----------|
| Transcripción | AssemblyAI (español, palabra por palabra, con muletillas) |
| Render de HTML a MP4 | HyperFrames (`composicion/`) |
| Imágenes | fal.ai |
| Cortes, audio, proxy, cuadros | ffmpeg |

## Después de editar: el video vuelve a su área
- **Cada entrega lleva su ángulo,** si salió de una idea de la investigación del área de marketing (el nombre corto
  del ángulo). Se pregunta al empezar si no se sabe.
- **Se anota en el área de marketing:** se suma una línea en su registro de piezas
  (o en "Lo que ya probé" del contexto, si no hay registro): fecha, archivo, tipo de video, ángulo y dónde se va a
  publicar. Así la publicidad y la revisión de "cómo me encuentran" pueden medir cómo le fue.
- **Las versiones de prueba:** con un reel vertical aprobado, se ofrecen las tres versiones para reels de prueba
  de Instagram (`scripts/versiones_prueba.py`), explicadas con `docs/reels-de-prueba.md`. Si pregunta qué son los
  reels de prueba o cómo se usan, se le explica desde ese mismo archivo, sin agregar nada que no esté ahí.
- **Publicar** no lo hace este editor: va por las conexiones oficiales del área (Instagram, YouTube) y solo con el
  OK de quien diga sus reglas. Aprobar el video es el OK de esa publicación.
- **Con n8n (opcional, con su OK):** la edición corre en esta computadora, así que n8n sirve para lo de alrededor:
  avisar por el asistente interno o el correo que el video está listo, subirlo a una carpeta de Drive, y publicar lo
  aprobado el día que toca.

## Instalar (con OK del dueño)

```bash
pip install -r requirements.txt          # librerías de Python
npm install                              # Playwright, para grabar páginas
npx playwright install chromium          # el navegador que graba
```

La composición usa HyperFrames con `npx` (se baja solo la primera vez).

## Actualizar HyperFrames (con OK del dueño)
La versión está fija a propósito (`composicion/package.json`): así un video se vuelve a renderizar igual meses
después. No se actualiza sola ni el mismo día que sale una versión nueva. Para subir de versión:
1. `npx hyperframes@latest upgrade --project composicion --check` muestra qué cambia.
2. Con el OK del dueño, `npx hyperframes@latest upgrade --project composicion` cambia la versión fija.
3. Se renderiza una receta de ejemplo (`recetas/`) y se compara con la anterior. Si algo cambió, se vuelve a la
   versión previa (`git checkout composicion/package.json`).

## Las skills de HyperFrames
Vienen solo las que usa el editor: `hyperframes` (la de entrada), `hyperframes-core`, `hyperframes-cli`,
`hyperframes-animation`, `hyperframes-keyframes`, `hyperframes-creative` y `media-use`. HyperFrames tiene más (explicativos sin cara,
presentaciones, lanzamientos de producto, videos desde música y otras). Si la skill `hyperframes` deriva a una que no
está, o el dueño quiere un tipo de video nuevo, se le propone sumarla y, con su OK:
`npx skills add heygen-com/hyperframes` (trae todas; las que no se usan se pueden quitar después).

## Estructura

```
input/        el crudo original (no se toca nunca)
referencias/  videos o capturas de una edición que le gusta al dueño (no se suben)
recetas/      una carpeta por pieza con gráficos: sus fuentes se versionan, lo que genera no
              (tres de ejemplo: un reel con pizarra, un horizontal con pantalla y una clase)
work/         intermedios: audio, proxy, cuadros, transcripción
output/       entregables
scripts/      todo lo reusable
docs/guia/    cómo se corta, cómo se compone y cómo se arman versiones
composicion/  proyecto HyperFrames
guiones/      (opcional) guiones escritos, si se graba con guion
```

`input/`, `work/` y `output/` no se suben: son media pesada.

## Guías: lee solo la que necesites

| Si vas a… | Lee |
|---|---|
| Cortar: tomas, trabas, transcripción, verificación, sin guion | `docs/guia/corte.md` |
| Componer: geometría, mezcla, música, gráficos, controles | `docs/guia/composicion.md` |
| Entregar varias versiones o ganchos | `docs/guia/versiones.md` |
| Mostrar una página o una herramienta (plano S, capturas, escritorio) | `docs/guia/pantalla.md` |
| Lo aprendido en ediciones reales, por tipo de video | `docs/aprendizajes.md` (leer antes de cada edición) |
| Fijar el estilo propio (con referencias o entrevista) | la skill `definir-estilo` y `docs/reglas-de-edicion.md` |

## Decisiones que no se cambian

- **Se trabaja sobre un proxy, no sobre el original en 4K.** El original queda intacto en `input/`.
- **Audio a 16 kHz mono para transcribir.**
- **La transcripción es SUCIA a propósito (`disfluencies=true`).** Las muletillas y las repeticiones son la señal para decidir qué toma sirve. No cambiar este flag.
- **El diseño se hace sobre el encuadre real:** antes de poner subtítulos se mide dónde está la cara y dónde queda la banda libre.
- **Lo importante, fuera de lo que tapa cada red.** En vertical, ni subtítulos ni textos en el 14% de arriba, el 35% de
  abajo y el 6% de cada costado (40% abajo si el anuncio lleva aviso legal). Si el encuadre deja la cara justo ahí, se
  busca la banda libre más cercana dentro de la zona segura y se avisa. Las redes cambian su interfaz: se confirman
  en su ayuda oficial cuando el video es para un anuncio.

## Scripts

```bash
python scripts/probe_source.py      # detecta formato -> work/source_info.json
python scripts/extract_audio.py     # audio mono 16 kHz  -> work/audio/
python scripts/make_proxy.py        # copia liviana      -> work/proxy/
python scripts/contact_sheet.py     # cuadros + hoja     -> work/frames/
python scripts/transcribe.py        # AssemblyAI         -> work/transcript/
python scripts/transcribe_local.py  # plan B: faster-whisper local, mismo formato
python scripts/group_by_pauses.py   # bloques y repeticiones
python scripts/select_takes.py      # mejor toma por línea (con guion) -> work/plan_corte.json
python scripts/pick_last_takes.py   # sin guion: última toma de cada grupo repetido
python scripts/plan_frases.py       # sin guion: plan por frases y trabas -> plan_corte.json
python scripts/verify_frases.py     # sin guion: estructura, fidelidad y gramática
python scripts/refine_takes.py      # saca trabas        -> reescribe plan_corte.json
python scripts/apply_cut.py         # corta              -> output/ + words_cortado.json
python scripts/cut_variants.py      # varias versiones, o ganchos y cuerpo sueltos
python scripts/verify_cut.py        # aprueba o frena    -> work/verificacion.json
python scripts/check_repeticiones.py # frases repetidas dentro de una versión
python scripts/match_guion.py       # empareja crudo y guion escrito (guiones/ o GUIONES_DIR)
python scripts/gen_texture.py       # textura con fal.ai -> composicion/assets/img/
python scripts/build_composition.py # composición HTML   -> composicion/index.html
python scripts/vista_previa.py      # capturas sin renderizar -> work/preview/
python scripts/analizar_referencia.py referencias/<video>  # mide una edición de referencia -> work/referencias/
python scripts/verify_deliverable.py # revisa el MP4 final
python scripts/verify_sfx.py        # revisa que los efectos suenen
```

El orden importa: `refine_takes.py` va entre el selector y el corte. Todos aceptan la ruta del
video como argumento; sin argumento buscan el crudo en `input/`.

## Verificar siempre

Ningún video se da por terminado sin `verify_cut.py` y `verify_deliverable.py` en verde, y sin
mirarlo entero. El que corta no se aprueba solo.
