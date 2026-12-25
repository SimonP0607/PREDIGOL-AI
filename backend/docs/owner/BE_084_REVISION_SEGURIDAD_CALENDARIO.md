# BE-084 · Revisión de seguridad del testigo del calendario suscribible (PM-14-06)

Plan Maestro PM, tarea **PM-14-06** (OP-43). Estado: **código en `main` tras `FBI_CALENDAR_FEED` apagado; aprobado por el dueño (24-dic-2026)
y por la sesión de seguridad (25-dic-2026). Se enciende con SEG-040 en producción, no antes.**

## 1. Qué es

Un lector pide en su cuenta un **enlace secreto iCalendar** (`https://<dominio>/api/v1/calendar/feed/<secreto>.ics`) y lo pega en Google
Calendar, Apple Calendar u Outlook. El cliente de calendario lo lee cada pocas horas, sin sesión, y muestra los partidos de los equipos
que el lector sigue (`customer.favorites`, tipo `team`): 14 días atrás y 120 adelante, como mucho 400 partidos. Desde BE-145, con la
competición, la jornada y las selecciones en español; desde BE-147, con el enlace de cada partido a su página
(`https://<dominio>/matches/<id>`), que no lleva ningún secreto ni inicia sesión: sin sesión, la página pide entrar.

| Pieza | Dónde |
|---|---|
| Tabla `customer.calendar_feeds` (migración 0171) y permisos | `migrations/versions/0171_calendar_feeds.py`, `deploy/vps/db/grants.sql` |
| Secreto, huella, alta, revocación, última lectura, borrado | `src/fbi/customer/calendar_feed.py` |
| Archivo iCalendar (RFC 5545) | `src/fbi/api/services/calendar_feed.py` |
| Rutas | `src/fbi/api/routers/calendar_feed.py` (montadas en `src/fbi/api/app.py`) |
| Interruptor | `FBI_CALENDAR_FEED` en `src/fbi/api/switches.py` (apagado: todas las rutas responden 404) |

Rutas:

- `GET /api/v1/me/calendar-feed` (sesión, mismo sitio): si hay enlace vivo, desde cuándo, última lectura y cuántos equipos lleva. Nunca el secreto.
- `POST /api/v1/me/calendar-feed` (sesión, mismo sitio): enlace nuevo; el anterior queda revocado (`replaced`). El secreto va **solo** en esta respuesta (`path`).
- `DELETE /api/v1/me/calendar-feed` (sesión, mismo sitio): revoca (`reader`).
- `GET /api/v1/calendar/feed/{secreto}.ics` (**pública**, sin sesión ni cabecera de mismo sitio: un cliente de calendario no las lleva). El secreto es la autenticación.

## 2. El testigo, según buenas prácticas

