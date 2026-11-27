# Prueba de carga del sistema desplegado (27 de noviembre de 2026)

## Propósito y criterio

Se evaluó la consulta pública que realiza la aplicación móvil después de leer el QR de un capítulo publicado: `GET /api/unity/scenes/<qr>/`. El propósito fue identificar el intervalo en el que la concurrencia deja de aumentar el caudal y empieza a elevar notablemente la espera. No se buscó provocar una caída.

Como criterio operativo **definido para este ensayo**, se fijó una latencia p95 de hasta 1000 ms y una tasa de errores de hasta 1 %. La rampa se detuvo después de la etapa que superó uno de esos valores. Un HTTP 429 o 5xx la interrumpía durante la etapa. El umbral de 1000 ms es una regla de comparación para esta prueba, no un requisito formal previo ni una garantía de experiencia en Android.

## Entorno y procedimiento

- Fecha: 27 de noviembre de 2026.
- Generador: equipo Windows 11 con Python 3.12.14; 16 procesadores lógicos. Las solicitudes salieron desde la red del equipo de prueba hacia Internet.
- Sistema: frontend publicado en Vercel; backend Django/Gunicorn en Render; capítulo publicado y archivos multimedia alojados en Supabase Storage. La configuración del backend usa PostgreSQL mediante `DATABASE_URL`; el ensayo no midió por separado la base de datos ni confirmó desde el panel el plan efectivo de Render.
- Dato de prueba: un único QR de un capítulo publicado visible en una captura previa del panel docente. En cada respuesta se comprobó HTTP 200, JSON válido y la presencia del campo `qr_code`. No se incluyeron credenciales ni se modificaron datos.
- Carga: clientes virtuales con una conexión HTTPS persistente cada uno, sin tiempo de espera entre consultas. Etapas de 20 segundos con 1, 5, 10 y 20 clientes, repetidas tres veces de forma secuencial. En la primera ejecución se añadió una etapa exploratoria de 2 clientes.
- Indicadores: consultas correctas por segundo; número de respuestas correctas y fallidas; latencia p50, p95 y p99 de cada etapa. Se registró el tiempo completo de cada petición HTTP desde el generador.
- La primera solicitud de comprobación precedió cada rampa para validar el QR y despertar el servicio. Las tres repeticiones se ejecutaron una tras otra en una misma sesión, sin reiniciar Render ni vaciar cachés.

El generador reutilizó la conexión por cliente virtual. Al cierre de cada nivel evaluó el umbral p95 y de errores. La etapa de 20 clientes se completó y luego terminó la rampa; no se probó un nivel superior.

## Comprobación del despliegue

La verificación de solo lectura obtuvo HTTP 200 en la página principal de Vercel, `/api/auth/me/`, el capítulo publicado y la solicitud CORS preflight desde el origen del frontend. La respuesta de `auth/me` indicó correctamente que no había sesión. El QR y el modelo GLB referenciados por el capítulo respondieron HTTP 200 al consultar sus encabezados en Supabase Storage. Ese capítulo no tenía audio ni portada, por lo que esas descargas no fueron comprobadas. Esta verificación confirma disponibilidad de las rutas mencionadas en ese momento, no el funcionamiento visual de Unity ni la reproducción del GLB en el dispositivo.

Evidencia: [smoke-despliegue.json](evidencias-pruebas-2026-11-27/smoke-despliegue.json).

## Resultados de las tres repeticiones

