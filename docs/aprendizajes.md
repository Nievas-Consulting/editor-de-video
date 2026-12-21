# Aprendizajes de edición

Lo que se aprendió editando cientos de piezas con este método: reels, anuncios, videos de YouTube, clases de
formación y videos explicativos para clientes. Cada regla salió de un error real o de una corrección del creador
al ver el resultado, y lleva su porqué para que se entienda el criterio y no solo la orden.

**Cómo se usa:**

- La IA lo lee antes de cada edición, junto con `docs/reglas-de-edicion.md`.
- **`docs/reglas-de-edicion.md` manda sobre este archivo.** Ese es tu estilo; esto es lo aprendido en general. Si
  chocan (por ejemplo, aquí dice "sin música" y tú quieres música en ese tipo de video), gana tu regla.
- Dentro de este archivo, si dos reglas parecen contradecirse, gana la más específica para el tipo de video.
- El detalle técnico de cómo corta y compone el editor está en `docs/guia/corte.md`, `docs/guia/composicion.md` y
  `docs/guia/versiones.md`. Aquí se remite a ellas en vez de repetirlas.

Tipos de video que se nombran en "Cuándo aplica": **reel** (vertical, redes), **anuncio** (pauta paga),
**YouTube** (horizontal, largo), **clase** (formación), **explicativo** (video horizontal para un cliente o un
prospecto) o **todos**.

---

## 1. Antes de editar

**1.1. La pieza dice solo lo que dice el audio, no lo que dice el guion.**
Todo lo visual (carteles, tableros, escenas, capítulos, descripción) se arma contra la transcripción de lo
grabado, nunca contra el guion escrito.
**Por qué:** frente a cámara la gente cambia frases, nombra otras herramientas y se saltea remates. En una pieza,
de 75 momentos visuales armados sobre el guion, 18 no existían en el audio. Y unos capítulos de YouTube armados
desde el guion cubrían 5 minutos de un video de 9.
**Cuándo aplica:** todos.

**1.2. Lo que se dijo de más se deja.**
Si en la grabación aparece una frase completa que no está en el guion y no es una retoma, queda en el corte. Se
anota en la ficha de la pieza qué se sumó fuera del guion.
**Por qué:** el guion no es la vara para recortar lo que la persona agregó. Si lo dijo, es porque lo quiere. Un
corte que sacó un agregado "porque no estaba escrito" fue rechazado, y además se comió una palabra.
**Cuándo aplica:** todos.

**1.3. Lo que se corrige es cómo se escribe, nunca qué se dijo.**
Se arreglan marcas mal oídas, nombres propios y ortografía en el subtítulo. Pero si en el llamado a la acción dijo una
palabra clave distinta de la del guion, el cartel (y la palabra clave del post) dicen lo que dijo.
**Por qué:** un cartel que contradice la voz se nota en el acto y parece un error.
**Cuándo aplica:** todos.

**1.4. Antes de cortar, confirma que el crudo es el que corresponde.**
Transcribe y cruza contra el guion antes de empezar: puede faltar una toma, sobrar una grabación vieja o ser otro
archivo con el mismo nombre.
**Por qué:** un caché de audio que confundía dos archivos con el mismo nombre hizo que la transcripción de un video
de 56 s llegara hasta los 64 s.
**Cuándo aplica:** todos.

**1.5. Si hay dos fuentes de audio, se mide cuál es la buena.**
Cuando se graba cámara y pantalla por separado, no se asume qué micrófono es mejor: se mide el piso de ruido de
cada uno (dos líneas de código).
**Por qué:** una entrega salió con el audio del teléfono cuando el de la pantalla tenía el ruido 14 dB más abajo.
Una suposición sin medir vale lo mismo que cualquier otro dato inventado.
**Cuándo aplica:** YouTube, clase, explicativo.

**1.6. Lo que la pieza afirma se verifica antes de construirlo.**
Si el guion dice que algo es gratis, oficial, open source o ya está publicado, se chequea en la fuente. Si es
falso, se avisa antes de editar.
**Por qué:** un video que afirma algo falso daña más que un video que no sale.
**Cuándo aplica:** todos.

**1.7. Se propone el enfoque y se espera el OK.**
Para cada pieza nueva: cómo se ve, frase por frase, qué formato, qué gráficos. Después se construye.
**Por qué:** construir entero un enfoque que el creador no quería es la vuelta más cara de todas.
**Cuándo aplica:** todos (salvo un formato ya aprobado que se repite).

**1.8. Una réplica de un video ajeno lleva su plan visual, segundo a segundo.**
Se saca un cuadro cada 3 o 4 segundos, se cruza con la transcripción y queda una tabla de tiempo, voz y qué se ve.
La estructura del original se respeta; solo se cambia lo que sería falso dicho por ti, y eso se lista aparte con su
razón.
**Por qué:** cada vez que se "mejoró" la estructura del original por criterio propio, se abrió otra vuelta de
corrección. El original es el esqueleto, no un punto de partida.
**Cuándo aplica:** reel, YouTube (réplicas).

---

## 2. Corte

Cómo elige tomas y mide bordes el editor está en `docs/guia/corte.md`. Esto es lo que se aprendió encima.

**2.1. Gana la última toma completa.**
Se repite hasta que sale bien, así que la buena suele ser la última. Pero una toma partida (con un silencio largo
adentro de la frase) pierde contra la anterior dicha de un tirón.
**Por qué:** una línea dicha tres veces tenía la última con 3 s de silencio en el medio de una frase. Una toma
partida no es una toma.
**Cuándo aplica:** todos.

**2.2. La unidad de corte es la frase, no el bloque entre pausas.**
Un borde solo puede caer donde termina una frase. Una frase que quedó incompleta no gana aunque sea la última.
**Por qué:** la gente pausa en el medio de las frases todo el tiempo. Cortando por pausas, dos clases salieron con
frases cortadas al aire (sin su última palabra) y palabras colgadas del empalme anterior: 11 empalmes rotos en
una y 18 en la otra.
**Cuándo aplica:** todos.

**2.3. En un video largo sin guion, los bloques se eligen a mano leyendo el crudo entero.**
El plan automático sirve para leer; para cortar se equivoca. Se queda la última toma completa de cada sección, y
cada tramo que se tira queda anotado con su motivo.
**Por qué:** el plan automático tiró una pregunta buena porque minutos después otra sección empezaba igual, y dejó
secciones enteras grabadas dos veces con otras palabras (no se repetían palabra por palabra, así que no las vio).
**Cuándo aplica:** YouTube, clase.

