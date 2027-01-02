# PrediGol en un VPS: web + PWA, 24/7

Kit preparado y ensayado el 7 oct 2026 con los datos reales (saneados) del portátil. **No se ha contratado ni
publicado nada.** Lo que cuesta dinero o expone la plataforma (servidor, dominio, R2, Cloudflare, avisos) lo decide y
lo contrata el dueño (§2).

## 1. Qué corre en el servidor

```
Usuario ──HTTPS──▶ Cloudflare (DNS, proxy, TLS, anti-bots; solo cachea estáticos)
                     └──▶ Caddy :443 (certificado; cabeceras de seguridad; IP real del cliente; 1 MB por petición)
                            ├── /api/*, /health ──▶ api    FastAPI, 2 procesos, 8 conexiones de lectura cada uno
                            ├── /media/* ────────▶ media  escudos, banderas y fotos: ficheros que ya están en el disco (§8)
                            └── el resto ────────▶ web    Node: la app y la PWA
                     worker (uno solo) ──HTTPS──▶ API-Football
                     postgres 16 + pgBackRest ──WAL continuo, cifrado──▶ Cloudflare R2 (PITR)
                     copias diarias (pg_dump) ──age──▶ R2        RAW ──rclone, solo añade──▶ R2

/srv/predigol/   pgdata · raw · media · backups/db · pgbackrest-spool · caddy · state
/etc/predigol/   predigol.env (servidor) · app.env (aplicación) · origin/ (certificado de origen)   root, 600
```

* Un `docker compose` (`docker-compose.yml`): PostgreSQL 16 con pgBackRest, API, worker, web, Caddy y un servidor de imágenes.
* Cada servicio se reinicia solo si se cae. systemd levanta el conjunto al arrancar la máquina, comprueba que volvió
  y avisa.
* **Roles de la base, cada uno con su contraseña** (`db/grants.sql`):

  | Rol | Uso |
  |---|---|
  | `postgres` | solo el operador, dentro del contenedor |
  | `fbi` | dueño de los datos: migraciones, copias, mantenimiento |
  | `predigol_worker` | el worker: lee y escribe datos; nada de cuentas ni de esquema |
  | `predigol_api` | la API: lee; escribe solo cuentas, registros del usuario y la consola |
  | `predigol_messenger` | el mensajero (SEG-020): la cola de correos y avisos y la retención de los datos del lector; ninguna contraseña, sesión ni segundo factor |

  Ningún servicio usa un superusuario. Lo que cada rol puede hacer con cada tabla lo dice una línea del **manifiesto** al final
  de `db/grants.sql` (SEG-008): una migración que crea una tabla, una vista o un esquema añade su línea en el mismo cambio, o
  `tests/integration/test_db_roles.py` falla. El interruptor de mantenimiento de las tablas de solo añadir (`fbi.<x>_maintenance`)
  solo cuenta para el dueño (`fbi`), desde la migración 0193.

**Servidor recomendado: Contabo Cloud VPS 6** (6 vCPU, 12 GB, 200 GB SSD, US Central). Los motivos, los precios y
las alternativas están en `docs/owner/INFRA_DECISION_2026-10-07.md`.

* Base de datos: 8,4 GB, 49,8 millones de filas y 117 tablas. RAW: 0,8 GB y 81.739 ficheros.
* Crece ≈ 0,14 GB/día: ≈ 75–80 GB en el servidor a 12 meses y ≈ 130 GB a 24.

## 2. Lo que decide y contrata el dueño

| Qué | Para qué | Coste (7 oct 2026) |
|---|---|---|
| Contabo Cloud VPS 6, US Central, Ubuntu 24.04, **pago mensual** | todo PrediGol | $11,00/mes ($9,20 con 24 meses) |
| Dominio | la dirección pública | ≈ $11/año |
| Cloudflare Free | DNS, proxy, TLS, anti-bots y DDoS | $0 |
| Cloudflare R2 (un bucket, tres tokens: copias, PITR y lectura) | PITR, copias cifradas y RAW fuera del servidor | 10 GB gratis, luego $0,015/GB-mes |
| Una clave `age` (la genera el dueño y guarda la privada) | cifrar las copias antes de salir | $0 |
| Healthchecks.io, UptimeRobot, Sentry Developer, bot de Telegram | avisos | $0 |
| API-Football Ultra | los datos | ya se renueva sola |

La clave de API-Football, como las de los demás proveedores, la cambia el dueño con `predigolctl secret set` (§8).
Cómo se rota cada secreto: `docs/owner/SECRETS_AND_ROTATION.md`.

## 3. Instalación (≈ 1,5 horas)

1. **Medir la máquina, antes de nada.** Por SSH con llave:
   ```
   git clone -b feature/predigol-ux-rbac /root/backend.bundle /opt/predigol/backend    # bundles: paso 3
   sudo /opt/predigol/backend/deploy/vps/bin/bench.sh --out /root/bench-dia1.json
   ```
   Mide CPU (y el *steal* bajo carga), disco 4k, fsync, RAM y red, unos 6 minutos. Si sale **FAIL**, se cancela el
   contrato mensual y se pasa al plan B (Cloud VPS Plus 4 u OVH VPS-3).
2. **Acceso.** Entra por SSH con llave, no con contraseña. Cuando la llave funcione, pon `PasswordAuthentication no`.
3. **Código, sin GitHub.** Los dos repositorios viajan como bundles git desde el portátil:
   ```
   # portátil
   git -C ~/projects/football-intelligence-v2 bundle create /tmp/backend.bundle feature/predigol-ux-rbac
   git -C ~/projects/football-intelligence-hub bundle create /tmp/web.bundle feature/predigol-ux-rbac
   scp /tmp/backend.bundle /tmp/web.bundle root@SERVIDOR:/root/
   # servidor
   git clone -b feature/predigol-ux-rbac /root/web.bundle /opt/predigol/web
   ```
4. **Preparar la máquina.** `sudo /opt/predigol/backend/deploy/vps/bin/install.sh` instala:
   * Docker oficial, el cortafuegos (SSH, 80, 443), fail2ban y las actualizaciones de seguridad;
   * 4 GB de swap; jq, age, rclone y openssl; las carpetas de `/srv/predigol`;
   * los dos ficheros de ajustes con **todas las contraseñas y claves generadas** (nadie las teclea);
   * límites de CPU a la medida de la máquina; los servicios y temporizadores de systemd; `predigolctl`.

   Copia de `/etc/predigol/*.env` a tu gestor de contraseñas: las de la base, `PITR_CIPHER_PASS` (sin ella no se
   puede leer el PITR) y `FBI_AUTH_SECRET_KEY`.
5. **Ajustes.**
   * `predigol.env`: dominio, R2 para el PITR (`PITR_S3_*`), copias (`BACKUP_RCLONE_REMOTE`,
     `BACKUP_AGE_RECIPIENT`, `RAW_RCLONE_REMOTE`, tras `rclone config`), Healthchecks (`HC_PING_*`).
   * `app.env`: la clave de API-Football y el bot de Telegram.
   * Desde el portátil, sin teclear ni mostrar ningún valor: `deploy/cutover/push-app-env.sh predigol` copia al
     `app.env` del servidor lo que ya existe en el `.env` del portátil: API-Football (clave, plan, presupuesto),
     las ventanas de captura de cuotas, `FBI_AUTH_SECRET_KEY` (los autenticadores de las cuentas siguen valiendo
     tras el corte) y la capa de IA (`FBI_AI_*`, `EXA_API_KEY`). Solo muestra los nombres.
   * Sin dominio todavía: ver §3 bis.
6. **Cloudflare.**
   * Registros `A`/`AAAA` del dominio con proxy (naranja). SSL/TLS en **Full (strict)**.
   * Certificado de origen de Cloudflare en `/etc/predigol/origin/` y `PREDIGOL_TLS_MODE=origin`. Sin él, Caddy usa
     Let's Encrypt, que necesita el proxy apagado al emitir.
   * `predigolctl cloudflare trust` (la IP real del cliente viene de Cloudflare) y `predigolctl cloudflare firewall`
     (80/443 solo desde Cloudflare).
   * Caché: solo estáticos. Nunca `/api/*`.
7. **Datos.** Si vienen del portátil, el corte (§4) va **antes** del primer despliegue.
8. **Arrancar.** `predigolctl deploy`: construye con la versión exacta del código, copia previa, migra, aplica
   permisos, arranca y espera a que todo esté sano.
9. **PITR.** `predigolctl pitr init && predigolctl pitr backup`. Tras un corte ya lo hace `import`. En un servidor que ya corre sin PITR
   se activa con `predigolctl pitr-enable` (§7), no editando `predigol.env` a mano.
10. **Cuenta del dueño.**
    ```
    predigolctl create-user --email TU@CORREO --role SUPER_ADMIN --name "Tu nombre"
    ```
    * La contraseña queda en `/root/predigol-credentials/<correo>.txt` (600). Guárdala y borra el fichero.
    * En el primer inicio de sesión la app pide la verificación en dos pasos: escanea el QR con la app
      autenticadora y guarda los 10 códigos de recuperación. Es obligatoria para SUPER_ADMIN.
11. **Comprobar.** `predigolctl status` y `predigolctl health`; `https://DOMINIO/health` dice `"ok"`; la PWA se
    instala en Android y en iPhone (§10).
