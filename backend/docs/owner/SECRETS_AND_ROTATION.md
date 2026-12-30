# Secretos de PrediGol: dónde viven y cómo se rotan

Fecha: 26 oct 2026 (plan de seguridad, fase S3). Aplica al servidor (`deploy/vps`), al portátil del dueño y a las cuentas de los proveedores.

Este documento nombra los secretos y dice cómo se reponen; **nunca lleva un valor**. Si un secreto se ha filtrado, empieza por la Guía 6 de
`GUIAS_RESPUESTA_INCIDENTES.md` (qué revocar primero y dónde mirar el uso). Aquí está el cómo se repone cada uno.

## Reglas

* Ningún secreto va en Git, en una imagen de Docker, en un log, en un chat, en una captura de pantalla ni en la URL de una petición.
* En el servidor hay dos ficheros de entorno, los dos de root y con permisos 600, y un tercer fichero con el token de las copias:
  * `/etc/predigol/predigol.env`: los del servidor (base de datos, PITR, avisos, Healthchecks). Lo leen los scripts.
    Ningún contenedor de la aplicación lo recibe entero.
  * `/etc/predigol/app.env`: los de la aplicación (`FBI_*`). Lo reciben enteros el worker y los comandos `ops`. La API y el messenger lo reciben
    sin las claves que no usan (SEG-015): en su lugar ven una palabra, `not-here`, que no abre nada. Lo decide `docker-compose.yml`
    (`x-worker-only`), y `test_vps_containers.py` falla si un secreto nuevo no dice quién lo usa.
  * `/root/.config/rclone/rclone.conf`: el token de las copias externas.
* `install.sh` **genera** las cinco contraseñas de la base, `PITR_CIPHER_PASS` y `FBI_AUTH_SECRET_KEY` de un servidor nuevo: nadie las
  teclea ni las ve en pantalla. Las dos que no existen en ninguna otra copia, `PITR_CIPHER_PASS` y `FBI_AUTH_SECRET_KEY`, salen del
  servidor en el fichero cifrado de `predigolctl secrets-export` (más abajo, «Copia de los secretos»).
* Un valor que da un proveedor (token, clave, URL) se crea en su panel y se copia al servidor sin pasar por un chat ni por una captura.
  `predigolctl secret set` lo pide en la terminal sin enseñarlo y solo dice «sí» o «no»: nunca el valor ni su huella.
* Ficheros temporales con secretos, que se borran en cuanto se usan: `/root/r2.env` (los tokens de R2, solo mientras dura un alta o una
  rotación); `/root/secrets-<fecha>.tar.age`, cuando ya está copiado al portátil; `/root/predigol-credentials/<correo>.txt` (la contraseña
  temporal de una cuenta nueva); la carpeta `incoming/` de un paquete de rotación (su `step_cleanup.sh` sobrescribe y borra lo que haya).
  En el portátil, `r2.env`, `r2.drill.env`, `age.key` y `apifootball_new.key` se borran cuando el valor ya está en el gestor y comprobado.
* Las copias fechadas de los ficheros de entorno (por ejemplo `predigol.env.before-r2-<fecha>` o las `.bak`) guardan secretos ya muertos
  y otros todavía vivos. No se copian a ninguna parte y se borran todas juntas, con el OK del dueño, cuando ya no hacen falta.
* El portátil guarda los suyos en `.env` del backend (600) y en `~/.fbi/` (600).
* Cada cuenta de proveedor tiene una contraseña única y segundo paso, y sus códigos de recuperación están en el gestor del dueño.

## Inventario

