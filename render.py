"""Renderiza el vídeo vertical 9:16 v1.1.0 (45,0 s, 1080x1920, 30 fps) con Matplotlib."""
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import wave

import matplotlib
matplotlib.use("Agg")
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Arc, Circle, FancyBboxPatch, Polygon, Rectangle
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pygments import lex
from pygments.lexers import PythonLexer
from pygments.token import Token

from simulacion import (
    ParametrosHabitacion,
    ResultadoNoche,
    equivalencia_cigarrillos,
    medir_resumen,
    simular_noche,
)

BASE = Path(__file__).resolve().parent
RUTA_LOGO = BASE / "assets/logo-v2.png"
RUTA_VIDEO = BASE / "entrega/espiral-mosquitos-humo-9x16-v110.mp4"
RUTA_CODIGO = BASE / "simulacion.py"

ANCHO, ALTO, FPS = 1080, 1920, 30
DURACION_VIDEO_S = 45.0
DURACION_SIM_VIDEO_S = 36.0
TOTAL_FOTOGRAMAS = int(DURACION_VIDEO_S * FPS)
FOTOGRAMAS_SIM = int(DURACION_SIM_VIDEO_S * FPS)

FONDO = "#0B0F1A"
PANEL = "#121828"
BORDE = "#2B3652"
VINO = "#80001E"
ORO = "#CCA757"
BLANCO = "#F4F0E7"
GRIS = "#B9C2D3"
ROJO = "#D93848"
VERDE = "#18A267"
NOCHE = "#0D162B"
SUELO = "#080D1A"
MADERA = "#7A4B2A"
MADERA_OSC = "#54321B"
MANTA = "#28589C"
BRASA = "#FF6A1A"
FUENTE_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def formatear_entero(valor: float) -> str:
    """Formatea un número redondeado con espacio como separador de miles.

    Parámetros:
        valor: Magnitud numérica positiva o nula.

    Devuelve:
        Cadena entera con estilo métrico español (ejemplo: '13 187').
    """
    return f"{int(round(valor)):,}".replace(",", " ")


def formatear_decimal(valor: float, decimales: int = 2) -> str:
    """Formatea un número flotante usando coma decimal española.

    Parámetros:
        valor: Valor real a formatear.
        decimales: Cantidad de dígitos tras la coma decimal.

    Devuelve:
        Cadena formateada con coma decimal (ejemplo: '6,60').
    """
    return f"{valor:.{decimales}f}".replace(".", ",")


def formatear_reloj(horas_sim: float) -> str:
    """Convierte horas transcurridas desde las 22:00 a formato reloj 24 h.

    Parámetros:
        horas_sim: Tiempo transcurrido desde las 22:00 en horas [0, 8].

    Devuelve:
        Hora formateada 'HH:MM' (de '22:00' a '06:00').
    """
    minutos_tot = int(round((22.0 + horas_sim) * 60.0)) % (24 * 60)
    hh, mm = divmod(minutos_tot, 60)
    return f"{hh:02d}:{mm:02d}"


def tiempo_simulado_h(t_video: float) -> float:
    """Mapea el tiempo de vídeo [0, 36] s al tiempo físico de noche [0, 8] h.

    Parámetros:
        t_video: Instante actual del vídeo en segundos.

    Devuelve:
        Tiempo físico transcurrido desde las 22:00 en horas [0,0, 8,0].

    Notas:
        Usa tramos suaves alineados con el esqueleto maestro: inicio lento en
        gancho/referencia (0-10 s), avance hasta ~00:30 en cambio (10-20 s),
        núcleo técnico (20-24 s) y contraste hasta las 06:00 (24-35 s) con
        pausa de 1 s en las cifras finales antes del veredicto (36-42 s).
    """
    t = float(np.clip(t_video, 0.0, DURACION_SIM_VIDEO_S))
    nudos_video = (0.0, 3.0, 10.0, 20.0, 24.0, 35.0, 36.0)
    nudos_horas = (0.0, 0.15, 0.30, 2.50, 3.60, 8.00, 8.00)
    return float(np.interp(t, nudos_video, nudos_horas))


@lru_cache(maxsize=1)
def cargar_logo() -> np.ndarray:
    """Carga y normaliza assets/logo-v2.png en formato RGBA para Matplotlib.

    Devuelve:
        Arreglo uint8 (H, W, 4) con esquinas suavemente redondeadas.
    """
    img = Image.open(RUTA_LOGO).convert("RGBA").resize((240, 240), Image.Resampling.LANCZOS)
    mascara = Image.new("L", img.size, 0)
    dib = ImageDraw.Draw(mascara)
    dib.rounded_rectangle((0, 0, 239, 239), radius=38, fill=255)
    img.putalpha(mascara)
    return np.asarray(img)


def _color_token(tipo) -> str:
    """Asigna un color legible de tema oscuro a cada token de Pygments.

    Parámetros:
        tipo: Tipo de token devuelto por PythonLexer.

    Devuelve:
        Código hexadecimal RGB compatible con Pillow.
    """
    if tipo in Token.Comment or tipo in Token.Literal.String.Doc:
        return "#CCA757"
    if tipo in Token.Keyword:
        return "#F472B6"
    if tipo in Token.Literal.String:
        return "#6EE7B7"
    if tipo in Token.Literal.Number:
        return "#67E8F9"
    if tipo in Token.Name.Function or tipo in Token.Name.Class:
        return "#7DD3FC"
    if tipo in Token.Operator:
        return "#FDBA74"
    return "#EDF2F7"


def FONDO_MONO_PATH() -> str:
    """Devuelve la ruta verificada de la fuente monoespaciada del sistema.

    Devuelve:
        Ruta absoluta al archivo DejaVuSansMono.ttf.
    """
    return FUENTE_MONO


@lru_cache(maxsize=1)
def extraer_fragmento_codigo() -> list[tuple[int, str]]:
    """Extrae 4 líneas reales consecutivas del balance de masa en simulacion.py.

    Devuelve:
        Lista de tuplas (numero_linea, codigo_sin_sangria_extra).
    """
    lineas = RUTA_CODIGO.read_text(encoding="utf-8").splitlines()
    inicio = next(
        (idx for idx, lin in enumerate(lineas) if "conc = estado[0]" in lin),
        None,
    )
    if inicio is None:
        raise RuntimeError("No se encontró el bloque del modelo en simulacion.py")
    bloque = lineas[inicio : inicio + 4]
    sangria = min(len(l) - len(l.lstrip(" ")) for l in bloque if l.strip())
    return [(inicio + k + 1, l[sangria:]) for k, l in enumerate(bloque)]


@lru_cache(maxsize=1)
def construir_tarjeta_codigo() -> np.ndarray:
    """Pre-renderiza el fragmento fijo de código real con letra grande para 20-24 s.

    Devuelve:
        Arreglo RGB uint8 de forma (216, 940, 3) listo para dibujar en el núcleo.
    """
    fragmento = extraer_fragmento_codigo()
    fuente = ImageFont.truetype(FONDO_MONO_PATH(), 26)
    fuente_num = ImageFont.truetype(FONDO_MONO_PATH(), 21)
    ancho_img, alto_img = 940, 216
    img = Image.new("RGB", (ancho_img, alto_img), "#0E1424")
    dib = ImageDraw.Draw(img)
    lexer = PythonLexer()
    alto_linea = 48
    for idx, (num_linea, linea) in enumerate(fragmento):
        py = 14 + idx * alto_linea
        dib.text((12, py + 4), f"{num_linea:3d}", fill="#64748B", font=fuente_num)
        px = 76
        for tipo, texto in lex(linea, lexer):
            limpio = texto.rstrip("\n")
            if not limpio:
                continue
            dib.text((px, py), limpio, fill=_color_token(tipo), font=fuente)
            px += int(dib.textlength(limpio, font=fuente))
    return np.asarray(img)


