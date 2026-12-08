"""Curated 2026-2027 cross-border tariff schedules, corridors, countries, and ECB FX."""

from __future__ import annotations

from typing import Any

SITE_URL = "https://dutymeter.com/?utm_source=mcp_server"
BULK_CSV_URL = "https://dutymeter.com/bulk-csv/?utm_source=mcp_server"
COMMERCIAL_INVOICE_URL = "https://dutymeter.com/commercial-invoice-generator/?utm_source=mcp_server"
SECTION_321_URL = "https://dutymeter.com/us-section-321-calculator/?utm_source=mcp_server"

STANDARD_DISCLAIMER = (
    "REGULATORY DISCLAIMER: DutyMeter provides indicative 2026-2027 landed-cost, "
    "tariff, VAT/GST/JCT, and de minimis estimates for commercial planning. "
    "Final customs assessment is determined by binding tariff rulings and the "
    "importing customs authority at clearance."
)

US_RULE_DATES: dict[str, str] = {
    "EO_14256_CN_HK": "2025-05-02",
    "EO_14324_GLOBAL": "2025-08-29",
    "CBP_IFR_EXTENSION": "2026-06-24",
    "POSTAL_TRANSITION": "2027-01-20",
    "STATUTORY_REPEAL": "2027-07-01",
}

EU_RULE_DATES: dict[str, str] = {
    "FLAT_DUTY_3EUR": "2026-07-01",
    "UNION_HANDLING_FEE_2EUR": "2026-11-01",
    "IOSS_CAP_REMOVAL": "2028-07-01",
}

DEFAULT_ECB_FX_RATES: dict[str, Any] = {
    "base": "EUR",
    "date": "2026-12-04",
    "rates": {
        "EUR": 1.0,
        "USD": 1.08,
        "JPY": 164.0,
        "GBP": 0.85,
        "CAD": 1.50,
        "AUD": 1.65,
        "CNY": 7.82,
        "CHF": 0.94,
        "SEK": 11.45,
        "PLN": 4.30,
        "DKK": 7.46,
        "CZK": 25.20,
        "HUF": 408.0,
        "RON": 4.98,
        "BGN": 1.9558,
        "KRW": 1510.0,
        "VND": 27400.0,
        "MXN": 21.80,
        "HKD": 8.40,
        "SGD": 1.45,
    },
}

EU_MEMBER_CODES: frozenset[str] = frozenset(
    {
        "AT",
        "BE",
        "BG",
        "HR",
        "CY",
        "CZ",
        "DK",
        "EE",
        "FI",
        "FR",
        "DE",
        "GR",
        "HU",
        "IE",
        "IT",
        "LV",
        "LT",
        "LU",
        "MT",
        "NL",
        "PL",
        "PT",
        "RO",
        "SK",
        "SI",
        "ES",
        "SE",
    }
)


def _eu_country(
    code: str,
    name: str,
    standard_vat: float,
    reduced_food: float,
    reduced_book: float,
    tax_label: str = "Import VAT",
) -> dict[str, Any]:
    return {
        "code": code,
        "name": name,
        "jurisdiction": "EU",
        "is_eu_member": True,
        "currency": "EUR",
        "standard_tax_rate": standard_vat,
        "reduced_food_tax_rate": reduced_food,
        "reduced_book_tax_rate": reduced_book,
        "tax_label": tax_label,
    }


