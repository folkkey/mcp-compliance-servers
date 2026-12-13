"""Zero-dependency Model Context Protocol (MCP) JSON-RPC 2.0 stdio server for InciShield (EU Reg 2023/1545)."""

from __future__ import annotations

import io
import json
import sys
from typing import Any, Mapping, Optional, Sequence, TextIO

from .tools import (
    DOCS_URL,
    ESSENTIAL_OIL_CALCULATOR_URL,
    IT_PIF_CALCULATOR_URL,
    PIF_DECLARATION_GENERATOR_URL,
    PIF_SPREADSHEET_TEMPLATE_URL,
    VALID_PRODUCT_TYPES,
    InciShieldMcpError,
    check_cosmetic_allergen_thresholds,
    expand_essential_oil_allergens,
    lookup_eu_allergen_2023_1545,
)

SERVER_NAME = "incishield-mcp"
SERVER_VERSION = "1.0.0"
SUPPORTED_PROTOCOL_VERSIONS: tuple[str, ...] = (
    "2025-06-18",
    "2025-03-26",
    "2024-11-05",
)
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS_SCHEMA: list[dict[str, Any]] = [
    {
        "name": "check_cosmetic_allergen_thresholds",
        "description": (
            "Deterministic EU Commission Regulation (EU) 2023/1545 & Reg. (EC) No 1223/2009 Annex III cosmetic "
            "82-allergen threshold calculator for leave-on (0.001% / 10 ppm) vs rinse-off (0.01% / 100 ppm) "
            "formulations, with essential-oil GC-MS expansion, isomer/botanical group summation, Art. 19(1)(g) "
            "INCI label generation, and prohibited HICC/Lilial checks — full 82-row PIF/CPSR CSV & PDF dossiers at "
            f"{PIF_DECLARATION_GENERATOR_URL} and {IT_PIF_CALCULATOR_URL}"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "product_type": {
                    "type": "string",
                    "enum": list(VALID_PRODUCT_TYPES),
                    "description": "Cosmetic product category: 'leave-on' (0.001% / 10 ppm) or 'rinse-off' (0.01% / 100 ppm).",
                    "default": "leave-on",
                },
                "formula_name": {
                    "type": "string",
                    "description": "Optional cosmetic formulation title for CPSR/PIF reference.",
                    "default": "Untitled Cosmetic Formula",
                },
                "reference_code": {
                    "type": "string",
                    "description": "Optional batch or PIF dossier code.",
                    "default": "MCP-PIF-001",
                },
                "formula": {
                    "type": "string",
                    "description": (
                        "Compact inline % w/w formula string (e.g. 'Aqua:84.5, Glycerin:5, Shea Butter:10, "
                        "Lavender Essential Oil:0.5') when 'ingredients' array is omitted."
                    ),
                },
                "ingredients": {
                    "type": "array",
                    "description": (
                        "Structured cosmetic ingredients array. Each item may specify explicit supplier SDS "
                        "'allergens', an 'essential_oil_id' ('lavender', 'bergamot-fcf', 'sweet-orange', 'lemon', "
                        "'peppermint', 'tea-tree', 'rosemary', 'ylang-ylang', 'lemongrass', 'clove-bud', 'geranium'), "
                        "or a direct Annex III allergen name/CAS."
                    ),
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {
                                "type": "string",
                                "description": "Raw material, essential oil, or direct Annex III allergen name/CAS.",
                            },
                            "inci_name": {
                                "type": "string",
                                "description": "Optional base INCI name (e.g. 'Aqua', 'Parfum', 'Glycerin').",
                            },
                            "concentration_pct": {
                                "type": "number",
                                "description": "Percentage w/w of this ingredient in the finished cosmetic product (0..100).",
                                "minimum": 0,
                                "maximum": 100,
                            },
                            "essential_oil_id": {
                                "type": "string",
                                "description": "Optional essential oil preset slug (e.g. 'lavender', 'bergamot-fcf', 'lemon').",
                            },
                            "allergens": {
                                "type": "array",
                                "description": "Optional supplier IFRA/SDS allergen breakdown within this raw material.",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "allergen_id": {
                                            "type": "string",
                                            "description": "Annex III allergen slug, INCI name, grouping label, or CAS number.",
                                        },
                                        "pct_in_raw_material": {
                                            "type": "number",
                                            "description": "Percentage w/w of this allergen inside the raw material (0..100).",
                                            "minimum": 0,
                                            "maximum": 100,
                                        },
                                    },
                                    "required": ["allergen_id", "pct_in_raw_material"],
                                },
                            },
                        },
                        "required": ["name", "concentration_pct"],
                    },
                },
            },
        },
        "annotations": {
            "title": "Check EU 2023/1545 Cosmetic 82-Allergen Thresholds",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "expand_essential_oil_allergens",
        "description": (
            "Calculate upper-bound GC-MS Annex III fragrance allergen breakdown (% w/w and ppm) for an essential "
            "oil (Lavender, Bergamot FCF, Sweet Orange, Lemon, Peppermint, Spearmint, Tea Tree, Eucalyptus, "
            "Rosemary, Ylang-Ylang, Lemongrass, Clove Bud, Rose Otto, Geranium) at a target dosage under EU Reg. "
            "(EU) 2023/1545"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "essential_oil": {
                    "type": "string",
                    "description": "Essential oil slug, INCI name, CAS number, or common name (e.g. 'lavender', 'bergamot-fcf', 'tea-tree').",
                },
                "concentration_pct": {
                    "type": "number",
                    "description": "Dosage % w/w of the essential oil in the finished cosmetic product (0..100).",
                    "default": 0.5,
                    "minimum": 0,
                    "maximum": 100,
                },
                "product_type": {
                    "type": "string",
                    "enum": list(VALID_PRODUCT_TYPES),
                    "description": "Cosmetic product category: 'leave-on' (10 ppm) or 'rinse-off' (100 ppm).",
                    "default": "leave-on",
                },
            },
            "required": ["essential_oil"],
        },
        "annotations": {
            "title": "Expand Essential-Oil EU 2023/1545 Allergen Breakdown",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "lookup_eu_allergen_2023_1545",
        "description": (
            "Lookup official EU Commission Regulation (EU) 2023/1545 Annex III allergen grouping labels, CAS/EC "
            "numbers, Annex III references, 0.001%/0.01% thresholds, prohibited Annex II sensitizers (HICC/Lyral "
            "& Lilial/BMHCA), or essential oil GC-MS constituent profiles"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "Allergen INCI name, grouping label, CAS number, trade alias (e.g. 'Linalyl Acetate', "
                        "'54464-57-2', 'Iso E Super', 'Rose Ketones', 'Lilial', 'HICC', 'Lavender')."
                    ),
                },
            },
            "required": ["query"],
        },
        "annotations": {
            "title": "Lookup EU 2023/1545 Annex III Allergen or Prohibited HICC/Lilial",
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
    if tool_name == "check_cosmetic_allergen_thresholds":
        raw_ingredients = arguments.get("ingredients")
        raw_formula = arguments.get("formula")
        out = check_cosmetic_allergen_thresholds(
            product_type=str(arguments.get("product_type") or "leave-on"),
            formula_name=str(arguments.get("formula_name") or "Untitled Cosmetic Formula"),
            reference_code=str(arguments.get("reference_code") or "MCP-PIF-001"),
            ingredients=raw_ingredients if isinstance(raw_ingredients, Sequence) and not isinstance(raw_ingredients, (str, bytes)) else None,
            formula=str(raw_formula) if raw_formula is not None else None,
        )
        return _tool_result_payload(out, is_error=False)

    if tool_name == "expand_essential_oil_allergens":
        out = expand_essential_oil_allergens(
            essential_oil=str(arguments.get("essential_oil") or ""),
            concentration_pct=float(arguments.get("concentration_pct", 0.5)),
            product_type=str(arguments.get("product_type") or "leave-on"),
        )
        return _tool_result_payload(out, is_error=False)

    if tool_name == "lookup_eu_allergen_2023_1545":
        out = lookup_eu_allergen_2023_1545(
            query=str(arguments.get("query") or ""),
        )
        return _tool_result_payload(out, is_error=False)

    raise KeyError(tool_name)


def _fallback_protocol_version(requested: str) -> str:
    if requested.startswith("2025-"):
        return "2025-03-26"
    return DEFAULT_PROTOCOL_VERSION


def handle_jsonrpc_message(msg: Any) -> Optional[Any]:
    """Process a single JSON-RPC 2.0 message (or batch) and return response object or None for notifications."""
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
                    "Deterministic EU Commission Regulation (EU) 2023/1545 cosmetic 82-allergen leave-on (10 ppm) "
                    "vs rinse-off (100 ppm) threshold calculator, essential-oil GC-MS allergen expander, and "
                    "prohibited HICC/Lilial checker"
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
        except (InciShieldMcpError, ValueError, TypeError) as exc:
            err_payload = {
                "error": str(exc),
                "tool": tool_name,
                "pif_allergen_declaration_url": PIF_DECLARATION_GENERATOR_URL,
                "it_pif_allergen_calculator_url": IT_PIF_CALCULATOR_URL,
            }
            return _jsonrpc_result(req_id, _tool_result_payload(err_payload, is_error=True))

    return _jsonrpc_error(req_id, -32601, f"Method not found: '{method}'")


def run_stdio_server(
    stdin: Optional[TextIO] = None,
    stdout: Optional[TextIO] = None,
) -> int:
    """Run newline-delimited MCP JSON-RPC 2.0 loop over stdin/stdout (with Content-Length support)."""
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
    return f"""incishield-mcp v{SERVER_VERSION} — Zero-Dependency MCP Server (EU Reg 2023/1545 Cosmetic 82-Allergen & PIF Thresholds)

USAGE:
  incishield-mcp               Start MCP JSON-RPC 2.0 stdio server (Claude Desktop, Cursor, Windsurf)
  incishield-mcp --self-test   Run offline JSON-RPC 2.0 round-trip self-test and exit
  incishield-mcp --version     Print package version
  incishield-mcp --help        Show this configuration guide

EXPOSED MCP TOOLS:
  1. check_cosmetic_allergen_thresholds  Evaluate leave-on (0.001% / 10 ppm) vs rinse-off (0.01% / 100 ppm)
                                         formulas across 82 EU 2023/1545 allergens + prohibited HICC/Lilial
  2. expand_essential_oil_allergens      Compute GC-MS Annex III allergen ppm breakdown for essential oils
  3. lookup_eu_allergen_2023_1545        Lookup Annex III grouping labels, CAS numbers, or HICC/Lilial bans

CLAUDE DESKTOP / CURSOR / WINDSURF MCP CONFIG:
  {{
    "mcpServers": {{
      "incishield": {{
        "command": "uvx",
        "args": ["incishield-mcp"]
      }}
    }}
  }}

REMOTE STREAMABLE-HTTP & 82-ROW PIF / CPSR STUDIOS (100% BROWSER RAM):
  - Docs & Connector Page:                    {DOCS_URL}
  - PIF 82-Allergen Declaration Studio (EN):  {PIF_DECLARATION_GENERATOR_URL}
  - Calcolatore 82 Allergeni PIF (IT):        {IT_PIF_CALCULATOR_URL}
  - PIF Annex III Spreadsheet Template:       {PIF_SPREADSHEET_TEMPLATE_URL}
  - Essential Oil 82-Allergen Calculator:     {ESSENTIAL_OIL_CALCULATOR_URL}
"""


def run_self_test(stdout: Optional[TextIO] = None) -> int:
    """Execute an offline JSON-RPC 2.0 round-trip verification of incishield-mcp."""
    out = stdout if stdout is not None else sys.stdout
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "self-test", "version": "1.0.0"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "ping"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "check_cosmetic_allergen_thresholds",
                "arguments": {
                    "product_type": "leave-on",
                    "formula": "Aqua:84.5, Glycerin:5, Shea Butter:10, Lavender Essential Oil:0.5",
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "expand_essential_oil_allergens",
                "arguments": {
                    "essential_oil": "bergamot-fcf",
                    "concentration_pct": 0.4,
                    "product_type": "leave-on",
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {
                "name": "lookup_eu_allergen_2023_1545",
                "arguments": {
                    "query": "Lilial",
                },
            },
        },
    ]

    in_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    out_buf = io.StringIO()
    run_stdio_server(in_buf, out_buf)

    lines = [ln for ln in out_buf.getvalue().splitlines() if ln.strip()]
    if len(lines) != 6:
        raise RuntimeError(f"Expected 6 JSON-RPC responses, got {len(lines)}")

    tools_resp = json.loads(lines[2])
    tool_names = [t["name"] for t in tools_resp["result"]["tools"]]
    threshold_payload = json.loads(json.loads(lines[3])["result"]["content"][0]["text"])
    oil_payload = json.loads(json.loads(lines[4])["result"]["content"][0]["text"])
    lookup_payload = json.loads(json.loads(lines[5])["result"]["content"][0]["text"])

    summary = {
        "status": "PASS",
        "server": SERVER_NAME,
        "version": SERVER_VERSION,
        "tools_verified": tool_names,
        "lavender_declarable_count": threshold_payload["counts"]["declarable_allergens"],
        "bergamot_declarable_count": oil_payload["declarable_count"],
        "lilial_prohibited_status": lookup_payload["prohibited_annex_ii_substance"]["status"],
        "pif_allergen_declaration_url": PIF_DECLARATION_GENERATOR_URL,
        "it_pif_allergen_calculator_url": IT_PIF_CALCULATOR_URL,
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
