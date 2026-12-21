# Varias versiones de un reel

Un cuerpo con varios hooks, entregas posibles y controles de frases repetidas o faltantes.

## Varias versiones del mismo reel: un cuerpo, N hooks

Se graban varios hooks distintos seguidos y después el cuerpo con su CTA, todo
en un archivo. Las versiones son la misma edición con la cabeza cambiada.

`cut_variants.py --hooks 1,2,3,4` toma el plan ya hecho, trata esas líneas del
guion como hooks y arma un plan por versión: ese hook + todo el cuerpo. Frena si
un segmento mezcla un hook con líneas del cuerpo: al sacar los otros hooks se
llevaría parte del cuerpo puesto.

**Cada versión se corta entera desde el crudo, no se pega.** Cortar el cuerpo
una vez y concatenar con `-c copy` sería más rápido, pero `concat` con copia
exige parámetros de encode idénticos hasta el detalle y cuando no coinciden **no
falla**: entrega el audio corrido o un salto en el primer frame del pegado.
Cuesta N encodes; a cambio no hay pegado que revisar.

Para verificar, cada versión va contra **su** guion (`verify_cut.py --guion`):
el del cuerpo más su propio hook. Contra el guion entero, los tres hooks que esa
versión no lleva se reportan como faltantes, y son faltantes correctos.

Medido en un reel real (8:46 de crudo, 4 hooks): cuerpo común 83,8 s, versiones
de 86,8 a 91,3 s. Las cuatro aprobadas, similitud mínima 0,978, sobrante ≤0,3%,
0 trabas de texto y 0 de audio.

### Dos entregas posibles: versiones completas o piezas sueltas

`cut_variants.py` tiene dos modos y la diferencia es qué se entrega.

- **`--modo variantes`** (por defecto): N videos completos, el mismo cuerpo con la
  cabeza cambiada. Es el lote 0815.
- **`--modo partes`**: N+1 archivos **sueltos**: cada hook por su cuenta y el
  cuerpo por su cuenta. Se pidió así y es lo que se usó en un lote
  0830: él monta la combinación que quiere sin que el cuerpo se re-encode cuatro
  veces.

Lo que cambia es qué líneas del guion quedan en cada salida; el resto: cortar de
una sola pasada desde el crudo, nunca concatenar con `-c copy`: es idéntico.

`guion_variante.py --modo partes` arma el guion contra el que se verifica cada
archivo: el de un hook es **una sola línea**, el del cuerpo son las demás.

El control que sostiene los dos modos es el mismo y se hizo más estricto: si un
segmento junta una línea que queda con una que se va, **frena**. Antes solo
miraba la mezcla hook/cuerpo, así que dos hooks pegados en un mismo segmento
pasaban de largo y se entregaban juntos.

### Una pieza de 3 s sin pausas no es una cama de música

El control de trabas por audio declaraba **no aplicable**: y por lo tanto
rechazaba: cualquier audio que el mapa de habla devolviera como un solo tramo
continuo. La razón era buena: una cama de música sube el piso, todo queda por
encima del umbral y no hay silencios que medir, así que aprobar sería aprobar en
falso.

Pero hay otra causa para el mismo síntoma: **un hook de 3,5 s dicho de un saque**.
`google_hook4` («Google acaba de cambiar la manera en la cual todo el mundo usa
Claude») no tiene ni una pausa de 90 ms, y quedaba RECHAZADO por un control que en
realidad no tenía nada que buscar.

Lo que separa los dos casos es **cuánto puede hablar una persona sin pausar**, y
eso se mide, no se elige: sobre los seis crudos del lote 0830 (677 tramos de habla,
~34 minutos) el tramo continuo más largo es **6,46 s** y el p99 es 5,16 s.
`MAX_TRAMO_SIN_PAUSA` = 8,0 s deja margen sobre ese máximo medido.

- Un solo tramo y la pieza dura **≤ 8 s** → no hay silencio donde esconder una
  traba. El control se reporta `sin_pausas`, no rechaza, y **tampoco dice "ok"**:
  dice que no aplica y que el control de texto queda de guardia.
- Un solo tramo y la pieza dura **más** → eso ya no es habla. Sigue siendo
  `control_no_aplicable` y sigue rechazando.

El estado del control viaja al JSON en `control_de_audio`, así que un `APROBADO`
con el control apagado se distingue de uno donde el control corrió.

### El guion escrito da la estructura; la última toma da la redacción

Si el reel tiene su guion escrito (en `guiones/`, con los hooks textuales y el
cuerpo por bloques), **ese archivo se usa, pero no se copia y pega.**

