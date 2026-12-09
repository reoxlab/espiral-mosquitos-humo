# SPEC — espiral-mosquitos-humo v1.1.0 (RE-RENDER, esqueleto maestro)

## Contexto

Re-render de `espiral-mosquitos-humo` v1.0.0 a v1.1.0. La v1.0.0 NO
cumple el esqueleto maestro (guía de marca §2.3). Triaje de la v1.0.0
(fotogramas leídos t=0, t=22, t=39, t=43,5 en la VM, 45,000000 s,
1080×1920, 30 fps, h264 + AAC, md5 b62ad30480ed40f571ce2e2e9ca30571):

- **Panel de código completo 0–12 s al inicio** (simulacion.py, 204
  líneas, desplazamiento pasivo): viola la regla 2026-12-07 — ningún
  vídeo abre con el panel de código. El gancho debe ser el fenómeno
  en movimiento desde el fotograma 0.
- **Cabecera CONFORME**: gráfico del logo v2 circuito dorado junto a
  «REOX LAB» desde t=0, pregunta «¿Duermes con una espiral
  antimosquitos encendida?» y subtítulo «Ventana cerrada vs ventana
  abierta». Se conserva.
- **Pastilla «Simulado con Python» en el pie** (y ≈ 1870, bajo la UI
  de las apps) en t=0, t=22 y t=39: ahora en pastilla bajo la
  cabecera (y ≈ 130–200).
- **Sin fragmento de código a mitad del vídeo**: t=22 es simulación
  pura, sin código. El núcleo técnico 20–24 s debe llevar 1–6 líneas
  reales del código, fijas, letra grande.
- **Veredicto y tarjeta final comparten el mismo fotograma** (t=43,5:
  resultados medidos arriba y tarjeta de suscripción abajo en el
  mismo cuadro): el veredicto es 36–42 s y la tarjeta final es solo
  42–45 s, a pantalla completa, diseño vino único. Ahora separados.
- **Tarjeta final no es el diseño único**: caja vino sobre fondo
  oscuro, lema en blanco y «Suscríbete para más simulaciones en
  Python» sin «¡Suscríbete!» dorado como titular. Ahora fondo vino
  `#80001E` a pantalla completa, «¡Suscríbete!» en dorado, lema
  «Ciencia y tecnología sin humo» en blanco, `@reoxlab` en dorado.
- **Simulación y números CONFORMES** (t=22: cerrada 4 826 µg/m³,
  respirado 2 282 µg; abierta 1 847 µg/m³, respirado 1 186 µg;
  t=39: cerrada 12 410 µg/m³, abierta 1 999 µg/m³, cociente 6,21×
  en curso; t=43,5: finales 13 187 / 1 999 µg/m³, cociente 6,60×,
  dosis 4,02×). Los números medidos NO cambian.
- **Sin leyenda de crédito al autor original** en los fotogramas
  (no aparece Oddly Cubes / @oddlycubes en el vídeo): conforme.
  La mención «Liu et al., 2003» en pantalla es una fuente
  científica, no una leyenda de crédito al autor del reel; se
  conserva en el vídeo (ver nota sobre el texto, abajo).
- **Música**: el pie de t=43,5 dice «Música CC0 1.0». Verificar en
  el repo que la pista es propia CC0 1.0 sintetizada; si no lo es,
  sustituirla por música propia CC0 (variante ambiente armónico
  suave) y documentarla.
- **Duración 45,0 s**: ya correcta, se mantiene exacta.

Los números medidos NO cambian. El texto de publicación se conserva
tal cual (pendientes de decisión del coordinador, NO quitar nada
unilateralmente — ver «Pendientes de decisión» abajo).
**Publica lun 1 feb 2027 19:00 CST en las 5 redes.**

Repo: `/home/rixuko/espiral-mosquitos-humo` (rama `dev`, remoto
`origin` Gitea `fpena/espiral-mosquitos-humo`). Entorno Skynet: venv
`/home/rixuko/venvs/reoxlab-render`. Logo v2:
`/home/rixuko/logo-v2.png`.

## Entrega

- Vídeo: `entrega/espiral-mosquitos-humo-9x16-v110.mp4`, **45,0 s
  exactos**, 1080×1920, 30 fps, h264, **con pista de audio real**
  (música propia CC0, sin voz genérica, sin narración).
