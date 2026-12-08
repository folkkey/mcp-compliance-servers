"""Unit tests for dutymeter-mcp JSON-RPC 2.0 MCP server and tools."""

from __future__ import annotations

import io
import json
from pathlib import Path
import sys
import unittest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from dutymeter_mcp import __version__, handle_jsonrpc_message, main, run_stdio_server


class TestDutyMeterMcpServer(unittest.TestCase):
    def test_01_full_stdio_roundtrip_initialize_list_and_call_all_tools(self) -> None:
        session = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "cursor", "version": "0.47"},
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
                    "name": "calculate_2026_landed_cost",
                    "arguments": {
                        "origin": "CN",
                        "dest": "US",
                        "category": "apparel_knit",
                        "value": 100.0,
                        "shipping": 10.0,
                        "currency": "USD",
                        "incoterm": "DDP",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 5,
                "method": "tools/call",
                "params": {
                    "name": "compare_us_section_321_repeal",
                    "arguments": {
                        "origin": "CN",
                        "category": "sneakers_textile",
                        "value": 80.0,
                        "shipping": 12.0,
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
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

        stdin = io.StringIO("\n".join(json.dumps(m) for m in session) + "\n")
        stdout = io.StringIO()
        self.assertEqual(run_stdio_server(stdin, stdout), 0)

        lines = [json.loads(line) for line in stdout.getvalue().splitlines() if line.strip()]
        self.assertEqual(len(lines), 6)

        self.assertEqual(lines[0]["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(lines[0]["result"]["serverInfo"]["name"], "dutymeter-mcp")
        self.assertEqual(lines[0]["result"]["serverInfo"]["version"], __version__)
        self.assertEqual(lines[1]["result"], {})

        tool_names = [t["name"] for t in lines[2]["result"]["tools"]]
        self.assertEqual(
            tool_names,
            [
                "calculate_2026_landed_cost",
                "compare_us_section_321_repeal",
                "check_eu_cosmetics_82_allergens",
            ],
        )

        us_data = json.loads(lines[3]["result"]["content"][0]["text"])
        self.assertFalse(us_data["de_minimis_exempt"])
        # $100 * 16.5% = $16.50 duty + $2.62 informal MPF = $19.12 taxes/fees -> $129.12 total
        self.assertEqual(us_data["breakdown"]["ad_valorem_duty_dest"], 16.5)
        self.assertEqual(us_data["breakdown"]["mpf_dest"], 2.62)
        self.assertEqual(us_data["breakdown"]["total_landed_cost_dest"], 129.12)
        self.assertIn(
            "https://dutymeter.com/commercial-invoice-generator/?utm_source=mcp_server",
            us_data["commercial_invoice_url"],
        )
        self.assertIn("LAUNCH50", us_data["early_adopter_offer"])

        cmp_data = json.loads(lines[4]["result"]["content"][0]["text"])
        self.assertEqual(cmp_data["legacy_800_de_minimis_usd"], 92.0)
        # $80 * 20% = $16.00 + $2.62 MPF = $18.62 added -> $110.62
        self.assertEqual(cmp_data["added_duty_and_mpf_vs_legacy_usd"], 18.62)
        self.assertIn(
            "https://dutymeter.com/us-section-321-calculator/?utm_source=mcp_server",
            cmp_data["us_section_321_calculator_url"],
        )

        inci_data = json.loads(lines[5]["result"]["content"][0]["text"])
        self.assertEqual(inci_data["counts"]["allergens_screened"], 82)
        self.assertGreaterEqual(inci_data["counts"]["declarable"], 2)
        self.assertIn("Limonene", inci_data["compliant_inci_label"])
        self.assertIn(
            "https://inci.novaerp.vn/essential-oil-allergen-calculator/?utm_source=mcp_server",
            inci_data["essential_oil_calculator_url"],
        )
        self.assertIn("LAUNCH50", inci_data["early_adopter_offer"])

    def test_02_eu_2026_3eur_flat_duty_and_2eur_ioss_uhf(self) -> None:
        resp = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 20,
                "method": "tools/call",
                "params": {
                    "name": "calculate_2026_landed_cost",
                    "arguments": {
                        "origin": "CN",
                        "dest": "DE",
                        "category": "cosmetics_skincare",
                        "value": 50.0,
                        "shipping": 10.0,
                        "currency": "EUR",
                        "incoterm": "IOSS",
                        "distinct_item_lines": 2,
                        "effective_date": "2026-11-15",
                    },
                },
            }
        )
        data = json.loads(resp["result"]["content"][0]["text"])
        self.assertTrue(data["ioss_eligible"])
        # 2 lines * EUR 3 = EUR 6.00 flat duty + EUR 2.00 UHF; DE VAT 19% on (60 + 6 + 2 = 68) = 12.92 -> 80.92
        self.assertEqual(data["breakdown"]["flat_duty_dest"], 6.0)
        self.assertEqual(data["breakdown"]["union_handling_fee_dest"], 2.0)
        self.assertEqual(data["breakdown"]["vat_or_gst_dest"], 12.92)
        self.assertEqual(data["breakdown"]["total_landed_cost_dest"], 80.92)

    def test_03_eu_warehouse_reduced_050_uhf(self) -> None:
        resp = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 21,
                "method": "tools/call",
                "params": {
                    "name": "calculate_2026_landed_cost",
                    "arguments": {
                        "origin": "CN",
                        "dest": "FR",
                        "category": "cosmetics_skincare",
                        "value": 40.0,
                        "currency": "EUR",
                        "incoterm": "IOSS",
                        "eu_warehouse_dispatched": True,
                    },
                },
            }
        )
        data = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(data["breakdown"]["union_handling_fee_dest"], 0.5)

    def test_04_japan_10000_jpy_60pct_personal_rule_and_knitwear_exclusion(self) -> None:
        # 15,000 JPY cosmetics under PERSONAL -> 60% = 9,000 JPY <= 10,000 -> exempt!
        exempt_resp = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 22,
                "method": "tools/call",
                "params": {
                    "name": "calculate_2026_landed_cost",
                    "arguments": {
                        "origin": "KR",
                        "dest": "JP",
                        "category": "cosmetics_skincare",
                        "value": 15000,
                        "currency": "JPY",
                        "import_mode": "PERSONAL",
                    },
                },
            }
        )
        exempt_data = json.loads(exempt_resp["result"]["content"][0]["text"])
        self.assertTrue(exempt_data["de_minimis_exempt"])
        self.assertEqual(exempt_data["breakdown"]["total_taxes_and_fees_dest"], 0.0)

        # 8,000 JPY apparel_knit -> EXCLUDED from 10,000 JPY exemption!
        excl_resp = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 23,
                "method": "tools/call",
                "params": {
                    "name": "calculate_2026_landed_cost",
                    "arguments": {
                        "origin": "CN",
                        "dest": "JP",
                        "category": "apparel_knit",
                        "value": 8000,
                        "currency": "JPY",
                        "import_mode": "B2C_COMMERCIAL",
                    },
                },
            }
        )
        excl_data = json.loads(excl_resp["result"]["content"][0]["text"])
        self.assertFalse(excl_data["de_minimis_exempt"])
        self.assertGreater(excl_data["breakdown"]["total_taxes_and_fees_dest"], 0.0)

    def test_05_compare_us_section_321_formal_mpf_over_2500(self) -> None:
        resp = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 24,
                "method": "tools/call",
                "params": {
                    "name": "compare_us_section_321_repeal",
                    "arguments": {
                        "origin": "VN",
                        "category": "leather_footwear",
                        "value": 3000.0,
                    },
                },
            }
        )
        data = json.loads(resp["result"]["content"][0]["text"])
        self.assertTrue(data["mpf_entry_comparison"]["requires_formal_entry_over_2500_usd"])
        # 3000 * 0.003464 = 10.39 -> clamped to minimum $32.71 formal MPF
        self.assertEqual(
            data["mpf_entry_comparison"]["formal_cbp_entry_schedule"]["formal_mpf_usd"], 32.71
        )

    def test_06_eu_82_allergens_leave_on_10ppm_vs_rinse_off_100ppm_and_isomer_grouping(self) -> None:
        # d-Limonene 0.0006% (6 ppm) + l-Limonene 0.0006% (6 ppm) = 0.0012% (12 ppm)
        # Declarable in leave-on (>= 10 ppm), NOT declarable in rinse-off (< 100 ppm)!
        formula = "Aqua:95, Glycerin:4.9988, d-Limonene:0.0006, l-Limonene:0.0006"

        leave_resp = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 25,
                "method": "tools/call",
                "params": {
                    "name": "check_eu_cosmetics_82_allergens",
                    "arguments": {"formula": formula, "product_type": "leave-on"},
                },
            }
        )
        leave_data = json.loads(leave_resp["result"]["content"][0]["text"])
        self.assertEqual(leave_data["counts"]["declarable"], 1)
        self.assertEqual(leave_data["declarable_allergens"][0]["group_name"], "Limonene")
        self.assertAlmostEqual(leave_data["declarable_allergens"][0]["final_ppm"], 12.0, places=3)

        rinse_resp = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 26,
                "method": "tools/call",
                "params": {
                    "name": "check_eu_cosmetics_82_allergens",
                    "arguments": {"formula": formula, "product_type": "rinse-off"},
                },
            }
        )
        rinse_data = json.loads(rinse_resp["result"]["content"][0]["text"])
        self.assertEqual(rinse_data["counts"]["declarable"], 0)
        self.assertEqual(rinse_data["counts"]["detected"], 1)

    def test_07_eu_82_allergens_prohibited_hicc_lyral_warning(self) -> None:
        resp = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 27,
                "method": "tools/call",
                "params": {
                    "name": "check_eu_cosmetics_82_allergens",
                    "arguments": {
                        "formula": "Alcohol Denat.:90, Lyral:0.02",
                        "product_type": "leave-on",
                    },
                },
            }
        )
        data = json.loads(resp["result"]["content"][0]["text"])
        self.assertEqual(data["counts"]["prohibited"], 1)
        self.assertTrue(any("PROHIBITED SUBSTANCE" in w for w in data["warnings"]))

    def test_08_validation_errors_return_is_error_true(self) -> None:
        bad_country = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 28,
                "method": "tools/call",
                "params": {
                    "name": "calculate_2026_landed_cost",
                    "arguments": {"dest": "ZZ", "value": 50},
                },
            }
        )
        self.assertTrue(bad_country["result"]["isError"])

        bad_formula = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 29,
                "method": "tools/call",
                "params": {
                    "name": "check_eu_cosmetics_82_allergens",
                    "arguments": {"formula": "Aqua_without_percentage"},
                },
            }
        )
        self.assertTrue(bad_formula["result"]["isError"])

    def test_09_unknown_tool_and_method_jsonrpc_errors(self) -> None:
        unknown_tool = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 30,
                "method": "tools/call",
                "params": {"name": "no_such_tool", "arguments": {}},
            }
        )
        self.assertEqual(unknown_tool["error"]["code"], -32602)

        unknown_method = handle_jsonrpc_message(
            {"jsonrpc": "2.0", "id": 31, "method": "foo/bar"}
        )
        self.assertEqual(unknown_method["error"]["code"], -32601)

    def test_10_protocol_2024_11_05_and_content_length_framing(self) -> None:
        req_str = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 42,
                "method": "initialize",
                "params": {"protocolVersion": "2024-11-05"},
            }
        )
        framed = f"Content-Length: {len(req_str.encode('utf-8'))}\r\n\r\n{req_str}"
        out = io.StringIO()
        run_stdio_server(io.StringIO(framed), out)
        raw = out.getvalue()
        self.assertTrue(raw.startswith("Content-Length:"))
        payload = json.loads(raw.split("\r\n\r\n", 1)[1])
        self.assertEqual(payload["result"]["protocolVersion"], "2024-11-05")

    def test_11_cli_flags_version_help_and_self_test(self) -> None:
        orig = sys.stdout
        try:
            sys.stdout = buf_ver = io.StringIO()
            self.assertEqual(main(["--version"]), 0)
            sys.stdout = buf_help = io.StringIO()
            self.assertEqual(main(["--help"]), 0)
            sys.stdout = buf_self = io.StringIO()
            self.assertEqual(main(["--self-test"]), 0)
        finally:
            sys.stdout = orig

        self.assertIn("dutymeter-mcp 1.0.0", buf_ver.getvalue())
        self.assertIn("mcpServers", buf_help.getvalue())
        self_data = json.loads(buf_self.getvalue())
        self.assertEqual(self_data["status"], "PASS")
        self.assertEqual(len(self_data["tools_verified"]), 3)


if __name__ == "__main__":
    unittest.main()
