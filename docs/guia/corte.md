# Corte y transcripción

Cómo se elige la toma, dónde miente el ASR, cómo se verifica y cómo se corta sin guion.

## El corte: por mejor toma, no por silencio

`select_takes.py` no busca silencios. Toma `work/guion-final.txt` (una línea por
frase, escrita a mano con los nombres propios **bien**) y para cada línea busca
en la transcripción el tramo de palabras contiguas que mejor la representa.

El método es **alineación semi-global**: el guion se alinea entero (los huecos
en el guion se pagan) contra un tramo libre de la transcripción. Eso es lo que
impide que gane "media frase que calza bien": una ventana deslizante con score
normalizado no tiene esa propiedad, por eso no se usa.

Los tokens **no** se comparan por igualdad sino por similitud de caracteres, y
esa similitud entra al score de forma continua (`2*sim - 0.8`). Por eso
"Antropic"/"Anthropic" y "cloud"/"Claude" alinean sin problema, y, más
importante, **nunca le conviene dejar afuera la última palabra de la frase** por
una letra de diferencia: incluir una palabra parecida siempre paga más que el
hueco de omitirla.

Otras reglas: ante empate gana la toma **más tardía** (se repite hasta que sale
bien); la búsqueda es **monotónica** (la línea N arranca donde terminó la N-1);
si una línea no aparece con la exigencia pedida, **frena** y no escribe plan.

Umbrales: score ≥ 0.70, cobertura ≥ 80%, tramo ≥ 60% del largo de la línea.

### Tomas pegadas

Cuando dos líneas se dicen seguidas sin pausa, el colchón del final de una se
mete en el arranque de la otra y el corte repetiría audio. Resuelto en
`resolver_solapes()`:

- Si los dos tramos son **contiguos en el original**, se fusionan en un solo
  segmento: no hay corte en el medio, así que es imposible que se repita.
- Si solo se pisan los colchones, el corte se mueve al medio del hueco real,
  con dos topes duros: nunca antes del fin de la última palabra de la primera,
  nunca después del inicio de la primera palabra de la segunda.

Los casos detectados se listan en `plan_corte.json → avisos`.

## El ASR miente donde hay trabas

Lección que costó un video aprobado que estaba mal. **La transcripción no sirve
para decidir dónde cortar en los bordes.** Cuando alguien se traba, AssemblyAI:

- colapsa el intento fallido dentro de una palabra larguísima
  (`disponibles` de **2.34 s**, tapando un "Las 5 están dis-" + 1.12 s de pausa),
- o directamente no lo transcribe (un `Luego` de 0.24 s que quedó sin texto),
- o corre los timestamps (dio `Lessie` hasta 308.185 s cuando el habla terminaba
  en 307.400 s, y el colchón se comió un fragmento del intento siguiente).

Por eso los bordes se toman del **audio**, no del texto:

- `speech_map.py` calcula RMS por ventanas de 20 ms y devuelve los tramos de
  habla. El umbral se fija contra el **pico** (p99 − 22 dB), no contra el piso:
  este audio tiene silencio digital real (−120 dB) y "piso + margen" daría un
  umbral absurdo que marca todo como habla.
- `refine_takes.py` corre después del selector. Parte cada segmento por sus
  silencios internos ≥ 0.40 s, **re-transcribe cada sub-tramo por separado**
  (única forma de saber qué dice cada uno cuando los tiempos globales están
  corridos), y prueba todas las combinaciones contra la línea del guion. La
  alineación penaliza el texto sobrante, así que un intento fallido pierde
  contra la toma limpia. Ante empate: menos pedazos y más tardíos.
  También ajusta los bordes de **todos** los segmentos al habla real: solo
  aprieta, nunca estira.

Los sub-tramos que sobreviven se emiten como segmentos separados: al concatenar,
el silencio de la traba desaparece solo, sin perder palabras.

### Y también miente los tiempos donde NO hay traba

En el crudo `0819` la transcripción global dejaba nueve palabras seguidas de
**0.02 s cada una** (`de manejarnos con las sesiones de Cloud. Así que`, todas
entre 30.00 y 30.16 s) y la palabra siguiente recién en 31.90 s. Leído como
viene, eso dice: "aquí se trabó y hay 1.74 s de intento fallido en el medio". Y
el mapa de habla mostraba energía de voz justo ahí, lo que parecía confirmarlo.

**No había ninguna traba.** Re-transcribiendo esa ventana aislada, dos veces y
con márgenes distintos, aparece la verdad: dice exactamente lo mismo que el
guion, corrido: las palabras van de 29.98 a 31.32 y la pausa real es de 0.24 s.
El ASR había comprimido una frase entera contra el final de un bloque.

La regla, entonces:

