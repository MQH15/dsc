"""API SIMULADA de características de tarjetas de crédito (Banco Horizonte, entidad ficticia).

Es la "API de productos" de proyecto/03-corpus-y-api.md §2, implementada como funciones Python sobre un JSON local
generado desde proyecto/datos-maestros.yaml. No se conecta a ningún sistema real (regla del Lab 4).

Organización (patrón del lab-spec del Lab 4 y de s08/nativeTools.ipynb):
- Funciones PURAS (reciben el catálogo y devuelven un dict): se prueban sin LLM.
    obtener_listado, buscar_caracteristicas, evaluar_requisitos, calcular_cuotas
- Wrappers @tool (nombre, descripción y parámetros Annotated + Field): los registra el agente.
    listar_tarjetas, consultar_caracteristicas, evaluar_elegibilidad, simular_cuotas
  Cada wrapper usa el catálogo cargado con inicializar(), registra la invocación y devuelve JSON (como el docente).

Contrato común de respuesta: {"estado": "OK" | "ERROR" | "NO_ENCONTRADO", "mensaje": str, "sugerencias": list,
"datos": ..., "simulado": True}.
"""

from __future__ import annotations

import json
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Annotated

import yaml
from agent_framework import tool
from pydantic import Field

from copiloto import telemetria
from copiloto.telemetria import tracer

TIPOS_TRABAJADOR = ("dependiente", "independiente")
EDAD_MIN_VALIDA, EDAD_MAX_VALIDA = 18, 100
AVISO_SIMULACION = "Resultado SIMULADO con datos ficticios de Banco Horizonte; no es una oferta ni una aprobación."

# Estado del módulo: catálogo cargado y registro de invocaciones (insumo de observabilidad, Lab 6)
_CATALOGO: dict | None = None
REGISTRO_INVOCACIONES: list[dict] = []

# Registro de tool calls del Lab 5 (evidencia para Tool Selection del LLM-as-a-Judge). Lo llenan las tools al
# ejecutarse REALMENTE (no cuando el agente las menciona): las 4 de la API en _ejecutar y buscar_documentos en
# copiloto/rag/tool_rag.py. Se vacía con registro_tools.clear() antes de cada caso (misma lista, no se reasigna).
registro_tools: list[dict] = []


# =====================================================================================================
# Datos: catálogo JSON generado desde los datos maestros
# =====================================================================================================
def generar_catalogo(ruta_yaml: str | Path) -> dict:
    """Construye el catálogo de la API desde datos-maestros.yaml (ninguna cifra se escribe a mano)."""
    datos = yaml.safe_load(Path(ruta_yaml).read_text(encoding="utf-8"))
    vig = datos["vigencia"]
    productos = {}
    for p in datos["productos"]:
        sufijo = p["product_id"].removeprefix("HZ-TC-")
        productos[p["product_id"]] = {
            "product_id": p["product_id"],
            "nombre": p["nombre"],
            "marca": p["marca"],
            "perfil_objetivo": p["perfil_objetivo"],
            "requisitos": p["requisitos"],
            "linea_credito": p["linea_credito"],
            "tasas": p["tasas"],
            "comisiones": p["comisiones"],
            "seguro_desgravamen_mensual_pct_saldo": p["seguro_desgravamen_mensual_pct_saldo"],
            "programa_beneficios": p["programa_beneficios"],
            "beneficios": p["beneficios"],
            "cuotas": p["cuotas"],
            "dias_pago_disponibles": p["dias_pago_disponibles"],
            "fuentes": [f"HZ-TC-FICHA-{sufijo}", "HZ-TC-TAR-2026"],
        }
    return {
        "banco": datos["banco"]["nombre"],
        "version_datos_maestros": datos["version_datos_maestros"],
        "version_tarifario": vig["version_vigente"],
        "fecha_vigencia": vig["fecha_vigencia"],
        "documentos_requeridos": datos["documentos_requeridos"],
        "productos": productos,
    }


def guardar_catalogo(catalogo: dict, ruta_json: str | Path) -> Path:
    ruta = Path(ruta_json)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(catalogo, ensure_ascii=False, indent=2), encoding="utf-8")
    return ruta


def cargar_catalogo(ruta_json: str | Path) -> dict:
    return json.loads(Path(ruta_json).read_text(encoding="utf-8"))


def inicializar(ruta_json: str | Path) -> dict:
    """Carga el JSON local que usarán las tools registradas en el agente."""
    global _CATALOGO
    _CATALOGO = cargar_catalogo(ruta_json)
    return _CATALOGO


# =====================================================================================================
# Utilidades
# =====================================================================================================
def _respuesta(estado: str, mensaje: str, datos=None, sugerencias: list | None = None) -> dict:
    return {"estado": estado, "mensaje": mensaje, "sugerencias": sugerencias or [], "datos": datos, "simulado": True}