**2.4. Un remate dicho una sola vez en una toma vieja se mueve detrás de la última toma.**
No se pierde ni se queda la toma vieja entera.
**Por qué:** el cierre de una sección se dijo solo en el primer intento; la toma buena lo omitía.
**Cuándo aplica:** YouTube, clase.

**2.5. Cada borde va donde la voz se apaga, medido en el audio, nunca en el fin de palabra del transcriptor.**
El final de cada tramo se extiende hasta el primer silencio de verdad (por ejemplo, la envolvente por debajo de
-55 dB durante 150 ms) y el inicio, lo mismo hacia atrás. Los últimos 40 ms antes de cada corte tienen que quedar
en silencio. Si el borde se corre más de 1,5 s, adentro hay otra toma: se decide a mano oyendo.
**Por qué:** el transcriptor marca el fin de palabra temprano. En la primera versión de un YouTube, 45 de 67 tramos
terminaban con la voz todavía sonando: frases sin su última palabra.
**Cuándo aplica:** todos.

**2.6. Con compuerta de ruido, el silencio está más abajo.**
Si el crudo tiene silencio digital (típico del celular), la voz se apaga con una cola de unos 0,3 s y el umbral
normal cae adentro de esa cola. El borde se sigue corriendo hasta un silencio de verdad (por debajo de unos
-70 a -75 dB).
**Por qué:** con el umbral de siempre, el corte se comía la cola de la última palabra.
**Cuándo aplica:** todos los crudos de celular.

**2.7. El aire en los cortes depende del tipo de video.**
- **Clase y YouTube:** unos 0,25 a 0,30 s de silencio antes de la primera palabra y después de la última, adentro
  del silencio que ya había, sin entrar nunca en la voz vecina. Una micro-repetición pegada (menos de unos 0,3 s
  entre las dos) se deja.
- **Reel y anuncio:** respiro corto entre frases (0,05 a 0,12 s), sin ninguna repetición (también las pegadas,
  cortando en el valle entre las dos) y con cada frase completa.

**Por qué:** en una clase, un corte "al límite" para sacar una repetición se comió una palabra. Una palabra cortada
es peor que una repetición: la repetición la saca el creador a mano en un segundo; la palabra perdida no vuelve.
En reels, en cambio, el ritmo manda y cualquier repetición se nota.
**Cuándo aplica:** según el tipo (ver arriba).

**2.8. Un corte a mitad de oración va en la pausa natural después de la palabra completa.**
Si entre la palabra que queda y la que se tira no hay ningún silencio, el corte va en el valle de energía entre las
dos con un fundido corto (20 a 100 ms), y se declara como excepción.
**Por qué:** cortar adentro de una palabra se oye como un tartamudeo. Un borde sin silencio se corre al valle
anterior si lo que suena después ya es la palabra siguiente.
**Cuándo aplica:** todos.

