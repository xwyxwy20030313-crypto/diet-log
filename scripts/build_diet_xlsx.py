#!/usr/bin/env python3
"""健身饮食记录表｜三大营养素 —— 生成可直接填写的 Excel 表格。"""
import argparse
import sys
from pathlib import Path
from _workbook import emit, load, number, read_xlsx, text, write_xlsx

SHEET = "饮食记录"
COLS = ['日期', '餐次', '食物', '分量克', '蛋白质克', '碳水克', '脂肪克', '热量千卡']
NUMERIC = ['分量克', '蛋白质克', '碳水克', '脂肪克', '热量千卡']
FORMULA = "热量 ≈ 蛋白质×4 + 碳水×4 + 脂肪×9；本表只做计划与记录，不替代医生或注册营养师的专业判断"
PROFILE_COLS = ['记录人', '性别', '年龄', '身高cm', '体重kg', '目标方向', '日常活动量', '训练频率与时长', '体质倾向', '烹饪条件', '忌口/过敏/素食', '体检数据', '中指第一节cm', '手机长cm', '手机宽cm', '中指全长cm', '定标日期', '目标热量', '目标蛋白g', '目标碳水g', '目标脂肪g', '建档日期', '最后更新', '状态']


def _rows_from_sheet(raw_rows, expected_cols, numeric_cols=()):
    if not raw_rows or len(raw_rows) < 2:
        return []
    header = [str(h).strip() for h in raw_rows[0]]
    out = []
    for row in raw_rows[1:]:
        if not any(str(v).strip() for v in row):
            continue
        item = {}
        for idx, col in enumerate(header):
            if col not in expected_cols:
                continue
            val = row[idx] if idx < len(row) else ""
            if col in numeric_cols:
                if val in ("", None):
                    item[col] = None
                elif isinstance(val, (int, float)) and not isinstance(val, bool):
                    item[col] = val
                else:
                    try:
                        num = float(str(val).strip())
                        item[col] = int(num) if num.is_integer() else num
                    except ValueError:
                        item[col] = str(val).strip()
            else:
                item[col] = "" if val is None else str(val).strip()
        if any(v not in ("", None) for v in item.values()):
            out.append(item)
    return out


def read_existing(path):
    sheets = read_xlsx(path)
    rows = _rows_from_sheet(sheets.get(SHEET, []), COLS, NUMERIC)
    profile = _rows_from_sheet(sheets.get("用户档案", []), PROFILE_COLS, ())
    return {"ok": True, "path": str(path), "rows": rows, "profile": profile}


def merge_data(existing, incoming):
    merged = dict(incoming)
    old_rows = list(existing.get("rows") or [])
    new_rows = list(incoming.get("rows") or [])
    by_day_total = {}
    for idx, r in enumerate(old_rows):
        if r.get("餐次") == "全天合计" and r.get("日期"):
            by_day_total[r["日期"]] = idx
    for r in new_rows:
        if r.get("餐次") == "全天合计" and r.get("日期") in by_day_total:
            old_rows[by_day_total[r["日期"]]] = r
        else:
            if r.get("餐次") == "全天合计" and r.get("日期"):
                by_day_total[r["日期"]] = len(old_rows)
            old_rows.append(r)
    merged["rows"] = old_rows

    old_profiles = list(existing.get("profile") or [])
    inc_profiles = incoming.get("profile")
    if inc_profiles is None:
        merged["profile"] = old_profiles
    else:
        prof_map = {}
        ordered_keys = []
        for p in old_profiles:
            k = str(p.get("记录人") or "").strip()
            if k:
                prof_map[k] = dict(p)
                ordered_keys.append(k)
        for p in inc_profiles:
            k = str(p.get("记录人") or "").strip()
            if not k:
                continue
            if k in prof_map:
                for col, val in p.items():
                    if val not in ("", None):
                        prof_map[k][col] = val
            else:
                prof_map[k] = dict(p)
                ordered_keys.append(k)
        merged["profile"] = [prof_map[k] for k in ordered_keys]
    return merged