def _normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").strip()


def _ids_validos(catalogo: dict) -> list[str]:
    return list(catalogo["productos"])


def resolver_producto(catalogo: dict, producto: str) -> str | None:
    """Acepta el product_id ('HZ-TC-ORO') o el nombre ('Oro', 'Tarjeta Horizonte Oro'). None si no existe."""
    clave = _normalizar(producto)
    for pid, p in catalogo["productos"].items():
        corto = _normalizar(pid.removeprefix("HZ-TC-"))
        if clave in (_normalizar(pid), _normalizar(p["nombre"]), corto, f"tarjeta {corto}", f"horizonte {corto}"):
            return pid
    return None


def _no_encontrado(catalogo: dict, producto: str) -> dict:
    return _respuesta(
        "NO_ENCONTRADO",
        f"La tarjeta '{producto}' no existe en el catálogo simulado de Banco Horizonte.",
        sugerencias=[f"{pid} ({p['nombre']})" for pid, p in catalogo["productos"].items()],
    )


# =====================================================================================================
# Funciones PURAS (se prueban sin LLM)
# =====================================================================================================
def obtener_listado(catalogo: dict, marca: str | None = None) -> dict:
    """Lista las tarjetas del catálogo, opcionalmente filtradas por marca (Visa / Mastercard)."""
    if marca is not None and (not isinstance(marca, str) or not marca.strip()):
        return _respuesta("ERROR", "La marca debe ser un texto no vacío (por ejemplo, 'Visa' o 'Mastercard').")
    productos = [
        {"product_id": p["product_id"], "nombre": p["nombre"], "marca": p["marca"], "perfil_objetivo": p["perfil_objetivo"]}
        for p in catalogo["productos"].values()
        if marca is None or _normalizar(p["marca"]) == _normalizar(marca)
    ]
    if not productos:
        marcas = sorted({p["marca"] for p in catalogo["productos"].values()})
        return _respuesta("NO_ENCONTRADO", f"No hay tarjetas de la marca '{marca}'.", sugerencias=marcas)
    return _respuesta("OK", f"{len(productos)} tarjeta(s) en el catálogo simulado.", datos=productos)


def buscar_caracteristicas(catalogo: dict, producto: str) -> dict:
    """Condiciones vigentes de una tarjeta: requisitos, línea, tasas, comisiones, beneficios y cuotas."""
    if not isinstance(producto, str) or not producto.strip():
        return _respuesta("ERROR", "Indica la tarjeta (product_id o nombre).", sugerencias=_ids_validos(catalogo))
    pid = resolver_producto(catalogo, producto)
    if pid is None:
        return _no_encontrado(catalogo, producto)
    datos = dict(catalogo["productos"][pid])
    datos["version_tarifario"] = catalogo["version_tarifario"]
    datos["fecha_vigencia"] = catalogo["fecha_vigencia"]
    return _respuesta("OK", f"Características vigentes de {datos['nombre']} (tarifario {catalogo['version_tarifario']}).", datos=datos)


def evaluar_requisitos(catalogo: dict, ingreso_neto: float, edad: int, tipo_trabajador: str,
                       antiguedad_meses: int) -> dict:
    """Compara el perfil con los requisitos de cada tarjeta. NO es una aprobación (la decide Riesgos)."""
    errores = []
    if not isinstance(ingreso_neto, (int, float)) or isinstance(ingreso_neto, bool) or ingreso_neto < 0:
        errores.append("ingreso_neto debe ser un número mayor o igual a 0")
    if not isinstance(edad, int) or isinstance(edad, bool) or not EDAD_MIN_VALIDA <= edad <= EDAD_MAX_VALIDA:
        errores.append(f"edad debe ser un entero entre {EDAD_MIN_VALIDA} y {EDAD_MAX_VALIDA}")
    tipo = _normalizar(tipo_trabajador) if isinstance(tipo_trabajador, str) else ""
    if tipo not in TIPOS_TRABAJADOR:
        errores.append(f"tipo_trabajador debe ser uno de {list(TIPOS_TRABAJADOR)}")
    if not isinstance(antiguedad_meses, int) or isinstance(antiguedad_meses, bool) or antiguedad_meses < 0:
        errores.append("antiguedad_meses debe ser un entero mayor o igual a 0")
    if errores:
        return _respuesta("ERROR", "Datos del perfil inválidos: " + "; ".join(errores) + ".")

    resultados = []
    for p in catalogo["productos"].values():
        r = p["requisitos"]
        ant_min = r["antiguedad_laboral_meses_dependiente"] if tipo == "dependiente" else r["antiguedad_actividad_meses_independiente"]
        incumple = []
        if not r["edad_min"] <= edad <= r["edad_max"]:
            incumple.append(f"edad entre {r['edad_min']} y {r['edad_max']} años")
        if ingreso_neto < r["ingreso_neto_min_mensual"]:
            incumple.append(f"ingreso neto mínimo S/ {r['ingreso_neto_min_mensual']:,.2f}")
        if antiguedad_meses < ant_min:
            incumple.append(f"antigüedad mínima de {ant_min} meses ({tipo})")
        resultados.append({
            "product_id": p["product_id"],
            "nombre": p["nombre"],
            "podria_calificar": not incumple,
            "motivo": "Cumple edad, ingreso y antigüedad." if not incumple else "No cumple: " + "; ".join(incumple) + ".",
        })
    califica = [r["nombre"] for r in resultados if r["podria_calificar"]]
    mensaje = (f"Podría calificar a: {', '.join(califica)}." if califica else "No cumple los requisitos de ninguna tarjeta.")
    mensaje += " No se evaluó la calificación crediticia. No es una aprobación: la evaluación final la realiza Riesgos."
    return _respuesta("OK", mensaje, datos=resultados)


