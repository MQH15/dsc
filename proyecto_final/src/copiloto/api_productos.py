"""API simulada de características de productos (FastAPI).

Se puede levantar como servicio independiente:
    uvicorn copiloto.api_productos:app --port 8001 --app-dir src

o usarse en proceso (las herramientas la invocan vía httpx + ASGITransport,
de modo que la llamada siempre atraviesa la capa HTTP/validación de la API).
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from .config import API_DATA

app = FastAPI(
    title="API simulada de productos - Banco Aurora (ficticio)",
    version="1.0.0",
    description="Características, tarifas y simulador de cuotas. Datos 100% sintéticos.",
)


@lru_cache(maxsize=1)
def _catalogo() -> dict:
    with open(API_DATA, encoding="utf-8") as f:
        return json.load(f)


def _producto(product_id: str) -> dict:
    prods = _catalogo()["productos"]
    if product_id not in prods:
        raise HTTPException(status_code=404, detail=f"Producto '{product_id}' no existe. Disponibles: {sorted(prods)}")
    return {"product_id": product_id, **prods[product_id]}


@app.get("/health")
def health():
    return {"status": "ok", "version_tarifario": _catalogo()["_meta"]["version_tarifario"]}


@app.get("/productos")
def listar_productos(categoria: Optional[str] = Query(default=None)):
    prods = _catalogo()["productos"]
    out = [
        {"product_id": pid, "nombre": p["nombre"], "categoria": p["categoria"]}
        for pid, p in prods.items()
        if categoria is None or p["categoria"] == categoria
    ]
    return {"version_tarifario": _catalogo()["_meta"]["version_tarifario"], "productos": out}


@app.get("/productos/{product_id}")
def obtener_producto(product_id: str):
    p = _producto(product_id)
    return {"version_tarifario": _catalogo()["_meta"]["version_tarifario"], "moneda": "PEN", **p}


@app.get("/comparar")
def comparar(ids: str = Query(..., description="product_ids separados por coma")):
    lista = [i.strip() for i in ids.split(",") if i.strip()]
    if len(lista) < 2:
        raise HTTPException(status_code=422, detail="Se requieren al menos 2 productos para comparar.")
    return {"version_tarifario": _catalogo()["_meta"]["version_tarifario"], "productos": [_producto(i) for i in lista]}


class SimulacionIn(BaseModel):
    product_id: str
    monto: float = Field(gt=0, description="Monto a financiar en soles")
    plazo_meses: int = Field(gt=0, le=480)
    tea_pct: Optional[float] = Field(default=None, description="TEA a usar; por defecto la referencial")


def cuota_francesa(monto: float, tea_pct: float, n: int) -> tuple[float, float]:
    """Devuelve (TEM %, cuota mensual) con el método francés."""
    tem = (1 + tea_pct / 100) ** (1 / 12) - 1
    cuota = monto * tem / (1 - (1 + tem) ** (-n)) if tem > 0 else monto / n
    return tem * 100, cuota


@app.post("/simulador/cuota")
def simular_cuota(body: SimulacionIn):
    p = _producto(body.product_id)
    if p["tipo"] != "activo" or "tea_referencial_pct" not in p["tasas"]:
        raise HTTPException(status_code=422, detail=f"El producto '{body.product_id}' no es un crédito simulable.")
    cond, tasas = p["condiciones"], p["tasas"]
    errores = []
    if body.monto < cond["monto_minimo"] or body.monto > cond["monto_maximo"]:
        errores.append(f"El monto debe estar entre S/ {cond['monto_minimo']:,.2f} y S/ {cond['monto_maximo']:,.2f}.")
    if body.plazo_meses < cond["plazo_min_meses"] or body.plazo_meses > cond["plazo_max_meses"]:
        errores.append(f"El plazo debe estar entre {cond['plazo_min_meses']} y {cond['plazo_max_meses']} meses.")
    tea = body.tea_pct if body.tea_pct is not None else tasas["tea_referencial_pct"]
    if not (tasas["tea_min_pct"] <= tea <= tasas["tea_max_pct"]):
        errores.append(f"La TEA debe estar entre {tasas['tea_min_pct']}% y {tasas['tea_max_pct']}%.")
    if errores:
        raise HTTPException(status_code=422, detail=" ".join(errores))

    tem_pct, cuota = cuota_francesa(body.monto, tea, body.plazo_meses)
    desg = p["comisiones"].get("desgravamen_mensual_pct_saldo", 0.0)
    seguro_mes1 = body.monto * desg / 100
    total_pagado = cuota * body.plazo_meses
    return {
        "product_id": body.product_id,
        "nombre": p["nombre"],
        "monto": round(body.monto, 2),
        "plazo_meses": body.plazo_meses,
        "tea_pct": tea,
        "tem_pct": round(tem_pct, 4),
        "cuota_sin_seguro": round(cuota, 2),
        "seguro_desgravamen_mes1": round(seguro_mes1, 2),
        "cuota_aprox_con_desgravamen_mes1": round(cuota + seguro_mes1, 2),
        "total_intereses": round(total_pagado - body.monto, 2),
        "total_pagado_sin_seguros": round(total_pagado, 2),
        "metodo": "francés (cuota fija)",
        "aviso": "Simulación referencial con la TEA referencial del tarifario. No constituye oferta ni aprobación; la tasa final depende de la evaluación crediticia.",
    }


@app.get("/tasa_plazo_fijo")
def tasa_plazo_fijo(plazo_dias: int, monto: float = 0.0):
    p = _producto("deposito_plazo_fijo")
    tabla = p["tasas"]["trea_pct_por_plazo_dias"]
    if str(plazo_dias) not in tabla:
        raise HTTPException(status_code=422, detail=f"Plazos disponibles: {list(tabla)} días.")
    trea = tabla[str(plazo_dias)]
    out = {"plazo_dias": plazo_dias, "trea_pct": trea, "monto_minimo": p["condiciones"]["monto_minimo"]}
    if monto:
        if monto < p["condiciones"]["monto_minimo"]:
            raise HTTPException(status_code=422, detail=f"Monto mínimo S/ {p['condiciones']['monto_minimo']:,.2f}.")
        out["interes_estimado"] = round(monto * ((1 + trea / 100) ** (plazo_dias / 360) - 1), 2)
    return out


def _round_up(x: float) -> float:
    return math.ceil(x * 100) / 100
