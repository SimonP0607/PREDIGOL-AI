# IA-301 · Crónica v4 tras la muestra preparada para el dueño (6-dic-2026)

Antes de enviar al dueño la muestra de seis crónicas v4, la revisé y encontré cinco defectos de lectura que las comprobaciones automáticas no veían (`claude/MUESTRA_CRONICA_V4_PARA_EL_DUENO_20261206.md`). El primero, la distancia a una zona del mismo tipo, también lo tenía la v3 y lo corrige IA-300. IA-301 trata los otros:

| Defecto | Ejemplo | Qué hace IA-301 |
| --- | --- | --- |
| Decimales con punto en español | «2.17 goles» | Las frases en español se normalizan a coma («2,17») antes de comprobarlas. «1.000» (tres cifras) no cambia. El inglés conserva el punto |
| Frases sobre los datos y no sobre el partido | «no aparecen en el registro de sede que se muestra», «la racha más larga de los datos disponibles» | Una comprobación nueva quita la frase. La instrucción pide contar fútbol y dejar fuera lo que no se tiene |
| Sujeto perdido | «Lleva siete partidos sin ganar» tras quitar la frase anterior | La instrucción pide que cada frase de la forma nombre a su equipo o empiece por «su» justo después de nombrarlo |
| Orden de los resultados | «antes empató… y después ganó…» | La instrucción pide ir del último resultado hacia atrás y nunca usar «después» para uno anterior |

**Lo que se probó y se descartó.** Se probó una comprobación que exigía nombrar al equipo en cada frase de la forma. En 20 partidos reales (LAB) quitó frases correctas, como «Su máximo goleador es…» o «Sus goles esperados son…», así que no se incluye. El sujeto perdido al quitar una frase queda pendiente para el paso de salvado (próximo código).

**Medido (LAB, presupuesto de investigación, 50 partidos reales con esta rama):**

- **Aceptación:** 94 % (28 crónicas sin cambios y 19 salvadas), 3 rechazadas y 0 inválidas, con un coste de US$ 0,142. Con la versión anterior, 92 % y 94 % en otras dos muestras.
- **Llamadas al modelo:** 20 partidos se resolvieron con una sola llamada, frente a 9 y 11 antes.
- **Decimales:** de 161 frases en español de diez crónicas guardadas, ninguna lleva punto decimal y 35 llevan coma. Ninguna usa «después» en la forma.

La v4 sigue sin publicarse hasta que el dueño revise una nueva muestra.
