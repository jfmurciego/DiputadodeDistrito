---
paths:
  - "documentacion/REGISTRO_DE_CAMBIOS.md"
  - "documentacion/registro/**"
  - "documentacion/PLAN.md"
  - "archivo/legacy/docs/REGISTRO_DE_CAMBIOS_*"
---

# Registro de cambios y plan

- Desde T-46 (registro 1.0.105, la última con número manual) nadie edita `documentacion/REGISTRO_DE_CAMBIOS.md`: cada PR
  añade su entrada en `documentacion/registro/AAAA-MM-DD_<rama>.md`, sin número (formato en `documentacion/registro/README.md`):
  `## AAAA-MM-DD — T-xx — título` y causa, cambio, pruebas y PR/run.
- Al fusionar en `main`, el job `numeracion` de «P90 Automático» (antes `numerar-registro.yml`; app de registro) asigna el
  número consecutivo, reescribe la cabecera (`Versión` = `Anterior` + 1; `Anterior: git:<sha>`, sin copia en `archivo/legacy/docs/`, T-545) y el índice.
  La CI (`comprobar_guardian_main.py registro`) comprueba la cabecera, el formato de las entradas y el índice.
- Ya no se pide número al planificador; dos PR abiertas no chocan en el registro.
- Tras rebasar o fusionar `main`, busca marcas de conflicto (`<<<<<<<`, `>>>>>>>`): rompieron `main` en #422.
  La CI (`comprobar_guardian_main.py marcas`) y el hook de commit las bloquean.
- `documentacion/PLAN.md` solo lo edita el planificador.
- Una PR de rama larga (#441, #462) trae commits previos al squash de sus ancestras: add/add masivos. Resuélvelos con la
  versión de la RAMA si contiene el HEAD fusionado (`git merge-base --is-ancestor`).
- Un `git revert` de una PR con entrada de registro ya numerada borra la entrada y el guardian falla (el índice la
  referencia): restaura la entrada (`git checkout <commit> -- documentacion/registro/<fichero>`).

## Lecciones 08-11 (Coordinador)
- La primera línea de cada `documentacion/registro/*.md` debe ser «## AAAA-MM-DD — T-xx — título»; si no, el guardián falla.
- El hook `guardia_git` no frena `git commit -am` encadenado tras un merge: comprueba `git status` (marcas de conflicto) antes de commitear.
- Los ids T-xx los da solo el Planificador: el Coordinador reutilizó ids dos veces; pídelo antes de crear tarea.
- Una PR de plan con base vieja cae en `pruebas`: fusiona `origin/main` antes de pedir la fusión.
- Reproducir en local una PR de otro chat: un cambio solo local (rama sin empujar) se pierde al archivar el chat (T-91b); empuja o deja PR.

## Lecciones 09-11 (Coordinador)
- El control de seguridad bloquea fusionar con el permiso de una tarea programada o de otra sesión: hace falta la frase del propietario en el chat que ejecuta. Una PR fusionada no recibe commits posteriores: rama nueva desde `main` o fusionar `main` sin force. Una PR apilada solo corre `pruebas` si su base es `main`.
- No pases a «lista» ni abras PR de ramas ajenas sin avisar a su autor. Un chat que dice «lanzado» sin run verificado: comprueba el id con `gh api actions/runs/<id>`.

## Lecciones 08-09/12 (Coordinador)
- El clasificador deniega cerrar PR (`PATCH state=closed`): las descartadas quedan en borrador y se avisa. Los retoques posteriores a un squash no llegan a `main`. El clon cloud llega superficial: `git fetch --unshallow origin` antes de inventariar ramas o buscar blobs por sha. El hook `rol_herramientas` bloquea cualquier Bash que nombre el fichero del plan (usa Read/Grep).
