# Suite de pruebas DDD R015.
# T-754 (D-295): los paquetes del motor (ddd_core, ddd_motor2, herramientas…) viven en motor/; las pruebas corren desde la
# raíz del repositorio, así que motor/ va en sys.path (en la CI también lo pone PYTHONPATH=/app/motor de operacion/Dockerfile).
import sys as _sys
from pathlib import Path as _Path

_MOTOR = str(_Path(__file__).resolve().parents[1] / "motor")
if _MOTOR not in _sys.path:
    _sys.path.append(_MOTOR)
