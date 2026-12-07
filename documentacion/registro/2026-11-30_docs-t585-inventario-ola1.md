## 2026-11-30 — T-585 — Inventario exacto de la ola 1 de borrado de ejecuciones de Actions

- **Causa:** el diseño de la limpieza (D-235, `docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/DISENO.md` §B4) da la ola 1 como
  «≈12.515 ejecuciones»; el Operador necesita la cifra y la lista exactas antes de que el propietario dé la frase de borrado.
- **Cambio:** solo documentación y un guion de lectura: `docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/inventario_ola1.py`
  (recorre las ejecuciones por la API REST con reintentos), `INVENTARIO_OLA1.csv` e `INVENTARIO_OLA1.md` (una fila por
  proceso: nombre visible, fichero, estado, ejecuciones y fecha de la última). Total de la ola 1: **12.514 ejecuciones de
  103 procesos retirados** (Pruebas de la Plataforma 7.506 + 102 retirados); los 3.801 de los cuatro procesos de la ola 2
  se listan aparte y no suman. Los procesos internos de GitHub (`dynamic/…`: Dependabot y Pages) quedan fuera: no son borrables.
- **Pruebas:** lectura de la API del 30-11 (25.129 ejecuciones leídas; la API declaraba 25.146 porque entraron nuevas durante
  los ~20 min de lectura). Contraste con el diseño: 12.514 frente a ≈12.515.
- **Efectos:** nada borrado, lanzado ni publicado; sin cambios en workflows, código ni datos. Riesgo: la cifra crece si hay
  ejecuciones nuevas de procesos retirados; el Operador debe relanzar el guion justo antes de borrar.
