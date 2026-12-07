"""Renderiza el vídeo vertical 9:16 (45,0 s, 1080x1920, 30 fps) con Matplotlib."""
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
RUTA_VIDEO = BASE / "video/espiral-mosquitos-humo-9x16-v100.mp4"
RUTA_CODIGO = BASE / "simulacion.py"

ANCHO, ALTO, FPS = 1080, 1920, 30
DURACION_VIDEO_S = 45.0
TOTAL_FOTOGRAMAS = int(DURACION_VIDEO_S * FPS)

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


@lru_cache(maxsize=1)
def cargar_logo() -> np.ndarray:
    """Carga y normaliza assets/logo-v2.png en formato RGBA para Matplotlib.

    Devuelve:
        Arreglo uint8 (H, W, 4) con esquinas ligeramente redondeadas.

    Notas:
        Se aplican esquinas redondeadas en máscara alfa para integrarse en
        la pastilla superior y en la tarjeta final sin bordes duros.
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


@lru_cache(maxsize=1)
def construir_lienzo_codigo() -> tuple[np.ndarray, int]:
    """Renderiza todo el archivo simulacion.py con resaltado sintáctico.

    Devuelve:
        Tupla (imagen_rgb_numpy, total_lineas) lista para recorte deslizante.

    Notas:
        Pre-renderizar la tira completa de código evita crear cientos de
        artistas de texto por fotograma y acelera el codificado 30x.
    """
    lineas = RUTA_CODIGO.read_text(encoding="utf-8").splitlines()
    fuente = ImageFont.truetype(FONDO_MONO_PATH(), 17)
    alto_linea = 28
    ancho_lienzo = 996
    alto_lienzo = max(1480, len(lineas) * alto_linea + 40)
    img = Image.new("RGB", (ancho_lienzo, alto_lienzo), "#101522")
    dib = ImageDraw.Draw(img)
    lexer = PythonLexer()
    for idx, linea in enumerate(lineas):
        py = 16 + idx * alto_linea
        dib.text((10, py), f"{idx + 1:03d}", fill="#64748B", font=fuente)
        px = 64
        for tipo, texto in lex(linea, lexer):
            texto_limpio = texto.rstrip("\n")
            if not texto_limpio:
                continue
            dib.text((px, py), texto_limpio, fill=_color_token(tipo), font=fuente)
            px += int(dib.textlength(texto_limpio, font=fuente))
    return np.asarray(img), len(lineas)


def FONDO_MONO_PATH() -> str:
    """Devuelve la ruta verificada de la fuente monoespaciada del sistema.

    Devuelve:
        Ruta absoluta al archivo DejaVuSansMono.ttf.
    """
    return FUENTE_MONO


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


def dibujar_marco_marca(ax, nota_pie: str) -> None:
    """Dibuja la pastilla superior fija con logo v2 y el pie 'Simulado con Python'.

    Parámetros:
        ax: Ejes de Matplotlib de la figura 1080x1920.
        nota_pie: Texto informativo secundario alineado a la derecha del pie.
    """
    ax.add_patch(Rectangle((0, 0), ANCHO, 10, facecolor=VINO, edgecolor="none"))
    ax.add_patch(
        FancyBboxPatch(
            (28, 22),
            1024,
            188,
            boxstyle="round,pad=0,rounding_size=26",
            facecolor="#13192A",
            edgecolor=ORO,
            linewidth=2.2,
        )
    )
    logo = cargar_logo()
    ax.imshow(logo, extent=(48, 184, 184, 48), origin="upper", zorder=5)
    ax.text(208, 56, "REOX LAB", color=ORO, fontsize=20, fontweight="bold", va="center")
    ax.text(
        208,
        112,
        "¿Duermes con una espiral\nantimosquitos encendida?",
        color=BLANCO,
        fontsize=28,
        fontweight="bold",
        va="center",
        linespacing=1.18,
    )
    ax.text(
        208,
        179,
        "Ventana cerrada vs ventana abierta",
        color=GRIS,
        fontsize=19,
        va="center",
    )
    ax.text(38, 1878, "Simulado con Python", color=GRIS, fontsize=20, va="center")
    ax.text(1042, 1878, nota_pie, color="#7F8EA6", fontsize=17, ha="right", va="center")


def dibujar_escena_codigo(ax, t_video: float) -> None:
    """Dibuja el segmento 0-12 s con desplazamiento completo de simulacion.py.

    Parámetros:
        ax: Ejes de Matplotlib donde dibujar el panel de código.
        t_video: Tiempo actual del vídeo en segundos dentro de [0, 12).
    """
    dibujar_marco_marca(ax, "Código fuente completo · simulacion.py")
    ax.add_patch(
        FancyBboxPatch(
            (28, 230),
            1024,
            1575,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor="#101522",
            edgecolor=BORDE,
            linewidth=2.0,
        )
    )
    ax.add_patch(
        FancyBboxPatch(
            (28, 230),
            1024,
            64,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor="#192238",
            edgecolor=BORDE,
            linewidth=1.5,
        )
    )
    ax.text(56, 262, "simulacion.py", color=ORO, fontsize=20, fontweight="bold", va="center")
    ax.text(
        1024,
        262,
        "Balance de masa: dC/dt = S/V − λ·C",
        color=GRIS,
        fontsize=17,
        ha="right",
        va="center",
    )
    lienzo, total_lineas = construir_lienzo_codigo()
    alto_ventana = 1448
    desplaz_max = max(0, lienzo.shape[0] - alto_ventana)
    avance = float(np.clip((t_video - 0.55) / 10.85, 0.0, 1.0))
    y0 = int(round(avance * desplaz_max))
    recorte = lienzo[y0 : y0 + alto_ventana, :, :]
    ax.imshow(recorte, extent=(42, 1038, 304 + alto_ventana, 304), origin="upper", zorder=4)

    # Barra de progreso de lectura del código fuente.
    ax.add_patch(
        FancyBboxPatch(
            (38, 1824),
            1004,
            12,
            boxstyle="round,pad=0,rounding_size=6",
            facecolor="#1E293B",
            edgecolor="none",
        )
    )
    ancho_prog = max(12.0, 1004.0 * float(np.clip(t_video / 12.0, 0.0, 1.0)))
    ax.add_patch(
        FancyBboxPatch(
            (38, 1824),
            ancho_prog,
            12,
            boxstyle="round,pad=0,rounding_size=6",
            facecolor=ORO,
            edgecolor="none",
        )
    )
    ax.text(
        540,
        1782,
        f"Mostrando las {total_lineas} líneas reales del modelo físico",
        color="#94A3B8",
        fontsize=16,
        ha="center",
        va="center",
    )


def precomputar_particulas(
    res: ResultadoNoche, n_fotogramas: int = 900, max_particulas: int = 650
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Genera trayectorias deterministas de partículas de humo para ambos paneles.

    Parámetros:
        res: Resultados de la simulación nocturna de 8 horas.
        n_fotogramas: Fotogramas del tramo de simulación (30 s * 30 fps = 900).
        max_particulas: Tope de partículas visibles al máximo de concentración.

    Devuelve:
        Tupla (pos_cerrada, n_cerrada, pos_abierta, n_abierta) con arreglos
        de coordenadas (n_fotogramas, max_particulas, 2) en píxeles de panel
        [0..1024] x [0..592] y conteos activos proporcionales a C(t).

    Notas:
        Las partículas nacen en la espiral (x=808, y=492). En el cuarto cerrado
        suben, llenan techo/derecha/izquierda y recirculan bajo la cama; en el
        abierto escapan hacia la ventana izquierda manteniendo densidad baja.
    """
    rng = np.random.default_rng(20261207)
    t_vid_sim = np.linspace(0.0, 30.0, n_fotogramas)
    t_horas = 8.0 * np.clip((t_vid_sim - 1.0) / 28.0, 0.0, 1.0)
    c_cer_t = np.interp(t_horas, res.t_h, res.c_cerrada)
    c_abi_t = np.interp(t_horas, res.t_h, res.c_abierta)
    c_max = float(np.max(res.c_cerrada))

    n_cer = np.round(max_particulas * (c_cer_t / c_max)).astype(int)
    n_abi = np.round(max_particulas * (c_abi_t / c_max)).astype(int)

    pos_cer = np.zeros((n_fotogramas, max_particulas, 2), dtype=np.float32)
    pos_abi = np.zeros((n_fotogramas, max_particulas, 2), dtype=np.float32)

    # Inicialización de partículas con edades escalonadas desde la espiral.
    xy_c = np.column_stack(
        [
            rng.normal(808.0, 18.0, max_particulas),
            rng.uniform(470.0, 505.0, max_particulas),
        ]
    )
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
        # Flujo convectivo en habitación cerrada: sube por la derecha, cruza
        # por arriba, desciende por la izquierda y también se cuela bajo la cama.
        en_suelo = xy_c[:, 1] > 418.0
        remolino_x = np.where(
            en_suelo,
            -2.4 * frac_c + 1.0 * np.sin(0.08 * k + fase_c),
            -2.2 * frac_c + 1.4 * np.sin(0.08 * k + fase_c),
        )
        remolino_y = np.where(xy_c[:, 0] > 560, -1.7, 0.95 * frac_c)
        xy_c[:, 0] += vel_c[:, 0] * 0.55 + remolino_x
        xy_c[:, 1] += vel_c[:, 1] * 0.42 + remolino_y + 0.6 * np.cos(0.07 * k + fase_c)

        # Rebote suave dentro del dormitorio cerrado (incluye zona bajo la cama).
        fuera_izq = xy_c[:, 0] < 48.0
        fuera_der = xy_c[:, 0] > 975.0
        vel_c[fuera_izq | fuera_der, 0] *= -0.85
        xy_c[:, 0] = np.clip(xy_c[:, 0], 48.0, 975.0)

        fuera_arr = xy_c[:, 1] < 58.0
        fuera_aba = xy_c[:, 1] > 466.0
        vel_c[fuera_arr | fuera_aba, 1] *= -0.75
        xy_c[:, 1] = np.clip(xy_c[:, 1], 58.0, 466.0)

        # Renovación continua de una fracción pequeña en el origen de la espiral.
        reemplazo = (k + np.arange(max_particulas)) % 130 == 0
        xy_c[reemplazo, 0] = rng.normal(808.0, 12.0, np.sum(reemplazo))
        xy_c[reemplazo, 1] = rng.normal(492.0, 6.0, np.sum(reemplazo))
        vel_c[reemplazo, 0] = rng.normal(-1.2, 1.8, np.sum(reemplazo))
        vel_c[reemplazo, 1] = rng.uniform(-4.4, -1.3, np.sum(reemplazo))
        pos_cer[k] = xy_c

        # Flujo con ventana abierta: penacho bajo que deriva hacia la ventana.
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
        rejilla_y: Malla 2D de coordenadas verticales locales [0..592].

    Devuelve:
        Arreglo RGBA float32 de forma (H, W, 4) para componer sobre el cuarto.

    Notas:
        En la habitación cerrada, a medida que c_norm crece, la nube sube por
        la derecha, cubre la mitad derecha, llena el cuarto y se acumula bajo
        la cama. En la abierta permanece tenue y baja en la esquina derecha.
    """
    h, w = rejilla_x.shape
    campo = np.zeros((h, w, 4), dtype=np.float32)
    if c_norm <= 0.002:
        return campo

    # Foco 1: penacho ascendente sobre la espiral (abajo derecha).
    g1 = np.exp(-((rejilla_x - 805.0) ** 2 / (2 * 95.0**2) + (rejilla_y - 430.0) ** 2 / (2 * 95.0**2)))

    if abierta:
        # Nube baja y tenue junto al suelo a la derecha + leve estela hacia ventana.
        g2 = 0.45 * np.exp(
            -((rejilla_x - 620.0) ** 2 / (2 * 180.0**2) + (rejilla_y - 445.0) ** 2 / (2 * 85.0**2))
        )
        densidad = np.clip((0.75 * g1 + g2) * min(1.0, c_norm * 2.1), 0.0, 1.0)
        alpha = 0.24 * densidad
    else:
        # Expansión progresiva: mitad derecha -> techo/cama -> cuarto + bajo cama.
        g_der = np.exp(
            -((rejilla_x - 750.0) ** 2 / (2 * 195.0**2) + (rejilla_y - 270.0) ** 2 / (2 * 180.0**2))
        )
        g_izq = np.exp(
            -((rejilla_x - 360.0) ** 2 / (2 * 290.0**2) + (rejilla_y - 230.0) ** 2 / (2 * 185.0**2))
        )
        g_bajo_cama = np.exp(
            -((rejilla_x - 530.0) ** 2 / (2 * 230.0**2) + (rejilla_y - 475.0) ** 2 / (2 * 52.0**2))
        )
        p_der = np.clip(c_norm * 1.6, 0.0, 1.0)
        p_izq = np.clip((c_norm - 0.18) / 0.82, 0.0, 1.0)
        densidad = np.clip(
            0.65 * g1 * min(1.0, c_norm * 2.5)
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
    # Soporte metálico mínimo bajo la espiral.
    ax.plot([ox - 8, ox + 8], [oy + 6, oy + 6], color="#94A3B8", lw=3.0, zorder=8)

    # Tramo sin quemar (verde) y punta encendida (naranja brillante).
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
    """
    x0, w, h = 28.0, 1024.0, 584.0

    def px(u: float) -> float:
        """Convierte coordenada local X de panel a X global."""
        return x0 + u

    def py(v: float) -> float:
        """Convierte coordenada local Y de panel a Y global."""
        return y_top + v

    # Fondo pared nocturna y suelo del dormitorio.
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

    # Ventana izquierda con luna creciente y estrellas.
    ax.add_patch(Rectangle((px(34), py(118)), 108, 246, facecolor="#050914", edgecolor="#3B496B", lw=3, zorder=3))
    for sx, sy in ((54, 152), (118, 175), (68, 248), (116, 305)):
        ax.add_patch(Circle((px(sx), py(sy)), radius=1.8, facecolor="#E2E8F0", alpha=0.8, zorder=3))
    # Luna creciente (círculo crema recortado por disco oscuro desplazado).
    ax.add_patch(Circle((px(84), py(184)), radius=17, facecolor="#FDE68A", zorder=3))
    ax.add_patch(Circle((px(92), py(179)), radius=15, facecolor="#050914", zorder=3))

    if abierta:
        # Hoja de ventana batiente abierta en perspectiva hacia la izquierda.
        hoja = Polygon(
            [(px(34), py(118)), (px(-8), py(144)), (px(-8), py(338)), (px(34), py(364))],
            facecolor="#1E293B",
            edgecolor="#64748B",
            lw=2.5,
            alpha=0.85,
            zorder=4,
        )
        ax.add_patch(hoja)
        # 4 flechitas grises de salida de aire animado por la ventana abierta.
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
        # Vidrio cerrado y travesaños de la ventana.
        ax.plot([px(34), px(142)], [py(241), py(241)], color="#3B496B", lw=2.5, zorder=4)
        ax.plot([px(88), px(88)], [py(118), py(364)], color="#3B496B", lw=2.5, zorder=4)
        ax.plot([px(48), px(72)], [py(268), py(328)], color="#94A3B8", lw=1.4, alpha=0.28, zorder=4)

    # Mesilla marrón a la izquierda y lamparita de pantalla blanca apagada.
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

    # Puerta marrón cerrada a la derecha.
    ax.add_patch(Rectangle((px(864), py(138)), 122, 332, facecolor=MADERA_OSC, edgecolor="#3E2311", lw=2.5, zorder=3))
    ax.add_patch(Rectangle((px(880), py(158)), 90, 126, facecolor=MADERA, edgecolor="#3E2311", lw=1.5, zorder=3))
    ax.add_patch(Rectangle((px(880), py(304)), 90, 146, facecolor=MADERA, edgecolor="#3E2311", lw=1.5, zorder=3))
    ax.add_patch(Circle((px(878), py(302)), radius=5.5, facecolor=ORO, zorder=4))

    # Cama horizontal centrada con hueco inferior visible para el humo.
    ax.add_patch(Rectangle((px(292), py(280)), 22, 190, facecolor=MADERA, edgecolor=MADERA_OSC, lw=2, zorder=4))
    ax.add_patch(Rectangle((px(734), py(348)), 20, 122, facecolor=MADERA, edgecolor=MADERA_OSC, lw=2, zorder=4))
    ax.add_patch(Rectangle((px(292), py(394)), 462, 26, facecolor=MADERA, edgecolor=MADERA_OSC, lw=2, zorder=5))

    # Almohada, sábanas blancas y manta azul.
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

    # Durmiente boca arriba (cabeza izquierda, pelo oscuro, ojo cerrado y 'z').
    ax.add_patch(Circle((px(356), py(334)), radius=21, facecolor="#E8B89A", zorder=5))
    ax.add_patch(
        Arc((px(352), py(332)), 40, 38, angle=0, theta1=140, theta2=330, color="#1C1917", lw=9, zorder=6)
    )
    ax.add_patch(Arc((px(362), py(333)), 10, 6, angle=0, theta1=10, theta2=170, color="#1E293B", lw=2, zorder=6))
    dy_z = 6.0 * np.sin(2.0 * t_video)
    ax.text(px(382), py(298 + dy_z), "z", color="#CBD5E1", fontsize=19, fontstyle="italic", fontweight="bold", zorder=6)

    # Campo difuso de humo y nube de partículas acoplada a C(t).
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

    # Etiqueta negra 'Respirado' sobre la cabeza del durmiente (mismas unidades).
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

    # Espiral verde plana en el suelo (abajo derecha) + brasa.
    dibujar_espiral_y_brasa(
        ax,
        px(808),
        py(502),
        fraccion_noche,
        resaltar=(12.0 <= t_video <= 15.6),
    )

    # Píldora de estado (roja/verde) y lectura numérica de PM2.5 en el cuarto.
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