| Secreto | Dónde | Quién lo usa | Si se filtra | Cómo se cambia |
|---|---|---|---|---|
| `FBI_APIFOOTBALL_KEY` | `app.env` | el worker (la API nunca llama al proveedor) | gasto de la cuota diaria del plan | «API-Football» |
| `FBI_AUTH_SECRET_KEY` | `app.env` | la API | con una copia de la base, descifra los segundos factores y falsifica códigos de recuperación | «`FBI_AUTH_SECRET_KEY`» |
| `FBI_SENTRY_DSN`, `FBI_SENTRY_WEB_DSN` | `app.env` | la API y el worker (el primero); la API, que reenvía los errores de la web por su túnel sin que el DSN llegue al navegador (el segundo) | mandar errores falsos y gastar la cuota de Sentry; no lee nada | «Sentry» |
| `FBI_SYNTHETIC_PASSWORD` | `app.env`, vacía hasta que el dueño crea la cuenta de lectura dedicada (plan UX, A2) | el worker, para el recorrido de un lector de prueba cada 15 minutos | entrar como esa cuenta de prueba, que es de lectura, sin segundo factor y sin datos de nadie | «Cuenta del recorrido sintético» |
| `FBI_VAPID_PRIVATE_KEY` | `app.env`, vacía hasta la acción P12 del plan UX | el messenger firma con ella los avisos a los dispositivos; la API solo deriva de ella la clave pública que da a los navegadores | mandar avisos en nombre de PrediGol a los dispositivos que los activaron (no lee nada) | «Clave VAPID de los avisos» |
| `FBI_RESEND_API_KEY`, `FBI_RESEND_WEBHOOK_SECRET` | `app.env`, vacíos hasta que el dueño abre la cuenta de Resend (P2 y P3 del plan UX) | el messenger manda con la clave los correos a los lectores (la API solo mira que esté puesta); la API comprueba con el secreto la firma de los avisos de Resend | con la clave, correos en nombre del dominio de PrediGol y su cuota gastada; con el secreto, falsos avisos de rebote o de spam que dejan a lectores sin correo | «Resend (correo)» |
| `FBI_AI_KEY_ANTHROPIC` (en la Console, `worker-prod`), `FBI_AI_KEY_ANTHROPIC_LAB` (`worker-lab`), `EXA_API_KEY` | `app.env` | el worker (la IA; la clave del LAB, solo las sondas y pruebas del LAB); la API solo mira que estén puestas | gasto a tu nombre en esos proveedores, acotado por el tope de cada workspace en la Console (190 y 20 USD) | «Claves de Anthropic y de Exa» |
| `FBI_THEODDSAPI_KEY` | `app.env` | worker, una vez al día y solo con `FBI_PREDICTION_MARKETS=shadow` (IA-591; `docs/proyecto/GUIA_THE_ODDS_API.md`) | gasto de los 500 créditos gratuitos del mes | «The Odds API» |
| `FBI_TELEGRAM_BOT_TOKEN`, `FBI_TELEGRAM_CHAT_ID` | `app.env` | los avisos al dueño (los del servidor también, si no tiene bot propio) y el canal de comunicados | mandar mensajes como el bot (falsos avisos) y leer lo que alguien le escriba | «Bot de avisos» |
| `FBI_TELEGRAM_WEBHOOK_SECRET` | `app.env`, vacío hasta que el dueño abre el canal de comunicados (plan UX, 4.3) | la API: Telegram lo manda en una cabecera con cada aviso y solo pasa quien lo conozca | mandar a la API falsos mensajes del bot, que solo provocan el saludo de bienvenida; no lee nada ni publica nada | «Bot de avisos» |
| `FBI_TELEGRAM_READERS_TOKEN` | `app.env`, vacía hasta que el dueño crea el bot de los lectores (UX-537) | la API contesta con ella a los lectores y comprueba que quien llama es Telegram (el secreto de la cabecera sale de la clave); el messenger registra el bot y manda los avisos | escribir a los lectores que conectaron su Telegram como si fuera PrediGol y leer lo que le escriban; no abre cuentas ni la base | «Bot de los lectores» |
| `POSTGRES_ADMIN_PASSWORD` | `predigol.env` | solo el operador, dentro del contenedor de la base | control total de la base (no tiene puerto público) | «Contraseñas de la base» |
| `POSTGRES_PASSWORD` (el dueño de la base, `fbi`) | `predigol.env` | migraciones, copias y mantenimiento | escribir y cambiar el esquema | «Contraseñas de la base» |
| `POSTGRES_WORKER_PASSWORD`, `POSTGRES_API_PASSWORD`, `POSTGRES_MESSENGER_PASSWORD` | `predigol.env` | el worker, la API y el mensajero, cada uno la suya | lo que puede hacer ese rol (`db/grants.sql`) | «Contraseñas de la base» |
| `PITR_CIPHER_PASS` | `predigol.env` y `secrets-export` | pgBackRest | con acceso al cubo, leer el PITR; **perderla es perder el PITR** | «Cifrado del PITR» |
| `PITR_S3_KEY`, `PITR_S3_KEY_SECRET` (token `predigol-pitr`) | `predigol.env` | pgBackRest, dentro del contenedor de la base | leer o borrar `pitr/` (cifrado) | «Tokens de R2» |
| `PREDIGOL_ALERT_BOT_TOKEN`, `PREDIGOL_ALERT_CHAT_ID` | `predigol.env` | los scripts de avisos; ningún contenedor | mandar mensajes como el bot (falsos avisos) | «Bot de avisos» |
| `HC_PING_*` (siete URLs) | `predigol.env` | los temporizadores | falsos «todo bien» que esconden una caída, o falsas alarmas | «URLs de Healthchecks.io» |
| Token `predigol-copias` (el remoto de rclone) | `/root/.config/rclone/rclone.conf` (600) | `backup.sh` y `raw-sync.sh` | subir y leer las copias externas (cifradas con age) y el RAW; los candados impiden borrar o sobrescribir lo ya subido, pero puede borrar `pitr/` | «Tokens de R2» |
| Certificado de origen de Cloudflare (solo con `PREDIGOL_TLS_MODE=origin`) | `/etc/predigol/origin/key.pem` (600) | Caddy | suplantar el origen ante Cloudflare | «Certificado de origen de Cloudflare» |
| Clave privada `age` | gestor del dueño y copia sin conexión; **nunca en el servidor** | el dueño, para abrir las copias | con acceso al cubo, leer las copias externas | «Clave `age`» |
| Token `predigol-lectura` | gestor; en el portátil, solo durante un simulacro | el simulacro de restauración | leer las copias cifradas; no puede escribir ni borrar | «Tokens de R2» |
| `secrets-<fecha>.tar.age` | el cubo (`secrets/`) y el portátil; en el servidor, solo si se hace a mano y hasta copiarlo | el dueño | nada sin la clave privada `age` | «Copia de los secretos» |
| Contraseña, TOTP y códigos de recuperación del dueño | gestor y teléfono | inicio de sesión en la aplicación | entrar como SUPER_ADMIN | Guía 4 y «Sesiones» |
| Llave SSH del servidor | portátil del dueño | acceso al servidor | acceso root | «Llave SSH» |
| Cuentas de los proveedores | gestor del dueño | el dueño | quien entre cambia lo que ese proveedor controla (DNS, servidor, cubos) | «Cuentas de los proveedores» |

