# IA-416 · Los goles esperados, con los partidos de los que salen

*Intelligence, 16-dic-2026. Sale de una de las cifras «por comprobar contra la base» de la muestra v4 del laboratorio del 16-dic (`claude/MUESTRA_CRONICA_V4_LAB_20261216.md`). Cambia un dato de la lectura, así que vale para la crónica de lectores (v3), la v4 y la lectura que ve la web.*

## Qué pasaba

La muestra decía de Inter Kashi «2,18 goles esperados a favor y 0,63 en contra», con 0,67 goles marcados y 2,83 encajados por partido. Parecían cambiados. Comprobado en la base:

- De sus últimos 10 partidos, solo **uno** tiene goles esperados: el 0-0 en el campo del SC Delhi del 17-may-2026. Los 8 de esta temporada de la Superliga india no los tienen.
- El expediente del equipo hace la media con los partidos que tienen el dato, y el dato de la lectura decía que eran «en 10 partidos con estadísticas»: contaba los partidos con cualquier estadística.
- Así que la crónica podía decir «en sus últimos diez partidos» de un solo partido de mayo.

**Medido en producción, solo lectura:**

- **Próximas 48 horas:** de los 140 equipos con ese dato, 89 decían un número de partidos que no era el suyo, y 11 salían de uno o dos partidos.
- **14 días de crónicas de lectores** (1.940): 691 hablan de goles esperados. 94 frases los daban de uno o dos partidos («Sus goles esperados son 1,58 a favor y 2,04 en contra por partido en sus últimos diez partidos con estadísticas», de dos), y unas 1.500 decían un número de partidos que no era el de los partidos con el dato.

## Qué hace

- **El número de partidos es el de los partidos con goles esperados** (`n_xg`, que el paquete ya cuenta sobre los mismos diez partidos).
- **El dato solo se da con 3 partidos con goles esperados o más** (el mínimo de C-13 para una cifra de equipo) **y que sean al menos la mitad** de sus partidos con estadísticas. La media de unos pocos partidos viejos no es el equipo de ahora.
- La glosa que recibe el modelo no cambia.

## Despliegue

Sin interruptor ni migración. El paquete no cambia: la lectura lee dos números que ya guardaba.

- Las crónicas a la vista se repasan en la siguiente vuelta del trabajo, sin modelo: la frase de goles esperados con un número de partidos que ya no está en el dato se quita (rescate de IA-264).
- En los partidos en que cambia el dato, la historia cambia, y el trabajo pedirá una crónica nueva en su turno. En 48 horas, unos 60 partidos: unos US$ 0,25 del presupuesto de lectores.
- Para UX: el dato `xg` de la lectura no cambia de forma. Su `n` pasa a ser el de los partidos con goles esperados, y en algunos partidos el dato deja de salir.