| Requisito | Cómo se cumple |
|---|---|
| Aleatorio | `secrets.token_urlsafe(32)`: 32 bytes del generador del sistema operativo, 256 bits, 43 caracteres URL-safe. No deriva del id, del correo ni de la hora. |
| Guardado con hash | La fila guarda `link_sha256` (SHA-256 en 64 hex, único). El secreto no se guarda en ningún sitio. Con 256 bits de entropía no hace falta sal ni hash lento (el mismo criterio que `auth.account_tokens`, `fbi.auth.tokens.token_id`): una copia robada de la tabla no abre ningún calendario. |
| Revocable | El lector revoca cuando quiere; un enlace nuevo revoca el anterior en la misma transacción; el motivo `owner` queda para que el dueño revoque uno (hoy desde el contenedor con `fbi.customer.calendar_feed.revoke(..., why="owner")`; sin ruta de consola); anonimizar la cuenta borra todos sus enlaces (`fbi.auth.anonymize`, A7). Índice único parcial: como mucho **un enlace vivo por lector**. |
| Solo lectura | La ruta pública solo devuelve el archivo. No abre sesión, no cambia favoritos ni nada de la cuenta, no da acceso a ninguna otra ruta. Su única escritura es `last_read_at`, como mucho una vez por hora. |
| Sin datos personales en la URL | La URL lleva solo el secreto. Ni id de usuario, ni correo, ni nombre, ni equipos. |
| Sin datos personales ni de juego en el archivo | El archivo lleva partidos (equipos, competición, jornada, estadio, hora, estado). **No** lleva el nombre del lector (el calendario se llama «PrediGol · Mis equipos»), ni cuotas, probabilidades, picks, enlaces que inicien sesión ni correos: su único enlace es el de la página del partido. Lo vigila una prueba. |
| Respuesta indistinguible | Secreto mal formado, desconocido o revocado: el mismo 404. Un mal formado no llega a la base de datos. |
| Fuerza bruta | Inviable (2^256). Aun así, 20 fallos en 15 minutos por dirección dejan en 429 los enlaces equivocados de esa dirección el resto de la ventana (`MISSES`, en memoria de cada proceso de la API, como `fbi.auth.throttle`). Un enlace vivo contesta siempre (SEG-040): Google, Apple y Microsoft leen los calendarios de todos desde las mismas direcciones, y veinte enlaces revocados, o inventados por otro, cortaban el de un lector. |
| Lecturas de un enlace | Como mucho 60 en 15 minutos en cada proceso de la API (`READS`, SEG-040); después, 429. Un calendario lee cada varias horas, y cada cinco minutos el que más. |
| Tiempo constante | La búsqueda es por la huella en un índice único: el atacante no controla la preimagen, así que el tiempo no revela nada útil del secreto. |
| Cabeceras | `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, `X-Content-Type-Options: nosniff` (de la API), `X-Robots-Tag: noindex, nofollow`, `Content-Type: text/calendar; charset=utf-8`. |
| Registros de la API | La línea `api.request` escribe la ruta con el secreto cambiado por `<secreto>` (`calendar_feed.redact`). Probado. |
| Derechos del lector | La exportación de datos (`/me/export`) lista sus enlaces (creado, revocado y motivo, última lectura), nunca el secreto ni su huella. |
| Permisos de base | `grants.sql`: la API puede INSERT, UPDATE, DELETE en `customer.calendar_feeds`; el worker no ve `customer` (probado en `test_db_roles.py`). |

## 3. Amenazas y lo que queda

| Amenaza | Mitigación | Riesgo que queda |
|---|---|---|
| El lector comparte o pierde el enlace | Revocación inmediata; la página le enseña la última lectura; el archivo vale poco (qué equipos sigue y sus partidos, que son públicos) | Quien tenga el enlace ve qué equipos sigue el lector hasta que lo revoque |
| El proveedor del calendario guarda la URL (Google, Apple, Microsoft) | Es la naturaleza del servicio y lo decide el lector; revocar corta las lecturas | El secreto vive en los servidores de ese proveedor. Texto informativo en la página (UX) antes de encender |
| **Los dos registros de Caddy**: el de accesos (`/data/access.log`) y su consola, donde cuenta las peticiones que fallan | **Hecho** (SEG-023 y SEG-040): los dos escriben `/api/v1/calendar/feed/REDACTED`. El segundo lo encontró esta revisión: con la API caída, la consola escribía la dirección entera. Probado con un Caddy que corre y sin nadie detrás | Ninguno conocido. El calendario no ha estado encendido: ningún secreto se escribió |
| Registros de Cloudflare (si hace de proxy) | Fuera de nuestro control; Cloudflare ve la URL como ve todo el tráfico | Aceptado si el dueño mantiene Cloudflare; anotarlo |
| Sentry | Las peticiones sin error no se envían. El filtro (`before_send`) tapaba la dirección en todos los campos menos en uno, `transaction`; ese también desde SEG-028, con una prueba | Ninguno conocido |
| Inyección en el archivo (nombres de equipo raros del proveedor) | Escape de TEXT de RFC 5545 (barra, punto y coma, coma, saltos), sin caracteres de control, líneas plegadas a 75 octetos | Ninguno conocido |
| Carga (clientes que leen cada pocas horas) | Una consulta indexada de favoritos y otra de partidos con `LIMIT 400`: menos de 75 ms en producción con los 20 equipos que más juegan (25-dic-2026); `REFRESH-INTERVAL` de 6 h; tope de lecturas por enlace (sección 2) | Ninguno conocido |
| El botón «Abrir» usa `webcal://`, que cada calendario resuelve a su manera | El servidor manda siempre a `https`, y «Copiar» da la dirección `https://` | En los que piden primero por `http`, esa petición va sin cifrar: quien esté en la misma red podría ver el enlace. Es lo mismo que perderlo (primera fila), y se revoca |
| Alguien entró en la cuenta y se llevó un enlace | La página enseña desde cuándo existe y su última lectura, y un botón lo corta. Desactivar la cuenta también lo revoca (SEG-010) | Cambiar la contraseña no lo revoca. Aceptado: no abre la cuenta |
| CSRF / IDOR en la gestión | Rutas de gestión con sesión y `same_site_only`; solo actúan sobre la cuenta de la sesión | Ninguno conocido |
| Carrera al crear dos a la vez | Índice único parcial; la segunda recibe 409 `calendar_feed_busy` | Ninguno |
| Enlaces olvidados | — | Propuesta: revocar solo los enlaces sin lectura en 12 meses (decisión del dueño) |

