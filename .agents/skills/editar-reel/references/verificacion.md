# Verificación: los controles y por qué cada umbral

Tres capas, cada una independiente de la anterior. Ninguna confía en el reporte
de la de abajo.

## Capa 1: el corte (`verify_cut.py`)

No lee `plan_corte.json` y no importa nada de `select_takes.py`. Re-transcribe
el video ya cortado (evidencia nueva) y usa **búsqueda por ventanas**, no la
programación dinámica del selector, para que un error de aquel no se
auto-confirme.

| control | umbral | por qué |
|---|---|---|
| cobertura por línea | similitud ≥ 0.85 | tolera que el ASR escriba distinto un nombre propio |
| orden | posiciones crecientes | una toma fuera de lugar cambia el sentido |
| texto sobrante | ≤ 10 % | un intento que sobrevivió se delata como palabras de más |
| trabas: 3-gramas cerca | ventana ≤ 12 palabras | la traba clásica |
| trabas: pares pegados | ventana ≤ 3 palabras | "simula un simula un" no genera ningún 3-grama |
| trabas: 6-gramas | **sin límite de distancia** | una toma entera repetida queda lejos de sí misma |
| audio: fragmento aislado | ≤ 0.60 s entre silencios ≥ 0.32 s | un arranque trabado que quedó colgado |
| audio: silencio interno | ≥ 0.65 s | el respiro entre dos intentos |

**Por qué 6-gramas sin límite**: con solo una ventana corta, *cuanto más larga
la frase repetida, más invisible se vuelve*: exactamente al revés de lo
deseable. Una toma entera de 21 palabras repetida pasaba los cinco controles.

**Los bordes del video cuentan como silencio.** El residuo típico queda pegado a
un borde de corte, justo donde el refinado aprieta; exigir silencio de los dos
lados dejaba ciego ese punto.

**Si el audio da un solo tramo continuo, el control se declara NO APLICABLE.**
Con una cama de música el umbral relativo al pico deja todo por encima, no hay
fragmentos ni silencios que medir, y devolvía `[]` reportando "0 trabas" con la
misma confianza que un análisis real. En cuanto se agregue BGM hay que verificar
sobre la voz aislada.

**Un respiro de 0.3-0.5 s entre dos intentos no se distingue por duración de una
pausa natural.** Ese caso lo agarra el control de texto, no el de audio. Los
controles se completan; ninguno solo alcanza.

## Capa 2: la composición (`build_composition.py`)

Cinco controles que **frenan el build**, no avisan:

1. **Alternancia**: la misma técnica no puede caer en dos bloques seguidos.
2. **Sin dos pantallas completas a la vez.**
3. **Cobertura**: cada palabra con subtítulo o con un visual que **tape la
   banda de subtítulos**. Los mockups NO cuentan: un panel pegado arriba no
   cubre una palabra que se dice abajo. Contar todos los bloques hacía el
   control tautológico (hay un bloque por línea → la unión cubre todo por
   construcción → no puede fallar nunca).
4. **Lienzo = geometría**: el `data-width`/`data-height` tiene que coincidir con
   la medida para la que se maquetó, o el contenido sale cortado.
5. **Subtítulos fuera de zona intocable**: la banda no puede pisar la cara ni
   las manos. Este control existe porque `no_tapar` estaba declarado y **nunca
   se leía**.
6. **Contraste**: se compone la placa semitransparente sobre **blanco puro**
   (peor caso: video claro detrás) y se exige 4.5:1, más que el 3:1 que AA pide
   para texto grande, porque la compresión de video se come los contrastes
   justos.

Además verifica que `words_final.json` traiga el **hash del video** que se va a
componer. Sin eso, un corte cambiado y una transcripción vieja corren todos los
subtítulos sin que nada lo note.

## Capa 3: el entregable (`verify_deliverable.py`)

Agarra el MP4 final como caja negra. Lo único que sabe es el guion y qué formato
debería tener.

| control | umbral | por qué |
|---|---|---|
| duración | ±1 s de lo esperado | un render truncado |
| resolución y fps | la del formato detectado; fps ≥ 24 | lienzo equivocado |
| pista de audio | tiene que existir | |
| audio no es silencio | pico > −50 dB | **un render mudo tiene pista igual**: hay que medir energía |
| frames negros | luma ≥ 12 | |
| video no congelado | ≥ 30 % de muestras con movimiento, racha estática ≤ 8 s | |
| guion audible | similitud ≥ 0.85 por línea | re-transcribe el render |
| **capa gráfica** | ≥ 70 % de muestras difiere del corte | sin esto aprueba el A-roll pelado |

**El control de capa gráfica es el que más falta hace.** Los otros siete los
cumple igual el corte sin editar: misma duración, misma resolución, mismo audio,
mismo guion. Comparando contra `reel_cortado.mp4`, un render que perdió los
subtítulos y las placas da 0 % y se rechaza.

**Sobre "congelado"**: una placa a pantalla completa es legítimamente estática.
Dos frames idénticos ahí no son un defecto. Medir a 32×32 promedia el
micro-movimiento de una cara hablando hasta hacerlo desaparecer y marca como
congelado un video que corre bien (verificado: los deltas del render coinciden
con los del corte). Se mide a 64×64 y se falla por *ausencia general* de
movimiento, no por un frame quieto.

## Probar los verificadores en negativo

Un verificador que nunca rechazó no está probado. Fabrica el caso roto y
confirma que sale con error:

```bash
ffmpeg -i final.mp4 -af volume=0 -c:v copy mudo.mp4          # audio mudo
ffmpeg -i final.mp4 -vf geq=0:128:128 -c:a copy negro.mp4    # video negro
cp reel_cortado.mp4 sin_graficos.mp4                          # sin capa gráfica
python scripts/verify_deliverable.py --video mudo.mp4        # tiene que dar exit 1
```

Resultados esperados, todos con exit ≠ 0:

- mudo → silencio + las 11 líneas no se escuchan
- negro → 24 frames negros + congelado
- congelado con audio bueno → 0 % de movimiento, racha de 43 s
- sin gráficos → 0 % difiere del corte

## Regla final

El veredicto se calcula **una sola vez** y el JSON y la consola se imprimen del
mismo objeto. Si la consola puede decir algo distinto del archivo, el verificador
aprueba de más y no sirve para nada.
