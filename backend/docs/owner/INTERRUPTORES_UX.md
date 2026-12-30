# Interruptores de la capa de usuario (plan de cierre UX, fase 0 · UX-003)

*Un solo lugar para saber qué está encendido, qué nace apagado y qué tarea del dueño lo enciende. Las explicaciones largas están
en la guía de cada fase; aquí solo está el mapa. Los valores reales viven en `/etc/predigol/app.env` (root, 600) y nunca en Git ni en
un chat. La plantilla con todas las líneas es `deploy/vps/app.env.example`; una prueba (`tests/unit/test_user_layer_map.py`) impide
que una variable de esta tabla falte en la plantilla o desaparezca del código.*

## Cómo se cambia uno

Si está en `deploy/vps/switches.conf`, con una orden (SEG-034): `sudo predigolctl switch set FBI_MY_BOOKS=1 --why "Cada quien elige sus casas en su perfil"`, y `switch off FBI_MY_BOOKS --why "…"`
para volver atrás. Hace los dos primeros pasos de esta lista y, si algo no queda bien, los deshace. Los demás, a mano:

1. Editar la línea en `/etc/predigol/app.env` (con la copia fechada y el candado de siempre).
2. Recrear lo que la lee, según la columna «Lo lee»: `predigolctl up` recrea lo que cambió. Cada guía dice qué contenedores.
3. Comprobar en la app (con la cuenta del dueño) que se ve lo que debe y anotarlo en el estado del plan.

Los secretos (claves de Resend, de Sentry, VAPID, tokens) se escriben en el servidor, nunca se pegan en el chat.

## Los que nacen apagados

