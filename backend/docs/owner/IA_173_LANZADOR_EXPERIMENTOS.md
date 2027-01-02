# IA-173 · Lanzador de experimentos fuera del trabajador (RP-1.6, hallazgo H30)

> **Desde IA-684 (enero de 2027) la investigación semanal está retirada.** Llevaba desde el 4 de octubre de 2026 negándose a guardar nada (ninguna
> temporada está probada como para aprender de ella) y el trabajo de cada lunes solo dejaba escrito que no tocaba. Lo que ocupa su lugar es el informe
> de los lunes (IA-674) y las pruebas hacia adelante registradas en `fbi/research/protocol.py`. Se quitaron `scripts/research_v2.py` y sus módulos, el
> trabajo semanal del trabajador, `FBI_RESEARCH_RUNNER`, `predigolctl research`, `bin/research-run.sh` y las dos unidades `predigol-research`. El
> lanzador y su temporizador diario (`predigol-experiments`, EXP-E1 a E8) siguen igual. Lo que sigue en este documento sobre la investigación semanal es
> historia. En un servidor donde llegó a instalarse la unidad: `systemctl disable --now predigol-research.timer` y borrar
> `/etc/systemd/system/predigol-research.*` (si quedara, el lanzador contesta que no conoce ese trabajo y no toca nada).

El trabajador vive a 2,77 de 3 GB y `period_backfill` aborta por falta de margen. La investigación semanal corría como hijo del trabajador, así que su
memoria y su carga caían sobre el mismo contenedor y la misma máquina que los partidos. Esta pieza da un lanzador para el **contenedor de operaciones**.

## Qué hace

`python -m scripts.experiment_run research_v2` (en el contenedor de operaciones; en el servidor, `predigolctl research` o el temporizador):

- **Uno a la vez**: candado consultivo de la base (`pg_try_advisory_lock`) en una conexión que vive toda la corrida; si otro lanzador lo tiene, se niega al instante. El candado muere con la conexión: un lanzador caído no lo deja tomado.
- **Tope de memoria** (2.048 MB por defecto): cada 2 s se lee la memoria residente de todo el grupo de procesos; por encima del tope se mata el grupo (`memory_cap`).
- **Tope de tiempo** (2 h por defecto): pasado el tiempo se mata el grupo (`timeout`).
- **Libro de ejecuciones**: una fila `experiment_run` en `raw.ingestion_runs` por lanzamiento (abierta antes, cerrada después, con tope, pico de memoria y motivo); una negativa (candado, horas de partido, no toca aún) también deja su fila con el motivo.
- **Poca carga**: se niega mientras haya un partido en curso o a punto de empezar (de 3 h tras el saque a 45 min antes), salvo `--allow-match-hours` (orden del dueño).
- **Solo lo listado**: `JOBS` (hoy `research_v2`); nada llega desde fuera como comando. Antes de gastar nada pregunta al bucle de investigación si toca (código de modelo nuevo, conjunto de datos nuevo o cuatro semanas) y no corre si la investigación está congelada.
- Escribe solo su fila del libro; lo que guarda el experimento (`analytics.experiments`, informes) lo guarda él mismo, como siempre.

Códigos de salida: 0 hecho o no toca, 1 falló (error, tope de memoria o de tiempo), 3 negado (otro experimento o horas de partido), 2 uso.

## Kit del servidor

`deploy/vps/bin/research-run.sh`, `predigol-research.service` y `.timer` (lunes 04:20 Bogotá = 09:20 UTC, la hora que ya usaba el trabajo semanal), `predigolctl research`, el temporizador en `install.sh` y el candado/servicio en la quietud de despliegue (`quiet.sh`: un despliegue espera a que acabe una corrida).

## Activación (clase D1, vuelta atrás R1)

El código no cambia nada en producción por sí solo: el temporizador solo se activa cuando se instala en el servidor (`install.sh`), y mientras el trabajador siga
ejecutando su trabajo semanal los dos no deben convivir. Orden: (1) fusionar y desplegar; (2) el trabajo semanal del trabajador pasa a delegar
(`FBI_RESEARCH_RUNNER=ops`, ver la pieza siguiente de RP-1.6); (3) activar el temporizador en el servidor; (4) medir memoria del trabajador antes, durante y después de una corrida real (indicador 20).
Vuelta atrás: desactivar el temporizador y quitar `FBI_RESEARCH_RUNNER`.

## Pruebas

`tests/unit/test_launcher.py`: ceilings (memoria y tiempo matan al grupo entero y lo dicen), salida y fallo del hijo, lectura de `/proc`, trabajo desconocido negado sin tocar la base. `tests/integration/test_launcher_db.py`: un solo lanzador a la vez y el candado muere con su conexión; candado ocupado, horas de partido, «no toca» y «dry run» dejan (o no) su fila con el motivo; un lanzamiento real queda abierto y cerrado.

## IA-233 · Un solo dueño de la investigación semanal y el temporizador de los experimentos (RP-1.6 y RP-8.3)

Faltaban dos cosas para que nada de esto dependa de lanzarlo a mano (29-nov-2026: `predigol-research.timer` sin instalar, `FBI_RESEARCH_RUNNER` solo
existía en este documento y los experimentos del plan no tenían quién los corriera: un veredicto, EXP-E7, lanzado a mano).

### Qué cambia

