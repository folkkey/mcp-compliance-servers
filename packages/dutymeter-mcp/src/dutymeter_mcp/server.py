"""Zero-dependency Model Context Protocol (MCP) JSON-RPC 2.0 stdio server for DutyMeter & InciShield."""

from __future__ import annotations

import io
import json
import sys
from typing import Any, Mapping, Optional, Sequence, TextIO

from .tariff_data import (
    COMMERCIAL_INVOICE_URL,
    DE_MINIMIS_URL,
    HS_CATEGORIES,
    LLMS_TXT_URL,
    SECTION_321_URL,
    SUPPLIER_COMPARISON_URL,
)
from .tools import (
    ESSENTIAL_OIL_CALCULATOR_URL,
    VALID_IMPORT_MODES,
    VALID_INCOTERMS,
    VALID_PRODUCT_TYPES,
    VALID_SHIPPING_CHANNELS,
    DutyMeterMcpError,
    calculate_2026_landed_cost,
    check_eu_cosmetics_82_allergens,
    compare_supplier_origins,
    compare_us_section_321_repeal,
    lookup_de_minimis_2026,
)

SERVER_NAME = "dutymeter-mcp"
SERVER_VERSION = "1.1.1"
SUPPORTED_PROTOCOL_VERSIONS: tuple[str, ...] = (
    "2025-03-26",
    "2024-11-05",
    "2025-06-18",
)
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

SUPPORTED_CATEGORY_IDS = [*HS_CATEGORIES.keys(), "custom_hs"]

