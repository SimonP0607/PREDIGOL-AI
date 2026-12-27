# Informe de cierre del Plan Maestro PM 2026–2027 (PM-15-04)

El plan se aprobó el 19-nov-2026 con 108 tareas y se cierra el 27-dic-2026. Este informe dice qué se hizo, qué cambió con cifras medidas el día antes de empezar y al acabar, y qué queda, con su dueño. Las horas son UTC.

## 1. Resultado

| Estado | Tareas |
|---|---:|
| Cerrada, con su criterio cumplido y comprobado en producción | 78 |
| Aplazada, con el motivo escrito | 28 |
| Descartada | 2 |
| **Total** | **108** |

Ninguna tarea queda sin estado. «Cerrada» quiere decir que el código está en producción, sus pruebas pasan y la condición que pedía el plan se midió allí, no solo que el cambio se fusionó. De las aplazadas, a trece las pararon las salvaguardas de Anthropic, a cuatro les faltan sus siete días encendidas, que acaban entre el 31-dic y el 3-ene, y las demás esperan al dueño o a Intelligence (sección 3).

**Lo que ve un lector que antes no estaba**

- **Más fútbol:** de 138 a 200 competiciones seguidas, con las colombianas, las copas y supercopas de América y Europa, Asia, África y la pirámide inglesa. Un directorio las reúne por región, con buscador, y dice cuáles juegan hoy.
- **Una página que no promete lo que no tiene:** cada competición tiene medido su nivel de cobertura, de A a D, y el partido enseña solo las pestañas que puede llenar.
- **Páginas nuevas:** la de competición, con sus tablas, sus líderes y su tabla esperada; el árbitro designado; la dificultad del calendario; «¿Qué pasa si…?»; las tablas que deciden el año en la Primera A y la Primera B; las estadísticas por mitad; y el embudo de remate.
- **Más control para él:** «Mis casas», la descarga de los picks publicados con su calibración, «Cómo le va a PrediGol», y «Solo fútbol», que esconde las cuotas y los picks, con una pausa que nadie puede acortar.
- **Sus partidos fuera de la página:** en su calendario, con un enlace secreto que puede revocar; y la imagen de un partido al compartirlo por un chat.
- **Los córners del primer tiempo,** en Mercados.

