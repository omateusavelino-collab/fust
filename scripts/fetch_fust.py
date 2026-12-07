#!/usr/bin/env python
"""Lê o Painel FUST do BNDES (Power BI público) e grava data/fust_bndes.json.

Uso:  python scripts/fetch_fust.py [--saida data/fust_bndes.json] [--so verificado]
Falha de um campo "candidato" NÃO derruba a execução: o último valor bom é mantido.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import pbi                      # noqa: E402
from campos import CAMPOS       # noqa: E402
from dsr import decode          # noqa: E402


def extrair(run=pbi.run_query, so=None):
    bn, bn_uf, bn_prov, status = {}, {}, {}, {}
    for cid, tipo, mk, parse in CAMPOS:
        if so and tipo != so:
            status[cid] = {"tipo": tipo, "status": "pendente"}
            continue
        try:
            rows = decode(run(mk()))
            if not rows:
                raise ValueError("consulta sem linhas")
            out = parse(rows)
            bn_uf.update(out.pop("_bn_uf", {}))
            bn_prov.update(out.pop("_bn_prov", {}))
            vals = {k: v for k, v in out.items() if v is not None}
            bn.update(vals)
            status[cid] = {"tipo": tipo, "status": "ok", "chaves": sorted(vals)}
        except Exception as e:  # noqa: BLE001
            status[cid] = {"tipo": tipo, "status": "erro", "erro": str(e)[:300]}
            print(f"[aviso] {cid}: {e}", file=sys.stderr)
    return bn, bn_uf, bn_prov, status


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saida", default="data/fust_bndes.json")
    ap.add_argument("--so", choices=["verificado", "candidato"])
    a = ap.parse_args()
    saida = pathlib.Path(a.saida)
    antigo = json.loads(saida.read_text("utf-8")) if saida.exists() else {}

    try:
        atualizacao = pbi.model_info()["package"]["LastRefreshTime"]
    except Exception as e:  # noqa: BLE001
        print(f"[aviso] modelsAndExploration: {e}", file=sys.stderr)
        atualizacao = antigo.get("fonte", {}).get("atualizacao_modelo_pbi")

    bn, bn_uf, bn_prov, status = extrair(so=a.so)
    if not any(s["status"] == "ok" for s in status.values()):
        sys.exit("Nenhuma consulta funcionou; JSON anterior mantido.")

    # mantém o último valor bom de campos que falharam nesta rodada
    out = {
        "schema_version": 1,
        "extraido_em": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "fonte": {"nome": "Painel FUST — BNDES (Power BI)", "url": pbi.VIEW_URL,
                  "atualizacao_modelo_pbi": atualizacao},
        "bn": {**antigo.get("bn", {}), **bn},
        "bn_uf": bn_uf or antigo.get("bn_uf", {}),
        "bn_prov": bn_prov or antigo.get("bn_prov", {}),
        "campos": status,
    }
    # sem mudança nos dados -> mantém a data da leitura anterior (evita commit diário à toa)
    if antigo:
        sem_data = lambda d: {k: v for k, v in d.items() if k != "extraido_em"}  # noqa: E731
        if sem_data(antigo) == sem_data(out):
            out["extraido_em"] = antigo["extraido_em"]
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(out, ensure_ascii=False, indent=2), "utf-8")
    ok = sum(s["status"] == "ok" for s in status.values())
    print(f"{ok}/{len(status)} consultas ok -> {saida}")


if __name__ == "__main__":
    main()
