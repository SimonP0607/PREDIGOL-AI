# IA-342 a IA-346 · Las frases leídas quedan como prueba, la ronda y la eliminatoria se cuentan como son, quién recibe hoy, y la crónica básica (11-dic-2026)

Segundo lote del frente 3 del plan maestro integrado (crónicas). Sale de seguir leyendo a mano lo que el lote anterior (IA-335 a IA-341) dejó anotado y de una cosa nueva que encontré al leer las crónicas de finales y semifinales.

## Qué encontré

**1. En las rondas con nombre, una de cada cuatro crónicas decía algo falso de la propia ronda.** Leí, contra el calendario, las crónicas de lectores de 21 días de partidos de eliminatoria (133 partidos, 3.230 frases en los dos idiomas). **33 de las 133 (25 %)** contaban mal la ronda o cómo se decide:

- **«A partido único», de una ida.** 9 partidos. «Es una final a partido único» (ida de la final de la Primera B de Colombia, Envigado–Real Cartagena, 4-dic; la vuelta se jugó el 8); «un partido de una sola jornada decisiva» (ida de la final de Perú, Universitario–Alianza Lima); «un partido único sin eliminatoria que decidir» (ida de la promoción de la Allsvenskan); «un partido a un único encuentro que define el campeonato» (ida de la final de la liguilla de la Primera B de Chile).
- **«El ganador avanza», de una ida.** 6 partidos más. «Un partido de eliminatoria en el que el perdedor queda eliminado» (Copenhague–Midtjylland, ida de cuartos de la copa danesa); «un partido de eliminación directa en el que el ganador avanza» (Toluca–Atlas, ida de cuartos de la Liga MX). Ese día no avanza nadie.
- **Otra ronda que la que se jugaba.** 18 partidos. **15 partidos de la cuarta ronda de la Copa de Turquía** salieron como «semifinal de la Türkiye Kupası», y dos de ellos añadían «se juegan el pase a la final». Los otros tres: «dieciseisavos de final» de una ronda de 128 (Coupe de France), «la ronda de 16 avos de final» de unos octavos (copa belga) y «la primera ronda de la FA Cup» de la ronda que el proveedor llama de 128.

**2. Las causas.**

- *Cómo se decide la ronda.* El paquete de cada partido **ya sabía** si era partido único, ida o vuelta (`phase.tie`, de la estructura de la temporada). Pero la historia que se le entrega al modelo solo lo contaba en las vueltas. En una ida o en un partido único el modelo recibía «ronda: Final» y adivinaba: acertaba cuando era partido único (46 de las 55 entradillas en español que lo decían) y fallaba en las idas.
- *La Copa de Turquía.* Aquí el modelo no se equivocó: **el proveedor tenía archivados esos 27 partidos como «Semi-finals»** y los renombró «4th Round» después de jugarse. Los 740 paquetes de esos partidos, del 28-nov al 3-dic, decían «Semi-finals». Lo vi al hacer el laboratorio, no al leer las crónicas: al principio lo di por un error del modelo. Una semifinal no puede tener 27 partidos, y eso sí se puede comprobar.
- *Los otros tres* sí son del modelo, que tradujo mal «Round of 128» y «Round of 16».

Antes de usar ese dato lo medí contra el calendario (30 días, competiciones seguidas, solo lectura): **359 partidos que el paquete da por únicos, ninguno con otro partido de la misma pareja en su ronda; 49 idas, todas con un partido posterior; 50 vueltas, todas con uno anterior.** Ninguna discrepancia en 458 eliminatorias.

**3. Un partido de cada cuatro no tiene crónica antes del pitido, y casi siempre es por el presupuesto de un sábado.** La cobertura que ya cuenta el sistema (IA-341, en producción desde el 11-dic) da, para los 7 días del 4 al 10-dic, **592 de 790 partidos con crónica (75 %)**. De los 198 sin crónica, 148 nunca se intentaron, y **133 de esos son del sábado 5-dic** (143 de 288, el 50 %). Ese día, 68 de las 143 vueltas del trabajo anotaron «presupuesto de lectores agotado» con unos 260 partidos esperando: el tope diario del sobre de lectores (US$ 30 al mes) paga unas 145 crónicas. Los demás días la cobertura fue del 84 al 95 %. El plan maestro pide que ningún partido elegible quede sin una lectura útil.

