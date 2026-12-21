"""El pizarrón del reel de ejemplo: cómo se ordena la atención de un negocio ficticio ("Tu negocio").

Partido de principio a fin: el pizarrón ocupa 0-944, la franja negra del medio lleva los
subtítulos y la persona que habla va abajo. Las cajas y las flechas van a mano con marcador, la
letra a mano, post-its amarillos para lo que dice el cliente, rojo para tachar y marcar, verde
para lo que sale bien.

La planta:

    [=================== SUPERVISOR · te avisa lo que necesita de ti ========= Tú ]
    [TUS CANALES]   ->   [01 RESPONDER]   ->   [02 SEGUIMIENTO]
    [=================== UNA SOLA MEMORIA ========================================]

Los ganchos muestran el pizarrón entero, cada uno con su anotación a mano; el cuerpo lo arma
pieza por pieza en la palabra que la nombra y el cierre vuelve a la imagen entera. Todo se ancla
a palabras de words_<parte>.json: ningún tiempo está escrito a mano en segundos. Si cambias el
guion, cambia las frases de A("...") para que coincidan con lo que se dice.

Uso: python armar_spec.py  ->  spec_cuerpo.json + spec_hook1.json + spec_hook2.json
"""
import json
import re
import unicodedata
from pathlib import Path

import linea as L

AQUI = Path(__file__).parent
FPS = 30
ALTO = 944                                   # el pizarrón va de 0 a 944

# ------------------------------------------------------------------------- la planta
W, H = 3400, 2300
COL = [700, 1700, 2700]
FILA = 880
CW, CH = 900, 860
SUP = (250, 150, 2900, 170)                  # x, y, w, h
MEM = (250, 1840, 2900, 170)
TINTA, ROJO, VERDE, AZUL, GRIS = "#1d1d1f", "#e5484d", "#1f9d55", "#2f6fdf", "#9a978f"

# id, número, nombre, color, verbo, columna
PIEZAS = [
    ("can", "", "TUS CANALES", TINTA, "teléfono y mensajes", 0),
    ("res", "01", "RESPONDER", "#0984e3", "al momento", 1),
    ("seg", "02", "SEGUIMIENTO", "#6c5ce7", "en el momento justo", 2),
]
POS = {p[0]: (COL[p[5]], FILA) for p in PIEZAS}


def CELDA(pid, hol=1.06):
    x, y = POS[pid]
    return (x, y, CW + 40, CH + 40, hol)


TODO = (1700, 1080, 3100, 2000, 1.03)
ARRIBA_DER = (2250, 380, 1800, 600, 1.04)     # el supervisor y "Tú"
MEMV = (1700, 1900, 3000, 500, 1.04)          # la memoria


def semilla(s, n):
    """Una semilla fija por nombre (hash() cambia en cada corrida de Python)."""
    return sum(ord(c) * (i + 1) for i, c in enumerate(s)) % n + 1


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


class Tablero:
    def __init__(self, parte):
        crudo = json.load(open(AQUI / f"words_{parte}.json", encoding="utf-8"))
        self.pal = [{"t": w["text"], "s": round(w["start"], 3), "e": round(w["end"], 3)} for w in crudo]
        self.tok = [norm(w["t"]) for w in self.pal]
        self.cursor = 0
        self.items, self.cam = [], []

    def A(self, frase):
        """Cuando empieza `frase`, buscando hacia adelante desde la última encontrada."""
        q = norm(frase).split()
        for i in range(self.cursor, len(self.tok) - len(q) + 1):
            if self.tok[i:i + len(q)] == q:
                self.cursor = i + 1
                return round(self.pal[i]["s"], 3)
        raise SystemExit(f"no encontré: {frase!r} desde la palabra {self.cursor}")

    def add(self, **k):
        k.setdefault("t", -1)
        k.setdefault("id", f"i{len(self.items)}")
        self.items.append(k)
        return k

    def marca(self, x, y, w, h, t, seed, color=ROJO, dur=0.5, out=None):
        return self.add(type="rough", shape="ellipse", p=[x, y, w, h], t=t, dur=dur, color=color,
                        width=6, seed=seed, rough=1.1, out=out)

    def tacha(self, x1, y1, x2, y2, t, seed, color=ROJO, width=8):
        return self.add(type="rough", shape="line", p=[x1, y1, x2, y2], t=t, dur=0.25, color=color,
                        width=width, seed=seed)

    def camara(self, t, plano, d=0.9):
        x, y, cw, ch, *hol = plano
        k = {"t": round(t, 3), "x": x, "y": y, "cw": cw, "ch": ch, "d": d}
        if hol:
            k["hol"] = hol[0]
        self.cam.append(k)

    def guardar(self, nombre, fin):
        for i in self.items:
            if i.get("out") is None:
                i.pop("out", None)
        json.dump({"W": W, "H": H, "alto": ALTO, "fin": round(fin, 3),
                   "camera": sorted(self.cam, key=lambda c: c["t"]), "items": self.items},
                  open(AQUI / nombre, "w", encoding="utf-8", newline=""), ensure_ascii=False, indent=1)
        print(f"{nombre}: {len(self.items)} elementos, {len(self.cam)} planos, {fin:.2f} s")


