# Mis datos de cobro

Lo que ve un lector cuando va a pagar su mes: a nombre de quién, la llave Bre-B y, si la hay, la imagen del QR de Nequi. Los pone y los cambia el dueño, y nadie más.

## Cómo se ponen

1. En tu computador, abre **«Mis datos de cobro»**, en el escritorio.
2. Escribe a nombre de quién sale el pago, tal como aparece en Nequi o en tu banco, y tu llave Bre-B. Si quieres, elige también la imagen del QR.
3. Pulsa **Publicar**.

Los lectores lo ven al momento: nada se reinicia y nadie tiene que desplegar. Te llega un aviso a Telegram cada vez que cambian.

**Tu llave la ve todo el que vaya a pagar.** Si es tu celular, tu cédula o tu correo, también ve eso. Una llave que empieza por @ no dice nada de ti.

## Qué pasa por dentro

| Qué | Cómo |
|---|---|
| **Dónde quedan** | En tu servidor, en `/srv/predigol/payment/pago.json`, con la imagen al lado. Solo los escribe el administrador del servidor |
| **Quién los lee** | La API, y solo leer: la carpeta entra en ella sin permiso para escribir. Ningún otro servicio la ve |
| **Por qué no se cambian en la consola** | Quien entrara en ella, o en la API, mandaría a otra cuenta lo que pagan los lectores. Con tus datos en el servidor no le basta con eso |
| **Si el fichero se estropea** | La página deja de enseñar datos de pago y no deja avisar de un pago. Nunca enseña los de antes ni unos a medias |
| **Si alguien los cambia** | Cada cambio te llega a Telegram, a cualquier hora. Y si alguien tocara el fichero sin pasar por aquí, en cinco minutos te llega «alguien cambió ajustes del servidor a mano: pago.json» |
| **Por dónde pasan** | De tu computador a tu servidor, cifrados. Ni por un chat, ni por el repositorio, ni por un registro |

`FBI_PAYMENT_HOLDER`, `FBI_PAYMENT_BREB_KEY` y `FBI_PAYMENT_QR_FILE`, las tres líneas de antes en `app.env`, solo cuentan mientras ese fichero no exista.

La ventana es `backend/scripts/windows/datos_de_cobro.ps1`. En un PC nuevo que ya entre al servidor, `powershell -ExecutionPolicy Bypass -File datos_de_cobro.ps1 -Instalar` la deja en el escritorio, y `-Probar` habla con el
servidor sin publicar nada.

En el servidor lo hace `predigolctl payment`: mira que los datos tengan sentido, los pone, le pregunta a la API qué enseña y, si no es eso, vuelve a lo de antes. Lo que se publicó cada día queda en
`/srv/predigol/state/payment/`.

## El fichero

```json
{"holder": "Nombre como aparece en el banco", "breb_key": "@llave", "qr": "qr-3f2a.png"}
```

`breb_key` o `qr` pueden ir en `null`, pero no los dos. `qr` es el nombre de una imagen de esa misma carpeta: PNG, JPG o WebP de hasta 2 MB.

## Vuelta atrás

Volver a abrir «Mis datos de cobro» y escribir los de antes.
