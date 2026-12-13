"""Deterministic EU Regulation (EU) 2023/1545 cosmetic 82-allergen, essential-oil & prohibited HICC/Lilial tools."""

from __future__ import annotations

import json
import math
import re
from typing import Any, Mapping, Optional, Sequence

from .allergens import (
    ALL_ESSENTIAL_OIL_PRESETS,
    ALLERGENS_2023_1545,
    EU_2023_1545_DEADLINES,
    LEAVE_ON_THRESHOLD_PCT,
    PROHIBITED_ANNEX_II_FRAGRANCE_SUBSTANCES,
    RINSE_OFF_THRESHOLD_PCT,
)

PIF_DECLARATION_GENERATOR_URL = "https://inci.novaerp.vn/pif-allergen-declaration-generator/"
IT_PIF_CALCULATOR_URL = "https://inci.novaerp.vn/it/calcolatore-82-allergeni-cosmetici-pif/"
PIF_SPREADSHEET_TEMPLATE_URL = "https://inci.novaerp.vn/eu-2023-1545-pif-annex-iii-spreadsheet-template/"
ESSENTIAL_OIL_CALCULATOR_URL = "https://inci.novaerp.vn/essential-oil-allergen-calculator/"
CPSR_VAULT_URL = "https://inci.novaerp.vn/vault/"
DOCS_URL = "https://folkkey.github.io/incishield-mcp/"

CPSR_PIF_DOSSIER_GUIDANCE = (
    "Export full 82-row PIF/CPSR Annex III CSV & unwatermarked PDF dossiers (100% browser RAM, zero formula upload): "
    f"EN {PIF_DECLARATION_GENERATOR_URL} | IT {IT_PIF_CALCULATOR_URL}"
)

REGULATORY_DISCLAIMER = (
    "REGULATORY DISCLAIMER: Deterministic EU Regulation (EC) No 1223/2009 & Commission Regulation (EU) 2023/1545 "
    "Annex III fragrance allergen threshold calculations (0.001% / 10 ppm leave-on; 0.01% / 100 ppm rinse-off) "
    "for R&D screening. Final CPSR / PIF sign-off must verify supplier batch IFRA/GC-MS SDS certificates with a "
    "qualified EU Safety Assessor."
)

VALID_PRODUCT_TYPES: tuple[str, ...] = ("leave-on", "rinse-off")
FLOAT_EPSILON: float = 1e-9
NEAR_THRESHOLD_BAND: float = 0.20


class InciShieldMcpError(ValueError):
    """Raised when cosmetic formula or allergen arguments fail validation."""