- **`FBI_RESEARCH_RUNNER`** decide quién corre la investigación semanal, y lo leen los dos lados (el trabajador y el contenedor de operaciones
  comparten `app.env`):
  - sin definir (o cualquier valor que no sea `ops`): **el trabajador, como hasta hoy**; el lanzador **se niega** a correr `research_v2` y deja su fila
    en el libro diciendo por qué. Así, si el temporizador se instala antes que el interruptor, no hay dos corridas a la vez.
  - `ops`: la corre el lanzador (`predigol-research.timer`); el trabajo semanal del trabajador no abre ningún proceso y deja su fila
    `research_v2_weekly` con `delegado_a_operaciones`.
- **La etapa «Patrón» del ciclo** (`stall_check`, «sin corrida en 8 días») cuenta como corrida la fila del lanzador (`experiment_run` de
  `research_v2`, hecha o «no toca aún»). La fila del trabajador que solo dice que delegó no cuenta: si el temporizador no corre, la alarma salta.
- **Los experimentos del plan** (`experiments_due`: EXP-E1 a E8) tienen su propio contenedor (`experiments` en `docker-compose.yml`: 1 CPU y
  1.792 MB de tope duro; el lanzador corta antes, a 1.536 MB y a 1 h, y lo deja escrito), su guion (`bin/experiments-run.sh`), su unidad y su
  temporizador (`predigol-experiments.timer`, todos los días a las 09:40 UTC) y `predigolctl experiments [--dry-run|--force]`. Corre con partidos en
  juego (`--allow-match-hours`): es la orden del dueño del 27-nov-2026, dada para un proceso aislado del trabajador y con topes. Uno a la vez (el
  candado de la base, compartido con la investigación semanal). No arranca durante un despliegue, y un despliegue espera si hay uno corriendo.
  Con ningún experimento en condición, pregunta, no escribe nada y termina en segundos.

Nada de esto cambia un modelo, un pronóstico, un pick ni un umbral.

### Activación en el servidor (Infraestructura o el dueño; nada se activa solo al desplegar)

1. Desplegar. Sin más pasos todo sigue como hoy.
2. Instalar las dos unidades nuevas o pendientes (no hace falta repetir toda la instalación):

   ```
   KIT=/opt/predigol/backend/deploy/vps
   for u in predigol-research predigol-experiments; do
     for k in service timer; do sed "s|/opt/predigol/backend/deploy/vps|$KIT|g" "$KIT/systemd/$u.$k" > "/etc/systemd/system/$u.$k"; done
   done
   systemctl daemon-reload
   predigolctl experiments --dry-run          # dice qué haría, sin correr nada
   systemctl enable --now predigol-experiments.timer
   ```

3. Delegar la investigación semanal, las dos cosas juntas y en este orden: `FBI_RESEARCH_RUNNER=ops` con el kit auditado de interruptores
   (reinicia el trabajador) y después `systemctl enable --now predigol-research.timer`.
4. Comprobar: `systemctl list-timers 'predigol-*'`; en el libro, `SELECT started_at, status, params->>'job', params->>'skipped', notes FROM
   raw.ingestion_runs WHERE job_name = 'experiment_run' ORDER BY id DESC LIMIT 5`; el lunes siguiente, la fila `research_v2_weekly` del
   trabajador con `delegado_a_operaciones` y la memoria del trabajador antes, durante y después de las 09:20 UTC (indicador 20).

Vuelta atrás: `systemctl disable --now predigol-experiments.timer predigol-research.timer` y quitar `FBI_RESEARCH_RUNNER` con el kit. Con el
interruptor quitado y el temporizador aún activo no pasa nada: el lanzador se niega y lo deja escrito.

### Pruebas

`tests/unit/test_launcher.py` (quién corre; el trabajo semanal delega sin abrir proceso ni base), `tests/integration/test_launcher_db.py` (el
lanzador se niega sin el interruptor y deja su fila; con `ops` corre; `experiments_due` no depende de él), `tests/integration/test_freshness_db.py`
(la etapa lee la corrida delegada; delegar no es correr; una negativa no es una corrida) y `tests/unit/test_vps_units.py` (cada temporizador tiene
su servicio, su guion existe y es ejecutable, y `install.sh` lo activa).

## SEG-010 · Los experimentos y la investigación semanal con el rol del trabajador (H-NEW-02, 6-dic-2026)

El contenedor `experiments` se conecta como `predigol_worker` (antes, como el dueño `fbi`), y `bin/research-run.sh` corre en ese contenedor y
no en `ops` (con `--memory-mb 1536`, por debajo de su tope de 1.792 MB; `predigolctl research --memory-mb N` lo cambia). Lo que hacen es lo que
el trabajador ya puede hacer: leer los esquemas de datos, escribir sus veredictos (`analytics.experiment_verdicts`), las tablas de la
investigación (`analytics.experiments`, `research_hypotheses`, `research_memory`, `backtest_*`, `models.model_versions`), su fila del libro
(`raw.ingestion_runs`) y tablas temporales. Ya no pueden hacer DDL, desactivar disparadores ni leer `auth` o `customer`. `ops` queda para
migraciones y mantenimiento. Prueba: `tests/integration/test_db_roles.py` (lo hace como el trabajador, y lo que solo podía el dueño falla) y
`tests/unit/test_experiments_kit_ia233.py`.

Despliegue: cambia `docker-compose.yml`, así que va por el despliegue manual (regla SEG-006). Compose no reinicia nada permanente: `experiments`
y `ops` son de perfil `ops` y solo existen mientras corre un lanzamiento. Vuelta atrás: revertir el commit (vuelve al DSN del dueño).
