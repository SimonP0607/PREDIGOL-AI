# IA-328 · «Salir del descenso», «marca la zona de descenso» y «la primera plaza fuera» (8-dic-2026)

**Qué pasó.** Hice un tercer LAB de plazas, ya con IA-323 a IA-327 desplegados y `FBI_CONTEXT_PLACES=on` solo en ese proceso. Fueron 30 partidos y 29 crónicas aceptadas, y revisé a mano todas sus frases sobre la tabla. Encontré cuatro frases malas en lo aceptado:

- «El local está a 6 puntos de la zona de descenso, por lo que **juega para salir del descenso**»: está 6 puntos por encima.
- «El Folkestone Invicta **marca la zona de descenso** a 8 puntos de distancia por arriba»: está 8 puntos por encima. Ya había pasado en la cuarta muestra v4: «Mumbai City marca la zona de descenso».
- «West Ham ocupa **la primera plaza fuera** de la zona de playoff, a 1 punto».
- «Buxton está en **el puesto que deja fuera** de la zona de promoción, a 5 puntos».

Las dos últimas dan un puesto que ningún dato da: entre un equipo y la zona puede haber otros.

**Qué cambia.**

- «salir / escapar / huir del descenso» y «marca la zona (el puesto, la línea) de descenso» exigen, como «salir de la zona de descenso» (IA-315), un equipo que un dato citado ponga en esa zona.
- «marca un puesto de playoff» se lee como «ocupa» en las comprobaciones de plazas de IA-323.
- «la primera (última) plaza fuera de…», «el puesto que deja fuera…» y «the first place outside…» se tratan como un puesto sin dato y la frase se quita.

**Comprobado.**

- Hice una repetición de solo lectura de 7 días, sin llamar a ningún modelo: 481 crónicas de lectores con la misma huella de entrada y 12.994 frases.
- IA-328 rechaza 2 frases más que el código desplegado, y las 2 son falsas:
  - «Çorum FK lucha por salir del descenso»;
  - «Kolos Kovalivka está a 4 puntos de la zona de descenso… su objetivo es salir del descenso».
- Con el interruptor en sombra no aparecen ni «marca la zona de descenso» ni «la primera plaza fuera».
- Prueba unitaria `test_out_of_relegation_marking_a_zone_and_the_first_place_outside_ia328`. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo se añaden lecturas a comprobaciones que ya existen.

- Hay un límite conocido. Si una noticia del partido cita al medio «Marca», la palabra «marca» se quita de la frase como nombre antes de comprobarla, igual que cualquier nombre (IA-321). En ese caso «marca la zona de descenso» no se lee.
- Vuelta atrás: revertir el commit. `FBI_CONTEXT_PLACES` sigue en sombra.
