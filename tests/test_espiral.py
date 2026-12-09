"""Pruebas físicas, documentales y audiovisuales para espiral-mosquitos-humo v1.1.0."""
import ast
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import pytest

from simulacion import (
    ParametrosHabitacion,
    concentracion_analitica,
    concentracion_equilibrio,
    equivalencia_cigarrillos,
    medir_resumen,
    simular_escenario,
    simular_noche,
)

BASE = Path(__file__).resolve().parents[1]
RUTA_VIDEO = BASE / "entrega/espiral-mosquitos-humo-9x16-v110.mp4"
RUTA_LOGO = BASE / "assets/logo-v2.png"
FUENTE_SANS = "/usr/share/matplotlib/mpl-data/fonts/ttf/DejaVuSans.ttf"
FUENTE_SANS_BOLD = "/usr/share/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf"
FUENTE_MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def _extraer_fotograma_rgb(ruta_video: Path, instante_s: float) -> np.ndarray:
    """Extrae un fotograma RGB exacto del MP4 usando FFmpeg.

    Parámetros:
        ruta_video: Ruta al archivo MP4 codificado.
        instante_s: Tiempo del fotograma a decodificar en segundos.

    Devuelve:
        Arreglo uint8 (1920, 1080, 3) con el fotograma decodificado.
    """
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{instante_s:.3f}",
        "-i",
        str(ruta_video),
        "-frames:v",
        "1",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    crudo = subprocess.check_output(cmd)
    arr = np.frombuffer(crudo, dtype=np.uint8)
    return arr.reshape((1920, 1080, 3))


