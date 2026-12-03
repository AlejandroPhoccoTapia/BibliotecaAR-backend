# Prueba de estrés hasta la primera solicitud fallida (3 de diciembre de 2026)

## Pregunta de la prueba

¿En qué nivel de concurrencia empiezan a fallar las consultas de un capítulo publicado en el despliegue actual? Se probó `GET /api/unity/scenes/<qr>/` en el backend de Render. La ruta entrega los datos que la aplicación móvil solicita después de leer un QR. Esta prueba es independiente de la [rampa anterior basada en latencia](pruebas-estres-despliegue-2026-12-03.md).

## Procedimiento

- Dato: capítulo publicado con QR `dsafsa-scene-60873d899f`. Se comprobó HTTP 200 y el QR correcto antes de empezar.
- Generador: equipo Windows con Python 3.11.9 y 16 procesadores lógicos, conectado al despliegue a través de Internet.
- Clientes: una conexión HTTPS persistente por cliente virtual, con solicitudes consecutivas de solo lectura y sin pausas programadas.
- Primera rampa: 20, 40, 60, 80 y 100 clientes; 12 segundos programados por nivel.
- Continuación: 125, 150, 175 y 200 clientes previstos; 10 segundos programados por nivel. La continuación terminó en 150 al aparecer errores.
- Éxito: HTTP 200, JSON válido y presencia del campo `qr_code`. El generador usó **8 segundos de tiempo de espera por solicitud**.
- Parada: al terminar el primer nivel con cualquier solicitud fallida, o inmediatamente ante HTTP 429/5xx. No se usó un umbral p95 para detener esta rampa.

Cada nivel terminó después de que concluyeron las solicitudes iniciadas, por lo que la duración real fue mayor que los 10 o 12 segundos programados. No se crearon usuarios, no se actualizaron datos y no se descargaron archivos multimedia.

## Resultados

| Clientes | Solicitudes | HTTP 200 | Timeouts de 8 s | Error (%) | p95 (ms) | Consultas correctas/s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 224 | 224 | 0 | 0,00 | 1355,87 | 17,15 |
| 40 | 249 | 249 | 0 | 0,00 | 2295,23 | 17,52 |
| 60 | 260 | 260 | 0 | 0,00 | 3950,62 | 17,00 |
| 80 | 287 | 287 | 0 | 0,00 | 4837,22 | 17,13 |
| 100 | 308 | 308 | 0 | 0,00 | 5640,85 | 17,58 |
| 125 | 287 | 287 | 0 | 0,00 | 7606,04 | 16,80 |
| 150 | 329 | 139 | **190** | **57,75** | 8123,79 | **7,69** |

En las dos rampas se completaron **1944 intentos: 1754 respuestas correctas y 190 timeouts**. El último nivel sin fallas fue 125 clientes. El primer nivel con fallas fue 150 clientes: 190 de 329 solicitudes agotaron los ocho segundos. Ninguna respuesta fue HTTP 429 o 5xx. Después de la prueba, una nueva consulta devolvió HTTP 200 y el QR correcto.

El caudal de consultas correctas permaneció cerca de 17 por segundo de 20 a 125 clientes, mientras la latencia aumentaba. A 150 clientes, los timeouts redujeron el caudal correcto observado a 7,69 por segundo. Por tanto, **entre 125 y 150 clientes se cruzó el límite de espera de ocho segundos de este generador**, en las condiciones y el momento del ensayo. No se observó una caída del servidor ni se determinó un máximo absoluto de usuarios.

## Figura para el artículo

![Progresión de la latencia y aparición de timeouts](evidencias-pruebas-2026-12-03/figura-estres-progresion.png)

**Pie sugerido:** Fig. 4. Evolución de la consulta de capítulos durante la prueba de estrés. (a) Latencia p95 en los niveles sin solicitudes fallidas; no se traza el nivel de 150 clientes porque su medición incluye los timeouts del generador. (b) Porcentaje de solicitudes que agotaron el plazo de ocho segundos: 0 % hasta 125 clientes y 57,75 % con 150. Fuente: elaboración propia.

