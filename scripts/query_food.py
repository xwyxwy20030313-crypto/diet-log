#!/usr/bin/env python3
"""本地食物成分表查表工具（基于 data/food_composition_full.csv，纯标准库零依赖）。

用法：
  1) 按食物名查表（三级裁决：精确名 -> 别名 -> 包含匹配，自动标注同名多条）：
     python3 scripts/query_food.py --name 鸡胸脯肉 --limit 5
  2) 按微量元素/营养素排食物榜（自动剔除缺值行，绝不把未检测当 0）：
     python3 scripts/query_food.py --top-nutrient Mg --limit 10
     python3 scripts/query_food.py --top-nutrient 铁 --category 畜肉 --limit 10
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "food_composition_full.csv"

NUTRIENT_ALIASES = {
    "镁": "Mg",
    "mg": "Mg",
    "锌": "Zn",
    "zn": "Zn",
    "铁": "Fe",
    "fe": "Fe",
    "钙": "Ca",
    "ca": "Ca",
    "硒": "Se",
    "se": "Se",
    "钾": "K",
    "k": "K",
    "钠": "Na",
    "na": "Na",
    "铜": "Cu",
    "cu": "Cu",
    "磷": "P",
    "p": "P",
    "维c": "vitaminC",
    "维生素c": "vitaminC",
    "vitaminc": "vitaminC",
    "vc": "vitaminC",
    "b1": "thiamin",
    "维b1": "thiamin",
    "维生素b1": "thiamin",
    "thiamin": "thiamin",
    "b2": "riboflavin",
    "维b2": "riboflavin",
    "维生素b2": "riboflavin",
    "riboflavin": "riboflavin",
    "蛋白": "protein",
    "蛋白质": "protein",
    "protein": "protein",
    "碳水": "CHO",
    "cho": "CHO",
    "脂肪": "fat",
    "fat": "fat",
    "热量": "energyKCal",
    "energykcal": "energyKCal",
    "膳食纤维": "dietaryFiber",
    "纤维": "dietaryFiber",
    "dietaryfiber": "dietaryFiber",
}

SYNONYMS = {
    "鸡胸肉": "鸡胸脯肉",
    "土豆": "马铃薯",
    "西红柿": "番茄",
    "红薯": "甘薯",
    "地瓜": "甘薯",
}

BRACKET_RE = re.compile(r"[［\[]([^］\]]+)[］\]]")
CORE_FIELDS = [
    "foodCode", "foodName", "category", "edible",
    "energyKCal", "protein", "fat", "CHO", "dietaryFiber",
    "Ca", "Mg", "Fe", "Zn", "Se", "Na", "K", "thiamin", "vitaminC", "remark",
]


def load_rows(csv_path):
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def parse_float(val):
    if val is None:
        return None
    s = str(val).strip()
    if not s or s in ("—", "-", "--", "Tr", "tr", "N", "n", "…"):
        return None
    try:
        return float(s)
    except ValueError:
        return None


def extract_aliases(food_name):
    aliases = []
    for m in BRACKET_RE.finditer(food_name):
        parts = re.split(r"[、,，/；;]", m.group(1))
        aliases.extend(p.strip() for p in parts if p.strip())
    return aliases


def has_extra_suffix(food_name):
    return ("（" in food_name) or ("(" in food_name) or ("［" in food_name) or ("[" in food_name)


def sort_key(row):
    name = row.get("foodName", "")
    edible = parse_float(row.get("edible"))
    edible_rank = 0 if edible == 100.0 else 1
    suffix_rank = 0 if not has_extra_suffix(name) else 1
    rep_rank = 0 if "代表值" in name else 1
    return (edible_rank, suffix_rank, rep_rank, len(name), name)


def compact(row):
    return {k: row.get(k, "") for k in CORE_FIELDS if row.get(k, "") not in ("", None)}


def query_by_name(rows, query, limit):
    q = query.strip()
    tried = [q]
    if q in SYNONYMS and SYNONYMS[q] not in tried:
        tried.append(SYNONYMS[q])

    for term in tried:
        exact = [r for r in rows if r.get("foodName", "").strip() == term]
        if exact:
            exact.sort(key=sort_key)
            dup = len(exact) > 1
            return {
                "ok": True,
                "query": q,
                "matched_term": term,
                "match_level": "exact",
                "total_hits": len(exact),
                "duplicate_name_warning": dup,
                "note": "表内有多条同名，已按可食部100+无多余后缀排序，必要时向用户说明取的是代表值" if dup else "",
                "results": [compact(r) for r in exact[:limit]],
            }

        alias_hits = [r for r in rows if term in extract_aliases(r.get("foodName", ""))]
        if alias_hits:
            alias_hits.sort(key=sort_key)
            return {
                "ok": True,
                "query": q,
                "matched_term": term,
                "match_level": "alias",
                "total_hits": len(alias_hits),
                "duplicate_name_warning": False,
                "note": "",
                "results": [compact(r) for r in alias_hits[:limit]],
            }

        contains = [r for r in rows if term in r.get("foodName", "")]
        if contains:
            contains.sort(key=sort_key)
            return {
                "ok": True,
                "query": q,
                "matched_term": term,
                "match_level": "contains",
                "total_hits": len(contains),
                "duplicate_name_warning": False,
                "note": "包含匹配结果，务必核对名称是否为同一种食物，存疑需回问用户",
                "results": [compact(r) for r in contains[:limit]],
            }

    return {
        "ok": True,
        "query": q,
        "matched_term": "",
        "match_level": "none",
        "total_hits": 0,
        "duplicate_name_warning": False,
        "note": "未在成分表中命中，请换同义词、向用户要标签图或按规则估算",
        "results": [],
    }


def query_top_nutrient(rows, nutrient_input, category_filter, limit):
    key = NUTRIENT_ALIASES.get(nutrient_input.strip().lower(), nutrient_input.strip())
    if not rows or key not in rows[0]:
        raise ValueError("未知营养素列：%s" % nutrient_input)
    valid = []
    missing_count = 0
    for r in rows:
        if category_filter and category_filter not in r.get("category", ""):
            continue
        val = parse_float(r.get(key))
        if val is None:
            missing_count += 1
            continue
        valid.append((val, r))
    valid.sort(key=lambda pair: (-pair[0], sort_key(pair[1])))
    out_rows = []
    for val, r in valid[:limit]:
        item = compact(r)
        item["ranked_nutrient"] = key
        item["ranked_value"] = val
        out_rows.append(item)
    return {
        "ok": True,
        "nutrient": key,
        "category_filter": category_filter or "",
        "valid_count": len(valid),
        "excluded_missing_count": missing_count,
        "disclaimer": "本榜仅含已检测项，未列出的食物≠不含该元素",
        "results": out_rows,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", help="按食物名查表")
    parser.add_argument("--top-nutrient", help="按微量元素/营养素列名（支持中文如 镁/铁/锌/钙/硒）排食物榜")
    parser.add_argument("--category", default="", help="配合 --top-nutrient 按分类关键词筛选")
    parser.add_argument("--limit", type=int, default=5, help="返回条数上限（默认 5）")
    parser.add_argument("--csv", default=str(DATA_PATH), help="成分表 CSV 路径")
    args = parser.parse_args()

    if not args.name and not args.top_nutrient:
        sys.stderr.write("请提供 --name 或 --top-nutrient\n")
        return 1
    try:
        rows = load_rows(args.csv)
        if args.name:
            res = query_by_name(rows, args.name, args.limit)
        else:
            res = query_top_nutrient(rows, args.top_nutrient, args.category, args.limit)
    except Exception as exc:
        sys.stderr.write(str(exc) + "\n")
        return 1
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
