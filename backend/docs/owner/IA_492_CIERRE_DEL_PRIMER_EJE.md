# IA-492 a IA-500 · Cierre del primer eje: reglamentos, fases finales, 2027 y vigilancia (4.1, 4.2 y 4.3)

**Estado (22-dic): probado en local y comprobado en producción en solo lectura. Sin interruptor nuevo ni migración. Lo que ve el lector sigue detrás de `FBI_COMPETITION_TABLES`, ya encendido.**

## Qué hace

**Reglamentos (IA-492 y IA-493).** De las 200 competiciones que seguimos, 126 tienen su reglamento escrito y activo: 76 ligas y 50 copas. El 21 de diciembre eran 42. Entran los catorce que estaban en sombra y setenta y dos competiciones nuevas (tabla del final). Solo quedan en sombra la segunda división y la Copa de Egipto, cuyos documentos se leyeron en copias escaneadas de un medio.

**Las fases finales.** Los reglamentos llevan ya los play-offs de ascenso, permanencia y plazas europeas, con cuántos partidos tiene cada cruce y qué decide un empate. Las etiquetas de ronda son las que usó el proveedor en 2025/26, leídas en nuestra base: en 32 ligas esas fases faltaban o esperaban una etiqueta que no era la suya.

**Las ligas que se parten en grupos.** Escocia, Dinamarca (dos divisiones), Austria, Suiza, Bulgaria, Serbia, Chipre, Eslovaquia, Chequia, Israel, Egipto y el cuadrangular de Ecuador: la tabla de cada grupo cuenta también la fase regular (`carries`) y los puestos finales son los del grupo aunque un club del segundo sume más puntos que uno del primero (`within`). Hasta ahora el código contaba solo los partidos del grupo.

**Otras reglas que faltaban en el motor.**

- El enfrentamiento directo vuelve a aplicarse como lo hacen la UEFA y la AFC: primero todos sus criterios entre los empatados y después entre los que sigan igualados. El código volvía a empezar tras el primero: en el grupo E de la Eurocopa 2024 ponía a Bélgica por delante de Rumanía.
- El punto extra por ganar los penales tras un empate (EFL Trophy y Copa de la Liga de Escocia).
- Un club que se retira de un grupo y no se sustituye (Challenge League de la AFC).
- El campeón de una liga es el primero de su tabla aunque después se jueguen play-offs de otra cosa: el código tomaba al ganador del último partido.
- Las sanciones de puntos llegan también al cálculo de lo que se juega cada equipo.

**2027 (IA-493).** Escritos y activos los reglamentos de 2027 que ya se han publicado: Libertadores, Sudamericana, Concachampions, Brasileirão, Copa do Brasil, Paulistão y LigaPro de Ecuador. También los de la Copa Asiática, el Europeo sub-21 y la clasificación de la Copa de África.

**Vigilancia (IA-494).** El mensaje de la mañana «Competiciones por revisar» dice además: que el proveedor abrió una temporada, el mismo día; que una tabla no sale de sus resultados (una sanción sin leer), que cambió el orden de dos clubes igualados, que apareció una ronda que el reglamento no conoce o un cruce con otro número de partidos; que un partido abandonado o interrumpido sigue sin resultado (de los tres a los diez días y otra vez al acabar la temporada); y las lecturas con fecha de `config/competitions/review_calendar.yaml`, desde su día y todos los días hasta que se hagan.

**Orden oficial (IA-495 e IA-499).** En siete ligas el proveedor ordena mal a los clubes igualados a puntos: Hungría, Rusia, las dos de Portugal, la segunda de Emiratos, la segunda de Eslovaquia y Chipre (la encontró la vigilancia el primer día). El lector, la crónica y la ficha del equipo reciben el puesto del reglamento. En las demás el orden del proveedor ya es el oficial.

**Fichas.** Continente como campo propio, cambios entre temporadas como datos y las fases finales según el reglamento leído.

**Lo que faltaba confirmar en las fichas (IA-498).** Setenta y una fichas tenían algún dato que nadie había confirmado y veintidós ligas no decían si juegan filiales. Leído todo el 22 de diciembre en la página de cada organizador, y en prensa o enciclopedia cuando el organizador no lo publica (la ficha lo distingue, `evidence`). Quedan dos: a cuántos partidos es la final del Paulistão, que los clubes aún no han acordado, y la fuente de los amistosos de clubes, que no tienen organizador. Cambia lo que sabíamos de varias:

- Nombres de esta temporada: Torneo Mercado Libre (Argentina), OTP Bank Liga (Hungría, que deja «Fizz Liga»), ORA League (Egipto), Cyprus League by Stoiximan (Chipre), BYD Sealion 6 League I (Tailandia), Indian Football League (la antigua I-League) y Jalkapalloliiga (Finlandia, desde 2027).
- Plazas continentales: la Copa del Rey saudí lleva a la AFC Champions League Two y no a la Elite; las copas de Catar y Emiratos, a la Elite; la Australia Cup, a la Two; la liga india, a la Challenge League.
- Filiales: las 104 ligas dicen si pueden jugarla, si el reglamento no les deja o si no juega ninguno. La vigilancia de la mañana avisa cuando el proveedor pone un filial donde no juega ninguno (`reserve_listed`).
- La ficha se lee entera en español (`python -m scripts.ia_competition_sheets card --league 268`).

**Qué da cada puesto de la tabla (IA-497).** El lector sabía qué se juega un equipo por las palabras que el proveedor escribe en cada puesto. Comparadas con los reglamentos, tabla por tabla, faltaban en veintiséis competiciones y en una estaban mal. Ahora esas veintisiete las dice su reglamento (`provider_zones`):

- Sin ninguna palabra: las cuatro ligas inglesas de séptimo nivel, la Premiership de Sudáfrica, la segunda de Arabia Saudí, la segunda de Eslovaquia, y los grupos de la Copa Confederación de la CAF y de las dos Champions de la AFC.
- Con los grupos que se juegan después del corte en lugar de lo que da cada puesto: Escocia, Suiza, Austria, Dinamarca (dos divisiones), Bulgaria, Serbia, Chipre, Eslovaquia, Chequia, Israel y Egipto.
- Sin palabras para el primero: la WSL, la Bundesliga femenina y Rusia. Polonia las escribe abreviadas y no se entienden.
- Mal: Hungría, donde el 11.º juega una promoción y el proveedor escribe descenso directo.

La tabla de la competición, la ficha del equipo, la del partido y la crónica dicen lo mismo, con las palabras que ya usaban. En los nueve días medidos (15 al 24 de diciembre), los equipos de liga de los que se decía algo más que el puesto pasan de 620 a 836 de 1.008; en las competiciones continentales, de 70 a 86 de 88. Ninguno pierde nada de lo que ya se decía. Emiratos (segunda división) y Ucrania vuelven a contar sus puestos de descenso: se habían retirado por falta de fuente y su reglamento los confirma. La vigilancia de la mañana avisa si lo que se cuenta de un puesto no es lo que dice el reglamento.

**Plazas continentales (IA-499).** Ningún reglamento de liga las fija: son la lista de la confederación y la decisión de cada federación. Por eso faltaban en unas ligas y en otras el proveedor escribía las del año pasado. Leídas donde se publican:

- Lista provisional de la UEFA para 2027/28 (Circulares 54/2026 y 66/2026): Hungría, Croacia, Polonia, la WSL y la Bundesliga femenina dicen ya sus plazas; en Alemania, Italia y Francia las «plazas internacionales» tienen su nombre.
- **Desde el 31-dic (IA-697),** también en el reglamento de Inglaterra, España, Portugal, Bélgica, Turquía y Ucrania, con la misma lista. El proveedor ya decía esos puestos, y la página y la crónica no cambian: faltaban para la cuenta de lo que se juega cada uno. En Inglaterra la Conference League es del campeón de la Copa de la Liga y no de un puesto.
- J1 League (decisión de la J.League del 20-ago-2026) y liga saudí (decisión de su federación del 29-abr-2026): los cinco primeros, a la Champions de Asia. Sudáfrica: los dos primeros a la Champions de África y el tercero a la Copa Confederación (reglamentos de la CAF).
- Emiratos, Catar y Tailandia: su federación no ha publicado el reparto de 2027/28. Se cuentan el título y los descensos; las plazas, no.

En los nueve días medidos (645 partidos, del 15 al 24 de diciembre), los equipos de liga de los que se dice una plaza o su distancia a ella pasan de 87 a 140 de 1.006, y los que tienen algo más que el puesto, de 834 a 890. Ninguno pierde nada.

**Rumanía y la liga india (IA-499).** No tenían documento publicado; tienen la página oficial de cada liga y ya tienen reglamento. Rumanía: el corte tras 30 jornadas, los descensos y su promoción, y las sanciones de diciembre a CFR Cluj (11 puntos) y Petrolul (8), que se pueden apelar. India: los desempates de su reglamento y los play-offs de seis; si baja el último de los trece se queda en blanco, porque las fuentes no coinciden.