- Español en pantalla, **una cifra por plano**, coma decimal.
- Sin leyenda de crédito al autor original en el vídeo.
- Toda función nueva o tocada lleva comentario/docstring en español.
- Tests en verde (pytest del proyecto).
- Commit en `dev` + push a `origin/dev`. Informe con HEAD, tests,
  md5 del vídeo y números medidos.

## Esqueleto maestro (45 s, guía §2.3)

Capas fijas: logo v2 (gráfico, no solo texto) en cabecera desde el
fotograma 0 junto a `REOX LAB`; pastilla «Simulado con Python» bajo
la cabecera (y ≈ 130–200, NUNCA en el pie); simulación a cuadro
completo 9:16, paneles grandes sin aire vacío; música propia CC0;
zonas seguras libres.

1. **0–3 s — Gancho:** los dos dormitorios YA en movimiento desde
   el fotograma 0 (humo de partículas naciendo en la espiral y
   subiendo, reloj simulado avanzando desde las 22:00), con la
   pregunta en grande encima (1 línea): «¿Duermes con una espiral
   antimosquitos encendida?». Cero código. Nada de panel de código
   al inicio.
2. **3–10 s — Referencia:** se señalan los dos dormitorios
   idénticos y la condición que se va a variar (ventana cerrada
   arriba en rojo, ventana abierta abajo en verde); una cifra por
   plano (concentración inicial 0 µg/m³, noche de 8,0 h).
3. **10–20 s — Cambio:** la noche avanza (reloj 22:00 → ~00:30);
   el panel cerrado acumula humo y el abierto se mantiene tenue;
   contadores en vivo con coma decimal.
4. **20–24 s — Núcleo técnico:** sobre la simulación, fragmento
   FIJO de 1–6 líneas clave del código real, letra grande, sin
   recortar. Usar líneas reales del modelo, p. ej. la ecuación de
   balance de masa `dC/dt = S/V − λ·C` y su paso temporal
   (solve_ivp / actualización de C y de la dosis). El archivo
   completo queda en el repo y enlazado en la descripción.
5. **24–36 s — Contraste:** los dos paneles con la misma escala;
   el cerrado sigue subiendo casi lineal y el abierto se estabiliza
   cerca del equilibrio C∞ = 2 000 µg/m³; se señala dónde divergen
   (cociente en vivo).
6. **36–42 s — Veredicto:** se responde la pregunta inicial con
   los números medidos: cerrada 13 187 µg/m³, abierta 1 999 µg/m³,
   cociente 6,60× más concentración, dosis inhalada 4,02× mayor
   (20 252 µg / 20,25 mg frente a 5 040 µg / 5,04 mg). Una cifra
   principal por plano, con su contexto (instantáneo durante la
   simulación, final medido en el veredicto). La equivalencia
   «1 espiral = 75–137 cigarrillos de humo fino (PM₂.₅), Liu et
   al., 2003» va en el veredicto como fuente científica, como en
   la v1.0.0.
7. **42–45 s — Tarjeta final (3 s, diseño único):** fondo vino
   `#80001E` a pantalla completa, «¡Suscríbete!» en dorado, lema
   «Ciencia y tecnología sin humo» en blanco, `@reoxlab` en
   dorado. Solo al final; el veredicto ya terminó.

## Números (NO cambian; medidos en la corrida)

- Dormitorio V = 30 m³ (3,0 × 4,0 × 2,5 m); emisión de la espiral
  S = 60 mg/h (60 000 µg/h); noche simulada 8,0 h (22:00–06:00);
  respiración 6,0 L/min (0,36 m³/h).
- Ventana cerrada: λ = 0,05 h⁻¹ → concentración final
  **13 187 µg/m³**, dosis respirada **20 252 µg (20,25 mg)**;
  sigue subiendo al amanecer.
- Ventana abierta: λ = 1,00 h⁻¹ → equilibrio C∞ = 2 000 µg/m³,
  concentración final **1 999 µg/m³**, dosis respirada
  **5 040 µg (5,04 mg)**.
- Cociente medido: **6,60×** más concentración y **4,02×** más
  dosis inhalada con la ventana cerrada.
- Equivalencia (fuente, no medida nuestra): 1 espiral = 75–137
  cigarrillos de humo fino PM₂.₅ (Liu et al., 2003).
