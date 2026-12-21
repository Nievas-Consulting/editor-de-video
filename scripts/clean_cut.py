"""Corte de limpieza: saca los silencios muertos sin tocar nada de lo que se dice.

A diferencia de `select_takes.py`, **no necesita guion**. Ese flujo compara cada
linea escrita a mano contra la transcripcion, y sirve para un reel de 20
segundos donde la misma frase esta grabada 10 veces. Para un screencast de 34
minutos el guion serian 5.500 palabras escritas a mano: no es que sea trabajoso,
es que no aplica: hablando mientras se muestra la pantalla no se repiten tomas,
se hacen pausas.

Lo que sobra ahi es **silencio**, y es lo unico que este script saca.

## La excepcion que importa

En un video de "mira como se construye esto", el silencio a veces ES el
contenido: se escribe un prompt y se mira trabajar al agente. Cortar ese
silencio corta la demostracion.

Por eso el tope no es unico: cuando las ultimas palabras antes del silencio
**anuncian** algo ("mira", "fíjate", "le doy enter"), ese silencio se conserva
mucho mas largo. El falso positivo cuesta un par de segundos de mas; el falso
negativo se come la demo.

## Lo que NUNCA hace

Cortar habla. Los limites salen del mapa de energia del audio, no del texto:
la transcripcion corre los tiempos justo donde hay trabas.

Uso:  python scripts/clean_cut.py [--tope 0.35] [--tope-anuncio 2.5]
Sale: work/plan_corte.json  (mismo formato que select_takes.py)
"""
from __future__ import annotations

import argparse
import unicodedata
from pathlib import Path

from common import WORK, die, ffprobe, find_source, fmt_ts, read_json, write_json
from speech_map import mapa_habla

PLAN = WORK / "plan_corte.json"
WORDS = WORK / "transcript" / "words.json"

# Silencio que queda entre frases cuando no hay nada que mostrar.
TOPE = 0.35
# Silencio que queda cuando lo anterior anuncio algo. No es "no cortar":
# es cortar mucho menos, porque una espera de 40 s tampoco sirve.
TOPE_ANUNCIO = 2.5
# Recortar menos que esto no vale un corte mas: multiplica segmentos y no se nota.
MIN_RECORTE = 0.20
# Cuantas palabras antes del silencio se miran buscando el anuncio.
# 12 y no 6: "vamos a darle enter y vamos a esperar el resultado" tiene el
# anuncio en la palabra 9 contando desde el final. Con ventana corta se escapa
# justo el caso mas claro que hay.
VENTANA_ANUNCIO = 12

# Marcadores de "presta atención a lo que viene". Salieron de LEER los silencios
# largos de material real, no de imaginar como habla la gente. Generosos a
# proposito: dejar 2 s de mas es barato, comerse la demo no.
ANUNCIOS = (
    # atencion explicita
    "mira", "miren", "miralo", "miremos", "mire",  # texto-hablado
    "fijate", "fijense", "fijemonos",  # texto-hablado
    "atencion", "atenti", "ojo",
    "observa", "observen", "observemos",
    "vean", "veamos", "van a ver", "vas a ver", "vamos a ver",
    "aca viene", "ahi viene", "ahora si", "aca va", "ahi va", "aca esta",  # texto-hablado
    "presta", "prestemos",  # texto-hablado
    # se dispara una accion
    "enter", "le doy", "le damos", "darle", "doy", "damos",
    "lo lanzo", "lo corro", "corremos", "ejecuto", "ejecutamos",
    "lo mando", "arranca", "arrancamos", "empieza a", "dale",  # texto-hablado
    # se avisa que hay que esperar
    "espera", "esperar", "esperen", "esperemos", "esperamos", "esperando",
    "tarda", "tardar", "demora", "demorar",
    "este tiempo", "unos segundos", "un rato", "un momento",
    # se anuncia lo que va a hacer la maquina
    "va a hacer es", "va a ir a", "va a empezar", "va a leer",
    "esta trabajando", "esta procesando", "esta pensando",
)

# Estas solo cuentan si son la ULTIMA palabra antes del silencio: colgadas al
# final anuncian, en el medio de la frase son relleno.
ANUNCIOS_AL_FINAL = ("ahora", "listo", "bien", "y", "entonces")


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return "".join(c if c.isalnum() or c.isspace() else " " for c in t)