**4. «Según R1».** Al leer la primera crónica que escribió el lote anterior ya desplegado (Cruz Azul–Chivas, 11-dic) encontré «Según R1 de Mundo Deportivo, Richard Ledezma está prácticamente descartado». «R1» no es un medio: es la etiqueta que la investigación pone a cada página que lee. En 7 días, **769 de las 9.633 afirmaciones de noticias de la web (8 %, de 96 partidos)** la llevan escrita como si fuera la fuente («Según R2, Bartosz Mazurek puede jugar…», «R3 indica que…»), y **12 frases de crónicas de lectores** la repitieron («Según R1, Odobert y Simons son bajas de larga duración», del Tottenham).

**5. En las vueltas, el visitante puesto de anfitrión.** No lo encontré en las crónicas publicadas, sino al leer las de un laboratorio de este mismo lote: en 2 de 7 vueltas el modelo escribió «Partido de vuelta de la final de la Segunda División, en el que Colón recibe a Atenas tras ganar la ida 2-0 en su campo» (la vuelta la recibía Atenas) y «Gwangju FC visita a Seoul E-Land FC tras el 1-1 de la ida» (recibía Gwangju). Al contar la ida en su campo, arrastra ese campo al partido de hoy. Ningún control leía quién recibe hoy.

**6. Lo que había quedado anotado del lote anterior:** el marcador contado con los goles del anfitrión en segundo lugar («St. Pölten ganó 0-1 en su casa») y el marcador con la palabra equivocada («un empate 4-1»).

## Qué cambia

### IA-342 · Las frases leídas a mano quedan como prueba

- **El corpus.** 819 frases reales, cada una con los datos que citaba y lo que encontré al leerla: 532 sobre partidos pasados (`past_matches.jsonl`: 262 falsas, 267 ciertas, 3 abiertas) y 287 sobre la ronda (`rounds.jsonl`, de IA-344: 69 falsas, 212 ciertas, 6 abiertas). Es una prueba del CI: ningún cambio en un control puede volver a enseñar una frase leída falsa, ni quitar una leída cierta, sin que la prueba diga cuál. Las «abiertas» son frases falsas que todavía no juzga ningún control; el día que uno las rechace, la prueba obliga a pasarlas a «falsas».
- **El marcador, con el anfitrión primero.** A cada enfrentamiento y a la ida se les añade, en lo que recibe el modelo, el marcador tal como se leyó ese día («Sturm Graz 0-1 St. Pölten»). Y un marcador suelto contado en el campo de un equipo, sin decir quién ganó, tiene que llevar primero los goles del anfitrión.
- **Un empate es un marcador igualado.** Se rechaza «un empate 4-1», «ganó 1-1», «perdió 0-0» (salvo penales o prórroga dichos en la frase).
- **«La ida la ganó San Luis»**: el control de la ida ya lee el sujeto detrás del verbo (antes daba por ganador al equipo nombrado antes).

### IA-344 · La ronda por su nombre y cómo se decide

