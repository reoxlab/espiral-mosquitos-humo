# Espiral antimosquitos y humo en un dormitorio · Reox Lab

Simulación física en Python (modelo de caja de balance de masa para $\text{PM}_{2.5}$) que compara una noche completa de 8 horas (22:00 a 06:00) quemando una espiral antimosquitos en un dormitorio con la ventana cerrada frente a la ventana abierta.

Proyecto inspirado en Oddly Cubes (@oddlycubes): [reel original en Instagram (`DgpuxZ1Ts70`)](https://www.instagram.com/reel/DgpuxZ1Ts70/). A diferencia de las cifras sin unidad del vídeo de referencia, aquí todas las magnitudes se obtienen integrando el balance de masa físico en unidades del Sistema Internacional.

## Modelo físico y parámetros

La concentración interior de $\text{PM}_{2.5}$, $C(t)$ en $\mu\text{g/m}^3$, obedece la ecuación diferencial ordinaria:

$$\frac{dC}{dt} = \frac{S}{V} - \lambda C, \qquad C(0) = 0$$

y la dosis inhalada acumulada $D(t)$ en $\mu\text{g}$ satisface $\frac{dD}{dt} = Q_{\text{resp}} C(t)$:

| Parámetro | Símbolo | Valor usado | Justificación |
| --- | --- | --- | --- |
| Volumen del dormitorio | $V$ | $30{,}0\,\text{m}^3$ | Habitación estándar de $3{,}0 \times 4{,}0 \times 2{,}5\,\text{m}$ |
| Tasa de emisión de la espiral | $S$ | $60\,000\,\mu\text{g/h}$ ($60\,\text{mg/h}$) | Rango experimental de $51\text{–}89\,\text{mg/h}$ (Liu et al., 2003) |
| Renovación (ventana cerrada) | $\lambda_{\text{cerrada}}$ | $0{,}05\,\text{h}^{-1}$ | Infiltración natural mínima con puerta y ventana cerradas |
| Renovación (ventana abierta) | $\lambda_{\text{abierta}}$ | $1{,}00\,\text{h}^{-1}$ | Ventilación natural nocturna por una ventana abierta |
| Tasa de respiración en reposo | $Q_{\text{resp}}$ | $0{,}36\,\text{m}^3/\text{h}$ ($6{,}0\,\text{L/min}$) | Volumen minuto típico de un adulto dormido |
| Duración de la noche | $T$ | $8{,}0\,\text{h}$ | De 22:00 a 06:00 |

## Resultados medidos (sin ajustar parámetros)

- **Ventana cerrada ($\lambda = 0{,}05\,\text{h}^{-1}$):** concentración final medida de **$13\,187{,}20\,\mu\text{g/m}^3$** (crecimiento casi lineal; desviación máxima respecto a la secante de $4{,}99\,\%$) y dosis respirada acumulada de **$20\,252{,}17\,\mu\text{g}$** ($20{,}25\,\text{mg}$).
- **Ventana abierta ($\lambda = 1{,}00\,\text{h}^{-1}$):** concentración final medida de **$1\,999{,}33\,\mu\text{g/m}^3$**, estabilizada a $0{,}034\,\%$ del equilibrio teórico $C_\infty = S / (V\lambda) = 2\,000{,}00\,\mu\text{g/m}^3$, con dosis respirada de **$5\,040{,}24\,\mu\text{g}$** ($5{,}04\,\text{mg}$).
- **Cociente medido (cerrada / abierta):** **$6{,}60\times$** en concentración final y **$4{,}02\times$** en dosis respirada.
- **Equivalencia de referencia:** 1 espiral antimosquitos equivale a **$75\text{–}137$ cigarrillos** de humo fino ($\text{PM}_{2.5}$) según Liu et al. (2003).

## Motor gráfico, reproducción y pruebas

Se eligió **Matplotlib** (`FigureCanvasAgg`, 1080×1920 a 30 fps) como librería gráfica y **NumPy + SciPy (`solve_ivp`)** para la integración del balance de masa.

```sh
python3 -m pip install -r requirements.txt
python3 render.py
python3 -m pytest -v
```

- Vídeo generado (v1.1.0): [entrega/espiral-mosquitos-humo-9x16-v110.mp4](entrega/espiral-mosquitos-humo-9x16-v110.mp4) (45,0 s, 1080×1920, 30 fps; gancho directo en t=0, núcleo técnico en 20–24 s, veredicto en 36–42 s y tarjeta final vino `#80001E` en 42–45 s)
- Texto de publicación sugerido: [docs/publicacion.md](docs/publicacion.md)
- Grafo local del código: `graphify-out/graph.json` (generado con Graphify, ignorado en Git)

## Créditos y licencia sonora

- **Inspiración:** inspirado en Oddly Cubes (@oddlycubes) — [Instagram Reel `DgpuxZ1Ts70`](https://www.instagram.com/reel/DgpuxZ1Ts70/).
- **Fuente científica única:** Liu, W., Zhang, J., Hashim, J. H., Jalaludin, J., Hashim, Z., & Goldstein, B. D. (2003). *Mosquito Coil Emissions and Health Implications*. Environmental Health Perspectives, 111(12), 1454–1460.
- **Audio:** pista sintetizada íntegramente en Python mediante síntesis aditiva senoidal en `render.py` (`generar_musica_cc0`), dedicada al dominio público bajo **CC0 1.0 Universal**.