**La mitad de los puntos (IA-500).** Rumanía empieza sus dos grupos con la mitad de los puntos de la fase regular, redondeada hacia arriba, y con los goles a cero. El motor ya lo cuenta (`halved` en la fase): la tabla del grupo, lo que está decidido en ella y el desempate, que primero mira qué club no necesitó el redondeo y después los puntos de la fase regular. Ninguna página de la liga lo explica: son las reglas de la prensa, comprobadas con las tablas finales de 2023/24, 2024/25 y 2025/26, las nueve iguales a las del proveedor puesto por puesto. El mismo cálculo, redondeando hacia abajo y con los goles de todo el año, da las cifras de Austria de esas tres temporadas, cuando también partía los puntos. En la temporada 2025/26 de Rumanía, repetida día a día, el motor hizo 218 afirmaciones y ninguna fue falsa.

## Errores que ya veía el lector

En la Primera B de Colombia la reclasificación daba 76 puntos a Quindío y son 80: el proveedor archiva la final del segundo torneo como «Final» y el repechaje como «Clausura - Final», y el reglamento lo esperaba al revés. La versión 2 lo corrige y su tabla es la «Tabla Anual» del proveedor.

Dos clubes salían con un nombre que no es el suyo, porque así los escribe el proveedor: East Bengal, campeón de la India, como «East Bengal II» en su liga, y Boca Juniors de Cali como «Popayan». `config/api_football/club_names.yaml` los corrige al guardarlos, con la página que lo confirma, y deja de actuar el día que el proveedor escriba otro nombre. El cambio llega con el primer calendario que se lea después del despliegue.

IA-508 (22-dic), al mirar en la web las cuatro competiciones con tablas propias:

- **Tabla de cociente de la Liga MX.** Contaba solo esta temporada, con la liguilla: Cruz Azul, 42 puntos en 23 partidos. El artículo 34 divide los puntos de seis torneos, del Apertura 2024 al Clausura 2027. Con la versión 3 del reglamento son 175 en 85, y los 18 clubes coinciden con la tabla publicada. Un promedio cuyo reglamento no lista las temporadas anteriores ya no se calcula.
- **Cupos de Colombia a la Sudamericana.** «El campeón de Copa BetPlay» seguía pendiente tres días después de la final y faltaba el Deportivo Cali. El campeón se lee ahora de los partidos de su copa.
- **Zonas que dependían de un campeón.** Cuando todos los cupos de una tabla se conocen, dejan de decir «depende de los campeones»: son los clubes que los tienen. En la Primera B, Quindío y Real Cartagena.
- **Temporada recién abierta.** El proveedor abre 2027 semanas antes del primer partido. El 22-dic, 19 competiciones habían perdido así los goleadores, y seis enseñaban la tabla de otra temporada sin decirlo (Libertadores, Sudamericana, Uruguay, EFL Trophy, Copa de la J.League y Copa de Turquía). Ahora salen los de la última temporada jugada y se dice de cuál son.

IA-509 e IA-510 (22-dic), los nombres de los clubes. Se leyeron uno por uno los 1.764 de las 104 ligas, y después otra vez contra la lista de cada liga. 74 clubes salían con un nombre que ya no usan, recortado o mal escrito: «SHANGHAI SIPG» es Shanghai Port, «Depor FC» es Atlético FC, «Ind. Yumbo» es Independiente Valle del Cauca desde julio, «Vasco DA Gama» es Vasco da Gama. Cada corrección lleva la página que lo dice, y el catálogo de cada noche escribe el nombre también en los clubes que no están en temporada. El buscador los sigue encontrando por el nombre viejo.

También las tablas y las rondas que salían con las palabras del proveedor: «Primera Division: Tabla Anual» en la liga colombiana, «Eastern Conference» en la MLS, «Qualification Round 1» en la Libertadores. Se leyeron las 139 rondas de los últimos catorce meses; las 45 que seguían en inglés están ya en español.

Y las competiciones (IA-511): «Cup» era la Copa de Bélgica, la de Austria y la de Egipto a la vez; «Super Cup», la Supercopa de España y diez más; «FA Cup», también la Copa de Escocia y la de Corea. La web las llama ya por su país y su nombre, y a la Conference League, la Concachampions y la liga femenina francesa, por el que llevan hoy. El buscador las encuentra por cualquiera de los 875 nombres de sus fichas (IA-512): hasta hoy «copa de belgica» daba la Jupiler Pro League.

