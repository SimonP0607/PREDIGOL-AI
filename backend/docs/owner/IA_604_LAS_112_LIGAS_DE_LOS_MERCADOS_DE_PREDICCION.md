# IA-604 · Las 112 ligas que muestran Kalshi, Polymarket o Smarkets y no seguíamos

**Estado (27-dic-2026): escritas en cuatro tandas, las 112 con su ficha (IA-605 a IA-607). La primera (43) se sigue desde el 27-dic-2026 a las 5:18 p. m. de Colombia. Las otras tres entran con una orden cada una.**

## Qué pidió el dueño

27-dic-2026: «VAMOS A AGREGAR LAS LIGAS FALTANTES QUE ESTOS MUESTRAN Y ACOPLARLAS A TODO EL RESTO DE LIGAS TAL CUAL COMO LLEVAMOS LAS ACTUALES EN EL SISTEMA».

## Qué muestran los tres sitios

279 competiciones distintas, leídas a mano el 27-dic-2026 contra el catálogo del proveedor (`config/market/exchanges.yaml`, IA-603).

| | Competiciones |
|---|---:|
| Ya las seguíamos | 156 |
| Faltaban y el proveedor las tiene | **112** |
| El proveedor no las tiene | 11 |

El Excel con las tres listas se le entregó al dueño el 27-dic-2026.

## Las fechas

| Tanda | Nivel | Qué lleva | Competiciones | Fecha dicha al dueño | Historia |
|---:|---:|---|---:|---|---|
| 10 | 14 | Las ligas que se juegan ahora | 43 | 29-dic-2026 | temporada en curso y 3 antes |
| 11 | 15 | Copas en juego, juveniles, reservas y el Mineiro (empieza el 3-ene) | 28 | 31-dic-2026 | temporada en curso y 2 antes |
| 12 | 16 | Las que vuelven en 2027 | 29 | 3-ene-2027 | última temporada y 3 antes |
| 13 | 17 | Selecciones y torneos por ediciones | 12 | 6-ene-2027 | última edición y 2 antes |

## Con qué entra cada una

Igual que las 200 que ya se siguen, sin nada aparte:

- **Desde el primer día:** calendario, resultados, tabla, cuotas de las casas donde el proveedor las da, alineaciones, escudos, noticias y crónica básica. Su nombre en español y en inglés, en la página, en la crónica y en el buscador.
- **Con su historia cargada:** cara a cara, forma, fuerza de cada equipo, y las cifras de resultado y goles.
- **La probabilidad y los picks:** cuando la liga pasa las mismas pruebas que las demás. Ninguna puerta cambia.
- **Su reglamento** (ascensos, descensos, formato, desempates): se lee liga por liga en la semana siguiente a su tanda. Hasta entonces no se cuenta qué se juega cada equipo. La primera tanda ya tiene 25 activos (IA-610).

**Lo que no van a tener.** En 95 de las 112 el proveedor no da estadísticas de equipo: ahí no hay córners, tiros ni posesión, y por tanto ninguna probabilidad de esos mercados. En 61 no da cuotas de casas: sus precios serán los de Kalshi, Polymarket o Smarkets. En 10 no da alineaciones. Las columnas de abajo dicen cuáles.

## Qué cambia en el código

| Dónde | Qué |
|---|---|
| `config/expansion.yaml` | 99 candidatas nuevas (13 ya lo eran) y las tandas 10 a 13 |
| Migración 0208 | `raw.backfill_tasks` admite los niveles 14 a 99. Antes se paraba en el 13 y la historia de la tanda 10 se habría negado |
| `competition_words.py`, `matches.json` (es, en) | El nombre de cada una, y el país cuando otra competición lleva el mismo («Premier League de Bangladés») |
| `localized.py` | Alias para el buscador: «Mundial femenino», «Primera RFEF», «Liga F» |
| `config/coverage/prioridad_editorial.yaml` | Las 108 que no estaban, con prioridad P3, la del resto de ligas seguidas |

**Lo que cuesta al proveedor.** Medido el 27-dic-2026: 6 peticiones por liga y 25 por partido al día. En los últimos 16 días se gastaron entre 8.895 y 22.137 de las 75.000 diarias del plan. Caben las cuatro tandas en el mismo plan.

**Lo que cuesta en investigación.** El sobre del mes de Exa y de Claude no crece. Mientras una liga no tenga su hoja va en el nivel C o D de `research-order-v1`, detrás de las ligas nacionales que ya se siguen (A y B). Al escribir su hoja, su división le dará nivel: ese día se mira que no le quite sitio a las de siempre (eje 11, prioridad de ligas).