def _correlacion_normalizada_max(
    region: np.ndarray, plantilla: np.ndarray
) -> float:
    """Calcula la correlación cruzada normalizada máxima vía FFT en 2D.

    Parámetros:
        region: Arreglo 2D en escala de grises donde buscar.
        plantilla: Arreglo 2D más pequeño que actúa como patrón de búsqueda.

    Devuelve:
        Valor máximo del coeficiente de correlación de Pearson en [-1, 1].
    """
    img = region.astype(np.float64)
    tpl = plantilla.astype(np.float64)
    tpl_zm = tpl - np.mean(tpl)
    tpl_norm = np.sqrt(np.sum(tpl_zm**2))
    if tpl_norm < 1e-9:
        return 0.0

    th, tw = tpl.shape
    ih, iw = img.shape
    fh = int(2 ** np.ceil(np.log2(ih + th)))
    fw = int(2 ** np.ceil(np.log2(iw + tw)))

    num = np.fft.irfft2(
        np.fft.rfft2(img, (fh, fw)) * np.conj(np.fft.rfft2(tpl_zm, (fh, fw))),
        (fh, fw),
    )[: ih - th + 1, : iw - tw + 1]

    cs1 = np.pad(img, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    cs2 = np.pad(img**2, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    s1 = cs1[th:, tw:] - cs1[:-th, tw:] - cs1[th:, :-tw] + cs1[:-th, :-tw]
    s2 = cs2[th:, tw:] - cs2[:-th, tw:] - cs2[th:, :-tw] + cs2[:-th, :-tw]
    var_local = np.maximum(s2 - (s1**2) / (th * tw), 1e-6)
    ncc = num / (tpl_norm * np.sqrt(var_local))
    return float(np.max(ncc))


def _plantilla_texto(
    texto: str, tamano_px: int, negrita: bool = False, mono: bool = False
) -> np.ndarray:
    """Genera una máscara en escala de grises independiente para un texto.

    Parámetros:
        texto: Cadena exacta a rasterizar con DejaVuSans o DejaVuSansMono.
        tamano_px: Altura nominal en píxeles de la fuente.
        negrita: Usa DejaVuSans-Bold si es True y mono es False.
        mono: Usa DejaVuSansMono si es True.

    Devuelve:
        Arreglo 2D float64 recortado al rectángulo mínimo del texto.
    """
    if mono:
        ruta_f = FUENTE_MONO
    elif negrita:
        ruta_f = FUENTE_SANS_BOLD
    else:
        ruta_f = FUENTE_SANS
    fuente = ImageFont.truetype(ruta_f, tamano_px)
    lienzo = Image.new("L", (1000, 180), 0)
    dib = ImageDraw.Draw(lienzo)
    dib.text((16, 16), texto, fill=255, font=fuente)
    caja = lienzo.getbbox()
    assert caja is not None
    return np.asarray(lienzo.crop(caja), dtype=np.float64)


def _max_ncc_multiescala(
    region: np.ndarray,
    texto: str,
    tamanos: tuple[int, ...],
    negrita: bool = False,
    mono: bool = False,
) -> float:
    """Evalúa la correlación máxima de un texto sobre un rango de tamaños.

    Parámetros:
        region: Subimagen 2D de luminancia del fotograma decodificado.
        texto: Cadena buscada en el fotograma.
        tamanos: Tupla de tamaños en píxeles a probar.
        negrita: Indica si el texto buscado es negrita.
        mono: Indica si el texto buscado usa fuente monoespaciada.

    Devuelve:
        Mayor correlación normalizada obtenida entre todos los tamaños.
    """
    mejor = -1.0
    for tam in tamanos:
        tpl = _plantilla_texto(texto, tam, negrita=negrita, mono=mono)
        if tpl.shape[0] < region.shape[0] and tpl.shape[1] < region.shape[1]:
            mejor = max(mejor, _correlacion_normalizada_max(region, tpl))
    return mejor


@pytest.fixture(scope="module")
def simulacion_nominal() -> tuple[ParametrosHabitacion, object, dict[str, float]]:
    """Ejecuta una vez la simulación nominal y devuelve parámetros y medidas.

    Devuelve:
        Tupla (ParametrosHabitacion, ResultadoNoche, dict_resumen).
    """
    p = ParametrosHabitacion()
    res = simular_noche(p)
    resumen = medir_resumen(res, p)
    return p, res, resumen


def test_modelo_cerrada_casi_lineal(simulacion_nominal) -> None:
    """Verifica que con lambda ≈ 0 la concentración crece casi linealmente."""
    p, res, resumen = simulacion_nominal
    c_ideal, _ = simular_escenario(res.t_h, p, 0.0)
    assert np.allclose(c_ideal, (p.emision_ug_h / p.volumen_m3) * res.t_h, rtol=1e-7)

    assert np.all(np.diff(res.c_cerrada) > 0.0)
    assert resumen["desvio_linealidad_cerrada"] < 0.06
    c_analitica = concentracion_analitica(res.t_h, p, p.lambda_cerrada_h)
    assert np.allclose(res.c_cerrada, c_analitica, rtol=1e-7, atol=1e-6)


def test_modelo_abierta_tiende_equilibrio(simulacion_nominal) -> None:
    """Verifica que con lambda > 0 el cuarto abierto se estabiliza en 5 % de C_inf."""
    p, res, resumen = simulacion_nominal
    c_inf = concentracion_equilibrio(p, p.lambda_abierta_h)
    assert np.isclose(c_inf, p.emision_ug_h / (p.volumen_m3 * p.lambda_abierta_h))
    assert resumen["error_equilibrio_abierta"] < 0.05
    assert res.c_abierta[-1] <= c_inf + 1e-6
    idx_mitad = len(res.t_h) // 2
    assert abs(res.c_abierta[idx_mitad] - c_inf) / c_inf < 0.05


def test_cociente_cerrada_abierta_medido(simulacion_nominal) -> None:
    """Verifica que el cociente final cerrado/abierto medido es mayor que 1."""
    p, res, resumen = simulacion_nominal
    cociente = float(res.c_cerrada[-1] / res.c_abierta[-1])
    assert cociente > 1.0
    assert resumen["cociente_concentracion"] == pytest.approx(cociente, rel=1e-9)
    cig_min, cig_max = equivalencia_cigarrillos(p.duracion_h, p)
    assert (cig_min, cig_max) == (75.0, 137.0)


def test_dosis_respirada_cerrada_mayor(simulacion_nominal) -> None:
    """Verifica que la dosis inhalada cerrada supera a la abierta y cuadra con integral."""
    p, res, resumen = simulacion_nominal
    assert resumen["dosis_cerrada_ug"] > resumen["dosis_abierta_ug"] > 0.0
    integral_cer = np.trapezoid(res.c_cerrada, res.t_h) * p.respiracion_m3_h
    integral_abi = np.trapezoid(res.c_abierta, res.t_h) * p.respiracion_m3_h
    assert resumen["dosis_cerrada_ug"] == pytest.approx(integral_cer, rel=1e-4)
    assert resumen["dosis_abierta_ug"] == pytest.approx(integral_abi, rel=1e-4)


def test_video_propiedades_y_audio() -> None:
    """Comprueba existencia, 45,0 s, 1080x1920, 30 fps y audio real no mudo."""
    assert RUTA_VIDEO.is_file(), f"No existe el vídeo en {RUTA_VIDEO}"
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_format",
                "-of",
                "json",
                str(RUTA_VIDEO),
            ]
        )
    )
    streams_v = [s for s in info["streams"] if s["codec_type"] == "video"]
    streams_a = [s for s in info["streams"] if s["codec_type"] == "audio"]
    assert len(streams_v) == 1 and len(streams_a) == 1
    sv, sa = streams_v[0], streams_a[0]
    assert (sv["width"], sv["height"], sv["r_frame_rate"]) == (1080, 1920, "30/1")
    assert int(sv["nb_frames"]) == 1350
    assert float(info["format"]["duration"]) == pytest.approx(45.0, abs=0.05)
    assert float(sa["duration"]) == pytest.approx(45.0, abs=0.08)

    pcm = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(RUTA_VIDEO),
            "-map",
            "0:a:0",
            "-f",
            "s16le",
            "-",
        ]
    )
    muestras = np.frombuffer(pcm, dtype="<i2").astype(np.float64)
    rms = float(np.sqrt(np.mean(muestras**2)))
    pico = float(np.max(np.abs(muestras)))
    assert rms > 300.0 and pico > 1000.0


