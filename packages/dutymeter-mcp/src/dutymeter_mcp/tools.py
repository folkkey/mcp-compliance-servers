"""MCP tools for 2026-2027 cross-border landed cost, US Section 321 repeal & EU 82 cosmetic allergens."""

from __future__ import annotations

import datetime
import json
import math
import re
from typing import Any, Mapping, Optional, Sequence

from .allergens import (
    ALLERGENS_2023_1545,
    ESSENTIAL_OIL_PRESETS,
    EU_2023_1545_DEADLINES,
    LEAVE_ON_THRESHOLD_PCT,
    RINSE_OFF_THRESHOLD_PCT,
)
from .tariff_data import (
    BIG6_DE_MINIMIS_2026,
    BIG6_DE_MINIMIS_ORDER,
    BULK_CSV_URL,
    COMMERCIAL_INVOICE_URL,
    DE_MINIMIS_URL,
    DEFAULT_ECB_FX_RATES,
    DEFAULT_SUPPLIER_ORIGIN_CODES,
    EU_RULE_DATES,
    HS_FINDER_URL,
    LLMS_TXT_URL,
    SECTION_321_URL,
    SITE_URL,
    STANDARD_DISCLAIMER,
    SUPPLIER_COMPARISON_URL,
    SUPPLIER_ORIGINS,
    US_RULE_DATES,
    is_eu_origin,
    resolve_category,
    resolve_destination_country,
)

ESSENTIAL_OIL_CALCULATOR_URL = (
    "https://inci.novaerp.vn/essential-oil-allergen-calculator/?utm_source=mcp_server"
)
PIF_GENERATOR_URL = (
    "https://inci.novaerp.vn/pif-allergen-declaration-generator/?utm_source=mcp_server"
)

DEFAULT_EFFECTIVE_DATE = "2026-11-15"
ZERO_DECIMAL_CURRENCIES = frozenset({"JPY", "HUF", "KRW", "VND"})
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

VALID_INCOTERMS = ("DDP", "DAP", "IOSS")
VALID_IMPORT_MODES = ("B2C_COMMERCIAL", "PERSONAL")
VALID_SHIPPING_CHANNELS = ("EXPRESS_COURIER", "POSTAL")

FLOAT_EPSILON = 1e-9
NEAR_THRESHOLD_BAND = 0.20
VALID_PRODUCT_TYPES = ("leave-on", "rinse-off")


class DutyMeterMcpError(Exception):
    """Raised when tool arguments fail validation."""


def get_currency_decimals(currency: str) -> int:
    return 0 if str(currency or "").strip().upper() in ZERO_DECIMAL_CURRENCIES else 2


def round_money(amount: float, currency: str) -> float:
    if not math.isfinite(amount):
        raise DutyMeterMcpError(f"Invalid monetary amount: {amount}")
    decimals = get_currency_decimals(currency)
    factor = 10**decimals
    rounded = math.floor((amount + 1e-12) * factor + 0.5) / factor
    return float(int(rounded)) if decimals == 0 else round(rounded, decimals)


def get_fx_rate(
    from_currency: str,
    to_currency: str,
    fx_rates: Optional[Mapping[str, Any]] = None,
) -> float:
    snapshot = fx_rates or DEFAULT_ECB_FX_RATES
    rates = snapshot.get("rates", {})
    src = str(from_currency or "").strip().upper()
    dst = str(to_currency or "").strip().upper()
    if src == dst:
        return 1.0
    src_per_eur = 1.0 if src == "EUR" else rates.get(src)
    dst_per_eur = 1.0 if dst == "EUR" else rates.get(dst)
    if not isinstance(src_per_eur, (int, float)) or src_per_eur <= 0:
        raise DutyMeterMcpError(f"Unsupported FX currency code: '{from_currency}'")
    if not isinstance(dst_per_eur, (int, float)) or dst_per_eur <= 0:
        raise DutyMeterMcpError(f"Unsupported FX currency code: '{to_currency}'")
    return float(dst_per_eur) / float(src_per_eur)


def convert_currency(
    amount: float,
    from_currency: str,
    to_currency: str,
    fx_rates: Optional[Mapping[str, Any]] = None,
) -> float:
    if not math.isfinite(amount):
        raise DutyMeterMcpError(f"Invalid monetary amount: {amount}")
    return float(amount) * get_fx_rate(from_currency, to_currency, fx_rates)


def _validate_iso_date(date_str: str) -> str:
    cleaned = str(date_str or "").strip()
    if not ISO_DATE_RE.match(cleaned):
        raise DutyMeterMcpError(f"Invalid effective_date '{date_str}'. Expected YYYY-MM-DD.")
    year, month, day = (int(part) for part in cleaned.split("-"))
    try:
        datetime.date(year, month, day)
    except ValueError as exc:
        raise DutyMeterMcpError(f"Invalid calendar date '{date_str}': {exc}") from exc
    return cleaned


def _resolve_tax_rate_for_category(
    destination: Mapping[str, Any],
    category: Mapping[str, Any],
) -> float:
    treatment = category.get("tax_treatment", "STANDARD")
    if treatment == "REDUCED_FOOD":
        return float(destination["reduced_food_tax_rate"])
    if treatment == "REDUCED_BOOK":
        return float(destination["reduced_book_tax_rate"])
    return float(destination["standard_tax_rate"])


def _truncate_1000_jpy(amount: float) -> float:
    if amount <= 0:
        return 0.0
    return float(int(math.floor(amount / 1000.0)) * 1000)


def _truncate_100_jpy(amount: float) -> float:
    if amount <= 0:
        return 0.0
    return float(int(math.floor(amount / 100.0)) * 100)


def _eval_us(ctx: Mapping[str, Any]) -> dict[str, Any]:
    rules_applied: list[dict[str, Any]] = []
    warnings: list[str] = []
    goods_usd = round_money(ctx["goods_dest_exact"], "USD")
    origin = ctx["origin"]
    eff_date = ctx["effective_date"]

    if origin == "US":
        rules_applied.append(
            {
                "code": "US_DOMESTIC",
                "title": "Domestic US Shipment (No Import Customs)",
                "legal_ref": "19 U.S.C. Chapter 4",
                "impact_dest": 0.0,
            }
        )
        return {
            "valuation_method": "DOMESTIC_OR_INTRA_EU",
            "customs_value_dest": goods_usd,
            "de_minimis_exempt": True,
            "de_minimis_reason": "Domestic US shipment - no cross-border import duty.",
            "ioss_eligible": False,
            "ad_valorem_duty_dest": 0.0,
            "flat_duty_dest": 0.0,
            "additional_tariff_dest": 0.0,
            "union_handling_fee_dest": 0.0,
            "mpf_dest": 0.0,
            "carrier_fee_dest": 0.0,
            "vat_taxable_base_dest": 0.0,
            "vat_rate": 0.0,
            "vat_dest": 0.0,
            "rules_applied": rules_applied,
            "warnings": ["State sales tax may still apply based on destination state nexus."],
        }

    is_cn_hk = origin in ("CN", "HK")
    under_800 = ctx["goods_dest_exact"] <= 800.0
    de_minimis_exempt = False

    if eff_date < US_RULE_DATES["EO_14256_CN_HK"]:
        if under_800:
            de_minimis_exempt = True
            de_minimis_reason = "Exempt under legacy US Section 321 ($800 de minimis) prior to May 2, 2025."
            rules_applied.append(
                {
                    "code": "US_SEC_321_EXEMPT",
                    "title": "US Section 321 De Minimis Exemption (<= $800)",
                    "legal_ref": "19 U.S.C. 1321(a)(2)(C)",
                    "impact_dest": 0.0,
                }
            )
        else:
            de_minimis_reason = f"Goods value (${goods_usd:.2f}) exceeds $800 threshold."
    elif eff_date < US_RULE_DATES["EO_14324_GLOBAL"]:
        if is_cn_hk:
            de_minimis_reason = (
                "Section 321 ($800) de minimis terminated for CN/HK origin effective May 2, 2025 (EO 14256)."
            )
            rules_applied.append(
                {
                    "code": "US_EO_14256_CN_HK_SUSPENSION",
                    "title": "US EO 14256 - Section 321 Revoked for CN/HK Origin",
                    "legal_ref": "Executive Order 14256",
                    "impact_dest": 0.0,
                }
            )
        elif under_800:
            de_minimis_exempt = True
            de_minimis_reason = (
                "Exempt under Section 321 (<= $800, non-CN/HK) prior to Aug 29, 2025 global suspension."
            )
            rules_applied.append(
                {
                    "code": "US_SEC_321_EXEMPT",
                    "title": "US Section 321 De Minimis Exemption (Non-CN/HK)",
                    "legal_ref": "19 U.S.C. 1321(a)(2)(C)",
                    "impact_dest": 0.0,
                }
            )
        else:
            de_minimis_reason = f"Goods value (${goods_usd:.2f}) exceeds $800 threshold."
    elif eff_date < US_RULE_DATES["CBP_IFR_EXTENSION"]:
        de_minimis_reason = (
            "US Section 321 ($800) de minimis globally suspended effective Aug 29, 2025 (EO 14324)."
        )
        rules_applied.append(
            {
                "code": "US_EO_14324_GLOBAL_SUSPENSION",
                "title": "US EO 14324 - Global Suspension of Section 321 ($800)",
                "legal_ref": "Executive Order 14324",
                "impact_dest": 0.0,
            }
        )
    elif eff_date < US_RULE_DATES["STATUTORY_REPEAL"]:
        de_minimis_reason = (
            "US Section 321 ($800) global suspension extended indefinitely under CBP Interim Final Rule (June 24, 2026)."
        )
        rules_applied.append(
            {
                "code": "US_CBP_IFR_2026_EXTENSION",
                "title": "US CBP Interim Final Rule - Indefinite Section 321 Suspension",
                "legal_ref": "CBP Interim Final Rule (2026-06-24)",
                "impact_dest": 0.0,
            }
        )
    else:
        de_minimis_reason = (
            "US Section 321 ($800) commercial de minimis permanently repealed by statute effective July 1, 2027."
        )
        rules_applied.append(
            {
                "code": "US_SEC_321_STATUTORY_REPEAL",
                "title": "US Statutory Repeal of Section 321 ($800) De Minimis",
                "legal_ref": "19 U.S.C. 1321 Repeal (2027-07-01)",
                "impact_dest": 0.0,
            }
        )

    ad_valorem_duty = 0.0
    additional_tariff = 0.0
    mpf = 0.0

    if not de_minimis_exempt:
        ad_valorem_duty = round_money(ctx["goods_dest_exact"] * ctx["mfn_rate"], "USD")
        additional_tariff = round_money(
            ctx["goods_dest_exact"] * ctx["additional_tariff_rate"], "USD"
        )
        if under_800 and rules_applied:
            rules_applied[0]["impact_dest"] = round_money(
                ad_valorem_duty + additional_tariff, "USD"
            )

        if ctx["goods_dest_exact"] > 2500.0:
            raw_mpf = round_money(ctx["goods_dest_exact"] * 0.003464, "USD")
            mpf = min(634.62, max(32.71, raw_mpf))
            rules_applied.append(
                {
                    "code": "US_MPF_FORMAL",
                    "title": "US Formal Entry Merchandise Processing Fee (MPF)",
                    "legal_ref": "19 CFR 24.23 (0.3464%, min $32.71, max $634.62)",
                    "impact_dest": mpf,
                }
            )
        elif ctx["shipping_channel"] == "POSTAL":
            mpf = 7.20
            rules_applied.append(
                {
                    "code": "US_POSTAL_PROCESSING_FEE",
                    "title": "CBP Dutiable Mail Processing Fee",
                    "legal_ref": "19 CFR 24.22(f)",
                    "impact_dest": mpf,
                }
            )
        else:
            mpf = 2.62
            rules_applied.append(
                {
                    "code": "US_MPF_INFORMAL",
                    "title": "US Informal Entry Automated MPF",
                    "legal_ref": "19 CFR 24.23(b)(2)",
                    "impact_dest": mpf,
                }
            )

    carrier_fee = 0.0
    if (
        not de_minimis_exempt
        and ctx["incoterm"] == "DAP"
        and (ad_valorem_duty + additional_tariff + mpf) > 0
    ):
        carrier_fee = 8.55 if ctx["shipping_channel"] == "POSTAL" else 14.00
        warnings.append(
            f"DAP delivery triggers an estimated carrier disbursement fee (${carrier_fee:.2f}) collected from buyer."
        )

    if not de_minimis_exempt and ctx["additional_tariff_rate"] == 0 and is_cn_hk:
        warnings.append(
            "Origin is CN/HK: base MFN HTS rate shown. Pass additional_tariff_rate (e.g. 0.20) to model Section 301 / reciprocal tariffs."
        )

    return {
        "valuation_method": "FOB",
        "customs_value_dest": goods_usd,
        "de_minimis_exempt": de_minimis_exempt,
        "de_minimis_reason": de_minimis_reason,
        "ioss_eligible": False,
        "ad_valorem_duty_dest": ad_valorem_duty,
        "flat_duty_dest": 0.0,
        "additional_tariff_dest": additional_tariff,
        "union_handling_fee_dest": 0.0,
        "mpf_dest": mpf,
        "carrier_fee_dest": carrier_fee,
        "vat_taxable_base_dest": 0.0,
        "vat_rate": 0.0,
        "vat_dest": 0.0,
        "rules_applied": rules_applied,
        "warnings": warnings,
    }


