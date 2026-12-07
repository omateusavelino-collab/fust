"""Cliente mínimo para relatórios Power BI publicados na web ("Publicar na Web").

Não usa login: a API pública aceita apenas o cabeçalho X-PowerBI-ResourceKey
(o "k" do link app.powerbi.com/view?r=<base64>). Só biblioteca padrão.
"""
from __future__ import annotations

import json
import time
import urllib.request
import uuid

CLUSTER = "https://wabi-brazil-south-b-primary-api.analysis.windows.net"
RESOURCE_KEY = "3b949bb9-a9f7-4d6f-8086-9b0b6d8fb909"   # k do link público
TENANT_ID = "7e2324c6-6925-427e-b56d-4e6eda16752a"      # t do link público
MODEL_ID = 6009420                                       # visto no HAR (conceptualschema)
DATASET_ID = "c551adc0-655a-4d2b-a306-5c46877839b7"
REPORT_ID = "a50f90a7-841e-4d04-801e-9ec9258ef673"
VIEW_URL = "https://app.powerbi.com/view?r=eyJrIjoiM2I5NDliYjktYTlmNy00ZDZmLTgwODYtOWIwYjZkOGZiOTA5IiwidCI6IjdlMjMyNGM2LTY5MjUtNDI3ZS1iNTZkLTRlNmVkYTE2NzUyYSJ9"

# Função de agregação do SemanticQuery
SUM, DISTINCT, MIN, MAX, COUNT = 0, 2, 3, 4, 5

SITUACAO_ATIVA = ["ATIVA", "ATIVA-UTILIZADA"]


# ---------- construtores de consulta ----------
def _src(a):
    return {"SourceRef": {"Source": a}}


def col(a, prop):
    return {"Column": {"Expression": _src(a), "Property": prop}}


def measure(a, prop):
    return {"Measure": {"Expression": _src(a), "Property": prop}}


def agg(a, prop, fn):
    return {"Aggregation": {"Expression": col(a, prop), "Function": fn}}


def sel(expr, name):
    return {**expr, "Name": name, "NativeReferenceName": name}


def where_in(a, prop, values):
    return {"Condition": {"In": {
        "Expressions": [col(a, prop)],
        "Values": [[{"Literal": {"Value": f"'{v}'"}}] for v in values]}}}


def query(entities: dict, select: list, where=None, order_by=None, binding=None):
    """entities = {"o": "Operações - Mapa", ...}  ->  comando SemanticQuery."""
    q = {"Version": 2,
         "From": [{"Name": k, "Entity": v, "Type": 0} for k, v in entities.items()],
         "Select": select}
    if where:
        q["Where"] = where
    if order_by:
        q["OrderBy"] = order_by
    n = len(select)
    if binding is None:
        binding = {"Primary": {"Groupings": [{"Projections": list(range(n))}]},
                   "DataReduction": {"DataVolume": 3, "Primary": {"Top": {"Count": 30000}}},
                   "Version": 1}
    return {"SemanticQueryDataShapeCommand": {"Query": q, "Binding": binding,
                                              "ExecutionMetricsKind": 1}}


def scalar_binding(n):
    return {"Primary": {"Groupings": [{"Projections": list(range(n))}]},
            "DataReduction": {"DataVolume": 3, "Primary": {"Top": {}}}, "Version": 1}


def body(command: dict) -> dict:
    return {"version": "1.0.0",
            "queries": [{"Query": {"Commands": [command]},
                         "CacheKey": json.dumps({"Commands": [command]}, ensure_ascii=False,
                                                separators=(",", ":")),
                         "QueryId": "",
                         "ApplicationContext": {"DatasetId": DATASET_ID,
                                                "Sources": [{"ReportId": REPORT_ID}]}}],
            "cancelQueries": [], "modelId": MODEL_ID}


# ---------- HTTP ----------
def _headers():
    return {"Content-Type": "application/json;charset=UTF-8",
            "Accept": "application/json, text/plain, */*",
            "Origin": "https://app.powerbi.com", "Referer": "https://app.powerbi.com/",
            "X-PowerBI-ResourceKey": RESOURCE_KEY,
            "ActivityId": str(uuid.uuid4()), "RequestId": str(uuid.uuid4()),
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) fust-bndes-powerbi/1.0"}


def _call(req, retries=3):
    for i in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(2 * (i + 1))


def run_query(command: dict) -> dict:
    """Executa uma consulta e devolve results[0].result.data."""
    req = urllib.request.Request(f"{CLUSTER}/public/reports/querydata?synchronous=true",
                                 data=json.dumps(body(command)).encode("utf-8"),
                                 headers=_headers(), method="POST")
    resp = _call(req)
    res = resp["results"][0]["result"]
    if "data" not in res:
        raise RuntimeError(json.dumps(res)[:500])
    return res["data"]


def model_info() -> dict:
    """modelsAndExploration -> traz LastRefreshTime do dataset."""
    req = urllib.request.Request(
        f"{CLUSTER}/public/reports/{RESOURCE_KEY}/modelsAndExploration?preferReadOnlySession=true",
        headers=_headers(), method="GET")
    return _call(req)