12. **Avisos.** Healthchecks.io: un check por tarea (`HC_PING_*`). UptimeRobot vigila `https://DOMINIO/health` y
    busca `"ok"`. Telegram: el bot de avisos del servidor (`PREDIGOL_ALERT_BOT_TOKEN` y `PREDIGOL_ALERT_CHAT_ID` de
    `predigol.env`, siempre los dos); si faltan, se usa el de la aplicación (`FBI_TELEGRAM_BOT_TOKEN` y
    `FBI_TELEGRAM_CHAT_ID` de `app.env`). `predigolctl alert-test` comprueba que llega y dice qué bot lo envió. Sentry
    (errores de la API y del worker, sin datos personales): el DSN de un proyecto en `FBI_SENTRY_DSN` de `app.env`.
    Cómo se ensaya cada aviso, uno a uno y sin que el problema sea cierto: `docs/owner/SIMULACROS_AVISOS.md`.

## 3 bis. Sin dominio todavía (solo la IP)

Se puede montar, ensayar y hacer el corte antes de tener dominio:

* `predigol.env`: `PREDIGOL_DOMAIN=<IPv4 del servidor>` y `PREDIGOL_TLS_MODE=internal`.
* Caddy firma el certificado de esa IP con su propia autoridad (`caddy/tls-internal.caddy`). El monitor, el humo de
  `release.sh` y la prueba de carga confían en esa raíz (`$PREDIGOL_DATA/caddy/data/caddy/pki/authorities/local/
  root.crt`).
* El navegador avisa ("no es privada") hasta que se confíe en esa raíz. La PWA y el acceso público necesitan el
  dominio.
* El día del dominio: `PREDIGOL_DOMAIN=dominio`, `PREDIGOL_TLS_MODE=acme` (o `origin` con Cloudflare) y
  `predigolctl deploy`. La web se reconstruye con su nueva dirección y las sesiones abiertas por IP dejan de valer.

## 4. Corte desde el portátil, sin dos workers a la vez

Fuera de partidos en juego y con el ensayo del servidor en verde (§11). Si el servidor tuvo un ensayo con datos, se
vacía antes: `predigolctl stop` y se borran `pgdata` y `raw` de ese ensayo. `import` solo escribe en una base vacía.

1. **Portátil: mantenimiento y parar el worker.** `scripts/dev-down worker`. Desde aquí el portátil no captura.
   Nunca puede haber dos workers encendidos: cada uno tendría su base, gastarían cuota y divergirían.
2. **Portátil: la copia final.** `deploy/cutover/export.sh` (en WSL, desde el backend).
   * Se niega si el worker sigue vivo o latió hace menos de 2 minutos.
   * Deja la marca `~/.fbi/worker-moved-to-server`: desde ese momento `scripts/dev-up` no arranca un worker en el
     portátil (ni tras un reinicio).
   * Cuenta cada tabla antes y después.
   * Hace `pg_dump` dentro del contenedor y empaqueta el RAW.
   * Escribe `~/cutover/<fecha>/` con `db.dump`, `raw.tar`, `manifest.json` y `SHA256SUMS`.
3. **Copiar al servidor.** `scp -r ~/cutover/<fecha> root@SERVIDOR:/root/import/`.
4. **Servidor: importar.** `predigolctl import /root/import/<fecha>`.
   * Antes de tocar nada comprueba los sha256 y que la base esté vacía.
   * Restaura como `fbi`, aplica los permisos y compara **cada** tabla con el manifiesto.
   * Extrae el RAW sin sobrescribir y cierra todas las sesiones del portátil.
   * Con PITR configurado, crea el *stanza* y una copia completa: la ventana de recuperación empieza ahí.
5. **Servidor: arrancar.** `predigolctl deploy` migra desde la revisión importada y arranca el worker. Su catch-up,
   anclado al ledger, recupera lo que vencía mientras tanto.
6. **Comprobar.** `predigolctl status`, la página System de la consola, `predigolctl backup` y la primera captura en
   vivo.
7. **DNS.** Ahora, no antes: el dominio apunta al servidor (proxy de Cloudflare). Prueba desde fuera, desde la PWA en
   Android y en iPhone, y que solo hay un worker latiendo (`raw.worker_heartbeats`).
8. **Cuentas.** Pasadas las pruebas:
   * las de QA, apagadas: `predigolctl accounts disable --domain predigol.local --confirm`;
   * el dueño elige una contraseña nueva al entrar (`predigolctl accounts require-password-change --email TU@CORREO`)
     y configura su segundo factor.
9. **Portátil.** Queda 7 días como respaldo frío, con el worker parado.

Vuelta atrás: mientras no se borre nada en el portátil, con el worker del servidor parado (`predigolctl stop`),
se borra la marca (`rm ~/.fbi/worker-moved-to-server`), se enciende allí el worker (`scripts/dev-up worker`) y se
devuelve el DNS. El servidor se vacía y se repite.

## 5. Operación diaria

| Comando | Qué hace |
|---|---|
| `predigolctl status` / `health` | contenedores, versiones y veredicto del monitor / el monitor, ahora |
| `predigolctl logs worker` | logs en vivo de un servicio |
| `predigolctl backup` / `restore-test` | copia / prueba de restauración, ahora; si la última copia ya pasó hoy no la repite: con su nombre, sí |
| `predigolctl pitr status\|backup [full]\|verify\|test` | el repositorio PITR |
| `predigolctl pitr whole` · `predigolctl pitr mark NOMBRE` | si la copia continua está entera; un momento al que volver por su nombre (§7) |
| `predigolctl pitr-enable /root/r2.env [--check-only]` / `--revert` | activa (o desactiva) el PITR en un servidor que ya corre; reinicia PostgreSQL una vez |
| `predigolctl rotate-db-passwords [--check-only]` / `--from-file` | contraseñas nuevas para los cinco roles de la base; reinicia PostgreSQL una vez y después la API, el worker y el messenger; no enseña ninguna. `--from-file`: tras una recuperación, les da a los roles las que tiene el fichero |
| `predigolctl db-roles [--check-only]` | crea los usuarios de la base que un despliegue añade (hoy, el del mensajero) y les da la contraseña del fichero; no reinicia nada. El despliegue lo hace solo |
| `predigolctl secrets-export` / `--off-server` | los secretos del servidor en un fichero cifrado con la clave pública del dueño; no imprime ningún valor. `--off-server`: al cubo, si algo ha cambiado (lo hace la copia de cada noche) |
| `predigolctl alert-test` | un mensaje de prueba a tu Telegram, por el mismo camino que usan los avisos; dice qué bot lo envió y no imprime ningún token |
| `predigolctl alert-drill --list\|KEY\|--all\|--healthchecks NAME\|--evidence` | un simulacro: el mensaje de un aviso (o de todos) a tu Telegram por el bot de verdad, sin que el problema sea cierto; lo lanza la sesión en la ventana y tú miras el teléfono (`docs/owner/SIMULACROS_AVISOS.md`) |
| `predigolctl sentry-drill` | UN error inventado a Sentry, con los ajustes de la API, para ver llegar el aviso de «excepción nueva»; no imprime el DSN |
| `predigolctl front-door` | Caddy lee el `Caddyfile` del checkout sin cortar ninguna petición; si no es válido, sigue con el que tenía. El despliegue lo hace solo |
| `predigolctl diag on [LLAVE.pub]` / `off` / `rotate` / `status` / `verify` | la cuenta de diagnóstico `predigol-diag`: mira el servidor y la base y no puede cambiar nada (§8) |
| `predigolctl root-door status` / `user NOMBRE LLAVE.pub` / `console-ok` / `close` / `confirm` / `open` | la entrada directa como root por SSH: se cierra desde tu propio usuario y, si no lo confirmas, vuelve sola (§8) |
| `predigolctl payment show` / `set` | dónde pagan los lectores: lo que se ve, y cambiarlo. Lo escribe el dueño en su computador (§8) |
| `predigolctl config-baseline [--status]` | toma la línea base del aviso «cambió la configuración» (solo huellas; imprime los nombres de los ficheros que mueve); `--status` no cambia nada |
| `predigolctl pgstat status\|enable\|top [N]\|reset` | las consultas que más cuestan, de `pg_stat_statements`: `enable` crea la extensión una vez (tras el reinicio de PostgreSQL que carga la biblioteca), `top` lista las N de mayor tiempo total (solo la forma de la consulta, nunca los valores), `reset` pone los contadores a cero; `status` dice qué falta |
| `predigolctl incident list\|show\|note\|severity\|open\|close …` | el registro de incidentes: la causa, los usuarios afectados, el cierre (`docs/owner/GUIAS_RESPUESTA_INCIDENTES.md`) |
| `predigolctl accounts list\|unlock\|mfa-reset\|revoke-sessions …` | cuentas, desde la terminal |
| `predigolctl maint` | particiones por delante, retención de restos (con copia verificada) y el índice del buscador al día; aparte y al final, la noche del 2 de cada mes, solo la última cuota de los partidos ya jugados (BE-156) |
| `predigolctl psql` | consola de la base en solo lectura |
| `predigolctl stop` / `up` | parar o levantar el conjunto; no se pierde nada |

Temporizadores (`systemctl list-timers 'predigol*'`):