def anuncia(palabras: list[dict], hasta_t: float) -> str | None:
    """Devuelve el marcador si las palabras justo antes de `hasta_t` anuncian algo.

    Se busca sobre el TEXTO porque un anuncio es una intencion, no una
    propiedad del audio. Los tiempos, en cambio, nunca salen de aquí.
    """
    previas = [w for w in palabras if w["end"] <= hasta_t + 0.15]
    if not previas:
        return None
    trozo = " " + " ".join(normalizar(w["text"])
                           for w in previas[-VENTANA_ANUNCIO:]) + " "
    for marca in ANUNCIOS:
        if f" {marca} " in trozo:
            return marca
    ultima = normalizar(previas[-1]["text"]).strip()
    if ultima in ANUNCIOS_AL_FINAL:
        return f"{ultima} (colgado al final)"
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tope", type=float, default=TOPE)
    ap.add_argument("--tope-anuncio", type=float, default=TOPE_ANUNCIO)
    ap.add_argument("--fuente", default=None,
                    help="video del que salen la duración y los tiempos (por defecto, el crudo)")
    args = ap.parse_args()

    if args.tope_anuncio < args.tope:
        die("--tope-anuncio tiene que ser mayor que --tope: si no, el anuncio "
            "recorta MÁS que un silencio cualquiera.")

    fuente = Path(args.fuente) if args.fuente else find_source()
    dur = round(float(ffprobe(fuente)["format"]["duration"]), 3)

    if not WORDS.exists():
        die(f"No existe {WORDS}. Corre antes: python scripts/transcribe.py")
    datos = read_json(WORDS)
    palabras = datos["words"] if isinstance(datos, dict) else datos

    tramos, umbral = mapa_habla()
    if not tramos:
        die("El mapa de habla salió vacío: revisa el audio.")

    print(f"Crudo    : {fuente.name} · {fmt_ts(dur)}")
    print(f"Habla    : {len(tramos)} tramos · umbral {umbral:.1f} dB")
    print(f"Topes    : {args.tope}s normal · {args.tope_anuncio}s después de un anuncio\n")

    # ── Qué intervalos se ELIMINAN ──
    fuera: list[tuple[float, float]] = []
    anunciados = 0

    # Silencio del arranque
    if tramos[0][0] - args.tope > MIN_RECORTE:
        fuera.append((0.0, tramos[0][0] - args.tope))

    for (a_ini, a_fin), (b_ini, _) in zip(tramos, tramos[1:]):
        hueco = b_ini - a_fin
        if hueco <= 0:
            continue
        marca = anuncia(palabras, a_fin)
        tope = args.tope_anuncio if marca else args.tope
        sobra = hueco - tope
        if sobra <= MIN_RECORTE:
            continue
        if marca:
            anunciados += 1
            print(f"  protegido {fmt_ts(a_fin)} (+{hueco:.1f}s): antes dice «{marca}», "
                  f"queda {tope}s en vez de {args.tope}s")
        desde = a_fin + tope / 2.0
        fuera.append((round(desde, 3), round(desde + sobra, 3)))

    # Cola final
    if dur - tramos[-1][1] - args.tope > MIN_RECORTE:
        fuera.append((round(tramos[-1][1] + args.tope, 3), dur))

    # ── Segmentos = lo que queda ──
    segmentos, cursor, nuevo = [], 0.0, 0.0
    for a, b in fuera:
        if a > cursor:
            d = round(a - cursor, 3)
            segmentos.append({"n": len(segmentos) + 1, "ini": round(cursor, 3),
                              "fin": round(a, 3), "duracion": d,
                              "nuevo_ini": round(nuevo, 3), "lineas": []})
            nuevo += d
        cursor = max(cursor, b)
    if cursor < dur:
        d = round(dur - cursor, 3)
        segmentos.append({"n": len(segmentos) + 1, "ini": round(cursor, 3),
                          "fin": dur, "duracion": d,
                          "nuevo_ini": round(nuevo, 3), "lineas": []})

    if not segmentos:
        die("El plan quedó vacío: ningún segmento sobrevivió. Revisa los topes.")

    # ── Control: no se puede haber cortado habla ──
    # Es EL control de este modo. Si un intervalo eliminado pisa un tramo de
    # habla, se perdió algo dicho y el plan no sirve.
    pisados = []
    for a, b in fuera:
        for ha, hb in tramos:
            solape = min(b, hb) - max(a, ha)
            if solape > 0.02:
                pisados.append((round(max(a, ha), 2), round(solape, 2)))
    if pisados:
        det = ", ".join(f"{t}s (+{s}s)" for t, s in pisados[:8])
        die(f"{len(pisados)} recorte(s) pisan habla: {det}. No se corta habla nunca.")

    final = round(sum(s["duracion"] for s in segmentos), 3)
    plan = {
        "resumen": {
            "modo": "limpieza",
            "lineas": 0,
            "segmentos": len(segmentos),
            "duracion_original_s": dur,
            "duracion_final_s": final,
            "recortado_s": round(dur - final, 3),
            "silencios_protegidos": anunciados,
            "tope_s": args.tope,
            "tope_anuncio_s": args.tope_anuncio,
            "umbral_habla_db": round(umbral, 2),
        },
        "avisos": [],
        "tomas": [],
        "segmentos": segmentos,
    }
    write_json(PLAN, plan)

    print(f"\n{'=' * 70}")
    print(f"{len(segmentos)} segmentos · {fmt_ts(final)} finales de {fmt_ts(dur)} "
          f"(−{fmt_ts(dur - final)}, {100 * (dur - final) / dur:.1f}%)")
    print(f"{anunciados} silencio(s) conservados largos porque se anunció algo")
    print(f"\n-> {PLAN}")


if __name__ == "__main__":
    main()
