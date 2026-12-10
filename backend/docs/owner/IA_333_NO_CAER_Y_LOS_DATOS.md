# IA-333 · «Para no caer a la zona de descenso» y «los datos no indican» (10-dic-2026)

**Qué pasó.** Hice un sexto LAB de plazas el 10-dic, con IA-323 a IA-331 desplegados y `FBI_CONTEXT_PLACES=on` solo en ese proceso. Solo había 12 partidos con plaza v6 en las 48 h siguientes: hubo 11 crónicas aceptadas y 1 rechazada, con 28 llamadas y US$ 0,05 del presupuesto de laboratorio. Revisé a mano todas sus frases sobre la tabla. Las formas corregidas antes no reaparecen («Mega Sport ocupa la posición 19, en zona de descenso directo» es cierto). Pero en lo aceptado quedó una frase falsa:

- «Abha recibe a Al Riyadh…, en un duelo entre **dos equipos** de la mitad baja de la tabla **que juegan para no caer a la zona de descenso**» / «two teams … playing to avoid the relegation zone»: el Abha es 18.º y ya está en esa zona.

Y una frase que habla de lo que faltan los datos, no del partido: «Petrojet no tiene una posición de la tabla que se le asocie en los datos disponibles» / «the data available give Petrojet no position in the table». En el quinto LAB pasó lo mismo con «Marine busca la misma plaza desde una posición de la tabla que no se detalla aquí».

**Qué cambia.**

- «no caer / evitar caer / mantenerse fuera de la zona de descenso», «avoid / stay out of the relegation zone» exigen que ningún dato citado ponga en esa zona al equipo del que habla la frase. Si antes aparecen «los dos equipos», «ambos» o «both», la frase habla de todos los equipos citados.
- Una frase que dice que los datos no dan la posición o lo que se juega un equipo («los datos no indican la posición…», «no se detalla aquí», «the facts available do not detail their position») se quita. No se juzgan «una molestia que no se precisa», que es lo que una noticia deja fuera, ni «no hay bajas informadas en los datos disponibles», una cautela honrada sobre las bajas.

**Comprobado.**

- Sobre las frases aceptadas de los seis LAB de plazas: IA-333 quita la frase falsa del sexto LAB y las de «los datos» del quinto y del sexto LAB, en los dos idiomas (6 frases), y ninguna otra.
- Repetición de solo lectura de 7 días, sin llamar a ningún modelo: 620 crónicas de lectores con la misma huella de entrada y 16.782 frases. IA-333 rechaza **12 frases más**:
  - 3 clasificaciones falsas: «Venezia recibe al Sassuolo…, dos equipos que luchan por no caer en la zona de descenso» (y su inglés), con el Venezia 20.º y en zona; «Tamworth ocupa la posición 21 y depende de no caer en la zona de descenso», con el Tamworth en zona;
  - 9 frases que solo dicen que los datos no dan la posición («Los datos disponibles no indican qué se juega cada equipo en la tabla»).
- Una primera versión quitaba también 13 frases de bajas con «en los datos disponibles»; se dejaron, porque son ciertas y prudentes.
- Prueba unitaria `test_keeping_out_of_the_zone_and_what_the_data_do_not_say_ia333`. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo se añaden comprobaciones; una crónica puede llegar con una frase menos. Vuelta atrás: revertir el commit. No cambia la huella de entrada, el prompt ni ningún interruptor.