- Modelo: dC/dt = S/V − λ·C (balance de masa, caja única).

## Qué quitar respecto a v1.0.0

- El panel de código completo 0–12 s al inicio (ahora gancho con
  la simulación en movimiento desde t=0; el código va solo como
  fragmento fijo 20–24 s).
- «Simulado con Python» en el pie (ahora en la pastilla bajo la
  cabecera).
- El veredicto y la tarjeta final en el mismo fotograma (ahora
  veredicto 36–42 s y tarjeta vino única 42–45 s a pantalla
  completa).
- La tarjeta final en caja sobre fondo oscuro sin «¡Suscríbete!»
  dorado (ahora el diseño único vino).
- Música con licencia ajena si la hubiera (verificar; ahora música
  propia CC0 1.0 documentada).

## Pendientes de decisión (coordinador / Francisco — NO tocar sin sí expreso)

1. **#cfd en el texto de publicación.** El texto lleva `#ReoxLab
   #cfd`, pero este vídeo es un modelo de balance de masa de aire
   interior (dC/dt = S/V − λ·C, caja única), NO una simulación CFD
   (no hay campo de velocidades, ni malla, ni OpenFOAM/AeroJAX).
   Criterio del trabajador: **#cfd es un error, igual que el de
   choque-cuartotubo (mecánica con #cfd)** — el hashtag correcto
   sería de aire interior / salud, p. ej. `#aireinterior` o
   `#salud`, o simplemente solo `#ReoxLab`. No se quita
   unilateralmente: decide el coordinador al actualizar el cron.
2. **Referencia «Liu et al., 2003» en el texto de publicación.**
   La regla vigente dice que las referencias quedan solo en docs
   internos; el texto incluye el párrafo «Referencia científica:
   1 espiral equivale a 75–137 cigarrillos de humo fino PM₂.₅
   (Liu et al., 2003)». Criterio del trabajador: **el párrafo es
   contenido científico (la cifra 75–137 es el dato que da sentido
   al vídeo y la cita es la fuente de esa cifra, no una leyenda de
   crédito al autor del reel)** — distinto de «Inspirado en…» /
   «de [autor]» / enlace al reel original, que sí están prohibidos
   y aquí NO aparecen. Mi criterio es **conservarlo** (quitarlo
   dejaría la equivalencia 75–137 sin fuente y el veredicto del
   vídeo la cita igual), pero la decisión es del coordinador: si
   decide quitarlo del texto, la cifra seguiría en el vídeo con su
   fuente en pantalla. No se corta unilateralmente.

## Render

Reutilizar el modelo y el render de la v1.0.0 adaptando duraciones
y escenas al esqueleto de arriba (la simulación y los números no
cambian). Música: verificar que la pista de la v1.0.0 es propia CC0
1.0 sintetizada; si no, replicar `soundtrack()` de
`pong-ia/render.py` (variante ambiente armónico suave, CC0 1.0).
Añadir/actualizar tests: duración 45,0 s; 1080×1920; 30 fps; pista
de audio presente; primer fotograma con simulación en movimiento
(dormitorios con humo, no panel de código); tarjeta final solo en
los últimos 3 s; logo v2 presente en cabecera; pastilla de
herramienta bajo la cabecera (no en el pie).

## Verificación antes de entregar

- `ffprobe`: 1080×1920, 30 fps, 45,0 s, pista de audio presente.
- Fotogramas leídos: t≈0 (gancho en movimiento), t≈22 (núcleo
  técnico con fragmento de código), t≈39 (veredicto), t≈43,5
  (tarjeta vino única).
- `md5sum` del vídeo anotado en el informe.
- `git log --oneline -3` y `git status` limpio tras el push;
  HEAD = origin/dev.
- Crons (SOLO tras verificar, los actualiza el coordinador):
  IG/Threads `publish-espiral-mosquitos-humo-ig-threads` a v1.1.0
  (con las decisiones pendientes de arriba resueltas). FB/YT
  (`schedule-espiral-mosquitos-humo-fb-yt-jan6`, dispara lun 4 ene
  19:00) y X (`schedule-espiral-mosquitos-humo-x-jan6`, dispara lun
  4 ene 19:00): si el re-render termina antes de que disparen,
  el coordinador los actualiza a v1.1.0; si no, programarán la
  v1.0.0.
