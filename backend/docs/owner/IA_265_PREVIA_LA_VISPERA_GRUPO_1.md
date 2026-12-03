# IA-265 · La previa se busca la víspera para el grupo 1 (decisión del dueño, 3-dic-2026)

Segunda parte de la entrega C del encargo del 3-dic. El dueño eligió (3-dic): «Víspera grupo 1», ≈ 0,5 US$ al día (≈ 15 US$ al mes más); el resto sigue igual.

## Por qué

El circuito leía la prensa de un partido solo el día del partido, desde las 00:05 de Bogotá. Las previas de los partidos grandes (del club, de Opta, de los medios serios) salen la víspera: el 2-dic, Tottenham–Fulham tenía una docena y PrediGol no había buscado nada porque su día no había abierto.

## Qué hace

Un trabajo del worker, `eve_research`, **apagado de nacimiento** (`FBI_AI_EVE_RESEARCH=on` lo enciende; gasta dinero, por eso no tiene modo sombra):

- cada 30 minutos, entre las 12:00 y las 23:30 de Bogotá, toma los partidos de **mañana** de una competición del grupo 1 del dueño (Champions y las seis grandes ligas europeas) que ya tienen mercado;
- busca cada uno **una vez** (si ya se buscó hoy, no repite): la búsqueda de noticias del equipo y la de rueda de prensa, dos como mucho, exactamente como el día del partido (`collect_web` con prioridad);
- como mucho 8 por pasada, el saque más cercano primero;
- dentro del sobre propio de Exa y de su cuota diaria: si se agota, se para y el partido espera a su día.

Lo encontrado se guarda igual que una búsqueda del día del partido (cuarentena, estados, fuentes, traducciones): las noticias del lector, la crónica y el diagnóstico del dueño lo leen igual. Nada decide un pick ni cambia una probabilidad.

## Coste y presupuesto

≈ 10–15 partidos del grupo 1 al día × ≈ 0,035 US$ ≈ 0,5 US$ al día. Para no quitárselo a la cobertura del día del partido, el sobre de Exa (`FBI_AI_EXA_MONTHLY_BUDGET_USD`) pasa de 35 a **50 US$** al mes, con el encendido.

## Pruebas

Unidad: nace apagado, la ventana de Bogotá en sus bordes, solo grupo 1 con mercado y no buscado hoy, el más cercano primero, como mucho 8; registrado en vigilante, mapa de etapas, planificador y `flowStages.ts`. Base real: el partido de la Premier de mañana con mercado se busca una vez; sin mercado, Brasil y fuera de la ventana no; un sobre agotado para la pasada.

## Encendido y medición

Tras desplegar: `FBI_AI_EVE_RESEARCH=on` y `FBI_AI_EXA_MONTHLY_BUDGET_USD=50` con el kit (ensayo, copia previa, recrear, comprobar). Medir a las 24 h: partidos del grupo 1 buscados la víspera, noticias admisibles encontradas, coste del día y que la cobertura del día del partido no baje.

## Vuelta atrás

`FBI_AI_EVE_RESEARCH=off` lo detiene sin desplegar; revertir el PR quita el código.