def crear_figura_base() -> tuple[Figure, FigureCanvasAgg, object]:
    """Inicializa la figura 1080x1920 en Matplotlib con coordenadas en píxeles.

    Devuelve:
        Tupla (figura, lienzo_agg, ejes) configurada sin márgenes ni ejes.
    """
    matplotlib.rcParams["font.family"] = "DejaVu Sans"
    fig = Figure(figsize=(ANCHO / 100.0, ALTO / 100.0), dpi=100, facecolor=FONDO)
    canvas = FigureCanvasAgg(fig)
    ax = fig.add_axes([0.0, 0.0, 1.0, 1.0], facecolor=FONDO)
    ax.set_xlim(0, ANCHO)
    ax.set_ylim(ALTO, 0)
    ax.axis("off")
    return fig, canvas, ax


def dibujar_marco_marca(ax, texto_contexto: str, con_reloj: bool = False) -> None:
    """Dibuja la cabecera fija con logo v2 y la pastilla 'Simulado con Python' debajo.

    Parámetros:
        ax: Ejes de Matplotlib de la figura 1080x1920.
        texto_contexto: Texto de la pastilla derecha (reloj o resumen del veredicto).
        con_reloj: Si es True dibuja icono de luna creciente junto al texto derecho.
    """
    ax.add_patch(Rectangle((0, 0), ANCHO, 8, facecolor=VINO, edgecolor="none"))
    ax.add_patch(
        FancyBboxPatch(
            (28, 16),
            1024,
            108,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor="#13192A",
            edgecolor=ORO,
            linewidth=2.0,
        )
    )
    logo = cargar_logo()
    ax.imshow(logo, extent=(40, 128, 114, 26), origin="upper", zorder=5)
    ax.text(146, 38, "REOX LAB", color=ORO, fontsize=17, fontweight="bold", va="center")
    ax.text(
        146,
        70,
        "¿Duermes con una espiral antimosquitos encendida?",
        color=BLANCO,
        fontsize=20,
        fontweight="bold",
        va="center",
    )
    ax.text(
        146,
        103,
        "Ventana cerrada vs ventana abierta",
        color=GRIS,
        fontsize=15.5,
        va="center",
    )

    # Pastilla obligatoria 'Simulado con Python' bajo la cabecera (y = 136..184).
    ax.add_patch(
        FancyBboxPatch(
            (28, 136),
            328,
            48,
            boxstyle="round,pad=0,rounding_size=24",
            facecolor="#161E32",
            edgecolor=ORO,
            linewidth=1.8,
        )
    )
    ax.text(
        192,
        160,
        "Simulado con Python",
        color=BLANCO,
        fontsize=15.5,
        fontweight="bold",
        ha="center",
        va="center",
    )

    # Pastilla derecha de contexto en la misma banda bajo la cabecera.
    ax.add_patch(
        FancyBboxPatch(
            (372, 136),
            680,
            48,
            boxstyle="round,pad=0,rounding_size=24",
            facecolor=PANEL,
            edgecolor=BORDE,
            linewidth=1.6,
        )
    )
    if con_reloj:
        ax.add_patch(Circle((406, 160), radius=12, facecolor="#FDE68A"))
        ax.add_patch(Circle((412, 156), radius=10, facecolor=PANEL))
        ax.text(
            434,
            160,
            texto_contexto,
            color=BLANCO,
            fontsize=16,
            fontweight="bold",
            va="center",
        )
    else:
        ax.text(
            712,
            160,
            texto_contexto,
            color=GRIS,
            fontsize=15.5,
            fontweight="bold",
            ha="center",
            va="center",
        )