DESTINATION_COUNTRIES: dict[str, dict[str, Any]] = {
    "US": {
        "code": "US",
        "name": "United States",
        "jurisdiction": "US",
        "is_eu_member": False,
        "currency": "USD",
        "standard_tax_rate": 0.0,
        "reduced_food_tax_rate": 0.0,
        "reduced_book_tax_rate": 0.0,
        "tax_label": "Federal Import VAT (N/A - State Sales Tax separate)",
    },
    "EU": {
        "code": "EU",
        "name": "European Union (Standard 21% VAT Benchmark)",
        "jurisdiction": "EU",
        "is_eu_member": True,
        "currency": "EUR",
        "standard_tax_rate": 0.21,
        "reduced_food_tax_rate": 0.09,
        "reduced_book_tax_rate": 0.06,
        "tax_label": "EU Import VAT (IOSS / Member State Benchmark)",
    },
    "GB": {
        "code": "GB",
        "name": "United Kingdom",
        "jurisdiction": "GB",
        "is_eu_member": False,
        "currency": "GBP",
        "standard_tax_rate": 0.20,
        "reduced_food_tax_rate": 0.0,
        "reduced_book_tax_rate": 0.0,
        "tax_label": "UK Import VAT",
    },
    "JP": {
        "code": "JP",
        "name": "Japan",
        "jurisdiction": "JP",
        "is_eu_member": False,
        "currency": "JPY",
        "standard_tax_rate": 0.10,
        "reduced_food_tax_rate": 0.08,
        "reduced_book_tax_rate": 0.10,
        "tax_label": "Japan Consumption Tax (JCT)",
    },
    "CA": {
        "code": "CA",
        "name": "Canada",
        "jurisdiction": "CA",
        "is_eu_member": False,
        "currency": "CAD",
        "standard_tax_rate": 0.05,
        "reduced_food_tax_rate": 0.0,
        "reduced_book_tax_rate": 0.05,
        "tax_label": "Canada Federal GST (Provincial PST/HST varies)",
    },
    "AU": {
        "code": "AU",
        "name": "Australia",
        "jurisdiction": "AU",
        "is_eu_member": False,
        "currency": "AUD",
        "standard_tax_rate": 0.10,
        "reduced_food_tax_rate": 0.10,
        "reduced_book_tax_rate": 0.10,
        "tax_label": "Australia GST",
    },
    # All 27 EU Member States
    "AT": _eu_country("AT", "Austria", 0.20, 0.10, 0.10, "Einfuhrumsatzsteuer (AT VAT)"),
    "BE": _eu_country("BE", "Belgium", 0.21, 0.06, 0.06, "Import VAT (BE BTW/TVA)"),
    "BG": _eu_country("BG", "Bulgaria", 0.20, 0.20, 0.09),
    "HR": _eu_country("HR", "Croatia", 0.25, 0.13, 0.05),
    "CY": _eu_country("CY", "Cyprus", 0.19, 0.05, 0.05),
    "CZ": _eu_country("CZ", "Czechia", 0.21, 0.12, 0.0),
    "DK": _eu_country("DK", "Denmark", 0.25, 0.25, 0.25),
    "EE": _eu_country("EE", "Estonia", 0.24, 0.24, 0.09),
    "FI": _eu_country("FI", "Finland", 0.255, 0.14, 0.10),
    "FR": _eu_country("FR", "France", 0.20, 0.055, 0.055, "TVA a l'importation (FR)"),
    "DE": _eu_country("DE", "Germany", 0.19, 0.07, 0.07, "Einfuhrumsatzsteuer (DE)"),
    "GR": _eu_country("GR", "Greece", 0.24, 0.13, 0.06),
    "HU": _eu_country("HU", "Hungary", 0.27, 0.18, 0.05),
    "IE": _eu_country("IE", "Ireland", 0.23, 0.0, 0.0),
    "IT": _eu_country("IT", "Italy", 0.22, 0.10, 0.04, "IVA all'importazione (IT)"),
    "LV": _eu_country("LV", "Latvia", 0.21, 0.12, 0.05),
    "LT": _eu_country("LT", "Lithuania", 0.21, 0.21, 0.09),
    "LU": _eu_country("LU", "Luxembourg", 0.17, 0.03, 0.03),
    "MT": _eu_country("MT", "Malta", 0.18, 0.0, 0.05),
    "NL": _eu_country("NL", "Netherlands", 0.21, 0.09, 0.09, "Import BTW (NL)"),
    "PL": _eu_country("PL", "Poland", 0.23, 0.05, 0.05),
    "PT": _eu_country("PT", "Portugal", 0.23, 0.06, 0.06),
    "RO": _eu_country("RO", "Romania", 0.19, 0.09, 0.05),
    "SK": _eu_country("SK", "Slovakia", 0.23, 0.19, 0.05),
    "SI": _eu_country("SI", "Slovenia", 0.22, 0.095, 0.05),
    "ES": _eu_country("ES", "Spain", 0.21, 0.10, 0.04, "IVA de importacion (ES)"),
    "SE": _eu_country("SE", "Sweden", 0.25, 0.12, 0.06),
}

