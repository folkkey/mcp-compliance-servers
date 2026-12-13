# `incishield-mcp` — Zero-Dependency MCP Server for EU Regulation (EU) 2023/1545 Cosmetic 82-Allergen Thresholds, Essential-Oil GC-MS Breakdown & Prohibited HICC/Lilial Checks

<!-- mcp-name: io.github.folkkey/incishield-mcp -->

[![PyPI version](https://img.shields.io/pypi/v/incishield-mcp?logo=pypi&label=pypi%3A%20incishield-mcp)](https://pypi.org/project/incishield-mcp/)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue?logo=python)](https://pypi.org/project/incishield-mcp/)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0%20(stdlib%20only)-brightgreen)](https://github.com/folkkey/mcp-compliance-servers)
[![MCP Protocol](https://img.shields.io/badge/MCP-2024--11--05%20%7C%202025--03--26%20%7C%202025--06--18-purple)](https://folkkey.github.io/incishield-mcp/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

`incishield-mcp` is a **100% Python standard-library (`0` third-party dependencies)** Model Context Protocol (`MCP`) `stdio` server (paired with a public authless **Streamable-HTTP** remote endpoint at `https://api.novaerp.vn/mcp/incishield`) giving AI assistants (**Claude Desktop**, **Claude Code**, **Cursor**, **Windsurf**, **VS Code Copilot**, **Cline**) deterministic cosmetic regulatory calculation tools under **Commission Regulation (EU) 2023/1545** amending **Regulation (EC) No 1223/2009 Annex III**:

1. **`check_cosmetic_allergen_thresholds`** — Evaluates cosmetic formulations (`leave-on` `0.001%` / `10 ppm` vs `rinse-off` `0.01%` / `100 ppm`) across all **82 EU Regulation (EU) 2023/1545 Annex III fragrance allergens**, aggregates isomer & botanical species groups, generates compliant **Article 19(1)(g) INCI ingredient labels**, enforces **July 31, 2026** (new products) & **July 31, 2028** (off-shelf withdrawal) transition deadlines, and blocks prohibited Annex II substances (**HICC / Lyral** under Reg. (EU) 2017/1410 & **Lilial / BMHCA** under Reg. (EU) 2021/1902).
2. **`expand_essential_oil_allergens`** — Computes upper-bound GC-MS Annex III allergen contributions (`% w/w` and `ppm`) for 15 curated essential oils (Lavender, Bergamot FCF, Sweet Orange, Lemon, Peppermint, Spearmint, Tea Tree, Eucalyptus, Rosemary, Ylang-Ylang, Lemongrass, Clove Bud, Rose Otto, Geranium Bourbon) at any finished-product dosage.
3. **`lookup_eu_allergen_2023_1545`** — Resolves official Annex III grouping labels, CAS/EC numbers, Annex III entry references, `<10 mmol/L` terpene peroxide limits, prohibited legacy status (HICC / Lilial), or essential oil GC-MS constituent profiles.

---

## Instant Setup (`uvx` Local `stdio` or Remote `streamable-http`)

### Option A — Local Zero-Dependency `stdio` (`uvx` / `pipx`)

Runs offline on any Python `>=3.9` with zero third-party packages:

```bash
# Verify locally in 1 second:
uvx incishield-mcp --self-test
```

```json
{
  "mcpServers": {
    "incishield": {
      "command": "uvx",
      "args": ["incishield-mcp"]
    }
  }
}
```

### Option B — Public Authless Remote Streamable-HTTP

```json
{
  "mcpServers": {
    "incishield": {
      "type": "streamable-http",
      "url": "https://api.novaerp.vn/mcp/incishield"
    }
  }
}
```

Setup & connector documentation: [https://folkkey.github.io/incishield-mcp/](https://folkkey.github.io/incishield-mcp/)

---

## Exposed MCP Tools

### 1. `check_cosmetic_allergen_thresholds`
- **Arguments:**
  - `product_type` *(string, `"leave-on"` or `"rinse-off"`, default `"leave-on"`)* — `0.001%` (`10 ppm`) for leave-on; `0.01%` (`100 ppm`) for rinse-off.
  - `formula` *(string, optional)* — Compact `% w/w` formula string, e.g. `"Aqua:84.5, Glycerin:5, Lavender Essential Oil:0.5, Shea Butter:10"`.
  - `ingredients` *(array, optional)* — Structured array of `{ name, inci_name?, concentration_pct, essential_oil_id?, allergens?: [{ allergen_id, pct_in_raw_material }] }` for supplier IFRA/SDS batch certificates.
  - `formula_name` *(string, optional)* — Cosmetic formulation name for CPSR/PIF reference.
  - `reference_code` *(string, optional)* — Batch or PIF dossier code.
- **Returns:** Exact ppm & `% w/w` per Annex III group, declarable list, newly added Reg. (EU) 2023/1545 triggers, prohibited HICC/Lilial alerts, and EU Art. 19(1)(g) INCI label string.

### 2. `expand_essential_oil_allergens`
- **Arguments:**
  - `essential_oil` *(string, required)* — Essential oil slug, INCI name, CAS number, or common name (e.g. `"lavender"`, `"bergamot-fcf"`, `"lemon"`, `"tea-tree"`, `"rosemary"`, `"clove-bud"`).
  - `concentration_pct` *(number, default `0.5`)* — Dosage `% w/w` in the finished cosmetic product (`0`–`100`).
  - `product_type` *(string, default `"leave-on"`)* — `"leave-on"` (`10 ppm`) or `"rinse-off"` (`100 ppm`).
- **Returns:** Constituent-by-constituent Annex III allergen ppm breakdown and declarable status at the target dosage.

### 3. `lookup_eu_allergen_2023_1545`
- **Arguments:**
  - `query` *(string, required)* — Allergen INCI name, grouping label, CAS number, trade alias (`"Iso E Super"`, `"Lilial"`, `"HICC"`, `"Rose Ketones"`), or essential oil name.
- **Returns:** Official Annex III / Annex II reference, CAS/EC numbers, isomer/botanical grouping rules, thresholds, and formulation notes.

---

## Full 82-Row PIF / CPSR Annex III CSV & PDF Dossier Studios (100% Browser RAM)

For complete 82-row CPSR/PIF Annex III declaration tables, supplier SDS CSV matrix parsing, and unwatermarked PDF/CSV regulatory dossiers (zero server upload of proprietary formulas):

- **PIF 82-Allergen Declaration Generator (EN):** [https://inci.novaerp.vn/pif-allergen-declaration-generator/](https://inci.novaerp.vn/pif-allergen-declaration-generator/)
- **Calcolatore 82 Allergeni Cosmetici PIF (IT):** [https://inci.novaerp.vn/it/calcolatore-82-allergeni-cosmetici-pif/](https://inci.novaerp.vn/it/calcolatore-82-allergeni-cosmetici-pif/)
- **EU 2023/1545 PIF Annex III Spreadsheet Template:** [https://inci.novaerp.vn/eu-2023-1545-pif-annex-iii-spreadsheet-template/](https://inci.novaerp.vn/eu-2023-1545-pif-annex-iii-spreadsheet-template/)

## License

MIT © FolkKey / InciShield Regulatory Engineering — [https://github.com/folkkey/mcp-compliance-servers](https://github.com/folkkey/mcp-compliance-servers)