## Cómo se rota cada uno

Siempre: copia antes (`predigolctl backup`), fuera de partidos en vivo, con aviso al dueño si el cambio recrea un
contenedor, y una línea en el registro de cambios del dueño (qué, cuándo, por qué). Después, `predigolctl secrets-export --off-server` (ver
«Copia de los secretos»), para que el fichero cifrado lleve el valor nuevo; la copia de cada noche lo hace también, si algo ha cambiado.

**Las claves que da un proveedor** (API-Football, las dos de Claude, Exa, The Odds API, Resend y el bot de Telegram). Se cambian de una en una, con un
solo mandato (SEG-038):

1. `ssh -t predigol "predigolctl secret set NOMBRE"`. Mira si se puede hacer en ese momento (que no haya un despliegue ni un trabajo largo) y
   dice en qué página se crea;
2. crea la clave nueva en esa página, pégala en la terminal y pulsa Enter: **no se ve**;
3. espera unos tres minutos. Cuando diga «Hecho», desactiva la anterior en la misma página.

Antes de tocar nada le pregunta al proveedor si acepta la clave, con una petición que ni compra, ni envía, ni gasta cuota. Después cambia **una**
línea de `app.env`, arranca de nuevo solo a quien la lee, mira que quede bien y, si no, vuelve a poner la de antes. La clave no pasa por
ninguna línea de órdenes, ningún registro ni ninguna copia; el dueño recibe un aviso con el nombre y nada más. `predigolctl secret list` dice
cuáles hay y cuándo se cambió cada una. Las sesiones no pueden hacerlo: su llave no lo ofrece. Lo propio de cada una:

**API-Football.** El proveedor guarda **una** clave por cuenta: «Regenerate» (API-Football → Account → My Access) crea la nueva y mata la
anterior en ese instante. Hasta que el worker arranca con la nueva, unos tres minutos, no puede pedir datos (la API no se entera): se elige
una hora con pocos partidos en juego. Por eso el mandato mira si se puede **antes** de pedirla. La clave nueva se guarda también en el gestor.

**`FBI_AUTH_SECRET_KEY`.** Solo si se filtró. Protege el segundo factor: los secretos TOTP están cifrados con ella y los códigos de
recuperación se guardan como un HMAC con ella. Al cambiarla, nadie puede usar su segundo factor ni sus códigos. De ella salen también, y por
eso cambian a la vez: el enlace de un solo uso de un correo que aún esté en la cola (el lector pide otro; los ya enviados siguen valiendo); los
de «dejar de recibir» de los correos ya enviados; la huella con la que se reconoce un comprobante de pago ya usado, así que uno anterior al
cambio **no se detecta como repetido**: durante unas semanas, compara a mano la referencia de cada pago; y los seudónimos de Sentry y de la
medición de uso, que empiezan de cero. Las sesiones abiertas no dependen de ella: por eso el paso 3 las cierra.

