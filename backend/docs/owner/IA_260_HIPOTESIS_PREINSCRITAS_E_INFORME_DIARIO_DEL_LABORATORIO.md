# IA-260 · Hipótesis preinscritas e informe diario del laboratorio de parlays (en sombra)

Séptimo paso del encargo del 2-dic-2026 (detección de patrones con la escalera científica y control de comparaciones múltiples). Se apoya en IA-257/258 (laboratorio y consola de lectura).

> **Desde el 2-ene-2027 (IA-727)** las preguntas se contestan una vez por semana, con combinaciones que no comparten ningún partido: contadas por grupos, como aquí, casi ninguna podía llegar a la muestra. Ver `IA_727_EL_LABORATORIO_CONTESTA.md`.

## Por qué

El laboratorio registra cientos de combinaciones al día, pero salen de los mismos pocos partidos: en la primera medición, **1.243 combinaciones venían de 830 selecciones y 112 partidos**. Mirar los resultados y describir el grupo que mejor salió no es investigación: con suficientes grupos, alguno siempre parece bueno. Y contar cada combinación como una observación independiente multiplicaría falsamente la muestra.

## Qué hace

- **Hipótesis preinscritas** (`ai.parlay_lab_hypotheses`, migración 0191, solo añadir, clave única): qué grupo se compara con qué referencia, con qué métrica (`hit_rate`, `optimism` = probabilidad conjunta estimada menos lo ocurrido, `roi` hipotético por unidad nominal) y en qué dirección se espera. Se registran una vez (diez iniciales, escritas antes de liquidar ninguna combinación, ligadas a las propuestas pendientes que apuntan a la misma debilidad); no se editan: para cambiar una se registra otra con otra clave. **Solo cuentan las combinaciones conocidas después del registro de cada hipótesis.**
- **La unidad de muestra es el grupo independiente**, no la combinación: las combinaciones que comparten una selección son componentes conexos de un mismo grupo (`clusters`). El intervalo y el p-valor salen de un bootstrap que remuestrea grupos enteros (con semilla: los mismos datos dan la misma respuesta). El p-valor de todas las hipótesis evaluadas juntas se ajusta (Benjamini-Hochberg).
- **La escalera**: `registrada` (nada liquidado después del registro) → `observacion` (menos de 30 grupos independientes en un lado) → `exploratoria` (menos de 200 grupos o de 28 días) → `sustentada` o `no_sustentada` (con ≥ 200 grupos por lado y ≥ 28 días: ajustado < 0,05, intervalo sin cero y dirección esperada). «Sustentada» describe esa muestra; **no cambia ningún modelo, decisión ni producto**: lo decide el dueño.
- **Informe diario** (`ai.parlay_lab_reports`, uno por día de producto, solo añadir): en la primera pasada tras terminar el día (hora de Bogotá) se guarda el estado del laboratorio de ese momento: totales, evaluación por grupos (`parlay-lab-eval-v1`), muestra efectiva (selecciones, partidos y grupos distintos, días con liquidadas) y las hipótesis con su escalón. Es historia: no se reescribe.
- **Consola** (solo lectura, solo `SUPER_ADMIN`): `GET /admin/intelligence/parlay-lab/patterns`, `/experiments` y `/learning` dejan de contestar «aún no» y leen el registro y el último informe. No calculan nada al pedirlas. Antes del primer informe lo dicen (`reason: aun_no_hay_informe_diario`). Contrato `parlay-lab-read-v1`, ampliado sin romper lo anterior; ejemplos sintéticos en `docs/owner/ejemplos_laboratorio_parlays/` (`patterns`, `experiments`, `learning`).

## Lo que NO hace

Sin modelo ni gasto. No toca picks, parlays del producto, decisiones, probabilidades, precios ni D8. Ninguna hipótesis se promueve sola. Sin interruptor nuevo: lo escribe el trabajo `parlay_lab` bajo `FBI_PARLAY_LAB=shadow` (ya encendido); un fallo del informe se registra y se reintenta en la siguiente pasada sin parar las olas ni las liquidaciones.

## Cómo se prueba / se mide

- Unidad (13 + 4): grupos por selecciones compartidas, valores por métrica, filtros, ajuste de BH con valores conocidos, solo cuenta lo posterior al registro, 400 combinaciones sobre una selección son un grupo y no 400, una diferencia real con 300 grupos y 30 días se sustenta y una ausente no, pocos días quedan exploratorios, determinismo, hipótesis bien formadas, migración leída con un grabador.
- Con base real: registro idempotente y sin edición; informe único por día con muestra efectiva; sin combinaciones no hay informe; las vistas dicen qué hay antes y después; leer no escribe y un lector no las ve.
- Medición tras desplegar: que las diez hipótesis aparezcan registradas, que el primer informe se guarde al terminar el 3-dic (hora de Bogotá), cuánto tarda el informe (bootstrap en el worker) y la memoria del trabajo.

## Vuelta atrás

Revertir el PR quita el código; la migración solo crea dos tablas (su `downgrade` las quita). El trabajo no depende de ellas para generar ni liquidar.