def precomputar_particulas(
    res: ResultadoNoche,
    n_fotogramas: int = FOTOGRAMAS_SIM,
    max_particulas: int = 650,
    pluma_inicial: int = 24,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Genera trayectorias deterministas de partículas de humo para ambos paneles.

    Parámetros:
        res: Resultados de la simulación nocturna de 8 horas.
        n_fotogramas: Fotogramas del tramo de simulación (36 s * 30 fps = 1080).
        max_particulas: Tope de partículas visibles al máximo de concentración.
        pluma_inicial: Cantidad mínima de partículas visibles desde el fotograma 0.

    Devuelve:
        Tupla (pos_cerrada, n_cerrada, pos_abierta, n_abierta) con arreglos
        de coordenadas (n_fotogramas, max_particulas, 2) en píxeles de panel
        [0..1024] x [0..584] y conteos activos proporcionales a C(t).

    Notas:
        Las primeras partículas ya nacen en penacho ascendente sobre la espiral
        en k = 0 para que el primer fotograma muestre movimiento real inmediato.
    """
    rng = np.random.default_rng(20261207)
    t_vid_sim = np.linspace(0.0, DURACION_SIM_VIDEO_S, n_fotogramas, endpoint=False)
    t_horas = np.array([tiempo_simulado_h(tv) for tv in t_vid_sim], dtype=np.float64)
    c_cer_t = np.interp(t_horas, res.t_h, res.c_cerrada)
    c_abi_t = np.interp(t_horas, res.t_h, res.c_abierta)
    c_max = float(np.max(res.c_cerrada))

    n_cer = np.maximum(pluma_inicial, np.round(max_particulas * (c_cer_t / c_max)).astype(int))
    n_abi = np.maximum(pluma_inicial, np.round(max_particulas * (c_abi_t / c_max)).astype(int))

    pos_cer = np.zeros((n_fotogramas, max_particulas, 2), dtype=np.float32)
    pos_abi = np.zeros((n_fotogramas, max_particulas, 2), dtype=np.float32)

    xy_c = np.column_stack(
        [
            rng.normal(808.0, 14.0, max_particulas),
            rng.uniform(470.0, 502.0, max_particulas),
        ]
    )
    # Escalonamos las primeras partículas como penacho ascendente desde t = 0.
    xy_c[:pluma_inicial, 0] = rng.normal(808.0, 14.0, pluma_inicial)
    xy_c[:pluma_inicial, 1] = np.linspace(432.0, 496.0, pluma_inicial)

    vel_c = np.column_stack(
        [
            rng.normal(-0.8, 1.8, max_particulas),
            rng.uniform(-4.4, -1.5, max_particulas),
        ]
    )
    fase_c = rng.uniform(0.0, 2.0 * np.pi, max_particulas)

    xy_a = xy_c.copy()
    vel_a = np.column_stack(
        [
            rng.normal(-2.6, 1.5, max_particulas),
            rng.uniform(-3.6, -1.2, max_particulas),
        ]
    )
    fase_a = rng.uniform(0.0, 2.0 * np.pi, max_particulas)

    for k in range(n_fotogramas):
        frac_c = float(c_cer_t[k] / c_max)
        en_suelo = xy_c[:, 1] > 418.0
        remolino_x = np.where(
            en_suelo,
            -2.4 * frac_c + 1.0 * np.sin(0.08 * k + fase_c),
            -2.2 * frac_c + 1.4 * np.sin(0.08 * k + fase_c),
        )
        remolino_y = np.where(xy_c[:, 0] > 560, -1.7, 0.95 * frac_c)
        xy_c[:, 0] += vel_c[:, 0] * 0.55 + remolino_x
        xy_c[:, 1] += vel_c[:, 1] * 0.42 + remolino_y + 0.6 * np.cos(0.07 * k + fase_c)

        fuera_izq = xy_c[:, 0] < 48.0
        fuera_der = xy_c[:, 0] > 975.0
        vel_c[fuera_izq | fuera_der, 0] *= -0.85
        xy_c[:, 0] = np.clip(xy_c[:, 0], 48.0, 975.0)

        fuera_arr = xy_c[:, 1] < 58.0
        fuera_aba = xy_c[:, 1] > 466.0
        vel_c[fuera_arr | fuera_aba, 1] *= -0.75
        xy_c[:, 1] = np.clip(xy_c[:, 1], 58.0, 466.0)

        reemplazo = (k + np.arange(max_particulas)) % 130 == 0
        xy_c[reemplazo, 0] = rng.normal(808.0, 12.0, np.sum(reemplazo))
        xy_c[reemplazo, 1] = rng.normal(492.0, 6.0, np.sum(reemplazo))
        vel_c[reemplazo, 0] = rng.normal(-1.2, 1.8, np.sum(reemplazo))
        vel_c[reemplazo, 1] = rng.uniform(-4.4, -1.3, np.sum(reemplazo))
        pos_cer[k] = xy_c

        xy_a[:, 0] += vel_a[:, 0] * 0.85 + 0.8 * np.sin(0.11 * k + fase_a)
        xy_a[:, 1] += vel_a[:, 1] * 0.25 + 0.4 * np.cos(0.09 * k + fase_a)
        salidas = (xy_a[:, 0] < 95.0) | (xy_a[:, 1] < 300.0) | (xy_a[:, 1] > 515.0)
        if np.any(salidas):
            n_sal = int(np.sum(salidas))
            xy_a[salidas, 0] = rng.normal(808.0, 14.0, n_sal)
            xy_a[salidas, 1] = rng.normal(492.0, 6.0, n_sal)
            vel_a[salidas, 0] = rng.normal(-2.9, 1.4, n_sal)
            vel_a[salidas, 1] = rng.uniform(-2.6, -0.8, n_sal)
        pos_abi[k] = xy_a

    return pos_cer, n_cer, pos_abi, n_abi


def calcular_campo_humo(
    c_norm: float, abierta: bool, rejilla_x: np.ndarray, rejilla_y: np.ndarray
) -> np.ndarray:
    """Calcula un campo RGBA suave de humo difuso dependiente de C(t).

    Parámetros:
        c_norm: Concentración normalizada C(t) / C_cerrada_max en [0, 1].
        abierta: True para ventana abierta, False para ventana cerrada.
        rejilla_x: Malla 2D de coordenadas horizontales locales [0..1024].
        rejilla_y: Malla 2D de coordenadas verticales locales [0..584].

    Devuelve:
        Arreglo RGBA float32 de forma (H, W, 4) para componer sobre el cuarto.
    """
    h, w = rejilla_x.shape
    campo = np.zeros((h, w, 4), dtype=np.float32)

    g1 = np.exp(-((rejilla_x - 805.0) ** 2 / (2 * 95.0**2) + (rejilla_y - 430.0) ** 2 / (2 * 95.0**2)))
    c_ef = max(0.015, c_norm)

    if abierta:
        g2 = 0.45 * np.exp(
            -((rejilla_x - 620.0) ** 2 / (2 * 180.0**2) + (rejilla_y - 445.0) ** 2 / (2 * 85.0**2))
        )
        densidad = np.clip((0.75 * g1 + g2) * min(1.0, c_ef * 2.1), 0.0, 1.0)
        alpha = 0.24 * densidad
    else:
        g_der = np.exp(
            -((rejilla_x - 750.0) ** 2 / (2 * 195.0**2) + (rejilla_y - 270.0) ** 2 / (2 * 180.0**2))
        )
        g_izq = np.exp(
            -((rejilla_x - 360.0) ** 2 / (2 * 290.0**2) + (rejilla_y - 230.0) ** 2 / (2 * 185.0**2))
        )
        g_bajo_cama = np.exp(
            -((rejilla_x - 530.0) ** 2 / (2 * 230.0**2) + (rejilla_y - 475.0) ** 2 / (2 * 52.0**2))
        )
        p_der = np.clip(c_ef * 1.6, 0.0, 1.0)
        p_izq = np.clip((c_ef - 0.18) / 0.82, 0.0, 1.0)
        densidad = np.clip(
            0.65 * g1 * min(1.0, c_ef * 2.5)
            + 0.78 * g_der * p_der
            + 0.82 * g_izq * p_izq
            + 0.72 * g_bajo_cama * p_izq,
            0.0,
            1.0,
        )
        alpha = 0.43 * densidad

    campo[..., 0] = 0.86
    campo[..., 1] = 0.89
    campo[..., 2] = 0.94
    campo[..., 3] = alpha
    return campo


def dibujar_espiral_y_brasa(
    ax, ox: float, oy: float, fraccion_quemada: float, resaltar: bool
) -> None:
    """Dibuja la espiral verde plana en el suelo con su brasa naranja móvil.

    Parámetros:
        ax: Ejes de Matplotlib de la figura global.
        ox: Coordenada X del centro de la espiral en píxeles de pantalla.
        oy: Coordenada Y del centro de la espiral en píxeles de pantalla.
        fraccion_quemada: Fracción consumida [0, 1] que mueve la brasa adentro.
        resaltar: Si es True muestra la etiqueta blanca 'ESPIRAL ENCENDIDA'.
    """
    theta = np.linspace(0.45 * np.pi, 5.2 * np.pi, 180)
    r = np.linspace(4.0, 29.0, 180)
    xs = ox + r * np.cos(theta)
    ys = oy + 0.42 * r * np.sin(theta)
    ax.plot([ox - 8, ox + 8], [oy + 6, oy + 6], color="#94A3B8", lw=3.0, zorder=8)

    idx_brasa = int(np.clip((1.0 - 0.65 * fraccion_quemada) * (len(theta) - 1), 15, len(theta) - 1))
    ax.plot(xs[: idx_brasa + 1], ys[: idx_brasa + 1], color="#39A958", lw=4.2, solid_capstyle="round", zorder=9)
    ax.plot(xs[idx_brasa:], ys[idx_brasa:], color="#475569", lw=2.0, linestyle=":", zorder=8)

    bx, by = float(xs[idx_brasa]), float(ys[idx_brasa])
    ax.add_patch(Circle((bx, by), radius=10.0, facecolor=BRASA, alpha=0.32, zorder=10))
    ax.add_patch(Circle((bx, by), radius=4.5, facecolor="#FFD166", edgecolor=BRASA, lw=1.6, zorder=11))

    if resaltar:
        ax.add_patch(
            FancyBboxPatch(
                (ox - 134, oy - 72),
                236,
                34,
                boxstyle="round,pad=0,rounding_size=10",
                facecolor="#F8FAFC",
                edgecolor=ORO,
                linewidth=1.5,
                zorder=20,
            )
        )
        ax.text(
            ox - 16,
            oy - 55,
            "ESPIRAL ENCENDIDA",
            color="#0F172A",
            fontsize=12.5,
            fontweight="bold",
            ha="center",
            va="center",
            zorder=21,
        )


def dibujar_panel_dormitorio(
    ax,
    y_top: float,
    abierta: bool,
    conc_ug_m3: float,
    dosis_ug: float,
    c_max_ref: float,
    fraccion_noche: float,
    particulas_xy: np.ndarray,
    n_activas: int,
    t_video: float,
    rejilla_x: np.ndarray,
    rejilla_y: np.ndarray,
    resaltar_ventana: bool = False,
) -> None:
    """Dibuja uno de los dos dormitorios nocturnos apilados y su humo físico.

    Parámetros:
        ax: Ejes globales de Matplotlib (1080x1920).
        y_top: Coordenada Y superior del panel en pantalla.
        abierta: True para ventana abierta (verde), False para cerrada (roja).
        conc_ug_m3: Concentración actual de PM2.5 en el cuarto (ug/m^3).
        dosis_ug: Dosis respirada acumulada hasta este instante (ug).
        c_max_ref: Concentración máxima de referencia para escalar nube.
        fraccion_noche: Fracción transcurrida de las 8 horas [0, 1].
        particulas_xy: Posiciones de partículas en coordenadas de panel.
        n_activas: Cantidad de partículas visibles proporcional a C(t).
        t_video: Tiempo actual del vídeo en segundos.
        rejilla_x: Malla local X para calcular el campo difuso de humo.
        rejilla_y: Malla local Y para calcular el campo difuso de humo.
        resaltar_ventana: Destaca el marco de la ventana en fase de referencia.
    """
    x0, w, h = 28.0, 1024.0, 584.0

    def px(u: float) -> float:
        """Convierte coordenada local X de panel a X global."""
        return x0 + u

    def py(v: float) -> float:
        """Convierte coordenada local Y de panel a Y global."""
        return y_top + v

    ax.add_patch(
        FancyBboxPatch(
            (x0, y_top),
            w,
            h,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor=NOCHE,
            edgecolor=VERDE if abierta else ROJO,
            linewidth=2.4,
            zorder=1,
        )
    )
    ax.add_patch(Rectangle((x0 + 4, py(478)), w - 8, 102, facecolor=SUELO, zorder=2))
    ax.add_patch(Rectangle((x0 + 4, py(470)), w - 8, 9, facecolor=MADERA_OSC, zorder=2))

    borde_ventana = (VERDE if abierta else ROJO) if resaltar_ventana else "#3B496B"
    grosor_ventana = 4.2 if resaltar_ventana else 3.0
    ax.add_patch(
        Rectangle(
            (px(34), py(118)),
            108,
            246,
            facecolor="#050914",
            edgecolor=borde_ventana,
            lw=grosor_ventana,
            zorder=3,
        )
    )
    for sx, sy in ((54, 152), (118, 175), (68, 248), (116, 305)):
        ax.add_patch(Circle((px(sx), py(sy)), radius=1.8, facecolor="#E2E8F0", alpha=0.8, zorder=3))

    ax.add_patch(Circle((px(84), py(184)), radius=17, facecolor="#FDE68A", zorder=3))
    ax.add_patch(Circle((px(92), py(179)), radius=15, facecolor="#050914", zorder=3))

    if abierta:
        hoja = Polygon(
            [(px(34), py(118)), (px(-8), py(144)), (px(-8), py(338)), (px(34), py(364))],
            facecolor="#1E293B",
            edgecolor="#64748B",
            lw=2.5,
            alpha=0.85,
            zorder=4,
        )
        ax.add_patch(hoja)
        pulso = 5.0 * np.sin(2.5 * t_video)
        for fy in (158, 212, 266, 320):
            ax_start = px(128 - pulso)
            ax_end = px(44 - pulso)
            ax.annotate(
                "",
                xy=(ax_end, py(fy)),
                xytext=(ax_start, py(fy)),
                arrowprops=dict(arrowstyle="->", color="#94A3B8", lw=2.6, mutation_scale=15),
                zorder=12,
            )
    else:
        ax.plot([px(34), px(142)], [py(241), py(241)], color="#3B496B", lw=2.5, zorder=4)
        ax.plot([px(88), px(88)], [py(118), py(364)], color="#3B496B", lw=2.5, zorder=4)
        ax.plot([px(48), px(72)], [py(268), py(328)], color="#94A3B8", lw=1.4, alpha=0.28, zorder=4)

    # Mesilla marrón y lamparita apagada.
    ax.add_patch(Rectangle((px(174), py(366)), 88, 104, facecolor=MADERA, edgecolor=MADERA_OSC, lw=2, zorder=3))
    ax.add_patch(Rectangle((px(184), py(376)), 68, 34, facecolor="#8B5833", edgecolor=MADERA_OSC, lw=1.2, zorder=3))
    ax.add_patch(Circle((px(218), py(393)), radius=3.5, facecolor=ORO, zorder=4))
    ax.add_patch(Rectangle((px(208), py(348)), 20, 18, facecolor="#475569", zorder=3))
    ax.add_patch(Rectangle((px(215), py(326)), 6, 22, facecolor="#64748B", zorder=3))
    pantalla = Polygon(
        [(px(192), py(328)), (px(244), py(328)), (px(234), py(292)), (px(202), py(292))],
        facecolor="#CBD5E1",
        edgecolor="#94A3B8",
        lw=1.5,
        zorder=4,
    )
    ax.add_patch(pantalla)

    # Puerta cerrada a la derecha.
    ax.add_patch(Rectangle((px(864), py(138)), 122, 332, facecolor=MADERA_OSC, edgecolor="#3E2311", lw=2.5, zorder=3))
    ax.add_patch(Rectangle((px(880), py(158)), 90, 126, facecolor=MADERA, edgecolor="#3E2311", lw=1.5, zorder=3))
    ax.add_patch(Rectangle((px(880), py(304)), 90, 146, facecolor=MADERA, edgecolor="#3E2311", lw=1.5, zorder=3))
    ax.add_patch(Circle((px(878), py(302)), radius=5.5, facecolor=ORO, zorder=4))

    # Cama horizontal centrada.
    ax.add_patch(Rectangle((px(292), py(280)), 22, 190, facecolor=MADERA, edgecolor=MADERA_OSC, lw=2, zorder=4))
    ax.add_patch(Rectangle((px(734), py(348)), 20, 122, facecolor=MADERA, edgecolor=MADERA_OSC, lw=2, zorder=4))
    ax.add_patch(Rectangle((px(292), py(394)), 462, 26, facecolor=MADERA, edgecolor=MADERA_OSC, lw=2, zorder=5))

    ax.add_patch(
        FancyBboxPatch(
            (px(316), py(346)),
            78,
            34,
            boxstyle="round,pad=0,rounding_size=12",
            facecolor="#F1F5F9",
            edgecolor="#CBD5E1",
            lw=1.5,
            zorder=4,
        )
    )
    ax.add_patch(Rectangle((px(314), py(372)), 420, 22, facecolor="#F8FAFC", zorder=4))
    ax.add_patch(
        FancyBboxPatch(
            (px(418), py(348)),
            318,
            46,
            boxstyle="round,pad=0,rounding_size=14",
            facecolor=MANTA,
            edgecolor="#1D447B",
            lw=1.5,
            zorder=5,
        )
    )

    ax.add_patch(Circle((px(356), py(334)), radius=21, facecolor="#E8B89A", zorder=5))
    ax.add_patch(
        Arc((px(352), py(332)), 40, 38, angle=0, theta1=140, theta2=330, color="#1C1917", lw=9, zorder=6)
    )
    ax.add_patch(Arc((px(362), py(333)), 10, 6, angle=0, theta1=10, theta2=170, color="#1E293B", lw=2, zorder=6))
    dy_z = 6.0 * np.sin(2.0 * t_video)
    ax.text(px(382), py(298 + dy_z), "z", color="#CBD5E1", fontsize=19, fontstyle="italic", fontweight="bold", zorder=6)

    c_norm = float(np.clip(conc_ug_m3 / c_max_ref, 0.0, 1.0))
    campo = calcular_campo_humo(c_norm, abierta, rejilla_x, rejilla_y)
    ax.imshow(campo, extent=(x0 + 6, x0 + w - 6, y_top + h - 6, y_top + 6), origin="upper", zorder=11)

    if n_activas > 0:
        pts = particulas_xy[:n_activas]
        ax.scatter(
            x0 + pts[:, 0],
            y_top + pts[:, 1],
            s=11,
            c="#F8FAFC",
            alpha=0.58 if not abierta else 0.48,
            edgecolors="none",
            zorder=12,
        )

    ax.add_patch(
        FancyBboxPatch(
            (px(261), py(214)),
            226,
            40,
            boxstyle="round,pad=0,rounding_size=14",
            facecolor="#090C14",
            edgecolor="#475569",
            lw=1.5,
            zorder=20,
        )
    )
    ax.text(
        px(374),
        py(234),
        f"Respirado: {formatear_entero(dosis_ug)} µg",
        color=BLANCO,
        fontsize=14,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=21,
    )

    dibujar_espiral_y_brasa(
        ax,
        px(808),
        py(502),
        fraccion_noche,
        resaltar=(10.0 <= t_video <= 15.0),
    )

    etiqueta = "VENTANA CERRADA" if not abierta else "VENTANA ABIERTA"
    tasa_txt = "λ = 0,05 h⁻¹" if not abierta else "λ = 1,00 h⁻¹"
    ax.add_patch(
        FancyBboxPatch(
            (px(22), py(18)),
            274,
            44,
            boxstyle="round,pad=0,rounding_size=18",
            facecolor=VERDE if abierta else ROJO,
            edgecolor="none",
            zorder=20,
        )
    )
    ax.text(px(159), py(40), etiqueta, color=BLANCO, fontsize=16, fontweight="bold", ha="center", va="center", zorder=21)

    ax.add_patch(
        FancyBboxPatch(
            (px(640), py(18)),
            362,
            44,
            boxstyle="round,pad=0,rounding_size=14",
            facecolor="#0B101D",
            edgecolor=BORDE,
            lw=1.5,
            alpha=0.94,
            zorder=20,
        )
    )
    ax.text(
        px(821),
        py(40),
        f"{formatear_entero(conc_ug_m3)} µg/m³  ({tasa_txt})",
        color=BLANCO,
        fontsize=15,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=21,
    )


def dibujar_banda_escena(
    ax,
    t_video: float,
    cig_min: float,
    cig_max: float,
    cociente_txt: str,
) -> None:
    """Dibuja la banda superior narrativa según la etapa del esqueleto maestro.

    Parámetros:
        ax: Ejes globales de Matplotlib.
        t_video: Instante actual del vídeo en [0, 36).
        cig_min: Cota inferior de cigarrillos equivalentes acumulados.
        cig_max: Cota superior de cigarrillos equivalentes acumulados.
        cociente_txt: Cadena formateada del cociente en vivo (ej. '6,21×').
    """
    if t_video < 3.0:
        borde = ORO
        color_txt = ORO
        mensaje = "Misma espiral, mismo cuarto · humo PM₂.₅ desde el inicio"
    elif t_video < 6.5:
        borde = ORO
        color_txt = BLANCO
        mensaje = "Dos dormitorios idénticos · Concentración inicial: 0 µg/m³"
    elif t_video < 10.0:
        borde = ORO
        color_txt = BLANCO
        mensaje = "Solo cambia la ventana (cerrada vs abierta) · Noche: 8,0 h"
    elif t_video < 20.0:
        borde = BORDE
        color_txt = ORO
        mensaje = f"La noche avanza · Humo emitido ≈ {int(round(cig_min))}–{int(round(cig_max))} cigarrillos"
    elif t_video < 24.0:
        borde = ORO
        color_txt = ORO
        mensaje = "Núcleo del modelo · Balance de masa: dC/dt = S/V − λ·C"
    elif t_video < 30.0:
        borde = VERDE
        color_txt = BLANCO
        mensaje = "Ventana abierta se estabiliza cerca de C∞ = 2 000 µg/m³"
    else:
        borde = ROJO
        color_txt = ORO
        mensaje = f"Cerrada sigue subiendo casi lineal · Divergen: {cociente_txt}"

    ax.add_patch(
        FancyBboxPatch(
            (28, 196),
            1024,
            68,
            boxstyle="round,pad=0,rounding_size=18",
            facecolor=PANEL,
            edgecolor=borde,
            lw=1.9,
        )
    )
    ax.text(
        540,
        230,
        mensaje,
        color=color_txt,
        fontsize=19.5,
        fontweight="bold",
        ha="center",
        va="center",
    )


def dibujar_nucleo_tecnico(ax) -> None:
    """Superpone la tarjeta fija de código real (20-24 s) sobre la simulación.

    Parámetros:
        ax: Ejes de Matplotlib de la figura 1080x1920.
    """
    ax.add_patch(
        FancyBboxPatch(
            (44, 672),
            992,
            396,
            boxstyle="round,pad=0,rounding_size=24",
            facecolor="#0B101E",
            edgecolor=ORO,
            linewidth=2.8,
            alpha=0.985,
            zorder=30,
        )
    )
    ax.add_patch(
        FancyBboxPatch(
            (44, 672),
            992,
            66,
            boxstyle="round,pad=0,rounding_size=24",
            facecolor="#17213B",
            edgecolor=ORO,
            linewidth=1.6,
            zorder=31,
        )
    )
    ax.text(
        74,
        705,
        "simulacion.py  ·  Modelo real (solve_ivp RK45)",
        color=ORO,
        fontsize=19,
        fontweight="bold",
        va="center",
        zorder=32,
    )
    ax.text(
        1006,
        705,
        "4 líneas clave",
        color=GRIS,
        fontsize=16,
        ha="right",
        va="center",
        zorder=32,
    )
    tarjeta = construir_tarjeta_codigo()
    ax.imshow(tarjeta, extent=(70, 1010, 976, 760), origin="upper", zorder=32)
    ax.text(
        540,
        1026,
        "tasa_fuente = S/V = 2 000 µg/(m³·h)  ·  código completo en el repo",
        color=GRIS,
        fontsize=16,
        ha="center",
        va="center",
        zorder=32,
    )


def dibujar_escena_simulacion(
    ax,
    t_video: float,
    p: ParametrosHabitacion,
    res: ResultadoNoche,
    particulas: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    rejilla_x: np.ndarray,
    rejilla_y: np.ndarray,
) -> None:
    """Dibuja las fases 1 a 5 (0-36 s): dormitorios, barras, núcleo técnico y contraste.

    Parámetros:
        ax: Ejes de Matplotlib de la figura 1080x1920.
        t_video: Tiempo actual del vídeo en [0, 36).
        p: Parámetros físicos de la habitación.
        res: Series temporales completas de la noche.
        particulas: Tupla precomputada de trayectorias y conteos por fotograma.
        rejilla_x: Malla local X para el campo difuso de humo.
        rejilla_y: Malla local Y para el campo difuso de humo.
    """
    idx_sim = int(np.clip(round(t_video * FPS), 0, FOTOGRAMAS_SIM - 1))
    t_sim = tiempo_simulado_h(t_video)
    frac_noche = t_sim / p.duracion_h
    c_cer = float(np.interp(t_sim, res.t_h, res.c_cerrada))
    c_abi = float(np.interp(t_sim, res.t_h, res.c_abierta))
    d_cer = float(np.interp(t_sim, res.t_h, res.d_cerrada))
    d_abi = float(np.interp(t_sim, res.t_h, res.d_abierta))
    c_max_ref = float(np.max(res.c_cerrada))
    cig_min, cig_max = equivalencia_cigarrillos(t_sim, p)
    cociente_txt = f"{formatear_decimal(c_cer / c_abi, 2)}×" if c_abi > 80.0 else "1,00×"

    dibujar_marco_marca(
        ax,
        f"{formatear_reloj(t_sim)} h   ·   Noche: {formatear_decimal(t_sim, 1)} / 8,0 h",
        con_reloj=True,
    )
    dibujar_banda_escena(ax, t_video, cig_min, cig_max, cociente_txt)

    pos_cer, n_cer, pos_abi, n_abi = particulas
    resaltar_win = 6.5 <= t_video < 10.0
    dibujar_panel_dormitorio(
        ax,
        278.0,
        False,
        c_cer,
        d_cer,
        c_max_ref,
        frac_noche,
        pos_cer[idx_sim],
        int(n_cer[idx_sim]),
        t_video,
        rejilla_x,
        rejilla_y,
        resaltar_ventana=resaltar_win,
    )
    dibujar_panel_dormitorio(
        ax,
        878.0,
        True,
        c_abi,
        d_abi,
        c_max_ref,
        frac_noche,
        pos_abi[idx_sim],
        int(n_abi[idx_sim]),
        t_video,
        rejilla_x,
        rejilla_y,
        resaltar_ventana=resaltar_win,
    )

    if 20.0 <= t_video < 24.0:
        dibujar_nucleo_tecnico(ax)

    # Panel inferior de barras comparativas (misma escala) y cociente en vivo.
    ax.add_patch(
        FancyBboxPatch(
            (28, 1476),
            1024,
            344,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor=PANEL,
            edgecolor=BORDE,
            lw=2.0,
        )
    )
    ax.text(56, 1516, "CONCENTRACIÓN EN EL CUARTO (PM₂.₅)", color=ORO, fontsize=18, fontweight="bold", va="center")

    ax.add_patch(
        FancyBboxPatch(
            (846, 1494),
            182,
            56,
            boxstyle="round,pad=0,rounding_size=14",
            facecolor="#1E2538",
            edgecolor=ORO,
            lw=1.6,
        )
    )
    ax.text(937, 1512, "Cociente", color=GRIS, fontsize=13, ha="center", va="center")
    ax.text(937, 1535, cociente_txt, color=ORO, fontsize=20, fontweight="bold", ha="center", va="center")

    escala_max = 14000.0
    ancho_barra_max = 650.0
    x_eq = 56.0 + ancho_barra_max * (res.c_inf_abierta / escala_max)
    for fila_y, nombre, valor, dosis, color, es_abierta in (
        (1596, "Ventana cerrada", c_cer, d_cer, ROJO, False),
        (1714, "Ventana abierta", c_abi, d_abi, VERDE, True),
    ):
        ax.text(56, fila_y - 22, nombre, color=BLANCO, fontsize=17, fontweight="bold", va="center")
        ax.text(
            1024,
            fila_y - 22,
            f"Dosis: {formatear_entero(dosis)} µg ({formatear_decimal(dosis / 1000.0, 2)} mg)",
            color=GRIS,
            fontsize=15,
            ha="right",
            va="center",
        )
        ax.add_patch(
            FancyBboxPatch(
                (56, fila_y),
                ancho_barra_max,
                38,
                boxstyle="round,pad=0,rounding_size=10",
                facecolor="#1B2336",
                edgecolor="none",
            )
        )
        largo = ancho_barra_max * float(np.clip(valor / escala_max, 0.0, 1.0))
        if largo >= 2.0:
            ax.add_patch(
                FancyBboxPatch(
                    (56, fila_y),
                    max(10.0, largo),
                    38,
                    boxstyle="round,pad=0,rounding_size=10",
                    facecolor=color,
                    edgecolor="none",
                )
            )
        if es_abierta:
            ax.plot([x_eq, x_eq], [fila_y - 6, fila_y + 44], color=ORO, lw=1.8, linestyle="--", zorder=15)
            ax.text(x_eq + 8, fila_y + 54, "C∞ = 2 000", color=ORO, fontsize=12.5, fontweight="bold", va="center")
        ax.text(
            728,
            fila_y + 19,
            f"{formatear_entero(valor)} µg/m³",
            color=BLANCO,
            fontsize=20,
            fontweight="bold",
            va="center",
        )


def dibujar_escena_veredicto(
    ax, p: ParametrosHabitacion, res: ResultadoNoche, resumen: dict[str, float]
) -> None:
    """Dibuja la escena 6 (36-42 s): veredicto completo separado de la tarjeta final.

    Parámetros:
        ax: Ejes de Matplotlib de la figura 1080x1920.
        p: Parámetros físicos de la simulación.
        res: Series temporales medidas para trazar la curva C(t).
        resumen: Diccionario de métricas medidas devuelto por medir_resumen.
    """
    dibujar_marco_marca(ax, "V = 30 m³  ·  S = 60 mg/h  ·  Q = 0,36 m³/h")

    ax.add_patch(
        FancyBboxPatch(
            (28, 198),
            1024,
            1620,
            boxstyle="round,pad=0,rounding_size=26",
            facecolor=PANEL,
            edgecolor=BORDE,
            lw=2.2,
        )
    )
    ax.text(
        540,
        248,
        "Resultados medidos tras 8,0 h de noche",
        color=ORO,
        fontsize=26,
        fontweight="bold",
        ha="center",
        va="center",
    )
    ax.text(
        540,
        290,
        "Balance de masa físico (caja única, 22:00 – 06:00)",
        color=GRIS,
        fontsize=16,
        ha="center",
        va="center",
    )

    c_cer = resumen["c_cerrada_final_ug_m3"]
    c_abi = resumen["c_abierta_final_ug_m3"]
    d_cer = resumen["dosis_cerrada_ug"]
    d_abi = resumen["dosis_abierta_ug"]
    coc_c = resumen["cociente_concentracion"]
    coc_d = resumen["cociente_dosis"]

    tarjetas = (
        (
            56,
            328,
            ROJO,
            "VENTANA CERRADA (λ = 0,05 h⁻¹)",
            f"{formatear_entero(c_cer)} µg/m³",
            f"Dosis: {formatear_entero(d_cer)} µg ({formatear_decimal(d_cer / 1000.0, 2)} mg)",
            "Sigue subiendo al amanecer",
        ),
        (
            552,
            328,
            VERDE,
            "VENTANA ABIERTA (λ = 1,00 h⁻¹)",
            f"{formatear_entero(c_abi)} µg/m³",
            f"Dosis: {formatear_entero(d_abi)} µg ({formatear_decimal(d_abi / 1000.0, 2)} mg)",
            f"Equilibrio C∞ = {formatear_entero(resumen['c_inf_abierta_ug_m3'])} µg/m³",
        ),
    )
    for tx, ty, col, tit, big, sub1, sub2 in tarjetas:
        ax.add_patch(
            FancyBboxPatch(
                (tx, ty),
                472,
                316,
                boxstyle="round,pad=0,rounding_size=22",
                facecolor="#182034",
                edgecolor=col,
                lw=2.4,
            )
        )
        ax.text(tx + 236, ty + 44, tit, color=col, fontsize=16, fontweight="bold", ha="center", va="center")
        ax.text(tx + 236, ty + 128, big, color=BLANCO, fontsize=34, fontweight="bold", ha="center", va="center")
        ax.text(tx + 236, ty + 208, sub1, color=BLANCO, fontsize=15.5, ha="center", va="center")
        ax.text(tx + 236, ty + 264, sub2, color=GRIS, fontsize=15, ha="center", va="center")

    # Banda destacada de cociente medido.
    ax.add_patch(
        FancyBboxPatch(
            (56, 668),
            968,
            168,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor="#1E2538",
            edgecolor=ORO,
            lw=2.2,
        )
    )
    ax.text(
        540,
        720,
        f"Cociente medido: {formatear_decimal(coc_c, 2)}× más concentración",
        color=ORO,
        fontsize=25.5,
        fontweight="bold",
        ha="center",
        va="center",
    )
    ax.text(
        540,
        786,
        f"Dosis inhalada: {formatear_decimal(coc_d, 2)}× mayor con ventana cerrada",
        color=BLANCO,
        fontsize=20,
        ha="center",
        va="center",
    )

    # Gráfica medida C(t) en coordenadas de pantalla dentro del veredicto.
    gx0, gy0, gw, gh = 56.0, 862.0, 968.0, 726.0
    ax.add_patch(
        FancyBboxPatch(
            (gx0, gy0),
            gw,
            gh,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor="#0E1424",
            edgecolor=BORDE,
            lw=1.8,
        )
    )
    ax.text(
        gx0 + 30,
        gy0 + 40,
        "Evolución temporal de PM₂.₅ (µg/m³)",
        color=ORO,
        fontsize=19,
        fontweight="bold",
        va="center",
    )
    px0, px1 = gx0 + 115.0, gx0 + gw - 42.0
    py0, py1 = gy0 + 88.0, gy0 + gh - 74.0
    c_top = 14800.0

    for val_y in (0, 2000, 6000, 10000, 14000):
        yy = py1 - (val_y / c_top) * (py1 - py0)
        ax.plot([px0, px1], [yy, yy], color="#23304C", lw=1.1, zorder=4)
        ax.text(px0 - 14, yy, formatear_entero(val_y), color=GRIS, fontsize=13.5, ha="right", va="center")

    for h_tick, lbl in ((0.0, "22:00"), (2.0, "00:00"), (4.0, "02:00"), (6.0, "04:00"), (8.0, "06:00")):
        xx = px0 + (h_tick / p.duracion_h) * (px1 - px0)
        ax.plot([xx, xx], [py0, py1], color="#1B253B", lw=1.0, zorder=4)
        ax.text(xx, py1 + 26, lbl, color=GRIS, fontsize=14, ha="center", va="center")

    xs_plot = px0 + (res.t_h / p.duracion_h) * (px1 - px0)
    ys_cer = py1 - (res.c_cerrada / c_top) * (py1 - py0)
    ys_abi = py1 - (res.c_abierta / c_top) * (py1 - py0)
    y_eq = py1 - (res.c_inf_abierta / c_top) * (py1 - py0)

    ax.plot([px0, px1], [y_eq, y_eq], color=ORO, lw=1.8, linestyle="--", zorder=5)
    ax.plot(xs_plot, ys_cer, color=ROJO, lw=4.2, zorder=6)
    ax.plot(xs_plot, ys_abi, color=VERDE, lw=4.2, zorder=6)
    ax.scatter([xs_plot[-1], xs_plot[-1]], [ys_cer[-1], ys_abi[-1]], s=95, c=[ROJO, VERDE], zorder=7)

    ax.text(px1 - 12, ys_cer[-1] - 26, "Cerrada: 13 187 µg/m³", color=ROJO, fontsize=16.5, fontweight="bold", ha="right")
    ax.text(px1 - 12, y_eq - 24, "Equilibrio C∞ = 2 000 µg/m³", color=ORO, fontsize=15, fontweight="bold", ha="right")
    ax.text(px1 - 12, ys_abi[-1] + 34, "Abierta: 1 999 µg/m³", color=VERDE, fontsize=16.5, fontweight="bold", ha="right")

    # Equivalencia científica (Liu et al., 2003) al pie del veredicto.
    ax.add_patch(
        FancyBboxPatch(
            (56, 1614),
            968,
            174,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor="#151C2E",
            edgecolor=BORDE,
            lw=1.8,
        )
    )
    ax.text(
        540,
        1672,
        f"1 espiral = {p.cigarrillos_min}–{p.cigarrillos_max} cigarrillos de humo fino (PM₂.₅)",
        color=BLANCO,
        fontsize=22,
        fontweight="bold",
        ha="center",
        va="center",
    )
    ax.text(
        540,
        1734,
        "Fuente: Liu et al., 2003 (Environ. Health Perspect. 111:1454–1460)",
        color=GRIS,
        fontsize=16,
        ha="center",
        va="center",
    )


def dibujar_escena_tarjeta_final(ax) -> None:
    """Dibuja la escena 7 (42-45 s): tarjeta única a pantalla completa en fondo vino.

    Parámetros:
        ax: Ejes de Matplotlib de la figura 1080x1920.
    """
    ax.add_patch(Rectangle((0, 0), ANCHO, ALTO, facecolor=VINO, edgecolor="none", zorder=0))
    ax.add_patch(
        FancyBboxPatch(
            (52, 260),
            976,
            1280,
            boxstyle="round,pad=0,rounding_size=46",
            facecolor=VINO,
            edgecolor=ORO,
            linewidth=4.0,
            zorder=2,
        )
    )
    logo = cargar_logo()
    ax.imshow(logo, extent=(430, 650, 580, 360), origin="upper", zorder=5)
    ax.text(540, 690, "¡Suscríbete!", color=ORO, fontsize=49, fontweight="bold", ha="center", va="center", zorder=6)
    ax.text(
        540,
        865,
        "Ciencia y tecnología",
        color="#FFFFFF",
        fontsize=44,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=6,
    )
    ax.text(
        540,
        960,
        "sin humo",
        color="#FFFFFF",
        fontsize=49,
        fontweight="bold",
        ha="center",
        va="center",
        zorder=6,
    )
    ax.text(540, 1185, "@reoxlab", color=ORO, fontsize=39, fontweight="bold", ha="center", va="center", zorder=6)


def generar_musica_cc0(ruta_wav: Path, duracion_s: float = DURACION_VIDEO_S) -> None:
    """Sintetiza 45 s de música propia estéreo (CC0 1.0) y la guarda en WAV.

    Parámetros:
        ruta_wav: Ruta del archivo WAV PCM de 16 bits a crear.
        duracion_s: Duración total de la pista en segundos (45,0 s).

    Notas:
        Usa únicamente síntesis aditiva senoidal en Python/NumPy dedicada al
        dominio público (CC0 1.0 Universal), sin muestras ni licencias ajenas.
    """
    tasa = 48000
    n_muestras = int(round(duracion_s * tasa))
    t = np.arange(n_muestras, dtype=np.float64) / tasa
    audio = np.zeros((n_muestras, 2), dtype=np.float64)

    acordes = (
        (146.83, 220.00, 261.63, 349.23),
        (116.54, 174.61, 233.08, 293.66),
        (174.61, 220.00, 261.63, 349.23),
        (130.81, 196.00, 261.63, 329.63),
    )

    n_pulsos = int(duracion_s / 0.5)
    for k in range(n_pulsos):
        inicio = k * 0.5
        i0 = int(inicio * tasa)
        i1 = min(n_muestras, int((inicio + 1.35) * tasa))
        if i1 <= i0:
            continue
        s = t[i0:i1] - inicio
        notas = acordes[(k // 8) % len(acordes)]
        frec = notas[k % len(notas)] * (1.0 if k % 4 else 0.5)
        env = np.sin(np.pi * np.clip(s / 0.06, 0.0, 1.0) / 2.0) * np.exp(-3.4 * s)
        onda = (np.sin(2.0 * np.pi * frec * s) + 0.22 * np.sin(4.0 * np.pi * frec * s)) * env
        pan = np.array([0.82, 1.0]) if k % 2 == 0 else np.array([1.0, 0.82])
        amp = 0.13 if inicio < 42.0 else 0.15
        audio[i0:i1] += amp * onda[:, None] * pan

    mascara_pad = np.clip((t - 0.5) / 2.0, 0.0, 1.0) * np.clip((43.0 - t) / 1.5, 0.0, 1.0)
    pad = 0.06 * (np.sin(2.0 * np.pi * 73.42 * t) + 0.5 * np.sin(2.0 * np.pi * 110.0 * t)) * mascara_pad
    audio[:, 0] += pad
    audio[:, 1] += pad

    fade = np.minimum(1.0, t / 0.6) * np.clip((duracion_s - t) / 1.4, 0.0, 1.0)
    audio *= fade[:, None]
    audio = np.clip(audio, -0.92, 0.92)

    with wave.open(str(ruta_wav), "wb") as wav:
        wav.setparams((2, 2, tasa, 0, "NONE", "not compressed"))
        wav.writeframes((32767.0 * audio).astype("<i2").tobytes())


def renderizar_fotograma(
    fig: Figure,
    canvas: FigureCanvasAgg,
    ax,
    t_video: float,
    p: ParametrosHabitacion,
    res: ResultadoNoche,
    resumen: dict[str, float],
    particulas: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    rejilla_x: np.ndarray,
    rejilla_y: np.ndarray,
) -> np.ndarray:
    """Renderiza un fotograma RGB de 1080x1920 para el instante t_video.

    Parámetros:
        fig: Figura Matplotlib reutilizada entre fotogramas.
        canvas: Lienzo Agg asociado a fig.
        ax: Ejes principales de coordenadas en píxeles.
        t_video: Instante del vídeo en segundos [0, 45).
        p: Parámetros físicos de la simulación.
        res: Series temporales completas de la noche.
        resumen: Métricas finales medidas.
        particulas: Trayectorias precomputadas de humo.
        rejilla_x: Malla local X del campo de humo.
        rejilla_y: Malla local Y del campo de humo.

    Devuelve:
        Arreglo uint8 (1920, 1080, 3) con los píxeles RGB del fotograma.
    """
    ax.clear()
    ax.set_xlim(0, ANCHO)
    ax.set_ylim(ALTO, 0)
    ax.axis("off")

    if t_video < DURACION_SIM_VIDEO_S:
        dibujar_escena_simulacion(ax, t_video, p, res, particulas, rejilla_x, rejilla_y)
    elif t_video < 42.0:
        dibujar_escena_veredicto(ax, p, res, resumen)
    else:
        dibujar_escena_tarjeta_final(ax)

    canvas.draw()
    rgba = np.asarray(canvas.buffer_rgba())
    return rgba[:, :, :3].copy()


def renderizar_video(salida: Path = RUTA_VIDEO) -> dict[str, float]:
    """Ejecuta la simulación, sintetiza el audio y codifica el MP4 final.

    Parámetros:
        salida: Ruta del archivo MP4 de destino.

    Devuelve:
        Diccionario con las mediciones físicas reales obtenidas.
    """
    p = ParametrosHabitacion()
    res = simular_noche(p)
    resumen = medir_resumen(res, p)
    particulas = precomputar_particulas(res, n_fotogramas=FOTOGRAMAS_SIM, max_particulas=650)

    gx = np.linspace(0.0, 1024.0, 128, dtype=np.float32)
    gy = np.linspace(0.0, 584.0, 74, dtype=np.float32)
    rejilla_x, rejilla_y = np.meshgrid(gx, gy)

    fig, canvas, ax = crear_figura_base()
    salida.parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory() as tmp:
        ruta_wav = Path(tmp) / "musica_cc0.wav"
        generar_musica_cc0(ruta_wav, DURACION_VIDEO_S)
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{ANCHO}x{ALTO}",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-i",
            str(ruta_wav),
            "-vf",
            "format=yuv420p",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "19",
            "-threads",
            "4",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(salida),
        ]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
            assert proc.stdin is not None
            for idx in range(TOTAL_FOTOGRAMAS):
                rgb = renderizar_fotograma(
                    fig,
                    canvas,
                    ax,
                    idx / FPS,
                    p,
                    res,
                    resumen,
                    particulas,
                    rejilla_x,
                    rejilla_y,
                )
                proc.stdin.write(rgb.tobytes())
            proc.stdin.close()
            if proc.wait() != 0:
                raise RuntimeError("FFmpeg falló al codificar el vídeo MP4.")
    return resumen


if __name__ == "__main__":
    medidas = renderizar_video()
    for clave, valor in medidas.items():
        print(f"{clave}: {valor:.6f}")
