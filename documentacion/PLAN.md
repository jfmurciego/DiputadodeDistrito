<!--
Nombre: Plan de trabajo DDD
Versión: 1.0.124
Fecha: 2026-12-16
Alcance: Plan vigente: reglas, decisiones en vigor y cola real de trabajo
Estado: candidato
Cambios/motivo: D-310: el plan baja de 280 KB a menos de 20 KB; lo cerrado (decisiones D-1 a D-296, colas T-01 a T-761) pasa a `archivo/docs/PLAN_HISTORICO_2026-12-16.md`
Anterior: git:2c06615f1:documentacion/PLAN.md (v1.0.123)
-->

# Plan de trabajo — Diputado de Distrito

El estado por temas vive en `documentacion/ESTADO.md` (lo mantiene el Coordinador). Este plan solo lleva las reglas, las decisiones en vigor y lo que falta por hacer. El texto íntegro anterior (D-1 a D-296, colas de tareas T-01 a T-761) está en `archivo/docs/PLAN_HISTORICO_2026-12-16.md`; la verificación contra `main` del 15-12 en `archivo/docs/PLAN_VERIFICACION_2026-12-15.md` y el triage de P2/P3 en `archivo/docs/PLAN_TRIAGE_P2P3_2026-12-16.md`.

## Reglas para todos los chats
- Se lleva el proyecto por TEMAS (D-300); las tareas T-xx son internas del Planificador, que abre un hilo por tarea. Un hilo = una tarea = una PR, salvo ficheros compartidos o que deban poder revertirse solos.
- `documentacion/PLAN.md` solo lo edita el Planificador (marca de rol en `.claude/rol_hilo/<sesión>`). Cada hilo manda su cierre al Coordinador: «T-xx · estado · qué · PR · efectos · siguiente · bloqueo».
- Notación de fases P de D-165 (P21 base y población, P22 geometría, P23 grafo, P24 solución inicial, P25 optimización, P26 producto certificado, P27 auditoría, P31 agregación, P32 resultados por distrito, P33 puerta), nunca M01-M08 salvo nombres de fichero, huellas y tests existentes.
- El propietario NO revisa ni fusiona PR: lo hace el Operador (o el auto-merge) con la CI en verde en la PR y en `main`. Nadie lanza ejecuciones productivas ni publica sin su frase en el chat del Operador (D-52: una frase autoriza una campaña con ficha en `documentacion/autorizaciones/`).
- Único chat que lanza: el Operador. Informa solo al Coordinador, y este al Planificador solo en hitos (D-297).
- Implementadores cortos en Sonnet; Opus solo para el motor. Avisos de PR (`subscribe_pr_activity`), no vigilantes. Ensayo en seco antes de cada intento real. Primero R2 para toda fuente externa.
- Ficheros compartidos (workflows, catálogo, política, `motor/herramientas/`, `motor/modulos/`, `motor/ddd_core/`): avisa a la otra sesión; como mucho dos escritores, turno exclusivo anotado aquí.
- Cada PR deja su entrada en `documentacion/registro/` sin numerar. Versionado y legacy: `.claude/rules/gobernanza.md`. Si `main` está en rojo, comprueba primero si es tuyo.
- Datos oficiales nunca de memoria: de un fichero con fuente y sha256. Topónimos solo en español. Mínimo consumo de créditos. Criterios del motor (qué es un mapa válido): siempre los decide el propietario.

