<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-16
ESTADO: BORRADOR. No registrado en OSF. Los huecos `________` se fijan antes de registrar; después es inmutable.
MOTIVO: el propietario elige el método nacional para OSF (12-12). Sustituye en uso a `PREINSCRIPCION_OSF.md` (Aragón), que se conserva.
-->
# Preinscripción OSF — método nacional de distritos uninominales

Plantilla para **OSF Registries → «OSF Preregistration»**. Una vez registrada lleva marca de tiempo y no se edita. Solo se
incluye lo que consta en el repositorio; lo demás es un hueco.

## 1. Información del estudio

**Título.** Distritos uninominales para el Congreso de los Diputados a partir de secciones censales: método preinscrito.

**Pregunta.** ¿Puede dividirse cada provincia en distritos uninominales contiguos, de población equilibrada y forma compacta,
con un procedimiento determinista declarado de antemano y sin usar datos electorales para dibujarlos?

**Lo que este registro NO afirma.** No afirma neutralidad partidista ni propone el mapa como oficial. Afirma que el
procedimiento y sus umbrales quedaron fijados antes de conocer el resultado y antes de cruzarlo con votos.

## 2. Diseño

- **Unidad:** sección censal del INE; seccionado y padrón verificados por SHA-256 (`datos/abiertos/INDEX.json`, fuentes en `documentacion/zenodo/NOTA_FUENTES.md`).
- **Número de distritos K por territorio:** declarado antes del cálculo con origen y justificación (`documentacion/POLITICA_K_LIMITES_Y_ESQUEMA.md`). Regla nacional de K: ________ (fijar).
- **Límites de población:** perfil general `0.80 / 1.75 / 0.12`; toda excepción se declara con motivo, evidencia y fecha antes de ejecutar.
- **Restricciones duras:** las de `motor/configuracion/controles_obligatorios.yaml` en el commit registrado: ________ (commit).
- **Separación geometría–votos:** el dibujo nunca depende de resultados electorales; los votos se cruzan después.

## 3. Procedimiento

- Motor, versión y semilla pública: ________ (commit del motor y semilla; `motor/ddd_motor2/semilla.py`).
- Parámetros de optimización (`proposal_epsilon`, sobrecargos, pasos, cadenas): ________.
- Regla de selección del mapa publicado: función literal `________` en el commit registrado; sin selección manual.
- Territorios cubiertos: ________ (lista y códigos).

## 4. Plan de análisis

Para todos los estados visitados y no solo el seleccionado: desviación máxima de población, compacidad (Polsby-Popper mínimo
y mediano), discontinuidades, municipios y comarcas divididos, y posición del mapa seleccionado en cada distribución.

## 5. Datos electorales

- Elecciones y fuente: ________ (convocatoria, fecha, URL, SHA-256).
- Bloques de partidos: fichero `motor/configuracion/bloques_partidos_<fecha>.csv`, fecha y SHA-256: ________.
- Se publica el reparto simulado sea cual sea el resultado.

## 6. Reglas de parada y desviación

Si un territorio no cumple las restricciones duras, se publica el fracaso sin relajar umbrales. Cualquier cambio posterior
genera versión y registro nuevos; el anterior se conserva.

## 7. Artefactos

Commit: ________ · DOI Zenodo de los mapas: ________ (serie 10.5281/zenodo.24093967) · Atestación: ________.

## Antes de registrar

1. Rellenar los huecos con valores del commit que se va a registrar.
2. Comprobar que `pruebas/tests/test_controles_obligatorios.py` pasa: no se preinscribe un método con un control desactivado.
3. El registro en OSF lo hace el propietario con su cuenta.
