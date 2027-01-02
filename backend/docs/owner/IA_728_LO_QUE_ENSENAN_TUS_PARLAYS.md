# IA-728 · Lo que enseñan sus parlays, cada semana

**Estado: en producción desde el 2-ene-2027, 3:49 a. m. Sin migración ni interruptor. Solo le llega a usted.** Es el 13.3 del décimo eje. Cambia por dentro el informe de sus parlays (`IA_396_INFORME_SEMANAL_DE_TUS_PARLAYS.md`); cuándo le llega y por dónde no cambia.

## Qué pasaba

El informe llamaba lección a cinco puntos de diferencia con veinte selecciones. Con veinte, el azar solo deja 22. También comparaba con la cuota, que lleva dentro el margen de la casa, y contaba una misma selección tantas veces como parlays la llevaban.

## Qué dice ahora

- **Cuántos esperaban las casas, y cuánto es azar.** «Si tienen razón, terminar así de bien o mejor pasa 8 de cada 100 veces.» Sale de sortear 5.000 veces sus mismos parlays con lo que las casas le daban a cada selección; una que está en varios se sortea una vez.
- **Por número de selecciones, por tipo y por cuota.** Lo que acertó al lado de lo que decían las casas cuando armó el parlay, sin su margen, y cada selección una vez.
- **Los que cayeron por una sola.** Cuántos eran los normales, y si hubo una señal antes. Se miran cuatro, en la que falló y en las que acertó:
  1. las casas le bajaron 2 puntos o más antes de empezar;
  2. la página le daba 3 puntos menos que las casas;
  3. faltaba un jugador clave de su lado cuando lo armó;
  4. un jugador clave de su lado cayó después.
- **Los de la semana**, uno por uno, con la señal que tenían o sin ninguna.
- **Lo que se ve.** Solo lo que pasa de lo que da el azar contando todos los grupos que se miran, y las selecciones puestas en tres parlays o más, con cuántos perdidos se llevaron.

Varias selecciones de un mismo partido son una sola apuesta (IA-726): si fallan dos del mismo, el parlay cayó por una.

## Y en Mi parlay (IA-729)

El error de construcción que más vuelve es poner la misma selección en varios parlays: si falla, se caen todos. Desde IA-729, quien arma un parlay con una que ya tiene en dos o más de sus parlays abiertos lo lee antes de guardarlo: «Selección 2: ya está en otros 3 de tus parlays abiertos. Si falla, los pierdes todos.» Se dice una sola, la que está en más. Es un aviso y no una regla: el parlay se puede guardar igual. Lo ve cualquier lector, y cada uno solo de los suyos.

## La revisión de cada día

«Un solo relato» (IA-650) avisaba si Inicio enseñaba un parlay, porque los de antes salían del método anterior. Los que nacen de la lectura de sus partidos (IA-726) ya no cuentan como error.

## Qué no hace

- No lee los parlays de nadie más y no saca sus cifras de su mensaje.
- No recomienda nada a un lector: sus parlays son material de investigación, y el propio mensaje lo dice.
- No predice ni aconseja apostar más.

## Cómo se comprueba

- Pruebas puras (`test_owner_lessons_ia728.py`): lo que da el azar no es una lección; una señal que sale igual en las que aciertan no es señal; la misma selección en diez parlays se sortea una vez.
- Con base de datos (`test_owner_parlays_db_ia728.py`): lo que se sabía al armarlo y antes del partido, y nunca lo de después del inicio.
- Con el código de esta rama y los datos de producción (solo lectura, 2-ene-2027): se lee en 1,8 segundos, se arma en 0,7 y cabe en un mensaje.

Vuelta atrás: revertir. No hay nada guardado que deshacer.