> **Nueve palabras de 0.02 s no son nueve palabras: son un tramo que el ASR no
> supo ubicar.** Antes de concluir que hay un intento fallido: y antes de
> escribir un borde a mano para sacarlo: re-transcribe esa ventana sola con
> `transcribe.py` sobre un recorte de ffmpeg. Es una llamada de 5 segundos y es
> la única fuente que no está corrida.

Señal para sospechar: varias palabras seguidas con duración igual al mínimo, o
un salto de más de un segundo entre dos palabras que en el guion son seguidas.

### Qué usar para los subtítulos

`words_cortado.json` (de `apply_cut.py`) remapea la transcripción **del crudo**,
así que hereda esos tiempos corridos: quedó en 165 palabras contra 170 reales.
Para los subtítulos usa **`work/transcript/words_final.json`**, que
`verify_cut.py` lee del video ya cortado.

## El verificador no es el que corta

`verify_cut.py` **no lee `plan_corte.json`** y no importa nada de
`select_takes.py`. Vuelve a transcribir el video ya cortado con AssemblyAI
(evidencia nueva) y usa su propio método de comparación: búsqueda por ventanas,
no la programación dinámica del selector: para que un error del selector no se
auto-confirme.

Controla cinco cosas: cobertura línea por línea, orden, texto sobrante (un
intento que sobrevivió se delata como palabras de más), trabas por texto (grupos
de 3+ palabras repetidos a ≤12 palabras; de a dos saltaba con español normal) y
**trabas por audio**.

El control de audio existe porque los otros cuatro no alcanzaron: aprobaron un
corte con tres trabas audibles, porque el ASR las había tapado. No pasa por el
texto: mira la energía y busca dos síntomas:

- **fragmento aislado**: habla de ≤0.35 s colgada entre silencios de ≥0.35 s
  (un arranque trabado que quedó),
- **silencio interno** ≥0.80 s (el respiro entre dos intentos que sobrevivió).

El veredicto se calcula **una sola vez** y el JSON y la consola se imprimen
desde ese mismo objeto, así no pueden discrepar. Si no aprueba, `sys.exit(1)`.

Probado en los dos sentidos: aprueba el cortado y **rechaza** el crudo sin
cortar (440% de sobrante, 161 trabas, exit 1).

## Cortar sin guion: por frase y por traba

Desde el 01/09 se graba **sin guion escrito**: las clases de la comunidad y
también los videos de YouTube, así que no hay texto externo contra el cual
emparejar. La ruta es otra y son tres scripts:

```bash
python scripts/probe_source.py input/<crudo>.mp4
python scripts/transcribe.py  input/<crudo>.mp4
python scripts/plan_frases.py --chica 7 --audio work/audio/<crudo>_para_asr_16k.wav \
                              --salida work/C2/plan-<clase>.json
python scripts/verify_frases.py --solo-plan --plan work/C2/plan-<clase>.json \
                                --audio work/audio/<crudo>_para_asr_16k.wav
python scripts/apply_cut.py --fuente input/<crudo>.mp4 --plan work/C2/plan-<clase>.json \
                            --salida output/C2/<clase>-limpio.mp4
python scripts/verify_frases.py output/C2/<clase>-limpio.mp4 \
       --plan work/C2/plan-<clase>.json --audio work/audio/<crudo>_para_asr_16k.wav \
       --guardar work/C2/words-<clase>-limpio.json
python scripts/verify_visual.py --video output/C2/<clase>-limpio.mp4 --pip x0,y0,x1,y1
```

**Dos unidades, no una.** La frase (`frases.py`, por la puntuación del ASR) separa
una toma de la siguiente; la **traba** (`trabas.py`) separa los tropiezos de
adentro de una frase, que el ASR puntúa de un tirón y que a nivel frase no se ven.
En C2-02 la regla de frase tiraba 14 y dejaba 15 tropiezos adentro, entre ellos
doce segundos seguidos de «ahora el accionable de ahora, el accionable de ahora,
el hace…».

**Una traba se corta solo si hay silencio de verdad en los DOS bordes.** No el
hueco que dice el ASR: ese reloj se corre medio segundo justo donde el habla va
encimada. Si no hay silencio, la repetición se deja: instrucción del creador:
*"es preferible que dejes alguna frase repetida o un espacio antes de cortarla"*.
El resto de las condiciones, con sus mediciones, está en el docstring de
`trabas.py` y en un documento de análisis interno (no incluido).

**`--tirar 63.9-65.9` es la salida a mano**, para lo que la regla no puede ver sin
arriesgarse a perder contenido: parafraseos, tomas anteriores que no repiten
palabra por palabra, un número que se corrigió. Queda escrito en el plan con su
motivo, así que se revisa después. En el video de YouTube del 02/09 fueron 15 de
92 pedazos; el resto salió solo.

