# Prueba de carga incremental de la API (27 de noviembre de 2026)

## Objetivo y alcance

Medir cómo cambian el rendimiento y el tiempo de respuesta de las consultas
que usa la lectura móvil al aumentar los clientes simultáneos. Esta prueba
**solo mide la API local**. No mide el despliegue de Render, PostgreSQL de
Supabase, la descarga de archivos multimedia ni el seguimiento AR en Android.

## Entorno y método

- Equipo de prueba: Windows 11, 16 procesadores lógicos, Python 3.12.14.
- Servidor: aplicación Django servida por un servidor WSGI local con hilos,
  en 127.0.0.1. El generador de carga reutilizó una conexión HTTP por
  cliente virtual.
- Datos: SQLite temporal y archivos locales creados para la prueba. Se
  generaron 10 libros publicados con 5 capítulos cada uno, un perfil de
  estudiante asignado a los 10 libros y 5 registros de avance. El directorio
  temporal se elimina al terminar.
- Operaciones: dos solicitudes GET /api/unity/scenes/<qr>/ por cada solicitud
  autenticada GET /api/student/library/. Cada respuesta se validó como
  HTTP 200 y se comprobó una clave esperada del JSON.
- Carga: 1, 5, 10, 20 y 40 clientes concurrentes, 10 segundos por nivel,
  sin pausas entre peticiones. Se realizó una ejecución por nivel.
- Indicadores: solicitudes por segundo, respuestas correctas, errores y
  percentiles 50, 95 y 99 de latencia, calculados sobre el tiempo total de
  cada petición HTTP. Los percentiles se calcularon con rango más cercano.

## Resultados observados

| Clientes | Solicitudes | Correctas | Errores | Solicitudes/s | p50 (ms) | p95 (ms) | p99 (ms) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 4485 | 4485 | 0 | 448,40 | 1,89 | 3,24 | 4,06 |
| 5 | 4117 | 4117 | 0 | 411,31 | 10,44 | 18,75 | 40,80 |
| 10 | 3802 | 3802 | 0 | 379,04 | 21,93 | 43,33 | 72,05 |
| 20 | 3763 | 3763 | 0 | 374,50 | 43,91 | 93,98 | 125,37 |
| 40 | 3645 | 3645 | 0 | 362,19 | 88,86 | 206,85 | 274,52 |

En total se completaron **19 812 solicitudes sin errores**. La latencia p95
subió de 3,24 ms con un cliente a 206,85 ms con 40 clientes. El caudal no
aumentó con más concurrencia en este entorno: pasó de 448,40 a 362,19
solicitudes/s. Esto muestra degradación del tiempo de respuesta bajo la carga
local aplicada, sin un fallo funcional de las consultas.

La interpretación se limita a este equipo, al servidor de desarrollo WSGI y
a SQLite. La documentación de Django advierte que su servidor local no está
diseñado para producción
(https://docs.djangoproject.com/en/6.0/ref/django-admin/#runserver).
La prueba posterior del despliegue en Render, con tres repeticiones por nivel,
se documenta en [pruebas-estres-despliegue-2026-11-27.md](pruebas-estres-despliegue-2026-11-27.md).
La descarga de GLB/audio bajo carga y las operaciones autenticadas siguen
fuera de ambas mediciones.

## Texto sugerido para el artículo

**IV. Evaluación — Prueba de carga.** Se aplicó una carga incremental a la API
en un entorno local aislado, con 10 libros publicados, 50 capítulos y un
perfil de estudiante con libros asignados. La carga combinó consultas de
escenas por QR (dos tercios) y de la biblioteca del estudiante (un tercio).
Se ejecutó una etapa de 10 segundos con 1, 5, 10, 20 y 40 clientes
simultáneos. Se registraron solicitudes por segundo, errores y percentiles
de latencia.

**V. Resultados — Prueba de carga.** Las cinco etapas completaron 19 812
solicitudes sin errores. La latencia p95 pasó de 3,24 ms con un cliente a
206,85 ms con 40, mientras el caudal pasó de 448,40 a 362,19
solicitudes/s. La carga adicional elevó el tiempo de respuesta sin provocar
fallos en las consultas ensayadas. Estas cifras corresponden al entorno
local con SQLite; no estiman el rendimiento del despliegue en Render y
Supabase.

Para el artículo, la tabla anterior puede denominarse **Tabla III** si la
tabla de herramientas es la I y la de casos funcionales es la II.

## Reproducción

Desde la raíz de BibliotecaAR-backend, con las dependencias instaladas:

~~~powershell
.\.venv\Scripts\python.exe scripts\stress_api.py --users 1,5,10,20,40 --duration 10 --output docs\tesis\evidencias-pruebas-2026-11-27\estres-api-local.json
~~~

La evidencia bruta está en
docs/tesis/evidencias-pruebas-2026-11-27/estres-api-local.json.

El script también ejecuta la prueba **solo de lectura de una escena
publicada** contra una URL HTTPS externa. Exige --allow-remote y un QR
válido; interrumpe la rampa después de superar el umbral p95 o de errores,
y durante una etapa si aparece HTTP 429/5xx:

~~~powershell
.\.venv\Scripts\python.exe scripts\stress_api.py --base-url https://SERVICIO-EJEMPLO.onrender.com --qr-code CODIGO-DE-ENSAYO --allow-remote --users 1,5,10 --duration 10 --stop-p95-ms 1000 --stop-error-pct 1 --output resultado-remoto.json
~~~
