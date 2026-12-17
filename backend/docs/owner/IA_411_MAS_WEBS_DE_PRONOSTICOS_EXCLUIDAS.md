# IA-411 · Cincuenta webs de apuestas y pronósticos más, fuera de las fuentes de noticias

*Intelligence, 16-dic-2026. Sigue a IA-401 (lista v2, decisión del dueño del 16-dic: «SI EXCLUYELOS»). **La lista v3 se carga y se firma solo con la palabra del dueño sobre esta lista.***

## Por qué

IA-401 buscó las webs de apuestas por el nombre del dominio. Muchas no llevan ninguna palabra de apuestas en el nombre y se reconocen por la dirección de la página: `/predictions/`, «pronostico», «palpite», «prognoz», «soi kèo». Una de ellas, scorelineoracle.com, llegó a una crónica de lectores el 16-dic. Escriben previas para vender apuestas, como las de la v2.

## Cómo se buscaron

- En `ai.evidence` de los últimos 60 días: todo dominio con una palabra de apuestas en el nombre, o con páginas cuya dirección es de apuestas o pronósticos. Salieron 196 dominios; 84 ya estaban bloqueados.
- Los 112 restantes, leídos uno por uno por sus direcciones. Se bloquean solo los que no traen más que previas para apostar.

## Qué hace

- **Lista de exclusión v3** (`exclusion_dominios_2026-12-16_v3.csv`, `excl-v3-2026-12-16-8afce897e7e3`): 50 dominios más en la clase `apuestas_o_pronosticos`, que ya se bloquea.
  - Siete estaban en la lista como dudosos («revisar»): tramscore.com, geekinco.com, dailysports.net, footballpark.com, leaguelane.com, soccersite.com y kickoffhour.com. Revisados, su fila cambia de clase y de motivo, y nada más.
  - Los otros 43 se añaden al final. El resto de la v2 queda byte a byte, y la v2 sigue fijada (`EXCLUSION_V2`).
- **Un dominio bloquea sus subdominios:** `snai.it` bloquea sportnews.snai.it y `betcity.nl` bloquea club.betcity.nl.
- **De dos periódicos, solo su sección de apuestas:** sportwetten.bild.de y paris-sportifs.lefigaro.fr. bild.de y lefigaro.fr no cambian; tampoco statsbench.com (solo se bloquea su blog de pronósticos).

## Los 50 dominios

Piezas y partidos en 60 días.

| Web | Piezas | Partidos |
|---|---|---|
| tramscore.com | 45 | 15 |
| blog.statsbench.com | 41 | 10 |
| theyscored.com | 39 | 12 |
| kickjolly.com | 33 | 6 |
| scorelineoracle.com | 30 | 17 |
| sportwetten.bild.de | 29 | 11 |
| geekinco.com | 25 | 15 |
| dailysports.net, wetttipps-heute.com | 14 cada una | 6 y 3 |
| buli-tipphilfe.de, apostaganha.com, okaygoal.com, aposta10.com, ketquatructuyen.net | 12 cada una | 3, 6, 1, 5 y 5 |
| footballpark.com | 9 | 6 |
| leaguelane.com | 7 | 4 |
| soccersite.com, paris-sportifs.lefigaro.fr | 6 cada una | 6 y 3 |
| kickoffhour.com, sportstats.ru, livethethao.com | 5 cada una | 2, 3 y 1 |
| apostaslegais.pt, wette.de, vseprosport.by, cricketnews.com | 4 cada una | 2, 1, 1 y 1 |
| feedinco.com, footballfanager.com, snai.it, 7bong.es | 3 cada una | 1 |
| kladionica.biz, betcity.nl, bravoscores.com, lines.com, sport-pulse.com, foresportia.com, assopoker.com, pariurix.com | 2 cada una | 1 (bravoscores.com, 2) |
| mozzartsport.co.ke, scommesse.io, scommessepro.it, metaratings.by, lotterytom.com, winabettips.com, sportytrader.es, sportytrader.nl, tiporacle.com, wettfreunde.net, apostaganhabr.com, hrk.hr, xg.football | 1 cada una | 1 |

## Lo que NO se bloquea

- **Medios con una sección de apuestas o con previas que dan un pronóstico:** Sports Mole, Marca, As, Mundo Deportivo, SI, NBC Sports, thethao247.vn, telecomasia.net, ToffeeWeb y otros. Bloquear el dominio quitaría también sus noticias; quitar solo la sección necesitaría una regla por dirección, que el dueño decide aparte.
- **Lo que lleva «bet» o «tips» y no es de apuestas:** Betevé, der-betze-brennt.de y las «alineaciones probables» («Startelf-Tipps», «predicted XI»).
- **Dudosos que siguen fuera:** predictable.world, betacup.net, predict.game, sporthot.ru y roundtable.io.
- **Las cuotas no cambian.**

## Despliegue

Sin interruptor ni migración. Desplegar el código no cambia nada: la política lee la lista cargada en la base, que sigue siendo la v2 hasta el paso 1.

1. Con la palabra del dueño: `python -m scripts.ia_sources_load load` carga la v3, que entra en vigor.
2. `python -m scripts.ia_sources_load sign-exclusion --reason "…" --confirm-owner` registra la firma del dueño con sus palabras.
3. `check-url` de varias de las 50 y de bild.de, lefigaro.fr y realbetisbalompie.es.