| Tarea | Cuándo |
|---|---|
| monitor | cada 5 min |
| avisos de seguridad (inicios de sesión, cuentas, 401 y 403 del panel) | cada 5 min |
| copia del registro de incidentes a la base | cada 10 min |
| resumen semanal de incidentes | lunes 13:11 UTC (08:11 en Bogotá) |
| PITR: copia completa el domingo, diferencial el resto | 03:30 UTC |
| copia `pg_dump` cifrada fuera | 04:15 UTC |
| mantenimiento (particiones, retención) | 05:30 UTC |
| prueba de restauración del volcado | cada noche, al acabar esa copia (hacia las 05:30 UTC; OPS-049). El lunes a las 06:00 UTC mira que la hubo y, si no, la hace |
| verificación del repositorio PITR | miércoles 05:00 UTC |
| prueba real de PITR (restaurar a un punto en un servidor desechable) | primer martes del mes, 06:00 UTC |
| RAW fuera del servidor | cada hora, minuto :20 |

El monitor revisa:

* contenedores (también los que se reinician en bucle), HTTPS, el latido del worker (lo reinicia como mucho una vez por hora) y la captura en vivo;
* disco (aviso al 85 %) y su previsión, memoria, swap, carga, *steal* de CPU, conexiones de la base;
* el archivo de WAL, la edad de las copias, la verificación y la prueba del PITR;
* la cuota de API-Football, ejecuciones atascadas o fallidas, errores 5xx, el certificado;
* que `/api/v1/auth/me` sin sesión conteste 401 y los resultados que llevan horas sin liquidarse;
* que el Caddyfile, compose, los ficheros de entorno, la configuración de `sshd` y las unidades de systemd del kit sigan
  como en su línea base (`state/config.sha256`, solo huellas). La toman solos `predigolctl deploy` y `rollback` al
  terminar; a mano, como último paso de un cambio a mano, `predigolctl config-baseline` (con `--status` solo mira y
  nombra los ficheros que difieren). Hasta que se toma la primera, ese aviso calla.

Avisa solo cuando cambia el estado: UN mensaje al abrirse un problema («Grave: la página no responde. Díselo a Seguridad ahora.» y, debajo, `web.health · INC-2026-014`), un
recordatorio cada hora mientras un SEV1 siga abierto y UN mensaje de «Resuelto» al cerrarse. De 10 p. m. a 7 a. m. en Colombia solo
suenan un SEV1, lo que pase en la cuenta del dueño (`auth.newdevice`, `auth.privileged`) y un administrador nuevo en su grupo (`group.admin`); lo demás llega sin sonido. Los 502 de un despliegue o de
una vuelta atrás no cuentan. Cada problema es un incidente del registro (`state/incidents.jsonl`, que el temporizador de 10
minutos copia a `audit.incident_events`, para que viaje en las copias de la base). `security-alerts.sh` suma lo que sale de la
auditoría de la aplicación y del registro de Caddy: picos de inicios de sesión fallidos, cuentas en espera, un administrador
desde un dispositivo nuevo, cambios de rol o de contraseña de otra cuenta y picos de 401 y 403 en las rutas de administración; y
lo que sale del diario de `sshd`: una entrada al servidor desde una red que nunca se había usado, sin llave o con un usuario que
no es root, y un cambio en la lista de llaves que pueden entrar (las llaves con orden propia, las de GitHub, no cuentan). Y le
pregunta a Telegram adónde lleva lo que oyen nuestros bots: si no es a la página, alguien más tiene su clave (SEG-045). Y quién
administra el grupo de los lectores: el dueño y el bot, y el bot sin poder nombrar a otros (SEG-047).
Si el servidor arrancó de nuevo, lo dice (`host.restarted`), y lo intenta cada cinco minutos hasta que llega: la red puede tardar más que él (OPS-045).
Lo que escriben los demás guiones (una copia que falla, un interruptor) son frases que cualquiera entiende: qué pasó y a quién decírselo, y el nombre
técnico, si hace falta, en la línea de abajo (OPS-039; `tests/unit/test_owner_messages.py` lo mantiene).
Un aviso que no puede evaluarse (la base no contesta) no cierra los que ya estaban abiertos. La lista completa y qué hacer
ante cada uno: `docs/owner/GUIAS_RESPUESTA_INCIDENTES.md`.

## 6. Actualizar y volver atrás

Desde el portátil, una orden: `deploy/release.sh --host predigol` (un host de `~/.ssh/config`).

1. Exige los dos repositorios limpios y empujados a sus repositorios bare locales.
2. Pasa las puertas: ruff, mypy, pytest, lint, typecheck, tests y build de la web.
3. Empaqueta los bundles con sha256 y los lleva por SSH.
4. En el servidor pone exactamente esos commits y ejecuta `predigolctl deploy`.
5. Hace las pruebas de humo: `/health`, `/login`, HSTS, `/api/v1/auth/me` → 401, `/docs` → 404.

`predigolctl deploy`:

* se asegura de poder volver: con la copia que la cadena acaba de hacer y de probar; si además trae una migración, apunta un momento de la copia continua
  (`pre-deploy-<commit>-<fecha>`, OPS-044), que tiene lo escrito desde entonces. Con cualquier duda, un volcado propio, `pre-deploy`;
* migra con 5 intentos. Si falla, no toca lo que está en marcha;
* recrea solo lo que cambió. La base solo se reinicia si cambió su imagen;
* espera a que todo esté sano y pasa el monitor.

**Un cambio en `Caddyfile` o en `caddy/`** lo aplica el propio despliegue desde SEG-022 (`bin/front-door.sh`). El compose monta `./Caddyfile` como un
solo fichero, `git checkout` lo sustituye por otro con otro inodo y el contenedor seguiría viendo el viejo: por eso el fichero le llega a Caddy
por la entrada estándar. Lo toma sin cortar ninguna petición, no hace nada si nada cambió y, si no es válido, sigue con el que tenía y avisa.
A mano: `predigolctl front-door`. Un cambio de la **imagen** o de las variables de Caddy sí recrea el contenedor, con `compose up`.

**Qué ve un lector mientras se despliega.** La API falta entre 15 y 25 segundos y la web unos pocos. Desde OPS-029 la petición que llega en ese rato espera a la nueva, 45 segundos
como mucho, en vez de recibir un error; `/health` no espera, para que quien vigila el sitio vea que está caído. Un reinicio de PostgreSQL es otra cosa: la API sigue ahí y
responde con error hasta que la base vuelve.

`predigolctl rollback` arranca la versión anterior en segundos (sus imágenes se conservan). La base **no** se baja
de versión sola; si la versión anterior necesita el esquema anterior, se decide con el dueño: `alembic downgrade`, o volver al momento de antes de la
migración con `predigolctl pitr recover --confirm --name pre-deploy-…` (el nombre está en `deploy.log` y en `state/pitr-moments.jsonl`) y perder lo escrito
después. Si aquel despliegue hizo un volcado propio, ese es el de antes.

## 7. Copias y desastres

| Capa | Qué | Retención |
|---|---|---|
| PITR (pgBackRest → R2) | WAL continuo (máx. 5 min de retraso) + completa semanal y diferencial diaria, cifrado AES-256 | 4 completas (≈ 4 semanas) |
| Volcado diario | `pg_dump` leído entero, sha256 y los recuentos de las tablas clave en su misma foto (OPS-038); fuera cifrado con `age` | servidor: 3 días + 2 semanas por omisión (en producción, dos volcados como máximo desde el 25-dic-2026, con la copia en R2 comprobada); R2: 14 días, 8 domingos, 12 primeros de mes (los caduca el cubo, no el servidor) |
| RAW | `rclone copy --immutable`: solo añade, nunca modifica ni borra fuera | indefinida |
| Imágenes del sitio (`media`) | no se copian: el worker las vuelve a bajar solo, en un día y medio (§8) | — |

Pruebas automáticas: el volcado se restaura cada lunes en un PostgreSQL sin red; el PITR se verifica cada miércoles y
se restaura de verdad a un punto cada mes.

**Un hueco en la copia continua (OPS-043).** Si R2 no contesta durante horas, el WAL espera en una cola de 4 GiB, que con el uso de diciembre de 2026 se llena entre 6 y 13
horas. Llena, pgBackRest **tira lo que tiene y le dice a PostgreSQL que salió**: deja de fallar, `pgbackrest check` pasa y, sin embargo, no se puede volver a ningún momento
posterior al hueco hasta que haya otra copia. `predigolctl pitr whole` lo mira en R2, segmento a segmento, desde la última copia (0 entera, 1 hueco, 4 no contesta). El monitor
lo pregunta solo cuando algo falló desde esa copia; si hay un hueco, el aviso `pitr.wal` sigue abierto y empieza él la copia nueva, una vez por hueco.

**Un momento con nombre (OPS-043).** `predigolctl pitr mark NOMBRE` apunta un momento, antes de algo que pueda salir mal, y no dice que sí hasta haber visto fuera del servidor
la última copia y todos los segmentos hasta ese momento; con cualquier duda dice que no. Se vuelve con `pitr restore --name NOMBRE` (en una base aparte) o con
`pitr recover --confirm --name NOMBRE`, también después de otras copias: `state/pitr-moments.jsonl` guarda de cuál sale cada uno. A un nombre puesto a mano con
`pg_create_restore_point` solo se llega hasta la copia siguiente; después, por su hora, con `--time`.

### Copias fuera del servidor (R2)

Un solo cubo (`predigol-backups`), con carpetas que se bloquean y caducan cada una a su manera. R2 no tiene el Object Lock
de S3: tiene *bucket locks* por prefijo, que impiden borrar y sobrescribir hasta que vence el plazo, y reglas de caducidad
que borran después. Las pone el dueño (quitarlas exige un token de administración que **no está en el servidor**).