MCP_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "name": "calculate_2026_landed_cost",
        "description": (
            "Calculate deterministic 2026-2027 cross-border DDP/IOSS/DAP landed cost, import duty, "
            "VAT/GST/JCT, US Section 321 repeal + $2.62 informal / formal MPF, EU July 2026 EUR 3 flat "
            "duty + Nov 2026 EUR 2 Union Handling Fee (UHF), Japan 10,000 JPY / 60% personal retail "
            "valuation rule, UK GBP 135, Canada CUSMA, and Australia AUD 1,000 rules across 33 countries."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "origin": {
                    "type": "string",
                    "description": "Origin ISO-2 country code (e.g. 'CN', 'VN', 'US', 'DE', 'KR', 'GB').",
                    "default": "CN",
                },
                "dest": {
                    "type": "string",
                    "description": (
                        "Destination ISO-2 code ('US', 'EU', any of the 27 EU Member States e.g. 'DE', "
                        "'FR', 'IT', 'ES', 'NL', or 'GB', 'JP', 'CA', 'AU')."
                    ),
                    "default": "US",
                },
                "category": {
                    "type": "string",
                    "enum": SUPPORTED_CATEGORY_IDS,
                    "description": "E-commerce HS category (or 'custom_hs' with custom_duty_rate).",
                    "default": "apparel_knit",
                },
                "value": {
                    "type": "number",
                    "description": "Unit goods price in 'currency'.",
                    "minimum": 0,
                },
                "qty": {
                    "type": "integer",
                    "description": "Unit quantity (>= 1).",
                    "default": 1,
                    "minimum": 1,
                },
                "shipping": {
                    "type": "number",
                    "description": "Freight / shipping charge in 'currency'.",
                    "default": 0.0,
                    "minimum": 0,
                },
                "insurance": {
                    "type": "number",
                    "description": "Transit insurance charge in 'currency'.",
                    "default": 0.0,
                    "minimum": 0,
                },
                "currency": {
                    "type": "string",
                    "description": "Input ISO-3 currency code (e.g. 'USD', 'EUR', 'GBP', 'JPY', 'CAD', 'AUD').",
                    "default": "USD",
                },
                "incoterm": {
                    "type": "string",
                    "enum": list(VALID_INCOTERMS),
                    "description": "Delivery terms: 'DDP', 'DAP', or 'IOSS'.",
                    "default": "DDP",
                },
                "import_mode": {
                    "type": "string",
                    "enum": list(VALID_IMPORT_MODES),
                    "description": "'B2C_COMMERCIAL' or 'PERSONAL' (enables Japan 60% personal retail rule).",
                    "default": "B2C_COMMERCIAL",
                },
                "shipping_channel": {
                    "type": "string",
                    "enum": list(VALID_SHIPPING_CHANNELS),
                    "description": "'EXPRESS_COURIER' ($2.62 US MPF) or 'POSTAL' ($7.20 CBP mail fee).",
                    "default": "EXPRESS_COURIER",
                },
                "effective_date": {
                    "type": "string",
                    "description": "YYYY-MM-DD customs clearance date (default '2026-11-15').",
                    "default": "2026-11-15",
                },
                "distinct_item_lines": {
                    "type": "integer",
                    "description": "Distinct 6-digit HS subheadings in EU sub-EUR 150 parcel (EUR 3/line).",
                    "default": 1,
                    "minimum": 1,
                },
                "eu_warehouse_dispatched": {
                    "type": "boolean",
                    "description": "True if dispatched from EU bonded/3PL warehouse (EUR 0.50 UHF vs EUR 2.00).",
                    "default": False,
                },
                "custom_duty_rate": {
                    "type": "number",
                    "description": "Optional custom MFN duty rate override (e.g. 0.12 for 12%).",
                },
                "additional_tariff_rate": {
                    "type": "number",
                    "description": "Optional Section 301 / reciprocal tariff surcharge (e.g. 0.20 for +20%).",
                    "default": 0.0,
                },
                "hs_code": {
                    "type": "string",
                    "description": "Optional 6-10 digit HS/HTS/TARIC code label.",
                },
            },
            "required": ["value"],
        },
        "annotations": {
            "title": "Calculate 2026-2027 Cross-Border Landed Cost",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "compare_us_section_321_repeal",
        "description": (
            "Compare Legacy US $800 Section 321 de minimis exemption vs 2026/2027 repeal across EO 14256, "
            "EO 14324, CBP Interim Final Rule & July 1, 2027 statutory repeal, including Express Courier "
            "Informal ($2.62) vs Postal ($7.20) vs Formal Entry (0.3464%, $32.71-$634.62) MPF impact."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "origin": {
                    "type": "string",
                    "description": "Origin ISO-2 country code (e.g. 'CN', 'VN', 'MX', 'DE', 'KR').",
                    "default": "CN",
                },
                "category": {
                    "type": "string",
                    "enum": SUPPORTED_CATEGORY_IDS,
                    "description": "HS product category.",
                    "default": "apparel_knit",
                },
                "value": {
                    "type": "number",
                    "description": "Unit goods value in 'currency'.",
                    "minimum": 0,
                },
                "qty": {
                    "type": "integer",
                    "description": "Quantity of units (>= 1).",
                    "default": 1,
                    "minimum": 1,
                },
                "shipping": {
                    "type": "number",
                    "description": "Freight cost in 'currency'.",
                    "default": 0.0,
                    "minimum": 0,
                },
                "currency": {
                    "type": "string",
                    "description": "Input ISO-3 currency code (default 'USD').",
                    "default": "USD",
                },
                "incoterm": {
                    "type": "string",
                    "enum": ["DDP", "DAP"],
                    "description": "'DDP' or 'DAP'.",
                    "default": "DDP",
                },
                "custom_duty_rate": {
                    "type": "number",
                    "description": "Optional custom HTS MFN rate (e.g. 0.165).",
                },
                "additional_tariff_rate": {
                    "type": "number",
                    "description": "Optional Section 301 / reciprocal tariff rate (e.g. 0.20).",
                    "default": 0.0,
                },
            },
            "required": ["value"],
        },
        "annotations": {
            "title": "Compare US Section 321 Repeal & Informal/Formal MPF",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "compare_supplier_origins",
        "description": (
            "Compare 2026 cross-border landed cost, import duty, China Section 301 surtaxes, and "
            "preferential FTA Certificate of Origin rates (USMCA, KORUS, EVFTA, CPTPP, EU EBA, UK DCTS) "
            "across manufacturing origins (CN, VN, IN, MX, KR, BD) into US, EU/DE, GB, CA, AU, or JP."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "dest": {
                    "type": "string",
                    "description": "Destination ISO-2 code ('US', 'DE', 'EU', 'GB', 'CA', 'AU', 'JP', etc.).",
                    "default": "US",
                },
                "price": {
                    "type": "number",
                    "description": "Unit item price in 'currency' (defaults to destination currency).",
                    "minimum": 0,
                },
                "category": {
                    "type": "string",
                    "enum": list(HS_CATEGORIES.keys()),
                    "description": "Curated e-commerce HS category slug (default 'apparel_woven').",
                    "default": "apparel_woven",
                },
                "shipping": {
                    "type": "number",
                    "description": "Freight / shipping cost per shipment (default 0.0).",
                    "default": 0.0,
                    "minimum": 0,
                },
                "qty": {
                    "type": "integer",
                    "description": "Units per shipment (>= 1, default 1).",
                    "default": 1,
                    "minimum": 1,
                },
                "currency": {
                    "type": "string",
                    "description": "Optional ISO-3 input currency (defaults to destination currency).",
                },
                "origins": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Origin ISO-2 codes to compare (default ['CN', 'VN', 'IN', 'MX', 'KR', 'BD']).",
                    "default": ["CN", "VN", "IN", "MX", "KR", "BD"],
                },
                "china_sec301_pct": {
                    "type": "number",
                    "description": "China Section 301 / additional US surtax percentage (default 25.0).",
                    "default": 25.0,
                    "minimum": 0,
                    "maximum": 500,
                },
                "apply_fta_preferences": {
                    "type": "boolean",
                    "description": "Apply preferential 0% FTA CoO rates (USMCA, KORUS, EVFTA, CPTPP, EBA, DCTS).",
                    "default": True,
                },
                "annual_units": {
                    "type": "integer",
                    "description": "Annual unit volume for batch savings vs China (default 1000).",
                    "default": 1000,
                    "minimum": 1,
                },
                "effective_date": {
                    "type": "string",
                    "description": "YYYY-MM-DD customs clearance date (default '2026-11-15').",
                    "default": "2026-11-15",
                },
                "distinct_item_lines": {
                    "type": "integer",
                    "description": "Distinct HS lines for EU <= EUR 150 flat duty (default 1).",
                    "default": 1,
                    "minimum": 1,
                },
            },
            "required": ["price"],
        },
        "annotations": {
            "title": "Compare 2026 Supplier Origins (CN/VN/IN/MX/KR/BD)",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "lookup_de_minimis_2026",
        "description": (
            "Lookup deterministic 2026 Big-6 de minimis thresholds (US, EU, UK/GB, CA, AU, JP) "
            "or a specific destination country (including all 27 EU Member States), with valuation basis, "
            "VAT/GST/JCT rates, MPF/UHF/flat-duty rules, and statutory effective dates."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "dest": {
                    "type": "string",
                    "description": (
                        "Optional ISO-2 destination filter ('US', 'EU', 'DE', 'FR', 'GB', 'UK', 'CA', 'AU', 'JP'). "
                        "Omit to return all Big-6 markets."
                    ),
                },
            },
        },
        "annotations": {
            "title": "Lookup 2026 Big-6 De Minimis Thresholds",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "check_eu_cosmetics_82_allergens",
        "description": (
            "Scan a cosmetic or essential-oil formulation (% w/w string like 'Aqua:85, Sweet Orange Peel "
            "Oil:0.1, Limonene:0.0025') against all 82 EU Regulation (EU) 2023/1545 Annex III fragrance "
            "allergens using Leave-On (0.001% / 10 ppm) or Rinse-Off (0.01% / 100 ppm) thresholds, Annex III "
            "isomer/species grouping summation, prohibited substance screening, and INCI label generation."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "formula": {
                    "type": "string",
                    "description": (
                        "Formula % w/w string (e.g. 'Aqua:85, Glycerin:5, Citrus Aurantium Dulcis Peel "
                        "Oil:0.12, Limonene:0.0025') or JSON ingredient array."
                    ),
                },
                "product_type": {
                    "type": "string",
                    "enum": list(VALID_PRODUCT_TYPES),
                    "description": "'leave-on' (10 ppm / 0.001%) or 'rinse-off' (100 ppm / 0.01%).",
                    "default": "leave-on",
                },
                "formula_name": {
                    "type": "string",
                    "description": "Optional product/formula name for PIF summary.",
                    "default": "Cosmetic Formula",
                },
                "expand_essential_oil_presets": {
                    "type": "boolean",
                    "description": (
                        "Automatically expand recognized essential oils (Sweet Orange, Lemon, Lavender, "
                        "Tea Tree, Peppermint, Rose Otto, Ylang-Ylang, Geranium, Eucalyptus) into constituent allergens."
                    ),
                    "default": True,
                },
            },
            "required": ["formula"],
        },
        "annotations": {
            "title": "Check EU 2023/1545 82 Cosmetic Fragrance Allergens",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
]