Dos cosas del plan ya no se ven. El 26-dic, en su revisión de las páginas y con el sí del dueño, UX quitó la balanza del partido, porque repetía cifras de «Estadísticas del partido» (#1132), y dejó el nivel de cobertura solo en la consola (#1132 y #1145).

**Lo que falló por culpa del plan y vieron los lectores**

| Qué vieron | Cuándo | Por qué | Arreglo |
|---|---|---|---|
| El Mundial 2026, la Copa América, la Eurocopa y otros 19 torneos terminados, con «Cobertura D · limitada» y todos sus datos completos | del 20-nov al 24-dic | un «no hay cuotas» de una temporada terminada se tomaba por una medida | BE-138 (#1061) |
| El Match Center sin «1.er tiempo · 2.º tiempo» en 47 competiciones, entre ellas las cinco ligas grandes, la Champions y la Libertadores | del 6 al 24-dic | la regla de «esta competición no tiene mitades» se medía con toda su historia, y en 2024 casi ninguna las tenía | BE-143 (#1084), y BE-148 y BE-149 (#1093 y #1108) para las copas. Desde el 26-dic no queda ningún partido por pedir: 47.740 de 51.351 tienen sus dos mitades |
| «Cómo le va a PrediGol» tardaba de 4 a 20 segundos en abrirse para quien entraba primero, y dos visitas acabaron en error | del 18 al 25-dic | sus cifras comunes se calculaban en la visita; al abrir la página a los lectores, PM no midió la primera | BE-150 (#1110): las prepara antes el servidor |
| Una caja vacía al principio de «Tablas» en nueve competiciones: Escocia, las dos primeras de Dinamarca, Suiza, Austria, la República Checa, Serbia, Argentina y la MLS | del 19 al 26-dic | la página dibujaba el sitio de las tablas propias aunque la única fuera la clasificación final, que ya sale al lado | FE-014 (#1138) |
| Alrededor de un minuto sin página en cada encendido | del 24-nov al 24-dic | el reinicio dejaba la API parada mientras el worker acababa sus trabajos | el kit reinicia la API primero (v8, 24-dic) |

Los cuatro primeros los encontró PM al repasar sus propias tareas antes del cierre, no un aviso. Ninguno tocó un pronóstico ni un pick.

Ese repaso encontró también un fallo que no era del plan: «Armar un parlay» daba error los días con muchos partidos, porque comparaba cada pick con cada precio. El 26-dic falló 4 de 11 veces en la vista previa del dueño. Arreglado en BE-151 (#1137): con 4.464 picks, de 10,3 segundos a 1,1, y las mismas filas.

## 2. Antes y después

Las mismas consultas del 19-nov-2026 (nota 02 del plan), repetidas el 24-dic a las 21:21 con los 30 días completos del 24-nov al 23-dic.

| Qué | 19-nov | Ahora |
|---|---:|---:|
| Competiciones seguidas | 138 | 200 |
| Peticiones de datos al día, media de 30 días | 17.845 | 20.369 |
| Días de más de 45.000 peticiones | 1 (29-oct, 60.000) | 0 |
| Peticiones que no pasa el 95 % de los días | 23.430 | 28.367 |
| Máximo por minuto, de 450 | 202 (medido 48 horas) | 359 |
| Memoria del worker, máximo de un día | 3.112 MiB | 2.154 MiB desde el 14-dic |
| Base de datos | 36,3 GB | 60,1 GB |
| Tablas | 304 | 321 |

**Niveles de cobertura de las 138 competiciones del principio**

| | A | B | C | D | Muestra insuficiente |
|---|---:|---:|---:|---:|---:|
| 19-nov | 45 | 35 | 27 | 19 | 12 |
| Ahora | 48 | 33 | 27 | 18 | 12 |
| Las 200 de ahora | 48 | 33 | 33 | 59 | 27 |

De las 138, 131 siguen igual y seis suben: la A-League, la Super League suiza y la liga croata, a A; la 3. Liga alemana y la liga de Emiratos, a B; la AFC Champions League Two, a C. Una baja, la Premier League de Rusia, de B a C: menos partidos suyos traen cuotas.

**Lo que crece y hay que mirar: el disco.** La base pasó de 36,3 a 60,1 GB en 35 días; lo que más ocupa son las cuotas y los datos que alimentan los modelos. Cada despliegue con migración prueba antes a restaurar una copia, y mientras dura hace falta sitio para una segunda base. El 25-dic Seguridad bajó lo que pide esa prueba y el dueño dejó dos copias como máximo en el servidor: con eso cabía hasta finales de enero. Con las 112 ligas que el dueño pidió el 27-dic y entran entre el 29-dic y el 6-ene (IA-604), PM calcula que cabe hasta mediados de enero. Después hace falta más disco, o un archivo aparte para las cuotas viejas. Está en `PM_13_06_COPIAS_Y_DISCO.md`.

## 3. Lo que queda, y de quién

Nada queda sin alguien a quien le toque.

| Qué queda | Tareas | A quién le toca |
|---|---|---|
| Probar el calendario: crear el enlace en Perfil, añadirlo a su iPhone y ver que sus partidos aparecen. Sus siete días acaban el 3-ene | PM-14-06 | Dueño, y después PM |
| Los siete días de «Solo fútbol», hasta el 31-dic, y de la imagen al compartir, hasta el 1-ene. El encendido por orden acaba con los del calendario, el 3-ene | PM-14-07, PM-14-09 y PM-15-03 | PM |
| El veredicto de cuatro experimentos ya medidos | PM-08-07, PM-09-07, PM-10-08 y PM-12-03 | Intelligence, por decisión del dueño |
| El mensaje diario en el canal de Telegram: hecho y apagado | PM-11-10 | Dueño, que lo quiere completo |
| La hora a la que llegó el aviso de la caída del 10-dic; la firma de los 668 dominios de noticias; el dictamen sobre los datos de Wyscout (DM-08), sin el que dos líneas del laboratorio no se tocan; y marcar a mano las bajas y los onces de las páginas de prueba | PM-06-01, PM-06-02, PM-12-05 y PM-11-04 | Dueño |
| Adoptar o no `match-v7`, el agente de Partido aislado del texto de fuera: medido, pasa la batería entera | PM-11-06 | Dueño, en el eje 7 de su trabajo con Intelligence |
| Borrar del servidor lo que sobra de octubre, cuando el dueño haya guardado sus dos llaves | PM-13-06 | Dueño, y después Seguridad |
| Trece tareas que las salvaguardas de Anthropic no dejaron hacer en esta sesión: coordenadas, clima, viaje y descanso; formación habitual, rotación y entrenador; y la crónica con su hoja de hechos. Intelligence y UX han construido parte por su cuenta | PM-07-02 a PM-07-05, PM-08-03, PM-08-04, PM-10-05, PM-11-01 a PM-11-03, PM-11-09, PM-12-04 y PM-14-03 | Dueño, que decide cuáles da por cubiertas |
| El disco del servidor, antes de mediados de enero (sección 2) | — | Dueño |

## 4. Interruptores

Todo nació apagado y se encendió por ventanas, con ensayo en seco, copia previa de la configuración y seguimientos (PM-15-03). Al principio, varios de la misma pieza juntos; desde el 14-dic, uno por ventana, con comprobaciones a 1, 10, 30 y 60 minutos. Fueron 32 ventanas y 45 interruptores. Uno se deshizo, el del calendario (o34, 26-dic): en su primera comprobación, un enlace inventado pedido sin cifrar quedó escrito en el registro del servidor, y PM lo apagó a los tres minutos y medio, sin que nadie hubiera creado uno. Seguridad revisó el arreglo (#1141) y se volvió a encender al día siguiente (o35). De los avisos de error 5xx del servidor desde el 14-dic, ninguno lo causó un interruptor de PM. Lo que sí costó cada ventana, un minuto sin página, está en la sección 1; los despliegues llevan el mismo arreglo desde el 27-dic (#1117, de Seguridad).

| Ventana | Interruptor | Desde |
|---|---|---|
| o1 | `FBI_CATALOGUE_WATCH=on`, `FBI_EVALUATION_BOARD=1`, `FBI_MARKET_LEAGUE_STATS=1`, `FBI_MODEL_SEGMENTS=1` | 24-nov 21:17 |
| o2 | `FBI_AVAILABILITY=1`, `FBI_USAGE_CONSOLE=1` | 24-nov 21:33 |
| o3 | `FBI_AVAILABILITY_PHASES=1`, `FBI_COMPETITION_DIRECTORY=1`, `FBI_COMPETITION_PAGE=1`, `FBI_CORNERS_BY_HALF=on`, `FBI_MATCH_HALVES=on`, `FBI_STATS_BY_PERIOD=on`, `FBI_STATS_BY_PERIOD_FILL=on` | 25-nov 00:09 |
| o4 | `FBI_APIFOOTBALL_LANES` (solo informa), `FBI_APIFOOTBALL_DYNAMIC_LIMITS=on` | 26-nov 02:46 |
| o5 | `FBI_PACKET_STORE_STABLE=on` | 26-nov 03:16 |
| o6 | `FBI_FEATURE_SETS_BY_MODEL_CODE=on` | 26-nov 05:51 |
| o7 | `FBI_REFERENCE_TRIMS=on` | 26-nov 09:52 |
| o8 | `FBI_MATCH_SHOT_FUNNEL=1` | 26-nov 11:25 |
| o9 | `FBI_LINEUP_LAYERS=1`, `FBI_MATCH_BALANCE=1` | 26-nov 13:01 |
| o10 | `FBI_PROB_ICONS=1` | 26-nov 13:31 |
| o11 | `FBI_CHRONICLE_STAT_SHEET=on`, `FBI_MATCH_IMPORTANCE_FACTS=1` | 26-nov 13:53 |
| o14 | `FBI_STATS_PROVIDER_EXTRAS=1` | 27-nov 05:52 |
| o15 | `FBI_PLAYER_PROFILE_EXTRAS=1` | 27-nov 14:50 |
| o16 | `FBI_MATRIX_NEWS=show`, `FBI_MATRIX_PARLAY=show`, `FBI_MATRIX_PICKS=show` | 29-nov 09:12 |
| o17 | `FBI_REFERENCE_DEPTH=on` | 14-dic 09:02 |
| o19 | `FBI_MATCH_COVERAGE=1` | 14-dic 14:36 |
| o20 | `FBI_TRANSPARENCY=1` | 18-dic 11:06 |
| o21 | `FBI_TRANSPARENCY_EXPORT=1` | 18-dic 12:20 |
| o22 | `FBI_MATRIX_PARLAY=on` | 18-dic 13:35 |
| o23 | `FBI_MATRIX_ODDS=show` | 19-dic 01:45 |
| o24 | `FBI_COMPETITION_TABLES=1` | 19-dic 09:01 |
| o25 | `FBI_WHAT_IF=1` | 19-dic 11:20 |
| o26 | `FBI_REFEREE_BLOCK=1` | 19-dic 12:30 |
| o27 | `FBI_SCHEDULE_DIFFICULTY=1` | 19-dic 13:40 |
| o28 | `FBI_EXPECTED_TABLE=1` | 20-dic 17:10 |
| o29 | `FBI_STATS_RECALC=1` | 20-dic 19:55 |
| o30 | `FBI_MY_BOOKS=1` | 20-dic 23:20 |
| o31 | `FBI_PLAYERS_HUB=1` (de UX; con el sí del dueño) | 24-dic 09:02 |
| o32 | `FBI_WELLBEING=1` | 24-dic 20:49 |
| o33 | `FBI_SHARE_CARD=1` | 25-dic 11:47 |
| o34 | `FBI_CALENDAR_FEED=1` (deshecho en la primera comprobación) | 26-dic 17:15 a 17:18 |
| o35 | `FBI_CALENDAR_FEED=1` (con el registro arreglado en #1141) | 27-dic 13:05 |

## 5. Las 108 tareas

| Tarea | Qué pedía | Estado | Evidencia, o qué falta |
|---|---|---|---|
| PM-00-01 | Publicar este plan, sus anexos y las reservas de zona antes de tocar código | cerrada | #396 DOC-004. El plan y sus anexos, en el repositorio y en el proyecto; las reservas de zona, en el documento de coordinación |
| PM-00-02 | Leer en producción la lista real de competiciones seguidas y el estado de los interruptores | cerrada | #397 OPS-007; 138 seguidas el 19-nov |
| PM-00-03 | Corregir los documentos y comentarios que contradicen al código o a lo medido | cerrada | #403 DOC-006. La sección 15 del plan deja cada contradicción resuelta con su fuente o a decisión del dueño |
| PM-00-04 | Dejar escrita la disciplina de conocimiento y la regla de alta de proveedores | cerrada | #400 DOC-007. `DISCIPLINA_CONOCIMIENTO_Y_ALTA_PROVEEDORES.md`, con las preguntas antes de dar de alta a un proveedor |
| PM-01-01 | Renovar la suscripción de API-Football antes del 29-nov-2026 y vigilar su vencimiento | cerrada | #398 OPS-008. `/status` del proveedor 29-nov 14:01Z: Ultra, activa, **fin 2026-12-29T21:45:57Z** (hasta las 09:10Z decía 29-nov). La alarma avisó en producción desde el 19-nov (probada) |
| PM-01-02 | Contar las peticiones por endpoint y por carril, y guardar la historia de picos y de tamaño de la base | cerrada | #402+#407 BE-051 (mig. 0168). Siete días completos 21–27-nov: libro `raw.provider_quota` = contador `raw.provider_endpoint_usage` con diferencia 0,00 % (21–25), 0,14 % (26) y 0,19 % (27); medido 28-nov 00:30Z |
| PM-01-03 | Explicar el 29-oct y la diferencia entre archivos RAW e índice | cerrada | #408 OPS-009. El 29-oct la cuenta contestó como plan gratuito de 04:45 a 21:31, y 47.181 intentos fallidos gastaron el presupuesto propio. Los 291.028 archivos de más eran el mismo cuerpo guardado con otra fecha |
| PM-01-04 | Sondear `/odds` en las competiciones donde la bandera del proveedor y la base discrepan | cerrada | #404 BE-053. Las 21 competiciones, sondeadas el 20-nov y clasificadas por su causa: bandera falsa, no se pidió o no publica |
| PM-01-05 | Medir una semana de `half=true` por competición antes de construir nada | cerrada | #404 BE-053. 537 partidos de 12 competiciones hasta el 24-nov, con «construir» o «no construir» por dato: se construyeron las mitades (PM-05-01) |
| PM-02-01 | Codificar las reglas `coverage-levels-v1` como módulo puro con pruebas | cerrada | #406 BE-054; reproduce las 272 filas del anexo B. Su único consumidor (recálculo nocturno, encendido desde el 20-nov) lleva 7 noches limpias 23–29-nov |
| PM-02-02 | Crear las tablas de la matriz de disponibilidad | cerrada | #410 BE-055, migración 0169. Siete días encendido, del 24-nov al 1-dic: 0 errores 5xx y 0 fallos del trabajo; 8 pasadas, 78 MiB como mucho en su propio proceso |
| PM-02-03 | Recalcular la matriz cada noche por lotes, sin cargar el worker | cerrada | #421 BE-056 y #544 BE-094. Siete noches limpias, del 23 al 29-nov, con duración y memoria anotadas (9,5 s y 54,6 MiB el 27-nov) |
| PM-02-04 | Resolver por partido los siete estados de disponibilidad con una sola función | cerrada | #424 BE-057. Mismo veredicto que Mi parlay en 1.000 selecciones; la única diferencia (precio atípico) se corrigió en IA-230 (#650) y no ha vuelto: 0 desde el 1-dic |
| PM-02-05 | Publicar el contrato C-16 «Disponibilidad» tras un interruptor apagado | cerrada | #425 BE-058, contrato C-16. Siete días encendido, del 24-nov al 1-dic: 0 errores 5xx y 0 fallos del trabajo; directorio con 200 competiciones |
| PM-02-06 | Comparar en sombra lo que cada módulo enseña con lo que diría la matriz | cerrada | #426 BE-059 y #627 BE-115. 14 sombras seguidas completas (30-nov a 13-dic); cada clase de diferencia, con su causa y su decisión |
| PM-02-07 | Partir las celdas por fase en las copas | cerrada | #431 BE-067. En la Champions, la fase de liga mide A y las previas C o D: nivel propio y distinto. Siete días sin fallos |
| PM-02-08 | Dar al dueño la consola de la matriz de disponibilidad (I11) | cerrada | #432 UX-174. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic |
| PM-03-01 | Inscribir las candidatas y sondearlas con el procedimiento real | cerrada | #411 BE-066; 60 candidatas sondeadas |
| PM-03-02 | Dar de alta el lote 5: Colombia e internacionales que faltan | cerrada | #522 OPS-014, #525 OPS-015; lotes 4 y 5 medidos |
| PM-03-03 | Dar de alta el lote 6: segundas, copas y supercopas de América | cerrada | #559 OPS-018; alta lote 6 25-nov 11:54Z; medido |
| PM-03-04 | Dar de alta el lote 7: segundas, copas y supercopas de Europa | cerrada | #569 OPS-020; lote 7 alta 25-nov 23:10Z; medido 26-nov |
| PM-03-05 | Dar de alta el lote 8: Asia, África y Oceanía | cerrada | #570 OPS-021; alta 26-nov 23:12Z; día UTC completo 27-nov leído 28-nov 00:26Z: 705 peticiones atribuibles al lote (570 por liga + 135 por partido) ≤ 1.000; 0 días con carril limitado (26 y 27-nov); fixtures_sync 622 vs 541 |
| PM-03-06 | Dar de alta el lote 9: pirámide inglesa de los niveles 5 a 7 y FA Trophy | cerrada | #572 OPS-022; alta 27-nov 14:55:30Z (200 seguidas). Sábado 28-nov completo: ≈403 peticiones atribuibles (tope 1.000), 0 carriles limitados, total del día 27.726. Nivel asignado por la matriz el 29-nov 08:00Z: las 8 en D (directorio C-16 leído 29-nov 14:10Z) |
| PM-03-07 | Cargar la historia de las competiciones nuevas con el planificador de migración | cerrada | #573 OPS-023 (mig. 0178); niveles 10 a 13 sembrados (26-nov 23:14Z y 27-nov 14:57Z) y todos sus tramos en `done` a 28-nov 00:30Z, sin pendientes (`scripts.migration status`): T10 330, T11 159, T12 343, T13 551 unidades |
| PM-03-08 | Registrar las competiciones pedidas que no existen o están descontinuadas, y vigilar su aparición | cerrada | #428 DOC-010. 11 competiciones pedidas que no existen y 10 sin temporada abierta, publicadas; un aviso dice si alguna aparece |
| PM-03-09 | Codificar los reglamentos de las competiciones colombianas nuevas y revisar la Copa | cerrada | #444 IA-149. Reglamentos 2026 de la Primera B y de la Copa, cotejados y firmados por el dueño el 15-dic; en uso desde IA-395 (#868) |
| PM-04-01 | Repartir el cupo en carriles con techo y prioridad | cerrada | #414 BE-060. 14 días completos (29-nov a 12-dic) con 0 días con un carril limitado; entre 13.625 y 28.549 peticiones al día |
| PM-04-02 | Añadir límites dinámicos, pausas automáticas y reserva de emergencia | cerrada | #423 BE-061. La prueba del 29-oct pasa en cada CI: con la cuenta en pausa, el directo y las cuotas siguen. En producción, 0 pausas |
| PM-04-03 | Recortar los barridos que nadie lee | cerrada | #420 BE-062. Medido: 500 a 600 peticiones menos al día (la ficha esperaba de 800 a 1.500). Ninguna pantalla pierde un dato |
| PM-04-04 | Ajustar la profundidad de la referencia al nivel de cobertura y a la prioridad | cerrada | #429 BE-063. Encendido desde el 14-dic. No entró ningún lote nuevo, así que el gasto se midió por construcción: una competición mínima solo pide plantilla, entrenador y listas. Lo que conservan P0 a P2 se pide en su plazo (24-dic): 3.183 de 3.183, 1.314 de 1.314, y 23.650 jugadores y 2.056 entrenadores |
| PM-04-05 | Mostrar en la consola el consumo por carril, endpoint y competición | cerrada | #438 UX-175 y BE-076. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic |
| PM-05-01 | Guardar las estadísticas por mitad donde el proveedor las da | cerrada | OPS-027 y BE-098, migración 0175; #1084, #1093 y #1108. De los partidos de nivel A terminados el 26 y el 27-dic, 73 de 75 tuvieron sus mitades en 24 horas: 97 % (se pedía el 90) |
| PM-05-02 | Rellenar las mitades de 2024 a 2026 por lotes nocturnos | cerrada | OPS-027, BE-098 y BE-139 (#1063); BE-143, BE-148 y BE-149 (#1084, #1093 y #1108) recuperaron lo que faltaba. Acabó la noche del 25-dic: 51.351 partidos pedidos y 47.740 con las dos mitades (93 %); 20 noches y 0 fallos |
| PM-05-03 | Hacer liquidables los córners por mitad con una regla nueva | cerrada | #565 BE-101 y #1085 BE-144. Los córners del primer tiempo están en Mercados desde el 24-dic, con el sí del dueño, y se liquidan bien (19 de 19 partidos comprobados). Su estado pasa de «no ofrecer» a «necesita datos» y está en `market_states.json` desde el 26-dic (#1151, de Intelligence). El 27: 238 partidos con precio, 149 terminados y 76 liquidables |
| PM-05-04 | Recuperar del RAW el tiempo añadido y el inicio real de cada parte | descartada | no procede: el proveedor no da el inicio real de cada parte, así que no hay nada que recuperar (comprobado el 20-nov en las respuestas guardadas) |
| PM-05-05 | Exponer los campos ya guardados que la web no pinta | cerrada | #436 BE-068. Los campos llegan a C-13 con su muestra, su cobertura y su origen; hoy ninguno alcanza la cobertura para publicarse, y se dice |
| PM-05-06 | Llevar el historial de bajas a «Bajas del partido» y a Intelligence, sin detalle médico | cerrada | #1066 BE-141 e IA-151. Cada baja dice desde cuándo no juega con su equipo, contado en nuestros partidos: 171 de las 207 bajas de los 49 partidos siguientes al despliegue del 24-dic. El dueño decidió el 21-dic que el motivo se muestra y dio el sí a los textos el 24 |
| PM-05-07 | Calcular cada día el margen y la dispersión del mercado por liga | cerrada | #440 y #450 BE-077, migración 0170. El margen y la dispersión de cada liga, en la consola, con 0 diferencias en la comprobación; siete días encendido, del 24-nov al 1-dic: 0 errores 5xx y 0 fallos del trabajo. En Cuotas, solo si el dueño lo pide |
| PM-05-08 | Convertir rondas, fase y tabla de local y visitante en hechos de «importancia del partido» | cerrada | #441, #458, #917 y #931. «Jornada X de Y» en cada tabla, el selector «General · Local · Visitante» y, en la crónica, lo que está en juego: visto el 25-dic en siete crónicas que ya leían los lectores («A Umm Salal le basta un empate para clasificarse…») |
| PM-06-01 | Vigilar desde fuera que el servidor responde y que las tareas corren | aplazada | todo puesto y probado con un simulacro el 10-nov; falta la hora a la que llegó el aviso de la caída real del 10-dic |
| PM-06-02 | Proponer el nivel de cada sitio oficial para que el dueño firme en bloque | aplazada | #437 IA-147. 668 dominios clasificados; espera la firma del dueño (DM-05) |
| PM-06-03 | Medir cuánto tarda una baja en llegar por cada vía | cerrada | #446 IA-150; DM-07 resuelta «No, por ahora» |
| PM-06-04 | Probar en sombra la API oficial de X sobre una lista cerrada, solo si el dueño lo aprueba | descartada | decisión DM-07 del dueño: «No, por ahora» a la API de X. Se puede reabrir |
| PM-07-01 | Confirmar que las coordenadas y la altitud de estadios están cargadas en producción | cerrada | #405 OPS-010. El 20-nov, 0 de 7.161 estadios con coordenadas. Hoy, 2.102, cargados por Intelligence (IA-524) |
| PM-07-02 | Completar coordenadas en cascada, con procedencia y precisión por fila | aplazada | las salvaguardas de Anthropic pararon esta tarea el 20-nov y PM no la rehace con otro modelo ni otra sesión. Intelligence cargó por su cuenta las coordenadas de 2.102 estadios (IA-524): 1.099 de los 1.581 en uso, ninguno con altitud; el plan pedía el 95 % |
| PM-07-03 | Traer la previsión de MET Norway cumpliendo sus condiciones | aplazada | las salvaguardas de Anthropic pararon esta tarea el 20-nov y PM no la rehace con otro modelo ni otra sesión. Nadie más la ha hecho |
| PM-07-04 | Calcular viaje, descanso y congestión de cada equipo | aplazada | las salvaguardas de Anthropic pararon esta tarea el 20-nov y PM no la rehace con otro modelo ni otra sesión. Intelligence construyó el descanso, la carga y los viajes (IA-520 e IA-524) |
| PM-07-05 | Mostrar el bloque «Contexto del partido» con clima, altitud, viaje y descanso (I03) | aplazada | depende de PM-07-02 a PM-07-04 |
| PM-08-01 | Medir la cobertura del árbitro y con cuánta antelación llega | cerrada | #405 OPS-010. 4.669 partidos: el árbitro llega antes del saque en el 55,9 %, con 37,9 horas de mediana (Colombia, 24,8 % y 20,9 h; internacionales, 53,8 % y 35,5 h) |
| PM-08-02 | Publicar el bloque «Árbitro designado» con tasas, muestra e intervalo | cerrada | #445 y #918 BE-080 y BE-122. Encendido el 19-dic; 7 días sin errores suyos. El 26-dic, los 28 partidos con árbitro designado de las 48 horas siguientes, con sus tres cifras y su muestra |
| PM-08-03 | Calcular cada noche la formación habitual y la rotación de cada equipo | aplazada | las salvaguardas de Anthropic pararon esta tarea el 20-nov y PM no la rehace con otro modelo ni otra sesión. Intelligence construyó la rotación y la formación distinta de la habitual (IA-521) |
| PM-08-04 | Aprovechar la trayectoria del entrenador y los movimientos de plantilla | aplazada | las salvaguardas de Anthropic pararon esta tarea el 20-nov y PM no la rehace con otro modelo ni otra sesión |
| PM-08-05 | Publicar la dificultad de calendario con fórmula e incertidumbre | cerrada | #443 y #919 BE-079 y BE-123. Encendida el 19-dic; 7 días sin errores suyos. El 26-dic, medida en 120 de 120 equipos con partido en 48 horas |
| PM-08-06 | Dar al portero y al jugador de campo su perfil con los datos nuevos (I06) | cerrada | #452 UX-180. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic |
| PM-08-07 | Medir en LAB las fichas que exigen prueba antes de construir | aplazada | #470 IA-155. Medido en el laboratorio: E, P, A e I no pasan; T pasa; su veredicto lo lleva Intelligence, por decisión del dueño (24-dic) |
| PM-09-01 | Calcular las tablas colombianas completas a partir de una configuración por temporada | cerrada | #430, #928 y #939. Las tablas de 2026 de la Primera A (cuatro) y la Primera B (tres), con 0 decisiones sin verificar; 7 días sin errores suyos. Ya las usan 13 competiciones |
| PM-09-02 | Cotejar a mano los artículos del reglamento antes de publicar una tabla | cerrada | #412 DOC-008. Decisión fechada: el dueño confirmó el acta el 18-dic a las 17:00 UTC («SI»: se comparó el PDF de la DIMAYOR con las 14 filas y se hizo una segunda lectura de los artículos 32 a 34), enlazada en `DECISIONES_DUENO_20261218.md` (fila 3) y en `ESTADO_PM_CONTINUACION_20261218.md` |
| PM-09-03 | Ofrecer la calculadora «¿Qué pasa si…?» en el navegador (I07) | cerrada | #455 UX-181 y #1138 FE-014. Encendida el 19-dic; 7 días sin errores suyos. Probada como lector el 26-dic en la Liga MX, con 153 partidos por jugar |
| PM-09-04 | Crear la página de competición con tablas, líderes, calendario y nivel de cobertura | cerrada | #448 BE-082 y UX-178, #939 y #1138 FE-014. Encendida el 25-nov; las 200 competiciones contestan. UX y el dueño la aceptaron. Desde el 26-dic el nivel se ve solo en la consola (#1145) |
| PM-09-05 | Publicar el directorio mundial de competiciones con nivel y prioridad (I08) | cerrada | #451 UX-179. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic. Desde el 26-dic el nivel se ve solo en la consola (#1145, de UX, con el sí del dueño) |
| PM-09-06 | Calcular la tabla esperada con xG donde la cobertura de xG sea suficiente | cerrada | #459 y #920 BE-083 y BE-124. Encendida el 20-dic; 7 días sin errores suyos. El 27-dic, visible en 33 de las 200 competiciones: las que son liga y tienen xG suficiente |
| PM-09-07 | Validar en LAB las probabilidades de temporada por simulación | aplazada | #471 IA-156. Medido en el laboratorio: no pasa y no se publica; su veredicto lo lleva Intelligence, por decisión del dueño (24-dic) |
| PM-10-01 | Mostrar el embudo de remate y las dos zonas reales de tiro (M01) | cerrada | #442 FE-005. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic |
| PM-10-02 | Mostrar la balanza del partido y la franja de estado del marcador (M04) | cerrada | #449 FE-006. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic. El 26-dic UX la quitó de la página, con el sí del dueño: repetía cifras de «Estadísticas del partido» (#1132) |
| PM-10-03 | Mostrar las estadísticas por mitad en el Match Center | cerrada | #564, #1084, #1093 y #1108 (FE-010, BE-143, BE-148 y BE-149). El conmutador total, 1.ª parte y 2.ª parte solo sale si hay dato. Del 6 al 24-dic faltó en 47 competiciones por un fallo de PM (sección 1); el 25-dic, en todos los partidos de los últimos 45 días de las cinco ligas grandes y en las copas europeas. UX y el dueño aceptaron la pantalla el 17 y el 18-dic |
| PM-10-04 | Añadir capas de datos a la cancha de alineación (M02) | cerrada | #456 UX-176. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic |
| PM-10-05 | Mostrar formación habitual y rotación en el perfil de equipo (M03) | aplazada | depende de PM-08-03 |
| PM-10-06 | Exigir etiqueta de evidencia, frase de lectura y revisión de accesibilidad en cada gráfica nueva | cerrada | #434 FE-004; la CI exige EvidenceChart; el bloque 10 cerró: PM-10-01, PM-10-02, PM-10-04 y PM-10-07 el 17-dic y PM-10-03 el 18-dic |
| PM-10-07 | Explicar la probabilidad con una matriz de iconos y piezas educativas (M08) | cerrada | #460 UX-182. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic |
| PM-10-08 | Calcular fuera del servidor cuántos partidos necesita cada estadística para ser estable | aplazada | #461 y #469 IA-154. Medido: 22 de 25 estables; su veredicto lo lleva Intelligence, por decisión del dueño (24-dic) |
| PM-11-01 | Ampliar la hoja de hechos de la crónica con cifras calculadas por código | aplazada | depende de las anteriores. Intelligence mide cada circunstancia por código (IA-522) |
| PM-11-02 | Añadir clases de valoración al verificador de la crónica | aplazada | depende de PM-11-01 |
| PM-11-03 | Dar a la crónica un respaldo por plantillas con cada frase enlazada a su cifra | aplazada | depende de PM-11-01. Intelligence tiene una crónica básica escrita por código (IA-532 e IA-537) |
| PM-11-04 | Extraer bajas y onces probables con reglas antes que con un modelo | aplazada | no empezada: necesita bajas y onces marcados a mano por el dueño (Plan AD) |
| PM-11-05 | Contar las salidas inválidas de Claude por causa antes de cambiar nada | cerrada | #405 OPS-010. Salidas inválidas contadas por causa: 25 con un valor fuera de lista y 56 con un campo que falta |
| PM-11-06 | Aislar por completo el agente de Partido del texto externo y repetir battery-v4 | aplazada | #433 y #439 IA-148. `match-v7` superó battery-v4 (181 de 181). Adoptarla es decisión del dueño y va en el eje 7 de su trabajo con Intelligence |
| PM-11-07 | Garantizar que crónica, perfiles y estadísticas enseñan la misma cifra | cerrada | #462 IA-158. 500 partidos y 512 cifras de xG: 0 diferencias entre la crónica y el perfil (13-dic) |
| PM-11-08 | Ordenar la biblioteca científica por método y lugar de aplicación | cerrada | #415 DOC-009. `BIBLIOTECA_CIENTIFICA_POR_METODO.md`: cada método en uso, con su módulo y su referencia |
| PM-11-09 | Mostrar la crónica enriquecida con su hoja de hechos (I10) | aplazada | depende de PM-11-01 a PM-11-03 |
| PM-11-10 | Enviar un resumen diario informativo por el canal oficial de Telegram | aplazada | #1065 BE-140, hecho y apagado. El dueño lo deja para más adelante, para hacerlo completo (24-dic) |
| PM-12-01 | Completar el tablero privado de evaluación | cerrada | #479 IA-153. Informe de cada semana en la consola, con intervalos y muestra; siete días encendido, del 24-nov al 1-dic: 0 errores 5xx y 0 fallos del trabajo |
| PM-12-02 | Sacar el LAB del servidor con una exportación de solo lectura y un manifiesto | cerrada | #417 OPS-013; 8 de 8 ejecuciones iguales |
| PM-12-03 | Ejecutar la cartera de modelos del LAB con protocolos preregistrados | aplazada | #472 IA-157. Medida: OP-26 y OP-27 no pasan; OP-29 y OP-30 (C30b y C30c) sí; su veredicto lo lleva Intelligence, por decisión del dueño (24-dic) |
| PM-12-04 | Adoptar el protocolo de patrones v2 y probar altitud, viaje y señales externas | aplazada | depende de PM-07-02 a PM-07-04 |
| PM-12-05 | Mantener el LAB de Intelligence, participación y analítica espacial dentro de sus condiciones | aplazada | #466 IA-159, condiciones escritas; falta saber si la firma de DM-08 lo cubre |
| PM-12-06 | Evaluar los modelos por competición y por nivel de cobertura | cerrada | #468 IA-152, migración 0172. Cada competición nueva nace con su probabilidad «no autorizada»: hoy lo están todas, con 61 de los 300 partidos que pide; siete días encendido, del 24-nov al 1-dic: 0 errores 5xx y 0 fallos del trabajo |
| PM-13-01 | Llevar a firma el protocolo de retirada de `review-v2` y ordenar el calendario de retiradas | cerrada | #399 DOC-005 + #401 IA-145; fila 12 firmada 20-nov 08:53Z |
| PM-13-02 | Dejar de duplicar rasgos hacia adelante sin borrar historia | cerrada | #413 BE-064. Conjuntos repetidos: del 12,5 % a 0 todos los días desde el 27-nov, en 245.048 conjuntos |
| PM-13-03 | Guardar una versión de paquete de partido solo cuando cambia | cerrada | #416 y #419 BE-065. Versiones de paquete: 58 % menos. De las tres consultas, una con plan nuevo (172 → 0,08 ms). El dueño la dio por cumplida el 18-dic |
| PM-13-04 | Sacar de la imagen de producción las bibliotecas que nadie importa | cerrada | #418 OPS-012; imagen 1.496→939 MB; desplegada 20-nov 10:59Z y salud sin problemas desde entonces (status 27-nov 14:51Z) |
| PM-13-05 | Medir la memoria del worker por trabajo y decidir qué sale a procesos por lotes | cerrada | #405 OPS-010, #622 OPS-026, #836 BE-119 e IA-367 (#838). Tabla de memoria por trabajo; los trabajos pesados corren en su proceso. Máximo del worker: de 3.111 MiB a 2.154 desde el 14-dic, sin una pasada por encima de 2.800. Única excepción del plan: el resumen de Telegram (BE-140, apagado), que son cuatro consultas cortas y un envío |
| PM-13-06 | Fijar la política de volcados locales y de caché de compilación, con la sesión de seguridad | aplazada | #435 DOC-011 y #1125 OPS-036. Dos copias como máximo en el servidor desde el 25-dic, con el sí del dueño. Falta borrar lo que sobra de octubre, que espera a que él guarde sus dos llaves |
| PM-13-07 | Retirar `/odds/best` y la página antigua de cuotas, ya sustituidas | cerrada | #545 UX-232; /odds/best retirada 24-nov. `audit.deprecated_api_use`: un solo registro histórico (10-nov, SUPER_ADMIN, 1 llamada), archivado como recuento; 0 peticiones a `/odds/best` y 0 respuestas 404 en el registro de la API en 168 h (lectura 1-dic 21:46Z) |
| PM-14-01 | Construir los estados «información no disponible» como componentes compartidos (I12) | cerrada | #427 UX-173. UX la aceptó en producción el 14-dic (390, 820 y 1440; teclado y contraste) y el dueño la recorrió en su iPhone el 17-dic |
| PM-14-02 | Adaptar el Match Center a los niveles A, B, C y D leyendo la matriz (I01 e I04) | cerrada | #457 UX-177, UX-243 y UX-322 (#839). 159 partidos, 50 por nivel: 0 pestañas vacías y 0 ocultas con datos. Siete días encendido (14 a 21-dic); UX y el dueño la aceptaron el 17-dic |
| PM-14-03 | Integrar en el perfil de equipo formación, calendario, bajas e historial de entrenador (I05) | aplazada | depende de PM-08-03 y PM-08-04 |
| PM-14-04 | Hacer que Cuotas, Picks, Noticias y Mi parlay lean la matriz sin rediseñarse | cerrada | #544, #556, #627 y #943. Picks, Noticias y Cuotas dicen lo que la matriz sabe de su partido, y Mi parlay decide con ella; 7 días sin errores suyos |
| PM-14-05 | Mejorar la rapidez en móvil solo donde la medición real lo pida | cerrada | #465 FE-007 y el trabajo de UX. La entrada desde un teléfono pasa de 6,9 s a entre 4,1 y 4,8, y de 1.152 a entre 604 y 740 KB (24-dic). El INP bueno se midió en laboratorio (112 a 120 ms); el de los lectores está en Sentry y lo ve el dueño |
| PM-14-06 | Ofrecer un calendario suscribible de los equipos seguidos | aplazada | #463, #467, #1086, #1089, #1091, #1114 y #1141. Encendido desde el 27-dic a las 13:05, con el sí del dueño y la firma de Seguridad. El primer intento, el 26, lo deshizo PM a los tres minutos y medio: pedido sin cifrar, el enlace secreto quedaba en el registro del servidor. Faltan la prueba del dueño en su iPhone y sus 7 días, que acaban el 3-ene |
| PM-14-07 | Añadir el modo «solo fútbol» y la pausa voluntaria | aplazada | #563 BE-113, UX-242 y #1082 FE-011. «Solo fútbol» y la pausa voluntaria, encendidos el 24-dic con el sí del dueño y mirados por UX como lector; sus 7 días acaban el 31-dic |
| PM-14-08 | Permitir descargar el historial de picks publicados, con calibración e incertidumbre | cerrada | #557 BE-111 y #1110 BE-150. Encendida el 18-dic; 7 días. El fichero y la tabla son iguales, fila a fila |
| PM-14-09 | Generar una tarjeta propia al compartir un partido, tras piloto y visto bueno legal | aplazada | #1090 BE-146 y #1092 FE-013. Encendida el 25-dic con el sí del dueño a la muestra, sin biblioteca nueva (unos 40 ms por imagen); sus 7 días acaban el 1-ene |
| PM-14-10 | Publicar `llms.txt` y dejar coherentes `robots.txt` y `noindex` | cerrada | #464 FE-008. `llms.txt` y `robots.txt` responden 200 y dicen lo mismo que la decisión DM-12; `/login` lleva `noindex` (24-dic). 30 días publicado |
| PM-14-11 | Verificar la trazabilidad entre cada lámina del lienzo y su pantalla real | cerrada | #535 UX-231: 12 láminas (2 iguales, 7 con diferencias anotadas, 3 no construidas por bloqueo) |
| PM-15-01 | Probar la matriz de extremo a extremo con una competición real por nivel | cerrada | #532 CI-021: 4 competiciones reales A/B/C/D en CI |
| PM-15-02 | Pasar WebKit, regresión visual y Lighthouse móvil a las pantallas nuevas | cerrada | #538 CI-022: Playwright WebKit+Chromium, Lighthouse a11y 100 |
| PM-15-03 | Encender los interruptores en orden, con kits auditados | aplazada | 32 ventanas y 45 interruptores, cada uno con su fecha, su kit y su copia previa (sección 4). 40 tienen ya sus siete días; los fallos que hubo están en la sección 1. Faltan «Mis casas» (esta noche, a las 23:21), «Jugadores» y «Solo fútbol» (31-dic), la imagen al compartir (1-ene) y el calendario (3-ene) |
| PM-15-04 | Cerrar el plan con mediciones a 30 días y documentos de estado al día | cerrada | Este informe (DOC-019) |

## 6. Cómo se midió

- Consumo: `raw.provider_quota`, `raw.provider_endpoint_usage` y `raw.provider_minute_daily`, 30 días completos.
- Memoria: el pico que cada trabajo deja en el libro de trabajos (`raw.ingestion_runs`, `params._mem`).
- Base: `pg_database_size` y `pg_class`. Un GB son 10⁹ bytes.
- Niveles: `fbi.api.services.availability`, el mismo código que lee el directorio.
- Todo, en solo lectura y en producción. El guion se guarda con la evidencia del plan.