1. `predigolctl accounts mfa-reset --all` (cada cuenta vuelve a configurar su autenticador al entrar);
2. clave nueva: `openssl rand -base64 32` en `app.env`;
3. `predigolctl up`; `predigolctl accounts revoke-sessions --all`.

Los tres pasos seguidos y sin entrar en la aplicación entre medias: un segundo factor configurado entre el 1 y el 3 quedaría sellado con
la clave vieja y habría que borrarlo otra vez (`predigolctl accounts mfa-reset --email TU_CORREO`). El dueño configura el suyo en el
siguiente inicio de sesión, porque es obligatorio para SUPER_ADMIN. Una restauración necesita la **misma** clave que tenía la base que se
restaura (por eso va en `secrets-export`); si se perdiera, el remedio es este mismo procedimiento y lo único que se pierde son los segundos
factores.

**Contraseñas de la base.** Son cinco (`postgres`, `fbi`, `predigol_worker`, `predigol_api`, `predigol_messenger`), las cinco están en
`predigol.env` y se cambian juntas, con un solo mandato:

1. `predigolctl rotate-db-passwords --check-only`: dice si se puede; no cambia nada;
2. `predigolctl rotate-db-passwords`: las cambia;
3. `predigolctl secrets-export --off-server` (ver «Copia de los secretos»). Si se olvida, sale esa noche.

Las contraseñas nuevas se generan en el servidor y la base recibe solo sus verificadores SCRAM: nadie las teclea ni las ve. Es un corte
planeado, fuera de partidos y con aviso al dueño: PostgreSQL se recrea una vez (del orden de un minuto en el que las peticiones que
necesitan la base fallan) y después la API, el worker y el messenger (unos 15 segundos de 502). Antes de tocar nada comprueba que no hay un
despliegue en marcha, partidos en juego (`ROTATE_ALLOW_LIVE=<motivo>` lo permite y queda anotado) ni un comando suelto usando la base, y que
la base acepta las cinco contraseñas del fichero y ninguna otra. Al terminar prueba que cada rol entra con la nueva y que la antigua se
rechaza. Si algo falla, o la sesión se corta a medias, todo vuelve a como estaba: los roles, el fichero byte a byte y los servicios. Lo que
fue diciendo queda en `state/rotate-db-passwords.log`, sin ningún valor. No deja ninguna copia fechada de `predigol.env`.

PostgreSQL se recrea porque el `docker-compose.yml` entrega **dos veces** las cuatro con las que nació el servidor: a quien se conecta con
ella (la URL de la API, del worker o de `ops`) y al propio servicio `postgres` (`POSTGRES_PASSWORD` y `PREDIGOL_DB_*_PASSWORD`), que solo las lee cuando el volumen es
nuevo. Es a propósito: un servidor nuevo, o una recuperación desde cero, nace con las contraseñas que el fichero tiene en ese momento. La
consecuencia es que cambiar una en el fichero cambia la receta del contenedor, y el siguiente `predigolctl deploy` lo reiniciaría sin que nadie
lo haya previsto. Con `predigolctl rotate-db-passwords --keep-postgres` ese reinicio se deja a `bin/pitr-enable.sh`, cuando es lo que viene
justo detrás: un corte y no dos.

La del mensajero (`predigol_messenger`, SEG-020) no va al servicio `postgres`: ese usuario lo crea `bin/db-roles.sh` en cada despliegue si
falta, con una contraseña hecha allí mismo, y añadirlo no reinicia la base. `predigolctl db-roles --check-only` dice si entra.

La de la cuenta de diagnóstico (`predigol_readonly`, SEG-025), si el servidor la tiene, no está en `predigol.env` ni entra en esta rotación: solo vive en
`/var/lib/predigol-diag/pgpass`, que lee esa cuenta, y nadie la ve. Se cambia con `predigolctl diag rotate`.

No se hace a mano con `\password` y `nano`: la contraseña pasaría por una pantalla, un historial de terminal o un portapapeles.

Si se restaura PITR a un punto **anterior** a una rotación, los roles vuelven con las contraseñas antiguas mientras el fichero tiene las
nuevas, y nadie entra. `predigolctl pitr recover` lo arregla solo, antes de arrancar los servicios. A mano, y sin reiniciar nada:
`predigolctl rotate-db-passwords --from-file`, que les da a los roles las contraseñas que tiene el fichero. Una recuperación desde cero no
tiene ese problema: toma las del fichero.

