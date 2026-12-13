"""Unit tests for incishield-mcp JSON-RPC 2.0 MCP server and EU 2023/1545 cosmetic allergen tools."""

from __future__ import annotations

import io
import json
from pathlib import Path
import re
import sys
import unittest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from incishield_mcp import (
    __version__,
    check_cosmetic_allergen_thresholds,
    expand_essential_oil_allergens,
    handle_jsonrpc_message,
    lookup_eu_allergen_2023_1545,
    main,
    run_stdio_server,
)


def _find_urls_with_trailing_dot(text: str) -> list[str]:
    return re.findall(r"https?://[^\s\"'<>)]+\.(?=\s|$|[\"')\]])", text)


class TestInciShieldMcpServer(unittest.TestCase):
    def test_01_full_stdio_roundtrip_initialize_list_and_call_all_tools(self) -> None:
        session_messages = [
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "claude-desktop", "version": "1.0.0"},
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
                        "formula_name": "Botanical Night Cream",
                        "formula": "Aqua:84.5, Glycerin:5, Butyrospermum Parkii Butter:10, Lavender Essential Oil:0.5",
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
                        "essential_oil": "lemon",
                        "concentration_pct": 0.5,
                        "product_type": "rinse-off",
                    },
                },
            },
            {
                "jsonrpc": "2.0",
                "id": 6,
                "method": "tools/call",
                "params": {
                    "name": "lookup_eu_allergen_2023_1545",
                    "arguments": {"query": "54464-57-2"},
                },
            },
        ]

        stdin = io.StringIO("\n".join(json.dumps(m) for m in session_messages) + "\n")
        stdout = io.StringIO()
        rc = run_stdio_server(stdin, stdout)
        self.assertEqual(rc, 0)

        raw_stdout = stdout.getvalue()
        self.assertEqual(_find_urls_with_trailing_dot(raw_stdout), [])

        lines = [json.loads(line) for line in raw_stdout.splitlines() if line.strip()]
        self.assertEqual(len(lines), 6)

        init_res = lines[0]["result"]
        self.assertEqual(init_res["protocolVersion"], "2025-06-18")
        self.assertEqual(init_res["serverInfo"]["name"], "incishield-mcp")
        self.assertEqual(init_res["serverInfo"]["version"], "1.0.0")

        tools = lines[2]["result"]["tools"]
        self.assertEqual(
            [t["name"] for t in tools],
            [
                "check_cosmetic_allergen_thresholds",
                "expand_essential_oil_allergens",
                "lookup_eu_allergen_2023_1545",
            ],
        )

        check_data = json.loads(lines[3]["result"]["content"][0]["text"])
        self.assertFalse(lines[3]["result"]["isError"])
        self.assertEqual(check_data["threshold_pct"], 0.001)
        self.assertEqual(check_data["threshold_ppm"], 10.0)
        self.assertEqual(check_data["counts"]["allergens_screened"], 82)
        self.assertTrue(check_data["compliant_without_prohibited_substances"])
        self.assertIn("Lavandula Oil/Extract", check_data["appended_allergen_inci_list"])
        self.assertIn("Linalyl Acetate", check_data["appended_allergen_inci_list"])
        self.assertIn("Linalool", check_data["appended_allergen_inci_list"])
        self.assertEqual(
            check_data["pif_allergen_declaration_url"],
            "https://inci.novaerp.vn/pif-allergen-declaration-generator/",
        )
        self.assertEqual(
            check_data["it_pif_allergen_calculator_url"],
            "https://inci.novaerp.vn/it/calcolatore-82-allergeni-cosmetici-pif/",
        )

        oil_data = json.loads(lines[4]["result"]["content"][0]["text"])
        self.assertEqual(oil_data["threshold_ppm"], 100.0)
        self.assertIn("Citrus Limon Peel Oil", oil_data["declarable_grouping_labels"])
        self.assertIn("Limonene", oil_data["declarable_grouping_labels"])
        self.assertIn("Pinene", oil_data["declarable_grouping_labels"])

        lookup_data = json.loads(lines[5]["result"]["content"][0]["text"])
        self.assertTrue(lookup_data["matched"])
        self.assertEqual(
            lookup_data["annex_iii_allergen"]["grouping_label"],
            "Tetramethyl Acetyloctahydronaphthalenes",
        )

    def test_02_leave_on_10ppm_vs_rinse_off_100ppm_threshold_boundary(self) -> None:
        # 0.0025% Limonene = 25 ppm -> declarable in leave-on (>=10 ppm), NOT declarable in rinse-off (<100 ppm)
        leave_on = check_cosmetic_allergen_thresholds(
            product_type="leave-on",
            formula="Aqua:99.9975, Limonene:0.0025",
        )
        self.assertEqual(leave_on["counts"]["declarable_allergens"], 1)
        self.assertEqual(leave_on["declarable_allergens"][0]["final_ppm"], 25.0)
        self.assertIn("Limonene", leave_on["inci_label"])

        rinse_off = check_cosmetic_allergen_thresholds(
            product_type="rinse-off",
            formula="Aqua:99.9975, Limonene:0.0025",
        )
        self.assertEqual(rinse_off["counts"]["declarable_allergens"], 0)
        self.assertEqual(rinse_off["detected_allergens"][0]["final_ppm"], 25.0)
        self.assertFalse(rinse_off["detected_allergens"][0]["declarable"])
        self.assertNotIn("Limonene", rinse_off["inci_label"])

    def test_03_isomer_summation_across_multiple_ingredients(self) -> None:
        # Geranial 6 ppm + Neral 6 ppm -> grouped under Citral = 12 ppm (>= 10 ppm leave-on!)
        res = check_cosmetic_allergen_thresholds(
            product_type="leave-on",
            ingredients=[
                {"name": "Aqua", "concentration_pct": 99.0},
                {
                    "name": "Parfum Accord A",
                    "inci_name": "Parfum",
                    "concentration_pct": 0.5,
                    "allergens": [{"allergen_id": "Geranial", "pct_in_raw_material": 0.12}],
                },
                {
                    "name": "Parfum Accord B",
                    "inci_name": "Parfum",
                    "concentration_pct": 0.5,
                    "allergens": [{"allergen_id": "Neral", "pct_in_raw_material": 0.12}],
                },
            ],
        )
        self.assertEqual(res["counts"]["declarable_allergens"], 1)
        citral = res["declarable_allergens"][0]
        self.assertEqual(citral["grouping_label"], "Citral")
        self.assertEqual(citral["final_ppm"], 12.0)
        self.assertEqual(len(citral["contributions"]), 2)

    def test_04_prohibited_hicc_and_lilial_checks(self) -> None:
        res = check_cosmetic_allergen_thresholds(
            product_type="leave-on",
            ingredients=[
                {"name": "Aqua", "concentration_pct": 99.0},
                {
                    "name": "Legacy Muguet Base",
                    "inci_name": "Parfum",
                    "concentration_pct": 1.0,
                    "allergens": [
                        {"allergen_id": "HICC", "pct_in_raw_material": 0.05},
                        {"allergen_id": "Lilial", "pct_in_raw_material": 0.08},
                    ],
                },
            ],
        )
        self.assertFalse(res["compliant_without_prohibited_substances"])
        self.assertEqual(res["counts"]["prohibited_detected"], 2)
        banned_names = {b["inci_name"] for b in res["prohibited_substances_detected"]}
        self.assertIn("Hydroxyisohexyl 3-Cyclohexene Carboxaldehyde", banned_names)
        self.assertIn("Butylphenyl Methylpropional", banned_names)
        # Prohibited substances must never be appended as compliant INCI allergens
        self.assertNotIn("Hydroxyisohexyl 3-Cyclohexene Carboxaldehyde", res["appended_allergen_inci_list"])
        self.assertNotIn("Butylphenyl Methylpropional", res["appended_allergen_inci_list"])

        # Direct lookup by CAS 80-54-6 (Lilial) and HICC
        lilial_lookup = lookup_eu_allergen_2023_1545(query="80-54-6")
        self.assertTrue(lilial_lookup["matched"])
        self.assertEqual(
            lilial_lookup["prohibited_annex_ii_substance"]["inci_name"],
            "Butylphenyl Methylpropional",
        )

        hicc_lookup = lookup_eu_allergen_2023_1545(query="Lyral")
        self.assertTrue(hicc_lookup["matched"])
        self.assertEqual(
            hicc_lookup["prohibited_annex_ii_substance"]["status"],
            "PROHIBITED_IN_EU_COSMETICS",
        )

    def test_05_essential_oil_expansion_presets(self) -> None:
        for slug in ("lavender", "bergamot-fcf", "sweet-orange", "tea-tree", "rosemary", "lemongrass", "clove-bud"):
            out = expand_essential_oil_allergens(
                essential_oil=slug,
                concentration_pct=0.25,
                product_type="leave-on",
            )
            self.assertGreater(out["declarable_count"], 0, msg=f"Expected declarables for {slug}")

    def test_06_validation_and_jsonrpc_errors(self) -> None:
        bad_call = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 21,
                "method": "tools/call",
                "params": {
                    "name": "check_cosmetic_allergen_thresholds",
                    "arguments": {"product_type": "invalid-mode", "formula": "Aqua:100"},
                },
            }
        )
        self.assertTrue(bad_call["result"]["isError"])

        unknown_tool = handle_jsonrpc_message(
            {
                "jsonrpc": "2.0",
                "id": 22,
                "method": "tools/call",
                "params": {"name": "unknown_tool", "arguments": {}},
            }
        )
        self.assertEqual(unknown_tool["error"]["code"], -32602)

        unknown_method = handle_jsonrpc_message(
            {"jsonrpc": "2.0", "id": 23, "method": "unsupported/method"}
        )
        self.assertEqual(unknown_method["error"]["code"], -32601)

    def test_07_content_length_framing_and_cli_self_test(self) -> None:
        ping_str = json.dumps({"jsonrpc": "2.0", "id": 77, "method": "ping"})
        framed = f"Content-Length: {len(ping_str.encode('utf-8'))}\r\n\r\n{ping_str}"
        out = io.StringIO()
        run_stdio_server(io.StringIO(framed), out)
        self.assertTrue(out.getvalue().startswith("Content-Length:"))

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

        self.assertIn(f"incishield-mcp {__version__}", buf_ver.getvalue())
        self.assertEqual(_find_urls_with_trailing_dot(buf_help.getvalue()), [])
        self_summary = json.loads(buf_self.getvalue())
        self.assertEqual(self_summary["status"], "PASS")
        self.assertEqual(len(self_summary["tools_verified"]), 3)

    def test_08_official_mcp_registry_manifest_readme_and_zero_trailing_dots(self) -> None:
        pkg_root = Path(__file__).resolve().parents[1]
        readme_text = (pkg_root / "README.md").read_text(encoding="utf-8")
        self.assertIn("<!-- mcp-name: io.github.folkkey/incishield-mcp -->", readme_text)
        self.assertEqual(_find_urls_with_trailing_dot(readme_text), [])

        server_json_raw = (pkg_root / "server.json").read_text(encoding="utf-8")
        self.assertEqual(_find_urls_with_trailing_dot(server_json_raw), [])
        server_json = json.loads(server_json_raw)
        self.assertEqual(server_json["name"], "io.github.folkkey/incishield-mcp")
        self.assertEqual(server_json["version"], "1.0.0")
        self.assertLessEqual(len(server_json["description"]), 100)
        self.assertEqual(server_json["websiteUrl"], "https://folkkey.github.io/incishield-mcp/")
        self.assertEqual(server_json["packages"][0]["registryType"], "pypi")
        self.assertEqual(server_json["packages"][0]["identifier"], "incishield-mcp")
        self.assertEqual(server_json["packages"][0]["version"], __version__)
        self.assertEqual(
            server_json["remotes"],
            [{"type": "streamable-http", "url": "https://api.novaerp.vn/mcp/incishield"}],
        )


if __name__ == "__main__":
    unittest.main()