## Su nivel de datos se cuenta desde que se siguen (IA-623, 28-dic-2026)

La primera noche, la matriz de disponibilidad puso «D» a las 43 ligas de la primera tanda: «0 de 111 partidos con cuotas». Eran partidos jugados desde el 5 de octubre, antes de que nadie mirara sus cuotas. La nota no la ve el lector, pero decide cuánto se pide de cada club: con «D», solo la plantilla y el técnico; ni los fichajes ni los perfiles que faltan.

La ventana de cuotas de una competición se abre ahora el día en que PrediGol empieza a seguirla (el momento en que se guarda su primer partido) o el 5-oct, lo que sea más tarde. Medido en producción, solo lectura:

| | Hoy | Con la regla |
|---|---:|---:|
| Las 43 nuevas: «D», lo mínimo | 43 | 12 (sin alineaciones que contar) |
| Las 43 nuevas: «C*», con fichajes y perfiles | 0 | 31 |
| Las que entraron en noviembre y suben | — | 14 (Primera B de Colombia, Primera de Uruguay, Primera B de Chile, Primera Nacional, Liga de Expansión, K League 2…) |

Nada de lo que ve un lector cambia por la nota. Un nivel baja solo tras dos noches seguidas (regla 4): de «D» a «sin muestra» se llega en la segunda pasada.

## Cómo entra una tanda

Con el despliegue hecho, en el servidor. N es la tanda (10 a 13) y T su nivel (14 a 17):

1. `docker exec -w /app predigol-worker python -m scripts.expand_leagues --batch N`. No escribe nada. Se niega si el nombre o el país de una liga no es el del archivo.
2. La misma orden con `--apply`. Desde ahí se siguen.
3. `python -m scripts.migration plan --tiers T --depth 3` (2 en las tandas 11 y 13): lo que costará la historia, sin pedir nada.
4. `… seed --tiers T --depth 3 --yes` y `… run --yes --until-done`.
5. `python -m scripts.backfill_competition_media --apply`: el escudo de cada una y la bandera de su país (sin él salen sus iniciales). Y `python -m scripts.sync_teams --scopes-only`: pone como de selecciones las que lo son. Ninguna de las dos pide nada al proveedor.
6. Se comprueba en la página: nombre, escudos, tabla, cuotas y crónica de un partido de cada liga.
   Una liga cuya temporada en curso lleva ya el número del año siguiente (Vietnam, Bangladés) recibe su calendario en la siguiente vuelta de `fixtures_sync`, cada seis horas.
7. Un día después: peticiones gastadas y partidos sin cuota.

**Vuelta atrás:** `python -m scripts.expand_leagues --batch N --untrack --apply`. Se dejan de seguir. Los partidos y la historia se quedan.

## Las 112

K = Kalshi, P = Polymarket, S = Smarkets. Las tres últimas columnas dicen lo que el proveedor declara en alguna temporada desde 2025 (27-dic-2026).

### Tanda 10 (nivel 14): las que se juegan ahora — 43, 29-dic-2026