def planta(b):
    """El pizarrón entero, SIN tiempos (todo con t = -1). Devuelve los elementos por nombre."""
    P = {}
    add = b.add

    def raya(id_, d, color=GRIS, width=4, seed=3, dur=0.5, punta=False):
        P[id_] = add(type="rough", shape="path", p=d, color=color, width=width, seed=seed, dur=dur,
                     rough=0.9, id=id_, punta=punta)

    # --- las flechas entre las cajas
    raya("f_can_res", f"M {COL[0] + CW / 2 + 10} {FILA} L {COL[1] - CW / 2 - 14} {FILA}", TINTA, 6, 5, punta=True)
    raya("f_res_seg", f"M {COL[1] + CW / 2 + 10} {FILA} L {COL[2] - CW / 2 - 14} {FILA}", TINTA, 6, 6, punta=True)
    # --- la memoria: una raya de cada caja a la barra de abajo
    for k, c in enumerate(COL):
        raya(f"f_mem{k}", f"M {c + 380} {FILA + CH / 2 + 6} L {c + 380} {MEM[1] - 6}", GRIS, 4, 20 + k, 0.4)

    # --- la barra de arriba y la de abajo
    x, y, w, h = SUP
    P["sup"] = add(type="boceto", id="sup", num="", label="SUPERVISOR", color="#6c5ce7", x=x + w / 2, y=y + h / 2,
                   w=w, h=h, seed=41, barra=True)
    P["avisa"] = add(type="text", id="avisa", txt="te avisa lo que necesita de ti", x=2150, y=y + h / 2 + 28,
                     size=84, color="#6c5ce7")
    P["tu"] = add(type="chipb", id="tu", x=x + w - 170, y=y + h / 2, w=220, label="Tú", seed=42, color=TINTA,
                  fill="#ffffff", size=80)
    x, y, w, h = MEM
    P["memoria"] = add(type="boceto", id="memoria", num="", label="UNA SOLA MEMORIA", color="#c9a400",
                       x=x + w / 2, y=y + h / 2, w=w, h=h, seed=43, barra=True, fill="#fff6cf")
    for id_, lab, cx, cw in (("m_ped", "pedidos", 1450, 330), ("m_cli", "clientes", 1950, 330),
                             ("m_charla", "cada charla", 2550, 460)):
        P[id_] = add(type="chipb", id=id_, x=cx, y=y + h / 2, w=cw, label=lab, seed=semilla(id_, 97),
                     color="#a88a00", fill="#fffdf2", size=64)

    # --- las tres cajas
    for id_, num, nom, color, verbo, _ in PIEZAS:
        cx, cy = POS[id_]
        P[id_] = add(type="boceto", id=id_, num=num, label=nom, sub=verbo, color=color, x=cx, y=cy, w=CW, h=CH,
                     seed=50 + len(id_))

    # --- TUS CANALES: el teléfono y la burbuja de mensajes
    cx, cy = POS["can"]
    P["can_tel"] = add(type="dibujo", id="can_tel", forma="telefono", x=cx - 180, y=cy + 40, s=2.0, color=TINTA,
                       width=6, seed=61)
    P["can_ring"] = add(type="dibujo", id="can_ring", forma="ring", x=cx - 180, y=cy + 40, s=2.0, color=ROJO,
                        width=5, seed=62)
    P["can_msj"] = add(type="dibujo", id="can_msj", forma="burbuja", x=cx + 190, y=cy + 40, s=2.0, color=TINTA,
                       width=6, seed=63)
    P["can_preg"] = add(type="text", id="can_preg", txt="?", x=cx + 190, y=cy + 60, size=120, color=TINTA)

    # --- 01 RESPONDER
    ax, ay = POS["res"]
    P["p_stock"] = add(type="postit", id="p_stock", x=ax - 160, y=ay - 60, w=330, h=190, rot=-4,
                       lineas=["¿tienen", "stock?"], size=56)
    P["f_resp"] = add(type="rough", shape="path", p=f"M {ax + 20} {ay - 60} L {ax + 150} {ay - 60}",
                      color=TINTA, width=5, seed=77, dur=0.3, punta=True, id="f_resp")
    P["resp"] = add(type="dibujo", id="resp", forma="burbuja", x=ax + 270, y=ay - 60, s=1.3, color=VERDE,
                    width=5, seed=78)
    P["ok_resp"] = add(type="dibujo", id="ok_resp", forma="tilde", x=ax + 270, y=ay - 70, s=0.7, color=VERDE,
                       width=8, seed=79)
    P["segundos"] = add(type="text", id="segundos", txt="en segundos", x=ax, y=ay + 230, size=72, color=VERDE)

    # --- 02 SEGUIMIENTO
    sx, sy = POS["seg"]
    P["p_pienso"] = add(type="postit", id="p_pienso", x=sx - 200, y=sy - 40, w=320, h=190, rot=-5,
                        lineas=["“lo pienso”"], size=60)
    P["enfria"] = add(type="text", id="enfria", txt="se enfría", x=sx + 200, y=sy - 60, size=64, color=AZUL)
    P["copo"] = add(type="dibujo", id="copo", forma="copo", x=sx + 200, y=sy + 40, s=0.7, color=AZUL, width=4, seed=83)
    P["tacha_enfria"] = b.tacha(sx + 60, sy - 80, sx + 340, sy - 80, -1, 82)
    P["cliente"] = add(type="chipb", id="cliente", x=sx, y=sy + 250, w=300, label="✓ cliente", seed=86,
                       color=VERDE, fill="#e9f8ef", size=60)
    return P


