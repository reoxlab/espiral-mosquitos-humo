# SPEC — espiral-mosquitos-humo v1.0.0 (Reox Lab)

## Objetivo
CONSTRUIR (no verificar) un vídeo Reox Lab de 45,0 s que replique en **Python**
el reel de Oddly Cubes (@oddlycubes) «Mosquito coil in a closed room?»
(Instagram reel DgpuxZ1Ts70, publicado 7 dic 2026 07:17 CST, 6 me gusta,
0 comentarios; pie: «Same coil, same bedroom, one whole night. Window shut:
the room fills with smoke. Window open: 8× less. One coil = 75–137 cigarettes
of fine smoke (Liu et al., 2003). Do you sleep with a coil on?»).
Nuestra versión usa un modelo físico real (balance de masa) en vez de
números sin unidad, con marca Reox Lab, números medidos y música propia.
La publicación la hace el agente principal, no este trabajo.

## Lo que muestra el original (verificado por navegador el 7 dic 2026)
- 22,2 s por vuelta, animación 2D vertical, sin personas reales ni mosquitos
  visibles. Misma habitación y misma espiral, ventana cerrada vs abierta,
  noche simulada de 8 horas (22:00 a 6:00).
- Estructura: 0–3 s título «Mosquito coil in a closed room? 🦟» y subtítulo
  «🌙 10:01 PM», contadores en 0; 3–7 s tarjeta «Same coil. Same bedroom.»;
  7–18 s time-lapse «▶️ All night…» con el reloj avanzando (10:09 PM →
  11:54 PM → 1:46 AM → 4:02 AM → 4:20 AM → 5:29 AM → 6:00 AM); 18–22 s
  tarjeta final sobre los paneles oscurecidos. Bucle.
- Dos paneles apilados, dormitorio idéntico de noche, fondo azul marino
  oscuro: cama horizontal en el centro (marco de madera marrón, almohada y
  sábanas blancas, manta azul), persona tumbada boca arriba con la cabeza a
  la izquierda, pelo oscuro, ojos cerrados y una «z» de dormir; a la
  izquierda, mesilla marrón con lamparita de pantalla blanca apagada; a la
  derecha, puerta marrón cerrada; a la izquierda de cada panel, ventana
  estrecha con luna creciente.
- Panel superior «WINDOW SHUT» en píldora roja: ventana cerrada. Panel
  inferior «WINDOW OPEN» en píldora verde: la misma ventana abierta hacia
  fuera, en perspectiva, con 4 flechitas grises que salen por ella.
- Espiral: en los dos paneles, espiral verde plana en el suelo, abajo a la
  derecha, junto a la puerta y a los pies de la cama, con una puntita naranja
  encendida; al principio etiqueta blanca «COIL ON 🌀» a los pies de la cama.
- Humo: nube difusa gris-blanquecina con multitud de puntitos blancos
  (partículas) que nace en la espiral y sube. Con la ventana cerrada la nube
  crece desde la derecha, cubre la mitad derecha, luego casi todo el cuarto
  y se acumula también bajo la cama. Con la ventana abierta queda solo una
  nube baja y tenue junto al suelo, a la derecha, y el resto sigue oscuro y
  despejado.
- Cifras del original (SIN unidad declarada en el vídeo: son números del
  vídeo, no concentraciones medidas): «SMOKE IN THE ROOM» por panel y dos
  barras rojo/verde debajo; «Coil smoke so far ≈ X cigarettes»; «You
  breathe» en píldora negra sobre la cabeza del durmiente.
  10:01 PM: 0 / 0, respirado 0 / 0, ≈ 0 cigarrillos.
  10:09 PM: 41 / 42, respirado 0 / 0, ≈ 1.
  11:54 PM: 672 / 318, respirado 0 / 0, ≈ 18.
  1:46 AM: 1.305 / 349, respirado 5 / 0, ≈ 35.
  4:02 AM: 2.002 / 339, respirado 29 / 0, ≈ 57.
  4:20 AM: 2.106 / 341, respirado 32 / 0, ≈ 59.
  5:29 AM: 2.455 / 342, respirado 50 / 0.
  6:00 AM: 2.601 / 335, respirado 66 / 0; el contador de cigarrillos queda
  tapado por la tarjeta final (≈ 0,16 cigarrillos por minuto simulado,
  llegaría a unos 75). El panel abierto se estabiliza en torno a 335–349
  desde ~1:46 AM; el cerrado sigue subiendo casi lineal. Cociente final
  2.601 / 335 = 7,76, que el vídeo redondea a 8×.
- Tarjeta final: «1 mosquito coil = 75–137 cigarettes 🚬 of fine smoke
  (PM2.5) / Liu et al., 2003 study»; «Never in a closed room. / Use a net
  🛏️ or open a window 🪟»; «Do you sleep with a coil on? 👇»;
  «Window shut: 8× more smoke 😮»; «You breathe: 66 vs 0». Única fuente:
  Liu et al., 2003. Sin fórmulas ni ecuaciones. Audio original sin
  narración ni música identificable.

