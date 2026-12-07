"""Definição dos campos extraídos do Painel FUST (BNDES / Power BI).

tipo = "verificado"  -> consulta copiada do HAR (resposta conferida offline)
tipo = "candidato"   -> consulta montada a partir do esquema do modelo
                        (colunas/medidas existem; resultado a validar no 1º run)
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

import pbi
from pbi import (DISTINCT, SUM, agg, col, measure, query, scalar_binding, sel,
                 where_in)

SIT = pbi.SITUACAO_ATIVA
MAPA = "Operações - Mapa"
WI = "Operações_WI"


def _nao_nulo(a, prop):
    return {"Condition": {"Not": {"Expression": {"In": {
        "Expressions": [col(a, prop)], "Values": [[{"Literal": {"Value": "null"}}]]}}}}}


def _num(v):
    return None if v is None else float(v)


def _escalar(rows):
    return _num(rows[0][0])


# ------------------------------------------------------------------ VERIFICADOS
def q_municipios():
    return query({"o": MAPA},
                 [sel(agg("o", "Código Município", DISTINCT), "Municípios")],
                 [where_in("o", "Situação", SIT)], binding=scalar_binding(1))


def q_provedores():
    return query({"p": "Provedores Apoiados", "o": MAPA},
                 [sel(agg("p", "CNPJ", DISTINCT), "Provedores")],
                 [where_in("o", "Situação", SIT)], binding=scalar_binding(1))


def q_investimento():
    return query({"o": MAPA},
                 [sel(agg("o", "Investimento Total", SUM), "Financiado")],
                 [where_in("o", "Situação", SIT)], binding=scalar_binding(1))


def q_regioes():
    return query({"o": MAPA},
                 [sel(col("o", "Região"), "Região"),
                  sel(agg("o", "Código Município", DISTINCT), "Municípios")],
                 [{"Condition": {"Not": {"Expression": {"In": {
                     "Expressions": [col("o", "Região")],
                     "Values": [[{"Literal": {"Value": "'N/A'"}}]]}}}}},
                  where_in("o", "Situação", SIT)],
                 binding={"Primary": {"Groupings": [{"Projections": [0, 1]}]},
                          "DataReduction": {"DataVolume": 3, "Primary": {"Top": {}}}, "Version": 1})


def q_pontos():
    return query({"o": MAPA},
                 [sel(col("o", "Modalidade"), "Modalidade"),
                  sel(measure("o", "Lista de Cliente valores"), "Clientes Apoiados"),
                  sel(agg("o", "Tipo de Projeto", 3), "Tipo de Projeto"),
                  sel(col("o", "Longitude"), "Longitude"),
                  sel(col("o", "Latitude"), "Latitude")],
                 [_nao_nulo("o", "Municípios"), where_in("o", "Situação", SIT)],
                 binding={"Primary": {"Groupings": [{"Projections": [0]},
                                                    {"Projections": [1, 2, 3, 4]}]},
                          "DataReduction": {"DataVolume": 6, "Primary": {"OverlappingPointsSample": {
                              "X": {"Index": 3}, "Y": {"Index": 4}}}},
                          "SuppressedJoinPredicates": [1, 2], "Version": 1})


def p_municipios(rows):
    return {"mun": int(_escalar(rows))}


def p_provedores(rows):
    return {"prov": int(_escalar(rows))}


def p_investimento(rows):
    return {"invest": _escalar(rows)}


def p_regioes(rows):
    return {"munPorRegiao": {r[0]: int(r[1]) for r in rows}}


def p_pontos(rows):
    mapa = {"crédito direto": "direto", "crédito indireto": "indireto", "não reembolsável": "nr"}
    out = defaultdict(int)
    for r in rows:
        out[mapa.get(str(r[0]).lower(), str(r[0]))] += 1
    return {"pontos": dict(out)}


# ------------------------------------------------------------------ CANDIDATOS
def _wi(selects, extra=None, group=False):
    where = [where_in("w", "Situação", SIT)] + (extra or [])
    return query({"w": WI}, selects, where, binding=None if group else scalar_binding(len(selects)))


def q_wi_totais():
    return _wi([sel(agg("w", "Valor Aprovado", SUM), "Aprovado"),
                sel(agg("w", "Valor Contratado", SUM), "Contratado"),
                sel(agg("w", "Valor Desembolsado", SUM), "Desembolsado")])


def p_wi_totais(rows):
    a, c, d = rows[0]
    return {"aprov": _num(a), "contr": _num(c), "desemb": _num(d)}


def q_aprov_data():
    return _wi([sel(col("w", "Data de Aprovação"), "Data"),
                sel(agg("w", "Valor Aprovado", SUM), "Aprovado")], group=True)


def p_aprov_data(rows):
    por_ano = defaultdict(float)
    for d, v in rows:
        if d is None or v is None:
            continue
        ano = dt.datetime.fromtimestamp(int(d) / 1000, dt.timezone.utc).year
        por_ano[str(ano)] += float(v)
    anos = sorted(por_ano)
    return {"anos": anos, "aprovAno": [por_ano[a] for a in anos]}


def q_agentes():
    return _wi([sel(agg("w", "Agente Financeiro Abreviado", DISTINCT), "Agentes")])


def p_agentes(rows):
    return {"agentes": int(_escalar(rows))}


def q_aprov_prog():
    return _wi([sel(col("w", "Cliente Abreviado"), "Cliente"),
                sel(col("w", "Programa (1 ou 2)"), "Programa"),
                sel(agg("w", "Valor Aprovado", SUM), "Aprovado")], group=True)


def p_aprov_prog(rows):
    prov, p1, p2, sem = {}, 0.0, 0.0, 0.0
    for cli, prog, v in rows:
        v = float(v or 0)
        idx = 0 if "1" in str(prog) else 1 if "2" in str(prog) else None
        if idx is None:
            continue
        if idx == 0:
            p1 += v
        else:
            p2 += v
        if not cli or str(cli).strip() in ("", "-", "N/A"):
            sem += v if idx == 1 else 0
            continue
        prov.setdefault(cli, [0.0, 0.0])[idx] += v
    return {"p1": p1, "p2": p2, "semProv": sem, "_bn_prov": prov}


def q_invest_uf():
    return query({"o": MAPA},
                 [sel(col("o", "UF Abreviado"), "UF"),
                  sel(agg("o", "Investimento Total", SUM), "Investimento")],
                 [where_in("o", "Situação", SIT)])


def p_invest_uf(rows):
    return {"_bn_uf": {r[0]: float(r[1]) for r in rows if r[0] and r[1]}}


# ---- visuais copiados do HAR (filtros idênticos aos do painel) ----------------
def _mapa_medida(ent, alias, prop, filtros, chave, tipo=float, fn=None):
    """Medida/coluna de outra tabela + filtros em 'Operações - Mapa' (alias o)."""
    def q():
        expr = agg(alias, prop, fn) if fn is not None else measure(alias, prop)
        return query({alias: ent, "o": MAPA}, [sel(expr, prop)],
                     [where_in("o", c, v) for c, v in filtros] + [where_in("o", "Situação", SIT)],
                     binding=scalar_binding(1))

    def p(rows):
        v = _escalar(rows)
        return {chave: None if v is None else (int(v) if tipo is int else v)}
    return q, p


CONECT = "Conectividade Prioritária "           # (sic) nome com espaço no modelo
EXPANS = "Expansão de Redes "
EMERG = "Responsividade a Emergências (emergencial)"
_TRES_CONECT = ["Educação", "Favelas", "Rural"]
_TRES_EXP = ["Banda Larga Fixa", "Banda Larga Móvel (4G e 5G)", "Infra de Banda Larga"]

q_favelas, p_favelas = _mapa_medida("3 2 1 Favelas", "3", "ID Aglomerado Subnormal",
                                    [(CONECT, ["Favelas"])], "favelas", int, fn=DISTINCT)
q_escolas, p_escolas = _mapa_medida("Escolas", "e", "Escola(s)", [(CONECT, ["Educação"])], "escolas", int)
q_rurais, p_rurais = _mapa_medida("Escolas", "e", "Municípios Rural(is) Prioritário(s)",
                                  [(CONECT, ["Rural", "Educação"])], "rurais", int)
q_km, p_km = _mapa_medida("Base Operações", "b", "Km de Fibra Óptica",
                          [(EXPANS, ["Infra de Banda Larga"])], "km")
q_lares, p_lares = _mapa_medida("Base Operações", "b", "Lar(es) Atendido(s)",
                                [(EXPANS, ["Banda Larga Fixa"])], "lares")


def q_erbs():
    return query({"b": "Base Operações", "o": MAPA},
                 [sel(measure("b", "ERBS 4G E 5G"), "ERBS 4G E 5G")],
                 [{"Condition": {"Not": {"Expression": {"In": {
                     "Expressions": [col("o", EXPANS)],
                     "Values": [[{"Literal": {"Value": "'Banda Larga Fixa'"}}],
                                [{"Literal": {"Value": "'Infra de Banda Larga'"}}]]}}}}},
                  where_in("o", "Situação", SIT)], binding=scalar_binding(1))


def p_erbs(rows):
    return {"erbs": int(_escalar(rows))}


# ---- porte dos provedores: mesma visual "Porte do Provedor" SEM o filtro da diretriz ----
def q_porte():
    return query({"p": "Provedores Apoiados", "o": MAPA},
                 [sel(agg("p", "CNPJ do Cliente Final", DISTINCT), "Nº de Provedores"),
                  sel(col("p", "Porte Empresa Abreviado"), "Porte Empresa Abreviado")],
                 [where_in("o", "Situação", SIT)],
                 binding={"Primary": {"Groupings": [{"Projections": [0, 1]}]},
                          "DataReduction": {"DataVolume": 3, "Primary": {"Top": {}}}, "Version": 1})


def p_porte(rows):
    porte = []
    for r in rows:                      # a ordem das colunas na resposta varia: acha o texto e o número
        nome = next((x for x in r if isinstance(x, str)), None)
        qtd = next((x for x in r if isinstance(x, (int, float))), None)
        if nome and qtd is not None:
            porte.append({"n": nome, "v": int(qtd)})
    porte.sort(key=lambda x: -x["v"])
    tot = sum(x["v"] for x in porte)
    mpme = sum(x["v"] for x in porte if x["n"] in ("Micro", "Pequena", "Média"))
    return {"porte": porte, "mpme": mpme / tot if tot else None}


# ---- acessos: tabela "Municípios e Acessos BNDES" (a visual da HAR é filtrada por emergência) ----
def q_acessos():
    return query({"m": "Municípios e Acessos BNDES", "o": MAPA},
                 [sel(agg("m", "Acessos", SUM), "Acessos Apoiados")],
                 [where_in("o", "Situação", SIT)], binding=scalar_binding(1))


def p_acessos(rows):
    return {"acessos": int(_escalar(rows))}


# (id, tipo, construtor, parser)
CAMPOS = [
    ("municipios", "verificado", q_municipios, p_municipios),
    ("provedores", "verificado", q_provedores, p_provedores),
    ("investimento", "verificado", q_investimento, p_investimento),
    ("regioes", "verificado", q_regioes, p_regioes),
    ("pontos_mapa", "verificado", q_pontos, p_pontos),
    ("wi_totais", "candidato", q_wi_totais, p_wi_totais),
    ("aprov_por_ano", "candidato", q_aprov_data, p_aprov_data),
    ("agentes", "candidato", q_agentes, p_agentes),
    ("aprov_por_programa", "candidato", q_aprov_prog, p_aprov_prog),
    ("invest_por_uf", "candidato", q_invest_uf, p_invest_uf),
    ("km", "verificado", q_km, p_km),
    ("lares", "verificado", q_lares, p_lares),
    ("erbs", "verificado", q_erbs, p_erbs),
    ("favelas", "verificado", q_favelas, p_favelas),
    ("escolas", "verificado", q_escolas, p_escolas),
    ("rurais", "verificado", q_rurais, p_rurais),
    ("porte", "candidato", q_porte, p_porte),
]
