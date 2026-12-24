# El resumen de cada mañana en el canal de Telegram (PM-11-10, BE-140)

*Plan Maestro PM, tarea PM-11-10 (OP-51). 24-dic-2026. Nace apagado: `FBI_CHANNEL_DAILY`.*

Cada mañana, entre las 8:00 y las 12:00 de Bogotá, el canal recibe **un** mensaje con los partidos de hoy, a la hora de Colombia, y
los resultados de ayer. Nunca lleva una cuota, un pick ni una probabilidad: el código que lo escribe solo lee partidos, equipos,
competiciones y resultados, y una prueba lo comprueba en cada cambio. Los viernes añade la frase de juego responsable de la página.

## Cómo se ve

El mensaje de hoy, hecho con los partidos reales del servidor (17 hoy, 36 ayer; aquí, recortado):

```text
PrediGol · jueves 24 de diciembre

HOY JUEGAN (hora de Colombia)

Premier League (Egipto)
• 10:00 a. m. · Al Ittihad – ZED FC
• 1:00 p. m. · Petrojet – Modern Sport FC
• 1:00 p. m. · Ceramica Cleopatra – Al Ahly

Copa de Turquía
• 9:00 a. m. · Göztepe – Çorum FK
…

ASÍ TERMINÓ AYER

Copa de Turquía
• Galatasaray 7-0 Muş Sport Klübü
…

Y 16 partidos más de ayer en predigolai.com.

Alineaciones, tablas y resultados en predigolai.com.
```

- **Orden:** primero tus prioridades (`config/coverage/prioridad_editorial.yaml`: Colombia, internacionales, países prioritarios) y,
  dentro de ellas, las ligas que PrediGol sugiere en Colombia y la primera división antes que la segunda.
- **Largo:** como mucho 30 partidos de hoy, 20 de ayer y 10 de una misma competición. Lo que no cabe se cuenta («Y 106 partidos más hoy»).
- **Hora, estado y penales:** un aplazado se dice «aplazado»; uno de madrugada ya terminado, con su resultado.

## Lo que te toca (cinco minutos, con el teléfono)

El criterio de la tarea es **siete días de envíos correctos en un canal privado de prueba**. Nadie más lo ve.

1. En Telegram: **Nuevo canal** → nombre «PrediGol prueba» → tipo **privado**.
2. En el canal: **Administradores** → **Añadir** → el bot de PrediGol, el que ya te manda los avisos → solo con permiso para **publicar mensajes**.
3. Escribe cualquier mensaje en el canal y dile a la sesión: «canal creado». La sesión lee el número del canal con el bot, lo guarda en
   el servidor y no te pide ninguna clave.

## Cómo se enciende

En una ventana anunciada, con copia previa: el número del canal en `FBI_TELEGRAM_CHANNEL_ID` y `predigolctl switch set FBI_CHANNEL_DAILY=1`.
Se reinicia el worker. Antes de encenderlo, el mensaje de ese día se puede ver sin enviarlo:

```text
docker exec predigol-worker python -m fbi.notify.channel_daily
```

`FBI_TELEGRAM_CHANNEL_ID` es también el canal de tus comunicados (UX-022): mientras dure la prueba, un comunicado que marques para Telegram
iría al canal privado.

## Cómo se sabe que salió

Cada pasada deja su fila en el libro de trabajos (`raw.ingestion_runs`, trabajo `channel_daily`). La que envió cuenta 1; las demás dicen «ya
enviado hoy». Si Telegram no contesta, se vuelve a intentar a los diez minutos, hasta el mediodía. Tres fallos seguidos te llegan como aviso.

```sql
SELECT started_at, status, rows_written, last_error FROM raw.ingestion_runs WHERE job_name = 'channel_daily' AND (rows_written > 0 OR errors > 0) ORDER BY id;
```

Cuesta una lectura al día de unos 30 ms y un mensaje. No pide nada a API-Football ni a ningún modelo.

## Para abrirlo al público, más adelante

Con la prueba hecha, faltan dos cosas tuyas: el canal oficial y tu sí a publicar fuera de la página datos que vienen del proveedor (DM-12,
capa pública). Hasta entonces, el canal es el de prueba.

## Vuelta atrás

`predigolctl switch off FBI_CHANNEL_DAILY`: el worker deja de programar el envío. No hay migración ni datos que deshacer.