def _eval_eu(ctx: Mapping[str, Any]) -> dict[str, Any]:
    rules_applied: list[dict[str, Any]] = []
    warnings: list[str] = []
    goods_eur = round_money(ctx["goods_dest_exact"], "EUR")
    cif_eur = round_money(ctx["cif_dest_exact"], "EUR")
    vat_rate = _resolve_tax_rate_for_category(ctx["destination"], ctx["category"])
    eff_date = ctx["effective_date"]

    if is_eu_origin(ctx["origin"]):
        vat_dest = round_money(cif_eur * vat_rate, "EUR")
        rules_applied.append(
            {
                "code": "EU_INTRA_UNION_SINGLE_MARKET",
                "title": "Intra-EU Shipment (EU Customs Union)",
                "legal_ref": "Union Customs Code (EU) No 952/2013",
                "impact_dest": 0.0,
            }
        )
        return {
            "valuation_method": "DOMESTIC_OR_INTRA_EU",
            "customs_value_dest": cif_eur,
            "de_minimis_exempt": True,
            "de_minimis_reason": "Intra-EU Customs Union shipment - zero customs duty.",
            "ioss_eligible": False,
            "ad_valorem_duty_dest": 0.0,
            "flat_duty_dest": 0.0,
            "additional_tariff_dest": 0.0,
            "union_handling_fee_dest": 0.0,
            "mpf_dest": 0.0,
            "carrier_fee_dest": 0.0,
            "vat_taxable_base_dest": cif_eur,
            "vat_rate": vat_rate,
            "vat_dest": vat_dest,
            "rules_applied": rules_applied,
            "warnings": [
                "Intra-EU shipment: no EUR 3 flat duty or EUR 2 UHF applies; OSS/domestic VAT applies."
            ],
        }

    under_150 = ctx["goods_dest_exact"] <= 150.0
    de_minimis_exempt = False
    ad_valorem_duty = 0.0
    flat_duty = 0.0
    additional_tariff = 0.0
    uhf = 0.0
    ioss_eligible = False

    if eff_date < EU_RULE_DATES["FLAT_DUTY_3EUR"]:
        ioss_eligible = ctx["import_mode"] == "B2C_COMMERCIAL" and under_150
        if under_150:
            de_minimis_exempt = True
            de_minimis_reason = (
                "Exempt from EU customs duty (intrinsic <= EUR 150) prior to July 1, 2026; Import VAT applies."
            )
            rules_applied.append(
                {
                    "code": "EU_LEGACY_150_EXEMPT",
                    "title": "Legacy EU EUR 150 Customs Duty Exemption",
                    "legal_ref": "Council Reg (EC) No 1186/2009 Art. 23",
                    "impact_dest": 0.0,
                }
            )
        else:
            de_minimis_reason = (
                f"Intrinsic goods value (EUR {goods_eur:.2f}) exceeds EUR 150; TARIC MFN duty applies on CIF."
            )
            ad_valorem_duty = round_money(ctx["cif_dest_exact"] * ctx["mfn_rate"], "EUR")
            additional_tariff = round_money(
                ctx["cif_dest_exact"] * ctx["additional_tariff_rate"], "EUR"
            )
            rules_applied.append(
                {
                    "code": "EU_AD_VALOREM_TARIC",
                    "title": "EU Standard Ad Valorem Customs Duty (> EUR 150)",
                    "legal_ref": "EU TARIC / UCC",
                    "impact_dest": round_money(ad_valorem_duty + additional_tariff, "EUR"),
                }
            )
    elif eff_date < EU_RULE_DATES["IOSS_CAP_REMOVAL"]:
        ioss_eligible = ctx["import_mode"] == "B2C_COMMERCIAL" and under_150
        if under_150:
            de_minimis_reason = (
                "EU EUR 150 duty exemption abolished July 1, 2026 - replaced by interim EUR 3 flat duty per distinct HS item line."
            )
            flat_duty = round_money(3.0 * ctx["distinct_item_lines"], "EUR")
            additional_tariff = round_money(
                ctx["cif_dest_exact"] * ctx["additional_tariff_rate"], "EUR"
            )
            rules_applied.append(
                {
                    "code": "EU_2026_FLAT_DUTY_3EUR",
                    "title": "EU Interim EUR 3 Flat Customs Duty (<= EUR 150 Consignments)",
                    "legal_ref": "EU Customs Reform Interim Measure (2026-07-01)",
                    "impact_dest": flat_duty,
                }
            )
            if eff_date >= EU_RULE_DATES["UNION_HANDLING_FEE_2EUR"]:
                uhf = 0.50 if ctx["eu_warehouse_dispatched"] else 2.00
                rules_applied.append(
                    {
                        "code": (
                            "EU_2026_UHF_WAREHOUSE_050EUR"
                            if ctx["eu_warehouse_dispatched"]
                            else "EU_2026_UHF_DIRECT_2EUR"
                        ),
                        "title": (
                            "EU Union Handling Fee - EU Warehouse Reduced Rate (EUR 0.50)"
                            if ctx["eu_warehouse_dispatched"]
                            else "EU Union Handling Fee (UHF) - Direct Non-EU Parcel (EUR 2.00)"
                        ),
                        "legal_ref": "EU Customs Reform Handling Fee (2026-11-01)",
                        "impact_dest": uhf,
                    }
                )
        else:
            de_minimis_reason = (
                f"Intrinsic goods value (EUR {goods_eur:.2f}) exceeds EUR 150; standard EU TARIC duty applies on CIF."
            )
            ad_valorem_duty = round_money(ctx["cif_dest_exact"] * ctx["mfn_rate"], "EUR")
            additional_tariff = round_money(
                ctx["cif_dest_exact"] * ctx["additional_tariff_rate"], "EUR"
            )
            rules_applied.append(
                {
                    "code": "EU_AD_VALOREM_TARIC",
                    "title": "EU Standard Ad Valorem Customs Duty (> EUR 150)",
                    "legal_ref": "EU TARIC / UCC",
                    "impact_dest": round_money(ad_valorem_duty + additional_tariff, "EUR"),
                }
            )
    else:
        ioss_eligible = ctx["import_mode"] == "B2C_COMMERCIAL"
        de_minimis_reason = (
            "Full EU Customs Reform in force (July 1, 2028): EUR 150 IOSS cap removed and full ad valorem duties apply."
        )
        ad_valorem_duty = round_money(ctx["cif_dest_exact"] * ctx["mfn_rate"], "EUR")
        additional_tariff = round_money(
            ctx["cif_dest_exact"] * ctx["additional_tariff_rate"], "EUR"
        )
        uhf = 0.50 if ctx["eu_warehouse_dispatched"] else 2.00
        rules_applied.append(
            {
                "code": "EU_2028_FULL_AD_VALOREM_NO_IOSS_CAP",
                "title": "EU 2028 Customs Data Hub - Full Ad Valorem & Uncapped IOSS",
                "legal_ref": "EU Customs Reform (2028-07-01)",
                "impact_dest": round_money(ad_valorem_duty + additional_tariff, "EUR"),
            }
        )
        rules_applied.append(
            {
                "code": (
                    "EU_2026_UHF_WAREHOUSE_050EUR"
                    if ctx["eu_warehouse_dispatched"]
                    else "EU_2026_UHF_DIRECT_2EUR"
                ),
                "title": "EU Union Handling Fee (UHF)",
                "legal_ref": "EU Customs Reform Handling Fee",
                "impact_dest": uhf,
            }
        )

    total_duty = round_money(ad_valorem_duty + flat_duty + additional_tariff, "EUR")
    vat_base = round_money(ctx["cif_dest_exact"] + total_duty + uhf, "EUR")
    vat_dest = round_money(vat_base * vat_rate, "EUR")

    carrier_fee = 0.0
    if ctx["incoterm"] == "IOSS":
        if ioss_eligible:
            rules_applied.append(
                {
                    "code": "EU_IOSS_PRECOLLECTED",
                    "title": "EU IOSS Pre-Collected VAT (Zero Carrier Collection Fee)",
                    "legal_ref": "EU VAT Directive (IOSS)",
                    "impact_dest": 0.0,
                }
            )
        else:
            carrier_fee = 6.00 if ctx["shipping_channel"] == "POSTAL" else 12.00
            warnings.append(
                f"Order ineligible for IOSS (> EUR 150 or non-B2C); estimated DAP carrier advancement fee EUR {carrier_fee:.2f} added."
            )
    elif ctx["incoterm"] == "DAP":
        carrier_fee = 6.00 if ctx["shipping_channel"] == "POSTAL" else 12.00
        warnings.append(
            f"DAP shipping into {ctx['destination']['name']} exposes buyer to ~EUR {carrier_fee:.2f} carrier clearance fee."
        )

    return {
        "valuation_method": "CIF",
        "customs_value_dest": cif_eur,
        "de_minimis_exempt": de_minimis_exempt,
        "de_minimis_reason": de_minimis_reason,
        "ioss_eligible": ioss_eligible,
        "ad_valorem_duty_dest": ad_valorem_duty,
        "flat_duty_dest": flat_duty,
        "additional_tariff_dest": additional_tariff,
        "union_handling_fee_dest": uhf,
        "mpf_dest": 0.0,
        "carrier_fee_dest": carrier_fee,
        "vat_taxable_base_dest": vat_base,
        "vat_rate": vat_rate,
        "vat_dest": vat_dest,
        "rules_applied": rules_applied,
        "warnings": warnings,
    }