def _jsonrpc_result(req_id: Any, result: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "result": dict(result),
    }


def _jsonrpc_error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": err,
    }


def _tool_result_payload(data: Mapping[str, Any], *, is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(data, indent=2, ensure_ascii=False),
            }
        ],
        "isError": is_error,
    }


def _dispatch_tool_call(tool_name: str, arguments: Mapping[str, Any]) -> dict[str, Any]:
    if tool_name == "calculate_2026_landed_cost":
        if "value" not in arguments or arguments.get("value") is None:
            raise DutyMeterMcpError("Missing required numeric parameter 'value'.")
        out = calculate_2026_landed_cost(
            origin=str(arguments.get("origin") or "CN"),
            dest=str(arguments.get("dest") or "US"),
            category=str(arguments.get("category") or "apparel_knit"),
            value=float(arguments["value"]),
            qty=int(arguments.get("qty", 1)),
            shipping=float(arguments.get("shipping", 0.0)),
            insurance=float(arguments.get("insurance", 0.0)),
            currency=str(arguments.get("currency") or "USD"),
            incoterm=str(arguments.get("incoterm") or "DDP"),
            import_mode=str(arguments.get("import_mode") or "B2C_COMMERCIAL"),
            shipping_channel=str(arguments.get("shipping_channel") or "EXPRESS_COURIER"),
            effective_date=str(arguments.get("effective_date") or "2026-11-15"),
            distinct_item_lines=int(arguments.get("distinct_item_lines", 1)),
            eu_warehouse_dispatched=bool(arguments.get("eu_warehouse_dispatched", False)),
            custom_duty_rate=(
                float(arguments["custom_duty_rate"])
                if arguments.get("custom_duty_rate") is not None
                else None
            ),
            additional_tariff_rate=float(arguments.get("additional_tariff_rate", 0.0)),
            hs_code=(
                str(arguments["hs_code"])
                if arguments.get("hs_code") is not None
                else None
            ),
        )
        return _tool_result_payload(out, is_error=False)

    if tool_name == "compare_us_section_321_repeal":
        if "value" not in arguments or arguments.get("value") is None:
            raise DutyMeterMcpError("Missing required numeric parameter 'value'.")
        out = compare_us_section_321_repeal(
            origin=str(arguments.get("origin") or "CN"),
            category=str(arguments.get("category") or "apparel_knit"),
            value=float(arguments["value"]),
            qty=int(arguments.get("qty", 1)),
            shipping=float(arguments.get("shipping", 0.0)),
            currency=str(arguments.get("currency") or "USD"),
            incoterm=str(arguments.get("incoterm") or "DDP"),
            custom_duty_rate=(
                float(arguments["custom_duty_rate"])
                if arguments.get("custom_duty_rate") is not None
                else None
            ),
            additional_tariff_rate=float(arguments.get("additional_tariff_rate", 0.0)),
        )
        return _tool_result_payload(out, is_error=False)

    if tool_name == "compare_supplier_origins":
        price_val = arguments.get("price")
        if price_val is None:
            price_val = arguments.get("value")
        if price_val is None:
            raise DutyMeterMcpError("Missing required numeric parameter 'price'.")
        raw_origins = arguments.get("origins")
        if raw_origins is not None and not isinstance(raw_origins, list):
            raise DutyMeterMcpError("Parameter 'origins' must be a list of ISO-2 country codes.")
        out = compare_supplier_origins(
            dest=str(arguments.get("dest") or "US"),
            price=float(price_val),
            category=str(arguments.get("category") or "apparel_woven"),
            shipping=float(arguments.get("shipping", 0.0)),
            qty=int(arguments.get("qty", 1)),
            currency=(
                str(arguments["currency"])
                if arguments.get("currency") is not None
                else None
            ),
            origins=raw_origins,
            china_sec301_pct=float(arguments.get("china_sec301_pct", 25.0)),
            apply_fta_preferences=bool(arguments.get("apply_fta_preferences", True)),
            annual_units=int(arguments.get("annual_units", 1000)),
            effective_date=str(arguments.get("effective_date") or "2026-11-15"),
            distinct_item_lines=int(arguments.get("distinct_item_lines", 1)),
        )
        return _tool_result_payload(out, is_error=False)

    if tool_name == "lookup_de_minimis_2026":
        dest_arg = arguments.get("dest")
        out = lookup_de_minimis_2026(dest=str(dest_arg) if dest_arg is not None else None)
        return _tool_result_payload(out, is_error=False)

    if tool_name == "check_eu_cosmetics_82_allergens":
        if "formula" not in arguments or arguments.get("formula") is None:
            raise DutyMeterMcpError("Missing required parameter 'formula'.")
        out = check_eu_cosmetics_82_allergens(
            formula=arguments["formula"],
            product_type=str(arguments.get("product_type") or "leave-on"),
            formula_name=str(arguments.get("formula_name") or "Cosmetic Formula"),
            expand_essential_oil_presets=bool(arguments.get("expand_essential_oil_presets", True)),
        )
        return _tool_result_payload(out, is_error=False)

    raise KeyError(tool_name)


