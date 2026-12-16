# IA-401 · Las webs de casas de apuestas dejan de ser fuente de noticias

*Intelligence, 16-dic-2026. Decisión del dueño: «SI EXCLÚYELOS y me dices qué sitios excluiste».*

## Por qué

Exa trae artículos de los blogs de las casas de apuestas y de las webs de pronósticos. Son previas escritas para vender apuestas, a menudo con rumores sin fuente. La lista de exclusión del 16-nov ya bloqueaba esa clase de sitios, pero estos dominios no estaban en ella, y algunos llegaron a crónicas de lectores. **Las cuotas no cambian:** siguen siendo solo el precio con el que se comparan las probabilidades.

## Qué hace

- **Nueva lista de exclusión v2** (`exclusion_dominios_2026-12-16.csv`): la del 16-nov byte a byte, más 46 dominios en la clase que ya se bloquea.
- **Un dominio bloquea sus subdominios:** `bet365.com` bloquea news.bet365.com y `1xbet.kz` bloquea tribuna.1xbet.kz.
- **Cómo se buscaron:** en `ai.evidence` de los últimos 60 días, todo dominio con una palabra de apuestas (bet, apuesta, pronóstico, odds, tips…). Revisé uno por uno los que la lista no bloqueaba.
- **Lo que NO se bloquea, aunque lleve «bet» en el nombre:**
  - la web oficial del Real Betis (realbetisbalompie.es) y MundoBetis;
  - Betevé, la televisión pública de Barcelona;
  - una web de aficionados del Kaiserslautern (der-betze-brennt.de).
- **Dudosos que no entraron:** predict.game, predictable.world y betacup.net. Se revisan si vuelven a aparecer.

## Los 46 dominios excluidos

Piezas en 60 días entre paréntesis.

1. **Casas de apuestas y sus blogs:**
   - bet365.com (34, el blog news.bet365.com);
   - bet365.de (12);
   - 1xbet.kz (16, tribuna.1xbet.kz);
   - 1xbet.tv (2);
   - sportybet.news (29);
   - bwin.it (4);
   - superbet.ro (2);
   - kingbet.net (1);
   - olimpbet.kz (3);
   - betflag.it (1).
2. **Pronósticos y tips:**
   - wmrtips.com (150, en 52 partidos);
   - footybets.io (74);
   - pronosticdufoot.com (36);
   - apuestasganadas.com (13);
   - pronosticos.co (12);
   - t1x2.net (10);
   - topfootballtipster.com (10);
   - predictvantage.com (9);
   - oufbet.fr (8);
   - pariuri1x2.ro (6);
   - footballbetbuilder.co.uk (6);
   - afropredict.com (5);
   - bettorboss.com (4);
   - justyourbet.com (3);
   - eflbets.com (3);
   - bagabet.com (2);
   - betsuites.com (2);
   - kickscore.bet (2);
   - mrfixitstips.co.uk (2);
   - mybets.today (2);
   - nofluffpicks.com (2);
   - oracle7prediction.com (2);
   - supapicks.com (2);
   - tipstercompetition.com (1);
   - tipstergrid.com (1);
   - pronosticosfutbol.ai (1);
   - xbets.ro (1);
   - euwintips.com (1).
3. **Comparadores, ofertas y noticias para apostar:**
   - oddschecker.com (5);
   - freebets.com (6);
   - casasdeapuestas.com (6);
   - casadeapuestasperu.pe (3);
   - apuestasbono.com (4);
   - thetopbookies.com (2);
   - newsedge.bet (10);
   - bettingnews.baroneracing.com (6).

La lista del 16-nov ya bloqueaba, entre otros, news.bet365.es, news.bet365.it, betfair.es, tipsters.net y forebet.com.

## Lo que queda

Las piezas que estos dominios ya habían dejado en partidos de los próximos días siguen guardadas hasta que esos partidos se juegan. La búsqueda nueva ya no las trae.

## Despliegue

Sin interruptor ni migración. Después del despliegue:

1. `python -m scripts.ia_sources_load load` carga la v2, que entra en vigor desde ese momento.
2. `python -m scripts.ia_sources_load sign-exclusion --reason "…" --confirm-owner` registra la firma del dueño con sus palabras del 16-dic.

La v1 sigue en la base y en el repositorio.