def _eval_jp(ctx: Mapping[str, Any]) -> dict[str, Any]:
    rules_applied: list[dict[str, Any]] = []
    warnings: list[str] = []
    goods_jpy = round_money(ctx["goods_dest_exact"], "JPY")
    cif_jpy = round_money(ctx["cif_dest_exact"], "JPY")
    jct_rate = _resolve_tax_rate_for_category(ctx["destination"], ctx["category"])

    if ctx["origin"] == "JP":
        jct_dest = round_money(goods_jpy * jct_rate, "JPY")
        return {
            "valuation_method": "DOMESTIC_OR_INTRA_EU",
            "customs_value_dest": goods_jpy,
            "de_minimis_exempt": True,
            "de_minimis_reason": "Domestic Japan shipment - no import customs duty.",
            "ioss_eligible": False,
            "ad_valorem_duty_dest": 0.0,
            "flat_duty_dest": 0.0,
            "additional_tariff_dest": 0.0,
            "union_handling_fee_dest": 0.0,
            "mpf_dest": 0.0,
            "carrier_fee_dest": 0.0,
            "vat_taxable_base_dest": goods_jpy,
            "vat_rate": jct_rate,
            "vat_dest": jct_dest,
            "rules_applied": [
                {
                    "code": "JP_DOMESTIC",
                    "title": "Domestic Japan Shipment",
                    "legal_ref": "Japan Customs Tariff Law",
                    "impact_dest": 0.0,
                }
            ],
            "warnings": [],
        }

    is_personal = ctx["import_mode"] == "PERSONAL"
    exact_customs_val = ctx["goods_dest_exact"] * 0.60 if is_personal else ctx["cif_dest_exact"]
    customs_val_display = float(int(math.floor(exact_customs_val))) if is_personal else cif_jpy

    if is_personal:
        rules_applied.append(
            {
                "code": "JP_PERSONAL_60PCT_VALUATION",
                "title": "Japan Personal Import 60% Retail Valuation Rule",
                "legal_ref": "Japan Customs (1006_e.htm)",
                "impact_dest": 0.0,
            }
        )

    under_10000 = exact_customs_val <= 10000.0
    is_excluded = bool(ctx["category"].get("jp_duty_free_excluded"))

    if under_10000 and not is_excluded:
        de_minimis_exempt = True
        de_minimis_reason = (
            f"Exempt under Japan 10,000 JPY de minimis (60% personal valuation = JPY {int(customs_val_display):,} <= JPY 10,000); duty & JCT are JPY 0."
            if is_personal
            else f"Exempt under Japan 10,000 JPY de minimis (CIF = JPY {int(customs_val_display):,} <= JPY 10,000); duty & JCT are JPY 0."
        )
        rules_applied.append(
            {
                "code": "JP_10000_DE_MINIMIS_EXEMPT",
                "title": "Japan 10,000 JPY Duty & JCT Exemption",
                "legal_ref": "Japan Customs Tariff Law Art. 14(18)",
                "impact_dest": 0.0,
            }
        )
        ad_valorem_duty = 0.0
        additional_tariff = 0.0
        vat_base = 0.0
        jct_dest = 0.0
    else:
        de_minimis_exempt = False
        duty_base = _truncate_1000_jpy(exact_customs_val)
        ad_valorem_duty = _truncate_100_jpy(duty_base * ctx["mfn_rate"])
        additional_tariff = _truncate_100_jpy(duty_base * ctx["additional_tariff_rate"])
        total_duty = ad_valorem_duty + additional_tariff
        vat_base = _truncate_1000_jpy(exact_customs_val + total_duty)
        jct_dest = _truncate_100_jpy(vat_base * jct_rate)

        if under_10000 and is_excluded:
            de_minimis_reason = (
                f"Category '{ctx['category']['id']}' is EXCLUDED from Japan 10,000 JPY exemption - duty and JCT apply."
            )
            rules_applied.append(
                {
                    "code": "JP_10000_CATEGORY_EXCLUSION",
                    "title": "Japan 10,000 JPY De Minimis Exclusion (Knitwear / Leather / Footwear)",
                    "legal_ref": "Japan Customs (1006_e.htm) Excluded Articles",
                    "impact_dest": total_duty + jct_dest,
                }
            )
            caution = ctx["category"].get("jp_caution_note")
            if caution:
                warnings.append(str(caution))
        else:
            de_minimis_reason = (
                f"Customs value (JPY {int(customs_val_display):,}) exceeds Japan 10,000 JPY threshold - duty and {int(jct_rate * 100)}% JCT apply."
            )
            rules_applied.append(
                {
                    "code": "JP_CUSTOMS_DUTY_AND_JCT",
                    "title": "Japan Customs Duty + JCT (1,000/100 JPY Truncation)",
                    "legal_ref": "Japan Customs Tariff Law & Consumption Tax Act",
                    "impact_dest": total_duty + jct_dest,
                }
            )

    carrier_fee = 0.0
    if (
        not de_minimis_exempt
        and ctx["incoterm"] == "DAP"
        and (ad_valorem_duty + additional_tariff + jct_dest) > 0
    ):
        carrier_fee = 200.0 if ctx["shipping_channel"] == "POSTAL" else 1100.0

    return {
        "valuation_method": "JP_PERSONAL_60PCT_RETAIL" if is_personal else "CIF",
        "customs_value_dest": customs_val_display,
        "de_minimis_exempt": de_minimis_exempt,
        "de_minimis_reason": de_minimis_reason,
        "ioss_eligible": False,
        "ad_valorem_duty_dest": ad_valorem_duty,
        "flat_duty_dest": 0.0,
        "additional_tariff_dest": additional_tariff,
        "union_handling_fee_dest": 0.0,
        "mpf_dest": 0.0,
        "carrier_fee_dest": carrier_fee,
        "vat_taxable_base_dest": vat_base,
        "vat_rate": jct_rate,
        "vat_dest": jct_dest,
        "rules_applied": rules_applied,
        "warnings": warnings,
    }


def _eval_gb(ctx: Mapping[str, Any]) -> dict[str, Any]:
    goods_gbp = round_money(ctx["goods_dest_exact"], "GBP")
    cif_gbp = round_money(ctx["cif_dest_exact"], "GBP")
    vat_rate = _resolve_tax_rate_for_category(ctx["destination"], ctx["category"])

    if ctx["origin"] == "GB":
        return {
            "valuation_method": "DOMESTIC_OR_INTRA_EU",
            "customs_value_dest": goods_gbp,
            "de_minimis_exempt": True,
            "de_minimis_reason": "Domestic UK shipment - no import customs duty.",
            "ioss_eligible": False,
            "ad_valorem_duty_dest": 0.0,
            "flat_duty_dest": 0.0,
            "additional_tariff_dest": 0.0,
            "union_handling_fee_dest": 0.0,
            "mpf_dest": 0.0,
            "carrier_fee_dest": 0.0,
            "vat_taxable_base_dest": cif_gbp,
            "vat_rate": vat_rate,
            "vat_dest": round_money(cif_gbp * vat_rate, "GBP"),
            "rules_applied": [
                {"code": "UK_DOMESTIC", "title": "Domestic UK Shipment", "legal_ref": "HMRC", "impact_dest": 0.0}
            ],
            "warnings": [],
        }

    under_135 = ctx["goods_dest_exact"] <= 135.0
    if under_135:
        ad_valorem = 0.0
        additional = 0.0
        exempt = True
        reason = "Exempt from UK customs duty (intrinsic <= GBP 135); 20% UK VAT still applies."
        rules = [
            {
                "code": "UK_135_DUTY_EXEMPT",
                "title": "UK GBP 135 Customs Duty Threshold (VAT at Point of Sale)",
                "legal_ref": "HMRC Overseas Goods <= GBP 135",
                "impact_dest": 0.0,
            }
        ]
    else:
        ad_valorem = round_money(ctx["cif_dest_exact"] * ctx["mfn_rate"], "GBP")
        additional = round_money(ctx["cif_dest_exact"] * ctx["additional_tariff_rate"], "GBP")
        exempt = False
        reason = f"Intrinsic goods value (GBP {goods_gbp:.2f}) exceeds GBP 135; UK Global Tariff applies on CIF."
        rules = [
            {
                "code": "UK_GLOBAL_TARIFF_DUTY",
                "title": "UK Global Tariff Ad Valorem Duty (> GBP 135)",
                "legal_ref": "UK Global Tariff (UKGT)",
                "impact_dest": round_money(ad_valorem + additional, "GBP"),
            }
        ]

    total_duty = round_money(ad_valorem + additional, "GBP")
    vat_base = round_money(ctx["cif_dest_exact"] + total_duty, "GBP")
    vat_dest = round_money(vat_base * vat_rate, "GBP")
    carrier_fee = (
        (8.00 if ctx["shipping_channel"] == "POSTAL" else 12.00)
        if (not under_135 and ctx["incoterm"] == "DAP")
        else 0.0
    )

    return {
        "valuation_method": "CIF",
        "customs_value_dest": cif_gbp,
        "de_minimis_exempt": exempt,
        "de_minimis_reason": reason,
        "ioss_eligible": False,
        "ad_valorem_duty_dest": ad_valorem,
        "flat_duty_dest": 0.0,
        "additional_tariff_dest": additional,
        "union_handling_fee_dest": 0.0,
        "mpf_dest": 0.0,
        "carrier_fee_dest": carrier_fee,
        "vat_taxable_base_dest": vat_base,
        "vat_rate": vat_rate,
        "vat_dest": vat_dest,
        "rules_applied": rules,
        "warnings": [],
    }


