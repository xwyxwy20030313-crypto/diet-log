#!/usr/bin/env python3
"""健身饮食单文件 HTML 账本与看板引擎（内置 JSON 数据块，支持 --read / --merge / --xlsx 迁移）。"""
import argparse
import html
import json
import re
from collections import defaultdict
from pathlib import Path

DATA_TAG_RE = re.compile(
    r'<script\s+id="fitness-diet-data"\s+type="application/json">\s*(.*?)\s*</script>',
    re.DOTALL,
)


def _num(val):
    if val in ("", None):
        return 0.0
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def _fmt(val):
    if val in ("", None):
        return "-"
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    return str(val)


def _esc(val):
    return html.escape("" if val is None else str(val))


def read_html_data(html_path):
    """从单文件 HTML 看板中读取内置的 JSON 数据（profile / custom_foods / rows）。"""
    path = Path(html_path).expanduser().resolve()
    if not path.exists():
        return {"ok": True, "path": str(path), "exists": False, "profile": [], "custom_foods": [], "rows": []}
    text = path.read_text(encoding="utf-8")
    m = DATA_TAG_RE.search(text)
    if not m:
        raise ValueError(f"HTML 文件中未找到内置数据块 fitness-diet-data：{path}")
    data = json.loads(m.group(1))
    return {
        "ok": True,
        "path": str(path),
        "exists": True,
        "title": data.get("title") or "健身饮食记录看板",
        "profile": data.get("profile") or [],
        "custom_foods": data.get("custom_foods") or [],
        "rows": data.get("rows") or [],
    }


def merge_data(existing, incoming):
    """增量合并 profile、custom_foods 与 rows，保留历史数据不覆盖丢失。"""
    merged = {
        "title": incoming.get("title") or existing.get("title") or "健身饮食记录看板",
    }

    # 1. 合并 rows（同日期'全天合计'按日期覆盖，其余追加）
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

    # 2. 合并 profile（按记录人字段增量更新）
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

    # 3. 合并 custom_foods（用户专属常吃食物营养成分表，按食物名去重更新）
    old_foods = list(existing.get("custom_foods") or [])
    inc_foods = incoming.get("custom_foods")
    if inc_foods is None:
        merged["custom_foods"] = old_foods
    else:
        food_map = {}
        food_keys = []
        for f in old_foods:
            k = str(f.get("食物") or "").strip()
            if k:
                food_map[k] = dict(f)
                food_keys.append(k)
        for f in inc_foods:
            k = str(f.get("食物") or "").strip()
            if not k:
                continue
            if k in food_map:
                for col, val in f.items():
                    if val not in ("", None):
                        food_map[k][col] = val
            else:
                food_map[k] = dict(f)
                food_keys.append(k)
        merged["custom_foods"] = [food_map[k] for k in food_keys]

    return merged


def _format_food_html(food_text):
    raw = "" if food_text is None else str(food_text).strip()
    if not raw:
        return "-"
    if "|" in raw:
        parts = [p.strip() for p in raw.split("|") if p.strip()]
        lines = []
        for p in parts:
            if ":" in p or "：" in p:
                sep = ":" if ":" in p else "："
                head, rest = p.split(sep, 1)
                lines.append(f"<div class='meal-line'><span class='meal-tag'>{_esc(head.strip())}</span><span>{_esc(rest.strip())}</span></div>")
            else:
                lines.append(f"<div class='meal-line'>{_esc(p)}</div>")
        return "".join(lines)
    return f"<div class='meal-line'>{_esc(raw)}</div>"


def _detect_meals(rows):
    tags = []
    for r in rows:
        meal = str(r.get("餐次") or "").strip()
        food = str(r.get("食物") or "")
        if meal and meal != "全天合计":
            tags.append(meal)
        else:
            for key, label in [("早", "早餐"), ("午", "中餐"), ("下午", "下午加餐"), ("晚", "晚餐")]:
                if (f"{key}:" in food or f"{key}：" in food or f"{key}(" in food) and label not in tags:
                    tags.append(label)
    return " + ".join(tags) if tags else "全天合计"


