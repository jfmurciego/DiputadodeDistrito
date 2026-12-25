"""Biblioteca común mínima del motor: utilidades que hoy se reimplementan en decenas de herramientas (M-A8-11, fase 1).

PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
CAMBIOS: 1.0.0 — fichero nuevo.
MOTIVO: la auditoría a8 (H-A8-03) contó 112 `def *sha256*` locales con solo 55 cuerpos distintos; la semántica de «calcular un sha256» (qué
  pasa con un fichero que falta, un directorio, un tamaño de bloque) estaba repartida en decenas de variantes. Este paquete es el
  sitio único; `pruebas/tests/test_no_mas_copias_sha256.py` impide que las copias vuelvan a crecer.
ANTERIOR: ninguna (fichero nuevo)
CONTIENE: `ddd_comun.hashing` (sha256 de bytes, de texto y de fichero). Solo biblioteca estándar y sin red: es importable desde cualquier
  capa del motor (`herramientas`, `ddd_core`, `modulos`) sin arrastrar dependencias.
NO LO IMPORTAN (hasta la fase 2): `ddd_core`, los ocho `modulos/0N_*.py`, `ddd_motor2`, `ddd_ensemble` ni Deslinde. La huella de M05 es el cierre de imports de
  `ddd_core` y la clave de preparación y la huella de motor2 listan ficheros: un `import ddd_comun` en una de esas capas dejaría `hashing.py` fuera de la huella
  y cambiarlo no invalidaría ningún checkpoint. La fase 2 decide si `ddd_comun` entra en esas huellas; hasta entonces lo vigila
  `pruebas/tests/test_no_mas_copias_sha256.py` (`CapasDelMotorNoImportanDddComun`).
IMPORTAR: con `motor/` en `sys.path` (`PYTHONPATH=motor`, o `python -m pip install -e .`). Un guion que se lanza por ruta
  (`python motor/herramientas/x.py`) pone `motor/` en `sys.path` él mismo antes de importar, como hace con `ddd_core`.
"""

__version__ = "1.0.0"