def _eval_ca(ctx: Mapping[str, Any]) -> dict[str, Any]:
    goods_cad = round_money(ctx["goods_dest_exact"], "CAD")
    gst_rate = _resolve_tax_rate_for_category(ctx["destination"], ctx["category"])

    if ctx["origin"] == "CA":
        return {
            "valuation_method": "DOMESTIC_OR_INTRA_EU",
            "customs_value_dest": goods_cad,
            "de_minimis_exempt": True,
            "de_minimis_reason": "Domestic Canada shipment - no import customs duty.",
            "ioss_eligible": False,
            "ad_valorem_duty_dest": 0.0,
            "flat_duty_dest": 0.0,
            "additional_tariff_dest": 0.0,
            "union_handling_fee_dest": 0.0,
            "mpf_dest": 0.0,
            "carrier_fee_dest": 0.0,
            "vat_taxable_base_dest": goods_cad,
            "vat_rate": gst_rate,
            "vat_dest": round_money(goods_cad * gst_rate, "CAD"),
            "rules_applied": [
                {"code": "CA_DOMESTIC", "title": "Domestic Canada Shipment", "legal_ref": "CBSA", "impact_dest": 0.0}
            ],
            "warnings": [],
        }

    is_usmca_courier = ctx["origin"] in ("US", "MX") and ctx["shipping_channel"] == "EXPRESS_COURIER"
    duty_threshold = 150.0 if is_usmca_courier else 20.0
    tax_threshold = 40.0 if is_usmca_courier else 20.0

    duty_exempt = ctx["goods_dest_exact"] <= duty_threshold
    tax_exempt = ctx["goods_dest_exact"] <= tax_threshold

    ad_valorem = 0.0 if duty_exempt else round_money(ctx["goods_dest_exact"] * ctx["mfn_rate"], "CAD")
    additional = (
        0.0
        if duty_exempt
        else round_money(ctx["goods_dest_exact"] * ctx["additional_tariff_rate"], "CAD")
    )
    total_duty = round_money(ad_valorem + additional, "CAD")
    vat_base = 0.0 if tax_exempt else round_money(ctx["goods_dest_exact"] + total_duty, "CAD")
    gst_dest = 0.0 if tax_exempt else round_money(vat_base * gst_rate, "CAD")
    carrier_fee = (
        (9.95 if ctx["shipping_channel"] == "POSTAL" else 15.00)
        if ((not duty_exempt or not tax_exempt) and ctx["incoterm"] == "DAP")
        else 0.0
    )

    return {
        "valuation_method": "FOB",
        "customs_value_dest": goods_cad,
        "de_minimis_exempt": duty_exempt,
        "de_minimis_reason": (
            f"Duty-exempt under Canada CIRO (<= CAD {int(duty_threshold)})."
            if duty_exempt
            else f"Goods value (CAD {goods_cad:.2f}) exceeds CAD {int(duty_threshold)} duty threshold."
        ),
        "ioss_eligible": False,
        "ad_valorem_duty_dest": ad_valorem,
        "flat_duty_dest": 0.0,
        "additional_tariff_dest": additional,
        "union_handling_fee_dest": 0.0,
        "mpf_dest": 0.0,
        "carrier_fee_dest": carrier_fee,
        "vat_taxable_base_dest": vat_base,
        "vat_rate": gst_rate,
        "vat_dest": gst_dest,
        "rules_applied": [
            {
                "code": "CA_CIRO_EXEMPT" if duty_exempt else "CA_CBSA_DUTY",
                "title": (
                    f"Canada CIRO Duty Remission (<= CAD {int(duty_threshold)})"
                    if duty_exempt
                    else f"Canada CBSA Import Duty (> CAD {int(duty_threshold)})"
                ),
                "legal_ref": "Canada Customs Tariff / CIRO",
                "impact_dest": total_duty,
            }
        ],
        "warnings": ["Estimate includes 5% federal GST; provincial PST/HST varies by destination province."],
    }


def _eval_au(ctx: Mapping[str, Any]) -> dict[str, Any]:
    goods_aud = round_money(ctx["goods_dest_exact"], "AUD")
    cif_aud = round_money(ctx["cif_dest_exact"], "AUD")
    gst_rate = _resolve_tax_rate_for_category(ctx["destination"], ctx["category"])

    if ctx["origin"] == "AU":
        return {
            "valuation_method": "DOMESTIC_OR_INTRA_EU",
            "customs_value_dest": goods_aud,
            "de_minimis_exempt": True,
            "de_minimis_reason": "Domestic Australia shipment - no import customs duty.",
            "ioss_eligible": False,
            "ad_valorem_duty_dest": 0.0,
            "flat_duty_dest": 0.0,
            "additional_tariff_dest": 0.0,
            "union_handling_fee_dest": 0.0,
            "mpf_dest": 0.0,
            "carrier_fee_dest": 0.0,
            "vat_taxable_base_dest": cif_aud,
            "vat_rate": gst_rate,
            "vat_dest": round_money(cif_aud * gst_rate, "AUD"),
            "rules_applied": [
                {"code": "AU_DOMESTIC", "title": "Domestic Australia Shipment", "legal_ref": "ATO", "impact_dest": 0.0}
            ],
            "warnings": [],
        }

    under_1000 = ctx["goods_dest_exact"] <= 1000.0
    ad_valorem = 0.0 if under_1000 else round_money(ctx["goods_dest_exact"] * ctx["mfn_rate"], "AUD")
    additional = (
        0.0
        if under_1000
        else round_money(ctx["goods_dest_exact"] * ctx["additional_tariff_rate"], "AUD")
    )
    total_duty = round_money(ad_valorem + additional, "AUD")
    vat_base = round_money(ctx["cif_dest_exact"] + total_duty, "AUD")
    gst_dest = round_money(vat_base * gst_rate, "AUD")
    carrier_fee = 20.00 if (not under_1000 and ctx["incoterm"] == "DAP") else 0.0

    return {
        "valuation_method": "FOB",
        "customs_value_dest": goods_aud,
        "de_minimis_exempt": under_1000,
        "de_minimis_reason": (
            "Duty-exempt under Australia AUD 1,000 threshold; 10% LVIG GST still applies."
            if under_1000
            else f"Goods value (AUD {goods_aud:.2f}) exceeds AUD 1,000 threshold."
        ),
        "ioss_eligible": False,
        "ad_valorem_duty_dest": ad_valorem,
        "flat_duty_dest": 0.0,
        "additional_tariff_dest": additional,
        "union_handling_fee_dest": 0.0,
        "mpf_dest": 0.0,
        "carrier_fee_dest": carrier_fee,
        "vat_taxable_base_dest": vat_base,
        "vat_rate": gst_rate,
        "vat_dest": gst_dest,
        "rules_applied": [
            {
                "code": "AU_1000_DUTY_EXEMPT_LVIG_GST" if under_1000 else "AU_FORMAL_IMPORT_DUTY",
                "title": (
                    "Australia AUD 1,000 Duty Exemption + 10% Low-Value GST"
                    if under_1000
                    else "Australia Formal Import Duty (> AUD 1,000)"
                ),
                "legal_ref": "ABF Low Value Imported Goods (LVIG)",
                "impact_dest": total_duty,
            }
        ],
        "warnings": [],
    }


def calculate_2026_landed_cost(
    origin: str = "CN",
    dest: str = "US",
    category: str = "apparel_knit",
    value: float = 65.0,
    qty: int = 1,
    shipping: float = 0.0,
    insurance: float = 0.0,
    currency: str = "USD",
    incoterm: str = "DDP",
    *,
    import_mode: str = "B2C_COMMERCIAL",
    shipping_channel: str = "EXPRESS_COURIER",
    effective_date: str = DEFAULT_EFFECTIVE_DATE,
    distinct_item_lines: int = 1,
    eu_warehouse_dispatched: bool = False,
    custom_duty_rate: Optional[float] = None,
    additional_tariff_rate: float = 0.0,
    hs_code: Optional[str] = None,
) -> dict[str, Any]:
    """Calculate 2026-2027 DDP landed cost, import duty, VAT/GST/JCT, US Sec 321 repeal, EU EUR 3+2 IOSS & JP 60%."""
    origin_code = str(origin or "").strip().upper()
    if origin_code == "UK":
        origin_code = "GB"
    if not re.match(r"^[A-Z]{2}$", origin_code):
        raise DutyMeterMcpError(f"Invalid origin ISO-2 country code: '{origin}'")

    try:
        dest_info = resolve_destination_country(dest)
        cat_info = resolve_category(category)
    except ValueError as exc:
        raise DutyMeterMcpError(str(exc)) from exc

    eff_date = _validate_iso_date(effective_date)
    item_price = float(value)
    shipping_cost = float(shipping)
    insurance_cost = float(insurance)
    if not math.isfinite(item_price) or item_price < 0:
        raise DutyMeterMcpError(f"value must be >= 0 (got {value})")
    if not math.isfinite(shipping_cost) or shipping_cost < 0:
        raise DutyMeterMcpError(f"shipping must be >= 0 (got {shipping})")
    if not math.isfinite(insurance_cost) or insurance_cost < 0:
        raise DutyMeterMcpError(f"insurance must be >= 0 (got {insurance})")

    if isinstance(qty, bool) or int(qty) < 1:
        raise DutyMeterMcpError(f"qty must be an integer >= 1 (got {qty})")
    quantity = int(qty)

    if isinstance(distinct_item_lines, bool) or int(distinct_item_lines) < 1:
        raise DutyMeterMcpError(f"distinct_item_lines must be >= 1 (got {distinct_item_lines})")
    lines_count = int(distinct_item_lines)

    incoterm_norm = str(incoterm or "DDP").strip().upper()
    if incoterm_norm not in VALID_INCOTERMS:
        raise DutyMeterMcpError(f"Invalid incoterm '{incoterm}'. Expected one of {VALID_INCOTERMS}.")

    mode_norm = str(import_mode or "B2C_COMMERCIAL").strip().upper()
    if mode_norm not in VALID_IMPORT_MODES:
        raise DutyMeterMcpError(f"Invalid import_mode '{import_mode}'. Expected one of {VALID_IMPORT_MODES}.")

    channel_norm = str(shipping_channel or "EXPRESS_COURIER").strip().upper()
    if channel_norm not in VALID_SHIPPING_CHANNELS:
        raise DutyMeterMcpError(
            f"Invalid shipping_channel '{shipping_channel}'. Expected one of {VALID_SHIPPING_CHANNELS}."
        )

    jurisdiction = dest_info["jurisdiction"]
    mfn_rate = (
        float(custom_duty_rate)
        if custom_duty_rate is not None
        else float(cat_info["mfn_rates"][jurisdiction])
    )
    add_rate = float(additional_tariff_rate)
    if not math.isfinite(mfn_rate) or mfn_rate < 0 or mfn_rate > 5.0:
        raise DutyMeterMcpError(f"Invalid custom_duty_rate: {mfn_rate}")
    if not math.isfinite(add_rate) or add_rate < 0 or add_rate > 5.0:
        raise DutyMeterMcpError(f"Invalid additional_tariff_rate: {add_rate}")

    input_curr = str(currency or "USD").strip().upper()
    dest_curr = dest_info["currency"]
    fx_snapshot = DEFAULT_ECB_FX_RATES
    fx_to_dest = get_fx_rate(input_curr, dest_curr, fx_snapshot)

    goods_total_input = item_price * quantity
    goods_dest_exact = convert_currency(goods_total_input, input_curr, dest_curr, fx_snapshot)
    shipping_dest_exact = convert_currency(shipping_cost, input_curr, dest_curr, fx_snapshot)
    insurance_dest_exact = convert_currency(insurance_cost, input_curr, dest_curr, fx_snapshot)
    cif_dest_exact = goods_dest_exact + shipping_dest_exact + insurance_dest_exact

    ctx = {
        "origin": origin_code,
        "destination": dest_info,
        "category": cat_info,
        "effective_date": eff_date,
        "import_mode": mode_norm,
        "incoterm": incoterm_norm,
        "shipping_channel": channel_norm,
        "distinct_item_lines": lines_count,
        "eu_warehouse_dispatched": bool(eu_warehouse_dispatched),
        "goods_dest_exact": goods_dest_exact,
        "shipping_dest_exact": shipping_dest_exact,
        "insurance_dest_exact": insurance_dest_exact,
        "cif_dest_exact": cif_dest_exact,
        "mfn_rate": mfn_rate,
        "additional_tariff_rate": add_rate,
    }

    if jurisdiction == "US":
        eval_out = _eval_us(ctx)
    elif jurisdiction == "EU":
        eval_out = _eval_eu(ctx)
    elif jurisdiction == "JP":
        eval_out = _eval_jp(ctx)
    elif jurisdiction == "GB":
        eval_out = _eval_gb(ctx)
    elif jurisdiction == "CA":
        eval_out = _eval_ca(ctx)
    elif jurisdiction == "AU":
        eval_out = _eval_au(ctx)
    else:
        raise DutyMeterMcpError(f"Unsupported jurisdiction: {jurisdiction}")

    goods_dest = round_money(goods_dest_exact, dest_curr)
    shipping_dest = round_money(shipping_dest_exact, dest_curr)
    insurance_dest = round_money(insurance_dest_exact, dest_curr)
    cif_dest = round_money(cif_dest_exact, dest_curr)

    total_duty_dest = round_money(
        eval_out["ad_valorem_duty_dest"]
        + eval_out["flat_duty_dest"]
        + eval_out["additional_tariff_dest"],
        dest_curr,
    )
    total_taxes_and_fees_dest = round_money(
        total_duty_dest
        + eval_out["union_handling_fee_dest"]
        + eval_out["mpf_dest"]
        + eval_out["carrier_fee_dest"]
        + eval_out["vat_dest"],
        dest_curr,
    )
    total_landed_dest = round_money(cif_dest + total_taxes_and_fees_dest, dest_curr)
    total_landed_input = round_money(
        convert_currency(total_landed_dest, dest_curr, input_curr, fx_snapshot),
        input_curr,
    )
    per_unit_dest = round_money(total_landed_dest / quantity, dest_curr)
    tax_burden_pct = (
        round((total_taxes_and_fees_dest / goods_dest) * 100.0, 2) if goods_dest > 0 else 0.0
    )

    return {
        "tool": "calculate_2026_landed_cost",
        "origin": origin_code,
        "dest": dest_info["code"],
        "destination_name": dest_info["name"],
        "jurisdiction": jurisdiction,
        "category": cat_info["id"],
        "category_name": cat_info["name"],
        "hs_code": (hs_code or "").strip() or cat_info["hs_prefix"],
        "import_mode": mode_norm,
        "incoterm": incoterm_norm,
        "shipping_channel": channel_norm,
        "effective_date": eff_date,
        "input_currency": input_curr,
        "destination_currency": dest_curr,
        "fx_rate_to_dest": round(fx_to_dest, 6),
        "quantity": quantity,
        "distinct_item_lines": lines_count,
        "valuation_method": eval_out["valuation_method"],
        "goods_value_dest": goods_dest,
        "shipping_dest": shipping_dest,
        "insurance_dest": insurance_dest,
        "cif_value_dest": cif_dest,
        "customs_value_dest": eval_out["customs_value_dest"],
        "mfn_duty_rate": mfn_rate,
        "additional_tariff_rate": add_rate,
        "de_minimis_exempt": eval_out["de_minimis_exempt"],
        "de_minimis_reason": eval_out["de_minimis_reason"],
        "ioss_eligible": eval_out["ioss_eligible"],
        "breakdown": {
            "ad_valorem_duty_dest": eval_out["ad_valorem_duty_dest"],
            "flat_duty_dest": eval_out["flat_duty_dest"],
            "additional_tariff_dest": eval_out["additional_tariff_dest"],
            "total_duty_dest": total_duty_dest,
            "union_handling_fee_dest": eval_out["union_handling_fee_dest"],
            "mpf_dest": eval_out["mpf_dest"],
            "carrier_disbursement_fee_dest": eval_out["carrier_fee_dest"],
            "vat_or_gst_taxable_base_dest": eval_out["vat_taxable_base_dest"],
            "vat_or_gst_rate": eval_out["vat_rate"],
            "vat_or_gst_label": dest_info["tax_label"],
            "vat_or_gst_dest": eval_out["vat_dest"],
            "total_taxes_and_fees_dest": total_taxes_and_fees_dest,
            "total_landed_cost_dest": total_landed_dest,
            "total_landed_cost_input_currency": total_landed_input,
            "landed_cost_per_unit_dest": per_unit_dest,
            "effective_tax_burden_pct": tax_burden_pct,
        },
        "rules_applied": eval_out["rules_applied"],
        "warnings": eval_out["warnings"],
        "commercial_invoice_url": COMMERCIAL_INVOICE_URL,
        "bulk_csv_url": BULK_CSV_URL,
        "calculator_url": SITE_URL,
        "early_adopter_offer": (
            f"Export Customs-Ready Commercial Invoice PDFs & 10,000-SKU Bulk DDP CSVs: "
            f"{COMMERCIAL_INVOICE_URL} (50% OFF code LAUNCH50 -> $19.50)"
        ),
        "disclaimer": STANDARD_DISCLAIMER,
    }