Las copias fechadas de `predigol.env` que dejan otros cambios guardan contraseñas antiguas (ya muertas) y todos los demás secretos vivos del
fichero: se borran con las demás copias `.bak`, con el OK del dueño.

**Cifrado del PITR (`PITR_CIPHER_PASS`).** Un repositorio no cambia de clave. Para rotarla:

1. ruta nueva (`PITR_S3_PATH=/pgbackrest-2027`) y frase nueva en `predigol.env`;
2. `predigolctl up`: como `PITR_*` forma parte de la receta del contenedor, recrea PostgreSQL (del orden de un minuto sin base), así que
   se hace con aviso al dueño;
3. `predigolctl pitr init && predigolctl pitr backup`.

Hoy no hay paquete para esto (solo hace falta si la frase se filtra): si llega el caso, se prepara y se ensaya como el de las contraseñas
de la base, para que la frase nueva no pase por una pantalla. La frase antigua se guarda hasta que caduquen las copias del
repositorio antiguo (4 completas, ≈ 4 semanas): mientras tanto se conserva también el fichero cifrado de `secrets-export` que la lleva.
Solo entonces se borra esa ruta en R2.

**Tokens de R2 (copias, PITR y lectura).** Son tres, los tres limitados al cubo `predigol-backups` (Cloudflare → R2 Object Storage →
Manage API tokens; R2 no puede limitar un token a una carpeta, así que los dos de escritura pueden borrar `pitr/`; en `dumps/`, `raw/` y
`audit/` los candados impiden borrar o sobrescribir, y quitarlos exige entrar al panel de Cloudflare). Al crear uno nuevo, el panel
enseña su identificador y su secreto **una sola vez**: se copian directamente al sitio que toque, nunca a un chat.

* `predigol-copias` (Object Read & Write; lo usan `backup.sh` y `raw-sync.sh`):
  1. token nuevo en Cloudflare con el mismo permiso y el mismo cubo;
  2. un `/root/r2.env` nuevo (`umask 077` antes de crearlo; modo 600) con `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`,
     `R2_BUCKET=predigol-backups` y `AGE_RECIPIENT` (la clave **pública**: es el valor de `BACKUP_AGE_RECIPIENT` en `predigol.env`), cada
     valor justo después del `=`, sin espacios ni comillas;
  3. `bin/r2-setup.sh /root/r2.env --check-only`, que reescribe el remoto `r2` con el ajuste `no_head` (R2 contesta con un error 501 a lo
     que rclone 1.60 pregunta tras cada subida; sin ese ajuste cada copia se registraría como fallida) y vuelve a probar el cubo y sus
     bloqueos; no uses `rclone config` a mano;
  4. `predigolctl backup`: una copia sube con el token nuevo;
  5. se revoca el token antiguo en Cloudflare y se borra `/root/r2.env`.
* `predigol-pitr` (Object Read & Write; lo usa pgBackRest): token nuevo con el mismo permiso; copia fechada de `predigol.env`; se
  cambian `PITR_S3_KEY` y `PITR_S3_KEY_SECRET`; `predigolctl up` recrea PostgreSQL (del orden de un minuto sin base, porque `PITR_*` es
  parte de la receta del contenedor), así que se hace con aviso al dueño; se comprueba con `predigolctl pitr status` y
  `predigolctl pitr backup`, y después se revoca el antiguo. `bin/pitr-enable.sh` no sirve para esto: se niega si el PITR ya está activo.
* `predigol-lectura` (Object Read only; es del simulacro de restauración y nunca va al servidor): token nuevo, se guarda en el gestor, se
  revoca el antiguo. En el portátil solo existe mientras dura un simulacro (`r2.drill.env`).

**Clave `age`.** La privada vive en el gestor del dueño (una nota segura) y en la copia sin conexión, y **nunca** en el servidor ni en un
chat; la pública (`BACKUP_AGE_RECIPIENT`) no es secreta. Para rotarla (cada 2 años, o si la privada se filtró):

1. `age-keygen` en una máquina de confianza (el portátil); la privada nueva va al gestor y a la copia sin conexión antes de seguir;
2. la pública nueva en `BACKUP_AGE_RECIPIENT` de `predigol.env` (los scripts la leen en cada ejecución: no hay que reiniciar nada);
3. `predigolctl backup`, y en el portátil `r2-restore-drill.sh` con la clave nueva: la copia nueva se abre;
4. `predigolctl secrets-export`: el fichero de los secretos queda cifrado para la clave nueva.