| Id | Competición | País | La muestran | Alineaciones | Estadísticas | Cuotas de casas |
| ---: | --- | --- | --- | :-: | :-: | :-: |
| 310 | Superliga de Albania | Albania | S | sí | no | sí |
| 186 | Ligue 1 de Argelia | Argelia | S | sí | no | sí |
| 190 | A-League femenina | Australia | K S | sí | no | sí |
| 419 | Premier League de Azerbaiyán | Azerbaiyán | P S | sí | no | sí |
| 418 | Segunda División de Azerbaiyán | Azerbaiyán | P S | sí | no | sí |
| 398 | Premier League de Bangladés | Bangladés | S | sí | no | sí |
| 417 | Premier League de Baréin | Baréin | S | no | no | sí |
| 146 | Superliga femenina de Bélgica | Bélgica | S | sí | no | sí |
| 346 | Segunda División de Chequia | Chequia | K | sí | no | no |
| 589 | Premier League de Taiwán | China Taipéi | P | sí | no | no |
| 162 | Primera División de Costa Rica | Costa Rica | P S | sí | no | sí |
| 370 | Primera División de El Salvador | El Salvador | S | sí | no | sí |
| 184 | League Two de Escocia | Escocia | S | sí | no | sí |
| 373 | PrvaLiga | Eslovenia | K P | sí | no | no |
| 142 | Liga F | España | K | sí | no | no |
| 435 | Primera Federación (Grupo 1) | España | P | sí | sí | sí |
| 436 | Primera Federación (Grupo 2) | España | P | sí | sí | sí |
| 110 | Cymru Premier | Gales | S | sí | no | sí |
| 494 | Superliga 2 | Grecia | S | sí | no | sí |
| 339 | Liga Nacional de Guatemala | Guatemala | P S | sí | no | sí |
| 234 | Liga Nacional de Honduras | Honduras | S | sí | no | sí |
| 380 | Premier League de Hong Kong | Hong Kong | K S | sí | no | sí |
| 275 | Segunda División de Indonesia | Indonesia | P S | sí | no | sí |
| 274 | Superliga de Indonesia | Indonesia | K P S | sí | sí | sí |
| 699 | Women's Super League 2 | Inglaterra | P S | sí | no | sí |
| 408 | Premiership de Irlanda del Norte | Irlanda del Norte | P S | sí | no | sí |
| 382 | Liga Leumit | Israel | K | sí | no | sí |
| 138 | Serie C de Italia (Grupo A) | Italia | K P S | sí | no | sí |
| 942 | Serie C de Italia (Grupo B) | Italia | K P S | sí | no | sí |
| 943 | Serie C de Italia (Grupo C) | Italia | K P S | sí | no | sí |
| 322 | Premier League de Jamaica | Jamaica | S | sí | no | sí |
| 387 | Liga de Jordania | Jordania | S | sí | no | sí |
| 278 | Super League de Malasia | Malasia | K S | sí | no | sí |
| 200 | Botola Pro | Marruecos | K P S | sí | sí | sí |
| 588 | Liga Nacional de Myanmar | Myanmar | S | sí | sí | no |
| 673 | Liga MX Femenil | México | K S | sí | no | sí |
| 91 | Eredivisie femenina | Países Bajos | K | sí | no | sí |
| 492 | Tweede Divisie | Países Bajos | K | sí | sí | sí |
| 368 | Premier League de Singapur | Singapur | K | sí | no | no |
| 208 | Challenge League | Suiza | S | sí | no | sí |
| 297 | Thai League 2 | Tailandia | S | no | no | sí |
| 202 | Ligue 1 de Túnez | Túnez | S | sí | no | sí |
| 340 | V.League 1 | Vietnam | K S | sí | no | sí |

### Tanda 11 (nivel 15): copas en juego, juveniles, reservas y el Mineiro — 28, 31-dic-2026

| Id | Competición | País | La muestran | Alineaciones | Estadísticas | Cuotas de casas |
| ---: | --- | --- | --- | :-: | :-: | :-: |
| 708 | Supercopa de Albania | Albania | S | sí | no | sí |
| 421 | Division di Honor | Aruba | S | sí | sí | sí |
| 420 | Copa de Azerbaiyán | Azerbaiyán | P | sí | no | no |
| 811 | Copa Federación de Bangladés | Bangladés | S | sí | no | sí |
| 1049 | Copa del Rey de Baréin | Baréin | S | no | no | sí |
| 629 | Campeonato Mineiro | Brasil | P | sí | no | no |
| 680 | Copa de Eslovaquia | Eslovaquia | K | sí | no | no |
| 375 | Copa de Eslovenia | Eslovenia | K | sí | no | no |
| 199 | Copa de Grecia | Grecia | K P S | sí | sí | sí |
| 544 | Copa FA de Hong Kong | Hong Kong | K | sí | no | no |
| 716 | Senior Shield | Hong Kong | S | sí | no | sí |
| 871 | Copa Premier League sub-21 | Inglaterra | S | sí | no | sí |
| 697 | Copa de la Liga femenina de Inglaterra | Inglaterra | K | sí | no | no |
| 703 | Liga de Desarrollo sub-21 | Inglaterra | S | sí | no | sí |
| 702 | Premier League 2 (sub-21) | Inglaterra | S | sí | no | sí |
| 1129 | Campeonato de Clubes de la ASEAN | Internacional | P | sí | no | no |
| 1039 | Copa Internacional Premier League (sub-21) | Internacional | S | sí | no | sí |
| 1191 | Copa de Europa femenina de la UEFA | Internacional | K P | sí | sí | no |
| 1123 | Supercopa Emiratos-Catar | Internacional | S | sí | no | sí |
| 385 | Copa Toto de Israel | Israel | K | sí | no | no |
| 384 | Copa del Estado de Israel | Israel | K S | sí | no | sí |
| 659 | Supercopa de Israel | Israel | K | sí | no | no |
| 891 | Coppa Italia de la Serie C | Italia | K | sí | no | no |
| 1171 | Coppa Italia femenina | Italia | S | no | no | no |
| 720 | Copa del Emir de Kuwait | Kuwait | S | sí | no | sí |
| 732 | Copa de Serbia | Serbia | K | sí | no | no |
| 1254 | Premier League 2 (reservas) | Singapur | S | no | no | no |
| 298 | Copa FA de Tailandia | Tailandia | S | sí | no | no |