**2.9. Al comienzo del video no hay empalmes.**
Ni de imagen ni de audio. Si la grabación se comió el comienzo de la toma, el gancho empieza en la primera palabra
limpia, cortando en una caída de energía. No se completa con otra toma.
**Por qué:** en el primer segundo cualquier empalme se nota. Se probó tapar un empalme con un cambio de plano
("no tiene que haber un corte al inicio") y prestar solo el audio de otra toma ("estoy como trabado al inicio, se
repite"); los dos fueron rechazados. Y la toma resultó no estar incompleta: decía otra cosa. Lo que dice una toma
lo confirma quien la oyó, no se deduce del guion.
**Cuándo aplica:** reel, anuncio.

**2.10. Antes de editar, mide cuánto sigue el crudo después de la última palabra.**
Con menos de 0,5 s, la última palabra probablemente esté cortada por la propia grabación y el transcriptor la
completa por contexto. Se propone terminar en la palabra anterior.
**Por qué:** un reel terminaba en "al" porque la grabación se cortó diciendo "privado", y el transcriptor escribía
la palabra entera.
**Cuándo aplica:** todos.

**2.11. El final tiene un respiro.**
Después de la última palabra quedan unos 0,4 a 0,7 s de la persona mirando a cámara (si el crudo no los tiene, se
congela el último cuadro en silencio), y nunca el gesto de estirarse para cortar la grabación.
**Por qué:** terminar pegado a la última palabra se siente como un corte, como si el video no terminara.
**Cuándo aplica:** todos.

**2.12. Dos tramos contiguos con poca pausa se dejan juntos.**
Si entre dos tramos que se quedan hay menos de medio segundo, se unen en uno solo en vez de cortar en el medio.
**Por qué:** las colas de cada tramo se cruzaban y el corte repetía audio.
**Cuándo aplica:** todos.

**2.13. Cada borde se alinea a un cuadro exacto.**
Con cientos de cortes, cada borde cae en k/fps segundos. Video y audio se cortan en el mismo instante.
**Por qué:** el video se corta en cuadros y el audio en muestras; con tiempos sueltos, el desfase entre la voz y la
boca se acumula a lo largo del video.
**Cuándo aplica:** YouTube, clase (videos con muchos cortes).

**2.14. Un plano de cámara no puede arrancar antes del empalme de tomas.**
Si un plano empieza unas décimas antes de su palabra y ahí hay un empalme, se ven dos cuadros de la toma anterior y
después salta de pose. El plano se engancha al cuadro exacto del empalme.
**Por qué:** un salto de 2 cuadros pasó en las cuatro versiones de un reel; solo lo vio una auditoría.
**Cuándo aplica:** todos los que alternan planos de cámara.

---

## 3. Transcripción: dónde miente

`docs/guia/corte.md` explica por qué el reloj del transcriptor no sirve para los bordes. Lo que se sumó después:

**3.1. Transcribe por tramos, no el crudo entero de una vez.**
Sobre un archivo largo, el transcriptor salta tomas enteras, corre tiempos más de un segundo y deja huecos de 2 a
8 s donde hay habla. Se parte el audio en islas de habla (por energía) y cada una se transcribe suelta.
**Por qué:** en varias piezas, la transcripción del crudo entero perdió justo la toma buena (un saludo dicho tres
veces del que solo se oía el incompleto).
**Cuándo aplica:** todos.

**3.2. Los arranques en falso se buscan con un transcriptor que escriba las disfluencias.**
Whisper limpia el texto: junta "lo que, lo que quiero" en un solo "lo que quiero" y la transcripción da limpia
aunque el corte repita. Para buscar repeticiones se usa un motor con disfluencias (AssemblyAI con
`disfluencies`), o se buscan por energía y se oyen sueltas.
**Por qué:** varias repeticiones llegaron al video final porque el transcriptor las había alisado.
**Cuándo aplica:** todos.

**3.3. Y al revés: el transcriptor también inventa repeticiones.**
Sobre el MP4 entero a veces apila palabras y duplica una que la voz dice una sola vez (una "y y" que en el audio es una sola "y"). Cada
repetida que aparece se vuelve a oír en una ventana suelta de 5 s antes de cortarla.
**Por qué:** se cortó una "y" que existía una sola vez y la frase quedó coja.
**Cuándo aplica:** todos.

**3.4. Busca repeticiones de hasta 10 palabras, también no contiguas.**
Una toma rehecha entera no repite de a una palabra, y una frase del gancho puede repetirse en el cuerpo con otra
frase en el medio.
**Por qué:** una toma rehecha completa y un gancho que decía lo mismo que la primera frase del cuerpo pasaron dos
controles que solo miraban repeticiones cortas y pegadas.
**Cuándo aplica:** todos.

**3.5. Si el verificador no encuentra una frase, el corte se la comió hasta medir lo contrario.**
El transcriptor aprieta los tiempos de las palabras finales antes de un silencio largo. Se mide el silencio real en
el crudo alrededor del fin del tramo. Nunca se justifica con "lo dijo rápido".
**Por qué:** se dijo "está dicho rápido" de una frase que en realidad el corte cortaba. El creador lo oyó al
instante: si quien oyó el video dice que no se oye algo, se le cree a su oído antes que al transcriptor.
**Cuándo aplica:** todos.

**3.6. Whisper con prompt de muletillas inventa palabras en el silencio.**
Las anclas de tiempo salen de whisper sin prompt, y cada duda se confirma sin prompt.
**Por qué:** con un prompt para que escribiera muletillas, whisper llenó silencios con palabras que nadie dijo.
**Cuándo aplica:** todos (si usas whisper local).

**3.7. La palabra que arranca después de una pausa se ubica por energía.**
Los transcriptores corren la primera palabra después de una pausa hasta medio segundo (unos antes, otros después).
Se lleva al arranque medido en la envolvente.
**Por qué:** sin eso, los subtítulos y los carteles entraban antes de que sonara la voz, o tarde.
**Cuándo aplica:** todos.

**3.8. Una palabra pegada se separa mirando el espectro.**
Cuando la energía no separa dos sonidos (una "v" final y una "s" inicial rondan el mismo nivel), la proporción de
energía por encima de 4 kHz sí: la "s" es casi toda aguda.
**Por qué:** cortar por energía sola se comía media palabra.
**Cuándo aplica:** reel, anuncio (cortes apretados).

**3.9. Con música, los controles de audio se corren sobre la voz sola.**
La cama sube el piso y esconde silencios y trabas. Se renderiza un gemelo sin música para verificar (ver
`docs/guia/composicion.md`), y los bordes de corte se miden en la pista de voz.
**Por qué:** un control de trabas sobre la mezcla con música reportaba "0 trabas" con la misma confianza que un
análisis real, sin haber podido medir nada.
**Cuándo aplica:** todos los que llevan música.

---

## 4. Ritmo y planos

**4.1. Pantalla filmada o grabada: planos largos.**
La unidad es el plano, no la frase. Cada plano se queda lo suficiente para leerse (unos 2,5 s o más, nunca menos
de 1,5 s salvo que se justifique). Frases seguidas que muestran lo mismo van en un solo plano. Cuando la mano
recorre algo, el recorrido se ve entero. Se mide y se reporta la duración mínima y media de los planos.
**Por qué:** "es muy importante que los cortes no sean muy rápidos: siempre estar mostrando un buen momento la
pantalla". Un reel de referencia que cortaba rápido no se copió en esto.
**Cuándo aplica:** todos los que muestran pantallas.

**4.2. Ninguna escena abre vacía.**
Lo que una escena muestra tiene que estar en su primer cuadro. Ningún tramo dura más de 1,5 s con solo un título o
solo un logo: el armazón (tarjetas vacías, casillas sin tildar) entra enseguida del título y cada parte se
enciende con su palabra.
**Por qué:** varias entregas pasaron el verificador numérico y la hoja de cortes mostró escenas que abrían casi
vacías durante 1,6 a 2,4 s. Se leen como un error.
**Cuándo aplica:** todos.

**4.3. Los cortes de escena son secos.**
Un fundido entre una escena clara y una oscura deja un velo gris; un fundido desde blanco deja cuadros casi vacíos.
La escena nueva entra por corte seco, ya asentada (o con un paso animado corto de 8 a 12 cuadros, nunca un
fundido).
**Por qué:** fundidos de 0,1 a 0,35 s salieron como destellos en cuatro piezas distintas.
**Cuándo aplica:** todos.

**4.4. Los cambios de pantalla se esconden.**
El cambio de pestaña o de página se hace unas décimas antes, detrás del cuadro anterior, y entra por corte.
**Por qué:** cambiar de pantalla a la vista deja la ventana en blanco un instante.
**Cuándo aplica:** todos los que graban pantallas.

**4.5. Cada cambio de sección cae en un corte de voz.**
El salto de una escena a otra coincide con el empalme de audio o con el comienzo de la frase que la nombra, no con
la palabra clave del medio.
**Por qué:** así el salto se lee como intención y no como error. Cortar en la palabra clave dejaba una o dos
palabras sueltas en un cartel de la escena anterior.
**Cuándo aplica:** todos.

**4.6. Lo que ya está en el primer cuadro del cuerpo no entra animado.**
Si el gancho termina en una imagen y el cuerpo arranca en ella, los elementos ya están puestos, sin animación de
entrada.
**Por qué:** el sistema entero pasaba a un tablero que se armaba parpadeando justo en el corte.
**Cuándo aplica:** reel, anuncio.

**4.7. Edición delicada en los videos casuales a cámara.**
Pocos efectos y sutiles: movimiento suave, 3 o 4 frases clave limpias sin cajas, sonidos bajos. Lo que gustó en
otro formato no se traslada solo a otro estilo.
**Por qué:** diez paneles con texto, subtítulos permanentes y 37 efectos se leyeron como un tutorial: "está muy
guía la edición, necesito que sea más delicado".
**Cuándo aplica:** reel casual, YouTube a cámara.

**4.8. En la clase, la cara se ve la mayor parte del tiempo, pero no siempre.**
La cara entre el 70% y el 80% del video; nunca más de 40 s seguidos sin cara.
**Por qué:** un video con la cara el 100% del tiempo cansa, y uno sin cara pierde la conexión con quien enseña.
**Cuándo aplica:** clase.

**4.9. B-roll de biblioteca: poco, corto y en pausas.**
De 2 a 4 s, uno cada 40 s o más, nunca dos seguidos ni cruzando un cambio de bloque, ni sobre una frase clave o un
llamado a la acción. Entra y sale con corte seco en una pausa medida de la voz. Sin marcas reconocibles, sin textos
legibles en otro idioma, sin estética de ciencia ficción. Se eligen entre varios candidatos por hoja de contacto.
**Por qué:** un B-roll sobre una frase importante le roba la atención; un logo o un texto legible en el fondo
distrae y puede comprometer.
**Cuándo aplica:** YouTube.

**4.10. En un anuncio con persona y pantalla, nada de efectos de más.**
Partido de principio a fin, la cámara de la persona fija, sin velos, difuminados ni fundidos decorativos. Lo único
que se mueve es la pantalla, que se acerca a la zona de la que habla. Puede haber momentos puntuales de la pantalla
a cuadro completo, unos segundos y por corte seco.
**Por qué:** tres anuncios con gancho a pantalla completa, texto grande, B-roll y un difuminado fueron rechazados
juntos: "es cualquier cosa". Un formato simple y repetido funciona mejor que uno que cambia en cada pieza.
**Cuándo aplica:** anuncio.

---

## 5. Encuadre y cámara

**5.1. La persona siempre centrada.**
En el plano partido y a pantalla completa, la cara queda en el centro horizontal de su espacio: el mismo aire a
cada lado. Se mide en el crudo (detección de cara) y cada tramo lleva su recorte fijo, centrado en la mediana de la
cara de ese tramo. Se revisa con una línea al centro sobre un cuadro de cada plano.
**Por qué:** "hay más espacio de un lado que del otro". Se nota en todos los planos.
**Cuándo aplica:** todos.

**5.2. La cámara no se mueve dentro de un tramo.**
Encuadre fijo, sin seguimiento de la cara ni acercamientos automáticos, salvo que tu estilo lo pida.
**Por qué:** el seguimiento tiembla ("la cámara como que me va siguiendo… que no se mueva es muy importante"). Si
la persona se inclina y se sale del cuadro, se abre el recorte o se parte el tramo; no se la sigue.
**Cuándo aplica:** todos (el seguimiento suave solo si tu estilo lo pide).

**5.3. La geometría se mide sobre cuadros reales, no se estima.**
Dónde está la cara, dónde entran las manos y qué franja queda libre se mide con una hoja de cuadros y una grilla.
Si cambia el plano (otro día, otra ropa, otra silla), se vuelve a medir. Ver `docs/guia/composicion.md`.
**Por qué:** una medición con 4 cuadros vio las manos en 2 y fijó un límite equivocado; con 12 salió bien. Y la
cara se movía de 25% a 86% del ancho entre tomas, más de lo esperable.
**Cuándo aplica:** todos.

**5.4. La cara no se achica: se muestra menos.**
Si el crudo vertical mide lo mismo de ancho que el cuadro, achicar la franja de la cámara recorta la cara, no la
achica. Para que la cara no domine, menos tiempo en cámara.
**Por qué:** "no quiero que mi cara sea la mayor parte de la pantalla" se resolvió con la pantalla el 67% del
tiempo, no con una cara más chica.
**Cuándo aplica:** reel, anuncio.

**5.5. Sin aire desperdiciado sobre la cabeza.**
Cuando la persona va en una franja, el recorte arranca pegado al pelo. Si el pelo toca el borde de arriba porque
el crudo no tiene más imagen, se acepta antes que inventar aire con negro o fundidos.
**Por qué:** el hueco sobre la cabeza es espacio perdido, y una franja negra agregada "para dar aire" fue rechazada.
**Cuándo aplica:** reel, anuncio.

**5.6. El video espejado no se arregla con un giro.**
Si se grabó con la cámara frontal espejada y un texto del fondo se lee al revés, se tapa o se desenfoca. Nunca se
espeja el video.
**Por qué:** espejar mueve la cara al otro lado y rompe toda la geometría medida.
**Cuándo aplica:** todos.

**5.7. Pantalla filmada con el celular: solo la pantalla.**
Nunca se ve la mesa, el borde del monitor, la barra de tareas ni la pared. Todo plano se recorta a la pantalla,
desde el original en alta resolución, y se revisa el primer, el medio y el último cuadro de cada plano. Un tramo
donde la pantalla no llena el cuadro se reemplaza.
**Por qué:** el celular casi siempre filma de abajo y torcido. "Nunca se tiene que ver la mesa, solamente la
pantalla".
**Cuándo aplica:** todos los de pantalla filmada.

**5.8. Pantalla filmada: el color queda natural.**
No se aclara, blanquea ni corrige el balance de blancos. Solo recorte, escala y codificación, con la conversión de
color explícita. Se compara un cuadro del original contra el mismo cuadro del final.
**Por qué:** "siempre le quieres poner un tono más blanco. No, déjalo así, natural". Además, el celular ve la
pantalla más amarilla en los bordes que en el centro: una corrección global deja manchas de color, así que el
remedio es peor que el problema.
**Cuándo aplica:** todos los de pantalla filmada (salvo que tu estilo pida corregir).

**5.9. Para el próximo rodaje de pantalla.**
Apuntar al centro del monitor y más cerca, con la pantalla llenando el cuadro; filmar cada pantalla del plan con
6 a 8 s quietos sin mano; si una toma no muestra lo que se nombra cuando se nombra, esa parte se graba de la
pantalla directamente.
**Por qué:** cuando la voz es más larga que lo filmado, faltan planos y hay que reusar; cuando el celular apunta a
otro lado, la frase queda sin imagen.
**Cuándo aplica:** todos los de pantalla filmada.

**5.10. Un acercamiento corta entre renglones, nunca en una letra.**
El encuadre se mide contra las cajas reales de la página (renglones, burbujas, tarjetas), no a ojo. Si la cámara
tiene que viajar por encima de texto, entra por corte seco. Ninguna página se acerca más que su ancho legible.
**Por qué:** tres vueltas de auditoría encontraron acercamientos que cortaban letras y textos por el costado.
**Cuándo aplica:** todos los que muestran pantallas.

**5.11. Donde de lejos no se entiende, la cámara se acerca.**
Se arranca con la pantalla entera y se acerca despacio a lo que se nombra; el cierre vuelve a la vista entera.
**Por qué:** sin acercamientos, una pantalla completa en un cuadro vertical no se lee: "cuando de lejos no se
entiende mucho, está bien que hagas zoom".
**Cuándo aplica:** reel, anuncio, YouTube.

**5.12. Cada vista se graba al tamaño de la ventana que la va a mostrar.**
Una interfaz apaisada recortada a una ventana vertical o casi cuadrada deja afuera la mitad o la muestra diminuta.
Se graba cada vista con su propio tamaño.
**Por qué:** recortar después nunca alcanza; grabar al tamaño correcto sí.
**Cuándo aplica:** todos los que graban pantallas.

**5.13. Una interfaz se muestra completa.**
Con sus barras laterales y superiores; lo delicado se difumina, pero no se esconde la interfaz.
**Por qué:** sin las barras, el sistema "parece que es de mentira".
**Cuándo aplica:** todos los que muestran un sistema propio.

---

## 6. Subtítulos y texto en pantalla

Cómo se generan y dónde caen los subtítulos está en `docs/guia/composicion.md`. Lo aprendido:

**6.1. Cuándo van subtítulos.**
- **Reel y anuncio:** sí.
- **Clase, explicativo y video casual a cámara:** no. Las palabras clave quedan escritas en el gráfico.

**Por qué:** en un reel mucha gente mira sin sonido. En una clase o un video para un cliente, los subtítulos
compiten con lo que se dibuja y le quitan seriedad ("no tiene que tener subtítulos").
**Cuándo aplica:** según el tipo.

**6.2. Subtítulos en frases cortas, nunca de a una palabra.**
Frases de hasta unos 22 caracteres. Cada una entra cuando empieza a decirse y queda hasta la siguiente.
**Por qué:** a una palabra por cartel, el ojo no llega a leer y la frase no se arma: "va demasiado rápido y no se
entiende, ponlo en frases".
**Cuándo aplica:** reel, anuncio.

**6.3. Ningún cartel dura menos de medio segundo.**
Una palabra suelta cortada por una coma se une con la siguiente. Lo mismo el último cartel corto de un bloque.
**Por qué:** carteles de 0,37 a 0,45 s aparecieron en varias auditorías; no se alcanzan a leer.
**Cuándo aplica:** reel, anuncio.

**6.4. Las frases se parten por sentido.**
Si una frase hay que cortarla por largo, se corta antes de un conector ("y", "para", "pero", "con", "que"), nunca
entre un número y su unidad ni en el medio de una expresión. Los números van en cifras.
**Por qué:** un cartel que deja la última palabra de una idea para el cartel siguiente se lee mal. Y el transcriptor no siempre pone
punto donde la voz cierra la frase: hay que agregarlo para que un cartel no junte dos frases.
**Cuándo aplica:** reel, anuncio.

**6.5. Subtítulo sin caja: letra blanca con contorno oscuro, anclado por el pie.**
Si sale a dos líneas, crece hacia arriba y nunca tapa la cara. Con pantalla partida va en la juntura; a pantalla
completa, abajo. Sobre fondo claro el contorno tiene que alcanzar; si no, el fondo se oscurece en esa franja.
**Por qué:** "el subtítulo no quiero que tenga ese fondo negro". La caja ensucia el cuadro.
**Cuándo aplica:** reel, anuncio (salvo que tu estilo pida caja).

**6.6. Un subtítulo no cruza un cambio de plano.**
Se mira el comienzo de su última palabra, no el fin que da el transcriptor, y se corta unos 20 ms antes del cambio.
**Por qué:** el formato de subtítulos redondea a centésimas, y eso alcanza para que un cartel quede un cuadro sobre
el plano siguiente.
**Cuándo aplica:** reel, anuncio.

**6.7. Las correcciones del subtítulo se atan a su aparición.**
Un reemplazo de palabra ("ahí" por "hoy") se aplica a esa aparición, no "desde un segundo en adelante" ni a todas.
Las correcciones de sentido (varias palabras mal oídas) se hacen antes de agrupar en carteles, y van por contexto,
no por diccionario.
**Por qué:** una corrección global pisó otra frase diez segundos después; otra cambió el acento de un verbo para una
frase y lo dejó mal escrito en otra. Una tabla de correcciones copiada de otra pieza metió palabras equivocadas.
**Cuándo aplica:** todos los que llevan texto de la voz.

**6.8. Mientras está la chapa del llamado a la acción, no va el subtítulo que dice lo mismo.**
Y lo que la voz nombra en el cierre (el enlace, la guía) queda entero a la vista, sin que la chapa lo tape.
**Por qué:** el mismo texto dos veces encimado se ve como un error.
**Cuándo aplica:** reel, anuncio.

**6.9. El texto en pantalla no es un teleprompter.**
Etiquetas de una o dos palabras y frases cortas, nunca oraciones del guion ni líneas que expliquen qué hacer.
**Por qué:** leer lo mismo que se oye cansa y achica la imagen.
**Cuándo aplica:** todos.

**6.10. La tipografía se comprueba en el cuadro final.**
Si falta el archivo de la fuente, el quemado de subtítulos cae en una fuente del sistema sin avisar (típicamente
Arial). El nombre de familia tiene que ser el real del archivo, y se mira un cuadro de cada versión antes de
entregar. Que el navegador diga que la fuente cargó tampoco prueba nada: puede haber cargado un subconjunto.
**Por qué:** una entrega salió en Comic Sans con el navegador diciendo que todo estaba cargado, y otra en Arial con
el archivo de subtítulos pidiendo otra fuente.
**Cuándo aplica:** todos.

**6.11. Usa siempre la misma paleta y las mismas tipografías de tu marca.**
Si haces varias versiones de un gancho, cada una puede llevar una tipografía distinta, pero todas de una lista
corta y propia por tipo de video, y nunca una que hayas descartado.
**Por qué:** la coherencia hace que el público reconozca tus piezas.
**Cuándo aplica:** todos.

---

## 7. Gráficos, pantallas y escenas

**7.1. Cada gráfico entra con la palabra que lo dice.**
Con una tolerancia de unos 0,3 s, anclado a la transcripción del corte. Ningún tiempo se escribe a mano.
**Por qué:** un dibujo que entra antes adelanta el remate; uno que entra tarde se ve desconectado.
**Cuándo aplica:** todos.

**7.2. Lo que tiene pantalla real se muestra real; lo que no, se construye.**
Capturas reales del sistema cuando existen; lo que ninguna pantalla hace va dibujado.
**Por qué:** un tablero dibujado donde existía uno real "no termina de convencer… más impactante y más realista".
**Cuándo aplica:** todos.

**7.3. Las pantallas de muestra se leen como software en uso.**
Todo el texto que se ve es interfaz: nombres de sección, estados, tareas, datos concretos. Nunca frases de
narrador ni explicaciones de la oferta: eso va en la voz. Antes de grabar, se revisa por código que ningún texto se
salga de su caja.
**Por qué:** "no tiene que parecer preparado para el video, tiene que parecer algo que una empresa podría estar
usando".
**Cuándo aplica:** anuncio, reel.

**7.4. Lo que se lee en pantalla te deja bien parado.**
Antes de grabar se leen los textos que entran en cuadro como los va a leer quien mira. Nada que sugiera descuentos,
precios altos o problemas del negocio.
**Por qué:** una tarjeta de una pantalla de muestra hablaba de bajar el precio de un plan y dejaba la idea de que
se cobra caro.
**Cuándo aplica:** todos los que muestran pantallas.

**7.5. Lo ficticio tiene que ser coherente.**
Si una muestra lleva cifras ilustrativas, cuadran entre sí de pantalla a pantalla (las sumas, los totales, las
fechas, quién hizo qué antes). Las cuentas y dominios inventados se prueban antes de usarlos (pueden existir), y
los teléfonos van claramente ficticios.
**Por qué:** una auditoría encontró totales que no sumaban, una oferta anterior a la visita y un dominio "inventado"
que existía.
**Cuándo aplica:** todos los que muestran datos de ejemplo.

**7.6. Sin números afirmados que no se puedan sostener.**
Ni dichos ni legibles en pantalla: retornos con número, porcentajes de mejora, plazos de entrega. En un tablero
construido, barras y curvas sin cifras.
**Por qué:** los números de una muestra suenan a métricas reales y comprometen.
**Cuándo aplica:** reel, anuncio.

**7.7. Logos: solo arte oficial.**
Nunca se dibuja un logo ni uno "parecido". Se toma de una biblioteca confiable o del sitio oficial de la marca, se
pinta con su color oficial (muchos vienen en negro) y se anota la fuente. Si no hay uno confiable, va un ícono
genérico, nunca un logo equivocado.
**Por qué:** un logo mal hecho se nota al instante y resta credibilidad a toda la pieza.
**Cuándo aplica:** todos.

**7.8. Arquitectura, no círculo.**
Un sistema se dibuja como un equipo: bloques, tarjetas con logos reales, líneas finas que no cruzan cajas. Un ciclo
es una línea que vuelve, no la forma del dibujo.
**Por qué:** el sistema impresiona cuando se ven varias partes conectadas, no un diagrama de flechas en círculo.
**Cuándo aplica:** todos los que explican un sistema.

**7.9. Cada frase va a la pantalla que la dice.**
Quedarse en una sola vista no sorprende. Cada frase muestra un resultado concreto, y las fuentes se alternan
(pantalla real, funcionalidad, ejemplo), sin dos planos seguidos de lo mismo. Un mismo mapa de la estructura se
muestra una sola vez, nunca dos mapas que cuentan lo mismo.
**Por qué:** un anuncio que solo mostraba el diagrama fue rechazado: "que se muestre algún documento, ejemplos".
**Cuándo aplica:** reel, anuncio.

**7.10. Una marca sobre texto es un recuadro por fuera, nunca una elipse.**
Un recuadro redondeado con unos 12 px de aire alrededor. La elipse solo alrededor de un dibujo sin texto cerca.
**Por qué:** la elipse corta las letras; así salió en tres vueltas de auditoría.
**Cuándo aplica:** todos.

**7.11. Nada de cursores fantasma.**
Un sistema propio se muestra por sus resultados (un documento que se arma, una calificación), no con un cursor que
navega solo. Un cursor solo si es la mano de quien habla.
**Por qué:** un cursor que se mueve solo parece una demo armada.
**Cuándo aplica:** todos.

**7.12. Un video explicativo cuenta el resultado, no la técnica.**
Cada herramienta es una pieza con su función, explicada por arriba. Se fija primero el resultado que el video vende
y cada parte se cuenta por lo que le hace a ese resultado.
**Por qué:** "tiene que ser algo que pueda entender todo el mundo y sentirse identificado". Copiar los nodos de una
presentación de venta tal cual quedó chato.
**Cuándo aplica:** reel, explicativo, YouTube.

**7.13. Las escenas animadas se graban cuadro por cuadro con el reloj controlado.**
Si una página se mueve sola, se graba con el reloj pausado y avanzando 1/fps por cuadro; las animaciones CSS se
avanzan aparte. Un motor que dibuja cada cuadro solo a partir de t es lo más confiable.
**Por qué:** con el reloj real, un viaje de cámara de 2 s pasaba en 4 cuadros y los estados cambiaban antes de
tiempo.
**Cuándo aplica:** todos los que graban escenas HTML.

**7.14. Una regrabación parcial cubre el fundido entero.**
Si se regraba un tramo para cambiar un texto, la ventana termina con todo quieto.
**Por qué:** quedaron 6 cuadros con el texto viejo al final de un fundido.
**Cuándo aplica:** todos los que graban escenas.

**7.15. Toda herramienta que nombras va con su pantalla real, en el plano S.**
Si en la grabación nombras o explicas una herramienta, se ve su pantalla real, no un dibujo, y no queda afuera. El
plano S la muestra a cuadro completo, con tu cara en un cuadrado redondeado abajo a la izquierda. La forma que mejor
funcionó: capturas fijas o un clip tranquilo, con un recuadro verde que entra en la palabra que nombra la parte y un
fundido corto entre pantallas, sin zoom y sin cursor. Lo sensible va difuminado (nombres, mensajes, teléfonos,
montos); los precios públicos de una herramienta se pueden mostrar, los tuyos internos no. Herramientas:
`scripts/pantalla/capturar_web.cjs`, `armar_fotos.py`, `grabar_escritorio.py` y `plano_s.py` (ver
`docs/guia/pantalla.md`).
**Por qué:** una pantalla dibujada donde existía la real se rechazó ("no tiene que quedar afuera"), y la versión con
capturas fijas, recuadros y fundidos se aprobó sin cambios. El zoom y el cursor se probaron y quedaron apagados.
**Cuándo aplica:** clase, explicativo y YouTube con herramientas.

---

## 8. Sonido

Cómo se nivelan efectos y cama de música está en `docs/guia/composicion.md`. Lo aprendido encima:

**8.1. Videos explicativos y clases: voz sola, sin música.**
Los videos donde alguien explica algo a un cliente, un prospecto o un alumno van solo con la voz. La música no se
ofrece como opción en el plan.
**Por qué:** la música le resta seriedad a un video que explica: "no tiene que haber ninguna música de fondo".
**Cuándo aplica:** clase, explicativo. La música queda para reels y anuncios.

**8.2. Reels y anuncios: la música va, baja y pareja.**
Si tu estilo la usa: comprimida, entre 13 y 16 LU por debajo de la voz, sin huecos y sin subidas. Si la canción es
más corta que el video, se encadena consigo misma con un fundido de unos 3 s, y se apaga en el último segundo y
medio.
**Por qué:** una música que sube en el último tercio (por los graves) termina peleando con la voz; una canción con
cortes internos deja huecos que se oyen en el corte.
**Cuándo aplica:** reel, anuncio.

**8.3. La voz se normaliza; el nivel lo confirma quien la oye.**
- **Videos para ver en el navegador o en mensajería (explicativo, clase):** -16 LUFS, pico por debajo de -1 dBTP,
  con compresor y limitador.
- **Reels:** se mide y se normaliza siempre, pero el nivel final lo ajusta el creador. Como referencia, en la
  práctica se terminó prefiriendo una mezcla más baja que la que normalizan las plataformas (alrededor de -22 LUFS
  integrados), porque a -14 todo se oía "muy alto".

**Por qué:** los crudos salen bajos (alrededor de -34 LUFS) y sin normalizar suenan apagados. Pero subir de más
también molesta. Anota en tus reglas el nivel que prefieres.
**Cuándo aplica:** todos.

**8.4. Mide después del limitador, no antes.**
El limitador se come casi 1 dB y el AAC vuelve a pasar el pico. Se mide lo que salió y se corrige; el limitador va
con margen (unos -2 a -3 dBFS) y el AAC a 256k.
**Por qué:** varias versiones salieron con el pico por encima de -1 dBTP aunque el WAV estaba bien.
**Cuándo aplica:** todos.

**8.5. El audio se codifica una sola vez.**
El audio sale del crudo con los mismos bordes del corte y se codifica una vez al final. Subir 20 dB de golpe a una
grabación muy baja levanta el ruido de la sala: si hace falta tanto, se avisa.
**Por qué:** cuatro recodificaciones y un remuestreo se oyeron ("no está respetando el audio original").
**Cuándo aplica:** todos.

**8.6. Los efectos se miden contra la voz, en la ventana donde suenan.**
Un efecto corto se mide en pico; uno sostenido, en sonoridad (RMS). Ninguno pasa unos 5 dB sobre la voz en su
ventana, y el volumen es por aparición, no por tipo de efecto.
**Por qué:** un golpe de bajo con el pico igualado quedaba 14 dB por encima de la voz y se comía la frase.
**Cuándo aplica:** todos los que llevan efectos.

**8.7. La voz sobre la música se mide en la banda de la palabra.**
Entre 300 y 4000 Hz la voz tiene que quedar 10 dB o más por encima de la música en cada medio segundo con habla.
**Por qué:** medida en banda ancha, la voz parecía tapada por el bajo de la canción, que en realidad no la tapa.
**Cuándo aplica:** reel, anuncio.

**8.8. Detalles que rompen el nivel sin avisar.**
- Pasar de mono a estéreo con la opción simple de ffmpeg baja 3 dB: el estéreo se arma duplicando el canal.
- El remux de solo audio con `-shortest` se come los últimos cuadros: el audio sale con el largo exacto.

**Por qué:** las dos cosas pasaron y salieron en una entrega.
**Cuándo aplica:** todos.

---

## 9. Versiones y entrega

El mecanismo de varias versiones está en `docs/guia/versiones.md`. Lo aprendido:

**9.1. La primera versión la revisa la persona antes de producir las demás.**
Si un video lleva varias versiones (por ejemplo, cuatro ganchos), se arma solo la primera, se mandan dos cuadros
fijos y una línea de qué cambió, y se espera el veredicto. Las demás se arman con su OK.
**Por qué:** armar y verificar todas antes de que el creador vea la estructura gasta tiempo y créditos si después
la rechaza ("déjame que la verifico yo, así podemos ir más rápido").
**Cuándo aplica:** todos los que llevan versiones.

**9.2. Las versiones no pueden tener la misma duración.**
Cada versión con su gancho y una velocidad apenas distinta (por ejemplo 1,00, 1,04, 0,975 y 0,96), para que la
plataforma no las tome como el mismo video. Las versiones para reels de prueba cambian además el color
(`scripts/versiones_prueba.py`, explicado en `docs/reels-de-prueba.md`): con solo otro gancho, el cuerpo es el mismo
video y en Instagram se ve igual al principal.
**Por qué:** las plataformas detectan duplicados y reparten menos alcance.
**Cuándo aplica:** reel, anuncio.

**9.3. Se avisa qué gancho repite al cuerpo y cuál se recomienda.**
Si un gancho dice lo mismo que la primera frase del cuerpo o que el cierre, se avisa; no se decide solo.
**Por qué:** la repetición típica no está dentro del cuerpo, está entre un gancho y el cuerpo, y aparece solo en la
versión que lleva ese gancho.
**Cuándo aplica:** reel, anuncio.

**9.4. Tope de duración.**
Reels de sistema y anuncios, menos de 1:20. Se controla en el guion y otra vez en el render, antes de subir.
**Por qué:** "un minuto 20 segundos es lo máximo"; tres anuncios se pasaron y hubo que recortarlos.
**Cuándo aplica:** reel, anuncio.

**9.5. Una versión reemplazada no se borra.**
Va a una subcarpeta con un nombre que diga qué tenía mal, y un `LEEME.md` dice qué hay en cada una.
**Por qué:** para comparar, para volver atrás y para no repetir el error.
**Cuándo aplica:** todos.

**9.6. Capítulos y descripción salen del corte final.**
Si el corte no existe todavía, no se entregan capítulos.
**Por qué:** la persona improvisa y agrega partes; el guion no sirve para los tiempos.
**Cuándo aplica:** YouTube.

**9.7. Cada corrección deja tres cosas.**
La receta actualizada, lo aprendido en la ficha de la pieza y la regla en `docs/reglas-de-edicion.md`, si es una
regla.
**Por qué:** lo que queda solo en el chat no existe la próxima vez.
**Cuándo aplica:** todos.

---

## 10. Verificación

**10.1. El que edita no se aprueba solo.**
Para trabajo sustantivo, un verificador independiente (otra sesión, de solo lectura) revisa el archivo terminado
sin mirar cómo se armó. Excepción: la primera versión de un video con versiones la revisa la persona (9.1).
**Por qué:** las auditorías independientes encontraron saltos de cuadro, escenas en blanco, cifras que no cuadraban
y nombres sin difuminar que el verificador del editor había aprobado.
**Cuándo aplica:** todos.

**10.2. El verificador se prueba con algo roto.**
Antes de aceptar un aprobado, se le pasa un corte roto a propósito y tiene que rechazarlo.
**Por qué:** varios controles aprobaban por construcción (no podían fallar) o se apagaban solos con música.
**Cuándo aplica:** todos.

**10.3. La hoja de cortes es obligatoria.**
Se revisa el archivo terminado cuadro por cuadro en cada borde de corte (no solo una hoja cada 2 s): ahí aparecen
una escena de otra ventana que asoma, un corte que cae en blanco, un texto que se sale de su caja.
**Por qué:** varios defectos de uno o dos cuadros solo aparecieron en la hoja de bordes exactos. Ojo: al extraer
cuadros con ffmpeg, `-ss` va después de `-i`; antes salta al cuadro clave y muestra un falso error. Y en una versión
con velocidad, el número de cuadro se divide por la velocidad.
**Cuándo aplica:** todos.

**10.4. Lo que se verifica es el efecto, en el archivo final.**
Transcripción de cero del MP4 contra lo grabado, cada subtítulo ubicado en esa transcripción, energía de los
últimos 40 ms antes de cada corte, cero temblor en los planos quietos, ningún cuadro de un solo color junto a un
corte, rango de color correcto.
**Por qué:** un render puede perder la capa gráfica o la de sonido y pasar los controles de la voz. Un control de
temblor que no conoce todos los movimientos (cursor, cámara que viaja) inventa temblores.
**Cuándo aplica:** todos.

**10.5. La geometría se verifica en todo el video.**
Una hoja de la composición cada 2 o 3 s: franjas donde tienen que estar, persona centrada, nada tapado.
**Por qué:** un formato pedido "partido de punta a punta" salió con tramos llenos que nadie revisó.
**Cuándo aplica:** reel, anuncio.

**10.6. Lo dudoso se oye suelto.**
Toda repetida, toda palabra rara del transcriptor y todo borde dudoso se vuelve a oír en una ventana suelta, sin
música, antes de decidir.
**Por qué:** un transcriptor sobre la mezcla con música cambia palabras que en la voz sola oye bien.
**Cuándo aplica:** todos.

---

## 11. Datos sensibles

**11.1. Se difumina todo lo delicado.**
Nombres de personas y negocios reales, teléfonos, emails, montos, precios, cualquier número del negocio,
direcciones, patentes, documentos, fotos de perfil y la conversación entera de un cliente. La lista de nombres a
difuminar sale de los datos, no a ojo, y se revisa con una hoja de contacto de cada plano del archivo final.
**Por qué:** un solo nombre real a la vista puede comprometer a un cliente.
**Cuándo aplica:** todos.

**11.2. Lo que no es sensible queda legible.**
Las horas que son parte del relato, los nombres de modelos o de herramientas y la interfaz de terceros que no
tiene datos tuyos no se difuminan.
**Por qué:** difuminar de más vuelve ilegible la pantalla y parece que se esconde algo.
**Cuándo aplica:** todos.

**11.3. Mejor que difuminar: no mostrar.**
Para demos se arman charlas con un número de prueba y datos inventados. Selectores con nombres reales, diálogos de
compartir con el email, claves, la dirección del servidor y datos de los clientes del cliente quedan fuera del
tramo. Las citas de llamadas van anonimizadas ("dueño de una fábrica").
**Por qué:** lo que no se graba no se puede escapar.
**Cuándo aplica:** todos.

**11.4. Un panel que se actualiza solo se captura con el reloj congelado.**
Si una pantalla actualiza números mientras se graba, se congela el reloj y se difumina lo que se pinte después.
Para texto que se mueve en una demo filmada, se sigue con OCR sobre el original en alta resolución.
**Por qué:** un número que aparece un segundo después de la captura no queda en la lista de lo difuminado.
**Cuándo aplica:** todos los que graban pantallas.

**11.5. Un sitio vivo cambia cada día.**
Si se graba una página pública que cambia (una grilla de "recientes"), se deja como se grabó y se revisa qué
apareció.
**Por qué:** al regrabar aparecieron precios y datos que no estaban en la primera toma.
**Cuándo aplica:** todos los que graban sitios de terceros.

---

## 12. Resumen por tipo de video

| | Reel | Anuncio | YouTube | Clase | Explicativo |
|---|---|---|---|---|---|
| Subtítulos | sí, en frases | sí, en frases | según tu estilo | no | no |
| Música | sí, baja | sí, baja | según tu estilo | no | no |
| Aire en los cortes | corto (0,05-0,12 s) | corto | 0,25-0,30 s | 0,25-0,30 s | 0,25-0,30 s |
| Repeticiones pegadas | se sacan | se sacan | se dejan | se dejan | se sacan si hay pausa |
| Tope de duración | 1:20 | 1:20 | no | no | no |
| Varias versiones | sí, la primera la revisas tú | sí | no | no | no |
| Cámara | fija, centrada | fija, centrada | fija, centrada | fija, centrada | fija, centrada |

Si tu estilo (`docs/reglas-de-edicion.md`) dice otra cosa para alguna de estas celdas, manda tu estilo.