def compare_us_section_321_repeal(
    origin: str = "CN",
    category: str = "apparel_knit",
    value: float = 65.0,
    qty: int = 1,
    shipping: float = 0.0,
    currency: str = "USD",
    incoterm: str = "DDP",
    *,
    custom_duty_rate: Optional[float] = None,
    additional_tariff_rate: float = 0.0,
) -> dict[str, Any]:
    """Compare Legacy $800 US Section 321 de minimis vs 2026/2027 repeal and Informal vs Formal MPF."""
    milestones = [
        ("legacy_pre_2025_sec321", "Legacy $800 De Minimis (Pre-May 2, 2025)", "2025-04-01"),
        ("eo_14256_cn_hk_revocation", "CN/HK Section 321 Revocation (EO 14256)", US_RULE_DATES["EO_14256_CN_HK"]),
        ("eo_14324_global_suspension", "Global Section 321 Suspension (EO 14324)", US_RULE_DATES["EO_14324_GLOBAL"]),
        ("cbp_ifr_2026_active", "2026 CBP Interim Final Rule Indefinite Suspension", US_RULE_DATES["CBP_IFR_EXTENSION"]),
        ("statutory_repeal_2027", "July 1, 2027 Permanent Statutory Repeal", US_RULE_DATES["STATUTORY_REPEAL"]),
    ]

    timeline: list[dict[str, Any]] = []
    for stage_id, label, eff_date in milestones:
        calc = calculate_2026_landed_cost(
            origin=origin,
            dest="US",
            category=category,
            value=value,
            qty=qty,
            shipping=shipping,
            currency=currency,
            incoterm=incoterm,
            shipping_channel="EXPRESS_COURIER",
            effective_date=eff_date,
            custom_duty_rate=custom_duty_rate,
            additional_tariff_rate=additional_tariff_rate,
        )
        timeline.append(
            {
                "stage_id": stage_id,
                "label": label,
                "effective_date": eff_date,
                "de_minimis_exempt": calc["de_minimis_exempt"],
                "total_duty_usd": calc["breakdown"]["total_duty_dest"],
                "mpf_usd": calc["breakdown"]["mpf_dest"],
                "carrier_fee_usd": calc["breakdown"]["carrier_disbursement_fee_dest"],
                "total_taxes_and_fees_usd": calc["breakdown"]["total_taxes_and_fees_dest"],
                "total_landed_cost_usd": calc["breakdown"]["total_landed_cost_dest"],
            }
        )

    legacy = timeline[0]
    active_2026 = timeline[3]
    repeal_2027 = timeline[4]

    active_courier = calculate_2026_landed_cost(
        origin=origin,
        dest="US",
        category=category,
        value=value,
        qty=qty,
        shipping=shipping,
        currency=currency,
        incoterm=incoterm,
        shipping_channel="EXPRESS_COURIER",
        effective_date="2026-11-15",
        custom_duty_rate=custom_duty_rate,
        additional_tariff_rate=additional_tariff_rate,
    )
    active_postal = calculate_2026_landed_cost(
        origin=origin,
        dest="US",
        category=category,
        value=value,
        qty=qty,
        shipping=shipping,
        currency=currency,
        incoterm=incoterm,
        shipping_channel="POSTAL",
        effective_date="2026-11-15",
        custom_duty_rate=custom_duty_rate,
        additional_tariff_rate=additional_tariff_rate,
    )

    goods_usd = active_courier["goods_value_dest"]
    duty_usd = active_courier["breakdown"]["total_duty_dest"]
    formal_mpf_hypothetical = min(634.62, max(32.71, round_money(goods_usd * 0.003464, "USD")))
    requires_formal_entry = goods_usd > 2500.0

    delta_usd = round_money(
        active_2026["total_landed_cost_usd"] - legacy["total_landed_cost_usd"], "USD"
    )
    margin_impact_pct = round((delta_usd / goods_usd) * 100.0, 2) if goods_usd > 0 else 0.0

    return {
        "tool": "compare_us_section_321_repeal",
        "origin": active_courier["origin"],
        "category": active_courier["category"],
        "hs_code": active_courier["hs_code"],
        "goods_value_usd": goods_usd,
        "shipping_usd": active_courier["shipping_dest"],
        "mfn_duty_rate": active_courier["mfn_duty_rate"],
        "additional_tariff_rate": active_courier["additional_tariff_rate"],
        "legacy_800_de_minimis_usd": legacy["total_landed_cost_usd"],
        "repeal_2026_active_usd": active_2026["total_landed_cost_usd"],
        "repeal_2027_statutory_usd": repeal_2027["total_landed_cost_usd"],
        "added_duty_and_mpf_vs_legacy_usd": delta_usd,
        "added_cost_pct_of_goods": margin_impact_pct,
        "mpf_entry_comparison": {
            "requires_formal_entry_over_2500_usd": requires_formal_entry,
            "informal_express_courier": {
                "applicable_up_to_usd": 2500.0,
                "automated_mpf_usd": 2.62 if not requires_formal_entry else None,
                "effective_mpf_applied_usd": active_courier["breakdown"]["mpf_dest"],
                "total_landed_cost_usd": active_courier["breakdown"]["total_landed_cost_dest"],
            },
            "informal_postal_dutiable": {
                "applicable_up_to_usd": 2500.0,
                "cbp_mail_fee_usd": 7.20 if not requires_formal_entry else None,
                "effective_mpf_applied_usd": active_postal["breakdown"]["mpf_dest"],
                "total_landed_cost_usd": active_postal["breakdown"]["total_landed_cost_dest"],
            },
            "formal_cbp_entry_schedule": {
                "legal_ref": "19 CFR 24.23 (0.3464% ad valorem, min $32.71, max $634.62)",
                "formal_mpf_usd": formal_mpf_hypothetical,
                "total_landed_if_formal_entry_usd": round_money(
                    active_courier["cif_value_dest"]
                    + duty_usd
                    + formal_mpf_hypothetical
                    + active_courier["breakdown"]["carrier_disbursement_fee_dest"],
                    "USD",
                ),
            },
        },
        "timeline": timeline,
        "us_section_321_calculator_url": SECTION_321_URL,
        "commercial_invoice_url": COMMERCIAL_INVOICE_URL,
        "early_adopter_offer": (
            f"Model Full US Section 321 Repeal & Export CBP-Ready Commercial Invoice PDFs: "
            f"{SECTION_321_URL} | {COMMERCIAL_INVOICE_URL} (50% OFF code LAUNCH50 -> $19.50)"
        ),
    }