Al leerlos apareció otra cosa: dos filiales de la 2. Liga de Austria no lo dicen en su nombre (FC Liefering, del Salzburgo, y Young Violets, del Austria de Viena), así que la lectura podía darles una plaza de ascenso que no pueden ocupar (hoy van 8.º y 4.º, sin ella). Ahora se reconocen, y la plaza pasa al siguiente que puede subir (`fbi.competitions.reserves`).

IA-513 e IA-514 (22-dic), las tablas que faltaban. La página escondía la tabla y los líderes de una competición con pocas alineaciones y eventos, y decía que no los ofrece: era falso en 14 con su tabla al día y en 11 con sus goleadores contados. Ahora cada pestaña sale si hay datos.

Quedaban quince competiciones con fase de liga o de grupos y sin tabla, porque el proveedor no la da: la Liga Femenina de Colombia y catorce copas. Las nueve que tienen reglamento la reciben calculada (`fbi.api.services.computed_standings`) con la misma función que compara cada mañana las demás con las del proveedor, en cuanto a partidos, puntos y orden. La página dice que la calcula PrediGol. Si el proveedor publica la suya, sale la suya.

- **Reglamento nuevo:** Liga Femenina BetPlay 2026 (`config/rules/712_liga_femenina_colombia`, documento V4 de DIMAYOR). En los cuadrangulares, el 1.º y el 2.º de la primera fase pasan antes que un igualado: por eso Deportivo Cali quedó por delante de Santa Fe con 11 puntos los dos.
- **Nombre de cada grupo:** el del sorteo (`Phase.group_names`), por uno de sus clubes. Los partidos dicen quién está en un grupo, no cómo se llama.
- **Comprobado con lo publicado:** los 64 equipos del [EFL Trophy](https://sport.sky.de/efl-trophy-tabelle), con el punto de los penaltis; los 40 de la [Copa de la Liga de Escocia](https://insights.betfred.com/football/competitions/scotland/league-cup/table/); los 40 de la [Challenge Cup](https://globalsportsarchive.com/en/soccer/competition/kdm-evolution-trophy-2026-2027/80080); las 37 selecciones de la [Liga de Naciones de la Concacaf](https://www.foxsports.com/soccer/costa-rica-men-team-standings); los 19 de la [QSL Cup](https://www.qsl.qa/en/qsl_cup/standings); los 12 que publica la prensa de la [copa de Emiratos](https://www.emaratalyoum.com/sports/local/2026-11-16-1.2103258); los dos primeros de cada grupo de la [AFC Challenge League](https://www.the-afc.com/en/club/afc_challenge_league.html/news/knockout-stage-cast-finalised), y los cuadrangulares de la [Liga Femenina](https://www.vanguardia.com/deportes/futbol/2026/09/13/liga-femenina-2026-asi-quedaron-las-semifinales-tras-una-ultima-fecha-de-infarto/). De la copa de Egipto solo se comprobó quién está en cada grupo.
- **Dos resultados de despacho en Escocia**, por alineación indebida: la SPFL dio el [Cumbernauld Colts – St Mirren B](https://spfl.co.uk/news/spfl-statement-kdm-evolution-trophy-md5) por 3-0 al Cumbernauld (en el campo, 2-4) y el [Ayr United – Edinburgh City](https://spfl.co.uk/news/spfl-statement-premier-sports-cup-md3) por 3-0 (2-0). El proveedor guarda el del campo; la tabla cuenta el oficial (`decisions/2026.yaml`). Lo destapó la comparación con la tabla publicada.
- **Sin tabla siguen seis copas ya terminadas** (Chile, Uruguay, Leagues Cup, Supercopa de India y dos de Oceanía): les falta su reglamento, y sin él no se supone nada.

En el mismo cambio, los nombres que usa el buscador (IA-512) se leen al arrancar la API: la primera búsqueda tras un despliegue esperó 9 segundos por ellos.

## Comprobado en producción (22-dic, solo lectura)

- Los reglamentos vigentes contra las tablas y el calendario del proveedor: todas las tablas iguales, salvo el orden de los clubes igualados en las siete ligas del orden oficial (comprobado en la página oficial de cada una o en su reglamento) y en la segunda de Egipto, que está en sombra. Ninguna ronda sin conocer ni cruce con otro número de partidos.
- Los reglamentos de esta temporada sobre la de 2025/26 ya terminada: las tablas finales de Dinamarca (dos divisiones), Escocia, Suiza, Chipre y Eslovaquia salen iguales que las del proveedor, puesto por puesto; Austria difiere en los puntos porque entonces se dividían por dos.
- EFL Trophy: los 32 clubes que salen de los dieciséis grupos calculados son los que juegan la siguiente ronda.

## Cómo se usa

```
python -m scripts.competition_tables check --league 179 --season 2026   # tablas y calendario contra el proveedor
python -m scripts.ia_competition_sheets card --league 179      # la ficha completa
python -m scripts.ia_competition_sheets watch                  # lo que dirá el mensaje de la mañana
```

Una lectura del calendario se cierra con un commit que escribe `done` (el día) y `result` (qué salió de ella).

Un reglamento nuevo lleva `provider_zones` desde el primer día: la tabla del proveedor (su nombre y cuántas filas tiene) y qué da cada puesto. Con eso la temporada no espera a que el proveedor escriba sus palabras ni a que alguien las revise. Un puesto que no tiene zona en el mismo reglamento no se acepta.

## Lo que queda, con fecha

El proveedor abrirá las temporadas que faltan entre enero y abril; cada una sale en el mensaje de la mañana el día que aparece. Estas son las lecturas programadas:

| Desde | Antes del | Qué se lee |
|---|---|---|
| 24-12-2026 | 27-12-2026 | Copa del Emperador de Japón: semifinales y final |
| 29-12-2026 | 04-01-2027 | Süper Kupa y Copa del Emir de enero |
| 05-01-2027 | 19-01-2027 | Supercopas de enero y Recopa 2027 |
| 07-01-2027 | 15-01-2027 | Panamá, Clausura 2027 |
| 08-01-2027 | 31-01-2027 | Bolivia, Primera División 2027 |
| 12-01-2027 | 22-01-2027 | Colombia, Liga BetPlay 2027 |
| 14-01-2027 | 21-01-2027 | Venezuela, Liga FUTVE 2027 |
| 15-01-2027 | 22-01-2027 | Uruguay, Liga AUF 2027 |
| 15-01-2027 | 24-01-2027 | Argentina, Liga Profesional 2027 |
| 15-01-2027 | 29-01-2027 | Paraguay, Copa de Primera 2027 |
| 18-01-2027 | 29-01-2027 | Chile, Primera División, Primera B y Copa Chile 2027 |
| 18-01-2027 | 05-02-2027 | Perú, Liga 1 2027 |
| 20-01-2027 | 27-01-2027 | Brasil 2027: Série A, Série B, Copa y Paulistão |
| 20-01-2027 | 29-01-2027 | Colombia, Torneo BetPlay 2027 |
| 25-01-2027 | 04-02-2027 | Irlanda, Premier Division 2027 |
| 25-01-2027 | 20-02-2027 | Copas de Argentina y Uruguay y Liga Femenina de Colombia 2027 |
| 25-01-2027 | 28-02-2027 | Grecia, Rumanía, India y copas de Egipto: buscar otra vez su reglamento |
| 27-01-2027 | 05-02-2027 | Champions de Oceanía 2027 |
| 29-01-2027 | 02-02-2027 | Supercopa de España 2027 |
| 29-01-2027 | 06-02-2027 | Argentina, Primera Nacional 2027 |
| 01-02-2027 | 03-02-2027 | Libertadores y Concachampions 2027: primera ronda |
| 01-02-2027 | 19-02-2027 | MLS 2027, la temporada corta |
| 01-02-2027 | 19-02-2027 | Ecuador, LigaPro 2027 |
| 05-02-2027 | 12-02-2027 | NWSL, USL Championship y Canadian Premier League 2027 |
| 10-02-2027 | 20-02-2027 | Zonas de las tablas de Sudamérica 2027 |
| 15-02-2027 | 27-02-2027 | Corea y China 2027 |
| 26-02-2027 | 03-03-2027 | Sudamericana 2027: primera fase |
| 01-03-2027 | 25-03-2027 | Selecciones en 2027 |
| 08-03-2027 | 27-03-2027 | Noruega, Suecia y Finlandia 2027 |
| 15-03-2027 | 02-04-2027 | Ligas que se parten en grupos |
| 22-03-2027 | 13-04-2027 | US Open Cup 2027 |
| 29-03-2027 | 07-04-2027 | Libertadores y Sudamericana 2027: grupos |
| 05-04-2027 | 05-05-2027 | Copa Colombia 2027 |
| 12-04-2027 | 20-04-2027 | Zonas de las tablas que empiezan en primavera |
| 19-04-2027 | 28-04-2027 | Play-offs de ascenso, permanencia y plazas europeas |
| 03-05-2027 | 19-05-2027 | Copa de Corea: cuartos, semifinales y final |
| 08-06-2027 | 03-08-2027 | Leagues Cup 2027 |
| 14-06-2027 | 06-07-2027 | Competiciones de la UEFA 2027/28 |
| 15-06-2027 | 10-07-2027 | MLS 2027/28, el calendario nuevo |
| 21-06-2027 | 02-07-2027 | México 2027/28 |
| 05-07-2027 | 30-07-2027 | Ligas europeas 2027/28 |
| 12-07-2027 | 01-08-2027 | Supercopas 2027 |
| 12-07-2027 | 10-08-2027 | Continentales de África, Asia y Oceanía 2027/28 |
| 12-07-2027 | 20-08-2027 | Resto de ligas 2027/28 |
| 19-07-2027 | 14-08-2027 | Copas nacionales 2027/28 |
| 26-07-2027 | 20-08-2027 | Otras copas y ligas menores 2027/28 |
| 06-09-2027 | 31-12-2027 | Mundial 2030, Eurocopa 2028, Copa América 2028 y Mundial de Clubes 2029 |

Sin documento publicado el 22 de diciembre: Super League de Grecia, la segunda división de la India y la Champions de Oceanía 2027. Tienen su fecha arriba.

## Lo que no hace

- No escribe los cruces del cuadro (quién juega contra quién más adelante) ni la tabla de los mejores segundos o terceros de varios grupos.
- Qué decide un empate en los play-offs de la National League y de las divisiones inferiores inglesas, en los partidos de transición de Rusia y en los cuartos, semifinales y final de la Copa del Emperador no está publicado: el reglamento lo deja en blanco.
- El cálculo de lo que se juega cada equipo sigue en sombra: pertenece al segundo eje. Desde IA-501 no repite la temporada cuyos datos no han cambiado: con 109 temporadas tardaba 6 minutos del worker después de cada despliegue, para escribir las 23 que sí habían cambiado.
- No dice en qué grupo jugaría cada equipo después del corte de una liga que se parte, ni los mejores terceros de la Copa Asiática: hacen falta palabras nuevas en la web.
- Grecia y la segunda división de la India no tienen reglamento publicado: de sus equipos se dice el puesto.
- Las plazas europeas de las ligas que se parten en grupos (Austria, Suiza, Escocia, Dinamarca, Chequia, Chipre, Israel, Serbia, Eslovaquia, Bulgaria y Rumanía) se deciden en el grupo por el título: se escriben en marzo, con su lectura programada.

## Las setenta y dos competiciones nuevas

| Competición | País | Temporada | Quién publica el documento | Eliminatorias y qué decide un empate | Estado |
|---|---|---|---|---|---|
| 2. Liga | Austria | 2026 | Österreichische Fußball-Bundesliga | ida y vuelta: global, prórroga, penales | Activo |
| ÖFB-Cup | Austria | 2026 | Österreichischer Fußball-Bund (ÖFB) | un partido: prórroga, penales | Activo |
| Coupe de Belgique / Beker van België | Bélgica | 2026 | Koninklijke Belgische Voetbalbond (KBVB / RBFA) | un partido: prórroga, penales; ida y vuelta: global, prórroga, penales | Activo |
| Copa do Brasil | Brasil | 2027 | Confederação Brasileira de Futebol | un partido: penales; ida y vuelta: puntos de los dos, global, penales | Activo |
| Campeonato Paulista Série A1 | Brasil | 2027 | Federação Paulista de Futebol | un partido: penales | Activo |
| 1. division | Dinamarca | 2026 | Divisionsforeningen | sin eliminatorias | Activo |
| DBU Pokalen | Dinamarca | 2026 | Divisionsforeningen | un partido: prórroga, penales; ida y vuelta: global, prórroga, penales | Activo |
| Campeonato Ecuatoriano de Fútbol Serie A | Ecuador | 2027 | Liga Profesional de Fútbol del Ecuador (LigaPro) | un partido: mejor clasificado; ida y vuelta: puntos de los dos, global, mejor clasificado; ida y vuelta: puntos de los dos, global, penales | Activo |
| Egyptian Premier League | Egipto | 2026 | Egyptian Clubs Association (رابطة الأندية المصرية المحترفة) | sin eliminatorias | Activo |
| Egypt Cup | Egipto | 2026 | Egyptian Football Association (EFA) | un partido: prórroga, penales; un partido: no publicado | En sombra |
| Egyptian Second Division A | Egipto | 2026 | Egyptian Football Association (EFA), Competitions Department | sin eliminatorias | En sombra |
| Egypt Capital Cup | Egipto | 2026 | Egyptian Clubs Association (رابطة الأندية المصرية المحترفة) | ida y vuelta: puntos de los dos, global, goles fuera, penales; un partido: penales; un partido: prórroga, penales | Activo |
| The Emirates FA Cup | Inglaterra | 2026 | The Football Association | un partido: repetición; un partido: prórroga, penales | Activo |
| EFL Trophy | Inglaterra | 2026 | The English Football League | un partido: penales; un partido: prórroga, penales | Activo |
| FA Trophy | Inglaterra | 2026 | The Football Association | un partido: penales | Activo |
| EFL Cup | Inglaterra | 2026 | The English Football League | un partido: no publicado; un partido: penales; ida y vuelta: global, prórroga, penales; un partido: prórroga, penales | Activo |
| National League North | Inglaterra | 2026 | The Football Association | un partido: no publicado | Activo |
| National League South | Inglaterra | 2026 | The Football Association | un partido: no publicado | Activo |
| Isthmian League Premier Division | Inglaterra | 2026 | The Football Association | un partido: no publicado | Activo |
| Northern Premier League Premier Division | Inglaterra | 2026 | The Football Association | un partido: no publicado | Activo |
| Southern League Premier Division South | Inglaterra | 2026 | The Football Association | un partido: no publicado | Activo |
| Southern League Premier Division Central | Inglaterra | 2026 | The Football Association | un partido: no publicado | Activo |
| Première Ligue | Francia | 2026 | Fédération Française de Football / Ligue Féminine de Football Professionnel (LFFP) | un partido: prórroga, penales | Activo |
| Coupe de France | Francia | 2026 | Fédération Française de Football (FFF) | un partido: penales; un partido: prórroga, penales | Activo |
| DFB-Pokal | Alemania | 2026 | Deutscher Fußball-Bund | un partido: prórroga, penales | Activo |
| Frauen-Bundesliga | Alemania | 2026 | Deutscher Fußball-Bund | sin eliminatorias | Activo |
| Coppa Italia | Italia | 2026 | Lega Calcio Serie A | un partido: penales; ida y vuelta: global, prórroga, penales; un partido: prórroga, penales | Activo |
| Serie A Femminile | Italia | 2026 | Federazione Italiana Giuoco Calcio | sin eliminatorias | Activo |
| Supercoppa Italiana | Italia | 2026 | Lega Calcio Serie A | un partido: prórroga, penales | Activo |
| J.League Cup | Japón | 2026 | Japan Professional Football League (J.League) | un partido: prórroga, penales; ida y vuelta: puntos de los dos, global, prórroga, penales | Activo |
| Emperor's Cup | Japón | 2026 | Japan Football Association (JFA) | un partido: prórroga, penales; un partido: no publicado | Activo |
| Liga de Expansión MX | México | 2026 | Federación Mexicana de Fútbol Asociación / EXPANSIÓN MX | ida y vuelta: global, mejor clasificado; ida y vuelta: global, prórroga, penales | Activo |
| KNVB Beker | Países Bajos | 2026 | Koninklijke Nederlandse Voetbalbond (KNVB) | un partido: prórroga, penales | Activo |
| Taça de Portugal | Portugal | 2026 | Federação Portuguesa de Futebol (FPF) | un partido: prórroga, penales | Activo |
| Taça da Liga | Portugal | 2026 | Liga Portugal | un partido: penales | Activo |
| Qatar Stars League | Catar | 2026 | Qatar Football Association (QFA) | un partido: prórroga, penales | Activo |
| QSL 2 | Catar | 2026 | Qatar Football Association (QFA) | un partido: prórroga, penales | Activo |
| QSL Cup | Catar | 2026 | Qatar Stars League | un partido: penales | Activo |
| Amir Cup | Catar | 2027 | Qatar Football Association (QFA) | un partido: penales | Activo |
| Saudi First Division League | Arabia Saudí | 2026 | First Division League (FDL) / Saudi Arabian Football Federation (SAFF) | un partido: prórroga, penales | Activo |
| Custodian of the Two Holy Mosques Cup | Arabia Saudí | 2027 | Saudi Arabian Football Federation (SAFF) | un partido: prórroga, penales | Activo |
| Saudi Super Cup | Arabia Saudí | 2027 | Saudi Arabian Football Federation (SAFF) | un partido: penales | Activo |
| Indian Super League | India | 2026 | Indian Super League | un partido: no publicado; ida y vuelta: no publicado | Activo |
| SuperLiga | Rumanía | 2026 | Liga Profesionistă de Fotbal (LPF) | un partido: no publicado; ida y vuelta: no publicado | Activo |
| Scottish Cup | Escocia | 2026 | The Scottish Football Association Ltd | un partido: prórroga, penales | Activo |
| Scottish Challenge Cup | Escocia | 2026 | Scottish Professional Football League (SPFL) | un partido: penales; un partido: prórroga, penales | Activo |
| Scottish League Cup | Escocia | 2026 | Scottish Professional Football League (SPFL) | un partido: prórroga, penales | Activo |
| 2. liga | Eslovaquia | 2026 | Slovenský futbalový zväz / Únia ligových klubov | ida y vuelta: global, prórroga, penales | Activo |
| Premiership | Sudáfrica | 2026 | National Soccer League (Premier Soccer League) | sin eliminatorias | Activo |
| Korea Cup | Corea del Sur | 2026 | Korea Football Association (KFA, 대한축구협회) | un partido: prórroga, penales | Activo |
| Copa del Rey | España | 2026 | Real Federación Española de Fútbol | ida y vuelta: global, prórroga, penales; un partido: prórroga, penales | Activo |
| Supercopa de España | España | 2026 | Real Federación Española de Fútbol | un partido: penales | Activo |
| Türkiye Kupası | Turquía | 2026 | Türkiye Futbol Federasyonu (TFF) | un partido: prórroga, penales; ida y vuelta: puntos de los dos, global, prórroga, penales | Activo |
| TFF Süper Kupa | Turquía | 2026 | Türkiye Futbol Federasyonu (TFF) | un partido: prórroga, penales | Activo |
| UAE Pro League | Emiratos | 2026 | UAE Pro League | sin eliminatorias | Activo |
| UAE League Cup | Emiratos | 2026 | UAE Pro League | un partido: penales | Activo |
| UAE First Division League | Emiratos | 2026 | United Arab Emirates Football Association (UAE FA) | sin eliminatorias | Activo |
| UAE President's Cup | Emiratos | 2026 | United Arab Emirates Football Association (UAE FA) | un partido: penales; un partido: prórroga, penales | Activo |
| UEFA Nations League | Internacional | 2026 | Union des Associations Européennes de Football | ida y vuelta: global, prórroga, penales; un partido: prórroga, penales; un partido: penales | Activo |
| AFC Asian Cup | Internacional | 2027 | Asian Football Confederation (AFC) | un partido: prórroga, penales | Activo |
| CONMEBOL Sudamericana | Internacional | 2027 | Confederación Sudamericana de Fútbol (CONMEBOL) | ida y vuelta: puntos de los dos, global, penales; un partido: prórroga, penales | Activo |
| CAF Champions League | Internacional | 2026 | Confédération Africaine de Football (CAF) | ida y vuelta: global, goles fuera, penales | Activo |
| CONMEBOL Libertadores | Internacional | 2027 | Confederación Sudamericana de Fútbol (CONMEBOL) | ida y vuelta: puntos de los dos, global, penales; un partido: prórroga, penales | Activo |
| Concacaf Champions Cup | Internacional | 2027 | Confederation of North, Central America and Caribbean Association Football (Concacaf) | ida y vuelta: global, goles fuera, prórroga, penales; un partido: prórroga, penales | Activo |
| AFC Champions League Elite | Internacional | 2026 | Asian Football Confederation (AFC) | un partido: prórroga, penales; ida y vuelta: global, prórroga, penales | Activo |
| AFC Champions League Two | Internacional | 2026 | Asian Football Confederation (AFC) | un partido: prórroga, penales; ida y vuelta: global, prórroga, penales | Activo |
| CAF Confederation Cup | Internacional | 2026 | Confédération Africaine de Football (CAF) | ida y vuelta: global, goles fuera, penales | Activo |
| Africa Cup of Nations qualification | Internacional | 2027 | Confédération Africaine de Football (CAF) | ida y vuelta: global, goles fuera, penales | Activo |
| UEFA European Under-21 Championship | Internacional | 2027 | Union des Associations Européennes de Football | un partido: prórroga, penales | Activo |
| UEFA Women's Champions League | Internacional | 2026 | Union des Associations Européennes de Football | un partido: prórroga, penales; ida y vuelta: global, prórroga, penales | Activo |
| CONCACAF Nations League | Internacional | 2025 | Confederation of North, Central America and Caribbean Association Football (Concacaf) | ida y vuelta: global, goles fuera, prórroga, penales; un partido: penales; un partido: prórroga, penales | Activo |
| AFC Challenge League | Internacional | 2026 | Asian Football Confederation (AFC) | un partido: prórroga, penales; ida y vuelta: global, prórroga, penales | Activo |
