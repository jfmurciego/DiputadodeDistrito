# Autorización puntual 2026-12-12_copias-p10-por-edicion

VERSIÓN: 1.0.0
FECHA: 2026-12-11
ESTADO: PREPARADA (sin frase del propietario; no se ha copiado ni borrado nada)
MOTIVO: tema «R2 y almacenamiento». D-198 exige la copia por edición de cada paquete P10 citado antes de podar `arc-e/paquetes-p10/` (142 objetos, 11,11 GB; hoy 0 copias por edición, `LISTA_PODA_R2.md`).

- Naturaleza: NO es campaña D-52 ni la poda. Solo ESCRIBE objetos nuevos en R2 (cada copia es un put «solo si no existe»; no pisa nada) y no borra. La poda de los 11 GB sigue «FUERA siempre»: exige la puerta `irreversible`, su lista aprobada y una frase propia aparte.
- Frase literal del propietario: PENDIENTE. Debe ser: «Autorizo las copias de los paquetes P10 por edición tal como figuran en la ficha 2026-12-12_copias-p10-por-edicion.»
- Caducidad: 48 h desde la frase. Coste: 1 ejecución de P70 (unos 5 min, copia en el servidor de R2, sin bajar los zips); reintentos: 3 (es idempotente).

## Qué se copia
Lista: `archivo/docs/ESTUDIOS/T145_PODA_R2/copias_p10_por_edicion.csv` (120 filas = 120 ediciones del catálogo, todas «2025»; sha256 de la lista **40cf2b8a2f66134306a95d9d6ab663c1fead0a816c1cdfdd61a5fc8d93a0bf85**). Cada fila: `arc-e/paquetes-p10/<package_sha256>.zip` → `fuentes/por-territorio/<ámbito>/<territorio>/<edición>/paquete.zip` + `manifiesto.json` (huella = package_sha256, sha256 del zip = el del origen). Los 22 paquetes de `arc-e/` no citados no se copian (se podarán con D-178 en su momento).
Herramienta: `motor/herramientas/copiar_p10_por_edicion.py` 1.0.0.

## Pasos (Operador)
1. Comprobar que la PR de la herramienta está en `main` con `pruebas` en verde, y el cableado en P70 (ver «Pendiente»).
2. Simulación (sin frase; solo lee): `python motor/herramientas/copiar_p10_por_edicion.py copiar --lista <csv> --informe informe.json`. Debe dar 120 filas, estados `COPIARIA`; cualquier `FALTA_ORIGEN` = ese paquete no está en `arc-e/` y hay que archivarlo de nuevo con P71 (solo si su `ddd-source-package` no ha caducado): parar e informar.
3. Con la frase: mismo comando con `--sha-lista 40cf2b8a2f66134306a95d9d6ab663c1fead0a816c1cdfdd61a5fc8d93a0bf85`. Esperado: 120 `COPIADA` (o `YA_COPIADA` en un reintento). Salida 1 = alguna fila falló (`EDICION_CAMBIADA`, `COPIA_DISTINTA`, `MANIFIESTO_DISTINTO`, `FALTA_ORIGEN`): no se reintenta una causa no transitoria; informar.
4. Comprobar con la simulación de la poda (`podar_r2.py`, simulada) que ya no sale `ARC_E_P10_SIN_COPIA_POR_EDICION`. No fijar ni lanzar la poda aquí.

## Pendiente (no está en esta PR)
Lanzar la herramienta necesita una acción nueva en P70 (workflow compartido, turno exclusivo de p70): «P71 Copiar paquetes P10 a su edición», un job en el grupo `archivar-artefactos-r2`, con las llaves de R2 en el `env` del paso, que ejecute el comando anterior (simulación sin frase; real con el sha de esta ficha). Sin ella, el Operador no tiene dónde ejecutarla.

## Cierre
Estado: PREPARADA. Último uso: —.