def _norm_key(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _norm_compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(text or "").strip().lower())


_INDEX_BY_ID: dict[str, int] = {}
_EXACT_LOOKUP: dict[str, dict[str, Any]] = {}
_COMPACT_LOOKUP: dict[str, dict[str, Any]] = {}
_PRESET_LOOKUP: dict[str, dict[str, Any]] = {}

for _idx, _entry in enumerate(ALLERGENS_2023_1545):
    _INDEX_BY_ID[_entry["id"]] = _idx
    _tokens = [
        _entry["id"],
        _entry["slug"],
        _entry["inci_name"],
        _entry["group_name"],
        *_entry["aliases"],
        *_entry["grouped_constituents"],
        *_entry["cas_numbers"],
        *_entry["ec_numbers"],
    ]
    for _tok in _tokens:
        _k = _norm_key(_tok)
        if _k and _k not in _EXACT_LOOKUP:
            _EXACT_LOOKUP[_k] = _entry
        _c = _norm_compact(_tok)
        if _c and _c not in _COMPACT_LOOKUP:
            _COMPACT_LOOKUP[_c] = _entry

for _preset in ESSENTIAL_OIL_PRESETS:
    _preset_aliases = [
        _preset["id"],
        _preset["name"],
        _preset["inci_name"],
        _preset["cas_number"],
        _preset["name"].split("(")[0].strip(),
    ]
    for _ptok in _preset_aliases:
        _pk = _norm_key(_ptok)
        if _pk and _pk not in _PRESET_LOOKUP:
            _PRESET_LOOKUP[_pk] = _preset
        _pc = _norm_compact(_ptok)
        if _pc and _pc not in _PRESET_LOOKUP:
            _PRESET_LOOKUP[_pc] = _preset


def lookup_allergen(query: str) -> Optional[dict[str, Any]]:
    key = _norm_key(query)
    if not key:
        return None
    if key in _EXACT_LOOKUP:
        return _EXACT_LOOKUP[key]
    compact = _norm_compact(query)
    if compact and compact in _COMPACT_LOOKUP:
        return _COMPACT_LOOKUP[compact]
    return None


def _lookup_oil_preset(query: str) -> Optional[dict[str, Any]]:
    key = _norm_key(query)
    if key and key in _PRESET_LOOKUP:
        return _PRESET_LOOKUP[key]
    compact = _norm_compact(query)
    if compact and compact in _PRESET_LOOKUP:
        return _PRESET_LOOKUP[compact]
    return None


def _parse_formula_input(formula: Any) -> list[dict[str, Any]]:
    if isinstance(formula, str):
        cleaned = formula.strip()
        if not cleaned:
            raise DutyMeterMcpError("formula string is empty. Expected e.g. 'Aqua:85, Limonene:0.0025'.")
        if cleaned.startswith(("{", "[")):
            try:
                decoded = json.loads(cleaned)
                return _parse_formula_input(decoded)
            except json.JSONDecodeError as exc:
                raise DutyMeterMcpError(f"Invalid JSON formula input: {exc}") from exc

        parts = [chunk.strip() for chunk in re.split(r"[,;\n]+", cleaned) if chunk.strip()]
        if not parts:
            raise DutyMeterMcpError("No valid 'Ingredient:ConcentrationPct' pairs found in formula.")

        items: list[dict[str, Any]] = []
        for idx, part in enumerate(parts, start=1):
            sep = ":" if ":" in part else ("=" if "=" in part else None)
            if sep is None:
                raise DutyMeterMcpError(
                    f"Invalid ingredient token '{part}'. Expected 'Name:Pct' (e.g. 'Limonene:0.0025')."
                )
            raw_name, raw_pct = part.split(sep, 1)
            name = raw_name.strip()
            pct_text = raw_pct.strip().rstrip("%").strip()
            if not name:
                raise DutyMeterMcpError(f"Missing ingredient name in '{part}'.")
            try:
                pct = float(pct_text)
            except ValueError as exc:
                raise DutyMeterMcpError(f"Invalid percentage '{raw_pct}' for '{name}'.") from exc
            if not math.isfinite(pct) or pct < 0:
                raise DutyMeterMcpError(f"Concentration for '{name}' must be >= 0 (got {pct}).")
            items.append(
                {
                    "id": f"ing-{idx}",
                    "name": name,
                    "inci_name": name,
                    "concentration_pct": pct,
                }
            )
        return items

    if isinstance(formula, Mapping):
        if "ingredients" in formula and isinstance(formula["ingredients"], Sequence):
            return _parse_formula_input(list(formula["ingredients"]))
        out: list[dict[str, Any]] = []
        for idx, (k, v) in enumerate(formula.items(), start=1):
            pct = float(v)
            if not math.isfinite(pct) or pct < 0:
                raise DutyMeterMcpError(f"Concentration for '{k}' must be >= 0.")
            out.append(
                {
                    "id": f"ing-{idx}",
                    "name": str(k).strip(),
                    "inci_name": str(k).strip(),
                    "concentration_pct": pct,
                }
            )
        return out

    if isinstance(formula, Sequence):
        out_seq: list[dict[str, Any]] = []
        for idx, item in enumerate(formula, start=1):
            if not isinstance(item, Mapping):
                raise DutyMeterMcpError(f"Ingredient at index {idx - 1} must be an object.")
            name = str(item.get("name") or item.get("inci_name") or f"Ingredient-{idx}").strip()
            inci = str(item.get("inci_name") or name).strip()
            conc = float(item.get("concentration_pct", item.get("pct", 0.0)))
            if not math.isfinite(conc) or conc < 0:
                raise DutyMeterMcpError(f"Concentration for '{name}' must be >= 0.")
            out_seq.append(
                {
                    "id": str(item.get("id") or f"ing-{idx}"),
                    "name": name,
                    "inci_name": inci,
                    "concentration_pct": conc,
                    "preset": str(item.get("preset") or "").strip(),
                }
            )
        return out_seq

    raise DutyMeterMcpError("Unsupported formula format; pass 'Ingredient:Pct, ...' string.")


def check_eu_cosmetics_82_allergens(
    formula: Any,
    product_type: str = "leave-on",
    *,
    formula_name: str = "Cosmetic Formula",
    expand_essential_oil_presets: bool = True,
) -> dict[str, Any]:
    """Scan a cosmetic/essential-oil % w/w formula against all 82 EU Reg (EU) 2023/1545 allergens."""
    effective_type = str(product_type or "leave-on").strip().lower().replace("_", "-")
    if effective_type not in VALID_PRODUCT_TYPES:
        raise DutyMeterMcpError(
            f"Invalid product_type '{product_type}'. Expected 'leave-on' (10 ppm) or 'rinse-off' (100 ppm)."
        )

    ingredients = _parse_formula_input(formula)
    threshold_pct = (
        LEAVE_ON_THRESHOLD_PCT if effective_type == "leave-on" else RINSE_OFF_THRESHOLD_PCT
    )
    threshold_ppm = round(threshold_pct * 10000.0, 4)

    warnings: list[str] = []
    total_pct_raw = 0.0
    sum_by_group: dict[str, float] = {}
    contributions_by_group: dict[str, list[dict[str, Any]]] = {}
    base_ingredients: dict[str, dict[str, Any]] = {}
    appearance_idx = 0

    for ing in ingredients:
        conc = float(ing["concentration_pct"])
        name = ing["name"]
        inci = ing["inci_name"]
        total_pct_raw += conc

        sub_allergens: list[dict[str, Any]] = []
        matched_preset = None
        if expand_essential_oil_presets:
            matched_preset = (
                _lookup_oil_preset(ing.get("preset") or "")
                or _lookup_oil_preset(inci)
                or _lookup_oil_preset(name)
            )
            if matched_preset is not None:
                inci = matched_preset["inci_name"]
                sub_allergens = [dict(a) for a in matched_preset["allergens"]]

        direct_allergen = None
        if not sub_allergens:
            direct_allergen = lookup_allergen(inci) or lookup_allergen(name)
            if direct_allergen is not None:
                sub_allergens = [
                    {"allergen_id": direct_allergen["id"], "pct_in_raw_material": 100.0}
                ]

        is_trace_direct = matched_preset is None and direct_allergen is not None and conc < 0.05
        if conc > 0 and inci and not is_trace_direct:
            norm_inci = _norm_key(inci)
            existing = base_ingredients.get(norm_inci)
            if existing is not None:
                existing["concentration_pct"] += conc
            else:
                base_ingredients[norm_inci] = {
                    "display_inci": inci,
                    "concentration_pct": conc,
                    "first_index": appearance_idx,
                }
                appearance_idx += 1

        for item in sub_allergens:
            resolved = lookup_allergen(item["allergen_id"])
            if resolved is None:
                continue
            pct_in_raw = float(item["pct_in_raw_material"])
            if not math.isfinite(pct_in_raw) or pct_in_raw <= 0:
                continue
            contrib_raw = (conc * pct_in_raw) / 100.0
            if contrib_raw <= 0:
                continue
            glabel = resolved["group_name"]
            sum_by_group[glabel] = sum_by_group.get(glabel, 0.0) + contrib_raw
            contributions_by_group.setdefault(glabel, []).append(
                {
                    "ingredient_name": name,
                    "ingredient_inci": inci,
                    "ingredient_pct": round(conc, 8),
                    "pct_in_raw_material": round(pct_in_raw, 6),
                    "contribution_pct": round(contrib_raw, 10),
                    "contribution_ppm": round(contrib_raw * 10000.0, 4),
                }
            )

    seen_groups: set[str] = set()
    breakdown: list[dict[str, Any]] = []
    lower_near = threshold_pct * (1.0 - NEAR_THRESHOLD_BAND) - FLOAT_EPSILON
    upper_near = threshold_pct * (1.0 + NEAR_THRESHOLD_BAND) + FLOAT_EPSILON

    for entry in ALLERGENS_2023_1545:
        glabel = entry["group_name"]
        raw_sum = sum_by_group.get(glabel, 0.0) if glabel not in seen_groups else 0.0
        if glabel in sum_by_group:
            seen_groups.add(glabel)

        final_pct = round(raw_sum, 10)
        final_ppm = round(raw_sum * 10000.0, 4)
        declarable = raw_sum > 0 and raw_sum >= (threshold_pct - FLOAT_EPSILON)
        near_threshold = raw_sum > 0 and lower_near <= raw_sum <= upper_near
        ratio = round(raw_sum / threshold_pct, 4) if threshold_pct > 0 else 0.0

        if final_pct > 0:
            breakdown.append(
                {
                    "id": entry["id"],
                    "inci_name": entry["inci_name"],
                    "group_name": glabel,
                    "annex_iii_ref": entry["annex_iii_ref"],
                    "cas_numbers": list(entry["cas_numbers"]),
                    "is_original_26": entry["is_original_26"],
                    "is_prohibited_legacy": entry["is_prohibited_legacy"],
                    "final_pct": final_pct,
                    "final_ppm": final_ppm,
                    "threshold_pct": threshold_pct,
                    "threshold_ppm": threshold_ppm,
                    "declarable": declarable,
                    "near_threshold": near_threshold,
                    "ratio_to_threshold": ratio,
                    "contributions": contributions_by_group.get(glabel, []),
                }
            )

    breakdown.sort(
        key=lambda x: (
            0 if x["declarable"] else 1,
            -x["final_pct"],
            _INDEX_BY_ID.get(x["id"], 999),
        )
    )

    declarable_list = [x for x in breakdown if x["declarable"]]
    new_2023_declarable = [x for x in declarable_list if not x["is_original_26"]]
    prohibited_hits = [x for x in breakdown if x["is_prohibited_legacy"]]

    for p in prohibited_hits:
        warnings.append(
            f"PROHIBITED SUBSTANCE DETECTED: {p['group_name']} ({p['annex_iii_ref']}) at {p['final_ppm']} ppm is banned in EU cosmetics (Reg (EU) 2017/1410)."
        )

    if new_2023_declarable:
        names = ", ".join(x["group_name"] for x in new_2023_declarable)
        warnings.append(
            f"Reg (EU) 2023/1545 expanded labeling alert: {len(new_2023_declarable)} newly added allergen(s) exceed {threshold_pct}% ({threshold_ppm:g} ppm) {effective_type} threshold: {names}."
        )

    all_base = list(base_ingredients.values())
    gte_one = sorted(
        [b for b in all_base if b["concentration_pct"] >= 1.0 - FLOAT_EPSILON],
        key=lambda b: (-b["concentration_pct"], b["first_index"]),
    )
    lt_one = sorted(
        [b for b in all_base if b["concentration_pct"] < 1.0 - FLOAT_EPSILON],
        key=lambda b: b["first_index"],
    )
    base_inci_list = [b["display_inci"] for b in (*gte_one, *lt_one)]

    seen_inci = {_norm_key(item) for item in base_inci_list}
    appended_allergens: list[str] = []
    for item in declarable_list:
        if item["is_prohibited_legacy"]:
            continue
        norm_label = _norm_key(item["group_name"])
        if norm_label not in seen_inci:
            seen_inci.add(norm_label)
            appended_allergens.append(item["group_name"])

    inci_list = [*base_inci_list, *appended_allergens]

    return {
        "tool": "check_eu_cosmetics_82_allergens",
        "formula_name": str(formula_name or "Cosmetic Formula").strip(),
        "product_type": effective_type,
        "threshold_pct": threshold_pct,
        "threshold_ppm": threshold_ppm,
        "total_formula_pct": round(total_pct_raw, 6),
        "deadlines": EU_2023_1545_DEADLINES,
        "counts": {
            "allergens_screened": len(ALLERGENS_2023_1545),
            "detected": len(breakdown),
            "declarable": len(declarable_list),
            "new_2023_1545_declarable": len(new_2023_declarable),
            "prohibited": len(prohibited_hits),
        },
        "declarable_allergens": declarable_list,
        "detected_allergens": breakdown,
        "appended_allergen_inci_names": appended_allergens,
        "compliant_inci_label": ", ".join(inci_list),
        "warnings": warnings,
        "essential_oil_calculator_url": ESSENTIAL_OIL_CALCULATOR_URL,
        "pif_declaration_generator_url": PIF_GENERATOR_URL,
        "early_adopter_offer": (
            f"Export Signed EU 2023/1545 PIF Annex III Allergen Declarations & Multi-Oil LIMS Vault: "
            f"{ESSENTIAL_OIL_CALCULATOR_URL} (50% OFF code LAUNCH50 -> $9.50)"
        ),
    }