La figura mide **86 × 100 mm** para una sola columna de un artículo de dos columnas. Insertar el [PNG a 600 ppp](evidencias-pruebas-2026-12-03/figura-estres-progresion.png) sin ampliarlo, o el [PDF vectorial](evidencias-pruebas-2026-12-03/figura-estres-progresion.pdf) si el editor lo admite. Si falta espacio, sustituir la tabla de dos filas del artículo por esta figura y conservar en el texto los recuentos exactos de 125 y 150 clientes.

## Límite importante

El timeout de ocho segundos pertenece al generador de carga. La solicitud de escena en `ARSceneController.cs` usa un tiempo de espera configurado de **75 segundos** por defecto. Por eso, los 190 timeouts demuestran fallas para el cliente de prueba de ocho segundos, **no** que la aplicación Unity hubiera fallado del mismo modo. La carga tampoco incluyó descarga de GLB o audio, autenticación, escrituras de progreso ni seguimiento AR. Los tiempos incluyen Internet y no identifican por sí solos el componente saturado. Para estimar la capacidad de uso real hacen falta tráfico representativo, más repeticiones y métricas internas de Render y PostgreSQL.

## Texto breve para el artículo

**Método.** Se ejecutó una prueba de estrés incremental sobre la consulta pública de un capítulo en el sistema desplegado. Un generador externo mantuvo conexiones HTTPS persistentes y emitió solicitudes consecutivas con 20, 40, 60, 80, 100, 125 y 150 clientes virtuales. Cada respuesta debía ser HTTP 200 y contener el JSON esperado. Se fijó un timeout de ocho segundos por solicitud y la rampa se detuvo en el primer nivel con errores.

**Resultados.** Entre 20 y 125 clientes se completaron todas las solicitudes; el caudal de respuestas correctas se mantuvo cerca de 17 por segundo y la latencia p95 aumentó de 1355,87 a 7606,04 ms. Con 150 clientes, 190 de 329 solicitudes (57,75 %) agotaron el timeout; 139 respondieron HTTP 200. El servicio volvió a responder HTTP 200 después de la prueba.

**Referencia a la figura.** La Fig. 4 muestra que la latencia aumentó progresivamente antes de que aparecieran fallas: la tasa de timeouts fue 0 % hasta 125 clientes y alcanzó 57,75 % con 150.

**Alcance.** El primer nivel con fallas para un timeout de ocho segundos fue 150 clientes; el último nivel sin fallas fue 125. Estos valores describen una sola ruta y un cliente de prueba, no la capacidad máxima de toda la plataforma ni el comportamiento de Unity, cuyo timeout de escena es mayor.

## Evidencia y reproducción

- [JSON de 20 a 100 clientes](evidencias-pruebas-2026-12-03/estres-api-render-hasta-fallo.json).
- [JSON de 125 a 150 clientes](evidencias-pruebas-2026-12-03/estres-api-render-hasta-fallo-continuacion.json).
- [Figura en PDF vectorial](evidencias-pruebas-2026-12-03/figura-estres-progresion.pdf) y [PNG a 600 ppp](evidencias-pruebas-2026-12-03/figura-estres-progresion.png).
- [Generador de carga](../../scripts/stress_api.py).
- [Generador de la figura](../../scripts/plot_stress_breakpoint.py).

Los comandos ejecutados desde la raíz del repositorio fueron:

```powershell
python scripts/stress_api.py --base-url https://bibliotecaar-backend.onrender.com --qr-code dsafsa-scene-60873d899f --allow-remote --users 20,40,60,80,100 --duration 12 --stop-p95-ms 100000 --stop-error-pct 0 --output docs/tesis/evidencias-pruebas-2026-12-03/estres-api-render-hasta-fallo.json
python scripts/stress_api.py --base-url https://bibliotecaar-backend.onrender.com --qr-code dsafsa-scene-60873d899f --allow-remote --users 125,150,175,200 --duration 10 --stop-p95-ms 100000 --stop-error-pct 0 --output docs/tesis/evidencias-pruebas-2026-12-03/estres-api-render-hasta-fallo-continuacion.json
```

No repetir contra producción durante una actividad de usuarios. Para comparar cambios de infraestructura, ejecutar la misma rampa en un despliegue de ensayo.
