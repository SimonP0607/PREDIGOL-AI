# Librerías fijadas de la imagen del backend (F14.2) — PrediGol

*Escrito el 24 de octubre de 2026. Es solo la forma de construir la imagen del backend: no cambia ningún modelo, pronóstico, precio ni pick,
no necesita migración, no toca la base de datos, no hace peticiones al proveedor y no usa IA. **Entró en producción con el lanzamiento de la tarde del 24 de
octubre (20:02–20:17 UTC); lo que se comprobó está en la sección 4.***

## 1. Qué se encontró

La imagen del backend se construía con `pip install -e ".[analytics]"`. Ese comando solo pide **cotas inferiores** (`fastapi>=0.115`,
`numpy>=2.1`, …): cada vez que Docker tiene que rehacer esa capa (958 MB), instala lo más nuevo que haya ese día. Y la rehace siempre que
cambia `pyproject.toml`: entre el 22 y el 23 de octubre lo tocaron cinco commits (F2, F3.2, F5, F7 y F10.1, cada vez que creció la lista de
paquetes que revisa `mypy`), y cada despliegue que los incluyó rehízo la capa con lo más nuevo de ese día.

El resultado, medido el 24 de octubre sobre la imagen que corre (`predigol-backend:7a7d010653a5`, Python 3.12.15): **seis librerías de
producción eran más nuevas que las del entorno donde pasan las puertas** (`fastapi` 0.162.0 contra 0.159.1, `pandas` 3.1.0 contra 3.0.6,
`sentry-sdk` 2.73.0 contra 2.72.0, `certifi`, `pycparser` y `tzlocal`). Las otras 54 coincidían. Nadie lo eligió, nada lo anotó, y la huella del
código de los modelos (`mc9a7bec97ca`) solo mira nuestro código, no las librerías: una versión nueva de una librería numérica no la mueve.

## 2. Qué cambia

* **`backend/constraints.txt`** (nuevo): **60 bibliotecas** (59 entre OPS-033 y BE-146, secciones 8 y 9) con su versión exacta (`nombre==versión`, una por línea, en el orden de `pip freeze`), tomadas de
  `pip freeze` dentro de la imagen que corre, sin el propio proyecto. Un archivo de restricciones no instala nada por sí mismo: solo dice qué
  versión usar de lo que ya se pide.
* **`backend/Dockerfile`**: copia `constraints.txt` junto a `pyproject.toml` antes de la capa de `pip` (el `README.md` ya no se copia ahí: no hace falta para instalar, y
  editarlo reconstruía sin motivo esa capa de 958 MB), y la instala con
  `pip install -c constraints.txt -e ".[analytics]"`. Si cambia cualquiera de los dos archivos, la capa se rehace; si no, se reutiliza.
* **`backend/README.md`**: la instalación local pasa a `pip install -c constraints.txt -e ".[dev,analytics]"`.
* **`backend/tests/unit/test_dependency_pins.py`** (nuevo, 6 pruebas, sin red): el archivo es una lista ordenada de versiones exactas sin
  repetidos; nombra todas las librerías que `pyproject.toml` pide a la imagen (las de siempre y las del extra `analytics`) y ninguna otra;
  **el entorno donde corre la prueba tiene esas mismas versiones** (así la puerta se pasa siempre sobre lo que corre en producción, y una
  librería actualizada sin tocar el archivo, o el archivo cambiado sin instalarlo, falla con la línea a corregir); el Dockerfile copia el
  archivo antes de `pip` y lo usa con `-c`; `.dockerignore` lo deja entrar; y esta guía dice cuántas bibliotecas hay y qué imágenes base siguen
  sin fijar.

## 3. Cómo se comprobó

1. **La resolución a seco** (`pip install --dry-run --ignore-installed --report …` con el mismo comando de la imagen y el archivo nuevo, sin
   instalar nada): instala **60 de 60** bibliotecas con exactamente las versiones de producción, más el propio proyecto; ninguna de más, ninguna
   de menos, ninguna con otra versión.
2. **La puerta completa sobre esas versiones** (el entorno de pruebas se alineó con producción el 24-oct a las 05:08 UTC y la puerta corrió de
   05:12 a 05:23 UTC): `ruff` limpio, `mypy` estricto sin errores (447 archivos), `mypy` de todo el árbol sin errores (1.035 archivos) y
   `pytest` con **4.746 pasando, 4 omitidas (las de siempre) y 0 fallando**, en 9 min 30 s. Con las versiones de antes eran 4.738 + 4: la diferencia son
   las 8 pruebas de la lista de cierre por fase. El único aviso de `pytest` (Starlette recomienda `httpx2` para su cliente de pruebas) ya
   salía antes y no afecta a producción.
3. **La prueba nueva** (sección 2), que se repite en cada pasada de la puerta.

Lo que **no** se pudo hacer en el entorno de pruebas fue construir la imagen de verdad: eso ocurrió en el servidor, en el lanzamiento de la tarde del 24 de octubre (sección 4).

## 4. Qué pasó en el primer despliegue con las librerías fijadas (24-oct, 20:02–20:17 UTC)