def _fallback_protocol_version(requested: str) -> str:
    if requested.startswith("2025-"):
        return "2025-03-26"
    return DEFAULT_PROTOCOL_VERSION


def handle_jsonrpc_message(msg: Any) -> Optional[Any]:
    """Process a single JSON-RPC 2.0 message (or batch) and return response dict or None."""
    if isinstance(msg, list):
        if not msg:
            return _jsonrpc_error(None, -32600, "Invalid Request: empty JSON-RPC batch.")
        responses = []
        for item in msg:
            res = handle_jsonrpc_message(item)
            if res is not None:
                responses.append(res)
        return responses or None

    if not isinstance(msg, Mapping):
        return _jsonrpc_error(None, -32600, "Invalid Request: expected JSON object.")

    jsonrpc_ver = msg.get("jsonrpc")
    method = msg.get("method")
    has_id = "id" in msg
    req_id = msg.get("id")

    if jsonrpc_ver != "2.0" or not isinstance(method, str) or not method.strip():
        return _jsonrpc_error(req_id if has_id else None, -32600, "Invalid JSON-RPC 2.0 request.")

    raw_params = msg.get("params")
    if raw_params is None:
        params: Mapping[str, Any] = {}
    elif isinstance(raw_params, Mapping):
        params = raw_params
    else:
        if not has_id:
            return None
        return _jsonrpc_error(req_id, -32602, "Invalid params: expected JSON object.")

    if not has_id or method.startswith("notifications/") or method == "initialized":
        return None

    if method == "initialize":
        requested_ver = str(params.get("protocolVersion") or "").strip()
        negotiated = (
            requested_ver
            if requested_ver in SUPPORTED_PROTOCOL_VERSIONS
            else _fallback_protocol_version(requested_ver)
        )
        return _jsonrpc_result(
            req_id,
            {
                "protocolVersion": negotiated,
                "capabilities": {
                    "tools": {
                        "listChanged": False,
                    }
                },
                "serverInfo": {
                    "name": SERVER_NAME,
                    "version": SERVER_VERSION,
                },
                "instructions": (
                    "Deterministic 2026-2027 cross-border landed cost, US Section 321 repeal, "
                    "EU EUR 3 flat duty + EUR 2 IOSS UHF, and EU 2023/1545 82 cosmetic allergen LIMS engine."
                ),
            },
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {})

    if method == "tools/list":
        return _jsonrpc_result(req_id, {"tools": MCP_TOOLS_SCHEMA})

    if method == "resources/list":
        return _jsonrpc_result(req_id, {"resources": []})

    if method == "prompts/list":
        return _jsonrpc_result(req_id, {"prompts": []})

    if method == "tools/call":
        tool_name = str(params.get("name") or "").strip()
        if not tool_name:
            return _jsonrpc_error(req_id, -32602, "Missing required 'name' in tools/call params.")
        raw_args = params.get("arguments")
        if raw_args is None:
            tool_args: Mapping[str, Any] = {}
        elif isinstance(raw_args, Mapping):
            tool_args = raw_args
        else:
            return _jsonrpc_error(req_id, -32602, "Tool 'arguments' must be a JSON object.")

        try:
            call_res = _dispatch_tool_call(tool_name, tool_args)
            return _jsonrpc_result(req_id, call_res)
        except KeyError:
            return _jsonrpc_error(req_id, -32602, f"Unknown MCP tool: '{tool_name}'")
        except (DutyMeterMcpError, ValueError, TypeError) as exc:
            err_payload = {
                "error": str(exc),
                "tool": tool_name,
                "commercial_invoice_url": COMMERCIAL_INVOICE_URL,
                "essential_oil_calculator_url": ESSENTIAL_OIL_CALCULATOR_URL,
            }
            return _jsonrpc_result(req_id, _tool_result_payload(err_payload, is_error=True))

    return _jsonrpc_error(req_id, -32601, f"Method not found: '{method}'")