# 14 Curated E-Commerce HS Categories
HS_CATEGORIES: dict[str, dict[str, Any]] = {
    "apparel_knit": {
        "id": "apparel_knit",
        "name": "Knitted / Crocheted Apparel (T-Shirts, Sweaters, Hoodies)",
        "hs_prefix": "6109",
        "description": "Knitted or crocheted clothing (HS Chapter 61). Excluded from Japan 10,000 JPY duty-free threshold.",
        "mfn_rates": {"US": 0.165, "EU": 0.12, "JP": 0.109, "GB": 0.12, "CA": 0.18, "AU": 0.05},
        "jp_duty_free_excluded": True,
        "jp_caution_note": "Japan Customs excludes knitted/crocheted apparel (HS 61) from the 10,000 JPY duty and JCT exemption.",
        "tax_treatment": "STANDARD",
    },
    "apparel_woven": {
        "id": "apparel_woven",
        "name": "Woven Apparel (Shirts, Dresses, Jackets)",
        "hs_prefix": "6205",
        "description": "Non-knitted woven textile garments (HS Chapter 62).",
        "mfn_rates": {"US": 0.165, "EU": 0.12, "JP": 0.091, "GB": 0.12, "CA": 0.17, "AU": 0.05},
        "jp_duty_free_excluded": False,
        "tax_treatment": "STANDARD",
    },
    "sneakers_textile": {
        "id": "sneakers_textile",
        "name": "Textile / Synthetic Sneakers & Athletic Shoes",
        "hs_prefix": "6404",
        "description": "Athletic footwear with textile uppers and rubber/plastic soles (HS 6404).",
        "mfn_rates": {"US": 0.20, "EU": 0.169, "JP": 0.08, "GB": 0.16, "CA": 0.18, "AU": 0.05},
        "jp_duty_free_excluded": True,
        "jp_caution_note": "Japan Customs generally excludes footwear (including athletic shoes) from the 10,000 JPY exemption.",
        "tax_treatment": "STANDARD",
    },
    "leather_footwear": {
        "id": "leather_footwear",
        "name": "Leather Footwear & Boots",
        "hs_prefix": "6403",
        "description": "Footwear with leather uppers (HS 6403). Excluded from Japan 10,000 JPY exemption (high JP leather tariff).",
        "mfn_rates": {"US": 0.085, "EU": 0.08, "JP": 0.30, "GB": 0.08, "CA": 0.18, "AU": 0.05},
        "jp_duty_free_excluded": True,
        "jp_caution_note": "Japan Customs excludes leather footwear (HS 6403) from the 10,000 JPY exemption and imposes ~30% MFN duty.",
        "tax_treatment": "STANDARD",
    },
    "leather_bags": {
        "id": "leather_bags",
        "name": "Leather Bags, Handbags & Wallets",
        "hs_prefix": "4202",
        "description": "Leather handbags, backpacks, wallets, and travel goods (HS 4202). Excluded from Japan 10,000 JPY threshold.",
        "mfn_rates": {"US": 0.09, "EU": 0.03, "JP": 0.14, "GB": 0.02, "CA": 0.10, "AU": 0.05},
        "jp_duty_free_excluded": True,
        "jp_caution_note": "Japan Customs excludes leather bags and handbags (HS 4202) from the 10,000 JPY duty and JCT exemption.",
        "tax_treatment": "STANDARD",
    },
    "cosmetics_skincare": {
        "id": "cosmetics_skincare",
        "name": "Cosmetics, Skincare & Personal Care",
        "hs_prefix": "3304",
        "description": "Beauty, makeup, serums, and skin-care preparations (HS 3304).",
        "mfn_rates": {"US": 0.0, "EU": 0.0, "JP": 0.0, "GB": 0.0, "CA": 0.065, "AU": 0.05},
        "jp_duty_free_excluded": False,
        "tax_treatment": "STANDARD",
    },
    "consumer_electronics": {
        "id": "consumer_electronics",
        "name": "Consumer Electronics, Phones & Computer Accessories",
        "hs_prefix": "8517",
        "description": "Smartphones, laptops, peripherals, audio accessories (WTO ITA 0% base MFN).",
        "mfn_rates": {"US": 0.0, "EU": 0.0, "JP": 0.0, "GB": 0.0, "CA": 0.0, "AU": 0.0},
        "jp_duty_free_excluded": False,
        "tax_treatment": "STANDARD",
    },
    "supplements": {
        "id": "supplements",
        "name": "Dietary Supplements & Packaged Food",
        "hs_prefix": "2106",
        "description": "Vitamins, protein powders, packaged snacks & tea (HS 2106).",
        "mfn_rates": {"US": 0.064, "EU": 0.128, "JP": 0.12, "GB": 0.12, "CA": 0.095, "AU": 0.04},
        "jp_duty_free_excluded": False,
        "tax_treatment": "REDUCED_FOOD",
    },
    "watches_jewelry": {
        "id": "watches_jewelry",
        "name": "Watches & Fashion Jewelry",
        "hs_prefix": "7117",
        "description": "Wristwatches and imitation/fashion jewelry (HS 9102/7117).",
        "mfn_rates": {"US": 0.11, "EU": 0.04, "JP": 0.037, "GB": 0.04, "CA": 0.085, "AU": 0.05},
        "jp_duty_free_excluded": False,
        "tax_treatment": "STANDARD",
    },
    "toys_games": {
        "id": "toys_games",
        "name": "Toys, Collectibles & Board Games",
        "hs_prefix": "9503",
        "description": "Plastic/plush toys, puzzles, action figures, board games (HS 9503).",
        "mfn_rates": {"US": 0.0, "EU": 0.047, "JP": 0.039, "GB": 0.04, "CA": 0.0, "AU": 0.05},
        "jp_duty_free_excluded": False,
        "tax_treatment": "STANDARD",
    },
    "home_kitchen": {
        "id": "home_kitchen",
        "name": "Home, Decor & Kitchen Goods",
        "hs_prefix": "7323",
        "description": "Cookware, tableware, storage organizers, household items (HS 7323/3924).",
        "mfn_rates": {"US": 0.034, "EU": 0.032, "JP": 0.039, "GB": 0.02, "CA": 0.065, "AU": 0.05},
        "jp_duty_free_excluded": False,
        "tax_treatment": "STANDARD",
    },
    "books_printed": {
        "id": "books_printed",
        "name": "Printed Books & Publications",
        "hs_prefix": "4901",
        "description": "Printed books, brochures, and manuals (HS 4901 - 0% base MFN duty).",
        "mfn_rates": {"US": 0.0, "EU": 0.0, "JP": 0.0, "GB": 0.0, "CA": 0.0, "AU": 0.0},
        "jp_duty_free_excluded": False,
        "tax_treatment": "REDUCED_BOOK",
    },
    "auto_parts": {
        "id": "auto_parts",
        "name": "Automotive Parts & Accessories",
        "hs_prefix": "8708",
        "description": "Replacement vehicle parts and aftermarket accessories (HS 8708).",
        "mfn_rates": {"US": 0.025, "EU": 0.045, "JP": 0.0, "GB": 0.04, "CA": 0.06, "AU": 0.05},
        "jp_duty_free_excluded": False,
        "tax_treatment": "STANDARD",
    },
    "sporting_goods": {
        "id": "sporting_goods",
        "name": "Sporting, Fitness & Outdoor Gear",
        "hs_prefix": "9506",
        "description": "Exercise equipment, camping gear, outdoor sports accessories (HS 9506).",
        "mfn_rates": {"US": 0.046, "EU": 0.027, "JP": 0.032, "GB": 0.02, "CA": 0.07, "AU": 0.05},
        "jp_duty_free_excluded": False,
        "tax_treatment": "STANDARD",
    },
}