def dibujar_escena_simulacion(
    ax,
    t_video: float,
    p: ParametrosHabitacion,
    res: ResultadoNoche,
    particulas: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    rejilla_x: np.ndarray,
    rejilla_y: np.ndarray,
) -> None:
    """Dibuja el segmento 12-42 s con ambos dormitorios, reloj, barras y dosis.

    Parámetros:
        ax: Ejes de Matplotlib de la figura 1080x1920.
        t_video: Tiempo actual del vídeo en [12, 42).
        p: Parámetros físicos de la habitación.
        res: Series temporales completas de la noche.
        particulas: Tupla precomputada de trayectorias y conteos por fotograma.
        rejilla_x: Malla local X para el campo difuso de humo.
        rejilla_y: Malla local Y para el campo difuso de humo.
    """
    dibujar_marco_marca(ax, "V = 30 m³ · S = 60 mg/h · Q = 0,36 m³/h")

    idx_sim = int(np.clip(round((t_video - 12.0) * FPS), 0, 899))
    t_sim = float(8.0 * np.clip((t_video - 13.0) / 28.0, 0.0, 1.0))
    frac_noche = t_sim / p.duracion_h
    c_cer = float(np.interp(t_sim, res.t_h, res.c_cerrada))
    c_abi = float(np.interp(t_sim, res.t_h, res.c_abierta))
    d_cer = float(np.interp(t_sim, res.t_h, res.d_cerrada))
    d_abi = float(np.interp(t_sim, res.t_h, res.d_abierta))
    c_max_ref = float(np.max(res.c_cerrada))
    cig_min, cig_max = equivalencia_cigarrillos(t_sim, p)

    # Franja superior de reloj simulado y equivalencia en cigarrillos.
    ax.add_patch(
        FancyBboxPatch(
            (28, 224),
            378,
            76,
            boxstyle="round,pad=0,rounding_size=18",
            facecolor=PANEL,
            edgecolor=BORDE,
            lw=1.8,
        )
    )
    ax.add_patch(Circle((64, 260), radius=14, facecolor="#FDE68A"))
    ax.add_patch(Circle((71, 256), radius=12, facecolor=PANEL))
    ax.text(94, 252, f"{formatear_reloj(t_sim)} h", color=BLANCO, fontsize=24, fontweight="bold", va="center")
    ax.text(94, 282, f"Noche: {formatear_decimal(t_sim, 1)} / 8,0 h", color=GRIS, fontsize=14, va="center")

    ax.add_patch(
        FancyBboxPatch(
            (422, 224),
            630,
            76,
            boxstyle="round,pad=0,rounding_size=18",
            facecolor=PANEL,
            edgecolor=BORDE,
            lw=1.8,
        )
    )
    ax.text(
        446,
        252,
        f"Humo emitido ≈ {int(round(cig_min))}–{int(round(cig_max))} cigarrillos",
        color=ORO,
        fontsize=20,
        fontweight="bold",
        va="center",
    )
    ax.text(
        446,
        282,
        "1 espiral = 75–137 cigarrillos (Liu et al., 2003)",
        color=GRIS,
        fontsize=13.5,
        va="center",
    )

    pos_cer, n_cer, pos_abi, n_abi = particulas
    dibujar_panel_dormitorio(
        ax,
        312.0,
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
    )
    dibujar_panel_dormitorio(
        ax,
        908.0,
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
    )

    # Panel inferior de barras comparativas rojo/verde y cociente en vivo.
    ax.add_patch(
        FancyBboxPatch(
            (28, 1506),
            1024,
            340,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor=PANEL,
            edgecolor=BORDE,
            lw=2.0,
        )
    )
    ax.text(56, 1546, "CONCENTRACIÓN EN EL CUARTO (PM₂.₅)", color=ORO, fontsize=18, fontweight="bold", va="center")

    cociente_txt = f"{formatear_decimal(c_cer / c_abi, 2)}×" if c_abi > 80.0 else "—"
    ax.add_patch(
        FancyBboxPatch(
            (846, 1524),
            182,
            56,
            boxstyle="round,pad=0,rounding_size=14",
            facecolor="#1E2538",
            edgecolor=ORO,
            lw=1.6,
        )
    )
    ax.text(937, 1542, "Cociente", color=GRIS, fontsize=13, ha="center", va="center")
    ax.text(937, 1565, cociente_txt, color=ORO, fontsize=20, fontweight="bold", ha="center", va="center")

    escala_max = 14000.0
    ancho_barra_max = 650.0
    for fila_y, nombre, valor, dosis, color in (
        (1624, "Ventana cerrada", c_cer, d_cer, ROJO),
        (1736, "Ventana abierta", c_abi, d_abi, VERDE),
    ):
        ax.text(56, fila_y - 22, nombre, color=BLANCO, fontsize=17, fontweight="bold", va="center")
        ax.text(
            1024,
            fila_y - 22,
            f"Dosis respirada: {formatear_entero(dosis)} µg",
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
        ax.text(
            728,
            fila_y + 19,
            f"{formatear_entero(valor)} µg/m³",
            color=BLANCO,
            fontsize=20,
            fontweight="bold",
            va="center",
        )


def dibujar_escena_final(
    ax, p: ParametrosHabitacion, resumen: dict[str, float]
) -> None:
    """Dibuja los últimos 3 s (42-45 s): números medidos y tarjeta de suscripción.

    Parámetros:
        ax: Ejes de Matplotlib de la figura 1080x1920.
        p: Parámetros físicos de la simulación.
        resumen: Diccionario de métricas medidas devuelto por medir_resumen.

    Notas:
        La tarjeta de suscripción ('Ciencia y tecnología sin humo' + @reoxlab)
        se renderiza exclusivamente en este segmento [42, 45] s.
    """
    dibujar_marco_marca(ax, "Música CC0 1.0 · Liu et al., 2003")

    # Tarjeta superior: resultados medidos reales del modelo de caja.
    ax.add_patch(
        FancyBboxPatch(
            (28, 232),
            1024,
            888,
            boxstyle="round,pad=0,rounding_size=26",
            facecolor=PANEL,
            edgecolor=BORDE,
            lw=2.2,
        )
    )
    ax.text(540, 282, "Resultados medidos (noche de 8,0 h)", color=ORO, fontsize=25, fontweight="bold", ha="center", va="center")
    ax.text(
        540,
        322,
        f"Dormitorio V = {formatear_decimal(p.volumen_m3, 0)} m³  ·  Espiral S = 60 mg/h  ·  Respiración 6,0 L/min",
        color=GRIS,
        fontsize=15.5,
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
            364,
            ROJO,
            "VENTANA CERRADA (λ = 0,05 h⁻¹)",
            f"{formatear_entero(c_cer)} µg/m³",
            f"Dosis respirada: {formatear_entero(d_cer)} µg  ({formatear_decimal(d_cer / 1000.0, 2)} mg)",
            "Sigue subiendo al amanecer",
        ),
        (
            552,
            364,
            VERDE,
            "VENTANA ABIERTA (λ = 1,00 h⁻¹)",
            f"{formatear_entero(c_abi)} µg/m³",
            f"Dosis respirada: {formatear_entero(d_abi)} µg  ({formatear_decimal(d_abi / 1000.0, 2)} mg)",
            f"Equilibrio C∞ = {formatear_entero(resumen['c_inf_abierta_ug_m3'])} µg/m³",
        ),
    )
    for tx, ty, col, tit, big, sub1, sub2 in tarjetas:
        ax.add_patch(
            FancyBboxPatch(
                (tx, ty),
                472,
                326,
                boxstyle="round,pad=0,rounding_size=22",
                facecolor="#182034",
                edgecolor=col,
                lw=2.4,
            )
        )
        ax.text(tx + 236, ty + 44, tit, color=col, fontsize=16, fontweight="bold", ha="center", va="center")
        ax.text(tx + 236, ty + 132, big, color=BLANCO, fontsize=34, fontweight="bold", ha="center", va="center")
        ax.text(tx + 236, ty + 216, sub1, color=BLANCO, fontsize=15.5, ha="center", va="center")
        ax.text(tx + 236, ty + 272, sub2, color=GRIS, fontsize=15, ha="center", va="center")

    # Banda destacada de cociente medido y equivalencia en cigarrillos.
    ax.add_patch(
        FancyBboxPatch(
            (56, 720),
            968,
            176,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor="#1E2538",
            edgecolor=ORO,
            lw=2.0,
        )
    )
    ax.text(
        540,
        772,
        f"Cociente medido: {formatear_decimal(coc_c, 2)}× más concentración",
        color=ORO,
        fontsize=28,
        fontweight="bold",
        ha="center",
        va="center",
    )
    ax.text(
        540,
        838,
        f"Dosis inhalada: {formatear_decimal(coc_d, 2)}× mayor con ventana cerrada",
        color=BLANCO,
        fontsize=20,
        ha="center",
        va="center",
    )

    ax.add_patch(
        FancyBboxPatch(
            (56, 922),
            968,
            168,
            boxstyle="round,pad=0,rounding_size=22",
            facecolor="#151C2E",
            edgecolor=BORDE,
            lw=1.8,
        )
    )
    ax.text(
        540,
        978,
        f"1 espiral = {p.cigarrillos_min}–{p.cigarrillos_max} cigarrillos de humo fino (PM₂.₅)",
        color=BLANCO,
        fontsize=22,
        fontweight="bold",
        ha="center",
        va="center",
    )
    ax.text(
        540,
        1038,
        "Fuente: Liu et al., 2003 (Environ. Health Perspect. 111:1454–1460)",
        color=GRIS,
        fontsize=16,
        ha="center",
        va="center",
    )

    # Tarjeta inferior de suscripción (exclusiva de los últimos 3 s).
    ax.add_patch(
        FancyBboxPatch(
            (28, 1146),
            1024,
            682,
            boxstyle="round,pad=0,rounding_size=28",
            facecolor="#170E18",
            edgecolor=ORO,
            lw=2.8,
        )
    )
    ax.add_patch(
        FancyBboxPatch(
            (64, 1180),
            952,
            614,
            boxstyle="round,pad=0,rounding_size=24",
            facecolor="#240A15",
            edgecolor=VINO,
            lw=2.0,
        )
    )
    logo = cargar_logo()
    ax.imshow(logo, extent=(430, 650, 1445, 1225), origin="upper", zorder=5)
    ax.text(
        540,
        1525,
        "Ciencia y tecnología sin humo",
        color=BLANCO,
        fontsize=34,
        fontweight="bold",
        ha="center",
        va="center",
    )
    ax.text(540, 1620, "@reoxlab", color=ORO, fontsize=36, fontweight="bold", ha="center", va="center")
    ax.text(
        540,
        1710,
        "Suscríbete para más simulaciones en Python",
        color=GRIS,
        fontsize=22,
        ha="center",
        va="center",
    )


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

    # Progresión atmosférica en Re menor (Dm - Bb - F - C).
    acordes = (
        (146.83, 220.00, 261.63, 349.23),
        (116.54, 174.61, 233.08, 293.66),
        (174.61, 220.00, 261.63, 349.23),
        (130.81, 196.00, 261.63, 329.63),
    )

    # Pulso melódico suave cada 0,5 s durante todo el vídeo.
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

    # Colchón armónico grave continuo para el tramo de simulación (12-42 s).
    mascara_pad = np.clip((t - 11.5) / 1.5, 0.0, 1.0) * np.clip((43.0 - t) / 1.5, 0.0, 1.0)
    pad = 0.06 * (np.sin(2.0 * np.pi * 73.42 * t) + 0.5 * np.sin(2.0 * np.pi * 110.0 * t)) * mascara_pad
    audio[:, 0] += pad
    audio[:, 1] += pad

    # Fundido de entrada y salida suave para evitar chasquidos.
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

    if t_video < 12.0:
        dibujar_escena_codigo(ax, t_video)
    elif t_video < 42.0:
        dibujar_escena_simulacion(ax, t_video, p, res, particulas, rejilla_x, rejilla_y)
    else:
        dibujar_escena_final(ax, p, resumen)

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
    particulas = precomputar_particulas(res, n_fotogramas=900, max_particulas=650)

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