def run_stdio_server(
    stdin: Optional[TextIO] = None,
    stdout: Optional[TextIO] = None,
) -> int:
    """Run newline-delimited MCP JSON-RPC 2.0 loop over stdin/stdout (with Content-Length fallback)."""
    in_stream = stdin if stdin is not None else sys.stdin
    out_stream = stdout if stdout is not None else sys.stdout

    while True:
        raw_line = in_stream.readline()
        if raw_line == "":
            break

        stripped = raw_line.strip()
        if not stripped:
            continue

        use_content_length = False
        if stripped.lower().startswith("content-length:"):
            use_content_length = True
            try:
                byte_len = int(stripped.split(":", 1)[1].strip())
            except ValueError:
                resp = _jsonrpc_error(None, -32700, "Invalid Content-Length header.")
                out_stream.write(json.dumps(resp, separators=(",", ":")) + "\n")
                out_stream.flush()
                continue
            while True:
                hdr_line = in_stream.readline()
                if hdr_line in ("", "\r\n", "\n"):
                    break
            payload_text = in_stream.read(byte_len)
        else:
            payload_text = stripped

        try:
            parsed_msg = json.loads(payload_text)
        except json.JSONDecodeError as exc:
            err_resp = _jsonrpc_error(None, -32700, f"Parse error: {exc}")
            serialized = json.dumps(err_resp, separators=(",", ":"), ensure_ascii=False)
            if use_content_length:
                encoded_len = len(serialized.encode("utf-8"))
                out_stream.write(f"Content-Length: {encoded_len}\r\n\r\n{serialized}")
            else:
                out_stream.write(serialized + "\n")
            out_stream.flush()
            continue

        response_obj = handle_jsonrpc_message(parsed_msg)
        if response_obj is not None:
            serialized = json.dumps(response_obj, separators=(",", ":"), ensure_ascii=False)
            if use_content_length:
                encoded_len = len(serialized.encode("utf-8"))
                out_stream.write(f"Content-Length: {encoded_len}\r\n\r\n{serialized}")
            else:
                out_stream.write(serialized + "\n")
            out_stream.flush()

    return 0


