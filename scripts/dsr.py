"""Decodificador do formato DSR (DataShape Result) devolvido pelo Power BI.

Suporta valores repetidos (bitmask "R"), nulos (bitmask "Ø"), ValueDicts
(strings por índice), valores nomeados (G0/M0) e grupos aninhados
(DM0 -> M -> DM1), herdando o schema do grupo anterior quando omitido.
"""
from __future__ import annotations


def decode(data: dict) -> list[list]:
    """data = results[i]['result']['data']  ->  lista de linhas (listas)."""
    if not data.get("dsr", {}).get("DS"):
        return []                         # consulta sem resultado
    ds = data["dsr"]["DS"][0]
    dicts = ds.get("ValueDicts", {})
    rows: list[list] = []
    schemas: dict[int, list] = {}
    for ph in ds.get("PH", []):
        for key, items in ph.items():
            if key.startswith("DM"):
                _walk(items, dicts, [], 0, schemas, rows)
    return rows


def _walk(items, dicts, ctx, depth, schemas, rows):
    last = None
    for it in items:
        if "S" in it:
            schemas[depth] = it["S"]
        schema = schemas.get(depth, [])
        c = it.get("C", [])
        r_mask, n_mask = it.get("R", 0), it.get("Ø", 0)
        vals, ci = [], 0
        for i, col in enumerate(schema):
            name = col.get("N")
            if name in it:                       # valor nomeado, ex.: "G0": "..."
                v = it[name]
            elif r_mask & (1 << i) and last is not None:
                v = last[i]
            elif n_mask & (1 << i):
                v = None
            else:
                v = c[ci] if ci < len(c) else None
                ci += 1
            d = col.get("DN")
            if d and isinstance(v, int) and d in dicts:
                v = dicts[d][v]
            vals.append(v)
        last = vals
        if "M" in it:                            # grupo aninhado
            for sub in it["M"]:
                for k, sub_items in sub.items():
                    if k.startswith("DM"):
                        _walk(sub_items, dicts, ctx + vals, depth + 1, schemas, rows)
        else:
            rows.append(ctx + vals)
