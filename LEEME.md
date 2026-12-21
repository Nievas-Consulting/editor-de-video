# Editor de video con inteligencia artificial

Grabas hablando a cámara, dejas el archivo en `input/` y le pides a la inteligencia artificial que lo
edite. Corta las pausas, las trabas y las tomas repetidas, pone subtítulos palabra por palabra cuando
el video los lleva, suma gráficos y pantallas reales de tus herramientas, y revisa el resultado antes
de dártelo. Sirve para reels verticales, videos horizontales de YouTube y clases o explicativos.

Trae lo aprendido editando reels, anuncios, videos de YouTube y clases: está en `docs/aprendizajes.md` y la inteligencia
artificial lo lee antes de cada edición.

## Lo que necesitas

- La app de Claude con un plan pago (pestaña Code), o Codex.
- **Python 3.10 o más nuevo**, **Node 22 o más nuevo** y **ffmpeg**. Si no los tienes, pídeselo a la
  inteligencia artificial: "instala lo que falte para este proyecto". Te muestra qué va a instalar
  antes de hacerlo.
- Una clave de **AssemblyAI** para la transcripción. Se paga por hora de audio: revisa su página de
  precios (https://www.assemblyai.com/pricing). Si no quieres usarla, pon `TRANSCRIPCION=local` en el `.env`: todo se transcribe en tu
  computadora, sin costo y más lento.
- Opcional: una clave de **fal.ai** si quieres generar imágenes (también se paga por uso).

## Cómo empezar

1. Copia `.env.example` como `.env` y pega tus claves ahí. **Nunca en el chat.**
2. Abre esta carpeta con la app de Claude (pestaña Code, **Open folder**).
3. Escribe: **"instala lo que haga falta para editar videos"**. Te muestra lo que va a instalar
   (las librerías de Python de `requirements.txt` y las de Node) y lo instala con tu OK.
4. Pon tu crudo en `input/` y escribe: **"edita el video que está en input"**.

Antes de cualquier paso que gaste saldo (transcribir con AssemblyAI, generar una imagen), te dice cuánto
cuesta y espera tu OK.

## Tu estilo

No tienes que saber de edición. Hay dos formas de decirle cómo te gusta, y se pueden combinar:

- **Muéstrale:** deja en `referencias/` videos o capturas de una edición que te guste (tuyos, una
  grabación de pantalla o una captura) y escribe **"quiero que mis videos queden como estos"**. Mide
  el ritmo de los cortes, las pausas y el volumen, mira los subtítulos, los colores, los gráficos y
  las transiciones, y busca lo que se repite. Se imita la edición, nunca el contenido de otro.
- **Que te pregunte:** escribe **"pregúntame qué estilo quiero"**. Te hace unas preguntas simples, de
  a una, con ejemplos: el ritmo, los subtítulos, la música, tu marca, lo que no quieres nunca.

Con eso completa `docs/reglas-de-edicion.md`, con números concretos, y te lo muestra antes de
guardarlo. Lo lee antes de cada edición, y cada vez que corriges algo ("más rápido", "sin música") te
propone sumarlo. Si tu estilo y `docs/aprendizajes.md` dicen cosas distintas, gana tu estilo.

## Cuando el video está listo

Si tienes tu sistema con el área de marketing, el video queda anotado ahí con la idea de la que salió,
para saber después cómo le fue. Publicarlo va por las conexiones de tu área y solo con tu OK. Con n8n
se puede sumar que te avise cuando está listo y lo suba a tu Drive.

## Reels de prueba

Cuando termina un reel vertical, te ofrece tres versiones para publicar como reels de prueba de Instagram (se
muestran primero a quien no te sigue). Cada una cambia el color y la velocidad, para que Instagram no la tome como
el mismo video. No vuelve a cortar nada ni gasta saldo. Qué son, cómo los usamos nosotros y cómo se publican, en
`docs/reels-de-prueba.md`, o pregúntale: **"¿cómo uso los reels de prueba?"**.

## Pantallas reales

Si en el video nombras una herramienta, se puede mostrar su pantalla real con tu cara en un cuadrado
abajo a la izquierda (el plano S), con un recuadro en la parte que nombras y lo sensible difuminado.
Cómo se graba cada tipo de pantalla está en `docs/guia/pantalla.md`.

## Música y efectos

- Los efectos de sonido de `composicion/assets/sfx/` son de Pixabay (ver `CREDITS.md`).
- La música no viene incluida. Baja la que quieras de una biblioteca con licencia (por ejemplo,
  Pixabay Music) y guárdala en `composicion/assets/music/`.
- Los logos de marcas que muestre el video van en `composicion/assets/img/logos/`.

Lo que viene de terceros y sus licencias está en `TERCEROS.md`.