CATEGORY_ALIASES: dict[str, str] = {
    "supplements_food": "supplements",
    "electronics": "consumer_electronics",
    "cosmetics": "cosmetics_skincare",
    "sneakers": "sneakers_textile",
    "footwear": "leather_footwear",
    "bags": "leather_bags",
    "jewelry": "watches_jewelry",
    "toys": "toys_games",
    "books": "books_printed",
    "sports": "sporting_goods",
}

CUSTOM_HS_CATEGORY: dict[str, Any] = {
    "id": "custom_hs",
    "name": "Custom HS Code / User-Defined Rate",
    "hs_prefix": "9999",
    "description": "Supply custom_duty_rate (0..1) and optional hs_code for bespoke tariff simulation.",
    "mfn_rates": {"US": 0.05, "EU": 0.05, "JP": 0.05, "GB": 0.05, "CA": 0.05, "AU": 0.05},
    "jp_duty_free_excluded": False,
    "tax_treatment": "STANDARD",
}

CORRIDORS: dict[str, dict[str, Any]] = {
    "CN-US": {
        "id": "CN-US",
        "origin": "CN",
        "dest": "US",
        "name": "China -> United States",
        "de_minimis_2026": "Repealed ($0 threshold; EO 14256 / EO 14324 / CBP IFR & July 1, 2027 statutory repeal)",
        "valuation": "FOB + Automated Informal MPF ($2.62 courier / $7.20 postal <= $2,500)",
        "calculator_url": "https://dutymeter.com/?origin=CN&dest=US&utm_source=pypi_cli",
    },
    "CN-EU": {
        "id": "CN-EU",
        "origin": "CN",
        "dest": "DE",
        "name": "China -> European Union (DE/FR/ES/IT/NL)",
        "de_minimis_2026": "EUR 150 exemption abolished July 1, 2026 -> EUR 3/line flat duty + EUR 2 UHF (Nov 1, 2026)",
        "valuation": "CIF + Duty + UHF -> Member State Import VAT (19%-27%)",
        "calculator_url": "https://dutymeter.com/?origin=CN&dest=DE&utm_source=pypi_cli",
    },
    "CN-GB": {
        "id": "CN-GB",
        "origin": "CN",
        "dest": "GB",
        "name": "China -> United Kingdom",
        "de_minimis_2026": "GBP 135 customs duty relief (20% HMRC UK VAT collected at checkout)",
        "valuation": "CIF",
        "calculator_url": "https://dutymeter.com/?origin=CN&dest=GB&utm_source=pypi_cli",
    },
    "CN-JP": {
        "id": "CN-JP",
        "origin": "CN",
        "dest": "JP",
        "name": "China -> Japan",
        "de_minimis_2026": "10,000 JPY duty & JCT exemption (60% personal retail rule up to 16,666 JPY; knitwear/footwear/leather excluded)",
        "valuation": "CIF (B2C commercial) or 60% retail (personal use)",
        "calculator_url": "https://dutymeter.com/?origin=CN&dest=JP&utm_source=pypi_cli",
    },
    "US-EU": {
        "id": "US-EU",
        "origin": "US",
        "dest": "DE",
        "name": "United States -> European Union",
        "de_minimis_2026": "EUR 3/line flat duty (<= EUR 150) from July 1, 2026 + EUR 2 UHF from Nov 1, 2026 + VAT",
        "valuation": "CIF",
        "calculator_url": "https://dutymeter.com/?origin=US&dest=DE&utm_source=pypi_cli",
    },
    "GB-EU": {
        "id": "GB-EU",
        "origin": "GB",
        "dest": "FR",
        "name": "United Kingdom -> European Union",
        "de_minimis_2026": "Non-EU origin rules apply unless TCA origin preference proven; EUR 3 flat duty + EUR 2 UHF <= EUR 150",
        "valuation": "CIF",
        "calculator_url": "https://dutymeter.com/?origin=GB&dest=FR&utm_source=pypi_cli",
    },
    "EU-US": {
        "id": "EU-US",
        "origin": "DE",
        "dest": "US",
        "name": "European Union -> United States",
        "de_minimis_2026": "Section 321 ($800) globally suspended (EO 14324 / CBP IFR); full HTS MFN + $2.62 informal MPF",
        "valuation": "FOB",
        "calculator_url": "https://dutymeter.com/?origin=DE&dest=US&utm_source=pypi_cli",
    },
    "US-CA": {
        "id": "US-CA",
        "origin": "US",
        "dest": "CA",
        "name": "United States -> Canada (CUSMA/USMCA)",
        "de_minimis_2026": "Express courier: CAD 150 duty-free / CAD 40 GST-free; Postal: CAD 20",
        "valuation": "FOB + 5% Federal GST",
        "calculator_url": "https://dutymeter.com/?origin=US&dest=CA&utm_source=pypi_cli",
    },
    "US-AU": {
        "id": "US-AU",
        "origin": "US",
        "dest": "AU",
        "name": "United States -> Australia",
        "de_minimis_2026": "AUD 1,000 customs duty threshold; 10% LVIG GST applies on all B2C sales",
        "valuation": "FOB duty / CIF+Duty GST",
        "calculator_url": "https://dutymeter.com/?origin=US&dest=AU&utm_source=pypi_cli",
    },
    "VN-US": {
        "id": "VN-US",
        "origin": "VN",
        "dest": "US",
        "name": "Vietnam -> United States",
        "de_minimis_2026": "Section 321 ($800) suspended globally; HTS MFN duty (e.g. 16.5%-20% apparel/footwear) + MPF",
        "valuation": "FOB",
        "calculator_url": "https://dutymeter.com/?origin=VN&dest=US&utm_source=pypi_cli",
    },
    "KR-JP": {
        "id": "KR-JP",
        "origin": "KR",
        "dest": "JP",
        "name": "South Korea -> Japan (K-Beauty & Apparel)",
        "de_minimis_2026": "Cosmetics <= 16,666 JPY personal retail enter duty/JCT-free; knitwear & leather bags excluded",
        "valuation": "60% Personal Retail or CIF",
        "calculator_url": "https://dutymeter.com/?origin=KR&dest=JP&utm_source=pypi_cli",
    },
}