def _get_origin_tariff_assumption(
    origin: str,
    jurisdiction: str,
    china_sec301_pct: float,
    apply_fta_preferences: bool,
) -> dict[str, Any]:
    cn_surtax = max(0.0, float(china_sec301_pct)) / 100.0

    if jurisdiction == "US":
        if origin == "CN":
            return {
                "custom_duty_rate": None,
                "additional_tariff_rate": cn_surtax,
                "fta_name": None,
                "basis_note": (
                    f"US MFN + {china_sec301_pct:g}% Sec 301 / additional surtax (FOB)"
                    if cn_surtax > 0
                    else "US Base MFN (0% Sec 301 entered)"
                ),
            }
        if origin == "MX" and apply_fta_preferences:
            return {
                "custom_duty_rate": 0.0,
                "additional_tariff_rate": 0.0,
                "fta_name": "USMCA 0% (CoO)",
                "basis_note": (
                    "0% preferential duty with valid USMCA Certificate of Origin "
                    "(formal entries may also waive CBP MPF)."
                ),
            }
        if origin == "KR" and apply_fta_preferences:
            return {
                "custom_duty_rate": 0.0,
                "additional_tariff_rate": 0.0,
                "fta_name": "KORUS 0% (CoO)",
                "basis_note": (
                    "0% preferential duty on qualifying goods with valid KORUS FTA origin certification."
                ),
            }
        return {
            "custom_duty_rate": None,
            "additional_tariff_rate": 0.0,
            "fta_name": None,
            "basis_note": (
                "Standard US MFN rate (avoids China Section 301 surtax; CBP $2.62 informal MPF applies)."
            ),
        }

    if jurisdiction == "EU":
        if apply_fta_preferences:
            eu_fta_map = {
                "VN": (
                    "EVFTA 0% (CoO)",
                    "EU-Vietnam FTA preferential 0% on qualifying >EUR 150 entries (REX/EUR.1); <=EUR 150 incurs EUR 3 flat + EUR 2 UHF.",
                ),
                "KR": (
                    "EU-KR FTA 0%",
                    "EU-Korea FTA 0% preferential duty on >EUR 150 entries with approved exporter declaration.",
                ),
                "MX": (
                    "EU-MX 0% (CoO)",
                    "EU-Mexico Global Agreement 0% preferential industrial rate on >EUR 150 qualifying entries.",
                ),
                "BD": (
                    "EU EBA 0% (LDC)",
                    "Everything But Arms (EBA) duty-free LDC access on >EUR 150 qualifying goods with REX statement.",
                ),
            }
            if origin in eu_fta_map:
                fta_name, note = eu_fta_map[origin]
                return {
                    "custom_duty_rate": 0.0,
                    "additional_tariff_rate": 0.0,
                    "fta_name": fta_name,
                    "basis_note": note,
                }
        return {
            "custom_duty_rate": None,
            "additional_tariff_rate": 0.0,
            "fta_name": None,
            "basis_note": (
                "Standard EU TARIC MFN (>EUR 150) or July/Nov 2026 EUR 3 flat duty + EUR 2 UHF (<=EUR 150) + Member State VAT."
            ),
        }

    if jurisdiction == "GB":
        if apply_fta_preferences:
            gb_fta_map = {
                "VN": ("UK-VN FTA 0%", "UK-Vietnam FTA 0% preferential duty on >GBP 135 qualifying entries."),
                "KR": ("UK-KR FTA 0%", "UK-Korea FTA 0% preferential duty on >GBP 135 qualifying entries."),
                "MX": ("UK-MX TCA 0%", "UK-Mexico Trade Continuity Agreement 0% preferential industrial duty on >GBP 135 entries."),
                "BD": ("UK DCTS 0% (LDC)", "UK Developing Countries Trading Scheme (DCTS) LDC 0% duty on >GBP 135 qualifying goods."),
            }
            if origin in gb_fta_map:
                fta_name, note = gb_fta_map[origin]
                return {
                    "custom_duty_rate": 0.0,
                    "additional_tariff_rate": 0.0,
                    "fta_name": fta_name,
                    "basis_note": note,
                }
        return {
            "custom_duty_rate": None,
            "additional_tariff_rate": 0.0,
            "fta_name": None,
            "basis_note": "Standard UK Global Tariff MFN (>GBP 135 CIF) or GBP 0 duty + 20% UK VAT (<=GBP 135).",
        }

    if jurisdiction == "CA":
        if apply_fta_preferences:
            ca_fta_map = {
                "MX": ("CUSMA 0% (CoO)", "CUSMA courier remission up to CAD 150 duty / CAD 40 GST + 0% preferential duty with CoO."),
                "VN": ("CPTPP 0% (CoO)", "CPTPP preferential 0% duty into Canada with valid origin certification."),
                "KR": ("CKFTA 0% (CoO)", "Canada-Korea FTA preferential 0% duty on qualifying goods."),
                "BD": ("CA LDCT 0%", "Canada Least Developed Country Tariff (LDCT) 0% duty on qualifying goods."),
            }
            if origin in ca_fta_map:
                fta_name, note = ca_fta_map[origin]
                return {
                    "custom_duty_rate": 0.0,
                    "additional_tariff_rate": 0.0,
                    "fta_name": fta_name,
                    "basis_note": note,
                }
        return {
            "custom_duty_rate": None,
            "additional_tariff_rate": 0.0,
            "fta_name": None,
            "basis_note": "Standard CBSA MFN duty above CAD 20 FOB + 5% federal GST (provincial HST/PST varies).",
        }

    if jurisdiction == "AU":
        if apply_fta_preferences:
            au_fta_map = {
                "CN": "ChAFTA 0% (CoO)",
                "VN": "AANZFTA/CPTPP 0%",
                "IN": "AI-ECTA 0% (CoO)",
                "MX": "CPTPP 0% (CoO)",
                "KR": "KAFTA 0% (CoO)",
                "BD": "AU LDC 0%",
            }
            if origin in au_fta_map:
                fta_name = au_fta_map[origin]
                return {
                    "custom_duty_rate": 0.0,
                    "additional_tariff_rate": 0.0,
                    "fta_name": fta_name,
                    "basis_note": (
                        f"{fta_name} preferential 0% duty on >AUD 1,000 entries with valid CoO; "
                        "<=AUD 1,000 is AUD 0 duty + 10% LVIG GST."
                    ),
                }
        return {
            "custom_duty_rate": None,
            "additional_tariff_rate": 0.0,
            "fta_name": None,
            "basis_note": "Standard ABF MFN duty (>AUD 1,000 FOB) or AUD 0 duty + 10% LVIG GST (<=AUD 1,000).",
        }

    if apply_fta_preferences:
        jp_fta_map = {
            "VN": ("VJEPA/CPTPP 0%", "Japan-Vietnam EPA / CPTPP preferential 0% duty on qualifying goods with CoO; 10% JCT applies above JPY 10,000."),
            "MX": ("JP-MX EPA 0%", "Japan-Mexico EPA / CPTPP preferential 0% duty on qualifying industrial goods."),
            "IN": ("IJCEPA 0% (CoO)", "India-Japan CEPA preferential 0% on qualifying tariff lines (verify HS schedule)."),
            "BD": ("JP GSP LDC 0%", "Japan GSP Least Developed Country duty-free treatment on qualifying imports."),
        }
        if origin in jp_fta_map:
            fta_name, note = jp_fta_map[origin]
            return {
                "custom_duty_rate": 0.0,
                "additional_tariff_rate": 0.0,
                "fta_name": fta_name,
                "basis_note": note,
            }
    return {
        "custom_duty_rate": None,
        "additional_tariff_rate": 0.0,
        "fta_name": None,
        "basis_note": "Standard Japan MFN baseline (RCEP phased schedules vary by HS line) + 10% JCT above JPY 10,000.",
    }


