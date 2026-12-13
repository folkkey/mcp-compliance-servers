"""DutyMeter MCP Server — 2026-2027 Cross-Border Tariffs, US Section 321 Repeal & EU 82 Cosmetic Allergens."""

from __future__ import annotations

__version__ = "1.1.1"

from .server import handle_jsonrpc_message, main, run_stdio_server
from .tools import (
    calculate_2026_landed_cost,
    check_eu_cosmetics_82_allergens,
    compare_supplier_origins,
    compare_us_section_321_repeal,
    lookup_de_minimis_2026,
)

__all__ = [
    "__version__",
    "calculate_2026_landed_cost",
    "check_eu_cosmetics_82_allergens",
    "compare_supplier_origins",
    "compare_us_section_321_repeal",
    "handle_jsonrpc_message",
    "lookup_de_minimis_2026",
    "main",
    "run_stdio_server",
]
