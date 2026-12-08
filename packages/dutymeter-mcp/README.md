# `dutymeter-mcp` — Zero-Dependency MCP Server for 2026–2027 Cross-Border Landed Cost, US Section 321 Repeal & EU 2023/1545 82 Cosmetic Allergens

[![PyPI version](https://img.shields.io/pypi/v/dutymeter-mcp?logo=pypi&label=pypi%3A%20dutymeter-mcp)](https://pypi.org/project/dutymeter-mcp/)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue?logo=python)](https://pypi.org/project/dutymeter-mcp/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0%20(stdlib%20only)-brightgreen)](https://github.com/folkkey/mcp-compliance-servers)
[![MCP Protocol](https://img.shields.io/badge/MCP-2024--11--05%20%7C%202025--03--26-purple)](https://github.com/folkkey/mcp-compliance-servers)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

`dutymeter-mcp` is a **100% offline, zero-dependency Python 3.9+ standard-library** Model Context Protocol (`MCP`) `stdio` server giving AI agents (**Claude Desktop**, **Claude Code**, **Cursor**, **Windsurf**, **VS Code Copilot**, **Cline**) deterministic 2026–2027 cross-border tariff math and EU cosmetics allergen compliance:

1. **`calculate_2026_landed_cost`** — Calculates 2026–2027 import duty, VAT/GST/JCT, **US Section 321 repeal + `$2.62` informal / formal MPF**, **EU July 2026 `€3` flat customs duty + Nov 2026 `€2` IOSS Union Handling Fee (UHF)**, **Japan `10,000 JPY` / `60%` personal retail valuation rule**, UK `£135`, Canada CUSMA, and Australia `AUD 1,000` across **33 destination countries** and **14 HS categories** (plus custom HS rates).
2. **`compare_us_section_321_repeal`** — Side-by-side impact simulator comparing **Legacy `$800` Section 321 de minimis** vs **2026 CBP Interim Final Rule / 2027 Statutory Repeal**, plus **Express Courier Informal (`$2.62`)** vs **Postal Dutiable (`$7.20`)** vs **Formal CBP Entry (`0.3464%`, `$32.71`–`$634.62`)** MPF.
3. **`check_eu_cosmetics_82_allergens`** — Audits any cosmetic or essential-oil `% w/w` formula string against all **82 Commission Regulation (EU) 2023/1545 Annex III fragrance allergens** (enforceable for new products since **July 31, 2026**; shelf withdrawal **July 31, 2028**), enforcing Leave-On (`10 ppm` / `0.001%`) vs Rinse-Off (`100 ppm` / `0.01%`) thresholds, Annex III isomer/species grouping summation, and EU Article 19(1)(g) INCI label generation.

---

## Instant Setup (`uvx` / `pipx` / `pip`)

Runs 100% offline in local RAM with zero external packages:

```bash
# Verify locally in 1 second:
uvx dutymeter-mcp --self-test
```

### Claude Desktop (`claude_desktop_config.json`) / Cursor (`.cursor/mcp.json`) / Windsurf

```json
{
  "mcpServers": {
    "dutymeter": {
      "command": "uvx",
      "args": ["dutymeter-mcp"]
    }
  }
}
```

---

## Exposed MCP Tools

### 1. `calculate_2026_landed_cost`
- **Key Arguments:** `origin` (`"CN"`), `dest` (`"US"`, `"DE"`, `"FR"`, `"GB"`, `"JP"`, `"CA"`, `"AU"`, + all 27 EU Member States), `category` (`"apparel_knit"`, `"cosmetics_skincare"`, `"sneakers_textile"`, `"consumer_electronics"`, etc. or `"custom_hs"`), `value`, `qty`, `shipping`, `currency`, `incoterm` (`"DDP"`, `"DAP"`, `"IOSS"`), `distinct_item_lines`, `eu_warehouse_dispatched`, `additional_tariff_rate`.
- **Returns:** Exact destination-currency & input-currency landed cost, duty/VAT/MPF/UHF breakdown, applied statutory citations, and DDP unit economics.

### 2. `compare_us_section_321_repeal`
- **Key Arguments:** `origin`, `category`, `value`, `qty`, `shipping`, `currency`, `additional_tariff_rate`.
- **Returns:** 5-milestone Section 321 repeal timeline (`2025-04-01` -> `2027-07-01`), added cost in USD & `% of goods`, and Express Informal (`$2.62`) vs Postal (`$7.20`) vs Formal Entry (`$32.71`–`$634.62`) MPF comparison.

### 3. `check_eu_cosmetics_82_allergens`
- **Key Arguments:**
  - `formula` *(string, required)* — e.g. `"Aqua:98.9, Sweet Orange Peel Oil:0.1, Glycerin:1.0"` or `"Aqua:85, Limonene:0.0007, d-Limonene:0.0005, Menthol:0.0015"`.
  - `product_type` *(string, default `"leave-on"`)* — `"leave-on"` (`10 ppm`) or `"rinse-off"` (`100 ppm`).
- **Returns:** All detected & declarable Annex III allergens, newly added 2023/1545 triggers, prohibited substance warnings (HICC/Lyral, BMHCA/Lilial), and ready-to-print EU INCI label string.

---

## Companion Browser Studios & Early-Adopter 50% OFF (`LAUNCH50`)

| Tool / Generator | 100% Browser-RAM Privacy Architecture | Early-Adopter Offer |
| :--- | :--- | :--- |
| **[DutyMeter Commercial Invoice PDF & 10k-SKU Bulk CSV](https://dutymeter.com/commercial-invoice-generator/?utm_source=pypi_mcp)** | CBP / EU IOSS Commercial Invoice PDF generator + 10,000-row CSV DDP margin simulator | **50% OFF** w/ code `LAUNCH50` -> **$19.50** |
| **[US Section 321 Repeal Calculator](https://dutymeter.com/us-section-321-calculator/?utm_source=pypi_mcp)** | Interactive informal vs formal MPF & Section 301 margin impact modeler | Free interactive calculator |
| **[InciShield Essential Oil 82-Allergen Calculator](https://inci.novaerp.vn/essential-oil-allergen-calculator/?utm_source=pypi_mcp)** | Multi-oil GC-MS breakdown, PIF Annex III declaration PDF & local IndexedDB Formula Vault | **50% OFF** w/ code `LAUNCH50` -> **$9.50** |

## License

MIT © FolkKey / DutyMeter & InciShield Engineering — [https://github.com/folkkey/mcp-compliance-servers](https://github.com/folkkey/mcp-compliance-servers)