def test_simulado_con_python_y_logo_por_imagen() -> None:
    """Verifica logo v2 en cabecera y pastilla 'Simulado con Python' bajo cabecera (no pie)."""
    assert RUTA_VIDEO.is_file()
    logo_ref = np.asarray(
        Image.open(RUTA_LOGO).convert("L").resize((88, 88), Image.Resampling.LANCZOS),
        dtype=np.float64,
    )
    for t_s in (0.0, 2.0, 15.0, 22.0, 39.0):
        frame = _extraer_fotograma_rgb(RUTA_VIDEO, t_s)
        gris = np.mean(frame, axis=2)

        # Cabecera: busca el gráfico real de assets/logo-v2.png.
        banda_logo = gris[15:125, 25:145]
        ncc_logo = _correlacion_normalizada_max(banda_logo, logo_ref)
        assert ncc_logo > 0.85, f"Logo v2 no detectado en t={t_s} s (ncc={ncc_logo:.3f})"

        # Pastilla bajo la cabecera (y ≈ 130-200): debe contener 'Simulado con Python'.
        banda_pastilla = gris[128:202, 20:420]
        ncc_pastilla = _max_ncc_multiescala(
            banda_pastilla, "Simulado con Python", (19, 21, 22, 24), negrita=True
        )
        assert ncc_pastilla > 0.70, f"Pastilla ausente bajo cabecera en t={t_s} s (ncc={ncc_pastilla:.3f})"

        # Pie inferior: NUNCA debe aparecer 'Simulado con Python' en el pie.
        banda_pie = gris[1830:1915, 10:1070]
        ncc_pie = _max_ncc_multiescala(banda_pie, "Simulado con Python", (19, 21, 24, 28))
        assert ncc_pie < 0.50, f"Apareció texto en el pie en t={t_s} s (ncc={ncc_pie:.3f})"


