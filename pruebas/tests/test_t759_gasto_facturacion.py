"""T-759: gasto semanal real frente al tope de D-46, con datos sintéticos."""
import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "motor/herramientas"))
import gasto_facturacion as g  # noqa: E402


def item(dia, q, usd=0.0, prod="Actions", unit="Minutes", repo="DiputadodeDistrito"):
    return {"date": f"{dia}T00:00:00Z", "product": prod, "unitType": unit,
            "quantity": q, "netAmount": usd, "repositoryName": repo}


def test_semana_lunes_a_domingo():
    assert g.semana(date(2026, 12, 15)) == (date(2026, 12, 14), date(2026, 12, 20))


def test_suma_solo_actions_de_la_semana():
    ini, fin = g.semana(date(2026, 12, 15))
    datos = {"usageItems": [item("2026-12-14", 6000, 1.5), item("2026-12-20", 4600, 2.0),
                            item("2026-12-13", 9999), item("2026-12-15", 50, prod="Packages"),
                            item("2026-12-16", 1, unit="GigabyteHours")]}
    r = g.calcular(datos, ini, fin)
    assert r["minutos"] == 10600 and r["usd_netos"] == 3.5
    assert r["porcentaje"] == 70.7 and r["estado"] == "aviso"


def test_estados_y_filtro_repo():
    ini, fin = g.semana(date(2026, 12, 15))
    assert g.calcular({"usageItems": [item("2026-12-15", 100)]}, ini, fin)["estado"] == "ok"
    assert g.calcular({"usageItems": [item("2026-12-15", 15001)]}, ini, fin)["estado"] == "tope"
    d = {"usageItems": [item("2026-12-15", 100, repo="otro")]}
    assert g.calcular(d, ini, fin, repo="jfmurciego/DiputadodeDistrito")["minutos"] == 0


def test_main_json_y_errores(tmp_path, capsys):
    f = tmp_path / "u.json"
    f.write_text(json.dumps({"usageItems": [item("2026-12-15", 12000)]}))
    assert g.main(["--json", str(f), "--fecha", "2026-12-15"]) == 1
    assert '"porcentaje": 80.0' in capsys.readouterr().out
    assert g.main(["--json", str(tmp_path / "no.json")]) == 2
    assert "::error::" in capsys.readouterr().out
    assert g.main([]) == 2


def test_gh_403_mensaje_claro(monkeypatch, capsys):
    class R:
        returncode, stdout, stderr = 1, "", "HTTP 403: Resource not accessible"
    monkeypatch.setattr(g.subprocess, "run", lambda *a, **k: R())
    assert g.main(["--usuario", "x"]) == 2
    assert "--json" in capsys.readouterr().out
