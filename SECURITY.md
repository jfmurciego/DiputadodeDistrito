# Política de seguridad

Este documento explica cómo comunicar un problema de seguridad de «Diputado de Distrito» sin hacerlo público antes de tiempo.

## Alcance

Entra en el alcance:

- El código del repositorio (licencia AGPL-3.0-only): el motor (`motor/`), las herramientas (`motor/herramientas/`), los flujos de GitHub Actions (`.github/workflows/`) y el visor web (`web/`).
- Cualquier credencial, token o clave que haya quedado por error en el repositorio, en su historial o en sus ficheros publicados.

Los mapas, escenarios y cifras publicados son simulaciones sin valor oficial. Un error en un mapa, en una cifra o en un dato de partida no es una vulnerabilidad: abre una incidencia normal.

## Versiones soportadas

Solo la rama `main`. No hay versiones antiguas con correcciones de seguridad. Las publicaciones de datos (mapas, fuentes) son instantáneas de datos, no versiones de software con soporte.

## Cómo informar

1. **Aviso privado (preferido).** En la pestaña «Security» del repositorio, pulsa «Report a vulnerability» (GitHub Security Advisories). El aviso solo lo ven quien lo envía y el propietario. Solo está disponible cuando el propietario activa «Private vulnerability reporting» (ver `documentacion/GUIA_AJUSTES_GITHUB.md`).
2. **Si no ves ese botón.** Abre una incidencia titulada «Seguridad: solicitud de contacto» **sin detalles técnicos**: ni qué falla, ni cómo reproducirlo, ni credenciales, ni datos personales. El propietario te responderá en la propia incidencia con un canal privado.

Si has encontrado una credencial expuesta, no la copies en ninguna incidencia ni comentario.

## Plazos orientativos

- Acuse de recibo: en 7 días.
- Evaluación (si se confirma, gravedad y plan de corrección): en 30 días.

El proyecto lo mantiene una sola persona: son plazos orientativos, no garantías.

## Qué no es una vulnerabilidad

- Un error de datos, de un mapa o de una cifra publicada (simulaciones sin valor oficial).
- Que el código, los datos abiertos o el historial del repositorio sean públicos: es intencionado.
- Fallos de servicios de terceros (GitHub, Cloudflare, Zenodo, INE, Ministerio del Interior): comunícalos a su proveedor.
- Informes de escáneres automáticos sin una demostración del impacto, y ataques que exigen tener ya acceso a la cuenta del propietario.
