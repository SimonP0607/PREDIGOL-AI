# La imagen al compartir un partido (PM-14-09)

*Plan Maestro PM, tarea PM-14-09 (OP-49; DM-12). Piloto del 24-dic-2026 a las 08:40 UTC; construida ese mismo día, con el sí del dueño de las
16:33. Código: BE-146 (#1090, el servidor) y FE-013 (#1092, la página). Interruptor: `FBI_SHARE_CARD`, encendido desde el 25-dic a las 11:47 UTC,
con el sí del dueño a la muestra. Sus siete días acaban el 1-ene-2027.*

Al mandar por WhatsApp el enlace de un partido salía solo «Partidos · PrediGol». Con esto sale una imagen con los dos equipos, la competición, el
día y la hora de Colombia, o cómo acabó. Nada más: **sin escudos de terceros** (cada equipo va con las tres letras y el color que la página ya dibuja
cuando falta el suyo), **sin cuotas, sin picks y sin nada del lector**.

## Cómo quedó hecha

| Pieza | Qué hace |
|---|---|
| `GET /api/v1/share/matches/{id}.png` | La imagen, 1200 × 630, unos 160 KB |
| `GET /api/v1/share/matches/{id}` | Lo mismo en palabras: título, descripción y dirección de la imagen |
| La cabecera de la página de un partido | A quien la pide **sin sesión**, que es quien dibuja la vista previa, le da ese título y esa imagen. Un lector con sesión no espera nada |
| El botón «Compartir» | En un teléfono abre la hoja del sistema; con ratón copia el enlace. El enlace es el del partido, sin la pestaña ni el pick |

- **Son dos rutas públicas**, las únicas de los partidos: quien tenga el enlace ve lo que dice la imagen y nada más de la página. Llevan `noindex`;
  `robots.txt` abre solo `/api/v1/share/`, porque los robots que dibujan la vista previa lo miran.
- **Límites:** 60 peticiones por cliente en cinco minutos (después, 429), dos dibujos a la vez (después, 503) y 128 imágenes guardadas en memoria.
- **Un partido en juego enseña su hora,** no el marcador: la imagen se queda en el chat y un 1-0 del minuto 20 sería mentira media hora después.
- La dirección de la imagen cambia cuando cambia lo que dice (`?v=`), para que un chat no enseñe la de antes.

## Lo medido

| Cómo se dibuja | CPU por imagen | Memoria | ¿Se usa? |
|---|---|---|---|
| `satori` + `resvg-js`, en la web (lo que preveía la ficha) | 152 ms | 602 MiB | No: el contenedor de la web tiene 512 |
| Plantilla SVG + `resvg-js`, en la web (el piloto) | 26 ms | 102 MiB | No: es una biblioteca nueva para un solo dibujo |
| Pillow, en el servidor | — | — | No: su versión 13.0.0 tenía un aviso de seguridad sin arreglo (CVE-2026-137940) |
| **`numpy`, en el servidor** | **de 36 a 47 ms** | **73 MiB con `numpy`, que ya estaba** | **Sí: ninguna biblioteca nueva** |

Las letras (Archivo, licencia OFL) van ya dibujadas en un fichero de 270 KB, `backend/src/fbi/share/letters`, con su licencia al lado.

## Encenderla y apagarla

1. `FBI_SHARE_CARD=1` en `app.env`, con el kit de PM-15-03 (v10 o posterior) y sus cuatro comprobaciones. La lee solo la API.
2. Comprobar sin sesión: `curl -s -A WhatsApp https://predigolai.com/matches/ID | grep og:` y la imagen que diga `og:image`.
3. Vuelta atrás: `FBI_SHARE_CARD=0`. Las rutas contestan 404, la cabecera queda como antes y el botón desaparece.
