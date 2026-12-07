"""Modelo físico de balance de masa para humo PM2.5 de espiral antimosquitos."""
from dataclasses import dataclass
import numpy as np
from scipy.integrate import solve_ivp


@dataclass(frozen=True)
class ParametrosHabitacion:
    """Parámetros físicos documentados del dormitorio y la espiral.

    Atributos:
        volumen_m3: Volumen interior del dormitorio (3,0 x 4,0 x 2,5 m).
        emision_ug_h: Tasa de emisión de PM2.5 de la espiral (Liu et al., 2003).
        lambda_cerrada_h: Renovación por infiltración con ventana cerrada (1/h).
        lambda_abierta_h: Renovación por ventilación con ventana abierta (1/h).
        respiracion_m3_h: Ventilación minuto en reposo nocturno (6,0 L/min).
        duracion_h: Duración total de la noche simulada (22:00 a 06:00).
        cigarrillos_min: Límite inferior equivalente de 1 espiral (Liu, 2003).
        cigarrillos_max: Límite superior equivalente de 1 espiral (Liu, 2003).
    """

    volumen_m3: float = 30.0
    emision_ug_h: float = 60000.0
    lambda_cerrada_h: float = 0.05
    lambda_abierta_h: float = 1.00
    respiracion_m3_h: float = 0.36
    duracion_h: float = 8.0
    cigarrillos_min: int = 75
    cigarrillos_max: int = 137


@dataclass(frozen=True)
class ResultadoNoche:
    """Series temporales y mediciones finales de ambos escenarios nocturnos.

    Atributos:
        t_h: Vector de tiempo simulado en horas desde 0,0 hasta duracion_h.
        c_cerrada: Concentración de PM2.5 con ventana cerrada (ug/m^3).
        c_abierta: Concentración de PM2.5 con ventana abierta (ug/m^3).
        d_cerrada: Dosis inhalada acumulada con ventana cerrada (ug).
        d_abierta: Dosis inhalada acumulada con ventana abierta (ug).
        c_inf_abierta: Concentración de equilibrio teórico abierto (ug/m^3).
    """

    t_h: np.ndarray
    c_cerrada: np.ndarray
    c_abierta: np.ndarray
    d_cerrada: np.ndarray
    d_abierta: np.ndarray
    c_inf_abierta: float


def concentracion_equilibrio(
    p: ParametrosHabitacion, tasa_renovacion_h: float
) -> float:
    """Calcula la concentración estacionaria C_inf = S / (V * lambda).

    Parámetros:
        p: Parámetros físicos del dormitorio y la espiral.
        tasa_renovacion_h: Tasa de renovación de aire lambda en 1/h.

    Devuelve:
        Concentración límite en ug/m^3 (infinito si lambda == 0).
    """
    if tasa_renovacion_h <= 0.0:
        return float("inf")
    return p.emision_ug_h / (p.volumen_m3 * tasa_renovacion_h)


def concentracion_analitica(
    t_h: np.ndarray, p: ParametrosHabitacion, tasa_renovacion_h: float
) -> np.ndarray:
    """Evalúa la solución analítica exacta del balance de masa con C(0) = 0.

    Parámetros:
        t_h: Tiempos en horas donde evaluar la concentración.
        p: Parámetros físicos del dormitorio y la espiral.
        tasa_renovacion_h: Tasa de renovación de aire lambda en 1/h.

    Devuelve:
        Arreglo con la concentración analítica en ug/m^3.
    """
    t_arr = np.asarray(t_h, dtype=float)
    tasa_fuente = p.emision_ug_h / p.volumen_m3
    if np.isclose(tasa_renovacion_h, 0.0):
        return tasa_fuente * t_arr
    c_inf = concentracion_equilibrio(p, tasa_renovacion_h)
    return c_inf * (1.0 - np.exp(-tasa_renovacion_h * t_arr))