def _aggregate_daily(rows):
    by_date = defaultdict(list)
    for r in rows:
        d = str(r.get("日期") or "").strip()
        if d:
            by_date[d].append(r)

    daily = []
    for d in sorted(by_date.keys(), reverse=True):
        day_rows = by_date[d]
        meal_summary = _detect_meals(day_rows)
        totals = [r for r in day_rows if str(r.get("餐次") or "").strip() == "全天合计"]
        if totals:
            ref = totals[-1]
            daily.append({
                "日期": d,
                "热量千卡": _num(ref.get("热量千卡")),
                "蛋白质克": _num(ref.get("蛋白质克")),
                "碳水克": _num(ref.get("碳水克")),
                "脂肪克": _num(ref.get("脂肪克")),
                "餐次构成": meal_summary,
            })
        else:
            daily.append({
                "日期": d,
                "热量千卡": round(sum(_num(r.get("热量千卡")) for r in day_rows), 1),
                "蛋白质克": round(sum(_num(r.get("蛋白质克")) for r in day_rows), 1),
                "碳水克": round(sum(_num(r.get("碳水克")) for r in day_rows), 1),
                "脂肪克": round(sum(_num(r.get("脂肪克")) for r in day_rows), 1),
                "餐次构成": meal_summary,
            })
    return daily


def _progress_bar(label, actual, target, unit, color):
    pct = 0.0
    diff_text = "未设目标"
    if target > 0:
        pct = min(100.0, round(actual / target * 100, 1))
        diff = round(target - actual, 1)
        if diff > 0:
            diff_text = f"还差 {_fmt(diff)}{unit}"
        elif diff < 0:
            diff_text = f"超出 {_fmt(abs(diff))}{unit}"
        else:
            diff_text = "刚好达标"
    target_str = f"{_fmt(target)}{unit}" if target > 0 else "未设"
    return f"""
    <div class="stat-card">
      <div class="stat-head">
        <span class="stat-label">{_esc(label)}</span>
        <span class="stat-diff">{_esc(diff_text)}</span>
      </div>
      <div class="stat-nums">
        <strong>{_fmt(round(actual, 1))}{_esc(unit)}</strong>
        <span>/ {_esc(target_str)}</span>
      </div>
      <div class="bar-bg"><div class="bar-fill" style="width:{pct}%;background:{color};"></div></div>
    </div>
    """


