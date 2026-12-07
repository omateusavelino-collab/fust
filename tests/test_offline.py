"""Valida decodificador, construtores e parsers contra respostas reais do HAR (samples/)."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import campos                      # noqa: E402
from dsr import decode              # noqa: E402
from fetch_fust import extrair      # noqa: E402

S = {p.stem: json.loads(p.read_text("utf-8")) for p in (ROOT / "samples").glob("*.json")}


def _strip(cmd):
    """Compara só From + Select (ignora Where duplicado e nomes locais)."""
    q = cmd["SemanticQueryDataShapeCommand"]["Query"]

    def limpa(x):
        if isinstance(x, dict):
            return {k: limpa(v) for k, v in x.items() if k not in ("Name", "NativeReferenceName")}
        if isinstance(x, list):
            return [limpa(i) for i in x]
        return x
    return limpa(q["From"]), limpa(q["Select"])


def test_consultas_iguais_ao_har():
    mk = {c[0]: c[2] for c in campos.CAMPOS}
    for cid, s in S.items():
        assert _strip(mk[cid]()) == _strip(s["command"]), cid


def test_extracao_completa():
    def fake(cmd):
        sig = _strip(cmd)
        for s in S.values():
            if _strip(s["command"]) == sig:
                return s["data"]
        raise RuntimeError("sem amostra")
    bn, _, _, st = extrair(run=fake, so="verificado")
    assert bn["mun"] == 1413 and bn["prov"] == 494
    assert (bn["favelas"], bn["escolas"], bn["rurais"], bn["erbs"]) == (702, 3396, 21, 618)
    assert round(bn["km"], 2) == 15135.41 and round(bn["lares"], 2) == 781304.45
    assert round(bn["invest"], 2) == 3502012720.60
    assert bn["munPorRegiao"]["Sul"] == 600
    assert bn["pontos"] == {"direto": 1263, "indireto": 270, "nr": 281}
    assert all(v["status"] == "ok" for k, v in st.items() if v["tipo"] == "verificado")


def test_parsers_candidatos():
    r = campos.p_porte([["Média", 349], ["Pequena", 289], ["Grande", 15], ["Micro", 7]])
    assert r["porte"][0] == {"n": "Média", "v": 349}
    r = campos.p_porte([[349, "Média"], [289, "Pequena"], [15, "Grande"], [7, "Micro"]])
    assert r["porte"][0] == {"n": "Média", "v": 349} and round(r["mpme"], 3) == 0.977
    assert decode({"dsr": {"DataShapes": []}}) == []
    import datetime as dt
    ms = int(dt.datetime(2024, 5, 1, tzinfo=dt.timezone.utc).timestamp() * 1000)
    assert campos.p_aprov_data([[ms, 10], [ms, 5]]) == {"anos": ["2024"], "aprovAno": [15.0]}
    r = campos.p_aprov_prog([["ZAAZ", "Programa 1", 2], ["ZAAZ", "Programa 2", 3]])
    assert r["_bn_prov"] == {"ZAAZ": [2.0, 3.0]} and r["p1"] == 2.0 and r["p2"] == 3.0


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f()
            print("ok", n)