def run(data):
    errors = []
    rows = data.get("rows")
    if not isinstance(rows, list):
        raise ValueError("rows 必须是数组（可以为空，空表示只要空白模板）")
    body, pending = [], []
    for index, item in enumerate(rows, 1):
        if not isinstance(item, dict):
            errors.append("rows[%d] 必须是对象" % index)
            continue
        line, missing = [], []
        for col in COLS:
            raw = item.get(col)
            if col in NUMERIC:
                value = number(raw, "rows[%d].%s" % (index, col), errors)
                if value is None:
                    missing.append(col)
                line.append("" if value is None else value)
            else:
                value = text(raw)
                if not value:
                    missing.append(col)
                line.append(value)
        body.append(line)
        if missing:
            pending.append([str(index), "、".join(missing), "补齐后本行才可用于统计"])
    prof_list = data.get("profile")
    prof_rows = []
    if prof_list is not None:
        if not isinstance(prof_list, list):
            raise ValueError("profile 必须是数组")
        for index, item in enumerate(prof_list, 1):
            if not isinstance(item, dict):
                errors.append("profile[%d] 必须是对象" % index)
                continue
            prof_rows.append([text(item.get(col)) for col in PROFILE_COLS])
    if errors:
        raise ValueError("；".join(errors))
    title = text(data.get("workbench_title")) or SHEET
    owner = text(data.get("owner")) or ""
    overview = [
        ["项目", "内容"],
        ["表格名称", title],
        ["主表", SHEET],
        ["字段数", len(COLS)],
        ["已填写行数", len(body)],
        ["维护人", owner],
        ["口径", FORMULA],
        ["边界", "本表只按用户填写的字段生成，不联网取数、不替用户推断、不替用户决定"],
    ]
    main = [COLS] + (body if body else [["" for _ in COLS]])
    guide = [
        ["主题", "说明"],
        ["怎么用", "直接在「%s」表往下填；公式列的口径见下一行，按口径自行在 Excel 里拉公式" % SHEET],
        ["公式口径", FORMULA],
        ["留空规则", "没有的数据留空，不要填 0 或估算值，否则统计会被污染"],
        ["扩展", "需要增列时在表尾追加，不要插在中间，避免已有公式错位"],
    ]
    sheets = [
        ("概览", overview, [18, 72]),
        (SHEET, main, [16] * len(COLS)),
        ("用户档案", [PROFILE_COLS] + (prof_rows or [["" for _ in PROFILE_COLS]]), [14] * len(PROFILE_COLS)),
        ("待补齐", [["行号", "缺失字段", "说明"]] + (pending or [["-", "无", "当前行均已填齐或为空白模板"]]), [10, 40, 40]),
        ("使用说明", guide, [16, 88]),
    ]
    return sheets, {"rows": len(body), "columns": len(COLS), "pending": len(pending), "profile": len(prof_rows)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--read", help="读取已有 xlsx 的饮食记录与用户档案并输出 JSON")
    parser.add_argument("--input", help="输入 JSON 文件路径")
    parser.add_argument("--output", help="输出 xlsx 文件路径")
    parser.add_argument("--merge", action="store_true", help="若输出 xlsx 已存在，则先读取并增量合并历史行与用户档案")
    args = parser.parse_args()
    if args.read:
        try:
            emit(read_existing(args.read))
        except Exception as exc:
            sys.stderr.write(str(exc) + "\n")
            return 1
        return 0
    if not args.input or not args.output:
        sys.stderr.write("写入模式必须同时提供 --input 和 --output（读取模式使用 --read）\n")
        return 1
    try:
        data = load(args.input)
        if args.merge and Path(args.output).exists():
            data = merge_data(read_existing(args.output), data)
        sheets, summary = run(data)
        write_xlsx(args.output, sheets)
    except Exception as exc:
        sys.stderr.write(str(exc) + "\n")
        return 1
    summary["ok"] = True
    summary["output"] = args.output
    summary["merged"] = bool(args.merge)
    emit(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