def render_html(data, title=None):
    title = title or data.get("title") or "健身饮食记录看板"
    rows = data.get("rows") or []
    profiles = data.get("profile") or []
    custom_foods = data.get("custom_foods") or []
    daily = _aggregate_daily(rows)
    latest = daily[0] if daily else {"日期": "-", "热量千卡": 0, "蛋白质克": 0, "碳水克": 0, "脂肪克": 0}
    prof = profiles[0] if profiles else {}

    t_kcal = _num(prof.get("目标热量"))
    t_pro = _num(prof.get("目标蛋白g"))
    t_carb = _num(prof.get("目标碳水g"))
    t_fat = _num(prof.get("目标脂肪g"))

    bars_html = "".join([
        _progress_bar("热量", latest["热量千卡"], t_kcal, " kcal", "#2563eb"),
        _progress_bar("蛋白质", latest["蛋白质克"], t_pro, " g", "#16a34a"),
        _progress_bar("碳水化合物", latest["碳水克"], t_carb, " g", "#d97706"),
        _progress_bar("脂肪", latest["脂肪克"], t_fat, " g", "#dc2626"),
    ])

    prof_items = []
    for k in ["记录人", "目标方向", "性别", "年龄", "身高cm", "体重kg", "训练频率与时长", "忌口/过敏/素食", "中指第一节cm", "手机长cm", "手机宽cm", "中指全长cm"]:
        v = prof.get(k)
        if v not in ("", None):
            prof_items.append(f"<div class='prof-chip'><span>{_esc(k)}</span><strong>{_esc(v)}</strong></div>")
    prof_html = "".join(prof_items) if prof_items else "<p class='muted'>暂无用户档案数据，可在对话中建档或定标后自动写入。</p>"

    custom_foods_html = ""
    for f in custom_foods:
        custom_foods_html += f"""
        <tr>
          <td><strong>{_esc(f.get('食物'))}</strong></td>
          <td>{_fmt(f.get('蛋白'))} g</td>
          <td>{_fmt(f.get('碳水'))} g</td>
          <td>{_fmt(f.get('脂肪'))} g</td>
          <td>{_fmt(f.get('热量'))} kcal</td>
          <td class="muted">{_esc(f.get('备注'))}</td>
        </tr>
        """
    if not custom_foods_html:
        custom_foods_html = "<tr><td colspan='6' class='muted'>暂无常吃食物标签，拍一张蛋白粉/燕麦营养成分表即可永久存入。</td></tr>"

    daily_rows_html = ""
    for d in daily[:14]:
        daily_rows_html += f"""
        <tr>
          <td><strong>{_esc(d['日期'])}</strong></td>
          <td><span class="meal-summary">{_esc(d['餐次构成'])}</span></td>
          <td><span class="pill kcal">{_fmt(d['热量千卡'])} kcal</span></td>
          <td><span class="pill carb">{_fmt(d['碳水克'])} g</span></td>
          <td><span class="pill pro">{_fmt(d['蛋白质克'])} g</span></td>
          <td><span class="pill fat">{_fmt(d['脂肪克'])} g</span></td>
        </tr>
        """
    if not daily_rows_html:
        daily_rows_html = "<tr><td colspan='6' class='muted'>暂无每日汇总记录</td></tr>"

    detail_rows_html = ""
    for r in reversed(rows):
        detail_rows_html += f"""
        <tr>
          <td>{_esc(r.get('日期'))}</td>
          <td>{_esc(r.get('餐次'))}</td>
          <td class="food-cell">{_format_food_html(r.get('食物'))}</td>
          <td>{_fmt(r.get('分量克'))}</td>
          <td>{_fmt(r.get('碳水克'))}</td>
          <td>{_fmt(r.get('蛋白质克'))}</td>
          <td>{_fmt(r.get('脂肪克'))}</td>
          <td><strong>{_fmt(r.get('热量千卡'))}</strong></td>
        </tr>
        """
    if not detail_rows_html:
        detail_rows_html = "<tr><td colspan='8' class='muted'>暂无饮食明细记录</td></tr>"

    embedded = json.dumps({
        "title": title,
        "profile": profiles,
        "custom_foods": custom_foods,
        "rows": rows,
    }, ensure_ascii=False, indent=2).replace("</script>", "<\\/script>")

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{_esc(title)}</title>
<style>
  :root {{ --bg:#f8fafc; --card:#ffffff; --text:#0f172a; --muted:#64748b; --border:#e2e8f0; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; padding:24px; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--text); }}
  .wrap {{ max-width:1100px; margin:0 auto; display:flex; flex-direction:column; gap:20px; }}
  .header {{ display:flex; justify-content:space-between; align-items:flex-end; flex-wrap:wrap; gap:12px; }}
  .header h1 {{ margin:0; font-size:22px; }}
  .muted {{ color:var(--muted); font-size:13px; }}
  .grid-4 {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:14px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:18px; }}
  .card h2 {{ margin:0 0 14px 0; font-size:16px; }}
  .stat-card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:16px; }}
  .stat-head {{ display:flex; justify-content:space-between; font-size:13px; margin-bottom:8px; }}
  .stat-label {{ color:var(--muted); font-weight:600; }}
  .stat-diff {{ color:#334155; font-weight:500; }}
  .stat-nums {{ font-size:14px; margin-bottom:10px; }}
  .stat-nums strong {{ font-size:22px; margin-right:4px; }}
  .bar-bg {{ height:8px; background:#e2e8f0; border-radius:999px; overflow:hidden; }}
  .bar-fill {{ height:100%; border-radius:999px; transition:width .3s; }}
  .prof-list {{ display:flex; flex-wrap:wrap; gap:10px; }}
  .prof-chip {{ background:#f1f5f9; border-radius:8px; padding:8px 12px; font-size:13px; display:flex; gap:6px; }}
  .prof-chip span {{ color:var(--muted); }}
  .toolbar {{ display:flex; justify-content:space-between; align-items:center; gap:12px; margin-bottom:12px; flex-wrap:wrap; }}
  input[type="search"] {{ padding:8px 12px; border:1px solid var(--border); border-radius:8px; font-size:14px; min-width:240px; }}
  table {{ width:100%; border-collapse:collapse; font-size:14px; }}
  th, td {{ text-align:left; padding:10px 8px; border-bottom:1px solid var(--border); vertical-align:top; }}
  th {{ color:var(--muted); font-weight:600; font-size:13px; }}
  .food-cell {{ max-width:460px; line-height:1.6; }}
  .meal-line {{ margin-bottom:6px; display:flex; align-items:flex-start; gap:6px; }}
  .meal-line:last-child {{ margin-bottom:0; }}
  .meal-tag {{ display:inline-block; background:#eff6ff; color:#1d4ed8; font-weight:600; font-size:12px; padding:2px 7px; border-radius:6px; white-space:nowrap; }}
  .meal-summary {{ color:#334155; font-size:13px; }}
  .pill {{ display:inline-block; padding:3px 8px; border-radius:6px; font-weight:600; font-size:13px; }}
  .pill.kcal {{ background:#eff6ff; color:#1d4ed8; }}
  .pill.carb {{ background:#fffbeb; color:#b45309; }}
  .pill.pro {{ background:#f0fdf4; color:#15803d; }}
  .pill.fat {{ background:#fef2f2; color:#b91c1c; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div>
      <h1>{_esc(title)}</h1>
      <div class="muted">最新记录日期：{_esc(latest['日期'])} ｜ 共 {len(rows)} 条饮食记录 ｜ {len(custom_foods)} 条专属常吃食物</div>
    </div>
  </div>

  <div class="grid-4">{bars_html}</div>

  <div class="card">
    <h2>用户档案与拍照定标</h2>
    <div class="prof-list">{prof_html}</div>
  </div>

  <div class="card">
    <h2>专属常吃食物库（每 100g 实拍标签）</h2>
    <table>
      <thead><tr><th>食物</th><th>蛋白</th><th>碳水</th><th>脂肪</th><th>热量</th><th>称重/使用备注</th></tr></thead>
      <tbody>{custom_foods_html}</tbody>
    </table>
  </div>

  <div class="card">
    <h2>每日摄入汇总（近 14 天 · 按餐次构成）</h2>
    <table>
      <thead><tr><th>日期</th><th>餐次构成</th><th>热量</th><th>碳水</th><th>蛋白质</th><th>脂肪</th></tr></thead>
      <tbody>{daily_rows_html}</tbody>
    </table>
  </div>

  <div class="card">
    <div class="toolbar">
      <h2 style="margin:0;">饮食明细记录（按餐次换行）</h2>
      <input type="search" id="filterInput" placeholder="按日期、餐次或食物关键词筛选..." oninput="filterRows()" />
    </div>
    <table id="detailTable">
      <thead><tr><th>日期</th><th>餐次</th><th>食物</th><th>分量(g)</th><th>碳水(g)</th><th>蛋白(g)</th><th>脂肪(g)</th><th>热量(kcal)</th></tr></thead>
      <tbody>{detail_rows_html}</tbody>
    </table>
  </div>
</div>
<script id="fitness-diet-data" type="application/json">
{embedded}
</script>
<script>
function filterRows() {{
  const q = document.getElementById('filterInput').value.trim().toLowerCase();
  const rows = document.querySelectorAll('#detailTable tbody tr');
  rows.forEach(tr => {{
    tr.style.display = tr.textContent.toLowerCase().includes(q) ? '' : 'none';
  }});
}}
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="健身饮食单文件 HTML 账本与看板（支持 --read / --merge / --xlsx 迁移）")
    parser.add_argument("--read", help="从已有单文件 HTML 看板读取内置 JSON 数据")
    parser.add_argument("--input", help="输入 JSON 路径（含 rows / profile / custom_foods）")
    parser.add_argument("--xlsx", help="一次性从旧版 Excel (.xlsx) 迁移导入")
    parser.add_argument("--output", help="输出单文件 HTML 路径")
    parser.add_argument("--merge", action="store_true", help="与已有 HTML 文件中的数据增量合并")
    parser.add_argument("--title", default=None, help="网页标题")
    args = parser.parse_args()

    if args.read:
        print(json.dumps(read_html_data(args.read), ensure_ascii=False))
        return

    if args.xlsx:
        from build_diet_xlsx import read_existing
        xlsx_path = Path(args.xlsx).expanduser().resolve()
        incoming = read_existing(xlsx_path)
        out_path = Path(args.output).expanduser().resolve() if args.output else xlsx_path.with_name(f"{xlsx_path.stem}_看板.html")
    elif args.input:
        json_path = Path(args.input).expanduser().resolve()
        incoming = json.loads(json_path.read_text(encoding="utf-8"))
        out_path = Path(args.output).expanduser().resolve() if args.output else json_path.with_name(f"{json_path.stem}_看板.html")
    else:
        raise SystemExit("必须提供 --read、--input 或 --xlsx 之一")

    if args.merge and out_path.exists():
        existing = read_html_data(out_path)
        data = merge_data(existing, incoming)
    else:
        data = incoming

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_html(data, title=args.title), encoding="utf-8")
    print(json.dumps({
        "ok": True,
        "output": str(out_path),
        "rows": len(data.get("rows") or []),
        "profiles": len(data.get("profile") or []),
        "custom_foods": len(data.get("custom_foods") or []),
        "merged": bool(args.merge),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