| Prefijo | Qué | Bloqueo | Caduca |
|---|---|---|---|
| `dumps/daily/` | el volcado del temporizador (y uno con etiqueta `r2-*`, `manual*` u `offsite*`); el previo a cada despliegue se queda solo en el servidor (SEG-005) | 14 días | día 15 |
| `dumps/weekly/` | el del temporizador de un domingo | 8 semanas | día 57 |
| `dumps/monthly/` | el del temporizador del día 1 | 12 meses | día 396 |
| `raw/` | el RAW, con su misma ruta (`api-football/AAAA/MM/DD/…`) | indefinido | nunca |
| `audit/` | (fase S8) | 12 meses | día 396 |
| `pitr/` | pgBackRest | **ninguno**: pgBackRest borra sus copias caducadas | lo hace él |
| `_probe/` | pruebas de `r2-setup.sh` | ninguno | — |

`bin/offsite-tiers.sh` decide los niveles de un volcado solo por su nombre. `backup.sh` cifra con la clave **pública**
`age`, sube a cada nivel, comprueba el tamaño allí y solo entonces marca la copia como verificada
(`offsite.verified_at` en su `.json`, y `state/offsite.json`, que es la prueba que queda cuando el volcado rota: con varios
despliegues al día, el del temporizador sale del disco en unas horas, SEG-013; la de la copia del día 1, que se guarda un año, queda aparte en `state/offsite-monthly.json`); **nunca borra nada fuera** (el candado lo
rechazaría) y avisa si encuentra una copia mucho más vieja que su nivel (falta la regla de caducidad). El `.json` que viaja
con el volcado lleva el sha256 del fichero cifrado: quien lo baja lo prueba antes de descifrar.

En el servidor, un volcado cuya copia nunca se verificó se conserva aunque las reglas de rotación lo soltarían (puede ser el
único), pero solo mientras ningún volcado **más nuevo** haya llegado al cubo y solo los `BACKUP_KEEP_UNVERIFIED` (6) más
recientes: un cubo inalcanzable durante semanas no puede llenar el disco con volcados de 5 GB (el aviso salta a las 26 h).

Con la copia fuera, en el servidor quedan **dos como máximo** (decisión del dueño, 25-dic-2026; `BACKUP_KEEP_DAILY=1` y `BACKUP_KEEP_WEEKLY=1`): la
última que pasó la prueba de restauración y la más nueva. Solo hay una tercera mientras otra copia termina en mitad de una prueba: `backup.sh` no quita
el volcado que se está probando (`state/restore-test.now` dice cuál, y vale mientras la prueba tiene su candado; OPS-036).

Puesta en marcha (una vez; el dueño ha creado antes el cubo, los dos tokens —«copias» y «PITR», ambos *Object Read & Write*
solo sobre ese cubo—, los bloqueos y las reglas, y su par `age` en su portátil):