La privada antigua se guarda mientras haya copias cifradas con ella: 13 meses (lo más que viven las copias en el cubo: 396 días). Si lo
que se filtró fue la privada, las copias ya subidas no se pueden volver a cifrar (están bloqueadas): solo importa para quien además llegue
al cubo (Guía 6).

**Bot de avisos (Telegram).** Hay dos bots posibles. El **del servidor** (`PREDIGOL_ALERT_BOT_TOKEN` y `PREDIGOL_ALERT_CHAT_ID` en
`predigol.env`), que ningún contenedor recibe, y el **de la aplicación** (`FBI_TELEGRAM_BOT_TOKEN` y `FBI_TELEGRAM_CHAT_ID` en `app.env`). Si el
del servidor no está completo (el token **y** su chat), los scripts usan el de la aplicación; si tampoco, no mandan nada y reintentan en su
siguiente pasada. **En producción los avisos salen con el de la aplicación** (comprobado el 23-dic-2026); `predigolctl alert-test` dice cuál es.

1. En Telegram, @BotFather → `/revoke` → eliges el bot: te da el token nuevo en el momento y **el viejo deja de valer al instante** (es la
   excepción de «revocar primero»: no hay avisos hasta el paso 2);
2. el de la aplicación, con `predigolctl secret set FBI_TELEGRAM_BOT_TOKEN` (arriba): el aviso de que ha cambiado llega ya con el nuevo. El del
   servidor, en su línea de `predigol.env`, con copia fechada antes; no hay que reiniciar nada;
3. `predigolctl alert-test`: el mensaje tiene que llegar a tu móvil.

Los avisos que se quedaron esperando salen en la siguiente pasada. Con el token se pueden mandar mensajes como el bot y leer lo que alguien le
escriba, pero no los mensajes que el bot ya envió.

**Bot de los lectores (Telegram).** `FBI_TELEGRAM_READERS_TOKEN`, en `app.env`: otro bot, con otra clave (UX-537). Si se filtra, primero @BotFather →
`/revoke` → el bot de los lectores (el viejo muere en el momento: nadie más puede escribir como PrediGol) y después
`predigolctl secret set FBI_TELEGRAM_READERS_TOKEN`. No hay que hacer nada más: al arrancar, el mensajero vuelve a decirle a Telegram dónde contesta, y
el secreto de la cabecera cambia solo porque sale de la clave. Los lectores siguen conectados.
**Quien tiene el Telegram del dueño tiene esta clave:** se ve en @BotFather. Si entran en él y todavía puedes abrirlo, cierra las demás sesiones y haz lo de
arriba. Si ya no puedes, el bot es de otro: crea uno nuevo desde otra cuenta de Telegram, pon su clave con la misma orden (el mensajero lo registra y la página
empieza a ofrecer ese) y avisa a los lectores desde la consola, porque el viejo puede seguir escribiéndoles. Cada uno conecta su chat otra vez.

El secreto del webhook del canal de comunicados (`FBI_TELEGRAM_WEBHOOK_SECRET`, en `app.env`) se cambia aparte: pon otro de 24 caracteres
aleatorios o más en `app.env`, reinicia la API y registra de nuevo el webhook del bot con el secreto nuevo en `secret_token` (la guía
de los comunicados lo explica); el viejo deja de valer en cuanto la API arranca. Nunca lo pegues en el chat.

**URLs de Healthchecks.io.** Son siete (`HC_PING_HEALTH`, `HC_PING_BACKUP`, `HC_PING_RESTORE_TEST`, `HC_PING_RAW_SYNC`, `HC_PING_PITR`,
`HC_PING_PITR_TEST` y `HC_PING_MAINT`), una por tarea, con la forma `https://hc-ping.com/<identificador>` (sin barra final ni `/start` ni
`/fail`: los scripts los añaden). La URL **es** el secreto: quien la tenga puede decir «todo bien» y esconder una caída, o «fallo» y dar
falsas alarmas. Healthchecks.io **no deja cambiar** el identificador de un check, así que se sustituye el check entero, de uno en uno:

1. en healthchecks.io, página del check (Check Details) → «Create a Copy…»: la copia nace con otra URL y con el mismo nombre, horario y
   avisos; comprueba también el margen (grace time);
2. la URL nueva en su línea `HC_PING_*` de `predigol.env` (con copia fechada antes);
3. espera a la siguiente ejecución de esa tarea (para el monitor, `predigolctl health`): la copia pasa a «up»;
4. borra el check antiguo: desde ese momento su URL no sirve a nadie.

No hay que reiniciar nada. Si se filtra `predigol.env` entero, se repite con los siete.