# ================================================================== EL CUERPO

def cuerpo(dur):
    b = Tablero("cuerpo")
    A, add, camara = b.A, b.add, b.camara

    # las ranuras de lo que todavía no se nombró: el pizarrón no queda en blanco al salir del gancho
    ranuras = {}
    for id_, *_r in PIEZAS[1:]:
        ranuras[id_] = add(type="caja", id=f"ranura_{id_}", x=POS[id_][0], y=POS[id_][1], w=CW, h=CH,
                           fill="#f6f6f4", borde="#e4e2dc", width=4, t=-1)
    for id_, (x, y, w, h) in (("memoria", MEM), ("sup", SUP)):
        ranuras[id_] = add(type="caja", id=f"ranura_{id_}", x=x + w / 2, y=y + h / 2, w=w, h=h, rx=30,
                           fill="#f6f6f4", borde="#e4e2dc", width=4, t=-1)
    P = planta(b)
    for it in P.values():                        # todo lo que no se nombra queda escondido
        it["t"] = 999

    def entra(id_, t, subT=None):
        P[id_]["t"] = round(t, 3)
        P[id_]["subT"] = round(subT, 3) if subT is not None else 999
        if id_ in ranuras:
            ranuras[id_]["out"] = round(t - 0.3, 3)

    def ya(*ids, t):
        for i in ids:
            P[i]["t"] = round(t, 3)

    # "Todo empieza en tus canales, el teléfono y los mensajes."
    camara(0.0, CELDA("can"), d=0.01)
    entra("can", -1, subT=A("el telefono"))          # la caja ya está en el primer cuadro (el corte no parpadea)
    ya("can_tel", "can_ring", t=A("telefono"))
    ya("can_msj", "can_preg", t=A("mensajes"))
    # "El primer equipo responde cada consulta al momento."
    t = A("el primer equipo")
    camara(t - 0.2, ((COL[0] + COL[1]) / 2, FILA, 1960, CH + 60, 1.04), d=0.9)
    ya("f_can_res", t=t)
    entra("res", A("responde"), subT=A("al momento"))
    # "Por ejemplo, alguien pregunta si tienen stock y recibe la respuesta en segundos."
    t = A("por ejemplo")
    camara(t - 0.2, CELDA("res"), d=0.8)
    ya("p_stock", t=A("stock"))
    t = A("recibe")
    ya("f_resp", t=t)
    ya("resp", t=t + 0.25)
    ya("ok_resp", "segundos", t=A("en segundos"))
    # "El segundo equipo hace el seguimiento de los que no compraron."
    t = A("el segundo equipo")
    camara(t - 0.2, ((COL[1] + COL[2]) / 2, FILA, 1960, CH + 60, 1.04), d=0.9)
    ya("f_res_seg", t=t)
    entra("seg", A("seguimiento"), subT=A("no compraron"))
    # "El que dijo lo pienso no se enfría: vuelve como cliente."
    t = A("lo pienso")
    camara(t - 0.3, CELDA("seg"), d=0.8)
    ya("p_pienso", t=t)
    ya("enfria", "copo", t=A("enfria"))
    t = A("vuelve")
    ya("tacha_enfria", t=t)
    ya("cliente", t=A("cliente"))
    # "Arriba, un supervisor te avisa solo lo que necesita de ti."
    t = A("arriba")
    camara(t - 0.2, ARRIBA_DER, d=0.9)
    entra("sup", A("supervisor"))
    ya("avisa", t=A("te avisa"))
    ya("tu", t=A("de ti"))
    # "Y abajo, una sola memoria que comparten todos."
    t = A("abajo")
    camara(t - 0.2, MEMV, d=0.9)
    entra("memoria", A("una sola memoria"))
    t = A("comparten")
    ya("f_mem0", "f_mem1", "f_mem2", t=t)
    ya("m_ped", t=t + 0.2)
    ya("m_cli", t=t + 0.4)
    ya("m_charla", t=t + 0.6)
    # Cierre: el pizarrón entero, como el gancho
    t = A("si quieres")
    camara(t - 0.2, TODO, d=1.2)
    b.marca(POS["res"][0], FILA, 3150, 1020, A("comenta") + 0.2, 111, dur=0.7)
    b.guardar("spec_cuerpo.json", dur)