| Interruptor | Fase | Lo lee | Qué enciende | Se enciende con |
| --- | --- | --- | --- | --- |
| `FBI_CONSENT_GATE` | A4, UX-531 | API y mensajero | **Encendido sin línea:** las cuatro casillas al primer ingreso y ante un cambio material de los textos | Nada: los tres textos son definitivos desde UX-531. `0` la quita; `drafts` es solo para QA |
| `FBI_EMAIL_SEND` | A5 | Mensajero | Que los correos de la cola salgan por Resend | Resend y DNS (P2, P3) y la prueba a Gmail y Outlook |
| `FBI_RESEND_API_KEY`, `FBI_RESEND_WEBHOOK_SECRET` | A5 | Mensajero (clave), API (webhook) | La clave de envío y el secreto de los rebotes | P2 |
| `FBI_EMAIL_FROM`, `FBI_EMAIL_REPLY_TO` | A5, UX-528 | Mensajero (y API, la respuesta) | Remitente en el subdominio de envío. La dirección de respuesta, sin línea, es la de `src/fbi/customer/contact.py`, cuando el buzón exista | P2, P3 |
| `FBI_SELF_SERVICE` | A7 | API y mensajero | Invitaciones, recuperar contraseña y desbloqueo por enlace | Encendido el 27-dic-2026 a las 2:15 a. m. Revisado por Seguridad el 26-dic-2026 (SEG-042) |
| `FBI_SIGNUP` | UX-038 | API | Que una persona cree su propia cuenta (`/register`) y confirme su correo. Solo abre si además están el correo (`FBI_SELF_SERVICE`), la puerta de consentimientos final (`FBI_CONSENT_GATE=1` y sin textos en borrador), la membresía exigida (`FBI_MEMBERSHIP_ENFORCE=1`) y el pago listo (titular y llave Bre-B o QR, un precio y los términos de compra sin borrador: lo mismo que mantiene cerrado el «ya pagué», UX-099); si falta algo, la puerta sigue cerrada y la web no ofrece «Crear cuenta». Guía `REGISTRO_PROPIO_UX_038.md` | Textos legales definitivos (P5), correo con su prueba real, y la solicitud de acceso con pago manual lista |
| `FBI_SIGNUP_DAILY_CAP`, `FBI_SIGNUP_PURGE` | UX-038 | API y mensajero | El tope diario de cuentas nuevas (100 si falta; al llegar, la puerta se pausa sola) y el cierre de las cuentas que nunca confirmaron su correo en siete días (`dry` cuenta, `on` cierra, `off` no hace nada) | Opcionales; `FBI_SIGNUP_PURGE=on` tras mirar un par de días el conteo en `dry` |
| `FBI_PRODUCT_EVENTS` | A6 | API y mensajero | Registrar el uso (`consent` solo con quien lo permite, `on` a todos) | La casilla de analítica ya existe (UX-008); queda la decisión del abogado (P5) para `on` |
| `FBI_MEMBERSHIP_ENFORCE` | A8 | API | Que una membresía vencida, suspendida o inexistente limite el acceso | Precio y términos listos (P6) y cada cuenta viva con su periodo: desde UX-063 una cuenta sin periodo también queda limitada (403 `membership_required`), porque quien se registra no recibe prueba gratis; para las cuentas que ya existían, `python -m scripts.accounts grant-trial --days N --reason «…» --apply` (UX-086) les da una prueba temporal sin tocar a nadie más |
| `FBI_SUPPORT_WHATSAPP` | A8, A14, UX-528 | API y mensajero | **Encendido sin línea:** el botón de renovar, el contacto de Ayuda y los correos de membresía llevan el número que dio el dueño (`src/fbi/customer/contact.py`) | Nada. Otro número lo cambia; `off` lo quita |
| `FBI_PAYMENT_HOLDER`, `FBI_PAYMENT_BREB_KEY`, `FBI_PAYMENT_QR_FILE` | UX-090 | API | Los datos para pagar: el nombre del titular, la llave Bre-B y la imagen del QR de Nequi (una ruta como `/app/data/payment/nequi.png`; la imagen va en `/srv/predigol/payment/` del servidor, PNG, JPG o WebP de hasta 2 MB). Mientras falten (el titular y, al menos, la llave o el QR), el precio o los términos de compra definitivos, el aviso «ya pagué» no se abre y la web no muestra ningún dato de pago | El dueño: titular, llave y QR; el abogado: términos de compra definitivos (P5) |
| `FBI_AI_USER_MONTHLY_BUDGET_USD`, `FBI_USER_NARRATIVE` | A11, UX-025 | Worker y API | La crónica de cada partido escrita con IA (`shadow` y luego `on`; guía `CRONICA_UX_025.md`) | P8 (presupuesto de 20 US$ aprobado) y la revisión de unas 50 crónicas |
| `FBI_TRANSPARENCY` | A12 | API | La página de Transparencia para los lectores | P9 (el dueño la revisa) |
| `FBI_ODDS_STATUS` | Plan maestro 2026, ola 8 (BE-038, UX-123) | API | «Estado de los precios» (`/odds/status`) y su enlace desde Cuotas | Cuando el dueño lo revise en producción; tiene más sentido junto al explorador de Cuotas (`FBI_ODDS_EXPLORER`) |
| `FBI_HELP_ASSISTANT` | Plan maestro 2026, ola 11 (UX-128) | API | El asistente de Ayuda: responde solo con el contenido de Ayuda y del glosario; nunca sobre un pick ni una apuesta | El dueño revisa sus textos |
| `FBI_TELEGRAM_CHANNEL_URL` | Plan maestro 2026, ola 11 (UX-128) | API | El canal oficial de Telegram en el contacto de Ayuda. Solo aparece con el enlace público (`https://t.me/…`) **y** con `telegram` en `FBI_SUPPORT_CHANNELS` | El dueño tiene el enlace oficial del canal (es público: no es un secreto) |
| `FBI_NEWS_CARRIED` | Quinto eje del dueño (IA-572) | API | En la pestaña Noticias de un partido, aparte de las noticias: quién fue baja en un partido anterior de su equipo y no ha tenido noticia nueva desde entonces («Sin noticia nueva»). La API lo manda; la web lo dibuja cuando UX haga la vista | El dueño leyó la muestra y dijo sí el 26-dic-2026; se enciende con la vista de UX (`IA_572_SIN_NOTICIA_NUEVA_EN_NOTICIAS.md`) |
| `FBI_NEWS_SWEEP` | Quinto eje del dueño (IA-585) | worker | Barre la prensa cada tres horas y guarda las noticias generales de fútbol, con titular propio, tipo, certeza y nivel. No se ve por sí solo: las enseña la página de Noticias de `FBI_NEWS_V2` | El sí del dueño a la Muestra 3 (tope de US$15 al mes); la página se enciende cuando UX la haya revisado con noticias reales (`IA_585_NOTICIAS_GENERALES.md`) |
| `FBI_NEWS_FEED` | Plan maestro 2026, ola 13 (BE-040, UX-130) | API | La sección Noticias (`/news`) y su entrada en «Más» | Hay noticias reales leyéndose (`FBI_NEWS_USERS` encendido) y el dueño la revisó |
| `FBI_INBOX` | Plan maestro 2026, ola 14 (BE-041, UX-131) | API y mensajero | La bandeja de Avisos (`/inbox`) y la campana: lo que ya se envió al lector, con leído y sin leer | La migración 0137 ya está desplegada y el dueño la revisó |
| `FBI_ODDS_BY_MATCH` | Plan maestro unificado (BE-045, UX-141) | API | Cuotas abre en la vista «Por partido» (láminas C01, C02, C06) con «Mi parlay» al lado; el explorador por familias sigue a un toque («Por mercado») | La sesión UX lo enciende tras verificarlo (cubierto por la aprobación del plan del 16-nov-2026). **Encendido el 16-nov-2026, 22:41 UTC** |
| `FBI_NAV_V2` | Plan maestro unificado (BE-045, UX-152) | API | Barra del teléfono Inicio · Partidos · Noticias · Picks · Más y la barra de escritorio nueva (D-01, D-02) | Aprobado (D-01, D-02); se enciende tras verificarlo. **Encendido el 16-nov-2026, 22:41 UTC** |
| `FBI_SEARCH` | Plan maestro unificado (BE-045, UX-153) | API | El buscador global del lector en la barra superior (maqueta 14) | Se enciende tras verificarlo. **Encendido el 16-nov-2026, 22:41 UTC** |
| `FBI_PROFILES` | Plan maestro unificado (BE-045, UX-154 a UX-157) | API | Las páginas de club, selección y jugador, y «Equipos» (maquetas 11–13, D-03) | Se enciende tras verificarlo con datos reales. **Encendido el 16-nov-2026, 22:41 UTC** |
| `FBI_NEWS_V2` | Plan maestro unificado (BE-045, UX-158 a UX-161) | API | Noticias como la dibujan las maquetas 08–10; solo con `FBI_NEWS_FEED`. Con él encendido, la web (UX-227 a UX-229, plan de correcciones UX) lee las historias de C-06 en la portada, el buscador con filtros en la dirección, la página de cada historia y las historias del partido; mientras el servidor no tenga historias, o con cualquiera de los dos apagado, todo sigue como antes. Las historias solo muestran las palabras de PrediGol, el nombre, la hora y el enlace de cada fuente, nunca el texto, título, autor ni imagen de un artículo | Los derechos, firmados el 17-dic; las noticias generales, aprobadas por el dueño el 26-dic («pero que sean bien llamativas»), y la portada (#1214), el 27-dic. Lo enciende Intelligence el 28-dic, con `predigolctl switch` |
| `FBI_MATCH_INTELLIGENCE` | Plan maestro unificado (BE-045, UX-162 a UX-166) | API | La pestaña «Intelligence» del partido para lectores (proyección pública del contrato C-01) | **El dueño**, con la autorización de publicación de Intelligence |
| `FBI_HOME_UNIFIED` | Plan de correcciones UX (23-nov-2026) | API | One Inicio for everyone, with the «Tus favoritos» strip (plan de correcciones UX, AP-I01, decision D1) | Encendido. Sin efecto desde UX-506: la web tiene un solo Inicio y ya no lo lee. |
| `FBI_MARKETS_V3` | Plan de correcciones UX (23-nov-2026) | API | A match's markets as a bookmaker lays them out (plan de correcciones UX, AP-P08, decision D6) | The UX session turns it on after verifying it. |
| `FBI_DAY_HIGHLIGHTS` | Plan de correcciones UX (23-nov-2026) | API | «Lo más interesante de hoy» on days without picks (plan de correcciones UX, AP-K04, decision D2) | The UX session turns it on after verifying it. |
| `FBI_MY_BOOKS` | Plan de correcciones UX (23-nov-2026); BE-132 (18-dic-2026) | API | «Mis casas»: the bookmakers the reader plays at, in Perfil, Mercados and Cuotas (plan de correcciones UX, AP-P10, decision D5). Off, `/me/favorites` shows no house and a save leaves them as they are; on, a reader keeps up to 10 among the houses with a closing price in the last 30 days, each with PrediGol's id and the provider's | Only the owner turns it on (DM-08, signed on 17-dic-2026), with the kit of PM, once UX's screens are deployed. |
| `FBI_FORECAST_SEAL_READERS` | IA-404 (16-dic-2026) | API | En 1X2 y más/menos 2,5, el lector ve la cifra calibrada del sello estable (precio de los últimos 4 días) cuando la de `forecast-v1` no está calibrada por un precio de más de 6 horas; nunca una cifra sin calibrar | **Solo el dueño**: con su firma del veredicto PASA de AD-B03 v2 (IA-403). Lo enciende Intelligence con el kit |
| `FBI_FORECAST_NOMARKET_READERS` | IA-409 (16-dic-2026) | API | En más/menos 2,5 y ambos marcan, el lector ve la cifra calibrada sin cuota (`outcome-cal-v1`, AD-B11) cuando el partido no tiene ningún precio en 4 días; sin intervalo; nunca una cifra sin calibrar. Desde su firma de `outcome-cal-v2` (IA-617, AD-B15), con el nivel de cada liga, y también quién gana; no se dice en una liga donde esa cifra se aparta | **Solo el dueño**: con su firma CHAMPION del calibrador de cada mercado (IA-408). Lo enciende Intelligence con el kit |
| `FBI_FAMILY_READERS` | IA-479 (18-dic-2026) | API | Córners, tarjetas, amarillas y mitad con más goles en el pronóstico del partido: solo las líneas firmadas por el dueño, con su cifra calibrada (`champion` o `verified`); sin modelo, sin cuota justa y sin intervalo; nunca una cifra sin calibrar | **Solo el dueño**: después del diseño de UX desplegado. Lo enciende Intelligence con el kit |
| `FBI_STAKES` | Plan de correcciones UX (23-nov-2026) | API | Variable units on picks, parlays, Mis picks and Transparencia (plan de correcciones UX, AP-K07, decision D3) | Only the owner turns it on, when contract C-17 is active with calibrated models. |
| `FBI_TREND_BUILDER` | Plan de correcciones UX (23-nov-2026) | API | The parlay builder «Por tendencias» (plan de correcciones UX, AP-L02, decision D7) | Only the owner turns it on, after Intelligence validates contract C-18. |
| `FBI_PLAYERS_HUB` | Módulo Jugadores, fase 3 (UX-339, 21-dic-2026) | API | The section «Jugadores» beside «Equipos»: search and filters, the leaders in total and per 90, the best rated of the latest round and the table of the season's players, from GET /competitions/{id}/player-leaders, /player-highlights and /season-players (módulo Jugadores, fase 3; lámina J01, approved by the owner on 18-dic-2026; UX-339, UX-373). Off, «Equipos» stays as it is and no tab «Jugadores» exists | PM turns it on in an announced window once UX's screen is deployed; UX verifies it as a reader at 390, 820 and 1440. |
| `FBI_EMAIL_V2` | Plan de correcciones UX (23-nov-2026) | Mensajero y API | Los correos con la marca: cabecera, tarjeta, un tono para cada tipo, botón de 44 px y versión oscura; las mismas palabras (plan de correcciones UX, AP-M01, decisión D13) | La sesión UX tras enviar una prueba a la cuenta del dueño (Gmail y Outlook, web y móvil). |
| `FBI_STATS_AGG` | Plan de estadísticas avanzadas (EA-003 a EA-006) | Worker | El cálculo nocturno (07:20 UTC) de los documentos de estadísticas en `analytics.stat_documents` (migración 0167): percentiles, pulso, goles por intervalo, supervivencia del 0-0, estados de partido y tendencias. Solo base de datos; no pregunta nada al proveedor ni usa IA | Primero del orden aprobado (D-EA-3): tras desplegar la migración 0167 |
| `FBI_STATS_V2` | Plan de estadísticas avanzadas (EA-102 a EA-107, EA-203; C-13) | API | Perfiles avanzados de equipo y jugador, comparaciones y las estadísticas del partido (maquetas V2·1 a V2·7 y V2·11) | Tras una pasada nocturna completa y la verificación (D-EA-3) |
| `FBI_MARKET_PROBS` | Plan de estadísticas avanzadas (EA-201, EA-202; C-14) | API | Las probabilidades por mercado en «Mercados» (V2·8): modelo solo en mercados evaluables; lo que está en calibración, solo para el dueño (D-EA-2) | Tras verificarlo (D-EA-3) |
| `FBI_READER_LINES` | Sexto eje del dueño (IA-571; C-14) | API | La probabilidad de PrediGol al lado de cada cuota de «Mercados»: goles, hándicaps, mitades, córners, tarjetas y tiros. Solo en las líneas que pasaron su prueba contra partidos ya jugados (`src/fbi/market/reader_lines.json`); la que no, sale con su cuota y sin porcentaje. Las 25 líneas de córners y tarjetas que el dueño firmó el 17-dic llevan entonces la misma cifra aquí y en el pronóstico (IA-579), y «ambos marcan» sale de la misma cuenta de goles que el resultado y el total (IA-624). Solo responde con `FBI_MARKET_PROBS` encendido | El dueño lo pidió el 26-dic-2026; se enciende con la guía `IA_571_LA_PROBABILIDAD_AL_LADO_DE_CADA_CUOTA.md` |
| `FBI_FAMILY_MATCH` | Sexto eje del dueño (IA-578, IA-582; C-14) | Worker y API | Los córners, las tarjetas y los tiros se dicen con el partido entero: la fuerza de los dos equipos, sus otras cuentas y quién falta (las dos alineaciones oficiales, cerca de una hora antes, y antes de ellas los jugadores que el proveedor da de baja). `shadow`: se calculan y se guardan, y nadie los lee. `on`: son los que lee la probabilidad de «Mercados», y C-14 dice con qué se sabe quién juega (`who_plays`) | El dueño lo pidió el 26-dic-2026 («todo esto tiene que pasar antes por el cruce de los dos equipos, sus estadísticas… las estadísticas de noticias»); se enciende con las guías `IA_582_CADA_CUENTA_CON_SU_PARTIDO.md` e `IA_578_LA_CIFRA_SABE_QUIEN_FALTA.md` |
| `FBI_SCORE_MARKETS` | Sexto eje del dueño (IA-574; C-14 y el catálogo de un partido) | API | Más mercados en «Mercados»: hándicap europeo, goles par o impar y marcador exacto (los seis marcadores más probables y «Ver N marcadores más»), y los otros 31 tipos de apuesta que cotizan las casas (IA-577): resultado y ambos marcan, portería a cero, número exacto de goles, los de cada tiempo, los hándicaps de córners y de tarjetas…. Con `FBI_READER_LINES`, cada cuota que pasó su prueba lleva su probabilidad. Mi parlay no los acepta todavía | El dueño los pidió por su nombre el 25-dic-2026; se enciende con la guía `IA_574_MARCADOR_EXACTO_HANDICAP_EUROPEO_Y_PAR_O_IMPAR.md` |
| `FBI_READER_ODDS` | Plan de reestructuración de Intelligence (RP-10.2; IA-236) | API | El comparador de la cuota del lector: en «Mercados», el lector escribe la cuota que encontró en su casa y lee qué probabilidad implica, la cuota justa equivalente del mercado, la distancia y el margen que paga. Solo responde con `FBI_MARKET_PROBS` encendido. No guarda la cuota, no la asocia a la cuenta y no recomienda apostar. La web no lo dibuja todavía (falta la vista de UX/UI) | **El dueño**, con la hoja de los cien casos (`IA_236_COMPARADOR_CUOTA_LECTOR.md`) |
| `FBI_PARLAY_MARKETS_V2` | Plan de estadísticas avanzadas (EA-501 a EA-503) | API | Mi parlay acepta los mercados que el catálogo IA-070 puede liquidar, con precio vigente y 3 casas; sin cambiar su diseño ni sus reglas | Tras verificar la liquidación (D-EA-3) |
| `FBI_PLAYER_MARKETS` | Plan de estadísticas avanzadas (EA-306, EA-401; C-15) | API | Los mercados de jugador del partido y el explorador «Jugadores»; la cifra del motor de jugadores, solo para el dueño | Último del orden; solo cuando el catálogo lo permita (D-EA-3) |
| `FBI_STARTERS_READERS` | Sexto eje del dueño (IA-600) | API | Lo que hará cada titular, en porcentaje y sin cuota: si marca, si asiste, si tira al arco, si comete faltas o si ve tarjeta (`GET /matches/{id}/starters`). Solo las once líneas que pasaron su prueba (IA-584), y solo con las dos alineaciones oficiales. Necesita `FBI_FAMILY_STARTERS=shadow`, que es quien lo dice y lo guarda. La web no lo dibuja todavía (falta la vista de UX/UI, en «Alineaciones») | **El dueño dijo sí el 27-dic-2026** (decisión n.º 7: solo el porcentaje, sin ninguna cuota). Intelligence la enciende cuando UX tenga la vista en producción (`IA_600_LO_QUE_HACE_CADA_TITULAR_PARA_SU_PAGINA.md`) |
| `FBI_PICK_IDEAS` | Séptimo eje del dueño (IA-635) | Worker y API | `shadow`: cada quince minutos el worker lee los partidos de los próximos dos días y guarda los picks que nacen de su lectura, con sus diez respuestas, lo que les pasa hasta que empieza el partido y cómo terminan; nadie los ve. `on`: además, los «Picks en evaluación» del dueño (`?preview=shadow`) son estos y no los del método de antes, que sigue corriendo sin mostrarse para comparar. **Ningún lector los ve en ninguno de los tres**: es la novena decisión del dueño, con su revisión de la muestra y 200 picks terminados. Vuelta atrás: `predigolctl switch off FBI_PICK_IDEAS` | El dueño dijo sí el 28-dic-2026 a sus nueve decisiones; se enciende con la guía `IA_635_UN_PICK_NACE_DE_LA_LECTURA_DEL_PARTIDO.md` |
| `FBI_PICK_COUNTS` | Séptimo eje del dueño (IA-636) | Worker | `on`: además de resultado y goles, se leen los córners, las tarjetas y los tiros de cada partido, y los picks que nacen de ahí salen en evaluación solo en la vista del dueño, aunque los cotice una sola casa. Se miden aparte y nunca van en portada. Sin `FBI_PICK_IDEAS` no hace nada. Vuelta atrás: `predigolctl switch off FBI_PICK_COUNTS` | Es la séptima decisión del dueño, aprobada el 28-dic-2026; se enciende con la guía `IA_636_CORNERS_TARJETAS_Y_TIROS_EN_EVALUACION.md` |
| `FBI_EXCHANGES` | El dueño, 27-dic-2026 (IA-603) | Worker y API | `shadow`: el worker lee y guarda las cuotas de Kalshi, Polymarket y Smarkets de nuestros partidos; nadie las ve. `on`: además las da `GET /matches/{id}/exchanges`, con las claves de `odds-book` y lo que se cobraría tras la comisión, y `/auth/me` dice `exchanges`. Van junto a las casas y aparte de ellas: no cuentan en la mejor cuota, ni en el consenso, ni en Mi parlay. Se enciende cuando UX tenga la vista. Vuelta atrás: `predigolctl switch off FBI_EXCHANGES` |
| `FBI_EXCHANGE_KALSHI`, `FBI_EXCHANGE_POLYMARKET`, `FBI_EXCHANGE_SMARKETS` | UX, 27-dic-2026 (IA-609) | API | Con `FBI_EXCHANGES=on`, `off` deja ese sitio fuera de lo que ven los lectores, sin tocar los otros dos. Se sigue leyendo y guardando. Nacen encendidos (sin la línea, `on`) | Solo si el dueño quiere quitar uno |
| `FBI_DIGEST`, `FBI_DIGEST_FROM` | B8 | API y mensajero | El resumen semanal para quien lo pide | Correo encendido y un remitente en otro dominio (P3) |
| `FBI_VAPID_PRIVATE_KEY` | B7 | API y mensajero | Los avisos en el dispositivo (sin la clave no se ofrece nada) | P12 |
| `FBI_VAPID_SUBJECT` | B7 | API y mensajero | El contacto (`mailto:` o `https:`) que ven los servicios de push; si falta, la dirección pública de la web | Opcional, con P12 |
| `FBI_SENTRY_DSN`, `FBI_SENTRY_WEB_DSN` | A2 | API, worker, mensajero | Enviar errores a Sentry (el de la web nunca llega al navegador) | P1 |
| `FBI_SYNTHETIC_BASE_URL`, `FBI_SYNTHETIC_EMAIL`, `FBI_SYNTHETIC_PASSWORD` | A2 | Worker | El recorrido de un lector de prueba cada 15 minutos | Una cuenta de lector dedicada, creada por el dueño |
| `FBI_TELEGRAM_BOT_TOKEN`, `FBI_TELEGRAM_CHAT_ID` | S3 | API y worker | Los avisos de la app al dueño | P14: primero `FBI_NOTIFY_PICKS=off` (siguiente fila), después el token y el chat |
| `FBI_TELEGRAM_READERS_TOKEN` | UX-537 | API y mensajero | El bot de los lectores en Telegram, entero: conectar la cuenta, sus picks, sus partidos y su membresía, la ayuda, hablar con una persona y los avisos | La clave que da @BotFather, escrita en el servidor: `TELEGRAM_LECTORES_UX_537.md`. No tiene otro interruptor |
| `FBI_NOTIFY_PICKS` | UX-023 | Worker | `off` deja fuera de tu chat los avisos de picks en sombra y de liquidación; los de tickets, vencimientos y operación siguen. Encendido por defecto | Ponlo en `off` **antes** de dar el token (P14). Lo ya apuntado sobre picks queda en cola sin tocarse; volver a `on` los enviaría |
| `FBI_CHANNEL_DAILY` | BE-140 (PM-11-10) | Worker | El mensaje de cada mañana en el canal de Telegram: partidos de hoy y resultados de ayer, sin cuotas ni picks. Nace apagado | El canal en `FBI_TELEGRAM_CHANNEL_ID`, con el bot como administrador: `PM_11_10_RESUMEN_DIARIO_TELEGRAM.md` |

## Los que nacen encendidos (se apagan con `=0`, sin desplegar)

`FBI_ONBOARDING` y `FBI_PERSONALIZATION` (A13) · `FBI_GUIDES` (UX-032, el recorrido y las guías de cada pantalla) · `FBI_SUPPORT` (A14) · `FBI_FEEDBACK` (B6) · `FBI_PUSH` (B7, sin efecto sin clave) ·
`FBI_EXPLAIN` (B9) · `FBI_LIFECYCLE` (B11) · `FBI_FORECAST_USERS`, `FBI_CALENDAR_USERS`, `FBI_KNOWLEDGE_USERS`,
`FBI_READING_USERS`, `FBI_NEWS_USERS` (A9, A10).

## Con valor fijo o en seco

| Variable | Valor si falta | Qué controla |
| --- | --- | --- |
| `FBI_EVENTS_PURGE` | `dry` | Contar sin borrar; `on` borra a los 90 días (eventos) y 13 meses (totales), también feedback, avisos y estados; y del historial de accesos, lo de más de 12 meses y la dirección IP de las cuentas borradas (SEG-036) |
| `FBI_LINKS_PURGE` | `dry` | Los enlaces de un solo uso ya vencidos |
| `FBI_EMAIL_DAILY_CAP` | 90 | Correos por día (Resend gratis envía 100) |
| `FBI_DIGEST_DAILY_CAP` | 30 | Resúmenes por día |
| `FBI_TRIAL_DAYS` | 20 | Prueba de una cuenta nueva, entre 7 y 20 |
| `FBI_MEMBERSHIP_PRICE_COP` | 150000 | Precio mensual en pesos colombianos que ve el lector; `0` o `off` esconde esa moneda |
| `FBI_MEMBERSHIP_PRICE_USD` | 50 | Precio mensual en dólares que ve el lector; `0` o `off` esconde esa moneda |
| `FBI_LOYALTY_PERCENT` | 20 | Descuento por fidelidad que propone la consola en cada pago de quien ya pagó los meses indicados; `0` o `off` lo apaga |
| `FBI_LOYALTY_AFTER_MONTHS` | 2 | Meses pagados (de 1 a 24) desde los que aplica el descuento por fidelidad |
| `FBI_MEMBERSHIP_CURRENCY` | COP | Moneda que propone la consola al registrar un pago |
| `FBI_USER_NARRATIVE_MINUTES` | 10 | Cada cuánto el worker busca narrativas por escribir |
| `FBI_PRODUCT_MIN_SUBJECTS` | 20 | Lectores activos mínimos para mostrar cifras globales |
| `FBI_EVENTS_RATE_LIMIT` | 120 | Eventos por minuto y cliente |
| `FBI_MONITORING_RATE_LIMIT`, `FBI_MONITORING_HOURLY_CAP`, `FBI_MONITORING_DAILY_CAP` | 20 · 10 · 20 | Lo que deja pasar el túnel de Sentry de la web |
| `FBI_SENTRY_ENVIRONMENT` | `FBI_ENV` (production en el servidor) | La etiqueta de entorno de los dos proyectos de Sentry |

## Lo que no está en `app.env`

`FBI_WEB_BASE_URL` (que arma los enlaces de los correos) y `FBI_API_CORS_ORIGINS` salen del compose: `https://${PREDIGOL_DOMAIN}`, con
`PREDIGOL_DOMAIN` en `/etc/predigol/predigol.env`. La versión que ven Sentry y el soporte sale de la imagen de la web
(`VITE_APP_VERSION`, el argumento de construcción que pone `PREDIGOL_WEB_VERSION`).

## Estado en producción (5-nov-2026)

En `app.env` no hay ninguna línea de esta capa: todo corre con el valor por defecto. Es decir, los de «nacen apagados» siguen apagados y
los de «nacen encendidos» siguen encendidos. Comprobado leyendo solo los nombres de las variables, nunca sus valores.

## Estado en producción (16-nov-2026)

El dueño aprobó encender las funciones del plan maestro UX/UI 2026. Desde el 16-nov-2026 a las 00:58 UTC `app.env` lleva
`FBI_ODDS_STATUS`, `FBI_HELP_ASSISTANT`, `FBI_NEWS_FEED` y `FBI_INBOX` encendidos (copia fechada
`app.env.before-ux-flags-20261116T005809Z`; se recrearon la API y el mensajero, no el worker; referencia de configuración
tomada al final). Comprobado dentro de los contenedores y, con la sesión del dueño, en `/auth/me` y en cada pantalla.
`FBI_TELEGRAM_CHANNEL_URL` sigue sin línea: falta el enlace oficial del canal. `FBI_PICKS_SOURCE` sigue sin línea (apagado).
Para volver atrás: quitar la línea (o `=0`) y recrear la API y el mensajero.

Desde el 16-nov-2026 a las 22:41 UTC, con la aprobación del plan maestro unificado (decisiones D-01 a D-03), `app.env` lleva
además `FBI_ODDS_BY_MATCH`, `FBI_NAV_V2`, `FBI_SEARCH` y `FBI_PROFILES` encendidos (copia fechada
`app.env.before-ux-unified-20261116T224053Z`; bajo el candado de despliegue; se recrearon la API y el mensajero, no el worker;
referencia de configuración tomada al final). Comprobado dentro del contenedor (`fbi.api.switches`) y, con la sesión del dueño,
en `/auth/me`, Inicio, Cuotas «Por partido», Equipos, el buscador y un perfil de club y de jugador con datos reales.
Siguen sin línea (apagados): `FBI_MATCH_INTELLIGENCE` (decisión del dueño),
`FBI_TRANSPARENCY` (D-05) y `FBI_PICKS_SOURCE`. Para volver atrás, lo mismo: quitar la línea (o `=0`) y recrear la API y el
mensajero; con `FBI_NAV_V2` apagado vuelve la barra de siempre y con `FBI_ODDS_BY_MATCH` apagado, el explorador de Cuotas.
