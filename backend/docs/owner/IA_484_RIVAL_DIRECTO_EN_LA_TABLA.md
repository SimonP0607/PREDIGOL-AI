# IA-484 · La crónica dice cuándo los dos equipos están a uno y otro lado de una zona de la tabla

*Intelligence, 20-dic-2026. Punto 4 de la cola aprobada por el dueño el 18-dic (Plan Maestro, segundo eje, 5.2 «rival directo»).*

## Qué faltaba

La crónica contaba el puesto de cada equipo y su distancia a la zona más cercana, pero nunca que el equipo del otro lado de esa línea era su rival de hoy. «Sassuolo es 17.º, con 1 punto de margen sobre la zona de descenso» y «Parma es 18.º, en zona de descenso» eran dos frases sueltas.

## Qué hace ahora

Cuando un equipo está dentro de una zona (descenso, ascenso, plazas internacionales o clasificación a la siguiente fase), el otro fuera de toda zona, y los separan 3 puntos o menos, el código añade una frase al final de la entradilla:

- «Sassuolo tiene 1 punto más que Parma, que está en zona de descenso.»
- «Brentford, en plazas internacionales, tiene 3 puntos más que Newcastle, que está fuera de ellas.»
- «Levante y Getafe están igualados a puntos: Getafe está en zona de descenso y Levante, fuera de ella.»

La escribe el código con los puntos y la zona de la tabla; al modelo no se le envía ese dato.

## Qué no dice

- No usa «duelo directo» ni «se juegan»: cuenta la tabla como está, no lo que el partido decide. Dos equipos pueden estar a 3 puntos y a varios puestos.
- Nada del líder y el segundo: la crónica ya cuenta la ventaja del líder.
- Nada de dos equipos en la misma zona, ni en dos zonas distintas, ni de una tabla cuyas zonas no están revisadas.
- Nada de «depende de otro partido»: eso solo se puede demostrar en las competiciones con reglamento codificado (12 hoy) y queda para el siguiente trabajo.

## Medido en producción

| Fecha de la lectura | Partidos con los dos equipos en una tabla | Con la frase |
|---|---|---|
| 19-dic (sábado, 5 días) | 336 | 19: 10 de descenso, 4 de ascenso, 4 de siguiente fase, 1 de plazas internacionales |
| 20-dic (6 días, con el código nuevo) | 141 paquetes | 4, las cuatro de descenso |

Las cuatro frases del 20-dic, leídas contra su tabla: ciertas (Getafe–Levante, Lierse–Genk II, Hatta–Dubai United, Kalba–Baniyas).

## Despliegue

Sin migración ni interruptor. Al desplegarse, la crónica de los partidos con este dato gana la frase en la siguiente vuelta del trabajo, sin llamar al modelo.