**Lo que la transcripción no muestra, el corte no lo puede tirar.** AssemblyAI a
veces **colapsa** una repetición: mete tres intentos en una sola oración limpia y
el plan no ve nada que sacar. Lo canta el control de fidelidad (*"sobran N EN UNA
JUNTURA"*: el render dice palabras que el plan no prometió). Se arregla moviendo
el borde a mano: `--borde viejo=nuevo`, `--fin viejo=nuevo`, en segundos del
crudo, y queda escrito en el plan, y el número no se adivina: se saca
**re-transcribiendo un pedacito** desde el borde candidato y leyendo lo que sale.

**El reloj del ASR miente para los dos lados y por eso nada se decide con él.**
Puede poner una palabra medio segundo antes del silencio o estirar la anterior
hasta adentro; puede comprimir una palabra a 20 ms. Todo lo que decide un borde
dónde arranca un re-arranque, si hay silencio para cortar, qué palabra entra en
qué segmento: se mide sobre el mapa de habla del audio, y el ASR solo dice *qué*
se dijo. Los cinco casos medidos están en
un documento de análisis interno (no incluido).

**El verificador tiene tres controles y ninguno mira el plan para decidir:**
estructura (dónde cae cada corte, contra la puntuación del ASR y el mapa de habla),
fidelidad (el render re-transcripto contra lo que el plan promete) y **gramática**
(el render leído solo: ninguna frase que termine en preposición, artículo o verbo
sin complemento). El tercero es el que habría agarrado los 11 y 18 empalmes rotos
del 31/08, y solo reprueba lo que cae **pegado a un empalme**: una frase colgada
lejos de todo corte es como se dijo en el crudo, no algo que hizo el corte.

Antes de aceptar un APROBADO se le pasa un plan roto a propósito y tiene que
rechazarlo. Los tres de referencia viven en `work/C2/plan-roto-{A,B,D}.json`:
contenido cortado al medio, un borde de traba metido adentro del habla, y un
render que deja una frase terminada en «de». **Cada vez que se toca una regla se
vuelven a correr los tres, más el último corte aprobado, que tiene que seguir
aprobado.**

Cuando una juntura es legítima y ninguna regla la puede explicar, `--visto
134.78` la marca como **revisada a mano**: se sigue imprimiendo entera con su
motivo, pero no cuenta como rota. Es para que quede escrita, no para taparla.

## Sin guion escrito: la última toma de cada grupo

`select_takes.py` necesita guion. `clean_cut.py` no lo necesita pero solo saca
silencios: nunca corta habla, así que deja las 25 tomas de un hook una atrás de
otra. `pick_last_takes.py` cubre el medio: material con tomas repetidas y sin
guion escrito: con la regla que sale de cómo se graba: se repite hasta que sale
bien, así que **la buena es la última**.

Compara por **contención** y no por similitud pareja: un intento trabado es un
*prefijo* de la toma buena, y `SequenceMatcher.ratio()` los daría como distintos
porque castiga la diferencia de largo, que es justo lo que aquí no importa.

Ojo con su límite, que es el mismo de `group_by_pauses.py`: parte por pausas, y
cuando se repite **sin respirar** los intentos caen dentro de la misma frase. Si
pasa eso, el camino bueno es escribir el guion desde las últimas tomas y usar
`select_takes.py`, que busca por ventanas de palabras y no por pausas. Es lo que
se hizo en un reel con cuatro ganchos.

## El ASR se cayó una vez y dejó dos cosas

Si la cuenta de AssemblyAI se cae (un error 409 «Your account is disabled») o si
prefieres no gastar, hay dos piezas para seguir:

- **`transcribe_local.py`**: plan B con faster-whisper, mismo `words.json`, sin
  red. Es plan B y no reemplazo: AssemblyAI corre con `disfluencies=True` y
  Whisper por diseño **limpia** el texto, o sea que se come justo la señal con la
  que se elige qué toma sirve. En una computadora sin GPU, `large-v3` tardó 30
  minutos para 1:40 de audio (AssemblyAI hace 8:46 en 15 segundos); `medium` (el que
  se usa por defecto) cortó bien las tomas repetidas en una prueba; `small` es más
  rápido pero dejó una frase colgada. Con `TRANSCRIPCION=local`
  en el `.env`, todo el recorrido (también los verificadores) transcribe en local.
- **`verify_deliverable.py --sin-asr`**: declara el control del guion **no
  aplicable** y baja el veredicto a `APROBADO CON RESERVA`. Callarlo dejaría un
  `APROBADO` liso, indistinguible de una corrida donde el guion sí se comprobó.