## 4. Lo que pide a la sesión de seguridad (antes de encender)

1. **Filtro de los registros de Caddy: hecho por Seguridad** (SEG-023 y SEG-040, los dos bloques `log` de `deploy/vps/Caddyfile`). Cubre
   también la dirección de «dejar de recibir» de los correos. Se comprueba tras el despliegue con una petición inventada a
   `/api/v1/calendar/feed/` y una lectura de la última línea del registro.
2. **Sentry: confirmado y corregido** (SEG-028). El secreto no sale en ningún campo de un aviso de error.
3. **Requisitos de la sección 2 y riesgo que queda de la sección 3: aprobados** el 25-dic-2026, con los dos arreglos de SEG-040.
4. **Caducidad por falta de uso: no.** Un enlace que nadie lee no enseña nada a quien no lo tenga, y el lector ve su última lectura.

## 5. Lo que pide al dueño

- Aprobar la revisión (sección 8).
- El texto informativo de la página (UX): «Cualquiera con este enlace ve los partidos de tus equipos. Tu calendario (Google, Apple,
  Microsoft) lo guarda. Puedes revocarlo cuando quieras.» Si el abogado lo pide, dentro de la consulta DM-08 («encargados en el
  extranjero»): el lector entrega la URL a su proveedor de calendario por decisión propia.
- Validar la suscripción en los tres clientes en preproducción o con su cuenta (Google Calendar «Desde URL», Apple Calendar «Nueva
  suscripción», Outlook «Suscribirse desde la web»).

## 6. Cómo se probó

- `tests/unit/test_calendar_feed.py`: secreto de 256 bits y solo huella; secretos mal formados rechazados sin tocar la base;
  interruptor apagado por omisión; el secreto no llega al registro; el archivo pasa las comprobaciones de RFC 5545 que aplican los
  clientes (CRLF, líneas ≤ 75 octetos sin partir caracteres UTF-8, VCALENDAR, VERSION, PRODID, cada VEVENT con UID, DTSTAMP, DTSTART y
  SUMMARY), estados (confirmado, por definir, aplazado o cancelado), escape y nada de cuotas, probabilidades, picks ni enlaces.
- `tests/integration/test_calendar_feed_api.py` (PostgreSQL 16): apagado, 404 en todo; encendido, el enlace lee solo los partidos de
  los equipos seguidos y en la ventana, la base guarda solo la huella, un enlace nuevo revoca el anterior, revocar lo corta, otro lector
  no ve el enlace, 20 fallos dan 429 y un enlace vivo sigue contestando desde esa misma dirección, uno leído sin parar espera, la
  exportación no lleva el secreto ni la huella, anonimizar borra los enlaces.
- `tests/unit/test_vps_caddyfile.py`: los dos registros de Caddy llevan el mismo filtro.
- Archivo de 50 partidos leído sin errores por la biblioteca `icalendar` 6.1.0 (lectura externa, fuera del repositorio).
- La validación en Google, Apple y Outlook queda para el dueño (sección 5): no se puede hacer sin una cuenta y el interruptor encendido.

## 7. Encendido y vuelta atrás

Encender (PM-15-03): SEG-040 en producción y su filtro comprobado; copia fechada de `app.env`; `FBI_CALENDAR_FEED=1`; `predigolctl up`. O, en
una orden que hace lo mismo y lo deshace sola si algo queda mal, `predigolctl switch set FBI_CALENDAR_FEED=1 --why '…'`. La página de la
cuenta está hecha (UX, `web/src/product/favorites/CalendarFeed.tsx`). Vuelta atrás: `predigolctl switch off FBI_CALENDAR_FEED --why '…'`, o
`FBI_CALENDAR_FEED=0` y `predigolctl up` (todas las rutas vuelven a 404 al instante; los enlaces quedan en la
tabla sin lector y valen de nuevo si se vuelve a encender; para invalidarlos todos, revocarlos con `revoked_why = 'owner'`).
La tabla no se borra.

## 8. Aprobaciones

| Quién | Decisión | Fecha |
|---|---|---|
| Sesión de seguridad | sí, con SEG-040 en producción antes de encender | 25-dic-2026 |
| Dueño | sí al calendario («Si hazlo», en el chat de PM). Queda su prueba en el teléfono, con el interruptor encendido | 24-dic-2026 |
