# IA-329 · Descenso directo o promoción de descenso (8-dic-2026)

**Qué pasó.** Hice un cuarto LAB de plazas, ya con IA-323 a IA-328 desplegados y `FBI_CONTEXT_PLACES=on` solo en ese proceso. Fueron 30 partidos y 30 crónicas aceptadas (13 enteras y 17 salvadas), con 65 llamadas y US$0,10 del presupuesto de laboratorio. Revisé a mano todas sus frases sobre la tabla. Las comprobaciones ya quitaban las frases falsas que conocíamos, pero en lo aceptado quedaron cuatro frases que confunden las dos plazas de abajo:

- «El Amarante llega **en zona de descenso directo**»: es 16.º, en la plaza de promoción de descenso, un punto por encima del descenso directo.
- «El AVS está **4 puntos por encima de la zona de descenso directo**»: esos 4 puntos son sobre la promoción de descenso.
- «Kolos Kovalivka … con **cuatro puntos de ventaja sobre el descenso directo**»: también son sobre la promoción de descenso.
- «Marine … a **10 puntos de margen sobre la promoción al descenso**»: esos 10 puntos son sobre el descenso directo; esa liga no tiene promoción de descenso.

Las versiones en inglés de esas crónicas eran correctas salvo la del AVS.

**Qué cambia.** Con las plazas verdaderas de cada equipo (IA-327, también en sombra):

- «en (la) zona de descenso directo» exige un dato citado que ponga a ese equipo en el descenso directo; si el dato lo pone en la promoción de descenso, la frase se quita.
- Una distancia «por encima de / de margen sobre / de ventaja sobre el descenso directo» («points above / clear of automatic relegation») exige que la distancia citada de ese equipo sea al descenso directo. Una distancia «sobre la promoción al descenso» («relegation play-off») exige que sea a la promoción de descenso.
- Con datos de la versión anterior (sin plazas) no se juzga nada nuevo.

**Comprobado.**

- Sobre los cuatro LAB de plazas (398 frases aceptadas): IA-329 quita las 5 frases falsas del cuarto LAB (4 en español y 1 en inglés) y ninguna otra. El código desplegado no quita ninguna de esas 5.
- Repetición de solo lectura de 7 días, sin llamar a ningún modelo: 478 crónicas de lectores con la misma huella de entrada y 12.946 frases. IA-329 no rechaza ninguna frase más que el código desplegado: con el interruptor en sombra el modelo no conoce las plazas y no habla de «descenso directo», así que el cambio solo actúa cuando se encienda.
- Prueba unitaria `test_direct_relegation_told_apart_from_its_play_off_ia329`; 1.158 pruebas unitarias y 161 de integración de crónicas pasan; `ruff check` y `mypy` limpios.

**Lo que sigue sin juzgarse.** «Polessya es líder y no tiene margen en la cima» de un líder con un punto de ventaja. Es una exageración, no una plaza falsa, y «sin margen» se usa también como «sin margen de error»; no se quita para no tocar frases correctas.

**Riesgo y vuelta atrás.** Solo se añaden lecturas a comprobaciones que ya existen; no cambia la huella de entrada, ni el prompt, ni ningún interruptor. Vuelta atrás: revertir el commit. `FBI_CONTEXT_PLACES` sigue en sombra.