**Sentry (`FBI_SENTRY_DSN`, `FBI_SENTRY_WEB_DSN`).** El DSN solo deja mandar eventos, pero aquí vive en el servidor y quien lo tenga puede llenar el proyecto de
errores falsos y gastar la cuota. En Sentry → Settings → Projects → el proyecto → Client Keys (DSN): se crea una clave nueva, su DSN va
a `app.env` (copia fechada antes), `predigolctl up` recrea la API y el worker (unos segundos de 502 en la API) y después se desactiva la
clave antigua. Son dos proyectos, y cada línea se rota en el suyo: el del servidor (`FBI_SENTRY_DSN`) y el de la web (`FBI_SENTRY_WEB_DSN`),
cuyo DSN no sale nunca de la API hacia el navegador. Sentry no recibe cookies, cuerpos de petición, IP ni variables locales (`src/fbi/core/sentry.py`).

**Cuenta del recorrido sintético (`FBI_SYNTHETIC_PASSWORD`).** Si la línea está vacía en `app.env`, no hay nada que rotar. La cuenta es de lectura,
dedicada y sin segundo factor: quien tenga su contraseña ve lo que ve cualquier lector de prueba, y nada de nadie más. Para cambiarla, el dueño
crea otra cuenta dedicada (`predigolctl create-user --email <correo-nuevo> --role USER`, cuya contraseña queda en un fichero 600 que se borra
al copiarla), pone el correo y la contraseña nuevos en `app.env` (copia fechada antes), `predigolctl up` recrea el worker y, con el recorrido ya en
verde, se cierra la cuenta antigua (`predigolctl accounts disable --email <correo-antiguo> --confirm`).

**Resend (correo).** Si las líneas están vacías en `app.env`, no hay nada que rotar. La clave (`FBI_RESEND_API_KEY`) se crea en
Resend → API Keys, con permiso solo de envío y solo para el dominio de PrediGol, y se pone con `predigolctl secret set FBI_RESEND_API_KEY`
(arriba); en Admin → Mensajes se comprueba que el siguiente correo sale, y después se borra la clave antigua en Resend. El secreto de los avisos (`FBI_RESEND_WEBHOOK_SECRET`) es el de
firma del endpoint de PrediGol en Resend → Webhooks: se crea otro endpoint con la misma dirección y los mismos eventos, su secreto va a
`app.env` igual, `predigolctl up`, y se borra el endpoint viejo; un aviso firmado con el secreto viejo se rechaza (la API responde 401 y
Resend lo reintenta). El alta y la prueba real están en `docs/owner/EMAIL_MENSAJERIA_UX_A5.md`.

**Clave VAPID de los avisos (`FBI_VAPID_PRIVATE_KEY`).** Si la línea no está en `app.env`, no hay nada que rotar. Solo si se
filtró: es la clave con la que los navegadores reconocen a PrediGol, y al cambiarla cada navegador tiene que volver a activar los
avisos (Perfil → Notificaciones). Se quita la línea vieja de `app.env` (copia fechada antes) y se genera otra dentro de un fichero de
root, sin que pase por la pantalla, con los pasos 1 a 6 de `docs/owner/AVISOS_UX_B7.md`, sección 9 (el último,
`predigolctl config-baseline`); después se recrean la API y el messenger.

**Claves de Anthropic y de Exa.** Si la línea está vacía en `app.env`, no hay nada que rotar. La clave nueva de Claude
(`FBI_AI_KEY_ANTHROPIC`, `FBI_AI_KEY_ANTHROPIC_LAB`) se crea en la Console, dentro de su workspace (`worker-prod` en PREDIGOL,
`worker-lab` en PREDIGOL-LAB), y se pone con `predigolctl secret set` (arriba); la de Exa (`EXA_API_KEY`) se crea en su panel y se pone
igual. En Usage se comprueba que la clave nueva suma peticiones y en `predigolctl logs worker`, el primer ciclo de IA. A las 48 horas, con la antigua en 0 peticiones, se **desactiva** (Disable); nunca se borra (Delete), porque la archiva para siempre
y no tiene vuelta. Si el motivo es una filtración, la antigua se desactiva en cuanto la nueva funciona, sin esperar las 48 horas. Pon
también en la consola de cada proveedor un límite de gasto mensual: si la clave se filtra, es lo que acota el daño; el presupuesto de la
aplicación no lo ve quien use la clave por fuera. El libro de la IA guarda solo el *nombre* de la clave y del workspace, nunca la clave.

