---
name: definir-estilo
description: Define cómo le gusta al dueño que queden sus videos, y lo deja escrito en docs/reglas-de-edicion.md para que cada edición lo replique. Usar cuando el dueño pase videos o imágenes de referencia ("quiero que quede como este", "me gusta esta edición", "mira estas capturas"), cuando pida que le pregunten qué estilo quiere, la primera vez que va a editar si reglas-de-edicion.md está vacío, o cuando diga que un video no se parece a lo que quería.
---

# definir-estilo

El dueño no tiene que saber de edición. Muestra lo que le gusta (videos o capturas), contesta unas
preguntas simples, y el sistema lo traduce a reglas concretas que el editor puede seguir. Se imita
**la edición** (ritmo, subtítulos, colores, gráficos, sonido), nunca el contenido de otro.

## Cuándo se usa
- El dueño deja referencias en `referencias/` o las adjunta en el chat.
- `docs/reglas-de-edicion.md` todavía tiene los ejemplos sin completar.
- El dueño pide "pregúntame qué estilo quiero" o dice que un video no quedó como quería.

## 1. Lo que ya se sabe
Antes de preguntar, lee:
- `docs/reglas-de-edicion.md` (lo que ya decidió);
- si esta carpeta está dentro de su sistema, el contexto de su área de marketing (`../contexto.md` o
  `../referencias/`; dónde está cada cosa lo dice `AGENTS.md`, "Antes de editar") y su marca: colores,
  tipografías, logo, tono, a quién le habla, en qué redes publica;
- los videos que ya editó (`output/`) y lo que corrigió.

Muéstrale lo que encontraste ("esto ya lo sé: tus colores son…, publicas en…, ¿sigue así?").

## 2. Las referencias (si las hay)
**Videos** (`referencias/`, o el archivo que adjunte): por cada uno, mide con

```bash
python scripts/analizar_referencia.py referencias/<video>
```

Sin costo: solo usa la computadora. Con `--palabras` además mide qué tan rápido habla y cuánto tarda
en empezar; si la transcripción es con AssemblyAI se paga, así que se dice el costo y se espera el
OK, o se usa `TRANSCRIPCION=local`.

Después **mira la hoja** (`work/referencias/<nombre>/hoja.jpg`) y los cuadros sueltos, y anota:
- **Ritmo:** cortes por minuto, plano promedio, qué tan pronto llega el primer corte, si deja pausas.
- **Subtítulos:** si lleva, cuántas palabras por vez, dónde van, tamaño, tipografía (de palo seco o
  con remate, gruesa o fina), colores, si resalta la palabra que se dice, si tiene caja o sombra.
- **Encuadre:** plano cerrado o abierto, si hace zoom en los cortes, si cambia de plano, si la cara
  queda centrada.
- **Gráficos:** carteles, flechas, emojis, pantallas de herramientas, imágenes de apoyo, textos grandes.
- **Transiciones:** corte seco, barridos, zoom, destellos.
- **Color:** cálido o frío, contraste, saturación.
- **Sonido:** música (tipo y volumen frente a la voz), efectos (cuáles y cada cuánto).
- **El gancho:** qué pasa en los primeros 3 segundos.

**Imágenes** (capturas de una edición que le gusta): míralas directo y anota lo mismo que se ve en
un cuadro: subtítulos, tipografía, colores, gráficos, encuadre.

Si hay varias referencias, busca **lo que se repite** entre ellas: eso es lo que le gusta. Lo que
aparece en una sola, se pregunta.

**Cómo llegan las referencias:** las guarda el dueño (un video propio, una grabación de pantalla, una
captura). El sistema no descarga videos de redes de otros. Las referencias quedan en `referencias/`,
que no se sube a GitHub, y nunca se usan dentro de un video: solo se estudian.

## 3. La entrevista
Con o sin referencias, se hacen solo las preguntas que falten, **de a una o de a dos**, con
opciones simples y su ejemplo. Nunca la lista entera de golpe.

1. **Dónde se publica y para qué:** reels, anuncios, YouTube, clases. ¿El mismo estilo para todo o
   distinto según el tipo?
2. **El ritmo:** "¿rápido y sin pausas, como los reels que van al grano, o con un poco de aire, más
   tranquilo?"
3. **Subtítulos:** "¿con subtítulos? ¿Una o dos palabras grandes por vez, o la frase entera abajo?"
   ¿Resaltar la palabra que se está diciendo?
4. **Lo que se ve además de ti:** "¿carteles con las ideas clave? ¿la pantalla de las herramientas
   que nombras? ¿imágenes de apoyo? ¿nada, solo tú?"
5. **Música y efectos:** "¿música de fondo? ¿sonidos en los cortes y carteles, o nada?"
6. **Tu marca:** colores, tipografías, logo (si no se encontraron en el paso 1).
7. **Lo que no quieres nunca:** algo que te moleste en los videos de otros (emojis, transiciones,
   zooms, música fuerte).
8. **Un video tuyo que te haya gustado cómo quedó,** si lo hay: se mide igual que una referencia.

Si el dueño duda, se le ofrece mostrarle: se edita un tramo corto de un crudo suyo en dos versiones
(por ejemplo, con y sin pausas) y elige.

## 4. Escribirlo
Se pasa todo a `docs/reglas-de-edicion.md`, en sus secciones (Corte, Imagen, Sonido, Lo que nunca),
**con números cuando se pueda** ("plano promedio de 2 a 3 s; primer corte antes del segundo 2;
subtítulos de 1 a 3 palabras, centrados en el tercio de abajo, blanco con borde negro, la palabra
que se dice en amarillo"), y en "Referencias" de dónde salió cada regla. Se le muestra al dueño en
palabras simples y se guarda con su OK.

Si una regla choca con `docs/aprendizajes.md`, gana la del dueño, pero se le avisa en una línea qué
se aprendió y por qué (por ejemplo, si quiere el texto donde lo tapa la interfaz de la red).

## 5. Probar
El próximo video se edita con las reglas nuevas. Al entregarlo, se le pregunta qué cambiaría, y cada
corrección se suma como regla. Si la referencia era de otro formato (horizontal y ahora graba
vertical), se adapta y se le dice qué cambió.

## Lo que nunca
- Copiar el contenido, la música, los logos o la voz de una referencia.
- Descargar videos de redes de otros.
- Guardar las reglas sin mostrárselas al dueño.
- Hacer la entrevista entera de golpe.