* La primera construcción con este Dockerfile **rehízo la capa de `pip` una vez** (el archivo nuevo cambió su huella de caché): la capa tardó **83 s** e
  instaló exactamente las 60 versiones fijadas (el registro de la construcción lo dice: «Successfully installed … fastapi-0.162.0 … pandas-3.1.0 …
  sentry-sdk-2.73.0 …»); la exportación de la imagen del backend, otros 91 s. Eran las mismas versiones que corrían antes: ninguna librería cambió.
* Después de desplegar se comprobó, solo en lectura (`step_verify.sh`, 20:17 UTC), que la imagen es la del archivo:
  `diff <(docker exec predigol-worker pip freeze --exclude-editable) <(grep -v '^#' backend/constraints.txt | grep .)` **no devolvió nada** ni en
  `predigol-worker` ni en `predigol-api` (60 librerías cada uno, Python 3.12.15). La huella del código de los modelos siguió en `mc9a7bec97ca` y
  ningún pronóstico se escribió con otro código.
* Los despliegues siguientes reutilizan la capa mientras no cambien `pyproject.toml` ni `constraints.txt`.

## 5. Cómo se sube la versión de una librería

1. Cambiar su línea en `constraints.txt` (y `pyproject.toml` solo si cambia la cota inferior).
2. Instalar el archivo en el entorno de pruebas: `pip install -c constraints.txt -e ".[dev,analytics]"`.
3. Pasar la puerta completa (`ruff`, `mypy`, `mypy .`, `pytest`). La prueba `test_dependency_pins.py` falla si algo del paso 1 o 2 no coincide.
4. Si la librería puede mover un número (`numpy`, `scipy`, `statsmodels`, `pandas`, `polars`, `duckdb`, `pyarrow`), **medir los modelos antes y
   después** con el mismo conjunto de partidos: el registro de promociones (F12) no la ve, porque la huella no se mueve con una librería.
5. Salir como cualquier otro cambio, con el aviso al dueño y la nota en el lanzamiento.

## 6. Lo que sigue sin fijar (y por qué)

* **Las imágenes base** `python:3.12-slim` (backend), `oven/bun:1.3.13-alpine` y `node:22-alpine` (web): `bun` ya está en una versión exacta; las otras dos
  se refrescan dentro de su rama (Python 3.12.x sobre Debian; Node 22.x sobre Alpine) cada vez que Docker las vuelve a bajar. Traen los
  parches de seguridad del sistema y cambian poco, pero no son reproducibles al byte, y ya ha pasado: la caché de construcción del servidor
  guarda dos descargas de cada una, del 9 y del 22 de octubre, con huellas distintas. Es la decisión 24, más abajo.
* **`hatchling`**, que empaqueta el proyecto durante la construcción: `pip` no le aplica el archivo de restricciones. No entra en la imagen
  que corre.
* **Las herramientas de desarrollo** del entorno de pruebas (`pytest`, `ruff`, `mypy`, …) y los extras `ml` y `dev`: no están en la imagen y
  no afectan a producción.
* **La web** ya estaba fijada: `bun.lock` y `bun install --frozen-lockfile`.

**Caddy es otro caso, y desde SEG-015 está fijado** por versión y huella en `deploy/vps/docker-compose.yml`. No se construye aquí: Docker usa la imagen
que ya tiene y un despliegue no la vuelve a bajar. Con la etiqueta `2-alpine` seguía en la 2.11.7 de octubre cuando ya existían la 2.11.8 y la
2.11.9 (noviembre de 2026), y nada lo decía. Ahora Dependabot propone cada versión nueva.

## 7. Decisión 24 (tuya): ¿fijar también las imágenes base?

* **a) Dejarlas como están (lo que recomiendo).** Reciben los parches de seguridad sin que nadie haga nada y los saltos de versión
  (Python 3.13, Node 24) no se producen solos.
* **b) Fijarlas por huella (`python:3.12-slim@sha256:…`).** Construcciones idénticas al byte, pero los parches de seguridad dejan de llegar
  hasta que alguien actualice la huella; habría que ponerlo en el calendario (una vez al mes).

Mientras no digas nada, se queda (a).

## 7. Fuera de la imagen lo que nadie importa (PM-13-04, OPS-012, 20-nov-2026)

* **Comprobado antes** (solo lectura): ningún archivo de `src/fbi`, `apps`, `scripts`, `migrations`, `backend/deploy/**` ni de los
  flujos de CI importa ni ejecuta `statsmodels`, `duckdb`, `pyarrow`, `pandas` (la traía `statsmodels`) ni `lightgbm` en `main` del
  20-nov-2026 (después, PM-12-02 empezó a usar `pyarrow` en el servidor y `duckdb` en el portátil); `polars` solo lo
  usa el importador del catálogo heredado (`manage_competitions import-legacy`). En el servidor, ningún guion de `/opt/predigol` fuera
  del propio repositorio, ninguna unidad ni temporizador de systemd, ningún `cron` ni kit de `/root/kits` los nombra, y ningún proceso
  de `predigol-api`, `predigol-worker` ni `predigol-messenger` tenía cargada ninguna de esas bibliotecas (`/proc/*/maps`).
