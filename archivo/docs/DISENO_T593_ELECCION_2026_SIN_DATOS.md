# T-593 — Registrar la elección de 2026 antes de tener sus datos oficiales (diseño)

PROYECTO: Diputado de Distrito · VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ANTERIOR: ninguna (fichero nuevo)
ESTADO: diseño para aprobación del propietario. No cambia configuración, código ni datos.
PARTIDA: D-80, D-231, D-236 (plan 1.0.88, PR #1112) y la PR #1116 (T-586, en borrador).

## Qué pasa hoy
La PR #1116 cambia en el registro electoral común las 52 provincias del Congreso de la elección del 23-07-2023 a la
del 29-11-2026, sin contratos de resultados (el fichero oficial por mesa de Interior aún no existe). Con ese cambio
fallan cuatro comprobaciones de la CI (medido en local sobre la rama, 38 tests, 3 fallos y 1 error):

| Comprobación | Qué garantiza hoy | Por qué falla con 2026 |
|---|---|---|
| `test_registro_electoral_comun` (ruta técnica a la 03) | Ninguna elección queda registrada sin una forma de cargar sus resultados | Las 52 de 2026 no tienen contrato de Infoelectoral: quedan en `registered_identity_pending_source` |
| `test_catalogo_preparacion_cli` (validate) | Toda evidencia electoral del catálogo es de la misma elección que el registro | El catálogo guarda la evidencia de 2023 de las 52: «election_id de evidencia no coincide con registro electoral común» |
| `test_f10_derived_doors` (proyección viva) | La proyección del catálogo es coherente | La misma validación del catálogo, mismo error |
| `test_t572_plan_vigente` (`sin_cambio_respecto_a_main`) | El plan del Gestor sobre el repositorio real no cambia sin querer (52 «nada», 52 «PUBLICADO») | Da 52 «reutilizar»: toma el mapa de 2023 como válido para 2026 e incorporaría y publicaría bajo la clave de 2026 |

Las cuatro fallan por buenas razones: detectan una elección sin datos que el resto del sistema trata como si los
tuviera. El defecto del Gestor (ofrecer publicar mapas de 2023 bajo la clave de 2026) lo arregla otra sesión; este
diseño solo fija lo que el Gestor debe ofrecer mientras falten los datos.

## Opción A — Estado explícito «elección registrada, datos oficiales pendientes» (recomendada)
Cada fila del registro electoral lleva un campo nuevo, `datos_oficiales: PENDIENTES`, solo en las 52 de 2026. Ya
existe un estado parecido en el código (`registered_identity_pending_source`, que usa Andalucía) y un precedente:
Andalucía 2026 está registrada antes de su votación. Cómo queda cada garantía:

- **Carga de resultados (03).** Hoy se para sin contrato (`CONTRATO_INFOELECTORAL_AUSENTE`, añadido en #1116). Con A
  se para antes, con `DATOS_OFICIALES_PENDIENTES`, sin descargar ni escribir nada.
- **Ruta técnica a la 03.** Sigue exigiendo ruta a toda elección con datos. Una elección sin ruta solo pasa si está
  marcada como pendiente, y la marca es incompatible con tener contrato (las dos a la vez fallan). Así la marca no se
  puede olvidar al llegar los datos: el cambio es atómico, en una sola PR.
- **Catálogo (validate y proyección viva).** La comprobación de identidad no cambia para nadie. La evidencia electoral
  de 2023 de las 52 sale del catálogo activo (se regenera; queda en `legacy/`). Una fila pendiente sin evidencia
  electoral es válida; si tiene evidencia, debe coincidir como hoy.
- **Gestor.** Estado nuevo «PENDIENTE_DATOS_OFICIALES» para las 52. Única acción posible: «solo los mapas», con
  publicar en «no». «reutilizar», «publicar» e incorporar resultados no se ofrecen. `sin_cambio_respecto_a_main` pasa
  a esperar ese plan con literales (52 pendientes) y la clase con el registro de 2023 (fixture `tests/fixtures/t568_2023`)
  sigue comprobando que las elecciones con datos no cambian.
- **Publicación.** La publicación rechaza cualquier producto cuya elección esté pendiente, aunque se pida a mano.

Ficheros: `motor/configuracion/registro_electoral.yaml`, `motor/herramientas/resolver_eleccion_vigente.py`,
`motor/herramientas/fuente_infoelectoral_mesas.py`, `motor/herramientas/catalogo_preparacion.py` (y el catálogo regenerado),
`motor/herramientas/legislatura_vigente.py`, el comprobador de la publicación y los cuatro tests más uno nuevo. Son ficheros
compartidos: hay que coordinarlo con la sesión que arregla el Gestor.
Riesgo: medio (herramientas compartidas). Qué podría publicarse mal: mapas de 2023 o resultados de 2023 bajo la clave
de 2026. Lo impiden tres cerrojos independientes: el Gestor no lo ofrece, la 03 se para y la publicación lo rechaza.
Vuelta atrás: revertir la PR (el registro vuelve a 2023). Tarda: una PR de implementador, una sesión más la CI.

## Opción B — No registrar 2026 y usar la referencia territorial de 2025 con la decisión registrada
El registro sigue en 2023 y la decisión del propietario (D-231, D-236) fija la población y el seccionado de 2025.
Falla hoy con «TEMPORAL_CONTRACT_BLOCK … excepción territorial de la decisión registrada inconsistente» porque la
comprobación de años exige que la decisión sea de la misma elección que el registro (2026 frente a 2023) y que la
población requerida sea la del año electoral (2023: 2025 sería un desfase negativo).

¿Choque de fondo o de redacción con D-80? **De fondo.** D-80 dice que los mapas van por legislatura, que la de 2023
no se regenera y que los resultados de 2023 no se trasladan al seccionado de 2025. Con B:
- una ejecución completa cargaría los resultados de 2023 sobre secciones de 2025: justo lo que D-80 prohíbe;
- aun en «solo los mapas», los mapas con población de 2025 quedarían guardados como «Congreso 2023», la legislatura
  que D-80 da por cerrada, y podrían sustituir a los mapas de 2023 ya publicados.
Para evitarlo haría falta separar la clave de edición de la clave de elección, que es la opción A con otro nombre.
Ficheros: la decisión registrada, la comprobación de años de `motor/herramientas/resolver_preparacion_legislatura.py` y la
matriz de preparación. Riesgo: alto; debilita la comprobación que ata la referencia territorial a su elección.
Podría publicarse mal: mapas de 2025 rotulados como 2023, o resultados de 2023 en secciones de 2025; nada lo impide
salvo no lanzar la ejecución completa. Vuelta atrás: revertir, y republicar 2023 si algo salió. Tarda: media sesión,
pero exige antes una decisión nueva del propietario que modifique D-80.

## Opción C — Esperar al fichero oficial por mesa (solo referencia)
No se registra nada hasta que Interior publique el fichero por mesa; entonces se añaden a la vez el contrato con su
sha256 y el registro de 2026. No cambia ficheros ahora; nada puede publicarse mal. Coste: la fecha no depende de
nosotros y mientras tanto no hay plan en seco ni mapas de 2026 (la PR #1116 sigue en borrador). Vuelta atrás: no aplica.

## Recomendación: A
Es la única que mantiene las cuatro garantías tal cual para las elecciones con datos y no toca D-80. Criterios de
aceptación de la implementación (verificables por test):
1. El plan en seco de «solo los mapas» pasa en Soria, Cádiz y Madrid con población y seccionado de 2025.
2. Para las 52 de 2026: el Gestor no ofrece «publicar», «reutilizar» ni incorporar resultados; la 03 se para con
   `DATOS_OFICIALES_PENDIENTES` sin descargar ni escribir; la publicación rechaza el producto. Un test por cerrojo.
3. Marca de pendiente y contrato de resultados a la vez: falla. Elección sin ruta a la 03 y sin marca: falla.
4. Las cuatro comprobaciones de la tabla pasan sin borrar ningún caso: las elecciones con datos (las 19 autonómicas,
   el mapa de 350 y el registro de 2023 congelado) se comprueban igual que hoy.

## Decisiones del propietario
1. Aprobar la opción A y el nombre del estado («datos oficiales pendientes»).
2. Confirmar que, hasta que existan los datos oficiales, tampoco se publican los mapas de 2026 solos (el criterio 2
   lo da por hecho).
3. Aprobar que la evidencia electoral de 2023 de las 52 salga del catálogo activo (regenerado; queda en `legacy/`).
