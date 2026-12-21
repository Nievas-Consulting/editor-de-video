# Reels de prueba: qué son y cómo los usamos

Lo lee la inteligencia artificial cuando termina un reel vertical o cuando le preguntas por los reels de prueba,
para explicártelo y ofrecerte las versiones. No hace falta que lo leas entero.

## Qué son

Instagram tiene **reels de prueba** (en inglés, *trial reels*): un reel que se muestra **primero solo a personas que
no te siguen**. Después ves cómo le fue y decides si lo compartes también con tus seguidores. Así pruebas ideas y
ganchos sin cansar a quien ya te sigue con el mismo video.

- Las estadísticas de cada prueba aparecen en Instagram a las pocas horas (vistas, me gusta, comentarios y
  compartidos).
- **Quién puede usarlos:** la cuenta tiene que ser pública, y los demás requisitos los fija Instagram y van
  cambiando. Se revisan en su Centro de ayuda antes de armar el plan. Si al compartir un reel no te aparece la
  opción de prueba, tu cuenta todavía no la tiene.

Fuentes: Instagram, «Trial reels: Try content with non-followers first to see what performs best»
(https://creators.instagram.com/blog/instagram-trial-reels) y Meta, «Test Content With Non-Followers Using Trial
Reels», diciembre de 2024 (https://about.fb.com/news/2024/12/trial-reels-try-content-non-followers/).

## Cómo los usamos nosotros

Es nuestra forma de trabajar, como referencia. Tú decides cuánto tomas.

1. **Cada video principal sale en cuatro versiones:** el principal y tres de prueba.
2. **Cada versión de prueba cambia el color y la velocidad:** una en blanco y negro y un poco más rápida, otra
   más saturada y un poco más lenta, y otra cálida, con grano y un poco más lenta todavía. Si grabaste varios
   ganchos, cada prueba lleva además su gancho. **Cambiar solo el gancho no alcanza:** el resto del video es el
   mismo, e Instagram puede tomarlo como el mismo reel. Nos pasó: las primeras pruebas que subimos solo con otro
   gancho se veían iguales al principal.
3. **No salen a la misma hora que un principal.** Si una prueba cae a la hora de un principal, la corremos dos
   horas.
4. **El volumen:** hoy publicamos dos videos principales por día y seis de prueba. No es un número para copiar:
   conviene arrancar con lo que puedas sostener todas las semanas (por ejemplo, un principal con sus tres pruebas
   algunos días de la semana) y subir cuando lo tengas en ritmo.
5. **Se mira cuál funcionó.** La prueba que más alcance tuvo te dice qué gancho o qué idea repetir. Lo anotas en
   el registro de piezas de tu área de marketing (fecha, video, versión, cómo le fue), para que el plan de la
   semana siguiente salga de lo que funcionó y no de la intuición.

## Cómo se arman con el editor

Con el reel ya editado y aprobado, pide: **"haz las versiones de prueba de este reel"**. Corre:

```
python scripts/versiones_prueba.py output/<tu-reel>.mp4
```

Quedan al lado del principal: `<nombre>-prueba-2-blanco-y-negro.mp4`, `-prueba-3-saturada.mp4` y
`-prueba-4-calida.mp4`. No se vuelve a cortar nada ni se gasta saldo. Antes de dejar cada una se comprueba que dure
lo que corresponde a su velocidad, que sea vertical, que suene igual que el principal y que no sature. Si un reel
dura menos de 90 segundos y al frenarlo pasaría ese límite, se usan velocidades más suaves para no pasarse.

Solo para reels verticales: un video horizontal de YouTube no lleva versiones de prueba.

## Cómo se publican

- **Desde la app de Instagram:** al compartir el reel, eliges que sea de prueba. La primera vez conviene hacerlo
  a mano para ver la opción y confirmar que tu cuenta la tiene.
- **Programado, si después lo automatizas:** la publicación por la API de Instagram acepta reels de prueba solo
  cuando el video se envía por enlace (`video_url`) con `trial_params` como objeto en un cuerpo JSON
  (`{"graduation_strategy": "MANUAL"}`, o `"SS_PERFORMANCE"` para que se comparta solo si le va bien). Lo vimos
  el 01/12/2026: subido de otra forma, salió como un reel normal, sin ningún error. Después de publicar se
  comprueba que no haya salido a los seguidores. Fuente: la documentación de publicación de contenido de la API de
  Instagram en developers.facebook.com.
- **Publicar siempre es con tu OK.** El editor no publica: deja los archivos listos.

## Lo que no se hace

- Subir una prueba idéntica al principal.
- Subirla a la misma hora que el principal.
- Borrar el principal o una versión anterior: si rehaces una, la anterior se renombra, no se borra.