- **Al modelo se le dice, con las palabras con que contarlo.** Junto al dato de la ronda recibe su nombre en español y en inglés escrito por el código («Round of 32» → «los dieciseisavos de final»; «Round of 128» → «la ronda de 128»; «4th Round» → «la cuarta ronda») y cómo se decide según el paquete, también en los dos idiomas: «a partido único», «partido de ida; la vuelta está por jugarse», «partido de vuelta», desempate o serie. A todo partido que no es único se le dice además lo que no puede escribir: que es a partido único, y en una ida, que el ganador de hoy avanza o que el perdedor queda fuera. Cuando el paquete no lo sabe, se le dice que no cuente cómo se decide. No cambia la historia ni la huella de entrada: ningún partido se vuelve a pagar por esto.
- **«Eliminatoria» no quiere decir «a partido único».** Es lo que enseñaron los laboratorios (abajo): el modelo escribe «una eliminatoria a partido único» cada vez que la historia marca el partido como de eliminación, sea ida, vuelta o único. El glosario ahora lo dice.
- **Una etiqueta que no puede ser la ronda no se repite.** Se cuentan los partidos que la temporada tiene archivados con esa etiqueta: una final admite 2 (ida y vuelta), unas semifinales 4, unos cuartos 8, y así. Con más, o si ya ningún partido la lleva, ese no es el nombre de la ronda: no se nombra ninguna y la crónica dice solo que es una eliminatoria. Así habrían salido los 27 «Semi-finals» de Turquía, y así salen las dos eliminatorias de ascenso que la Serie B de Brasil archiva como «Final» (4 partidos).
- **Y se comprueba.** Una frase solo puede decir «a partido único», «sin partido de vuelta», «se decide hoy», «ida» o «vuelta» cuando el paquete lo dice. «El ganador avanza» y «el perdedor queda eliminado» se rechazan en una ida, salvo que la frase lo niegue o lo deje para la vuelta («nada se decide hoy», «el perdedor queda eliminado tras la vuelta»). Una frase solo puede nombrar la ronda del partido o la siguiente («se juegan el pase a la final», en una semifinal); cualquier otra se rechaza. De una final no avanza nadie: «el ganador avanza» se rechaza ahí.
- **Cómo se decide una eliminatoria no es una cantidad.** «A doble partido» es «two-legged» y «partido de ida» es «the first leg of two»: un «dos» en un idioma y ninguno en el otro. En un partido de una eliminatoria a dos partidos, ese «dos» puede faltar en uno de los idiomas; cualquier otra diferencia de números entre el español y el inglés se sigue rechazando.
- **No se juzga** lo que cuenta una noticia citada (lo dice su fuente), ni el cara a cara cuando cuenta partidos («el único precedente»), ni una ronda a la que el código no le ha puesto nombre («Play Offs», «Play-in Final»).

### IA-346 · Quién recibe hoy

- Una frase con un verbo de hoy entre los nombres de los dos equipos («recibe a», «visita a», «hosts», «visits», «is at home to») se compara con el local del partido. Si pone de anfitrión al visitante, se rechaza y el modelo recibe el motivo: quién juega hoy en casa y, en una vuelta, que la ida se jugó en el otro campo.
- No se juzga en campo neutral, ni cuando la frase cuenta otro partido («en la ida, Colón recibe a Atenas», «recibió», «hosted»).
- Y un arreglo del control de la ida (IA-339): «Atenas recibe a Colón en casa tras ganar Colón la ida en su campo» ya no se rechaza. Lo que va antes de «tras» o «after» es el campo de hoy, no el de la ida.

### IA-345 · «R1» no es un medio

- Una frase que nombra «R1», «R2»… se rechaza, salvo que una noticia del partido venga de verdad de un medio que se llame así (r7.com).
- Al modelo se le dice que esa etiqueta es una nota interna: que nombre el medio de la noticia o la cuente sin medio.
- **Queda pendiente el origen:** que la investigación no escriba la etiqueta en la afirmación. Es del extractor de noticias y va en su propio cambio; mientras tanto, ninguna llega al lector por la crónica.

### IA-343 · La crónica básica, escrita por el código

Es el tercer nivel que pide el plan: cuando un partido no tiene crónica del modelo, lo que dicen sus datos, dicho en claro. La escribe el código con una frase fija por dato, en español y en inglés, sin modelo y sin coste:

> «Seoul E-Land FC recibe a Gwangju FC en la ida de la final de K League 1.»
>
> «Club Nacional y Juventud se enfrentan en la final de Copa Uruguay, a partido único.»
>
> «Leicester está a 1 punto de la zona de ascenso y juega por el ascenso. Leicester suma 4 victorias, 1 empate y 1 derrota en sus últimos 6 partidos. Su último partido fue una victoria 5-0 como visitante ante Dover. En casa, Leicester tiene 3 victorias y 1 empate en 4 partidos.»
>
> «En sus últimos 4 enfrentamientos hubo 2 victorias de Leicester y 2 empates. El más reciente, hace 8 meses en el campo de Sheffield Wednesday, terminó en empate 1-1.»

