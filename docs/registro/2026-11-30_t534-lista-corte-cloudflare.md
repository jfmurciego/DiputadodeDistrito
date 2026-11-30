## 2026-11-30 — T-534 — Lista de corte a Cloudflare

Causa: el plan de corte (`REDISENO_R2.md` §3 y §7) tenía la vuelta atrás en choque con el paso 10, sin umbrales de «listo» ni de «incidencia», sin la regla de carpetas en el repositorio y sin datos para el mapa en R2 (informe de T-509, `F_publicacion.md`, F-5 y F-2).

Cambio: `docs/ESTUDIOS/T430_WEB_EDITABLE/LISTA_DE_CORTE.md` 1.0.0 (fichero nuevo, solo documento): cuatro decisiones previas, requisitos, ensayo en `nueva.`, corte y ventana de dos semanas; cada paso con quién lo hace, qué se comprueba y cómo se vuelve atrás. Sustituye a `REDISENO_R2.md` §3.3-§3.5 y §7 pasos 9-10 (no se edita ese fichero). Quita del corte el paso «quitar el dominio propio en Pages» (se hace tras la ventana, y solo si no se deja Pages viva).

Pruebas: documento sin código; citas de fichero y línea comprobadas contra `origin/main`; guardián y cabeceras de gobernanza en verde. La ficha no pide test; `herramientas/comprobar_corte.py` (informe F-5, aceptación) queda como tarea aparte.

Riesgos: ninguno en producción (no toca workflows ni lanza nada). Las reglas de Cloudflare y los tiempos van «por verificar» hasta el ensayo. D1-D4 las decide el propietario; D2 (dejar Pages viva) cambia D-194, pregunta 8.