def calcular_cuotas(catalogo: dict, producto: str, monto: float, n_cuotas: int) -> dict:
    """Simulación de compra en cuotas (sistema francés, TEA de compras vigente, sin seguro de desgravamen)."""
    if not isinstance(producto, str) or not producto.strip():
        return _respuesta("ERROR", "Indica la tarjeta (product_id o nombre).", sugerencias=_ids_validos(catalogo))
    pid = resolver_producto(catalogo, producto)
    if pid is None:
        return _no_encontrado(catalogo, producto)
    p = catalogo["productos"][pid]
    if not isinstance(monto, (int, float)) or isinstance(monto, bool) or monto <= 0:
        return _respuesta("ERROR", "El monto debe ser un número mayor que 0.")
    if monto > p["linea_credito"]["max"]:
        return _respuesta("ERROR", f"El monto supera la línea máxima de la {p['nombre']} (S/ {p['linea_credito']['max']:,.2f}).")
    cmin, cmax = p["cuotas"]["min"], p["cuotas"]["max"]
    if not isinstance(n_cuotas, int) or isinstance(n_cuotas, bool) or not cmin <= n_cuotas <= cmax:
        return _respuesta("ERROR", f"La {p['nombre']} permite de {cmin} a {cmax} cuotas.",
                          sugerencias=[f"Usar entre {cmin} y {cmax} cuotas"])
    tea = p["tasas"]["tea_compras"]
    tem = (1 + tea) ** (1 / 12) - 1
    cuota = monto * tem / (1 - (1 + tem) ** -n_cuotas)
    total = cuota * n_cuotas
    datos = {
        "product_id": pid,
        "nombre": p["nombre"],
        "monto": round(float(monto), 2),
        "n_cuotas": n_cuotas,
        "tea_compras_pct": round(tea * 100, 2),
        "tem_pct": round(tem * 100, 4),
        "cuota": round(cuota, 2),
        "total": round(total, 2),
        "interes": round(total - monto, 2),
        "nota": "No incluye el seguro de desgravamen ni otras comisiones. " + AVISO_SIMULACION,
        "fuentes": ["API simulada de productos", f"HZ-TC-TAR-2026 (TEA de compras, versión {catalogo['version_tarifario']})"],
    }
    return _respuesta("OK", f"Simulación: {n_cuotas} cuotas de S/ {datos['cuota']:,.2f}.", datos=datos)


# =====================================================================================================
# Wrappers @tool (los registra el agente)
# =====================================================================================================
def _catalogo() -> dict:
    if _CATALOGO is None:
        raise RuntimeError("Catálogo no cargado: llamar a api.inicializar(ruta_json) antes de usar las tools.")
    return _CATALOGO