- **Qué cuenta:** quién juega, en qué competición y ronda y cómo se decide; de cada equipo, qué se juega en la tabla (solo zonas y distancias de hasta 9 puntos), sus últimos resultados, su último partido, su registro en el campo de hoy, una racha de tres o más, quién es baja (solo las bajas seguras, hasta tres nombres) y su goleador; el cara a cara y el último enfrentamiento con su anfitrión. En una vuelta, la ida y la frase del código sobre lo que vale cada resultado.
- **Qué no cuenta:** noticias, causas, pronósticos ni adjetivos. Un dato sin nada claro que decir se deja fuera.
- **Pasa los mismos controles que el modelo.** Cada frase se comprueba como una respuesta del modelo; la que no pasa se quita en los dos idiomas, y si un equipo se queda sin frases no hay crónica básica. Así una plantilla que algún día diga lo que el dato no dice la paran las mismas pruebas.
- **Un amistoso se cuenta como amistoso** («X y Y juegan un amistoso»), sin competición ni anfitrión.
- **En una final o una semifinal que no es ida ni vuelta no dice quién recibe** («se enfrentan»): pueden jugarse en un campo que no es de ninguno, y la historia solo marca campo neutral cuando el catálogo lo sabe. La final de la Copa Uruguay (Nacional–Juventud) se jugó en el Centenario y no llevaba la marca.
- **Apagada.** Interruptor `FBI_USER_NARRATIVE_BASIC`: `off` (como queda), `shadow` (se escribe y solo se ve en la vista previa de la consola) u `on` (el lector la ve cuando no hay crónica del modelo para la historia actual; en cuanto la hay, se muestra la del modelo). El contenido dice `level: basic` para que la web pueda distinguirla; el contrato solo gana ese campo.
- **La cobertura (IA-341) la cuenta aparte:** «con crónica» sigue siendo la del modelo; la básica se suma en su propia cifra.

## Comprobado

**Lo que rechazan los controles de la ronda (IA-344), leído entero.** Sobre las 3.230 frases de los 133 partidos de eliminatoria de 21 días: 35 frases en español y 34 en inglés, de 33 partidos. Las leí todas y todas son falsas. De las 55 entradillas en español que decían «partido único», se rechazan las 9 falsas y pasan las 46 ciertas.