# ================================================================== LOS GANCHOS

def gancho(k, dur):
    """El pizarrón entero ya dibujado, con la anotación a mano de cada gancho."""
    b = Tablero(f"hook{k}")
    planta(b)                                   # todo con t = -1: ya está puesto
    A, add = b.A, b.add
    if k == 1:
        # "Así se ordena la atención de un negocio en un solo pizarrón."
        t = A("la atencion")
        b.camara(0, ((COL[0] + COL[1]) / 2, FILA, 1960, CH + 60, 1.04), d=0.01)
        b.camara(0.3, TODO, d=max(0.6, t - 0.5))
        b.marca(1700, FILA, 3150, 1020, t - 0.1, 111, dur=0.7)
        add(type="text", txt="atención", x=1700, y=FILA - 520 + 40, size=70, color=ROJO, t=round(t + 0.3, 3))
    else:
        # "Si respondes tarde, el cliente le compra a otro."
        cx, cy = POS["can"]
        b.camara(0, CELDA("can"), d=0.01)
        add(type="postit", x=cx + 250, y=cy + 270, w=330, h=180, rot=-5, lineas=["respondo", "mañana"], size=58,
            t=A("tarde"))
        t = A("le compra")
        b.tacha(cx + 100, cy + 200, cx + 400, cy + 340, t, 112)
        b.camara(t, TODO, d=1.4)
    b.guardar(f"spec_hook{k}.json", dur)


if __name__ == "__main__":
    cuerpo(L.CUADROS["cuerpo"] / FPS)
    for k in (1, 2):
        gancho(k, L.CUADROS[f"hook{k}"] / FPS)