def _build_origin_regime_label(
    origin: str,
    jurisdiction: str,
    assumption: Mapping[str, Any],
    result: Mapping[str, Any],
) -> str:
    b = result["breakdown"]
    if jurisdiction == "EU" and b["flat_duty_dest"] > 0:
        return "EU EUR 3 Flat + EUR 2 UHF (<=EUR 150)"
    if jurisdiction == "GB" and result["de_minimis_exempt"]:
        return "UK <=GBP 135 (GBP 0 Duty)"
    if jurisdiction == "AU" and result["de_minimis_exempt"]:
        return "AU <=AUD 1,000 (AUD 0 Duty)"
    if jurisdiction == "JP" and result["de_minimis_exempt"]:
        return "JP <=JPY 10,000 Exempt"
    if jurisdiction == "CA" and result["de_minimis_exempt"]:
        return "CUSMA <=CAD 150 Duty-Free" if origin in ("US", "MX") else "CIRO <=CAD 20 Exempt"
    if jurisdiction == "US" and origin == "CN" and assumption["additional_tariff_rate"] > 0:
        return f"MFN + {round(assumption['additional_tariff_rate'] * 100)}% Sec 301"
    if assumption["fta_name"]:
        return str(assumption["fta_name"])
    return "US MFN (No Sec 301)" if jurisdiction == "US" else f"{jurisdiction} Base MFN"


def compare_supplier_origins(
    *,
    dest: str = "US",
    price: float = 45.0,
    category: str = "apparel_woven",
    shipping: float = 0.0,
    qty: int = 1,
    currency: Optional[str] = None,
    origins: Optional[Sequence[str]] = None,
    china_sec301_pct: float = 25.0,
    apply_fta_preferences: bool = True,
    annual_units: int = 1000,
    effective_date: str = DEFAULT_EFFECTIVE_DATE,
    distinct_item_lines: int = 1,
) -> dict[str, Any]:
    """Compare 2026 landed cost across supplier manufacturing origins (default: CN, VN, IN, MX, KR, BD)."""
    try:
        dest_info = resolve_destination_country(dest)
        cat_info = resolve_category(category)
    except ValueError as exc:
        raise DutyMeterMcpError(str(exc)) from exc

    eff_date = _validate_iso_date(effective_date)
    jurisdiction = dest_info["jurisdiction"]
    dest_curr = dest_info["currency"]
    input_curr = str(currency or dest_curr).strip().upper()

    if isinstance(annual_units, bool) or int(annual_units) < 1:
        raise DutyMeterMcpError(f"annual_units must be >= 1 (got {annual_units})")
    units_per_year = int(annual_units)

    sec301 = float(china_sec301_pct)
    if not math.isfinite(sec301) or sec301 < 0 or sec301 > 500:
        raise DutyMeterMcpError(f"china_sec301_pct must be between 0 and 500 (got {china_sec301_pct})")

    raw_origins = list(origins) if origins else list(DEFAULT_SUPPLIER_ORIGIN_CODES)
    origin_codes: list[str] = []
    seen: set[str] = set()
    for code in raw_origins:
        norm = str(code or "").strip().upper()
        if norm == "UK":
            norm = "GB"
        if not re.match(r"^[A-Z]{2}$", norm):
            raise DutyMeterMcpError(f"Invalid origin ISO-2 code: '{code}'")
        if norm not in seen:
            seen.add(norm)
            origin_codes.append(norm)
    if not origin_codes:
        raise DutyMeterMcpError("At least one supplier origin code is required.")

    incoterm = "IOSS" if jurisdiction == "EU" else "DDP"
    raw_rows: list[dict[str, Any]] = []
    for origin_code in origin_codes:
        assumption = _get_origin_tariff_assumption(
            origin_code,
            jurisdiction,
            sec301,
            bool(apply_fta_preferences),
        )
        res = calculate_2026_landed_cost(
            origin=origin_code,
            dest=dest_info["code"],
            category=cat_info["id"],
            value=price,
            qty=qty,
            shipping=shipping,
            currency=input_curr,
            incoterm=incoterm,
            import_mode="B2C_COMMERCIAL",
            shipping_channel="EXPRESS_COURIER",
            effective_date=eff_date,
            distinct_item_lines=distinct_item_lines,
            custom_duty_rate=assumption["custom_duty_rate"],
            additional_tariff_rate=assumption["additional_tariff_rate"],
        )
        b = res["breakdown"]
        customs_fees = round_money(
            b["mpf_dest"] + b["union_handling_fee_dest"] + b["carrier_disbursement_fee_dest"],
            dest_curr,
        )
        eff_duty_pct = (
            round((b["total_duty_dest"] / res["goods_value_dest"]) * 100.0, 2)
            if res["goods_value_dest"] > 0
            else 0.0
        )
        meta = SUPPLIER_ORIGINS.get(
            origin_code,
            {
                "code": origin_code,
                "name": origin_code,
                "short_name": origin_code,
                "region_note": "Custom origin",
            },
        )
        raw_rows.append(
            {
                "origin": origin_code,
                "origin_name": meta["name"],
                "origin_short_name": meta["short_name"],
                "region_note": meta["region_note"],
                "regime_label": _build_origin_regime_label(
                    origin_code, jurisdiction, assumption, res
                ),
                "fta_name": assumption["fta_name"],
                "basis_note": assumption["basis_note"],
                "mfn_duty_rate": res["mfn_duty_rate"],
                "additional_tariff_rate": res["additional_tariff_rate"],
                "effective_duty_rate_pct": eff_duty_pct,
                "de_minimis_exempt": res["de_minimis_exempt"],
                "goods_value_dest": res["goods_value_dest"],
                "shipping_dest": res["shipping_dest"],
                "unit_duty_dest": b["total_duty_dest"],
                "unit_customs_fees_dest": customs_fees,
                "unit_vat_gst_dest": b["vat_or_gst_dest"],
                "unit_taxes_and_fees_dest": b["total_taxes_and_fees_dest"],
                "unit_landed_dest": b["total_landed_cost_dest"],
                "annual_landed_dest": round_money(
                    b["total_landed_cost_dest"] * units_per_year, dest_curr
                ),
            }
        )

    cn_row_raw = next((r for r in raw_rows if r["origin"] == "CN"), raw_rows[0])
    cn_unit_landed = cn_row_raw["unit_landed_dest"]

    raw_rows.sort(key=lambda r: (r["unit_landed_dest"], r["unit_duty_dest"], r["origin"]))
    min_landed = raw_rows[0]["unit_landed_dest"]

    rows: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_rows, start=1):
        save_unit = round_money(cn_unit_landed - item["unit_landed_dest"], dest_curr)
        save_annual = round_money(save_unit * units_per_year, dest_curr)
        rows.append(
            {
                "rank": idx,
                **item,
                "savings_vs_china_unit_dest": save_unit,
                "savings_vs_china_annual_dest": save_annual,
                "is_lowest_cost": item["unit_landed_dest"] == min_landed,
            }
        )

    best_row = rows[0]
    china_row = next((r for r in rows if r["origin"] == "CN"), rows[-1])

    return {
        "tool": "compare_supplier_origins",
        "dest": dest_info["code"],
        "destination_name": dest_info["name"],
        "jurisdiction": jurisdiction,
        "destination_currency": dest_curr,
        "input_currency": input_curr,
        "category": cat_info["id"],
        "category_name": cat_info["name"],
        "hs_code": cat_info["hs_prefix"],
        "price": float(price),
        "qty": int(qty),
        "shipping": float(shipping),
        "annual_units": units_per_year,
        "china_sec301_pct": sec301,
        "apply_fta_preferences": bool(apply_fta_preferences),
        "effective_date": eff_date,
        "best_origin": best_row["origin"],
        "best_origin_landed_dest": best_row["unit_landed_dest"],
        "china_baseline_landed_dest": china_row["unit_landed_dest"],
        "max_savings_vs_china_unit_dest": best_row["savings_vs_china_unit_dest"],
        "max_savings_vs_china_annual_dest": best_row["savings_vs_china_annual_dest"],
        "rows": rows,
        "supplier_comparison_url": SUPPLIER_COMPARISON_URL,
        "de_minimis_url": DE_MINIMIS_URL,
        "hs_finder_url": HS_FINDER_URL,
        "commercial_invoice_url": COMMERCIAL_INVOICE_URL,
        "llms_txt_url": LLMS_TXT_URL,
        "early_adopter_offer": (
            f"Export 10,000-SKU Bulk DDP CSVs & Commercial Invoice PDFs: "
            f"{COMMERCIAL_INVOICE_URL} (50% OFF code LAUNCH50 -> $19.50)"
        ),
        "disclaimer": STANDARD_DISCLAIMER,
    }


def lookup_de_minimis_2026(dest: Optional[str] = None) -> dict[str, Any]:
    """Lookup 2026 Big-6 de minimis thresholds (US, EU, UK/GB, CA, AU, JP) or one resolved market."""
    if dest is None or str(dest).strip() == "":
        markets = [dict(BIG6_DE_MINIMIS_2026[code]) for code in BIG6_DE_MINIMIS_ORDER]
        return {
            "tool": "lookup_de_minimis_2026",
            "scope": "BIG_6_2026",
            "market_count": len(markets),
            "markets": markets,
            "de_minimis_url": DE_MINIMIS_URL,
            "supplier_comparison_url": SUPPLIER_COMPARISON_URL,
            "hs_finder_url": HS_FINDER_URL,
            "commercial_invoice_url": COMMERCIAL_INVOICE_URL,
            "llms_txt_url": LLMS_TXT_URL,
            "early_adopter_offer": (
                f"Simulate 10,000 SKUs locally in browser RAM & export Commercial Invoice PDFs: "
                f"{BULK_CSV_URL} (50% OFF code LAUNCH50 -> $19.50)"
            ),
            "disclaimer": STANDARD_DISCLAIMER,
        }

    try:
        dest_info = resolve_destination_country(dest)
    except ValueError as exc:
        raise DutyMeterMcpError(str(exc)) from exc

    jurisdiction = dest_info["jurisdiction"]
    record = dict(BIG6_DE_MINIMIS_2026[jurisdiction])
    if dest_info["code"] != jurisdiction:
        vat_pct = round(dest_info["standard_tax_rate"] * 100.0, 2)
        record["requested_country_code"] = dest_info["code"]
        record["requested_country_name"] = dest_info["name"]
        record["standard_vat_gst_rate_pct"] = vat_pct
        record["tax_threshold_2026"] = (
            f"EUR 0 ({vat_pct:g}% {dest_info['name']} Import VAT from EUR 0 via IOSS)"
        )
    return {
        "tool": "lookup_de_minimis_2026",
        "scope": "SINGLE_MARKET_2026",
        "market_count": 1,
        "market": record,
        "markets": [record],
        "de_minimis_url": DE_MINIMIS_URL,
        "supplier_comparison_url": SUPPLIER_COMPARISON_URL,
        "hs_finder_url": HS_FINDER_URL,
        "commercial_invoice_url": COMMERCIAL_INVOICE_URL,
        "llms_txt_url": LLMS_TXT_URL,
        "early_adopter_offer": (
            f"Simulate 10,000 SKUs locally in browser RAM & export Commercial Invoice PDFs: "
            f"{BULK_CSV_URL} (50% OFF code LAUNCH50 -> $19.50)"
        ),
        "disclaimer": STANDARD_DISCLAIMER,
    }