* **Qué cambia**: el extra `analytics` (el que instala la imagen) queda en `numpy`, `scipy` y `pyarrow` (este último porque la exportación
  del LAB, `scripts.lab_export` de PM-12-02/OPS-013, escribe sus Parquet dentro del contenedor del worker); `statsmodels`, `duckdb` y `polars`
  pasan al extra nuevo **`lab`**; `lightgbm` sale del extra `ml` (nadie lo importó nunca). El importador heredado importa `polars` al
  ejecutarse, así que `manage_competitions apply`/`probe` siguen funcionando sin él. `dev` incluye `lab`: la puerta sigue probando el
  importador y el comando de instalación local de la sección 2 no cambia.
* **`constraints.txt` no cambia**: sigue fijando también las bibliotecas de `lab` (con lo que traen), para que quien las necesite tenga las
  versiones que corrían en producción. La prueba `test_dependency_pins.py` acepta en el archivo lo que instalan la imagen y el extra `lab`, y
  ninguna otra cosa; `test_the_image_does_not_install_the_libraries_nothing_in_it_imports` y `tests/unit/test_unused_libraries_pm1304.py`
  impiden que vuelvan a la imagen o que un módulo de la imagen las importe.
* **Antes**: imagen `predigol-backend:3338f788cc61` de 1.496 MB; en `site-packages` (920 MB) ocupaban `pyarrow` 167 MB, `pandas` 81,
  `statsmodels` 64, `polars` 10, `duckdb` 3 y `patsy` 2; la imagen instalaba las 60 bibliotecas del archivo. **Después**: 47 (resolución a
  seco del comando de la imagen); salen `statsmodels`, `pandas`, `patsy`, `polars`, `duckdb` y lo que solo traían ellas (`formulaic`,
  `narwhals`, `packaging`, `python-dateutil`, `six`…), unos 160 MB de `site-packages`; `pyarrow` (167 MB) se queda.
  El tamaño y el tiempo de construcción se miden en el primer despliegue y se anotan en el estado del plan PM.
* **Vuelta atrás**: `revert` del PR; la capa de `pip` se rehace con las bibliotecas de antes, que siguen fijadas.

## 8. La imagen, sin pruebas ni documentos (OPS-033, 24-dic-2026)

Cierra de la auditoría del 18-nov-2026 los hallazgos H-LIM-05, H-LIM-06 y H-LIM-10, y la parte de H-LIM-07 que es de la imagen.

* **Salen `tests/` (30 MB) y `docs/` (16 MB)**, medidos dentro de `predigol-worker` el 24-dic. Nada de lo que corre los lee. Se queda
  `docs/api-football`, porque `python -m scripts.load_bet_catalogue` carga desde ahí los catálogos del proveedor. Los guiones que escriben
  documentos o miran las pruebas (`shadow_registry`, `consumers_map`, `api_shapes`…) se corren sobre el repositorio, no en el servidor.
* **`tenacity` sale** de `pyproject.toml` y de `constraints.txt`: nadie la importa. **`starlette` y `pydantic-core` se piden por su nombre**:
  el código los importa directamente y hasta ahora solo llegaban con `fastapi` y `pydantic`. Las versiones no cambian.
* **`scripts/` sigue en la imagen**: el worker importa dos de sus módulos (`capture_odds` y `ia_outcome_cal_fit`) y las herramientas del dueño
  se corren en el servidor. `tests/unit/test_image_context_ops033.py` no deja que entre un tercero.
* **`deploy/primary`, `deploy/api`, `deploy/RUNBOOK.md` y `deploy/env_example.txt` salen del repositorio**: eran el diseño de dos servidores que
  `deploy/vps` sustituyó el 7-oct-2026. Siguen en la historia de Git.
* **Falta H-LIM-01**: `research_v2` usa `scikit-learn` y la imagen no la lleva. Hoy no llega a necesitarla: se niega antes, porque ningún conjunto
  de datos está en `MODEL_READY`. Lo decide Intelligence.

## 9. Pillow, para la imagen de un partido compartido (BE-146, 24-dic-2026)

Entra **`pillow` 13.0.0** (licencia MIT-CMU, 7 MB, con su propia FreeType): dibuja la imagen que un chat enseña bajo el enlace de un partido
(`fbi.share.card`, PM-14-09). Es la única biblioteca nueva.

* **Solo dibuja y escribe.** Nunca abre una imagen que venga de fuera: la única que lee es el escudo de PrediGol que va en el repositorio. Las
  del proveedor siguen pasando por `fbi.images.picture`, que no usa ninguna biblioteca.
* **La carga la primera imagen que se pide**, no cada proceso que arranca: con `FBI_SHARE_CARD` apagado, la API no la abre.
* **Medido el 24-dic en el entorno de pruebas:** 14 ms de mediana y 1,4 s de procesador por cada 100 imágenes; unos 85 KB cada una.
* La capa de `pip` de la imagen se rehace una vez, al desplegarla.