def _build_help_text() -> str:
    return f"""dutymeter-mcp v{SERVER_VERSION} — Zero-Dependency MCP Server (2026 Tariffs, US Section 321 & EU 82 Allergens)

USAGE:
  dutymeter-mcp               Start MCP JSON-RPC 2.0 stdio server (Claude Desktop, Cursor, Windsurf)
  dutymeter-mcp --self-test   Run offline JSON-RPC 2.0 round-trip self-test and exit
  dutymeter-mcp --version     Print package version
  dutymeter-mcp --help        Show this configuration guide

EXPOSED MCP TOOLS:
  1. calculate_2026_landed_cost       2026-2027 import duty, VAT/GST/JCT, US Sec 321 repeal + $2.62 MPF,
                                      EU EUR 3 flat duty + EUR 2 IOSS UHF, Japan 10k JPY / 60% rule
  2. compare_us_section_321_repeal    Legacy $800 de minimis vs 2026/2027 repeal & Informal vs Formal MPF
  3. compare_supplier_origins         Compare CN / VN / IN / MX / KR / BD sourcing (Sec 301 & FTA CoO)
  4. lookup_de_minimis_2026           Big-6 2026 de minimis thresholds (US, EU, UK, CA, AU, JP) + 27 EU states
  5. check_eu_cosmetics_82_allergens  EU Reg (EU) 2023/1545 82-allergen 10/100 ppm & essential-oil audit

CLAUDE DESKTOP / CURSOR / WINDSURF MCP CONFIG:
  {{
    "mcpServers": {{
      "dutymeter": {{
        "command": "uvx",
        "args": ["dutymeter-mcp"]
      }}
    }}
  }}

WEB STUDIOS, MACHINE-READABLE RULES & 50% OFF (CODE: LAUNCH50):
  - Commercial Invoice PDF & Bulk CSV ($19.50 w/ LAUNCH50): {COMMERCIAL_INVOICE_URL}
  - 2026 De Minimis Thresholds (32 Markets):                {DE_MINIMIS_URL}
  - Supplier Origin Tariff Comparison:                      {SUPPLIER_COMPARISON_URL}
  - US Section 321 Repeal Calculator:                       {SECTION_321_URL}
  - Machine-Readable Rules (llms.txt):                      {LLMS_TXT_URL}
  - EU 82-Allergen Essential Oil Calc ($9.50 w/ LAUNCH50):  {ESSENTIAL_OIL_CALCULATOR_URL}
"""