def resolve_destination_country(code: str) -> dict[str, Any]:
    """Resolve an ISO-2 destination country code (including UK -> GB and EU)."""
    cleaned = str(code or "").strip().upper()
    if cleaned == "UK":
        cleaned = "GB"
    info = DESTINATION_COUNTRIES.get(cleaned)
    if info is None:
        supported = ", ".join(sorted(DESTINATION_COUNTRIES.keys()))
        raise ValueError(
            f"Unsupported destination country '{code}'. Supported codes: {supported}"
        )
    return info


def resolve_category(category_id: str) -> dict[str, Any]:
    """Resolve one of the 14 HS categories (plus aliases and custom_hs)."""
    cleaned = str(category_id or "").strip().lower().replace("-", "_")
    if cleaned == "custom_hs":
        return CUSTOM_HS_CATEGORY
    canonical = CATEGORY_ALIASES.get(cleaned, cleaned)
    info = HS_CATEGORIES.get(canonical)
    if info is None:
        supported = ", ".join(HS_CATEGORIES.keys())
        raise ValueError(
            f"Unsupported HS category '{category_id}'. Supported categories: {supported}"
        )
    return info


def is_eu_origin(code: str) -> bool:
    """Return True if origin code is EU or one of the 27 EU Member States."""
    upper = str(code or "").strip().upper()
    return upper == "EU" or upper in EU_MEMBER_CODES
