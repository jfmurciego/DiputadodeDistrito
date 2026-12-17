# Autorización puntual 2026-12-12_paquetes-fuentes-reproduccion

VERSIÓN: 1.0.0
FECHA: 2026-12-12
ESTADO: AUTORIZADA (frase del propietario recibida; todavía no se ha publicado ni lanzado nada)
MOTIVO: tema «Reproducción por un tercero» (PR #1556). Sin las fuentes públicas un tercero no puede cerrar el paso 3 de `documentacion/REPRODUCCION_POR_TERCEROS.md`.

- Naturaleza: NO es campaña D-52. Publica (PÚBLICO) dos ficheros ya existentes en R2; no genera mapas, no borra nada y no toca `main` salvo la PR de la acción.
- Frase literal del propietario (escrita en el chat del Operador, 2026-12-12 21:07 Europe/Madrid): «Autorizo publicar los paquetes de fuentes de Huesca y Ceuta como release público y lanzar el ensayo de reproducción en limpio tal como figuran en la ficha 2026-12-12_paquetes-fuentes-reproduccion.»
- Caducidad: 2026-12-15 21:07 (72 h desde la frase). Coste: 1 ejecución de publicación (copia R2 → release, unos 3 min) + 1 ensayo (M01-M06 y P30 de nac22 y nac51 en la imagen, ≈ 20 min); reintentos: 2 por territorio, solo por causa transitoria.

## Qué se publica
Release público `fuente-paquete-referencia-2025` en `jfmurciego/DiputadodeDistrito`, con estos activos (el zip de R2 tal cual, sin recomprimir) y un `SHA256SUMS`:
| Territorio | Origen en R2 | package_sha256 (contrato actual) |
|---|---|---|
| nac22 Huesca | `arc-e/paquetes-p10/116c720b20d4aaef518d398bd78dfe318599af15a7bd108bb20ea21e392ffe4a.zip` | 116c720b20d4aaef518d398bd78dfe318599af15a7bd108bb20ea21e392ffe4a |
| nac51 Ceuta | `arc-e/paquetes-p10/eef35f4b84412d85467727b038e6056ac3422c085686e704613b41e66cb1c7c8.zip` | eef35f4b84412d85467727b038e6056ac3422c085686e704613b41e66cb1c7c8 |

Antes de publicar: el sha256 del bundle de cada zip debe ser su `package_sha256` (`GUIA_FUENTES_R2.md`); si no, `FALTA_ORIGEN` o `PAQUETE_DISTINTO` y se para. Licencias: el paquete contiene datos del INE (reutilización con atribución); se revisa `documentacion/AVISOS_LICENCIA.md` y el release lleva el aviso de fuente.

## Qué NO hace (FUERA)
Publicar mapas o visor, borrar objetos de R2, tocar la poda, otros territorios, el clic de `produccion`, fusionar PR.

## Pasos (Operador)
1. Comprobar que la PR #1556 y la PR de la acción de publicación (P70 1.8.0, acción «P79 Publicar paquetes de fuentes de referencia», `contents: write` solo en ese job) están en `main` con `pruebas` en verde.
2. Simulación sin frase: la acción con `simular` marcada; solo lee R2 y compara sha256.
3. Con la frase: la acción con `simular` desmarcada.
4. Ensayo en limpio (job de solo lectura: runner sin caché, imagen construida con `operacion/Dockerfile`, fuentes bajadas del release, pasos 4-6 de la guía). Criterio: `REPRODUCCION_OK` en nac22 y nac51. Cualquier `REPRODUCCION_DISTINTA`: parar e informar, no reintentar.

## Cierre
Estado: `AUTORIZADA`. Último uso: —.