## Qué debe construir este trabajo
Repo `fpena/espiral-mosquitos-humo` en Magi, rama `dev`. Python (matplotlib
o pygame; elegir una y documentarla). Todo el código con funciones comentadas
en español (qué hace, parámetros, qué devuelve y lo no obvio). Graphify en
`graphify-out/` (se ignora en git).

### Modelo físico (la mejora frente al original: números con unidad)
- Balance de masa en el cuarto (modelo de caja): dC/dt = S/V − λ·C, donde
  C es la concentración de PM2.5 (µg/m³), S la tasa de emisión de la espiral
  (µg/h), V el volumen del cuarto (m³) y λ la tasa de renovación de aire
  (1/h).
- Ventana cerrada: λ ≈ 0 (solo infiltración, documentar el valor usado) →
  la concentración crece casi linealmente toda la noche.
- Ventana abierta: λ > 0 (documentar el valor, p. ej. varias renovaciones
  por hora) → la concentración tiende exponencialmente a un equilibrio
  C∞ = S/(V·λ) y se estabiliza.
- Parámetros con valores realistas y documentados: volumen del cuarto,
  tasa de emisión de la espiral, λ cerrada y λ abierta, tasa de respiración
  del durmiente para la dosis inhalada acumulada. La equivalencia
  «1 espiral = 75–137 cigarrillos de humo fino (PM2.5), Liu et al., 2003»
  se cita como fuente, no se inventa.
- Las partículas visibles (puntitos blancos que salen de la espiral y
  suben) son la visualización del modelo: su densidad sigue la
  concentración C(t) de cada panel.
- El contador «respirado» es la dosis inhalada acumulada (concentración ×
  tasa de respiración × tiempo), en las mismas unidades en ambos paneles.
- Comportamiento objetivo MEDIDO (no forzado): el panel cerrado termina
  con varias veces más humo que el abierto (el original mide 7,76×; el
  nuestro debe medir su propio cociente y publicarlo, sea cual sea, sin
  ajustar los parámetros para copiar el 8×). El panel abierto debe
  estabilizarse antes del final de la noche; el cerrado debe seguir
  subiendo.

### Vídeo (45,0 s, 1080×1920, 30 fps)
- 0–12 s: panel de código con desplazamiento por TODO el archivo fuente real
  (el programa Python completo, no solo unas líneas), con sintaxis legible.
- 12–42 s: los dos paneles apilados (cerrada arriba en rojo, abierta abajo
  en verde) con el dormitorio idéntico, la espiral con su brasa, el humo de
  partículas, el reloj simulado avanzando de 22:00 a 6:00, los contadores de
  humo por panel (en µg/m³, con unidad), las barras rojo/verde, el contador
  de cigarrillos equivalentes y el contador de dosis respirada; la simulación
  llena el cuadro 9:16, paneles grandes, poco aire vacío.
- 42–45 s: tarjeta final con los números MEDIDOS (concentración final en
  cada panel, cociente, dosis respirada en cada panel, equivalencia en
  cigarrillos con su cita «Liu et al., 2003») y tarjeta de suscripción.
- Marca fija: logo v2 de circuito dorado visible en la pastilla superior
  todo el tiempo (`assets/logo-v2.png`), título «¿Duermes con una espiral
  antimosquitos encendida?» y subtítulo «Ventana cerrada vs ventana
  abierta», «Simulado con Python» abajo en todos los fotogramas, tarjeta de
  suscripción solo al final («Ciencia y tecnología sin humo» + @reoxlab).
- Todo en español y sistema métrico. Música sintetizada propia, dedicada al
  dominio público (CC0 1.0), documentada (sin música con licencia ajena).
- Audio OBLIGATORIO (el vídeo no puede ser mudo).
- Advertencia de honestidad: los contadores del original no declaran unidad;
  los nuestros sí (µg/m³) y nunca se presentarán los números del original
  como medidos por nosotros.

### Tests exigidos (pytest, todos en verde)
1. El modelo de caja con λ ≈ 0 crece casi linealmente (desviación de la
   linealidad dentro de tolerancia documentada).
2. El modelo de caja con λ > 0 tiende a un equilibrio (la concentración al
   final de la noche está dentro del 5 % de C∞ = S/(V·λ)).
3. El cociente final cerrado/abierto es mayor que 1 y se publica el valor
   medido (sin forzar un valor objetivo).
4. La dosis respirada acumulada del panel cerrado es mayor que la del
   abierto.
5. El vídeo existe, dura 45,0 s, es 1080×1920, 30 fps y tiene audio real.
6. «Simulado con Python» y el logo v2 están presentes en los fotogramas
   (verificar por imagen, no por texto del código).
7. La tarjeta de suscripción aparece solo en los últimos 3 s.

### Entrega
- Commit en `dev` + push a `origin/dev`.
- Vídeo en `video/espiral-mosquitos-humo-9x16-v100.mp4`.
- Informe con: HEAD, tests (n/n), md5 del vídeo, parámetros finales
  (V, S, λ cerrada, λ abierta, tasa de respiración), concentraciones
  finales medidas en cada panel (µg/m³), cociente medido, dosis respirada
  medida en cada panel y equivalencia en cigarrillos con su cita.
- Decir «inspirado en Oddly Cubes (@oddlycubes)» en el README y en el texto
  de publicación, con el enlace al reel.
