# IA-264 · Una crónica rechazada por una frase conserva el resto

Prioridad 7 del encargo del 3-dic-2026 (cobertura desigual de crónicas), primera causa medida.

## Auditoría (producción, crónicas de los 3 días previos al 3-dic)

| Estado | Crónicas |
|---|---:|
| Validadas (`ok`) | 103 (30 %) |
| **Rechazadas por el verificador tras dos intentos** | **231 (68 %)** |
| Respuesta inválida del modelo | 7 (2 %) |

Cada crónica rechazada lo fue, en mediana, por **3 frases** (media 4,1). Motivos más frecuentes (frases, crónicas): más de 4 referencias en una frase (205, 70); un rumor o una contradicción fuera de «riesgos» (171, 57); el inglés dice otros números que el español (111, 91); frase prohibida (79, 29); números que no están en lo que se cita (72, 32); referencias no dadas (68, 29). El verificador hace bien en rechazar esas frases; el problema es que **rechazaba la crónica entera** y el lector se quedaba sin ella, pagada.

## Qué cambia

- **Rescate**: si tras los dos intentos la crónica sigue rechazada, se quitan **solo las frases rechazadas**, cada una en los dos idiomas a la vez, y se guarda el resto si: el rechazo es solo de frases (no estructural: secciones vacías, demasiadas frases, un idioma más largo que el otro); cada sección de la historia conserva al menos una frase; se quita como mucho una de cada tres frases; y lo que queda **vuelve a pasar todas las comprobaciones**. Nada se reescribe: una frase se conserva como se escribió o no se conserva. Lo quitado queda registrado (`taken out (IA-264)`).
- Una frase puede citar hasta **6** hechos (antes 4): más referencias son más respaldo, no menos; la frase sigue teniendo que pasar todo lo demás.
- Sin coste nuevo: no se llama otra vez al modelo.

## Lo que no hace

No relaja ninguna comprobación de contenido: rumores, números, lesiones, causalidad y continente siguen igual. Una crónica que no se puede rescatar sigue rechazada y el lector ve los hechos.

## Pruebas

Una frase rechazada sale en los dos idiomas y queda registrada; una sección que se quedaría vacía o más de un tercio quitado sigue rechazado; un fallo estructural nunca se rescata; seis referencias valen y siete no; con base real, una respuesta con una frase mala dos veces queda guardada y visible sin esa frase.

## Medición tras desplegar

Proporción de crónicas `ok` frente a rechazadas en 24 h y 72 h (antes: 30 % / 68 %), y frases quitadas por crónica rescatada.

## Vuelta atrás

Revertir el PR.