**The Odds API.** Es la de un plan gratuito; solo la usa la lectura diaria de los mercados de predicción (IA-591), en sombra. La nueva sale del panel de la cuenta (https://dash.the-odds-api.com/); si el panel
no la da, se pide a su soporte. Se pone con `predigolctl secret set FBI_THEODDSAPI_KEY` (arriba).

**Certificado de origen de Cloudflare.** Solo con `PREDIGOL_TLS_MODE=origin`. En Cloudflare → SSL/TLS → Origin Server se crea otro
certificado; `cert.pem` y `key.pem` nuevos van a `/etc/predigol/origin/` (600), se reinicia Caddy (`docker restart predigol-caddy`,
unos segundos sin HTTPS) y se revoca el antiguo en Cloudflare. La fase S5 (DNS, Cloudflare y correo) revisa este procedimiento.

**Copia de los secretos.** `predigolctl secrets-export` (o `--out DIR`) empaqueta `predigol.env`, `app.env` y la configuración de rclone en
**un solo fichero**, `/root/secrets-<fecha>.tar.age` (600), cifrado con la clave **pública** `age` del dueño: no imprime ningún valor ni
su huella y no escribe nunca una copia en claro. Dentro lleva un `MANIFEST.txt` con los **nombres** de los ajustes (cuáles tienen valor y
cuáles están vacíos). Se repite cada vez que se rota un secreto, y cada vez: se copia al portátil, se guarda en el gestor (como adjunto) y
en la copia sin conexión, y **se borra del servidor** (lo que contiene ya está en claro en el servidor: dejarlo no protege nada). El
fichero anterior se conserva mientras exista algo que solo él pueda abrir (por ejemplo, un repositorio PITR con la frase antigua). Para
abrirlo, en el portátil: `age -d -i clave.txt secrets-<fecha>.tar.age > secrets.tar` y `tar -xf secrets.tar`.

Y sale solo (OPS-047): `predigolctl secrets-export --off-server` manda ese mismo fichero cifrado al cubo, a `secrets/`, si algo ha cambiado
desde el último que llegó, y lo lee de vuelta antes de darlo por enviado. La copia de cada noche lo llama: nadie tiene que acordarse. En el
servidor no queda ninguno, los anteriores se conservan en el cubo (unos 30 KB cada uno) y la copia semanal del portátil baja el más nuevo.
Así lo único que el dueño tiene que guardar por su cuenta es la clave privada `age`: con ella y su cuenta de Cloudflare se recupera todo.

**Llave SSH.** Hoy es una sola llave de root, que usan a la vez el dueño, los scripts y los agentes. La fase S4 la sustituye por una llave
por actor: un usuario personal del dueño con `sudo` y contraseña, `predigol-diag` para las sesiones, que mira y no puede cambiar nada, y root
solo con las llaves de GitHub, que ejecutan una única orden cada una. Los pasos están en el README del servidor, §8 («Cerrar la entrada
directa como root»). Hasta entonces, si se pierde o se filtra: se quita su pública de `/root/.ssh/authorized_keys` (desde la consola de
Contabo si ya no entras) y se pone otra.

**Cuentas de los proveedores.** Cloudflare, Contabo, Hostinger, GitHub, Healthchecks.io, Sentry, Telegram, API-Football, Anthropic, Exa y Resend:
contraseña única en el gestor, segundo paso activado con una aplicación autenticadora (no por SMS) y los códigos de recuperación en el
gestor. Los tokens de API de esas cuentas (los de R2, el de GitHub) se revisan en la misma pasada que el resto del inventario.

**Sesiones.** `predigolctl accounts revoke-sessions --all` cierra todas. Cada cuenta puede cerrar las suyas en
Perfil → Seguridad, y el dueño las de cualquiera en Admin → Usuarios.

## Calendario propuesto

| Qué | Cuándo |
|---|---|
| Claves de Claude | una vez al año, al cambiar quién tiene acceso al servidor o ante una sospecha de filtración; la antigua se desactiva a las 48 h (de inmediato si hubo filtración) |
| API-Football | una vez al año, o al renovar el plan (el dueño regenera la clave en el panel) |
| Contraseñas de la base, tokens de R2, bot de avisos, URLs de Healthchecks.io, DSN de Sentry, clave de Exa, clave y secreto de Resend | una vez al año, o al cambiar quién tiene acceso |
| Clave `age` | cada 2 años |
| `FBI_AUTH_SECRET_KEY`, `PITR_CIPHER_PASS`, `FBI_VAPID_PRIVATE_KEY` | solo si hay sospecha de filtración |
| Revisión de este inventario | con cada fase nueva del plan de seguridad (S4 cambia las llaves SSH, S8 reparte `app.env` por servicio) y cada trimestre desde S15 |
