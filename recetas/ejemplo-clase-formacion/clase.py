"""Lo propio de esta clase: textos de la apertura y la chapa, planos, escenas del tablero y
rótulos de sección. Todo se ancla a frases de words_corte.json (la frase se busca en orden): si
cambias el guion, cambia las frases. Ningún tiempo va escrito a mano en segundos.

Planos:
  C  a cámara, completa y fija (sin acercamiento ni seguimiento de la cara)
  L  explicación: la cámara a la izquierda y el tablero a la derecha
  P  el tablero a pantalla completa, sin la cara (de 20 a 40 s como mucho: la cara sostiene la clase)
La tarjeta de apertura (A, 3 s) va siempre antes de la primera palabra; la pinta armar.py.
"""

APERTURA = {"modulo": "Módulo 1 · Fundamentos", "clase": "Clase 1",
            "titulo": "Qué es un proceso y por dónde empezar"}
APERTURA_DUR = 3.0
CHAPA = ("Tu nombre", "Tu negocio")      # en el primer plano a cámara, 4 s
CHAPA_DUR = 4.0

PLANOS = [
    ("C", "bienvenido"),
    ("L", "en esta clase"),
    ("P", "un proceso es"),
    ("L", "para documentarlo"),
    ("C", "nos vemos"),
]

# tipo "lista": título y renglones que aparecen en su palabra
# tipo "pasos": cajas unidas por flechas que se encienden en su palabra
ESCENAS = [
    {"id": "temario", "tipo": "lista", "desde": "en esta clase", "titulo": "En esta clase",
     "items": [("Qué es un proceso", "que es un proceso"), ("Cómo se documenta", "como se documenta"),
               ("Por dónde empezar", "por donde empezar")]},
    {"id": "proceso", "tipo": "pasos", "desde": "un proceso es", "titulo": "Un proceso: pasos que se repiten",
     "items": [("Llega un pedido", "llega"), ("Se prepara", "se prepara"), ("Se envía", "se envia")]},
    {"id": "documentar", "tipo": "lista", "desde": "para documentarlo", "titulo": "Para documentarlo",
     "items": [("Quién lo hace", "quien lo hace"), ("Con qué herramienta", "herramienta"),
               ("Cuánto tarda", "cuanto tarda")]},
    {"id": "empezar", "tipo": "lista", "desde": "y por donde empezar", "titulo": "Por dónde empezar",
     "items": [("El proceso que más se repite", "que mas se repite")]},
]

SECCIONES = [
    ("Qué es un proceso", "un proceso es"),
    ("Cómo se documenta", "para documentarlo"),
    ("Por dónde empezar", "y por donde empezar"),
]

ARCHIVO = "clase-01-que-es-un-proceso"