def simular_escenario(
    t_h: np.ndarray, p: ParametrosHabitacion, tasa_renovacion_h: float
) -> tuple[np.ndarray, np.ndarray]:
    """Integra numéricamente dC/dt = S/V - lambda*C y la dosis dD/dt = Q*C.

    Parámetros:
        t_h: Tiempos crecientes en horas desde 0 hasta duracion_h.
        p: Parámetros físicos del dormitorio y la espiral.
        tasa_renovacion_h: Tasa de renovación de aire lambda en 1/h.

    Devuelve:
        Tupla (concentracion_ug_m3, dosis_ug) evaluada en cada instante t_h.

    Notas:
        Se integra el sistema acoplado con RK45 y tolerancia estricta para
        garantizar precisión frente a la solución exponencial y la integral.
    """
    t_arr = np.asarray(t_h, dtype=float)
    tasa_fuente = p.emision_ug_h / p.volumen_m3

    def edo(_t: float, estado: np.ndarray) -> list[float]:
        """Calcula las derivadas [dC/dt, dD/dt] del modelo de caja."""
        conc = estado[0]
        dc_dt = tasa_fuente - tasa_renovacion_h * conc
        dd_dt = p.respiracion_m3_h * conc
        return [dc_dt, dd_dt]

    sol = solve_ivp(
        edo,
        (float(t_arr[0]), float(t_arr[-1])),
        [0.0, 0.0],
        t_eval=t_arr,
        method="RK45",
        rtol=1e-9,
        atol=1e-9,
    )
    if not sol.success:
        raise RuntimeError(f"Fallo al integrar el modelo: {sol.message}")
    return sol.y[0], sol.y[1]


def simular_noche(
    p: ParametrosHabitacion | None = None, puntos: int = 961
) -> ResultadoNoche:
    """Simula la noche completa (8 h) con ventana cerrada y ventana abierta.

    Parámetros:
        p: Parámetros físicos opcionales; usa valores nominales si es None.
        puntos: Número de instantes equiespaciados de 0 a duracion_h.

    Devuelve:
        Objeto ResultadoNoche con series de concentración, dosis y equilibrio.
    """
    params = p or ParametrosHabitacion()
    t_h = np.linspace(0.0, params.duracion_h, puntos)
    c_cer, d_cer = simular_escenario(t_h, params, params.lambda_cerrada_h)
    c_abi, d_abi = simular_escenario(t_h, params, params.lambda_abierta_h)
    c_inf = concentracion_equilibrio(params, params.lambda_abierta_h)
    return ResultadoNoche(
        t_h=t_h,
        c_cerrada=c_cer,
        c_abierta=c_abi,
        d_cerrada=d_cer,
        d_abierta=d_abi,
        c_inf_abierta=c_inf,
    )


def equivalencia_cigarrillos(
    t_h: float, p: ParametrosHabitacion
) -> tuple[float, float]:
    """Calcula el rango de cigarrillos equivalentes emitido hasta t_h.

    Parámetros:
        t_h: Tiempo transcurrido desde el encendido en horas.
        p: Parámetros físicos que contienen el rango de Liu et al. (2003).

    Devuelve:
        Tupla (min_cig, max_cig) escalada linealmente con la espiral quemada.
    """
    fraccion = float(np.clip(t_h / p.duracion_h, 0.0, 1.0))
    return (fraccion * p.cigarrillos_min, fraccion * p.cigarrillos_max)


def medir_resumen(
    res: ResultadoNoche, p: ParametrosHabitacion
) -> dict[str, float]:
    """Calcula las métricas medidas reales de la simulación nocturna.

    Parámetros:
        res: Resultados completos devueltos por simular_noche.
        p: Parámetros físicos empleados en la simulación.

    Devuelve:
        Diccionario con concentraciones finales, cociente, dosis y desvíos.
    """
    c_cer_fin = float(res.c_cerrada[-1])
    c_abi_fin = float(res.c_abierta[-1])
    d_cer_fin = float(res.d_cerrada[-1])
    d_abi_fin = float(res.d_abierta[-1])
    recta_secante = c_cer_fin * (res.t_h / p.duracion_h)
    desvio_lin = float(np.max(np.abs(res.c_cerrada - recta_secante)) / c_cer_fin)
    error_eq = abs(c_abi_fin - res.c_inf_abierta) / res.c_inf_abierta
    return {
        "c_cerrada_final_ug_m3": c_cer_fin,
        "c_abierta_final_ug_m3": c_abi_fin,
        "c_inf_abierta_ug_m3": res.c_inf_abierta,
        "cociente_concentracion": c_cer_fin / c_abi_fin,
        "dosis_cerrada_ug": d_cer_fin,
        "dosis_abierta_ug": d_abi_fin,
        "cociente_dosis": d_cer_fin / d_abi_fin,
        "desvio_linealidad_cerrada": desvio_lin,
        "error_equilibrio_abierta": error_eq,
    }