### Tanda 12 (nivel 16): las que vuelven en 2027 — 29, 3-ene-2027

| Id | Competición | País | La muestran | Alineaciones | Estadísticas | Cuotas de casas |
| ---: | --- | --- | --- | :-: | :-: | :-: |
| 131 | Primera B Metropolitana | Argentina | S | sí | no | sí |
| 116 | Premier League de Bielorrusia | Bielorrusia | P | sí | sí | no |
| 75 | Serie C de Brasil | Brasil | K P | sí | no | no |
| 259 | Campeonato Canadiense | Canadá | P | sí | no | no |
| 170 | China League One | China | K P | sí | no | no |
| 171 | Copa de China | China | P | sí | no | no |
| 1095 | Copa USL | Estados Unidos | K | sí | no | no |
| 866 | Partido de las Estrellas de la MLS | Estados Unidos | K | no | no | no |
| 489 | USL League One | Estados Unidos | K P | sí | no | no |
| 1130 | USL Super League femenina | Estados Unidos | K | sí | no | no |
| 329 | Premium Liiga | Estonia | P | sí | no | no |
| 246 | Copa de Finlandia | Finlandia | K | sí | no | no |
| 1087 | Ykkösliiga | Finlandia | K | sí | no | no |
| 327 | Erovnuli Liga | Georgia | P | sí | sí | no |
| 885 | Campeones Cup | Internacional | P | sí | no | no |
| 164 | Besta deild | Islandia | P | sí | no | no |
| 367 | Betri deildin | Islas Feroe | K P | sí | no | no |
| 491 | Copa de las Islas Feroe | Islas Feroe | K | sí | no | no |
| 974 | Supercopa de la Serie C | Italia | K | no | no | no |
| 497 | Japan Football League | Japón | S | no | no | no |
| 389 | Premier League de Kazajistán | Kazajistán | P | sí | sí | no |
| 365 | Virsliga | Letonia | K P | sí | sí | no |
| 362 | A Lyga | Lituania | P | sí | no | no |
| 104 | Segunda División de Noruega | Noruega | K P | sí | no | no |
| 501 | Copa Paraguay | Paraguay | K | sí | no | no |
| 1232 | Copa de la Liga de Perú | Perú | K | sí | sí | no |
| 563 | Ettan (Norte) | Suecia | K | sí | no | no |
| 564 | Ettan (Sur) | Suecia | K | sí | no | no |
| 369 | Super League de Uzbekistán | Uzbekistán | P | sí | no | no |

### Tanda 13 (nivel 17): selecciones y torneos por ediciones — 12, 6-ene-2027

| Id | Competición | País | La muestran | Alineaciones | Estadísticas | Cuotas de casas |
| ---: | --- | --- | --- | :-: | :-: | :-: |
| 666 | Amistosos de selecciones femeninas | Internacional | K | sí | no | no |
| 24 | Campeonato de la ASEAN | Internacional | K P | sí | no | no |
| 28 | Campeonato de la SAFF | Internacional | K | sí | no | no |
| 1189 | Campeonato femenino de la ASEAN | Internacional | P | sí | no | no |
| 1164 | Champions League femenina de la CAF | Internacional | K | sí | no | no |
| 960 | Clasificación a la Eurocopa | Internacional | P | sí | sí | no |
| 1083 | Clasificación a la Eurocopa femenina | Internacional | P | sí | no | no |
| 880 | Eliminatorias al Mundial femenino de Europa | Internacional | P | sí | sí | no |
| 743 | Eurocopa femenina | Internacional | P | sí | sí | no |
| 913 | Finalissima | Internacional | K | no | no | no |
| 8 | Mundial femenino | Internacional | K P | no | no | no |
| 920 | Mundial femenino Sub-20 | Internacional | P | sí | no | no |