def _norm_key(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def _norm_compact(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(text or "").strip().lower())


_INDEX_BY_ID: dict[str, int] = {}
_EXACT_ALLERGEN: dict[str, dict[str, Any]] = {}
_COMPACT_ALLERGEN: dict[str, dict[str, Any]] = {}
_EXACT_PROHIBITED: dict[str, dict[str, Any]] = {}
_COMPACT_PROHIBITED: dict[str, dict[str, Any]] = {}
_PRESET_LOOKUP: dict[str, dict[str, Any]] = {}

for _idx, _entry in enumerate(ALLERGENS_2023_1545):
    _INDEX_BY_ID[_entry["id"]] = _idx
    _tokens = [
        _entry["id"],
        _entry["slug"],
        _entry["inci_name"],
        _entry["group_name"],
        _entry["annex_iii_ref"],
        *_entry["aliases"],
        *_entry["grouped_constituents"],
        *_entry["cas_numbers"],
        *_entry["ec_numbers"],
    ]
    for _tok in _tokens:
        _k = _norm_key(_tok)
        if _k and _k not in _EXACT_ALLERGEN:
            _EXACT_ALLERGEN[_k] = _entry
        _c = _norm_compact(_tok)
        if _c and _c not in _COMPACT_ALLERGEN:
            _COMPACT_ALLERGEN[_c] = _entry

for _pentry in PROHIBITED_ANNEX_II_FRAGRANCE_SUBSTANCES:
    _ptokens = [
        _pentry["id"],
        _pentry["slug"],
        _pentry["inci_name"],
        _pentry["group_name"],
        *_pentry["aliases"],
        *_pentry["cas_numbers"],
        *_pentry["ec_numbers"],
    ]
    for _tok in _ptokens:
        _k = _norm_key(_tok)
        if _k and _k not in _EXACT_PROHIBITED:
            _EXACT_PROHIBITED[_k] = _pentry
        _c = _norm_compact(_tok)
        if _c and _c not in _COMPACT_PROHIBITED:
            _COMPACT_PROHIBITED[_c] = _pentry

_EXTRA_SHORT_OIL_ALIASES: dict[str, tuple[str, ...]] = {
    "lavender-angustifolia-oil": ("lavender", "lavender essential oil", "lavender oil", "true lavender oil"),
    "bergamot-peel-oil-fcf": ("bergamot", "bergamot-fcf", "bergamot fcf", "bergamot oil", "bergamot essential oil"),
    "sweet-orange-peel-oil": ("sweet-orange", "sweet orange", "sweet orange oil", "orange oil", "orange peel oil"),
    "lemon-peel-oil": ("lemon", "lemon oil", "lemon essential oil"),
    "peppermint-oil": ("peppermint", "peppermint essential oil"),
    "spearmint-leaf-oil": ("spearmint", "spearmint oil", "spearmint essential oil"),
    "rose-damascena-oil": ("rose-otto", "rose otto", "rose oil", "rosa damascena oil"),
    "ylang-ylang-complete-oil": ("ylang-ylang", "ylang ylang", "ylang-ylang oil", "ylang-ylang essential oil"),
    "geranium-bourbon-oil": ("geranium", "geranium oil", "rose geranium", "rose geranium oil"),
    "eucalyptus-globulus-oil": ("eucalyptus", "eucalyptus oil", "eucalyptus essential oil"),
    "tea-tree-oil": ("tea-tree", "tea tree", "tea tree essential oil"),
    "rosemary-leaf-oil": ("rosemary", "rosemary oil", "rosemary essential oil"),
    "lemongrass-oil": ("lemongrass", "lemongrass essential oil"),
    "clove-bud-oil": ("clove-bud", "clove", "clove oil", "clove bud essential oil"),
}

for _preset in ALL_ESSENTIAL_OIL_PRESETS:
    _preset_aliases = [
        _preset["id"],
        _preset["name"],
        _preset["inci_name"],
        _preset["cas_number"],
        _preset["name"].split("(")[0].strip(),
        *_preset.get("aliases", ()),
        *_EXTRA_SHORT_OIL_ALIASES.get(_preset["id"], ()),
    ]
    for _ptok in _preset_aliases:
        _pk = _norm_key(_ptok)
        if _pk and _pk not in _PRESET_LOOKUP:
            _PRESET_LOOKUP[_pk] = _preset
        _pc = _norm_compact(_ptok)
        if _pc and _pc not in _PRESET_LOOKUP:
            _PRESET_LOOKUP[_pc] = _preset


def resolve_allergen(query: str) -> Optional[dict[str, Any]]:
    key = _norm_key(query)
    if not key:
        return None
    if key in _EXACT_ALLERGEN:
        return _EXACT_ALLERGEN[key]
    compact = _norm_compact(query)
    if compact and compact in _COMPACT_ALLERGEN:
        return _COMPACT_ALLERGEN[compact]
    return None


def resolve_prohibited_substance(query: str) -> Optional[dict[str, Any]]:
    key = _norm_key(query)
    if not key:
        return None
    if key in _EXACT_PROHIBITED:
        return _EXACT_PROHIBITED[key]
    compact = _norm_compact(query)
    if compact and compact in _COMPACT_PROHIBITED:
        return _COMPACT_PROHIBITED[compact]
    return None


def resolve_essential_oil(query: str) -> Optional[dict[str, Any]]:
    key = _norm_key(query)
    if key and key in _PRESET_LOOKUP:
        return _PRESET_LOOKUP[key]
    compact = _norm_compact(query)
    if compact and compact in _PRESET_LOOKUP:
        return _PRESET_LOOKUP[compact]
    return None


def _normalize_product_type(product_type: Optional[str]) -> str:
    cleaned = str(product_type or "leave-on").strip().lower().replace("_", "-")
    if cleaned in ("leave-on", "leaveon"):
        return "leave-on"
    if cleaned in ("rinse-off", "rinseoff"):
        return "rinse-off"
    raise InciShieldMcpError(
        f"Invalid product_type '{product_type}'. Expected 'leave-on' (0.001% / 10 ppm) or 'rinse-off' (0.01% / 100 ppm)."
    )


def _parse_formula_string(formula_str: str) -> list[dict[str, Any]]:
    cleaned = formula_str.strip()
    if not cleaned:
        raise InciShieldMcpError(
            "Parameter 'formula' is empty. Expected pairs like 'Aqua:85, Glycerin:5, Lavender Essential Oil:0.5'."
        )
    if cleaned.startswith(("{", "[")):
        try:
            decoded = json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise InciShieldMcpError(f"Invalid JSON formula input: {exc}") from exc
        if isinstance(decoded, Mapping) and "ingredients" in decoded:
            return _normalize_ingredients_list(decoded["ingredients"])
        if isinstance(decoded, Sequence):
            return _normalize_ingredients_list(decoded)
        if isinstance(decoded, Mapping):
            return [
                {"name": str(k).strip(), "concentration_pct": float(v)}
                for k, v in decoded.items()
            ]

    chunks = [seg.strip() for seg in re.split(r"[,;\n]+", cleaned) if seg.strip()]
    if not chunks:
        raise InciShieldMcpError("No valid 'Ingredient:ConcentrationPct' tokens found in 'formula'.")

    parsed: list[dict[str, Any]] = []
    for seg in chunks:
        sep = ":" if ":" in seg else ("=" if "=" in seg else None)
        if sep is None:
            raise InciShieldMcpError(
                f"Invalid inline formula token '{seg}'. Expected '<IngredientOrAllergen>:<concentration_pct>'."
            )
        idx = seg.rfind(sep)
        raw_name = seg[:idx].strip()
        raw_pct = seg[idx + 1 :].strip().rstrip("%").strip()
        if not raw_name:
            raise InciShieldMcpError(f"Missing ingredient name in token '{seg}'.")
        try:
            pct = float(raw_pct)
        except ValueError as exc:
            raise InciShieldMcpError(
                f"Invalid concentration percentage '{raw_pct}' for '{raw_name}'."
            ) from exc
        if not math.isfinite(pct) or pct < 0.0 or pct > 100.0:
            raise InciShieldMcpError(
                f"Concentration for '{raw_name}' must be between 0 and 100% w/w (got {pct})."
            )
        parsed.append({"name": raw_name, "concentration_pct": pct})
    return parsed


def _normalize_ingredients_list(raw_list: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_list, Sequence) or isinstance(raw_list, (str, bytes)):
        raise InciShieldMcpError("'ingredients' must be a non-empty array of ingredient objects.")
    if len(raw_list) == 0:
        raise InciShieldMcpError("'ingredients' array cannot be empty.")

    normalized: list[dict[str, Any]] = []
    for idx, item in enumerate(raw_list, start=1):
        if not isinstance(item, Mapping):
            raise InciShieldMcpError(f"Ingredient at index {idx - 1} must be an object.")
        name = str(item.get("name") or item.get("inci_name") or "").strip()
        if not name:
            raise InciShieldMcpError(f"Ingredient at index {idx - 1} must specify a non-empty 'name'.")
        raw_conc = item.get("concentration_pct", item.get("pct"))
        if raw_conc is None:
            raise InciShieldMcpError(f"Missing 'concentration_pct' for ingredient '{name}'.")
        try:
            conc = float(raw_conc)
        except (TypeError, ValueError) as exc:
            raise InciShieldMcpError(
                f"Invalid 'concentration_pct' '{raw_conc}' for ingredient '{name}'."
            ) from exc
        if not math.isfinite(conc) or conc < 0.0 or conc > 100.0:
            raise InciShieldMcpError(
                f"Concentration for '{name}' must be between 0 and 100% w/w (got {conc})."
            )
        normalized.append(
            {
                "name": name,
                "inci_name": str(item.get("inci_name") or "").strip(),
                "concentration_pct": conc,
                "essential_oil_id": str(item.get("essential_oil_id") or item.get("preset") or "").strip(),
                "allergens": item.get("allergens"),
            }
        )
    return normalized


def check_cosmetic_allergen_thresholds(
    *,
    product_type: str = "leave-on",
    formula_name: str = "Untitled Cosmetic Formula",
    reference_code: str = "MCP-PIF-001",
    ingredients: Optional[Sequence[Mapping[str, Any]]] = None,
    formula: Optional[str] = None,
) -> dict[str, Any]:
    """Deterministic EU Regulation (EU) 2023/1545 cosmetic 82-allergen threshold & prohibited HICC/Lilial audit."""
    effective_type = _normalize_product_type(product_type)
    threshold_pct = LEAVE_ON_THRESHOLD_PCT if effective_type == "leave-on" else RINSE_OFF_THRESHOLD_PCT
    threshold_ppm = round(threshold_pct * 10000.0, 4)

    if ingredients is not None and len(ingredients) > 0:
        parsed_ingredients = _normalize_ingredients_list(ingredients)
    elif formula is not None and str(formula).strip():
        parsed_ingredients = _parse_formula_string(str(formula))
    else:
        raise InciShieldMcpError(
            "Provide either 'ingredients' (non-empty array) or 'formula' (e.g. 'Aqua:85, Lavender Essential Oil:0.5')."
        )

    clean_formula_name = str(formula_name or "Untitled Cosmetic Formula").strip() or "Untitled Cosmetic Formula"
    clean_ref_code = str(reference_code or "MCP-PIF-001").strip() or "MCP-PIF-001"

    warnings: list[str] = []
    total_pct_raw = 0.0
    sum_by_group: dict[str, float] = {}
    contributions_by_group: dict[str, list[dict[str, Any]]] = {}
    prohibited_detections: list[dict[str, Any]] = []
    prohibited_seen_ids: dict[str, dict[str, Any]] = {}

    base_ingredients: dict[str, dict[str, Any]] = {}
    appearance_idx = 0

    def _record_prohibited(
        p_spec: dict[str, Any],
        ing_name: str,
        ing_conc: float,
        pct_in_raw: float,
    ) -> None:
        contrib_pct = round((ing_conc * pct_in_raw) / 100.0, 10)
        contrib_ppm = round(contrib_pct * 10000.0, 4)
        if contrib_pct <= 0:
            return
        pid = p_spec["id"]
        if pid in prohibited_seen_ids:
            rec = prohibited_seen_ids[pid]
            rec["final_pct"] = round(rec["final_pct"] + contrib_pct, 10)
            rec["final_ppm"] = round(rec["final_pct"] * 10000.0, 4)
            rec["sources"].append(ing_name)
        else:
            rec = {
                "id": pid,
                "inci_name": p_spec["inci_name"],
                "annex_ii_ref": p_spec["annex_ii_ref"],
                "cas_numbers": list(p_spec["cas_numbers"]),
                "ban_regulation": p_spec["ban_regulation"],
                "ban_effective_date": p_spec["ban_effective_date"],
                "final_pct": contrib_pct,
                "final_ppm": contrib_ppm,
                "sources": [ing_name],
            }
            prohibited_seen_ids[pid] = rec
            prohibited_detections.append(rec)

    def _record_allergen(
        a_spec: dict[str, Any],
        ing_name: str,
        display_inci: str,
        ing_conc: float,
        pct_in_raw: float,
        source_kind: str,
    ) -> None:
        contrib_raw = (ing_conc * pct_in_raw) / 100.0
        if contrib_raw <= 0:
            return
        glabel = a_spec["group_name"]
        sum_by_group[glabel] = sum_by_group.get(glabel, 0.0) + contrib_raw
        contributions_by_group.setdefault(glabel, []).append(
            {
                "ingredient_name": ing_name,
                "ingredient_inci": display_inci,
                "ingredient_pct": round(ing_conc, 8),
                "pct_in_raw_material": round(pct_in_raw, 6),
                "contribution_pct": round(contrib_raw, 10),
                "contribution_ppm": round(contrib_raw * 10000.0, 4),
                "source": source_kind,
            }
        )

    for ing in parsed_ingredients:
        ing_name = ing["name"]
        raw_inci = ing.get("inci_name") or ""
        conc = float(ing["concentration_pct"])
        total_pct_raw += conc

        explicit_allergens = ing.get("allergens")
        has_explicit = isinstance(explicit_allergens, Sequence) and len(explicit_allergens) > 0

        matched_oil = (
            resolve_essential_oil(ing.get("essential_oil_id") or "")
            or resolve_essential_oil(ing_name)
            or (resolve_essential_oil(raw_inci) if raw_inci else None)
        )

        direct_prohibited = (
            None
            if (has_explicit or matched_oil)
            else (
                resolve_prohibited_substance(ing_name)
                or (resolve_prohibited_substance(raw_inci) if raw_inci else None)
            )
        )

        direct_allergen = (
            None
            if (has_explicit or matched_oil)
            else (
                resolve_allergen(ing_name)
                or (resolve_allergen(raw_inci) if raw_inci else None)
            )
        )

        display_inci = (
            raw_inci
            or (matched_oil["inci_name"] if matched_oil else "")
            or (direct_allergen["group_name"] if direct_allergen else "")
            or (direct_prohibited["inci_name"] if direct_prohibited else "")
            or ing_name
        ).strip()

        is_direct_pure_allergen = matched_oil is None and (direct_allergen is not None or direct_prohibited is not None)
        if conc > 0 and display_inci and not is_direct_pure_allergen:
            norm_inci = _norm_key(display_inci)
            existing = base_ingredients.get(norm_inci)
            if existing is not None:
                existing["concentration_pct"] += conc
            else:
                base_ingredients[norm_inci] = {
                    "display_inci": display_inci,
                    "concentration_pct": conc,
                    "first_index": appearance_idx,
                }
                appearance_idx += 1

        if has_explicit:
            for sub in explicit_allergens:  # type: ignore[union-attr]
                if not isinstance(sub, Mapping):
                    raise InciShieldMcpError(f"Each allergen entry in '{ing_name}' must be an object.")
                raw_aid = str(sub.get("allergen_id") or sub.get("name") or "").strip()
                raw_sub_pct = sub.get("pct_in_raw_material", sub.get("pct"))
                try:
                    pct_in_raw = float(raw_sub_pct)  # type: ignore[arg-type]
                except (TypeError, ValueError) as exc:
                    raise InciShieldMcpError(
                        f"Invalid pct_in_raw_material '{raw_sub_pct}' for allergen '{raw_aid}' in '{ing_name}'."
                    ) from exc
                if not math.isfinite(pct_in_raw) or pct_in_raw < 0.0 or pct_in_raw > 100.0:
                    raise InciShieldMcpError(
                        f"pct_in_raw_material for '{raw_aid}' in '{ing_name}' must be between 0 and 100."
                    )

                p_hit = resolve_prohibited_substance(raw_aid)
                if p_hit is not None:
                    _record_prohibited(p_hit, ing_name, conc, pct_in_raw)

                a_hit = resolve_allergen(raw_aid)
                if a_hit is not None:
                    _record_allergen(a_hit, ing_name, display_inci, conc, pct_in_raw, "explicit_allergen")
                elif p_hit is None:
                    warnings.append(
                        f"Unrecognized allergen_id '{raw_aid}' on '{ing_name}' skipped; run full 82-row SDS matrix parser at {PIF_DECLARATION_GENERATOR_URL}"
                    )
        elif matched_oil is not None:
            for constituent in matched_oil["allergens"]:
                a_hit = resolve_allergen(constituent["allergen_id"])
                if a_hit is not None:
                    _record_allergen(
                        a_hit,
                        ing_name,
                        display_inci,
                        conc,
                        float(constituent["pct_in_raw_material"]),
                        "essential_oil_profile",
                    )
        else:
            if direct_prohibited is not None:
                _record_prohibited(direct_prohibited, ing_name, conc, 100.0)
            if direct_allergen is not None:
                _record_allergen(
                    direct_allergen,
                    ing_name,
                    display_inci,
                    conc,
                    100.0,
                    "direct_allergen_ingredient",
                )

    total_formula_pct = round(total_pct_raw, 6)
    if abs(total_formula_pct - 100.0) > 0.01:
        warnings.append(
            f"Total formula concentration is {total_formula_pct:.4f}% (expected 100.0000% w/w); allergen concentrations reflect unnormalized batch weight."
        )

    seen_groups: set[str] = set()
    evaluated_allergens: list[dict[str, Any]] = []
    lower_near = threshold_pct * (1.0 - NEAR_THRESHOLD_BAND) - FLOAT_EPSILON
    upper_near = threshold_pct * (1.0 + NEAR_THRESHOLD_BAND) + FLOAT_EPSILON

    for entry in ALLERGENS_2023_1545:
        glabel = entry["group_name"]
        raw_sum = sum_by_group.get(glabel, 0.0) if glabel not in seen_groups else 0.0
        if glabel in sum_by_group:
            seen_groups.add(glabel)

        final_pct = round(raw_sum, 10)
        if final_pct <= 0:
            continue
        final_ppm = round(raw_sum * 10000.0, 4)
        declarable = (not entry["is_prohibited_legacy"]) and raw_sum >= (threshold_pct - FLOAT_EPSILON)
        near_threshold = (not entry["is_prohibited_legacy"]) and (lower_near <= raw_sum <= upper_near)
        ratio = round(raw_sum / threshold_pct, 4) if threshold_pct > 0 else 0.0

        evaluated_allergens.append(
            {
                "allergen_id": entry["id"],
                "inci_name": entry["inci_name"],
                "grouping_label": glabel,
                "annex_iii_ref": entry["annex_iii_ref"],
                "cas_numbers": list(entry["cas_numbers"]),
                "cohort": "LEGACY_26" if entry["is_original_26"] else "NEW_EU_2023_1545",
                "is_original_26": entry["is_original_26"],
                "is_grouped_entry": entry["is_grouped_entry"],
                "is_prohibited_legacy": entry["is_prohibited_legacy"],
                "peroxide_limit_mmol_l": entry.get("peroxide_limit_mmol_l"),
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

    evaluated_allergens.sort(
        key=lambda x: (
            0 if x["is_prohibited_legacy"] else (1 if x["declarable"] else 2),
            -x["final_pct"],
            _INDEX_BY_ID.get(x["allergen_id"], 999),
        )
    )

    declarable_allergens = [a for a in evaluated_allergens if a["declarable"]]
    new_2023_declarable = [a for a in declarable_allergens if not a["is_original_26"]]
    near_threshold_allergens = [a for a in evaluated_allergens if a["near_threshold"]]

    for banned in prohibited_detections:
        warnings.append(
            f"PROHIBITED SUBSTANCE DETECTED: {banned['inci_name']} ({banned['annex_ii_ref']}) at {banned['final_pct']}% ({banned['final_ppm']} ppm) is banned in EU cosmetics under {banned['ban_regulation']}"
        )

    if new_2023_declarable:
        names = ", ".join(a["grouping_label"] for a in new_2023_declarable)
        warnings.append(
            f"Reg. (EU) 2023/1545 expanded labeling alert: {len(new_2023_declarable)} newly regulated Annex III allergen(s) reach/exceed the {threshold_pct}% ({threshold_ppm:g} ppm) {effective_type} threshold ({names})"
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
    appended_allergen_inci_list: list[str] = []
    for item in declarable_allergens:
        norm_label = _norm_key(item["grouping_label"])
        if norm_label not in seen_inci:
            seen_inci.add(norm_label)
            appended_allergen_inci_list.append(item["grouping_label"])

    inci_list = [*base_inci_list, *appended_allergen_inci_list]

    return {
        "tool": "check_cosmetic_allergen_thresholds",
        "formula_name": clean_formula_name,
        "reference_code": clean_ref_code,
        "product_type": effective_type,
        "threshold_pct": threshold_pct,
        "threshold_ppm": threshold_ppm,
        "total_formula_pct": total_formula_pct,
        "compliant_without_prohibited_substances": len(prohibited_detections) == 0,
        "transition_deadlines": dict(EU_2023_1545_DEADLINES),
        "counts": {
            "allergens_screened": len(ALLERGENS_2023_1545),
            "detected_allergens": len(evaluated_allergens),
            "declarable_allergens": len(declarable_allergens),
            "new_2023_1545_declarable": len(new_2023_declarable),
            "near_threshold_allergens": len(near_threshold_allergens),
            "prohibited_detected": len(prohibited_detections),
        },
        "prohibited_substances_detected": prohibited_detections,
        "appended_allergen_inci_list": appended_allergen_inci_list,
        "inci_label": ", ".join(inci_list),
        "declarable_allergens": declarable_allergens,
        "detected_allergens": evaluated_allergens,
        "warnings": warnings,
        "pif_allergen_declaration_url": PIF_DECLARATION_GENERATOR_URL,
        "it_pif_allergen_calculator_url": IT_PIF_CALCULATOR_URL,
        "pif_annex_iii_spreadsheet_url": PIF_SPREADSHEET_TEMPLATE_URL,
        "essential_oil_calculator_url": ESSENTIAL_OIL_CALCULATOR_URL,
        "cpsr_vault_url": CPSR_VAULT_URL,
        "cpsr_pif_export_guidance": CPSR_PIF_DOSSIER_GUIDANCE,
        "disclaimer": REGULATORY_DISCLAIMER,
    }


def expand_essential_oil_allergens(
    *,
    essential_oil: str,
    concentration_pct: float = 0.5,
    product_type: str = "leave-on",
) -> dict[str, Any]:
    """Calculate GC-MS Annex III allergen breakdown (% w/w and ppm) for an essential oil at a target dosage."""
    query = str(essential_oil or "").strip()
    if not query:
        raise InciShieldMcpError("Parameter 'essential_oil' is required (e.g. 'lavender', 'bergamot-fcf', 'lemon').")

    oil = resolve_essential_oil(query)
    if oil is None:
        supported = ", ".join(p["id"] for p in ALL_ESSENTIAL_OIL_PRESETS)
        raise InciShieldMcpError(
            f"Unknown essential oil '{query}'. Supported presets: {supported}"
        )

    try:
        conc = float(concentration_pct)
    except (TypeError, ValueError) as exc:
        raise InciShieldMcpError(f"Invalid concentration_pct '{concentration_pct}'.") from exc
    if not math.isfinite(conc) or conc <= 0.0 or conc > 100.0:
        raise InciShieldMcpError(
            f"concentration_pct must be > 0 and <= 100% w/w (got {conc})."
        )

    effective_type = _normalize_product_type(product_type)
    threshold_pct = LEAVE_ON_THRESHOLD_PCT if effective_type == "leave-on" else RINSE_OFF_THRESHOLD_PCT
    threshold_ppm = round(threshold_pct * 10000.0, 4)

    constituents_out: list[dict[str, Any]] = []
    for item in oil["allergens"]:
        spec = resolve_allergen(item["allergen_id"])
        if spec is None:
            continue
        pct_in_oil = float(item["pct_in_raw_material"])
        final_pct = round((conc * pct_in_oil) / 100.0, 10)
        final_ppm = round(final_pct * 10000.0, 4)
        declarable = final_pct >= (threshold_pct - FLOAT_EPSILON)
        constituents_out.append(
            {
                "allergen_id": spec["id"],
                "inci_name": spec["inci_name"],
                "grouping_label": spec["group_name"],
                "annex_iii_ref": spec["annex_iii_ref"],
                "cas_numbers": list(spec["cas_numbers"]),
                "is_original_26": spec["is_original_26"],
                "typical_max_pct_in_oil": pct_in_oil,
                "final_product_pct": final_pct,
                "final_product_ppm": final_ppm,
                "threshold_pct": threshold_pct,
                "threshold_ppm": threshold_ppm,
                "declarable": declarable,
            }
        )

    declarable_labels = [c["grouping_label"] for c in constituents_out if c["declarable"]]

    return {
        "tool": "expand_essential_oil_allergens",
        "essential_oil": {
            "id": oil["id"],
            "name": oil["name"],
            "inci_name": oil["inci_name"],
            "cas_number": oil["cas_number"],
        },
        "concentration_pct": conc,
        "product_type": effective_type,
        "threshold_pct": threshold_pct,
        "threshold_ppm": threshold_ppm,
        "declarable_count": len(declarable_labels),
        "declarable_grouping_labels": declarable_labels,
        "constituents": constituents_out,
        "pif_allergen_declaration_url": PIF_DECLARATION_GENERATOR_URL,
        "it_pif_allergen_calculator_url": IT_PIF_CALCULATOR_URL,
        "essential_oil_calculator_url": ESSENTIAL_OIL_CALCULATOR_URL,
        "cpsr_pif_export_guidance": CPSR_PIF_DOSSIER_GUIDANCE,
        "disclaimer": REGULATORY_DISCLAIMER,
    }


def lookup_eu_allergen_2023_1545(*, query: str) -> dict[str, Any]:
    """Lookup EU Reg. (EU) 2023/1545 Annex III allergen, Annex II prohibited sensitizer (HICC/Lilial), or essential oil."""
    cleaned = str(query or "").strip()
    if not cleaned:
        raise InciShieldMcpError(
            "Parameter 'query' is required (e.g. 'Linalyl Acetate', '54464-57-2', 'Lilial', 'HICC', 'Lavender')."
        )

    prohibited = resolve_prohibited_substance(cleaned)
    allergen = resolve_allergen(cleaned)
    oil = resolve_essential_oil(cleaned)

    if prohibited is None and allergen is None and oil is None:
        return {
            "tool": "lookup_eu_allergen_2023_1545",
            "query": cleaned,
            "matched": False,
            "message": (
                f"No exact Annex III allergen, Annex II prohibited fragrance sensitizer, or curated essential oil matched '{cleaned}' — "
                f"open the searchable 82-allergen & SDS matrix generator at {PIF_DECLARATION_GENERATOR_URL}"
            ),
            "pif_allergen_declaration_url": PIF_DECLARATION_GENERATOR_URL,
            "it_pif_allergen_calculator_url": IT_PIF_CALCULATOR_URL,
        }

    result: dict[str, Any] = {
        "tool": "lookup_eu_allergen_2023_1545",
        "query": cleaned,
        "matched": True,
        "transition_deadlines": dict(EU_2023_1545_DEADLINES),
    }

    if prohibited is not None:
        result["prohibited_annex_ii_substance"] = {
            "id": prohibited["id"],
            "inci_name": prohibited["inci_name"],
            "annex_ii_ref": prohibited["annex_ii_ref"],
            "cas_numbers": list(prohibited["cas_numbers"]),
            "ec_numbers": list(prohibited["ec_numbers"]),
            "aliases": list(prohibited["aliases"]),
            "ban_regulation": prohibited["ban_regulation"],
            "ban_effective_date": prohibited["ban_effective_date"],
            "status": "PROHIBITED_IN_EU_COSMETICS",
        }

    if allergen is not None:
        result["annex_iii_allergen"] = {
            "id": allergen["id"],
            "inci_name": allergen["inci_name"],
            "grouping_label": allergen["group_name"],
            "annex_iii_ref": allergen["annex_iii_ref"],
            "cas_numbers": list(allergen["cas_numbers"]),
            "ec_numbers": list(allergen["ec_numbers"]),
            "aliases": list(allergen["aliases"]),
            "is_original_26": allergen["is_original_26"],
            "is_grouped_entry": allergen["is_grouped_entry"],
            "is_prohibited_legacy": allergen["is_prohibited_legacy"],
            "grouped_constituents": list(allergen["grouped_constituents"]),
            "common_essential_oils": list(allergen["common_essential_oils"]),
            "threshold_leave_on_pct": allergen["threshold_leave_on_pct"],
            "threshold_leave_on_ppm": round(allergen["threshold_leave_on_pct"] * 10000.0, 4),
            "threshold_rinse_off_pct": allergen["threshold_rinse_off_pct"],
            "threshold_rinse_off_ppm": round(allergen["threshold_rinse_off_pct"] * 10000.0, 4),
            "peroxide_limit_mmol_l": allergen.get("peroxide_limit_mmol_l"),
            "summary": allergen["summary"],
            "formulator_tip": allergen["formulator_tip"],
        }

    if oil is not None:
        result["essential_oil_profile"] = {
            "id": oil["id"],
            "name": oil["name"],
            "inci_name": oil["inci_name"],
            "cas_number": oil["cas_number"],
            "constituents": [dict(a) for a in oil["allergens"]],
        }

    result["pif_allergen_declaration_url"] = PIF_DECLARATION_GENERATOR_URL
    result["it_pif_allergen_calculator_url"] = IT_PIF_CALCULATOR_URL
    result["pif_annex_iii_spreadsheet_url"] = PIF_SPREADSHEET_TEMPLATE_URL
    result["cpsr_pif_export_guidance"] = CPSR_PIF_DOSSIER_GUIDANCE
    return result