**Repetición de solo lectura de 7 días, frente al código desplegado (#823).** 636 crónicas con la misma huella, 17.168 frases, ningún modelo. La rama rechaza **33 frases más, de 14 crónicas**: 18 de «R1», 6 de «partido único», 3 de nombre de ronda, 2 de marcador invertido y 4 de sede. Leídas las 33: todas falsas o con la etiqueta interna. **Y no deja de rechazar ninguna** de las que el código desplegado rechaza. El control de quién recibe (IA-346) no rechaza ninguna frase de esos 7 días ni de los 21 días de eliminatorias: en lo publicado no he encontrado ese error; sí en el laboratorio. La ventana de 7 días no alcanza a la Copa de Turquía, jugada el 1 y 2-dic; esas crónicas están en la lectura de 21 días.

**Falsas alarmas encontradas y corregidas antes del PR.**
- «The last four» y «the last eight» los tomaba por semifinales y cuartos: en los 21 días eran siempre partidos («unbeaten in its last four», 62 frases). Quitados.
- «A single-match head-to-head», de un cara a cara con un solo partido: el cara a cara cuenta partidos, no rondas, y ya no se juzga ahí.
- «Nada se decide hoy», «el perdedor queda eliminado solo tras la vuelta»: 12 frases ciertas que el primer laboratorio rechazó por contener «se decide hoy».
- «Nobody goes through today», de la ida de una final: 4 frases ciertas rechazadas como «una ronda después de la final».
- «Se juega en dos partidos» / «played over two matches»: la primera versión quitaba el «dos» en un idioma y no en el otro, y rechazaba el par por decir lo mismo. Ahora se juzga el par.
- «A 0-1 defeat for New England away to Philadelphia», de un partido pasado, lo tomaba el control de quién recibe por el partido de hoy.

**La crónica básica sobre partidos reales** (solo lectura, sin modelo): los 792 partidos jugados en 7 días. **792 de 792 tienen crónica básica y ninguna frase fue rechazada por los controles.** De los 200 partidos sin crónica del modelo, los 200 la tendrían. Leí contra sus datos las plantillas de todas las formas distintas (3.083 frases en español agrupadas por forma), una muestra de crónicas enteras de partidos sin crónica y todas las entradillas de rondas con nombre en los dos idiomas.
- La primera pasada tenía una falsa alarma de un control, no de la plantilla: «La ida, en el campo de Recoleta, la ganó San Luis 3-2» se rechazaba porque el control leía «Recoleta» como ganador. Corregido el control (IA-342).
- Al leer encontré que «X recibe a Y en la final» no se puede afirmar; de ahí la regla de las finales.

**Laboratorios con presupuesto de laboratorio.** LAB_PENDIENTE

**Pruebas.** PRUEBAS_PENDIENTE

## Qué verá el lector

- **Nada nuevo todavía de la crónica básica:** queda apagada. Encenderla es un paso aparte, con muestra para el propietario, aviso a UX/UI y ensayo del kit.
- En las eliminatorias, crónicas que dicen «ida», «vuelta» o «a partido único» solo cuando es así, y que llaman a la ronda por su nombre.
- Las crónicas ya publicadas de partidos por jugar se revisan solas en la primera vuelta del trabajo tras el despliegue (IA-340): la frase que ya no pasa se quita.

## Lo que no hace

- **El nombre que el proveedor da a la ronda se repite tal cual.** En algunas ligas llama «Final» a la eliminatoria de ascenso o de permanencia (Allsvenskan, K League 1, Serie B de Brasil): la crónica dice «la final de K League 1». Para decir qué decide hace falta el reglamento de cada competición (frente 1 del plan). Al modelo se le prohíbe decir que una ronda decide el título, un ascenso o un descenso si un dato de la tabla no lo dice; todavía no hay control que lo compruebe (una frase falsa leída: «define el campeonato», de la liguilla de ascenso de Chile, que cae por decir «a un único encuentro»).
- **Los nombres de las competiciones son los del catálogo:** «de Cup» (copa belga), «de FA Cup» sin artículo en la crónica básica.
- **Quién recibe en una final a partido único** no se comprueba en la crónica del modelo (la básica no lo afirma). En los 21 días leídos no encontré ninguna que lo dijera mal.
- Siguen anotados del lote anterior: la sede de un equipo al que no se nombra, las cuentas de partidos («los dos partidos de esta eliminatoria»), «ninguno ha ganado de local» y lo que pasa con un global igualado. Nuevo: una causa que ningún dato da («llegan con marcadores cercanos, por lo que el cruce se disputa a un único partido»), 4 frases en el corpus como abiertas.
- La marca de campo neutral del catálogo (`fixture_venue_class`) no llega a los modelos ni a la crónica mientras su regla no esté promovida; eso tiene su propia puerta y no lo toco.

## Riesgo y vuelta atrás

- Más frases rechazadas puede dejar alguna crónica más sin aceptar. Lo mide el LAB A/B y lo sigue midiendo IA-341 cada día.
- La crónica básica no escribe nada mientras su interruptor esté en `off`. En `shadow` escribe filas de su propia versión (`user-narrative-v0`) que ningún lector ve.
- No cambia ningún modelo, ninguna regla de picks, ningún interruptor encendido ni el diseño. `narrative.level` es un campo nuevo con valor por defecto.
- Vuelta atrás: revertir el commit; con la básica encendida, volver su interruptor a `off`.