| Clientes simultáneos | Solicitudes totales | Errores | Caudal mediano (solicitudes/s) | Rango de caudal | p95 mediana (ms) | Rango de p95 (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 235 | 0 | 3,94 | 3,84–3,94 | 261,88 | 259,64–289,38 |
| 5 | 966 | 0 | 15,98 | 15,63–16,04 | 336,58 | 320,87–348,16 |
| 10 | 982 | 0 | 15,93 | 15,75–16,00 | 676,07 | 664,12–805,08 |
| 20 | 1002 | 0 | 15,70 | 15,67–15,91 | 1702,59 | 1289,16–1781,80 |

Además, la primera ejecución registró **155 consultas correctas y ninguna fallida con 2 clientes**: 7,67 solicitudes/s y p95 de 279,43 ms. Esa etapa no se incluye en la tabla de medianas porque solo se realizó una vez.

Las 13 etapas sumaron **3340 solicitudes, todas con HTTP 200 y JSON esperado**. El caudal se estabilizó alrededor de 16 solicitudes/s desde cinco clientes. La latencia p95 creció al elevar la concurrencia: 336,58 ms con cinco, 676,07 ms con diez y 1702,59 ms con veinte clientes (medianas). Las tres etapas de veinte clientes superaron el umbral de 1000 ms, aunque ninguna presentó error HTTP. Según el criterio de este ensayo, **diez clientes cumplieron y veinte no**; el punto exacto entre ambos no se midió. No se puede afirmar un límite absoluto de usuarios del sistema a partir de esta prueba.

![Caudal y latencia de la consulta desplegada](evidencias-pruebas-2026-11-27/figura-carga-api-desplegada.png)

**Figura sugerida:** Comportamiento de la consulta de capítulos ante el aumento de clientes simultáneos en el entorno desplegado. Los puntos muestran la mediana de tres ejecuciones y las barras, el mínimo y máximo observados. La línea discontinua indica el criterio operativo p95 = 1000 ms establecido para el ensayo. Fuente: elaboración propia.

La figura tiene un formato sobrio de **176 × 73 mm** para ocupar el ancho de
las dos columnas del artículo. Usar el [PNG a 600 ppp](evidencias-pruebas-2026-11-27/figura-carga-api-desplegada.png)
en Word o el [PDF vectorial](evidencias-pruebas-2026-11-27/figura-carga-api-desplegada.pdf)
si el editor permite gráficos PDF. El pie de figura va debajo de la imagen;
no añadir un título grande dentro de ella.

Archivos brutos: [ejecución 1](evidencias-pruebas-2026-11-27/estres-api-render.json), [ejecución 2](evidencias-pruebas-2026-11-27/estres-api-render-rep2.json) y [ejecución 3](evidencias-pruebas-2026-11-27/estres-api-render-rep3.json).

## Interpretación y límites

El caudal prácticamente constante de cinco a veinte clientes, junto con el aumento de p95, muestra que agregar clientes ya no incrementó las respuestas por segundo en esta ruta y este despliegue. Los resultados no identifican qué componente produjo el techo: podrían intervenir el servidor, la base de datos, la red o la ubicación del generador. Los percentiles incluyen el recorrido por Internet y no son tiempos internos de Django. Cada etapa duró 20 segundos, se usó un solo capítulo y las tres repeticiones ocurrieron en una misma sesión. El resultado no caracteriza picos prolongados, otros capítulos, la biblioteca autenticada del estudiante, escrituras de progreso, descarga del audio o GLB, ni el seguimiento AR. El rendimiento podría variar con otro plan, región, hora, tamaño de datos o tráfico externo.

La prueba local anterior permanece como evidencia separada de la lógica de la API. Sus cifras con SQLite y un servidor WSGI local no deben compararse directamente con las cifras del despliegue.

## Texto para el artículo

### IV. Evaluación — Prueba de carga del despliegue

Se realizó una prueba de carga incremental sobre la consulta HTTPS de un capítulo publicado en la API desplegada en Render. La ruta devuelve los metadatos que la aplicación móvil solicita después de leer un QR. El generador, ejecutado desde un equipo Windows 11 con Python 3.12.14, simuló 1, 5, 10 y 20 clientes simultáneos durante 20 segundos por nivel. Se hicieron tres ejecuciones secuenciales y se reutilizó una conexión por cliente. Cada respuesta se verificó mediante su estado HTTP y la estructura JSON. Se registraron el caudal, los errores y los percentiles de latencia. Para evitar llevar el servicio a una caída, se fijó como criterio de parada una latencia p95 mayor a 1000 ms, una tasa de errores mayor a 1 % o una respuesta HTTP 429/5xx. El valor de 1000 ms fue un criterio operativo de este ensayo.

### V. Resultados y hallazgos — Prueba de carga

Las tres ejecuciones completaron 3340 consultas sin errores. El caudal mediano pasó de 3,94 solicitudes/s con un cliente a 15,98 con cinco y permaneció entre 15,70 y 15,93 solicitudes/s con diez y veinte clientes. En cambio, la latencia p95 mediana aumentó de 336,58 ms con cinco clientes a 676,07 ms con diez y 1702,59 ms con veinte. Las tres etapas de veinte clientes superaron el umbral de 1000 ms, por lo que la rampa terminó en ese nivel. La Figura X muestra el caudal y la latencia de las tres ejecuciones; la Tabla X resume sus medianas y rangos. Una comprobación adicional obtuvo HTTP 200 en el frontend, la API del capítulo y los archivos QR y GLB del capítulo alojados en Supabase Storage.

### VI. Discusión — Alcance del resultado

El caudal se estabilizó desde cinco clientes mientras la espera aumentó con la concurrencia. Bajo el criterio de la prueba, diez clientes mantuvieron p95 inferior a un segundo en las tres ejecuciones y veinte no. Esto describe la consulta ensayada en el despliegue y no fija una capacidad universal del sistema. Los tiempos incluyen Internet y no permiten atribuir el cuello de botella a Render, PostgreSQL o la red. Tampoco se evaluaron en esta carga la descarga de archivos, las operaciones autenticadas de estudiantes ni la experiencia AR en Android. Se recomienda repetir el ensayo con varios capítulos, más duración y telemetría del servidor si se necesita dimensionar el servicio para una cantidad específica de usuarios.

### VII. Conclusiones y recomendaciones — frase opcional

La prueba en el entorno desplegado confirmó que la consulta de capítulos respondió correctamente en los 3340 accesos realizados. El caudal observado se estabilizó cerca de 16 solicitudes/s y el criterio p95 de un segundo se superó al probar veinte clientes simultáneos. Para decidir la capacidad de una instalación concreta se requiere una prueba más larga con la mezcla real de operaciones y medición de recursos del servidor.

## Reproducción

Desde la raíz de `BibliotecaAR-backend`, con Python 3.12 y dependencias instaladas.
Para regenerar la figura, instalar también
`python -m pip install -r scripts/requirements-figures.txt`:

```powershell
python scripts/smoke_deployed.py --base-url https://bibliotecaar-backend.onrender.com --frontend-url https://biblitoeca-ar-fronted.vercel.app --qr-code CODIGO_DE_UN_CAPITULO_PUBLICADO --output docs/tesis/evidencias-pruebas-2026-11-27/smoke-despliegue.json
python scripts/stress_api.py --base-url https://bibliotecaar-backend.onrender.com --qr-code CODIGO_DE_UN_CAPITULO_PUBLICADO --allow-remote --users 1,5,10,20 --duration 20 --stop-p95-ms 1000 --stop-error-pct 1 --output docs/tesis/evidencias-pruebas-2026-11-27/estres-api-render-nuevo.json
python scripts/plot_stress_deployed.py
```

El gráfico actual se regenera a partir de los tres archivos JSON con nombres fijos de esta evaluación. No ejecutar otra rampa sobre producción sin revisar que el QR sea de prueba y que no haya usuarios reales trabajando en ese momento.