def test_primer_fotograma_simulacion_y_nucleo_tecnico() -> None:
    """Verifica simulación viva desde t=0 (sin panel de código), código en 20-24 s y veredicto."""
    assert RUTA_VIDEO.is_file()
    frame0 = _extraer_fotograma_rgb(RUTA_VIDEO, 0.0)
    frame1 = _extraer_fotograma_rgb(RUTA_VIDEO, 1.5)
    gris0 = np.mean(frame0, axis=2)

    # El fotograma 0 muestra ambos dormitorios (no el panel de código inicial).
    ncc_cerrada = _max_ncc_multiescala(gris0[280:360, 30:360], "VENTANA CERRADA", (20, 22, 24), negrita=True)
    ncc_abierta = _max_ncc_multiescala(gris0[880:960, 30:360], "VENTANA ABIERTA", (20, 22, 24), negrita=True)
    assert ncc_cerrada > 0.70, f"Falta 'VENTANA CERRADA' en t=0 (ncc={ncc_cerrada:.3f})"
    assert ncc_abierta > 0.70, f"Falta 'VENTANA ABIERTA' en t=0 (ncc={ncc_abierta:.3f})"

    # Hay movimiento de partículas/humo entre t=0 y t=1,5 s dentro de los dormitorios.
    delta_cuartos = float(np.mean(np.abs(frame1[360:860, 40:1040].astype(np.float32) - frame0[360:860, 40:1040].astype(np.float32))))
    assert delta_cuartos > 0.2, f"Sin movimiento visible en los dormitorios (delta={delta_cuartos:.3f})"

    # Núcleo técnico (t=22 s): fragmento fijo de código real en letra grande.
    frame_nuc = _extraer_fotograma_rgb(RUTA_VIDEO, 22.0)
    gris_nuc = np.mean(frame_nuc, axis=2)
    ncc_titulo = _max_ncc_multiescala(
        gris_nuc[670:745, 50:1020], "simulacion.py", (22, 24, 26, 28), negrita=True
    )
    ncc_codigo_1 = _max_ncc_multiescala(
        gris_nuc[740:980, 100:990], "tasa_renovacion_h", (24, 26, 28), mono=True
    )
    ncc_codigo_2 = _max_ncc_multiescala(
        gris_nuc[740:980, 100:990], "respiracion_m3_h", (24, 26, 28), mono=True
    )
    assert ncc_titulo > 0.85, f"Falta cabecera de simulacion.py en t=22 s (ncc={ncc_titulo:.3f})"
    assert ncc_codigo_1 > 0.85, f"Falta tasa_renovacion_h en t=22 s (ncc={ncc_codigo_1:.3f})"
    assert ncc_codigo_2 > 0.85, f"Falta respiracion_m3_h en t=22 s (ncc={ncc_codigo_2:.3f})"

    # Veredicto (t=39 s): muestra cifras finales medidas sin tarjeta de suscripción.
    frame_ver = _extraer_fotograma_rgb(RUTA_VIDEO, 39.0)
    gris_ver = np.mean(frame_ver, axis=2)
    ncc_13187 = _max_ncc_multiescala(gris_ver[340:560, 60:520], "13 187", (44, 46, 48, 50), negrita=True)
    assert ncc_13187 > 0.75, f"Falta '13 187' en veredicto t=39 s (ncc={ncc_13187:.3f})"


def test_tarjeta_suscripcion_solo_ultimos_3_segundos() -> None:
    """Comprueba que la tarjeta única vino #80001E aparece solo en 42-45 s."""
    assert RUTA_VIDEO.is_file()
    frases = ("¡Suscríbete!", "Ciencia y tecnología", "sin humo", "@reoxlab")

    for t_antes in (0.5, 22.0, 39.0, 41.5):
        frame = _extraer_fotograma_rgb(RUTA_VIDEO, t_antes)
        zona = np.mean(frame[500:1400, 60:1020], axis=2)
        for frase in frases:
            ncc_f = _max_ncc_multiescala(zona, frase, (52, 58, 62, 68), negrita=True)
            assert ncc_f < 0.50, f"'{frase}' apareció antes de 42 s en t={t_antes} s"
        mediana_borde = np.median(frame[20:180, 920:1060], axis=(0, 1))
        assert not np.allclose(mediana_borde, [128, 0, 30], atol=15), (
            f"Fondo vino presente antes de 42 s en t={t_antes} s"
        )

    for t_final in (42.5, 43.5, 44.5):
        frame = _extraer_fotograma_rgb(RUTA_VIDEO, t_final)
        mediana_borde = np.median(frame[20:180, 920:1060], axis=(0, 1))
        assert np.allclose(mediana_borde, [128, 0, 30], atol=10), (
            f"Fondo vino #80001E esperado en t={t_final} s, obtenido {mediana_borde}"
        )
        zona = np.mean(frame[550:1350, 80:1000], axis=2)
        for frase in frases:
            ncc_f = _max_ncc_multiescala(zona, frase, (50, 54, 60, 64, 68), negrita=True)
            assert ncc_f > 0.78, f"Falta '{frase}' en tarjeta final t={t_final} s (ncc={ncc_f:.3f})"


def test_docstrings_en_todas_las_funciones() -> None:
    """Exige comentarios docstring en español en todas las funciones del proyecto."""
    archivos = [BASE / "simulacion.py", BASE / "render.py", Path(__file__)]
    for ruta in archivos:
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                doc = ast.get_docstring(nodo)
                assert doc and len(doc.strip()) >= 20, f"Falta docstring en {ruta.name}:{nodo.name}"
