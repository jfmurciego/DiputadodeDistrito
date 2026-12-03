## 2026-12-03 — T-699 — Por qué el MANIFEST de comunidad de Asturias no cuadra con el tope (análisis)

- Causa: el MANIFEST de aut03 de T-645 compara la fuente SADEI (520 466 votos, sin CERA) con el total oficial con CERA (527 500): 7 034 votos de «Residentes ausentes» = 1,3335 % > 0,5 % (D-17). La fuente cuadra exacto por partido (concejos + ausentes = total oficial); `cuadre_autonomico` mide contra el total sin CERA (defecto 0) y el MANIFEST de la elección ya dice `ok=true`. La regla de `manifest_comunidad` tampoco es general: aut14 da 51 % (suma como «fuera» votos que no son CERA) y aut19 0,72 % aunque D-274 acepta su CERA hasta el 2 %.
- Cambio: informe `docs/ESTUDIOS/T699_ASTURIAS_MANIFEST/INFORME.md` con cifras, fuentes con sha256 (SADEI 190426 `197045e1…`; RD 1117/2025), lo que falta (censo del CERA de Asturias y el texto archivado del Estatuto) y una regla general con criterio de aceptación. Solo documentación.
- Pruebas: cifras recalculadas con `manifest_comunidad` y el sha256 del CSV de SADEI; sin cambios de código.
- Riesgos: ninguno. La propuesta cambia el sentido del tope para el CERA y exige decisión del propietario.