## Decisiones en vigor
- **D-17 / D-274.** El cuadre de votos no se relaja. Excepción única: CERA derivado de Ceuta y Melilla, solo si no es negativo, ≤ 2 % del total oficial, con participación menor que la de las mesas y exclusión documentada con sha256.
- **D-18.** Sin estudios ni propuestas de contenido por iniciativa propia: solo criterio técnico y opciones. No proponer análisis fuera del objetivo (simulación D'Hondt descartada).
- **D-52 / D-46.** Autorización por campaña con ficha, gasto semanal visible, topes de coste y reintentos, caducidad y exclusiones.
- **D-165.** Nomenclatura de fases P (arriba).
- **D-217 / D-307.** Plan de mejora del 28-11 aprobado por bloques (T-511 a T-554). Decisiones del 11-12: el relevo de chats solo avisa al pasar el tope; DOI solo en versiones grandes y el Zenodo real con frase; el job único P21-P26 se absorbe en el ejecutor único (T-543, solo diseño, sin tocar `.github/`); binarios fuera del árbol esperan a la nueva versión de Deslinde; recortar workflows tras el ejecutor único; ajustes de GitHub (T-551) los aplica el propietario.
- **D-268 / D-275 / D-305.** Escalera de Deslinde en orden y sin umbrales por territorio; Las Palmas y Santa Cruz de Tenerife mantienen sus exentos con la desviación declarada en el certificado y aviso en la web.
- **D-286.** Modelo autónomo: el propietario da directrices (3 opciones, elige una); luego se ejecuta, fusiona, revierte y relanza sin consultar, dentro de la ficha semanal. Excepción: criterios del motor.
- **D-287 / D-290.** Revisor humano solo en lo irreversible (entorno `irreversible`): poda de R2 y Zenodo real. `llaves_r2_jobs.tsv` solo crece con aprobación del propietario.
- **D-289 / D-292.** Si el candidato reproduce lo publicado y gana el pulido, el mapa se actualiza. No hay P40 de un territorio regenerado sin los votos recalculados (P77) de ese mapa.
- **D-293 / D-295 / D-296.** Raíz de 7 carpetas; huella por nombre lógico; los contratos de época congelan por contenido sus 52 bases.
- **D-294.** Cargar los resultados oficiales del 29-11-2026 con el patrón de 2023 (T-753, #1422) cuando el BOE o Interior los publiquen.
- **D-298 / D-303.** 2011-11: León, Lugo, Orense y Asturias salen de «apartadas por votos». Alicante aparte hasta cerrar su conectividad (sección suelta 0301404041; Orihuela aprobada).
- **D-300.** Parte por temas, máximo 15 líneas: titular con hora de Madrid; temas con semáforo 🟢🟡🔴⚪, estado y siguiente paso; «Necesito de ti» numerado con recomendación; próximos 7 días. Sin ids de T ni PR salvo petición.
- **D-301.** Licencia: AGPL-3.0-only más licencia comercial. **D-302** el histórico se presenta como selector en el mapa actual. **D-304** todos los temas arrancan a la vez.
- **D-306.** Contacto del agente de usuario hacia Wikimedia: URL del repositorio. **D-308** informe de normalidad = desviación de población dentro de suelo y techo, resultado determinista, escaños y votos perdidos en rango frente a la línea base publicada. **D-309** si el repositorio deja de ser público, la CI y las campañas corren en un runner propio.
- **D-310.** Este recorte del plan.

## Cola real (verificada contra `main` el 15-12; el resto de filas de T-xx del plan antiguo están hechas, superadas o son historia)
| Trabajo | Siguiente acción | ¿Frase del propietario? |
|---|---|---|
| `main` en rojo por sha de R2 de Galicia (`galicia_parlamento_2024_*_mesas.csv`) | Arreglar el sha esperado o la copia; bloquea las PR #1520, #1523, #1575 y #1589 | No |
| P40 de aut08 (`P40_PUERTA_04_PENDIENTE`) | Operador: puertas 03/04 y relanzar P40 | Sí, lanzar/publicar |
| T-655 puerta de validación como acción compuesta | Implementador; después borrar sus ejecuciones | No |
| T-673 P10 con un solo commit de preparación y evaluación | Implementador (Sonnet) | No |
| T-759 control de gasto con la facturación real de GitHub | Implementador: leer la facturación por REST y compararla con D-46 | No |
| T-278/285/302/320 borrado de releases y almacenes | Operador: comprobar en vivo las 51 claves y borrar los 9 releases borrador | Sí, puerta `irreversible` |
| T-679 `CLAUDE.md` bajo 50 líneas | Pasar reglas a pruebas, guardas o hooks | Sí (D-272 cambia reglas del propietario) |
| T-551 / T-677 ajustes de GitHub | El propietario los aplica con `documentacion/GUIA_AJUSTES_GITHUB.md`; después activar los límites de roles | Sí, lo hace él |
| T-549, T-517, T-520, T-524, T-525, T-636 | Abrir cuando el ejecutor único (diseño hecho, #1526) lo permita | No |
| T-514 tablero y fichas | Generador (#1367) y 16 fichas (#1512) hechos; decidir el resto | No |
| T-532 DOI real | Solo tras una versión grande y con frase | Sí |
| #1422 T-753 resultados 2026 | Borrador `no-automerge`; fusionar `main` cuando haya dato oficial | Sí, fusión |
| #1582 histórico autonómico (ensayo) | Corregir `ANTERIOR` de `p00-campana.yml` 1.5.8 y fusionar con el Operador | No |
| #1588 validación P00 | Solo diferencia: no se fusiona; dejar en borrador | No |
| Histórico de épocas: Alicante, revisión previa, P40 y Zenodo | Alicante (ensayo y real), después revisión previa y publicación con la puerta irreversible | Sí, frase propia |
| Autonómicas: Asturias (aviso CERA en la web), Extremadura (credenciales de prensa), ficheros oficiales desde el Mac | Ver ESTADO.md tema 2 | Sí (Mac y credenciales) |

## Propuestas sin asignar
Comparador entre legislaturas en el visor; datos abiertos y ficha pública por distrito (licencia de datos por decidir, recomendada CC BY 4.0); reproducción por un tercero; metodología pública en lenguaje llano; histórico de autonómicas del ciclo anterior; provincias difíciles del motor (criterio del motor: decide el propietario); Europeas como agregación; municipales en ciudades grandes (cambia la unidad atómica de P24).
