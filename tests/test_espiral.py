"""Pruebas físicas, documentales y audiovisuales para espiral-mosquitos-humo."""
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
RUTA_VIDEO = BASE / "video/espiral-mosquitos-humo-9x16-v100.mp4"
RUTA_LOGO = BASE / "assets/logo-v2.png"
FUENTE_SANS = "/usr/share/matplotlib/mpl-data/fonts/ttf/DejaVuSans.ttf"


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

    # Suma local e integral al cuadrado mediante tabla de sumas acumuladas.
    cs1 = np.pad(img, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    cs2 = np.pad(img**2, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    s1 = cs1[th:, tw:] - cs1[:-th, tw:] - cs1[th:, :-tw] + cs1[:-th, :-tw]
    s2 = cs2[th:, tw:] - cs2[:-th, tw:] - cs2[th:, :-tw] + cs2[:-th, :-tw]
    var_local = np.maximum(s2 - (s1**2) / (th * tw), 1e-6)
    ncc = num / (tpl_norm * np.sqrt(var_local))
    return float(np.max(ncc))


def _plantilla_texto(texto: str, tamano_px: int, negrita: bool = False) -> np.ndarray:
    """Genera una máscara en escala de grises independiente para un texto.

    Parámetros:
        texto: Cadena exacta a rasterizar con DejaVuSans.
        tamano_px: Altura nominal en píxeles de la fuente.
        negrita: Usa DejaVuSans-Bold si es True.

    Devuelve:
        Arreglo 2D float64 recortado al rectángulo mínimo del texto.
    """
    ruta_f = (
        "/usr/share/matplotlib/mpl-data/fonts/ttf/DejaVuSans-Bold.ttf"
        if negrita
        else FUENTE_SANS
    )
    fuente = ImageFont.truetype(ruta_f, tamano_px)
    lienzo = Image.new("L", (900, 160), 0)
    dib = ImageDraw.Draw(lienzo)
    dib.text((16, 16), texto, fill=255, font=fuente)
    caja = lienzo.getbbox()
    assert caja is not None
    return np.asarray(lienzo.crop(caja), dtype=np.float64)


def _max_ncc_multiescala(
    region: np.ndarray, texto: str, tamanos: tuple[int, ...], negrita: bool = False
) -> float:
    """Evalúa la correlación máxima de un texto sobre un rango de tamaños.

    Parámetros:
        region: Subimagen 2D de luminancia del fotograma decodificado.
        texto: Cadena buscada en el fotograma.
        tamanos: Tupla de tamaños en píxeles a probar.
        negrita: Indica si el texto buscado es negrita.

    Devuelve:
        Mayor correlación normalizada obtenida entre todos los tamaños.
    """
    mejor = -1.0
    for tam in tamanos:
        tpl = _plantilla_texto(texto, tam, negrita=negrita)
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
    # Caso ideal lambda = 0 exactamente lineal: C(t) = (S/V)*t.
    c_ideal, _ = simular_escenario(res.t_h, p, 0.0)
    assert np.allclose(c_ideal, (p.emision_ug_h / p.volumen_m3) * res.t_h, rtol=1e-7)

    # Caso realista ventana cerrada (lambda = 0,05 h^-1): crecimiento continuo
    # y desviación respecto a la recta secante menor que la tolerancia (6 %).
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
    # Debe haberse estabilizado antes de terminar la noche (t <= 4 h).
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
    """Verifica por análisis de imagen la presencia de logo v2 y 'Simulado con Python'."""
    assert RUTA_VIDEO.is_file()
    logo_ref = np.asarray(
        Image.open(RUTA_LOGO).convert("L").resize((136, 136), Image.Resampling.LANCZOS),
        dtype=np.float64,
    )
    for t_s in (2.0, 18.0, 38.0, 43.5):
        frame = _extraer_fotograma_rgb(RUTA_VIDEO, t_s)
        gris = np.mean(frame, axis=2)

        # Pastilla superior: busca la imagen real de assets/logo-v2.png.
        banda_logo = gris[30:210, 30:210]
        ncc_logo = _correlacion_normalizada_max(banda_logo, logo_ref)
        assert ncc_logo > 0.85, f"Logo v2 no detectado en t={t_s} s (ncc={ncc_logo:.3f})"

        # Pie inferior: busca el rótulo rasterizado 'Simulado con Python'.
        banda_pie = gris[1835:1915, 10:420]
        ncc_pie = _max_ncc_multiescala(banda_pie, "Simulado con Python", (24, 26, 28, 30))
        assert ncc_pie > 0.70, f"Pie no detectado en t={t_s} s (ncc={ncc_pie:.3f})"


def test_tarjeta_suscripcion_solo_ultimos_3_segundos() -> None:
    """Comprueba por imagen que la tarjeta de suscripción aparece solo en 42-45 s."""
    assert RUTA_VIDEO.is_file()
    frases = ("Ciencia y", "tecnología", "sin humo")
    for t_antes in (5.0, 25.0, 41.5):
        frame = _extraer_fotograma_rgb(RUTA_VIDEO, t_antes)
        zona = np.mean(frame[1140:1835, 30:1050], axis=2)
        for frase in frases:
            ncc_f = _max_ncc_multiescala(zona, frase, (45, 47, 49), negrita=True)
            assert ncc_f < 0.50, f"Frase '{frase}' apareció antes en t={t_antes} s"
        ncc_handle = _max_ncc_multiescala(zona, "@reoxlab", (48, 50, 52), negrita=True)
        assert ncc_handle < 0.50, f"@reoxlab apareció antes de tiempo en t={t_antes} s"

    for t_final in (42.5, 44.0):
        frame = _extraer_fotograma_rgb(RUTA_VIDEO, t_final)
        zona = np.mean(frame[1140:1835, 30:1050], axis=2)
        for frase in frases:
            ncc_f = _max_ncc_multiescala(zona, frase, (45, 47, 49), negrita=True)
            assert ncc_f > 0.80, f"Falta '{frase}' en t={t_final} s (ncc={ncc_f:.3f})"
        ncc_handle = _max_ncc_multiescala(zona, "@reoxlab", (48, 50, 52), negrita=True)
        assert ncc_handle > 0.80, f"Falta @reoxlab en t={t_final} s (ncc={ncc_handle:.3f})"


def test_docstrings_en_todas_las_funciones() -> None:
    """Exige comentarios docstring en español en todas las funciones del proyecto."""
    archivos = [BASE / "simulacion.py", BASE / "render.py", Path(__file__)]
    for ruta in archivos:
        arbol = ast.parse(ruta.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                doc = ast.get_docstring(nodo)
                assert doc and len(doc.strip()) >= 20, f"Falta docstring en {ruta.name}:{nodo.name}"
