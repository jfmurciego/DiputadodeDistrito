# Autorización puntual 2026-12-12_borrado-ejecuciones-workflows-retirados

VERSIÓN: 1.0.0
FECHA: 2026-12-11
ESTADO: EJECUTADA el 2026-12-11 22:55Z (7 de 7)
MOTIVO: tema «Workflows: uno por número y PAUT» (D-239, D-245). Ficha para el sábado 12-12 a partir de las 6:05 (D-304).

- Naturaleza: NO es una campaña D-52. «Borrado de runs» está en «FUERA siempre» de `documentacion/autorizaciones/README.md`: esta ficha solo prepara la petición. El permiso es una frase del propietario, en el chat del Operador, sin herencia ni reintentos más allá de la ficha.
- Frase del propietario (11-12 22:51Z, hilo de workflows, citada por la Coordinadora): «Autorizo el borrado de las 7 ejecuciones de espejo-guiones-so.yml tal como figura en la ficha 2026-12-12_borrado-ejecuciones-workflows-retirados.» El 22:52Z añadió que lo programado para las 6:05 podía adelantarse. Antes figuraba como PENDIENTE. Debe ser: «Autorizo el borrado de las 7 ejecuciones de `espejo-guiones-so.yml` tal como figura en la ficha 2026-12-12_borrado-ejecuciones-workflows-retirados.»
- Caducidad: 24 h desde la frase.

## Estado de la lista de Actions (inventario del 2026-12-11, API REST)
- Ficheros en `.github/workflows/`: 11 = P00, paso interno de la P00, P10, P20, P30, P40, P50, P70, P80, PAUT y la puerta de validación (interno). No hay ningún workflow vivo sobrante. No se tocan los dos internos: son reutilizables compartidos (matriz por territorio; los llaman la cadena y P70) y GitHub no permite anidarlos; reestructurarlos espera al ejecutor único (T-543, T-549, D-143).
- Workflows retirados con ejecuciones que aún se ven: solo `espejo-guiones-so.yml` (id 439538080), retirado en T-724c (su función es ya de PAUT).
- Ejecuciones de procesos retirados antes (ola 1, 12.514) ya borradas el 01-12: no queda ningún otro proceso «deleted» en la lista.

## Qué se borra
**7 ejecuciones** de `espejo-guiones-so.yml` («_Pruebas · guiones del espejo (macOS y Windows)» y las de sus PR), todas del 2026-12-03:
47105337098, 47102515488, 47100919527, 47097998930, 47097386075, 47097183944, 47097077091.
Irreversible. El registro de lo ocurrido sigue en git (`documentacion/registro/2026-12-04_t724c-espejo-en-p90.md`).

## Qué no se borra
Ninguna ejecución de P00, P10, P20, P30, P40, P50, P70, P80, PAUT ni de la puerta de validación; ni las dinámicas de GitHub (Dependabot, Pages, gráfico de dependencias).

## Antes de borrar (el Operador, el sábado desde las 6:05)
1. Repetir el inventario: `gh api "repos/jfmurciego/DiputadodeDistrito/actions/workflows?per_page=100"` y `actions/workflows/439538080/runs?per_page=100` (paginar). Si hay un proceso retirado más o una cifra mayor, parar e informar; las ejecuciones nuevas solo se añaden si son de ese workflow.
2. Comprobar que `.github/workflows/espejo-guiones-so.yml` sigue ausente de `main`.

## Cómo
`gh api -X DELETE repos/jfmurciego/DiputadodeDistrito/actions/runs/<id>` una a una, verificando antes todas las filas. Primer error no transitorio (no 429 ni red): parar e informar. Coste de minutos: 0.

## Cierre
Estado: EJECUTADA. Inventario previo: 7 ejecuciones, las de la lista, y el workflow ausente de main. Borradas las 7 una a una sin error. Último uso: 2026-12-11.
