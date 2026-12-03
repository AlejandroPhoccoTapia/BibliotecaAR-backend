# Prueba de estrés incremental del despliegue (3 de diciembre de 2026)

Esta primera rampa terminó por el criterio de latencia, sin solicitudes fallidas. La [continuación hasta la primera solicitud fallida](prueba-estres-hasta-fallo-2026-12-03.md) documenta el ensayo de 20 a 150 clientes y sus timeouts.

## Objetivo y alcance

Se midió la consulta pública `GET /api/unity/scenes/<qr>/` del backend desplegado en Render. La aplicación móvil usa esta ruta para obtener un capítulo después de leer su QR. La prueba buscó el primer nivel de concurrencia en el que la latencia dejara de cumplir el criterio operativo del ensayo. No se realizaron escrituras ni se descargaron archivos multimedia.

## Método

- Generador: equipo Windows con Python 3.11.9 y 16 procesadores lógicos, conectado al servicio a través de Internet.
- Dato: un capítulo publicado, identificado por el QR `dsafsa-scene-60873d899f` que aparece en la captura `docs/tesis/capturas-interfaces/IU-05d-capitulo-pdf-qr.jpg`.
- Carga: rampa de 1, 5, 10, 15 y, si el criterio seguía cumpliéndose, 20 clientes virtuales; 15 segundos por nivel. Cada cliente reutilizó una conexión HTTPS y envió solicitudes consecutivas, sin pausas programadas.
- Validación: cada respuesta debía tener estado HTTP 200, JSON válido y el campo `qr_code`.
- Indicadores: solicitudes correctas por segundo, errores y latencias p50, p95 y p99, medidas desde el generador.
- Parada: al finalizar un nivel con p95 superior a 1000 ms o más de 1 % de errores; inmediata ante HTTP 429 o 5xx. El umbral de 1000 ms es un criterio operativo elegido para comparar niveles, no un requisito formal del sistema.

Se comprobó que la ruta respondía HTTP 200 antes y después de la rampa. La ejecución comenzó a las 19:00:58 UTC del 3 de diciembre de 2026 (14:00:58 en Perú). El archivo JSON conserva las métricas y los estados HTTP agregados de cada nivel.

## Resultados observados

| Clientes simultáneos | Solicitudes | Correctas | Errores | Caudal (solicitudes/s) | p50 (ms) | p95 (ms) | p99 (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 59 | 59 | 0 | 3,92 | 246,30 | 280,29 | 561,18 |
| 5 | 263 | 263 | 0 | 17,24 | 277,63 | 379,08 | 545,65 |
| 10 | 272 | 272 | 0 | 17,53 | 555,80 | 634,23 | 790,91 |
| 15 | 259 | 259 | 0 | 16,41 | 830,40 | 1607,35 | 1620,57 |

**Total: 853 solicitudes, todas correctas y con HTTP 200.** La etapa de 15 clientes superó el criterio p95 de 1000 ms y detuvo la rampa. No se ejecutó la etapa de 20 clientes. Entre 10 y 15 clientes, el caudal dejó de crecer mientras la latencia p95 pasó de 634,23 a 1607,35 ms. Así, con el criterio de este ensayo, 10 clientes cumplieron y 15 no. No se observó una caída ni se determinó un máximo absoluto de usuarios.

La prueba previa del 27 de noviembre, con tres repeticiones, también registró un caudal casi constante y latencia creciente al aumentar la concurrencia. Sus 3340 solicitudes pertenecen a **otra ejecución** y no deben sumarse a las 853 de esta prueba.

## Límites de interpretación

Se ensayó una sola ruta, un solo capítulo y una rampa de corta duración, sin operaciones autenticadas, escrituras de progreso ni descarga concurrente de audio o modelos GLB. Los tiempos incluyen red y servicio, por lo que no identifican por sí solos el componente que causa la degradación. Los clientes virtuales emitieron consultas sin tiempo de espera: representan una carga intensa, no el ritmo habitual de lectura de una persona. Esta ejecución se realizó una sola vez; para dimensionar capacidad conviene repetirla y medir recursos del servidor.

## Texto breve para el artículo

**Evaluación.** Se ejecutó una prueba de estrés incremental sobre la consulta HTTPS de un capítulo publicado en la API desplegada. Un generador externo simuló 1, 5, 10 y 15 clientes simultáneos durante 15 segundos por nivel, con conexiones persistentes y solicitudes consecutivas. Se verificaron el estado HTTP y el contenido JSON de cada respuesta. La rampa debía detenerse al superar una latencia p95 de 1000 ms, una tasa de errores de 1 %, o al recibir HTTP 429/5xx.

**Resultados.** Se completaron 853 consultas sin errores. El caudal fue de 17,53 solicitudes/s con 10 clientes y 16,41 con 15, mientras la latencia p95 aumentó de 634,23 a 1607,35 ms. Por ello, la prueba terminó después del nivel de 15 clientes. El servicio continuó respondiendo HTTP 200 tras la ejecución.

**Discusión.** Bajo el criterio elegido, 10 clientes cumplieron y 15 no; esto señala degradación de la ruta ensayada, sin establecer el límite de usuarios de toda la plataforma. La medición abarca el recorrido por Internet y no incluye descargas multimedia, operaciones autenticadas ni la visualización AR.

## Evidencia y reproducción

- Resultados JSON: [estres-api-render.json](evidencias-pruebas-2026-12-03/estres-api-render.json).
- Generador: [`scripts/stress_api.py`](../../scripts/stress_api.py).

Desde la raíz del repositorio, con Python 3.11 o posterior:

```powershell
python scripts/stress_api.py --base-url https://bibliotecaar-backend.onrender.com --qr-code dsafsa-scene-60873d899f --allow-remote --users 1,5,10,15,20 --duration 15 --stop-p95-ms 1000 --stop-error-pct 1 --output docs/tesis/evidencias-pruebas-2026-12-03/estres-api-render-repeticion.json
```

Antes de repetir la rampa, verificar que el capítulo siga publicado y que no haya una actividad de usuarios que pueda verse afectada.