1. `/root/r2.env` (600): `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `AGE_RECIPIENT`
   (y, para S2b, `R2_PITR_ACCESS_KEY_ID`, `R2_PITR_SECRET_ACCESS_KEY`). Nunca la clave privada: el script la rechaza.
2. `bin/r2-setup.sh /root/r2.env --check-only`: configura rclone (fichero 600, sin claves en la línea de órdenes), prueba el
   cubo y **prueba los candados**. Sin `--check-only`, además escribe `BACKUP_RCLONE_REMOTE=r2:<cubo>`,
   `BACKUP_AGE_RECIPIENT` y `RAW_RCLONE_REMOTE=r2:<cubo>/raw` en `predigol.env` (copia `.before-r2-<fecha>`), hace un
   volcado `r2-first` y descarga su hash.
3. Primera pasada del RAW (unos 290 000 ficheros, 2,5 GB): `RAW_SYNC_TRANSFERS=16 predigolctl raw-sync --full`. Después
   `raw-sync.sh` corre cada hora y solo mira las carpetas de **hoy y ayer** (UTC) de cada proveedor, porque el almacén
   escribe `<proveedor>/AAAA/MM/DD/` por el día de la captura: así lo que cobra R2 por listar no crece con la edad del
   almacén (rclone lista el destino una vez por carpeta, y el almacén gana ~12 000 ficheros al día). Una vez al día
   (`RAW_SYNC_FULL_HOURS`, 24) hace una pasada **completa**, la red de seguridad para lo que aparezca en otro sitio (una
   importación de un almacén antiguo). Una pasada que sigue en marcha cuando toca la siguiente no es un fallo: la
   siguiente se salta. Deja `state/raw-sync.json` (cuándo, de qué tipo, cuándo fue la última completa, cuántos ficheros y
   cuántos vacíos de los últimos 7 días); si una pasada falla, su registro queda en `state/raw-sync.last-failure.log`.
4. `bin/r2-lock-check.sh [--tier daily|weekly|monthly|raw]`: sube un fichero de prueba a cada prefijo e intenta borrarlo y
   sobrescribirlo; ambas cosas deben fallar. Corre solo cada domingo con el volcado semanal; `state/lock-check.json` lo lee
   `healthcheck.sh` (un fallo es **problema**). Los ficheros de prueba se quedan hasta que vence su candado.
5. En el portátil del dueño (la clave privada no sale de allí): `bin/r2-restore-drill.sh r2.env age.key [--tier weekly]`
   baja el último volcado del nivel, prueba su hash, lo descifra, lo restaura en un PostgreSQL sin red y compara versión
   y recuentos. Imprime y guarda en un JSON el tiempo de cada fase (descarga, descifrado, arranque, carga, restauración y
   verificación): es el RTO medido. Con `--save-encrypted CARPETA` deja además allí el volcado **cifrado** y su manifiesto
   (lo que se copia al disco externo para la copia mensual sin conexión); el volcado en claro no sale del contenedor. El
   volcado entra en el contenedor como un flujo `tar` (`docker cp -`), no como un montaje de carpeta, así que sirve cualquier
   `docker`, también el de Windows visto desde WSL, donde un montaje de una carpeta de WSL no llega al motor.

`healthcheck.sh` vigila: el último volcado verificado fuera tiene menos de 26 h, el RAW se sincronizó hace menos de 3 h
(aviso) o 12 h (problema), la última pasada completa del RAW tiene menos de 36 h (aviso) o 5 días (problema), no hay
ficheros vacíos nuevos en el RAW y los candados se probaron hace menos de 10 días.

### Activar la copia continua de la base (PITR)

Una sola vez, cuando las copias de arriba ya funcionan (hay un volcado verificado fuera) y el dueño ha creado el segundo token
(«PITR»: *Object Read & Write* solo sobre el cubo) y lo ha añadido a `/root/r2.env` como `R2_PITR_ACCESS_KEY_ID` y
`R2_PITR_SECRET_ACCESS_KEY`. `PITR_CIPHER_PASS` ya está en `predigol.env` (se genera una vez y se guarda en el gestor de
contraseñas del dueño; el script nunca la crea).

```
predigolctl pitr-enable /root/r2.env --check-only    solo prueba el token: escribe, lee y borra un objeto en pitr/_probe/
predigolctl pitr-enable /root/r2.env                 lo activa
predigolctl pitr-enable --revert                     lo desactiva (el repositorio del cubo no se toca)
```

Se niega, sin cambiar nada, si hay un despliegue en marcha, si hay partidos en juego (`PITR_ALLOW_LIVE=<motivo>` lo permite y
el motivo queda anotado), si no hay una copia de la base verificada fuera en las últimas 26 h, si falta
`PITR_CIPHER_PASS`, si el PITR ya está activo o si quedan menos de 20 GB libres (`PITR_ENABLE_MIN_FREE_GB`). Después de probar
el token guarda `predigol.env.before-pitr-<fecha>`, pone `PITR_S3_*`, **recrea PostgreSQL una vez** (≈ 1 min), comprueba que el
contenedor que corre tiene el cubo que dice el fichero y ejecuta `pitr.sh init` (crea el *stanza* y hace `check`: un segmento
de WAL viaja al cubo y se verifica allí). Si falla cualquiera de esos pasos deja `predigol.env` byte a byte como estaba y vuelve a
recrear PostgreSQL: archivar con errores acumula WAL en `pg_wal`, y una base que no puede archivar es peor que una que no lo
intenta.

PostgreSQL sigue sin publicar ningún puerto (SEG-005): solo lo alcanzan la red de la pila y `docker exec`. **Por qué solo
aquí:** compose interpola `PITR_*` en la definición del contenedor, así que cambiarlos hace que el siguiente `predigolctl deploy` recree PostgreSQL sin
que nadie lo haya previsto. Este script es ese reinicio, previsto.

Después, de uno en uno y fuera de un partido: `predigolctl pitr backup full` (la primera copia completa), `predigolctl pitr verify`
(relee todo el repositorio) y `predigolctl pitr test` (una restauración de verdad a un punto, en un contenedor desechable).

### Copia de los secretos

Sin `PITR_CIPHER_PASS` el repositorio PITR no se puede leer, y sin `FBI_AUTH_SECRET_KEY` los secretos TOTP de las cuentas no
se pueden descifrar; ninguna de las dos está en otra copia. `predigolctl secrets-export` empaqueta `predigol.env`, `app.env` y
la configuración de rclone en **un solo fichero**, cifrado con la clave **pública** `age` del dueño (`BACKUP_AGE_RECIPIENT`):

```
predigolctl secrets-export                  /root/secrets-<fecha>.tar.age (600)
predigolctl secrets-export --out DIR        en otra carpeta
predigolctl secrets-export --off-server     al cubo, r2:<cubo>/secrets/, si algo ha cambiado desde el último que llegó
```

La tercera la llama la copia de cada noche (OPS-047): compara los tres ficheros con la marca que guardó del último envío
(`state/secrets-offsite.json`, 600; una huella con sal de los ficheros enteros, que no se imprime), manda uno nuevo si han cambiado, lo lee de
vuelta y no deja ninguno en el servidor. `secrets/` no tiene candado en el cubo; los anteriores no se borran. Si no puede salir, la copia de la
base no falla y el dueño recibe un aviso.

No imprime ningún valor ni su hash, y no escribe nunca una copia en claro en el disco (`tar` va directo a `age`). Dentro lleva
un `MANIFEST.txt` con los **nombres** de los ajustes (cuáles tienen valor y cuáles están vacíos) y las rutas que tienen en el
servidor. Sin la clave privada, que solo está en el portátil y en el gestor del dueño, el fichero es ruido: puede viajar,
guardarse en el gestor como adjunto e ir a la copia sin conexión. Se copia al portátil, se guarda y **se borra del servidor**
(lo que contiene ya está en claro en el servidor: dejarlo no protege nada). Se repite cada vez que se rota un secreto.
Para abrirlo, en el portátil: `age -d -i clave.txt secrets-<fecha>.tar.age > secrets.tar` y `tar -xf secrets.tar`; los
ficheros salen bajo `bundle/` con las rutas del servidor. Ninguna restauración exige teclear un valor.

### Podar Docker

Cada despliegue construye imágenes de ~1 GB y la caché de construcción crece. `bin/prune.sh` (`predigolctl prune
[--dry-run]`; `deploy` lo ejecuta al terminar) conserva siempre las imágenes que usa algún contenedor, las de
`state/versions.env`, las de los tres últimos despliegues —nuevas **y anteriores**: `predigolctl rollback` las necesita— y
las tres más recientes de cada servicio (dos de PostgreSQL); quita el resto, las imágenes huérfanas de más de 24 h y la
caché por encima de 4 GB. Nunca corre mientras un despliegue, una vuelta atrás o una importación tienen su cerrojo.

Los **volúmenes** no se podan por regla. `bin/prune.sh --volumes NOMBRE[,NOMBRE] --confirm` borra solo los que se nombran, y
solo si ninguno lo usa un contenedor, ninguno es del proyecto `predigol` y el último volcado tiene una copia verificada
fuera de menos de 26 h. Antes se inspecciona cada uno y el dueño ve la lista: lo borrado no vuelve.

Cada poda (también la de volúmenes; no la de `--dry-run`) deja constancia en `state/prune.json`:
`{"at": "<UTC ISO>", "freed_bytes": N, "items": ["image predigol-web:abc", "volume xyz", ...]}`, más el detalle (imágenes y
volúmenes quitados, porcentaje de disco antes y después). El informe de almacenamiento lo lee y la consola lo muestra como
«Última limpieza». `freed_bytes` es lo que baja el disco usado (`df`) durante la poda: es aproximado, porque otros procesos
escriben a la vez, y nunca es negativo. Un volumen que Docker no pudo quitar se dice en el registro, no entra en el fichero y
la salida es 1. Si no se puede escribir el fichero, `prune.sh` lo dice, no deja ningún temporal y sale con 1 (lo limpiado
sigue limpio; solo falta la constancia).

**Si se pierde la base o el servidor:**

1. Servidor nuevo y §3, pasos 1–6, con los **mismos** `PITR_*` y `PITR_CIPHER_PASS` (del gestor de contraseñas).
2. `predigolctl pitr recover --confirm` restaura desde R2 hasta el último WAL archivado, o hasta un momento:
   `--time "2026-10-08 12:00:00+00"` o `--name NOMBRE`.
   * Si hay una carpeta de datos, la aparta (`pgdata.before-recover-<fecha>`); nunca la borra. Por eso hace falta sitio para otra
     base: si no lo hay, lo dice antes de parar nada.
   * Arranca la base en una línea temporal nueva, levanta el resto y hace una copia completa.
3. RAW: `rclone copy r2:CUBO/raw /srv/predigol/raw --exclude '_lockcheck/**'` y `chown -R 1000:1000 /srv/predigol/raw`.
4. `predigolctl health`.

Sin PITR, el último volcado: se baja con rclone, se descifra con `age -d` en una máquina con la clave, y se usa
`predigolctl import` con su `manifest.json`.

Para recuperar solo unos datos (un borrado por error), `predigolctl pitr restore --time …` levanta una copia aparte
en `127.0.0.1:55432`, sin tocar la base en marcha.

## 8. Seguridad

* **Entrada:**
  * Cloudflare delante; el cortafuegos solo acepta 80/443 desde Cloudflare;
  * PostgreSQL, la API y la web no publican puertos;
  * 1 MB por petición en Caddy, 256 KiB en la API.
* **API:**
  * sin `/docs` ni `/openapi.json`; `/health` sin detalles;
  * cookie `__Host-predigol_session`: `Secure`, `HttpOnly`, `SameSite=Strict`;
  * CSRF: cabecera propia y comprobación de origen;
  * límites por IP, por cuenta y por inicio de sesión;
  * auditoría de cada escritura del Admin Console.
* **Cuentas:**
  * sin registro público: las crea el dueño;
  * segundo factor TOTP con QR y 10 códigos de recuperación, obligatorio para SUPER_ADMIN;
  * bloqueo progresivo tras 5 fallos; contraseña temporal que se cambia al entrar;
  * sesiones de 7 días (24 h para administradores) con caducidad por inactividad y revocación;
  * historial de accesos en Perfil → Seguridad.
* **Base de datos:** un rol por servicio y ninguno superusuario (§1).
* **Contenedores (SEG-015):**
  * la API, el worker, el mensajero, la web y los de un solo uso corren sin ninguna capacidad del núcleo (`cap_drop: ALL`) ni forma de ganarla
    (`no-new-privileges`). Caddy conserva una, la de abrir los puertos 80 y 443. PostgreSQL arranca como root para preparar su carpeta y sigue
    con las de Docker;
  * Caddy, la web y el servidor de imágenes están en la red `front`, donde solo alcanzan la API. PostgreSQL está en la otra (`default`), con la API, el worker, el
    mensajero y las órdenes sueltas: desde la web nadie puede ni abrirle una conexión;
  * la API y el mensajero no reciben las claves de API-Football, The Odds API, Exa ni Anthropic: solo las usa el worker. Cada uno recibe de
    `app.env` los secretos que necesita (`x-worker-only` en el compose), y una prueba falla si uno nuevo no dice quién lo usa;
  * Caddy va fijado por versión y huella, y Dependabot propone la siguiente. Subirla recrea Caddy: un par de segundos sin web.
* **Cabeceras:** HSTS de un año; CSP (solo este origen); sin incrustar.
* **Funciones de servidor de la web (R02):** en `/_serverFn/*` Caddy solo deja pasar una llamada de la propia app (cabecera `x-tsr-serverFn: true`,
  sin `Sec-Fetch-Mode: navigate`, sin pedir `text/html`); lo demás recibe un 403 vacío con CSP `default-src 'none'`. Es un filtro, no
  autenticación. Detalle y pruebas: `docs/security/R02_SERVER_FUNCTIONS.md`, `bin/serverfn-matrix.sh`, `bin/serverfn-probe.sh`.
* **Secretos:** solo en `/etc/predigol/*.env` (600), generados por `install.sh`; nada en imágenes, Git ni logs.
  Detalle: `docs/owner/SECRETS_AND_ROTATION.md`.

### Las imágenes del sitio (`/media/`, SEG-039)

El navegador de cada lector pedía cada escudo, bandera y foto al servidor del proveedor de datos: 98 en una visita a Inicio. Otra empresa veía quién lee PrediGol, cuándo y qué
página. Ahora salen de aquí (decisión del dueño, 23-dic-2026).

* **Las baja el worker, antes y no cuando alguien las pide.** Con `FBI_IMAGE_MIRROR=1`, cada media hora, en un proceso propio: dos por segundo como mucho. Primero competiciones y
  banderas, los equipos con partidos estas semanas, los demás equipos, los jugadores en plantilla y los entrenadores; al final, el resto. Son unas 250.000 y 3 GB: un día y medio la
  primera vez. Después, solo las nuevas, y cada cierto tiempo pregunta si alguna ha cambiado (una semana los escudos, un mes las fotos). No gastan peticiones de la cuota.
* **Ningún lector puede hacer que este servidor llame al proveedor.** Si el proveedor pide parar, se para una hora o lo que él diga.
* **No se guarda lo que llega sin mirarlo.** Un PNG se vuelve a escribir con los mismos píxeles, el nombre de su autor si lo trae y nada más, y pesa la mitad. Un GIF pasa a PNG. Un
  JPEG o un WebP se quedan como son, sin lo que venga detrás de su final. Lo que no es una imagen se rechaza.
* **Lo que no hay es un 404, y la página pone las iniciales.** También los dibujos de relleno del proveedor («NO PHOTO YET», «image not available», la silueta gris). Los que ya ha
  mirado alguien están en una lista (`KNOWN`, en `src/fbi/images/book.py`); uno nuevo se reconoce porque es igual para treinta o más.
* **Cada escudo tiene al lado el de una lista** (UX-611): `teams/33.s.png`, de 64 píxeles y 64 colores, la décima parte de peso. Lo hace el mismo proceso con el que acaba de guardar,
  sin pedir nada fuera; los que falten, dos minutos en cada pasada (`small` y `left_small` en su fila). Mientras no está, la puerta da el grande.
* **Solo hay seis formas de dirección:** `/media/football/{teams,leagues,players,coachs}/N.png`, `/media/flags/cc.svg` y, de un club o una competición, `/media/football/{teams,leagues}/N.s.png`.
  No piden sesión, y en el registro de Caddy no se escriben.
* **Los ficheros los lee un contenedor que no tiene nada más** (`media`): ni claves, ni certificado, ni dónde escribir. Un servidor de ficheros sigue los enlaces a donde lleven, y
  esa carpeta la escribe el worker, que es quien más lee de fuera. Si se para, el sitio sigue y salen iniciales.

```
docker exec predigol-worker python -m scripts.image_mirror status     cuántas hay de cada clase, cuántas faltan (left_shown: de las que se ven) y por qué se rechazó alguna
```

Cada pasada deja su fila en el libro (`raw.ingestion_runs`, trabajo `image_mirror`). Para dejar de bajar, `FBI_IMAGE_MIRROR=0`: las que hay se siguen viendo. Para empezar de
cero, se vacía `/srv/predigol/media`; esa primera carga puede ir más deprisa a mano (`run --per-second 4`; más de cinco
no se puede). Mientras corre, las pasadas del worker ven que ya hay una y se van.

### La cuenta de diagnóstico (`predigol-diag`, SEG-025)

Las sesiones que trabajan con el servidor comparten una llave que lo abre todo, y casi todo lo que hacen con ella es mirar: consultas, registros, si un contenedor va
bien, un guion que mide algo. Esta cuenta mira y nada más. No tiene `sudo`, ni Docker, ni contraseña, ni terminal, ni túneles; su llave ejecuta un único programa.

```
ssh predigol-diag status                                   contenedores, reinicios, memoria, unidades y temporizadores
ssh predigol-diag deploys                                  el despliegue que corre ahora y los últimos
ssh predigol-diag deploys f7a7042                          uno de los ocho últimos, paso a paso: lo que escribió la cadena y cada uno de sus guiones
ssh predigol-diag config                                   qué ajustes hay, y el valor de los que son una palabra o un número, como los tiene el worker
ssh predigol-diag logs api --since 90m --grep ERROR        el registro de un servicio, saneado
ssh predigol-diag logs kit --since 24h                     lo que escribieron las copias, la PITR y el mantenimiento
ssh predigol-diag 'db "SELECT count(*) FROM core.fixtures"'   una consulta de lectura
ssh predigol-diag db < consulta.sql                        la misma orden con la consulta en un fichero, en las líneas que haga falta
tar -cz FICHEROS | ssh predigol-diag measure run - medir.py   un guion propio, al lado de producción (abajo)
ssh predigol-diag help                                     todo lo que se le puede pedir
```

* **La base.** Entra como `predigol_readonly`, que lee lo que el manifiesto de `db/grants.sql` clasifica como fútbol, trabajo propio de PrediGol o el libro de
  migraciones. Una cuenta, un dato de un lector o un aviso están cerrados, y una tabla nueva también hasta que alguien escriba su línea. Diez conexiones, 10 segundos por
  consulta, y una respuesta enorme se corta sin gastar la memoria ni el disco del servidor.
* **Lo que sale.** Todo pasa por `diag-sanitize`: correos, direcciones públicas, llaves, contraseñas y testigos salen tapados. Sin él no sale nada. Las claves del propio
  servidor se tapan por su valor, tengan la forma que tengan, y `diag verify` comprueba que ninguna está en lo que la cuenta puede leer.
* **Abrirla:** `predigolctl diag on LLAVE.pub`, con la llave **pública** hecha en el equipo que va a entrar. Compara lo que `sshd` hace con root antes y después y retira
  su fichero si cambia algo. Después, `predigolctl diag verify`: una línea PASS o FAIL por promesa.
* **Cerrarla:** `predigolctl diag off`. En el acto dejan de valer su llave y su usuario de la base, y se cortan sus sesiones y sus mediciones. No borra nada más.
* **Tras un despliegue** que cambie `predigol-diag-shell`, `diag-sanitize` o `diag-measure`, `predigolctl diag on` (sin fichero) pone la copia nueva; `verify` avisa si falta.
* **Desde PowerShell,** todo lo que lleve `<` o `|` va dentro de `cmd /c`: su propia tubería cambia los bytes y una carpeta llega rota.
  `cmd /c "ssh predigol-diag db < consulta.sql"`, `cmd /c "tar -cz src medir.py | ssh predigol-diag measure run - medir.py"`.
* `psql` tiene que estar en el servidor: `apt-get install postgresql-client-16`.

**Mediciones (`measure`, SEG-033).** Un guion de una sesión corre en un contenedor propio, no dentro de la API. Tiene la imagen de producción, un núcleo, 1,5 GB de memoria
y 30 minutos (`--minutes`, hasta 120). No tiene red, ni claves, ni disco, ni privilegios.

```
tar -cz src medir.py | ssh predigol-diag measure run - medir.py 2026-12-23    la carpeta va con la pregunta; espera al resultado (150 segundos como mucho)
tar -cz src medir.py | ssh predigol-diag measure put ia525                    una carpeta que se queda una semana, para medir varias veces
ssh predigol-diag measure start --minutes 90 ia525 medir.py                   sin esperar: contesta con el nombre de la medición
ssh predigol-diag measure ps | out MEDICIÓN [--tail 50] | stop MEDICIÓN | rm ia525
ssh predigol-diag measure run -m scripts.competition_tables show --league 239 un guion del paquete, el que tiene producción, sin carpeta: mira y no puede escribir
```

* **Lo que encuentra el guion:** la base en `settings.database.psycopg_url`, con el mismo usuario de lectura; su `src/` por delante del paquete instalado; las respuestas
  guardadas del proveedor en `/app/data/raw`; los resultados anteriores en `/prev`; y los ajustes que son palabras (`on`, `shadow`, un número) como los tiene producción.
* **Con `--lab` habla además con Claude,** mientras el laboratorio esté abierto (`predigolctl lab`, abajo).
* **Su resultado es lo que imprime,** saneado: los últimos 15 MB como mínimo, durante una semana. Las palabras que se le pasan no llevan espacios ni comillas.
* **No empieza otra** si ya corren tres, si hay un despliegue en marcha o si al servidor le queda poca memoria. Si falta memoria, lo primero que se para es la medición.
* **Lo que no evita:** quien tenga la llave puede hacer consultas pesadas o retener un cerrojo de aviso de la base mientras dura su medición, y retrasar así un trabajo. No puede
  leer ni cambiar más. `predigolctl diag off` lo corta en el acto.

### Los interruptores (`predigolctl switch`, SEG-034)

Encender o apagar una pieza de la aplicación es cambiar una palabra de `app.env` y arrancar de nuevo quien la lee. Se hacía con un guion para cada vez, como root, que dejaba en
el servidor una copia de `app.env` con todas las claves. Ahora es una orden, y quien la da no necesita una consola.

```
ssh predigol-switch list                                                          cómo está cada uno, qué puede ser y a qué vuelve
ssh predigol-switch try FBI_HOME_LINES=on                                         qué cambiaría, y si se puede hacer ahora
ssh predigol-switch "set FBI_HOME_LINES=on --why Cada resultado lleva una línea que lo cuenta"   cambiarlo
ssh predigol-switch "off FBI_HOME_LINES --why Sale una línea repetida"                            volver atrás, en el acto
ssh predigol-switch status                                                        el cambio que se está haciendo, o cómo acabó el último (log 50: los últimos cincuenta)
```

* **La lista es cerrada:** `deploy/vps/switches.conf` dice qué interruptores hay, qué palabras admite cada uno y a cuál vuelve. Uno nuevo, o una palabra nueva, es una línea de
  ese fichero en el PR que trae su código, con quién lo decidió. No hay ahí claves, direcciones ni textos, ni `FBI_PICKS_SOURCE`, que es solo del dueño.
* **`set`** no se hace con un despliegue en marcha, y espera a que nadie esté a mitad de una escritura larga: unos dos minutos y medio. **`off`** solo lleva a donde dice la lista,
  y por eso no espera más que a los minutos en que un despliegue cambia los servicios: menos de un minuto.
* **Si los servicios no quedan bien, todo vuelve solo a como estaba,** también si alguien lo para a mitad. Si se corta la conexión, el cambio sigue.
* **El motivo de `set` es lo que el dueño lee en su teléfono** (OPS-039): «Encendido: la crónica ya cuenta las noticias del partido». Se dice qué cambia para quien entra a la página,
  sin códigos y sin contar quién lo decidió, que ya está en la lista; si no, la orden no empieza y dice cómo escribirlo. No le llega lo que empieza y acaba en `shadow` o `off`: ningún
  lector ve nada distinto. Todo queda escrito en `state/switches.jsonl`, y de `app.env` no queda ninguna copia.
* **La llave:** `predigolctl switch key on LLAVE.pub`, con una pública que no abra nada más; `switch key off` la quita. Solo da estas órdenes y las de abajo: quien la tenga puede
  mover los interruptores de la lista entre sus palabras, correr los guiones de la otra lista, y nada más. Desde el servidor, `sudo predigolctl switch ...` hace lo mismo sin llave.

### Una clave de un proveedor (`predigolctl secret`, SEG-038)

La cambia el dueño, nunca una sesión. Se pega en la terminal sin que se vea, se prueba con su proveedor y se pone igual que un interruptor: si los servicios no quedan bien, vuelve la de
antes. No queda en ninguna línea de órdenes, registro ni copia.

```
ssh predigol predigolctl secret list                              las seis que hay, dónde se crea cada una y cuándo se cambió
ssh -t predigol "predigolctl secret set FBI_APIFOOTBALL_KEY"      cambiarla: pide la nueva y tarda unos tres minutos
```

La lista está en `deploy/vps/secrets.conf`; lo propio de cada una, en `docs/owner/SECRETS_AND_ROTATION.md`.

### Dónde pagan los lectores (`predigolctl payment`, SEG-052)

A nombre de quién, la llave Bre-B y la imagen del QR. Los escribe el dueño en su computador, con «Mis datos de cobro», que llama a esta orden; nunca una sesión. Quedan en
`/srv/predigol/payment/`, que la API solo lee, y se ven en la petición siguiente: nada se reinicia. La orden le pregunta a la propia API qué enseña; si no es lo que se escribió, vuelve lo
de antes. Cada cambio le llega al dueño a Telegram y queda en `state/payment/`; uno hecho a mano es el aviso `config.drift`.

```
ssh predigol predigolctl payment show          lo que ve quien va a pagar
ssh -t predigol "predigolctl payment set"      lo mismo que la ventana, si un día falta el PC (la imagen se queda la que haya)
```

### Las cargas y las firmas (`predigolctl task`, SEG-035)

Lo que una sesión escribe a mano en la base (una carga de estadios, una firma del dueño) era un `docker exec` como root dentro del worker. Ahora es una orden, con la misma
llave que los interruptores.

```
ssh predigol-switch task list                                                              los guiones que hay y para qué es cada uno
ssh predigol-switch "task run venue_geo link --apply --why Lo aprobó el dueño el 23-dic"   correr uno y esperar a lo que imprime
ssh predigol-switch task status | stop | log 20 | out TAREA                                el que está corriendo, pararlo, los últimos, lo que imprimió uno
cmd /c "ssh predigol-switch task put wd.json < wd.json"                                    un fichero para el guion, que lo ve en /task/wd.json (files, get, rm)
```

* **La lista es cerrada:** `deploy/vps/tasks.conf`. Son guiones del paquete, los que producción tiene desplegados: ninguno es de la sesión ni toca cuentas, datos de lectores,
  contraseñas o la estructura de la base. Uno nuevo es una línea de ese fichero en el PR que lo trae.
* **Dónde corre:** en un contenedor propio (`task`, en `docker-compose.yml`), con los permisos del worker sobre la base, un núcleo, 1,8 GB y los minutos que dice la lista. No tiene
  más claves que la del laboratorio, y solo los guiones que la lista marca con `lab`.
* **Una frase va entre comillas** (`--reason 'FIRMO...'`) y nada de ella se ejecuta. Un fichero solo puede ser de `/task`.
* **Una tarea cada vez,** y ninguna mientras un despliegue cambia los servicios. Si se corta la conexión, sigue. Pararla deshace lo que no hubiera confirmado todavía en la base.
* **Al dueño le llega la que falla.** Todas quedan escritas en `state/tasks.jsonl`, y el resumen semanal le dice cuántas hubo.
* **Para mirar con un guion del paquete no hace falta esto:** `ssh predigol-diag measure run -m scripts.NOMBRE`.

### El laboratorio, con el código de una rama (`predigolctl lab`, SEG-037)

Probar la crónica de una rama contra el modelo de verdad, antes de fusionarla, era copiar la rama dentro del worker como root, con todas las claves a su lado: dieciocho veces en dos
días, el 16 y el 17-dic-2026. Ahora ese guion corre donde cualquier medición, sin red y sin claves, y habla con Claude por una puerta que está abierta mientras alguien lo haya dicho.

```
ssh predigol-switch "lab open --usd 3 --why Muestra de la v4 antes de fusionar"         abrirlo: hasta 3 USD y durante 24 horas (--hours, hasta 72)
tar -cz src v4lab.py | ssh predigol-diag measure start --lab --minutes 60 - v4lab.py    medir con él; out, ps y stop, como siempre
ssh predigol-switch lab status | close                                                  lo que lleva gastado, y cerrarlo
```

* **El guion no cambia:** llama a Claude con el código de siempre (`call_json(..., lab=True)`), con los modelos que tiene producción. `ps` y el final de la medición dicen cuántas
  llamadas hizo y lo que costaron. No puede escribir en la base: el resultado es lo que imprime.
* **La puerta** es el paquete de producción en otro contenedor (`lab-gate`; `fbi.ai.lab_gate`), que dura lo que la medición. Pone la clave del LAB, que el guion no ve, y apunta cada
  llamada en `ai.usage`, con el nombre `lab-gate`. Solo deja pasar preguntas: ni búsqueda web, ni ficheros, ni direcciones, ni lotes.
* **El dinero:** no hace una llamada que pueda pasar de lo que dice `--usd`, ni cuando el LAB ha gastado su mes. Es el mismo presupuesto del LAB de siempre.
* **Varias a la vez,** hasta las tres mediciones de siempre, para comparar variantes: todas gastan de la misma apertura, que solo puede pasarse en lo que cuesten las llamadas que ya
  estaban en camino. Al cerrarlo, esas terminan y se apuntan.
* **El dueño recibe en Telegram** cuándo se abre, para qué, con qué tope, y lo gastado al cerrarlo. Queda escrito en `state/lab.jsonl`.

### Cerrar la entrada directa como root (`predigolctl root-door`, SEG-027)

Una sola llave, sin contraseña y compartida, abre una consola de root desde cualquier sitio. Al cerrarla, root solo entra con las llaves que ejecutan una única
orden (los despliegues y las auditorías de GitHub), y una persona entra con su usuario y su contraseña de `sudo`. Se hace una vez, en este orden:

1. **En tu computador**, una llave nueva **con contraseña**: `ssh-keygen -t ed25519 -a 100 -f ~/.ssh/predigol_admin`. La contraseña la escribes tú y la guardas en tu
   gestor. No la cargues en el agente de SSH: desde ahí la usaría cualquier programa.
2. **Tu usuario:** se sube el fichero `.pub` y, en una terminal, `predigolctl root-door user NOMBRE LLAVE.pub`. Pide en ese momento la contraseña de `sudo`.
3. **La última red:** entra por la consola VNC del panel de Contabo con ese usuario y escribe `sudo predigolctl root-door console-ok`.
4. **Las sesiones** miran y miden con `predigol-diag`, y mueven los interruptores, hacen las cargas y abren el laboratorio con `predigol-switch`. `predigolctl root-door status` dice quién sigue entrando como root.
5. **Cerrar:** `ssh` con tu usuario y `sudo predigolctl root-door close`. Sin cerrar esa ventana, abre **otra** y escribe `sudo predigolctl root-door confirm`.

* **No puede dejarte fuera.** `close` no hace nada si falta algo de la lista, y dice qué. Si en 10 minutos no llega la confirmación desde una conexión nueva, o si la
  máquina se reinicia antes, todo vuelve solo a como estaba. Una ventana que ya estaba abierta no sirve para confirmar: no prueba nada.
* **No borra nada.** Las líneas de `authorized_keys` quedan como comentario y `sshd` recibe un fichero, `05-predigol-root.conf`.
* **Volver atrás:** `sudo predigolctl root-door open`, también desde la consola VNC.

## 9. Reinicios y caídas

* Al arrancar la máquina, Docker devuelve los contenedores y `predigol.service` deja el conjunto en las versiones del
  último despliegue (también la de la imagen de la base). `predigol-post-boot.service` espera a que esté sano y pasa el monitor, que
  se lo dice al dueño.
* Tras un corte de golpe, el registro de un contenedor queda con un trozo de ceros, y `docker logs` se para ahí sin decirlo: parece que no pasó nada
  más. `post-boot.sh` los cambia por espacios al arrancar (`bin/logs-mend`, OPS-045).
* PostgreSQL, tras un corte de golpe, empieza a contar de cero (`pg_stat_*`): una medida que venga de ahí empieza a esa hora.
* PostgreSQL corre bajo `tini`. Si el repositorio PITR no responde, el WAL espera en cola (máx. 4 GiB) y el monitor
  avisa: la base no se reinicia por eso.
* El worker no pierde trabajo programado: el catch-up anclado al ledger rehace lo vencido. Lo que no se recupera son
  los ticks en vivo de los minutos sin máquina, porque `/odds/live` no guarda historia.
* Reinicio planificado: fuera de partidos en vivo, `reboot` y después `predigolctl status`.

## 10. La PWA

* **Instalar.** Android (Chrome): menú → "Instalar app". iPhone (Safari): Compartir → "Añadir a pantalla de inicio".
* **Qué guarda:** solo los archivos de la app. Nunca la API (cuotas, picks, en vivo, resultados, cuenta) ni una
  página. Sin conexión muestra "Sin conexión", nunca una copia vieja.
* **Actualizaciones controladas:** una versión nueva espera a que la persona pulse "Actualizar". Un despliegue nunca
  rompe una pestaña abierta: si faltan los archivos viejos, la página se recarga una vez.
* Notificaciones push: no incluidas.

## 11. Ensayo realizado (7 oct 2026)

En un sandbox de 2 vCPU con el mismo `docker-compose.yml`, el mismo `Caddyfile` y los **datos reales saneados**
del portátil (8,4 GB, 117 tablas, 49,8 millones de filas, 81.739 ficheros RAW; sin cuentas ni datos personales). Lo
que cambiaba (`rehearsal/`): el dominio `predigol.localhost` con la autoridad local de Caddy, un simulador vacío de
API-Football (sin clave ni peticiones) y un S3 local en lugar de R2.

| Prueba | Resultado |
|---|---|
| `export.sh` sobre una copia del "portátil" | OK: 117 tablas, 49.763.561 filas, nada cambió durante el volcado |
| `import`: sha256, restauración como `fbi`, cada tabla comparada, RAW, sesiones, stanza + copia completa PITR | OK en 5 min |
| Despliegue sobre lo importado (migraciones 0069 → 0071 con datos reales) y desde cero (0001 → 0071) | OK |
| PITR: copia completa (8,8 GB → 1,1 GB cifrados) | 62 s |
| PITR: verificación del repositorio; restauración a un punto en un servidor desechable | OK |
| Desastre: carpeta de la base borrada → `pitr recover --name` | base abierta en 69 s, línea temporal 2; las 118 tablas como en el punto de restauración; el marcador escrito después no está |
| Linaje del RAW | 72.174 de 72.287 payloads con su fichero y su tamaño; 112 posteriores a la copia (esperado); 1 fichero vacío en el portátil (§ riesgos) |
| Caída de PostgreSQL (SIGKILL al postmaster) | vuelve solo en 7 s, datos intactos |
| Reinicio (el demonio Docker cae y vuelve; `up` y post-boot) | todo vuelve solo; el monitor avisó del WAL sin archivar mientras el S3 estaba parado, y se recuperó solo |
| `rollback` | 3 s; sano en 9 s |
| Copias cifradas fuera, rotación, prueba de restauración del volcado, RAW inmutable | OK |
| Playwright contra HTTPS con datos reales (anónimo, USER es/en, admin, seguridad y 2FA, preferencias, móvil, PWA) | 61 de 62. Falla Admin → Analítica: su primera carga pasa de los 20 s del test en 2 vCPU (informes de 4–9 s). Después queda 5 min en caché |
| Carga, 200 personas a la vez con sesión (3–10 s entre páginas) | 0 errores; p50 20 ms, p95 139 ms, p99 280 ms; 62 peticiones/s |

**Fallos que encontró el ensayo y quedaron corregidos:**

* La base entraba en un bucle de reinicios en cuanto el repositorio PITR fallaba. pgBackRest dejaba procesos
  huérfanos y PostgreSQL, como PID 1, los tomaba por propios. Ahora corre bajo `tini`.
* `import` comparaba con el manifiesto una sola tabla, no todas (en el ensayo anterior también). Además fallaba al
  cerrar sesiones de un esquema anterior.
* Cada despliegue reiniciaba PostgreSQL. Ahora su imagen solo cambia si cambia su definición.
* La API abría una conexión por petición, sin límite. Con 200 personas se agotaron las conexiones: 30 % de errores y
  p95 de 12 s. Ahora usa un pool acotado y guarda unos segundos lo que es igual para todos.
* La lista de cuotas superaba los 30 s con los datos reales; la frescura de plantillas tardaba 10 s; la búsqueda
  recorría todos los partidos. Ahora tardan milisegundos.
* Perfil → Seguridad mostraba las acciones del historial sin traducir.
* Otros menores: `export.sh` (pipefail), nombre del `archive_command`, CA del S3 en la restauración, límites de CPU
  por encima de los vCPU de la máquina, primera pasada del monitor.

**Lo que solo se puede probar en el servidor real (FASE 12 del día 1):**

* `bench.sh` en la máquina comprada;
* Cloudflare con certificado de origen, o Let's Encrypt;
* R2 real, Telegram y Healthchecks;
* el arranque con systemd;
* la prueba de carga desde fuera (aquí el generador compartía los 2 vCPU con el servidor);
* `pitr test` y la prueba del volcado con los datos completos, que necesitan el doble de disco que este sandbox.

Resultados completos: `docs/owner/BETA_DEPLOY_REPORT_2026-10-07.md`.

## 12. Ficheros

| Fichero | Qué es |
|---|---|
| `docker-compose.yml`, `Caddyfile`, `caddy/` | el conjunto, HTTPS y rutas |
| `postgres/` | imagen de PostgreSQL con pgBackRest (entrada, archivo de WAL, PITR) |
| `db/initdb`, `db/grants.sql` | roles y permisos de la base |
| `predigol.env.example`, `app.env.example` | todos los ajustes, sin secretos |
| `bin/install.sh` | prepara un Ubuntu 24.04 nuevo, una vez |
| `bin/predigolctl` | el mando |
| `bin/backup.sh`, `restore-test.sh`, `raw-sync.sh`, `pitr.sh`, `pitr-enable.sh` | copias, PITR, sus pruebas y su activación |
| `bin/secrets-export.sh` | los secretos del servidor en un fichero cifrado solo para el dueño (§7) |
| `bin/rotate-db-passwords.sh` | contraseñas nuevas para los cinco roles de la base (`docs/owner/SECRETS_AND_ROTATION.md`, «Contraseñas de la base») |
| `bin/db-roles.sh`, `bin/db_roles_lib.sh` | los usuarios de la base que llegaron después de nacer el servidor, y lo que comparten con la rotación |
| `bin/offsite-tiers.sh`, `r2-setup.sh`, `r2-lock-check.sh`, `r2-restore-drill.sh` | copias fuera: niveles, puesta en marcha, prueba de los candados y simulacro de restauración (en el portátil del dueño) |
| `bin/prune.sh` | poda de imágenes y caché de Docker; volúmenes solo con nombre y confirmación |
| `bin/healthcheck.sh`, `post-boot.sh`, `logs-mend` | monitor, comprobación tras arrancar y arreglo de los registros que un corte dejó ilegibles |
| `bin/alerts_lib.sh`, `alerts_checks.sh` | los avisos de S3: la máquina de estados (un mensaje por cambio, recordatorio de SEV1, «recuperado», registro de incidentes) y las comprobaciones que el monitor no tenía |
| `bin/front-door.sh` | Caddy lee el `Caddyfile` del checkout (SEG-022); lo llama el despliegue |
| `bin/diag-account.sh`, `predigol-diag-shell`, `diag-snapshot.sh`, `diag-sanitize`, `diag-pg-proxy.sh`, `diag-measure`, `db/readonly-role.sql` | la cuenta de diagnóstico (SEG-025): quien la abre y la cierra, el único programa que puede ejecutar, lo que root le deja leer, el filtro por el que pasa todo, su camino a la base, sus mediciones (SEG-033) y su usuario en la base |
| `bin/root-door.sh` | cierra la entrada directa como root y la abre otra vez (SEG-027); la vuelta atrás queda lista antes de cerrar nada |
| `bin/payment.sh` | `predigolctl payment`: los datos de cobro del dueño, en su sitio y comprobados con la API (SEG-052) |
| `bin/config-baseline.sh` | la línea base del aviso «cambió la configuración»: la toman el despliegue y la vuelta atrás; también `predigolctl config-baseline` |
| `bin/pgstat.sh` | `predigolctl pgstat`: las consultas más costosas (`pg_stat_statements`); el plan de las que pasan de 5 s lo escribe `auto_explain` en el registro de PostgreSQL |
| `bin/security-alerts.sh`, `security_alerts_sql.sh`, `security_alerts_ssh.sh`, `security_alerts_bots.sh` | avisos de seguridad que salen de la auditoría de la aplicación, del registro de Caddy, del diario de `sshd` y de lo que Telegram dice de nuestros bots; las consultas solo cuentan y listan ids, nunca correos ni direcciones, y de una entrada al servidor solo se nombra la red |
| `bin/weekly-summary.sh` | el resumen de los lunes: incidentes de 7 días por gravedad, el más largo, lo que sigue abierto y hasta qué día alcanza el disco. Calla cuando lo cuenta el bot del dueño, con lo que le deja `owner-side.sh` |
| `bin/owner-side.sh` | lo que el servidor le deja cada hora al bot del dueño, en `audit.owner_side`: la última copia que está fuera, el disco y las fallas de siete días (OPS-052) |
| `bin/incident.sh`, `incident-dump.sh` | el registro de incidentes: la pluma del dueño (`predigolctl incident`) y su copia a la base cada 10 minutos |
| `bin/alert-test.sh`, `alert-drill.sh`, `../../scripts/sentry_drill.py` | probar el camino de los avisos: un mensaje de prueba, los simulacros de cada aviso y el error inventado a Sentry |
| `bin/import.sh` | el corte, en el servidor |
| `bin/bench.sh` | medir la máquina el día 1 |
| `bin/loadtest.sh`, `loadtest.py` | la prueba de carga del ensayo |
| `bin/cloudflare-ips.sh`, `maint.sh` | Cloudflare delante; mantenimiento diario |
| `bin/serverfn-matrix.sh`, `serverfn-probe.sh` | probar desde fuera la regla de `/_serverFn/*` (R02): casos con resultado esperado y marcador inocuo |
| `systemd/` | arranque al encender y temporizadores; en `systemd/diag/`, los de la cuenta de diagnóstico, que solo pone `predigolctl diag on` |
| `rehearsal/` | solo para ensayos: simulador del proveedor y S3 local; nunca en el servidor |
| `../cutover/export.sh`, `../release.sh` | en el portátil: la copia final del corte; el despliegue sin GitHub |
