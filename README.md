# MCP Compliance Servers (`exploitfirst-mcp`, `dutymeter-mcp` & `incishield-mcp`) — Zero-Dependency Python MCP Servers (`uvx`)

[![PyPI: exploitfirst-mcp](https://img.shields.io/pypi/v/exploitfirst-mcp?logo=pypi&label=pypi%3A%20exploitfirst-mcp)](https://pypi.org/project/exploitfirst-mcp/)
[![PyPI: dutymeter-mcp](https://img.shields.io/pypi/v/dutymeter-mcp?logo=pypi&label=pypi%3A%20dutymeter-mcp)](https://pypi.org/project/dutymeter-mcp/)
[![PyPI: incishield-mcp](https://img.shields.io/pypi/v/incishield-mcp?logo=pypi&label=pypi%3A%20incishield-mcp)](https://pypi.org/project/incishield-mcp/)
[![MCP Protocol](https://img.shields.io/badge/MCP-2024--11--05%20%7C%202025--03--26%20%7C%202025--06--18-purple)](https://modelcontextprotocol.io/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0%20(Python%203.9%2B%20stdlib)-brightgreen)](https://github.com/folkkey/mcp-compliance-servers)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

Three **100% Python standard-library (`0` third-party dependencies)** Model Context Protocol (`MCP`) `stdio` servers engineered for **Claude Desktop**, **Claude Code**, **Cursor**, **Windsurf**, **VS Code Copilot**, **Cline**, **Glama.ai**, and **Smithery**:

| PyPI Package | Instant Launch (`uvx`) | Regulatory & Engineering Scope | Exposed MCP Tools |
| :--- | :--- | :--- | :--- |
| **[`exploitfirst-mcp`](https://pypi.org/project/exploitfirst-mcp/)** | `uvx exploitfirst-mcp` | **Zero-PoC CISA KEV + FIRST EPSS SBOM Triage & EU Cyber Resilience Act (Reg 2024/2847)** | `scan_sbom_kev_epss` · `generate_eu_cra_openvex` · `calculate_enisa_article14_deadlines` |
| **[`dutymeter-mcp`](https://pypi.org/project/dutymeter-mcp/)** | `uvx dutymeter-mcp` | **2026–2027 Cross-Border Tariffs (US Section 321 Repeal, EU €3+€2 IOSS) & De Minimis** | `calculate_2026_landed_cost` · `compare_us_section_321_repeal` · `check_eu_cosmetics_82_allergens` |
| **[`incishield-mcp`](https://pypi.org/project/incishield-mcp/)** | `uvx incishield-mcp` | **EU Regulation (EU) 2023/1545 Cosmetic 82-Allergen 10/100 ppm Thresholds, Essential-Oil GC-MS & HICC/Lilial Checks** | `check_cosmetic_allergen_thresholds` · `expand_essential_oil_allergens` · `lookup_eu_allergen_2023_1545` |

---

## Why Zero-Dependency `uvx` MCP Servers?

- **Zero Supply-Chain Bloat (`dependencies = []`):** Pure Python `3.9+` standard library (`json`, `urllib.request`, `datetime`, `hashlib`, `tomllib`) — starts in `<40ms` via `uvx` or `pipx` with zero C extensions or dependency conflicts.
- **Standard MCP `stdio` JSON-RPC 2.0 (`2024-11-05` & `2025-03-26`):** Supports `initialize`, `notifications/initialized`, `ping`, `tools/list`, `tools/call`, `resources/list`, and `prompts/list`, plus `--self-test` and `--help` CLI verification flags.
- **Strictly Zero-PoC Security Policy:** `exploitfirst-mcp` returns strictly defensive remediation versions, CISA KEV flags, FIRST EPSS 30-day probabilities, spec-valid OpenVEX v0.2.0 JSON, and statutory ENISA reporting deadlines — never exploit payloads.

---

## Quick Start: Claude Desktop, Cursor, Windsurf & VS Code

Verify either server from your terminal in 1 second:

```bash
uvx exploitfirst-mcp --self-test
uvx dutymeter-mcp --self-test
```

### 1. Claude Desktop (`claude_desktop_config.json`) & Cursor (`.cursor/mcp.json`)

Copy [`claude_desktop_config.json`](./claude_desktop_config.json) or [`.cursor/mcp.json`](./.cursor/mcp.json):

```json
{
  "mcpServers": {
    "exploitfirst": {
      "command": "uvx",
      "args": ["exploitfirst-mcp"]
    },
    "dutymeter": {
      "command": "uvx",
      "args": ["dutymeter-mcp"]
    }
  }
}
```

### 2. Windsurf (`~/.codeium/windsurf/mcp_config.json`)

Copy [`configs/windsurf_mcp_config.json`](./configs/windsurf_mcp_config.json):

```json
{
  "mcpServers": {
    "exploitfirst": {
      "command": "uvx",
      "args": ["exploitfirst-mcp"]
    },
    "dutymeter": {
      "command": "uvx",
      "args": ["dutymeter-mcp"]
    }
  }
}
```

### 3. VS Code Copilot (`.vscode/mcp.json`)

Copy [`.vscode/mcp.json`](./.vscode/mcp.json):

```json
{
  "servers": {
    "exploitfirst": {
      "type": "stdio",
      "command": "uvx",
      "args": ["exploitfirst-mcp"]
    },
    "dutymeter": {
      "type": "stdio",
      "command": "uvx",
      "args": ["dutymeter-mcp"]
    }
  }
}
```

---

## Complete MCP Tool Reference (6 Tools)

### Server 1: `exploitfirst-mcp` ([`packages/exploitfirst-mcp`](./packages/exploitfirst-mcp))

1. **`scan_sbom_kev_epss`**
   - **Inputs:** `manifest_content` (raw `package.json`, `package-lock.json`, `requirements.txt`, `pyproject.toml`, `go.mod`, `Cargo.lock`, or `bom.cdx.json`), `manifest_filename`, `min_epss` (`0.05`), `kev_only` (`false`), optional `api_key`.
   - **Output:** Prioritized CISA KEV + FIRST EPSS + OSV fixed versions, normalized PURLs, and EU CRA Article 14 reporting trigger flag.
2. **`generate_eu_cra_openvex`**
   - **Inputs:** `cve_id` (e.g. `"CVE-2024-3094"`), `product_purl` (e.g. `"pkg:npm/acme-gateway@2.1.0"`), `status` (`not_affected` | `affected` | `fixed` | `under_investigation`), `justification` (`component_not_present` | `vulnerable_code_not_present` | `vulnerable_code_not_in_execute_path` | `vulnerable_code_cannot_be_controlled_by_adversary` | `inline_mitigations_already_exist`).
   - **Output:** Spec-valid **OpenVEX v0.2.0 JSON** (`@context: "https://openvex.dev/ns/v0.2.0"`) ready for EU CRA Annex VII Technical Files.
3. **`calculate_enisa_article14_deadlines`**
   - **Inputs:** `discovery_iso` (ISO 8601 UTC timestamp or `"now"`), optional `patch_released_iso`, `cve_id`, `product_name`.
   - **Output:** Statutory Regulation (EU) 2024/2847 Article 14 UTC deadlines: **`T+24h` Early Warning**, **`T+72h` Vulnerability Notification**, and **`T+14d` Final Report** with remaining hours and required contents.

### Server 2: `dutymeter-mcp` ([`packages/dutymeter-mcp`](./packages/dutymeter-mcp))

4. **`calculate_2026_landed_cost`**
   - **Inputs:** `origin` (`"CN"`), `dest` (`"US"`, `"DE"`, `"FR"`, `"GB"`, `"JP"`, `"CA"`, `"AU"`, + all 27 EU Member States), `category` (14 curated HS categories or `"custom_hs"`), `value`, `qty`, `shipping`, `currency`, `incoterm` (`"DDP"` | `"DAP"` | `"IOSS"`), `distinct_item_lines`, `eu_warehouse_dispatched`, `additional_tariff_rate`.
   - **Output:** Full 2026–2027 DDP landed cost, US Section 321 repeal + `$2.62` informal / formal MPF, EU `€3` flat duty + `€2` IOSS Union Handling Fee (UHF), Japan `10,000 JPY` / `60%` personal valuation rule, and VAT/GST/JCT breakdown.
5. **`compare_us_section_321_repeal`**
   - **Inputs:** `origin`, `category`, `value`, `qty`, `shipping`, `currency`, `additional_tariff_rate`.
   - **Output:** 5-milestone US Section 321 repeal timeline (`$800` legacy de minimis vs EO 14256, EO 14324, 2026 CBP Interim Final Rule & July 1, 2027 statutory repeal) + Express Informal (`$2.62`) vs Postal (`$7.20`) vs Formal CBP Entry (`0.3464%`, `$32.71`–`$634.62`) MPF comparison.
6. **`check_eu_cosmetics_82_allergens`**
   - **Inputs:** `formula` (`% w/w` string like `"Aqua:98.9, Sweet Orange Peel Oil:0.1, Glycerin:1.0"`), `product_type` (`"leave-on"` `10 ppm` vs `"rinse-off"` `100 ppm`).
   - **Output:** Complete screening across all **82 Commission Regulation (EU) 2023/1545 Annex III fragrance allergens**, automatic essential-oil constituent expansion, Annex III isomer/species grouping summation, prohibited HICC/BMHCA alerts, and EU Article 19(1)(g) INCI label string.

---

## Companion Browser-RAM Studios & Early-Adopter 50% OFF (`LAUNCH50`)

All web studios run **100% client-side in browser RAM / IndexedDB** (zero cloud upload of proprietary SBOMs, COGS spreadsheets, or cosmetic formulations):

| Companion Web Studio | Capabilities | Early-Adopter Promo (`LAUNCH50`) |
| :--- | :--- | :--- |
| **[ExploitFirst KEV Webhook Alerts & SBOM API](https://cve.novaerp.vn/alerts/?utm_source=github_mcp)** | Real-time Slack/Webhook CISA KEV alerts & unlimited package SBOM API | **50% OFF** (`LAUNCH50` -> **$9.50**) |
| **[CRAGate EU CRA OpenVEX v0.2.0 Studio](https://cra.novaerp.vn/openvex-generator/?utm_source=github_mcp)** | Multi-CVE OpenVEX v0.2.0 generator, CycloneDX 1.5 & [ENISA 24h Builder](https://cra.novaerp.vn/enisa-24h/?utm_source=github_mcp) | **50% OFF** (`LAUNCH50` -> **$14.50**) |
| **[DutyMeter Commercial Invoice PDF & Bulk CSV](https://dutymeter.com/commercial-invoice-generator/?utm_source=github_mcp)** | CBP / IOSS Commercial Invoice PDF export, [Section 321 Calculator](https://dutymeter.com/us-section-321-calculator/?utm_source=github_mcp) & 10k-SKU CSV | **50% OFF** (`LAUNCH50` -> **$19.50**) |
| **[InciShield Essential Oil 82-Allergen Calculator](https://inci.novaerp.vn/essential-oil-allergen-calculator/?utm_source=github_mcp)** | Multi-oil GC-MS breakdown, PIF Annex III PDF & local IndexedDB Formula Vault | **50% OFF** (`LAUNCH50` -> **$9.50**) |

---

## Running Unit Tests Locally

```bash
python3 -m unittest discover -s packages/exploitfirst-mcp/tests -v
python3 -m unittest discover -s packages/dutymeter-mcp/tests -v
python3 -m unittest discover -s packages/incishield-mcp/tests -v
```

## License

MIT © [FolkKey Open RegTech & DevSecOps Engineering](https://folkkey.github.io)