def _ejecutar(nombre_tool: str, funcion, **params) -> str:
    """Ejecuta la función pura, registra la invocación y devuelve JSON. Nunca lanza excepciones al agente."""
    registro_tools.append({"tool_name": nombre_tool, "arguments": dict(params)})  # Lab 5: evidencia de ejecución
    inicio = time.perf_counter()

    # Lab 6: un span por Tool (tool.<nombre>) alrededor de la lógica existente, como el ejemplo de clima
    with tracer.start_as_current_span(f"tool.{nombre_tool}") as span:
        telemetria.atributos_base(span)
        span.set_attribute("tool.name", nombre_tool)
        span.set_attribute("tool.source", "API simulada de productos (JSON local)")
        for clave, valor in params.items():
            span.set_attribute(f"tool.input.{clave}", "null" if valor is None else valor)

        excepcion = None
        try:
            resultado = funcion(_catalogo(), **params)
        except Exception as error:  # el agente siempre recibe una respuesta con el contrato de error
            excepcion = error
            resultado = _respuesta("ERROR", f"Error interno de la tool simulada: {type(error).__name__}.")
        REGISTRO_INVOCACIONES.append({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "tool": nombre_tool,
            "params": params,
            "estado": resultado["estado"],
            "latencia_ms": round((time.perf_counter() - inicio) * 1000, 2),
        })
        print(f"[Tool ejecutada] {nombre_tool}: {params} → {resultado['estado']}")
        salida = json.dumps(resultado, ensure_ascii=False)

        span.set_attribute("tool.output.contract_status", resultado["estado"])
        span.set_attribute("tool.output.text", telemetria.recortar(salida))
        span.set_attribute("tool.output.length", len(salida))
        if isinstance(resultado.get("datos"), list):
            span.set_attribute("tool.output.results_count", len(resultado["datos"]))
        if excepcion is not None:  # la excepción no se propaga al agente, pero queda registrada en la traza
            telemetria.marcar_error(span, excepcion, "tool.status")
        else:
            span.set_attribute("tool.status", "success")
        span.set_attribute("tool.duration_ms", telemetria.duracion_ms(inicio))
        return salida


@tool(
    name="listar_tarjetas",
    description="Lista las tarjetas de crédito del catálogo SIMULADO de Banco Horizonte (opcionalmente por marca). "
                "Úsala cuando no se sepa qué tarjetas existen o el especialista nombre una tarjeta no reconocida.",
    approval_mode="never_require",
)
def listar_tarjetas(
    marca: Annotated[str | None, Field(description="Marca para filtrar: 'Visa' o 'Mastercard'. Omitir para todas.")] = None,
) -> str:
    return _ejecutar("listar_tarjetas", obtener_listado, marca=marca)


@tool(
    name="consultar_caracteristicas",
    description="Devuelve las condiciones VIGENTES de una tarjeta (requisitos, línea, tasas, comisiones, membresía, "
                "beneficios, cuotas y días de pago) desde la API simulada. Úsala para cifras de una tarjeta concreta "
                "y para comparar tarjetas (una llamada por tarjeta).",
    approval_mode="never_require",
)
def consultar_caracteristicas(
    product_id: Annotated[str, Field(description="Tarjeta: HZ-TC-CLASICA, HZ-TC-ORO, HZ-TC-PLATINUM o HZ-TC-CASHBACK "
                                                 "(también acepta el nombre, por ejemplo 'Oro').")],
) -> str:
    return _ejecutar("consultar_caracteristicas", buscar_caracteristicas, producto=product_id)


@tool(
    name="evaluar_elegibilidad",
    description="Compara el perfil de un cliente con los requisitos de cada tarjeta e indica a cuáles PODRÍA "
                "calificar y por qué. No es una aprobación. Úsala solo cuando conozcas los 4 datos del perfil.",
    approval_mode="never_require",
)
def evaluar_elegibilidad(
    ingreso_neto: Annotated[float, Field(description="Ingreso neto mensual del cliente en soles (>= 0).")],
    edad: Annotated[int, Field(description="Edad del cliente en años (18 a 100).")],
    tipo_trabajador: Annotated[str, Field(description="'dependiente' o 'independiente'.")],
    antiguedad_meses: Annotated[int, Field(description="Meses de antigüedad laboral (dependiente) o de actividad (independiente).")],
) -> str:
    return _ejecutar("evaluar_elegibilidad", evaluar_requisitos, ingreso_neto=ingreso_neto, edad=edad,
                     tipo_trabajador=tipo_trabajador, antiguedad_meses=antiguedad_meses)


@tool(
    name="simular_cuotas",
    description="Simula una compra en cuotas con la TEA de compras vigente de la tarjeta (sistema francés): devuelve "
                "TEA, TEM, cuota, total e interés. Úsala SIEMPRE que pregunten cuánto pagaría por cuota o en total.",
    approval_mode="never_require",
)
def simular_cuotas(
    product_id: Annotated[str, Field(description="Tarjeta: HZ-TC-CLASICA, HZ-TC-ORO, HZ-TC-PLATINUM o HZ-TC-CASHBACK.")],
    monto: Annotated[float, Field(description="Monto de la compra en soles (> 0 y <= línea máxima de la tarjeta).")],
    n_cuotas: Annotated[int, Field(description="Número de cuotas (2 a 36; Cashback 2 a 24).")],
) -> str:
    return _ejecutar("simular_cuotas", calcular_cuotas, producto=product_id, monto=monto, n_cuotas=n_cuotas)


TOOLS_API = [listar_tarjetas, consultar_caracteristicas, evaluar_elegibilidad, simular_cuotas]