def run_self_test(stdout: Optional[TextIO] = None) -> int:
    """Execute an offline JSON-RPC 2.0 round-trip verification across all 5 MCP tools."""
    out = stdout if stdout is not None else sys.stdout
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "self-test", "version": "1.1.1"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "calculate_2026_landed_cost",
                "arguments": {
                    "origin": "CN",
                    "dest": "DE",
                    "category": "cosmetics_skincare",
                    "value": 48.0,
                    "shipping": 9.0,
                    "currency": "EUR",
                    "incoterm": "IOSS",
                    "distinct_item_lines": 2,
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "compare_us_section_321_repeal",
                "arguments": {"origin": "CN", "category": "apparel_knit", "value": 65.0},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "compare_supplier_origins",
                "arguments": {"dest": "US", "price": 45.0, "category": "apparel_woven"},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {
                "name": "lookup_de_minimis_2026",
                "arguments": {},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {
                "name": "check_eu_cosmetics_82_allergens",
                "arguments": {
                    "formula": "Aqua:98.9, Sweet Orange Peel Oil:0.1, Glycerin:1.0",
                    "product_type": "leave-on",
                },
            },
        },
    ]

    in_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    out_buf = io.StringIO()
    run_stdio_server(in_buf, out_buf)

    lines = [ln for ln in out_buf.getvalue().splitlines() if ln.strip()]
    if len(lines) != 7:
        raise RuntimeError(f"Expected 7 JSON-RPC responses, got {len(lines)}")

    tools_resp = json.loads(lines[1])
    tool_names = [t["name"] for t in tools_resp["result"]["tools"]]
    eu_calc = json.loads(json.loads(lines[2])["result"]["content"][0]["text"])
    us_cmp = json.loads(json.loads(lines[3])["result"]["content"][0]["text"])
    origin_cmp = json.loads(json.loads(lines[4])["result"]["content"][0]["text"])
    de_min = json.loads(json.loads(lines[5])["result"]["content"][0]["text"])
    inci_res = json.loads(json.loads(lines[6])["result"]["content"][0]["text"])

    summary = {
        "status": "PASS",
        "server": SERVER_NAME,
        "version": SERVER_VERSION,
        "tools_verified": tool_names,
        "eu_ioss_landed_eur": eu_calc["breakdown"]["total_landed_cost_dest"],
        "us_sec321_added_cost_usd": us_cmp["added_duty_and_mpf_vs_legacy_usd"],
        "best_origin_us_apparel": origin_cmp["best_origin"],
        "de_minimis_markets_count": de_min["market_count"],
        "eu_allergens_declarable": inci_res["counts"]["declarable"],
        "commercial_invoice_url": COMMERCIAL_INVOICE_URL,
        "de_minimis_url": DE_MINIMIS_URL,
        "llms_txt_url": LLMS_TXT_URL,
        "essential_oil_calculator_url": ESSENTIAL_OIL_CALCULATOR_URL,
    }
    out.write(json.dumps(summary, indent=2) + "\n")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    if any(flag in args for flag in ("-h", "--help")):
        sys.stdout.write(_build_help_text())
        return 0
    if any(flag in args for flag in ("-V", "--version")):
        sys.stdout.write(f"{SERVER_NAME} {SERVER_VERSION}\n")
        return 0
    if "--self-test" in args:
        return run_self_test(sys.stdout)
    return run_stdio_server()