Lo que se toma del papel es la **estructura**: qué líneas existen, en qué orden,
cuáles son hooks. Lo que se toma del crudo es la **redacción**: frente a cámara
la frase cambia siempre ("hablando como hablas tú" salió "respondiendo como
respondes tú"), y el selector alinea contra la transcripción, así que la línea
tiene que parecerse a lo hablado. Escribir el papel literal baja el score y a
veces manda la alineación a otra toma.

Cuál toma: **la última completa**, que es la buena. Y ahí está la palanca fina:
cuando una línea tiene varias tomas con redacciones distintas, **la redacción que
se escribe elige la toma**. Casos reales del lote 0815:

- `0815(3).mp4` línea 9: tres tomas; la última se comía el "segundo" de "este
  **segundo** prompt" y quedaba idéntica a la línea 7 ("le tiras este prompt").
  Escribiendo "segundo" en la línea gana la toma 256,1 s, que está completa y sí
  lo dice. La repetición desapareció sin tocar el motor.
- `0815.mp4` línea 10: la toma buena termina en "...no te gusta **antes de
  conectarlo**", y la línea 9 ya cerraba con "antes de conectar nada". Escribiendo
  la línea sin esa cola, la alineación corta el tramo en "gusta" y la cola queda
  afuera.

`match_guion.py` empareja cada crudo con su guion comparando **solo los hooks**:
son la parte distintiva. El cuerpo de dos reels del mismo molde comparte frases
("Guarda este video para cuando lo vayas a instalar") y ensucia el puntaje.

### Fusionar tomas contiguas mira el índice de palabra Y el tiempo

`resolver_solapes()` fusiona dos tomas en un solo segmento cuando son contiguas,
para que no haya corte en el medio y sea imposible repetir audio. "Contiguas"
era adyacencia de **índice de palabra**, que no implica adyacencia en el tiempo:
entre la última palabra de una y la primera de la otra puede haber cualquier
silencio.

En `0815(1).mp4` había **8,59 s** entre la línea 25 y el CTA, y la fusión metió
todo ese tramo (tomas falladas que el ASR no transcribió) adentro del segmento.
El corte pasaba de 141 s a 173 s de material a limpiar, y después `refine_takes`
tenía que sacarlo con riesgo de llevarse texto bueno.

Ahora la fusión pide además **hueco ≤ `MAX_HUECO_FUSION` (0,90 s)**: holgadamente
más que el colchón (`PRE_ROLL + POST_ROLL` = 0,42 s), así una respiración normal
sigue fusionando; y bastante menos que el silencio que deja una toma fallada. Con
más hueco hay silencio real donde cortar, y cortar ahí no puede repetir audio
porque las palabras son distintas y están separadas.

### "No repitas frases" es un control aparte del verificador

`verify_cut.py` contesta *¿el video dice lo que dice el guion?*. No contesta *¿el
video se repite a sí mismo?*: un corte puede ser 100% fiel al guion y aun así
sonar repetido. Por eso `check_repeticiones.py`, que busca n-gramas de 4 a 8
palabras repetidos **dentro de una misma versión** y se queda con el más largo de
cada familia.

Se corre sobre los guiones por versión que arma `guion_variante.py`, y hay que
correrlo **por versión y no sobre el guion entero**: la repetición típica no está
entre dos líneas del cuerpo, está entre **un hook y el cuerpo**, y solo aparece en
la versión que lleva ese hook. En el lote 0815, `0815(2).mp4` da limpio en la
versión 2 y repetido en las otras tres, siempre contra la misma línea del cuerpo.

Lo que encuentra no siempre se puede arreglar cortando. Cuando el hook y el
cuerpo dicen la misma idea con las mismas palabras, y el cuerpo tiene que ser
idéntico en las cuatro versiones, la única salida es tocar el guion: **eso se
reporta, no se decide solo.**

### "No dejes ninguna frase afuera" también es un control aparte

El otro lado de la misma moneda. `select_takes.py` garantiza que toda línea del
guion entra al video; nada garantiza que todo lo que se dijo esté contemplado por
alguna línea. Si el guion se escribió mirando el crudo por arriba y se salteó una
frase, el corte sale **aprobado** igual: el verificador solo compara contra el
guion, y esa frase no está en el guion.

`check_descartes.py` mira al revés: bloques de habla del crudo que ninguna línea
cubre. La salida se **lee**, no es pass/fail: casi todo lo que marca son tomas
falladas, que es justo lo que hay que descartar. Lo que se busca es el bloque que
dice algo nuevo.

Lleva una tabla de alias del ASR (`cloud`→`claude`, `git`→`kit`, `sueldo`→
`suelto`). Sin ella cada palabra mal oída rompe todos los n-gramas que la tocan:
en `0815.mp4` marcaba 26 bloques de 48, todos falsos; con alias, 5.

En el lote 0815 los 32 bloques marcados en los cuatro crudos eran todos tomas
falladas o intentos superados de líneas que sí están en el corte. Ojo con esos
"intentos superados": en `0815(3).mp4` una versión temprana del CTA ofrecía "una
guía para mejorar todos los copies de tu email, tus anuncios, tu contenido" y la
última ofrece "una guía para mejorar todos los textos que te devuelve Claude".
Las dos son válidas; gana la última, pero conviene mirarlas antes de tirarlas.
