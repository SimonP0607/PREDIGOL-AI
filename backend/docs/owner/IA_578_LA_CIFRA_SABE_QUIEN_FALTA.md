# IA-578 · La cifra sabe quién falta

Sexto eje del dueño. 26-dic-2026: «las estadísticas de noticias y al final pues la probabilidad». 25-dic-2026, sobre las noticias y el contexto: «su impacto debe evaluarse con datos».

## 1. Qué cambia

Una familia calcula los córners o los tiros con lo que cada equipo viene haciendo, lo haga quien lo haga. Ahora cuenta también con quién juega hoy.

| Cuándo | Qué se sabe | Cómo se mide lo que falta |
|---|---|---|
| Cerca de una hora antes | Las dos alineaciones oficiales | La parte de los minutos y de los tiros de su equipo que venían haciendo los que hoy no están ni en el banquillo y, aparte, los que empiezan sentados |
| Días antes | Los jugadores que el proveedor da de baja («Missing Fixture»; un dudoso no cuenta) | Lo mismo, con esos jugadores. Construido y **sin usar todavía**: ver el punto 2 |

«Lo que venían haciendo» son los últimos 20 partidos del equipo en 150 días. Con menos de seis no se dice nada.

Al equipo sin los que tiraban se le dicen menos tiros y menos córners. Al rival de un equipo sin sus habituales se le dicen más.

## 2. Cuánto mejora

Con las alineaciones oficiales. Medido el 26-dic-2026 encima de lo que ya dice el propio partido (IA-582): milésimas de pérdida logarítmica por partido, más es mejor. «Hacia delante»: aprendido en los primeros seis meses y juzgado en los seis siguientes.

| Cuenta | Partidos | Mejora (error) | Hacia delante (error) | ¿Se usa? |
|---|---|---|---|---|
| Tiros | 16.247 | +7,2 (1,0) | +7,2 (1,5) | Sí |
| Tiros a puerta | 16.262 | +6,8 (1,0) | +6,7 (1,4) | Sí |
| Córners | 16.248 | +3,1 (0,7) | +1,6 (1,1) | Sí |
| Tarjetas | 15.858 | +0,5 (0,3) | +0,4 (0,5) | No |
| Amarillas | 15.858 | +0,5 (0,3) | +0,1 (0,5) | No |
| Faltas | 16.167 | −0,1 (0,3) | +0,8 (0,4) | No |

Con la lista de bajas, un día antes: solo 1.032 partidos tienen la lista guardada a tiempo, y con esos no se puede probar que mejore (córners +2,4, error 2,6; tiros a puerta −0,7, error 2,3; tiros −1,3, error 2,4). Aplicarle los números aprendidos con las alineaciones, a la mitad, apunta en la buena dirección en las tres (+1,9, +2,3 y +2,6; errores 1,1, 1,5 y 1,7), pero ninguna llega al doble de su error. No se usa hasta que pase la prueba; se mide otra vez el 12-ene, con más partidos.

## 3. Cómo se guarda y quién lo lee

- `fbi.familylevel.squad`: qué falta de cada lado y qué hace. Los números y su medición, en `squad.json`, que escribe `scripts/ia_family_squad.py`.
- Se aplica encima de lo que dice el propio partido (IA-582) y se guarda en `family-match-v1`: un modelo para «alineaciones oficiales» y otro para «bajas conocidas».
- El trabajo `family_match` mira cada cinco minutos qué alineaciones han llegado y vuelve a decir solo esos partidos. Los demás, cada tres horas.
- C-14 1.6.0 lleva `who_plays`: con qué se sabe quién juega y desde cuándo.
- Interruptor `FBI_FAMILY_MATCH` (`off`, `shadow`, `on`). Solo base de datos: no gasta proveedor ni modelo de lenguaje.

## 4. Un arreglo que iba dentro

Una línea guardada solo se vuelve a escribir cuando se mueve medio punto. Por eso las líneas de una misma cuenta pueden venir de dos pasadas distintas, y el lector que recompone la cuenta las daba por ilegibles: 62 de 1.776 en producción. Esos partidos se quedaban sin las cifras de cada mitad, sin hándicap y sin par o impar. Ya se leen.

## 5. Límites

- La lista del proveedor dice el 55 % de los minutos que de verdad van a faltar.
- En tarjetas, amarillas y faltas saber quién falta no mejora la cifra: no se usa.
- Los goles y el resultado no lo saben todavía. Medido en 3.018 partidos, con la alineación oficial mejora la del local (+3,3 milésimas, error 1,2) y la del visitante (+2,3, error 1,2). Se mide otra vez el 12-ene, con más partidos.

## 6. Un hombre con dos números: medido, y no se aplica aquí (IA-680, 31-dic-2026)

Quien juega con un número en la alineación oficial y tiene otro en sus cifras cuenta aquí como si faltara. Se probó a contarlo una sola vez, como en lo demás de la página, en los partidos que tenían a uno: primero en los de noviembre y diciembre y después, con la regla para decidir ya escrita, en los de octubre, que nadie había mirado.

| Mejora (milésimas) | Noviembre y diciembre (210 partidos) | Octubre (130) | Todos (340) |
|---|---|---|---|
| Tiros | −3,1 ± 1,6 | −2,0 ± 1,6 | −2,6 ± 1,2 |
| Tiros al arco | −3,6 ± 1,6 | −0,5 ± 1,5 | −2,4 ± 1,1 |
| Córners | −0,2 ± 0,9 | −0,2 ± 1,1 | −0,2 ± 0,7 |

No acierta más en ninguna de las dos muestras, así que la cifra no cambia: sigue mirando el número. En la probabilidad de cada titular sí acierta más, y ahí se aplica (`IA_584_LO_QUE_HACE_CADA_TITULAR.md`).
