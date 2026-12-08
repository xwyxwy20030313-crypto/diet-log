#!/usr/bin/env python3
"""健身饮食前后端分离引擎（方案 B：独立 diet_data.js 数据库 + 极简高级风/运动风双主题 HTML 前端）。"""
import argparse
import html
import json
import re
from pathlib import Path

LEGACY_HTML_RE = re.compile(
    r'<script\s+id="fitness-diet-data"\s+type="application/json">\s*(.*?)\s*</script>',
    re.DOTALL,
)
DATA_JS_RE = re.compile(r'window\.DIET_DATA\s*=\s*(\{.*\})\s*;?\s*$', re.DOTALL)


def _normalize_store(data, path=""):
    return {
        "ok": True,
        "path": str(path),
        "exists": True,
        "title": data.get("title") or "健身饮食数据分析",
        "profile": data.get("profile") or [],
        "custom_foods": data.get("custom_foods") or [],
        "rows": data.get("rows") or [],
    }


def read_store(store_path):
    """从 diet_data.js、.json 或旧版单文件 .html 中读取数据。"""
    path = Path(store_path).expanduser().resolve()
    if not path.exists():
        return {"ok": True, "path": str(path), "exists": False, "title": "健身饮食数据分析", "profile": [], "custom_foods": [], "rows": []}

    raw = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".json":
        return _normalize_store(json.loads(raw), path)
    if suffix == ".js":
        m = DATA_JS_RE.search(raw)
        if not m:
            raise ValueError(f"JS 数据文件中未找到 window.DIET_DATA：{path}")
        return _normalize_store(json.loads(m.group(1)), path)

    m = LEGACY_HTML_RE.search(raw)
    if m:
        return _normalize_store(json.loads(m.group(1)), path)
    raise ValueError(f"无法识别的数据文件格式或未找到内置数据块：{path}")


def write_data_js(data_path, data):
    """将标准化数据写入独立的 diet_data.js（修改后浏览器直接刷新 HTML 即可生效）。"""
    payload = {
        "title": data.get("title") or "健身饮食数据分析",
        "profile": data.get("profile") or [],
        "custom_foods": data.get("custom_foods") or [],
        "rows": data.get("rows") or [],
    }
    content = (
        "// 健身饮食独立数据库（方案 B：直接修改本文件，刷新 HTML 看板即可生效）\n"
        f"window.DIET_DATA = {json.dumps(payload, ensure_ascii=False, indent=2)};\n"
    )
    data_path.parent.mkdir(parents=True, exist_ok=True)
    data_path.write_text(content, encoding="utf-8")
    return payload


def merge_data(existing, incoming):
    """增量合并 rows、profile 与 custom_foods，保留历史数据不覆盖丢失。"""
    merged = {
        "title": incoming.get("title") or existing.get("title") or "健身饮食数据分析",
    }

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
        prof_map, ordered_keys = {}, []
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

    old_foods = list(existing.get("custom_foods") or [])
    inc_foods = incoming.get("custom_foods")
    if inc_foods is None:
        merged["custom_foods"] = old_foods
    else:
        food_map, food_keys = {}, []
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


MINIMAL_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__</title>
<style>
  :root {
    --bg: #F2F2F7;
    --card: #FFFFFF;
    --card-soft: #F9F9FB;
    --text: #1C1C1E;
    --text-2: #636366;
    --text-3: #8E8E93;
    --sep: rgba(60, 60, 67, 0.12);
    --red: #FF3B30;
    --green: #34C759;
    --orange: #FF9500;
    --blue: #007AFF;
    --purple: #AF52DE;
    --shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
    --radius: 18px;
  }
  [data-theme="dark"] {
    --bg: #000000;
    --card: #1C1C1E;
    --card-soft: #2C2C2E;
    --text: #F2F2F7;
    --text-2: #AEAEB2;
    --text-3: #8E8E93;
    --sep: rgba(255, 255, 255, 0.12);
    --shadow: 0 4px 18px rgba(0, 0, 0, 0.35);
  }
  * { box-sizing: border-box; -webkit-font-smoothing: antialiased; }
  body {
    margin: 0;
    padding: 28px 20px 60px;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "PingFang SC", sans-serif;
    background: var(--bg);
    color: var(--text);
    transition: background .25s, color .25s;
  }
  .container { max-width: 1060px; margin: 0 auto; display: flex; flex-direction: column; gap: 18px; }
  .topbar { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
  .title-group h1 { margin: 0; font-size: 28px; font-weight: 700; letter-spacing: -0.5px; }
  .title-group .sub { margin-top: 4px; font-size: 13px; color: var(--text-3); }
  .actions { display: flex; align-items: center; gap: 10px; }
  .btn {
    border: none; background: var(--card); color: var(--text);
    padding: 8px 14px; border-radius: 999px; font-size: 13px; font-weight: 600;
    cursor: pointer; box-shadow: var(--shadow); border: 1px solid var(--sep);
    transition: transform .12s, opacity .15s;
  }
  .btn:hover { opacity: 0.85; }
  .btn:active { transform: scale(0.97); }
  .btn.primary { background: var(--blue); color: #fff; border-color: transparent; }
  .date-strip { display: flex; gap: 8px; overflow-x: auto; padding: 4px 2px; }
  .date-pill {
    flex: 0 0 auto; padding: 8px 16px; border-radius: 999px;
    background: var(--card); color: var(--text-2); border: 1px solid var(--sep);
    font-size: 13px; font-weight: 600; cursor: pointer; transition: all .18s;
  }
  .date-pill.active { background: var(--text); color: var(--card); border-color: transparent; }
  .hero-grid { display: grid; grid-template-columns: 340px 1fr; gap: 16px; }
  @media (max-width: 820px) { .hero-grid { grid-template-columns: 1fr; } }
  .card {
    background: var(--card); border-radius: var(--radius); padding: 20px;
    box-shadow: var(--shadow); border: 1px solid var(--sep);
  }
  .card-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
  .card-title { font-size: 15px; font-weight: 700; letter-spacing: -0.2px; }
  .card-meta { font-size: 12px; color: var(--text-3); }
  .ring-wrap { display: flex; align-items: center; gap: 18px; }
  .ring-svg { width: 132px; height: 132px; flex-shrink: 0; }
  .ring-legend { display: flex; flex-direction: column; gap: 10px; flex: 1; }
  .legend-item { display: flex; flex-direction: column; gap: 2px; }
  .legend-top { display: flex; justify-content: space-between; font-size: 12px; color: var(--text-2); font-weight: 600; }
  .legend-val { font-size: 16px; font-weight: 700; letter-spacing: -0.3px; }
  .dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
  .macro-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
  .macro-box { background: var(--card-soft); border-radius: 14px; padding: 14px; display: flex; flex-direction: column; gap: 6px; }
  .macro-head { display: flex; justify-content: space-between; font-size: 12px; font-weight: 600; color: var(--text-2); }
  .macro-num { font-size: 22px; font-weight: 700; letter-spacing: -0.5px; }
  .macro-num span { font-size: 12px; font-weight: 500; color: var(--text-3); margin-left: 4px; }
  .bar-track { height: 7px; background: var(--sep); border-radius: 999px; overflow: hidden; }
  .bar-fill { height: 100%; border-radius: 999px; transition: width .35s cubic-bezier(.22,1,.36,1); }
  .chart-wrap { width: 100%; height: 190px; position: relative; }
  .chart-svg { width: 100%; height: 100%; overflow: visible; }
  .segmented { display: inline-flex; background: var(--sep); padding: 3px; border-radius: 10px; gap: 2px; }
  .seg-btn {
    border: none; background: transparent; color: var(--text-2);
    padding: 6px 14px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer; transition: all .18s;
  }
  .seg-btn.active { background: var(--card); color: var(--text); box-shadow: 0 1px 4px rgba(0,0,0,0.08); }
  .meal-list { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }
  .meal-card {
    background: var(--card-soft); border-radius: 14px; padding: 14px 16px;
    border-left: 4px solid var(--blue); display: flex; flex-direction: column; gap: 6px;
  }
  .meal-card.breakfast { border-left-color: var(--orange); }
  .meal-card.lunch { border-left-color: var(--green); }
  .meal-card.snack { border-left-color: var(--purple); }
  .meal-card.dinner { border-left-color: var(--red); }
  .meal-badge { font-size: 12px; font-weight: 700; color: var(--text-2); }
  .meal-content { font-size: 14px; line-height: 1.55; color: var(--text); }
  .chip-list { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { background: var(--card-soft); border-radius: 10px; padding: 8px 12px; font-size: 13px; display: flex; gap: 6px; border: 1px solid var(--sep); }
  .chip span { color: var(--text-3); }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--sep); vertical-align: top; }
  th { color: var(--text-3); font-weight: 600; }
  .tab-panel { display: none; }
  .tab-panel.active { display: block; }
  .search-input {
    width: 100%; max-width: 280px; padding: 8px 12px; border-radius: 10px;
    border: 1px solid var(--sep); background: var(--card-soft); color: var(--text); font-size: 13px;
  }
  .modal-mask {
    display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.45);
    backdrop-filter: blur(6px); align-items: center; justify-content: center; z-index: 99;
  }
  .modal-mask.open { display: flex; }
  .modal {
    background: var(--card); border-radius: 20px; padding: 22px; width: 92%; max-width: 460px;
    box-shadow: 0 20px 50px rgba(0,0,0,0.25); display: flex; flex-direction: column; gap: 12px;
  }
  .modal h3 { margin: 0; font-size: 17px; }
  .form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  .field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--text-2); }
  .field input, .field textarea {
    padding: 8px 10px; border-radius: 10px; border: 1px solid var(--sep);
    background: var(--card-soft); color: var(--text); font-size: 13px; font-family: inherit;
  }
  .modal-footer { display: flex; justify-content: flex-end; gap: 8px; margin-top: 6px; }
</style>
</head>
<body>
<div class="container">
  <div class="topbar">
    <div class="title-group">
      <h1 id="pageTitle">饮食与健身数据分析</h1>
      <div class="sub" id="pageSub">独立数据文件 __DATA_FILE__ · 改完数据刷新即生效</div>
    </div>
    <div class="actions">
      <button class="btn" onclick="openModal()">+ 记一笔</button>
      <button class="btn primary" onclick="downloadDataJs()">保存 __DATA_FILE__</button>
      <button class="btn" id="themeBtn" onclick="toggleTheme()">深色模式</button>
    </div>
  </div>
  <div class="date-strip" id="dateStrip"></div>
  <div class="hero-grid">
    <div class="card">
      <div class="card-header">
        <span class="card-title">当日营养圆环</span>
        <span class="card-meta" id="ringDateLabel">-</span>
      </div>
      <div class="ring-wrap">
        <svg class="ring-svg" viewBox="0 0 140 140" id="activityRings"></svg>
        <div class="ring-legend" id="ringLegend"></div>
      </div>
    </div>
    <div class="card">
      <div class="card-header">
        <span class="card-title">四大营养素目标达成</span>
        <span class="card-meta" id="macroRatioLabel">碳蛋脂供能比</span>
      </div>
      <div class="macro-grid" id="macroGrid"></div>
    </div>
  </div>
  <div class="card">
    <div class="card-header">
      <span class="card-title">近期热量摄入趋势</span>
      <span class="card-meta" id="trendHint">点击柱子可切换对应日期</span>
    </div>
    <div class="chart-wrap">
      <svg class="chart-svg" id="trendChart"></svg>
    </div>
  </div>
  <div class="card">
    <div class="card-header" style="flex-wrap:wrap;gap:10px;">
      <div class="segmented" id="segCtrl">
        <button class="seg-btn active" onclick="switchTab('meals', this)">当日餐次卡片</button>
        <button class="seg-btn" onclick="switchTab('foods', this)">专属常吃食物库</button>
        <button class="seg-btn" onclick="switchTab('profile', this)">个人档案与定标</button>
        <button class="seg-btn" onclick="switchTab('history', this)">全部历史明细</button>
      </div>
      <input class="search-input" id="historySearch" placeholder="搜索历史日期或食物..." oninput="renderHistory()" style="display:none;" />
    </div>
    <div class="tab-panel active" id="panel-meals"><div class="meal-list" id="mealCards"></div></div>
    <div class="tab-panel" id="panel-foods">
      <table>
        <thead><tr><th>食物</th><th>蛋白/100g</th><th>碳水/100g</th><th>脂肪/100g</th><th>热量/100g</th><th>称重与使用备注</th></tr></thead>
        <tbody id="foodsTbody"></tbody>
      </table>
    </div>
    <div class="tab-panel" id="panel-profile"><div class="chip-list" id="profileChips"></div></div>
    <div class="tab-panel" id="panel-history">
      <table>
        <thead><tr><th>日期</th><th>餐次</th><th>食物明细</th><th>碳水(g)</th><th>蛋白(g)</th><th>脂肪(g)</th><th>热量(kcal)</th></tr></thead>
        <tbody id="historyTbody"></tbody>
      </table>
    </div>
  </div>
</div>
<div class="modal-mask" id="addModal">
  <div class="modal">
    <h3>新增一条饮食记录</h3>
    <div class="form-row">
      <label class="field">日期<input type="date" id="fDate" /></label>
      <label class="field">餐次<input type="text" id="fMeal" value="全天合计" /></label>
    </div>
    <label class="field">食物明细（不同餐次用 | 分隔，如 早:... | 午:... | 晚:...）<textarea id="fFood" rows="3"></textarea></label>
    <div class="form-row">
      <label class="field">热量 (kcal)<input type="number" id="fKcal" step="0.1" /></label>
      <label class="field">分量 (g)<input type="number" id="fWeight" step="0.1" /></label>
    </div>
    <div class="form-row">
      <label class="field">蛋白质 (g)<input type="number" id="fPro" step="0.1" /></label>
      <label class="field">碳水 (g)<input type="number" id="fCarb" step="0.1" /></label>
    </div>
    <div class="form-row">
      <label class="field">脂肪 (g)<input type="number" id="fFat" step="0.1" /></label>
      <div></div>
    </div>
    <div class="modal-footer">
      <button class="btn" onclick="closeModal()">取消</button>
      <button class="btn primary" onclick="submitRecord()">添加到看板</button>
    </div>
  </div>
</div>
<script src="./__DATA_FILE__"></script>
<script>
const DATA = window.DIET_DATA || { title: "健身饮食数据分析", profile: [], custom_foods: [], rows: [] };
const DATA_FILENAME = "__DATA_FILE__";
let dailyList = [];
let selectedDate = null;

const num = v => { const n = parseFloat(v); return isNaN(n) ? 0 : n; };
const fmt = v => (v === null || v === undefined || v === "") ? "-" : (Number.isInteger(Number(v)) ? String(Number(v)) : Number(v).toFixed(1));
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function aggregateDaily() {
  const byDate = {};
  (DATA.rows || []).forEach(r => {
    const d = (r["日期"] || "").trim();
    if (!d) return;
    if (!byDate[d]) byDate[d] = [];
    byDate[d].push(r);
  });
  dailyList = Object.keys(byDate).sort().reverse().map(d => {
    const list = byDate[d];
    const totals = list.filter(r => (r["餐次"] || "").trim() === "全天合计");
    const ref = totals.length ? totals[totals.length - 1] : null;
    return {
      date: d, rows: list,
      kcal: ref ? num(ref["热量千卡"]) : list.reduce((a, b) => a + num(b["热量千卡"]), 0),
      pro: ref ? num(ref["蛋白质克"]) : list.reduce((a, b) => a + num(b["蛋白质克"]), 0),
      carb: ref ? num(ref["碳水克"]) : list.reduce((a, b) => a + num(b["碳水克"]), 0),
      fat: ref ? num(ref["脂肪克"]) : list.reduce((a, b) => a + num(b["脂肪克"]), 0),
    };
  });
  if (!selectedDate || !dailyList.some(x => x.date === selectedDate)) {
    selectedDate = dailyList.length ? dailyList[0].date : null;
  }
}

function getProfile() { return (DATA.profile && DATA.profile[0]) || {}; }

function renderDateStrip() {
  const el = document.getElementById("dateStrip");
  if (!dailyList.length) { el.innerHTML = "<span class='card-meta'>暂无日期记录</span>"; return; }
  el.innerHTML = dailyList.map(d => `<button class="date-pill ${d.date === selectedDate ? 'active' : ''}" onclick="selectDate('${d.date}')">${esc(d.date)}</button>`).join("");
}

function renderRingsAndMacros() {
  const prof = getProfile();
  const cur = dailyList.find(d => d.date === selectedDate) || { date: "-", kcal: 0, pro: 0, carb: 0, fat: 0, rows: [] };
  document.getElementById("ringDateLabel").textContent = cur.date;
  const tKcal = num(prof["目标热量"]), tPro = num(prof["目标蛋白g"]), tCarb = num(prof["目标碳水g"]), tFat = num(prof["目标脂肪g"]);
  const rings = [
    { label: "热量", val: cur.kcal, target: tKcal, unit: "kcal", color: "var(--red)", r: 58 },
    { label: "蛋白质", val: cur.pro, target: tPro, unit: "g", color: "var(--green)", r: 44 },
    { label: "碳水", val: cur.carb, target: tCarb, unit: "g", color: "var(--orange)", r: 30 },
  ];
  document.getElementById("activityRings").innerHTML = rings.map(item => {
    const c = 2 * Math.PI * item.r, pct = item.target > 0 ? Math.min(1, item.val / item.target) : 0, offset = c * (1 - pct);
    return `<circle cx="70" cy="70" r="${item.r}" fill="none" stroke="var(--sep)" stroke-width="10" />
      <circle cx="70" cy="70" r="${item.r}" fill="none" stroke="${item.color}" stroke-width="10" stroke-linecap="round" stroke-dasharray="${c.toFixed(1)}" stroke-dashoffset="${offset.toFixed(1)}" transform="rotate(-90 70 70)" />`;
  }).join("");
  document.getElementById("ringLegend").innerHTML = rings.map(item => {
    const pct = item.target > 0 ? Math.round(item.val / item.target * 100) : 0;
    return `<div class="legend-item"><div class="legend-top"><span><i class="dot" style="background:${item.color}"></i>${item.label}</span><span>${pct}%</span></div><div class="legend-val">${fmt(item.val)} <span style="font-size:12px;font-weight:500;color:var(--text-3)">/ ${item.target > 0 ? fmt(item.target) : '-'}${item.unit}</span></div></div>`;
  }).join("");
  const ePro = cur.pro * 4, eCarb = cur.carb * 4, eFat = cur.fat * 9, eSum = ePro + eCarb + eFat;
  document.getElementById("macroRatioLabel").textContent = eSum > 0 ? `供能比：碳 ${Math.round(eCarb/eSum*100)}% · 蛋 ${Math.round(ePro/eSum*100)}% · 脂 ${Math.round(eFat/eSum*100)}%` : "碳蛋脂供能比";
  const cards = [
    { name: "总热量", val: cur.kcal, target: tKcal, unit: "kcal", color: "var(--red)" },
    { name: "蛋白质", val: cur.pro, target: tPro, unit: "g", color: "var(--green)" },
    { name: "碳水化合物", val: cur.carb, target: tCarb, unit: "g", color: "var(--orange)" },
    { name: "脂肪", val: cur.fat, target: tFat, unit: "g", color: "var(--blue)" },
  ];
  document.getElementById("macroGrid").innerHTML = cards.map(c => {
    const pct = c.target > 0 ? Math.min(100, (c.val / c.target) * 100) : 0, diff = c.target > 0 ? (c.target - c.val) : null;
    const diffStr = diff === null ? "未设目标" : (diff > 0 ? `还差 ${fmt(diff)}${c.unit}` : (diff < 0 ? `超出 ${fmt(Math.abs(diff))}${c.unit}` : "刚好达标"));
    return `<div class="macro-box"><div class="macro-head"><span>${c.name}</span><span>${diffStr}</span></div><div class="macro-num">${fmt(c.val)}<span>/ ${c.target > 0 ? fmt(c.target) : '-'}${c.unit}</span></div><div class="bar-track"><div class="bar-fill" style="width:${pct.toFixed(1)}%;background:${c.color}"></div></div></div>`;
  }).join("");
}

function renderTrendChart() {
  const svg = document.getElementById("trendChart"), list = [...dailyList].slice(0, 14).reverse();
  if (!list.length) { svg.innerHTML = ""; return; }
  const prof = getProfile(), target = num(prof["目标热量"]), maxVal = Math.max(target * 1.15, ...list.map(d => d.kcal), 500);
  const w = 960, h = 170, padL = 44, padB = 26, padT = 16, chartW = w - padL - 16, chartH = h - padB - padT, step = chartW / list.length, barW = Math.min(42, step * 0.52);
  let html = "";
  if (target > 0) {
    const ty = padT + chartH * (1 - target / maxVal);
    html += `<line x1="${padL}" y1="${ty.toFixed(1)}" x2="${w-12}" y2="${ty.toFixed(1)}" stroke="var(--blue)" stroke-dasharray="5 5" stroke-width="1.5" opacity="0.7" />`;
    html += `<text x="${padL + 4}" y="${(ty - 5).toFixed(1)}" fill="var(--blue)" font-size="11" font-weight="600">目标 ${fmt(target)} kcal</text>`;
  }
  list.forEach((d, i) => {
    const bh = Math.max(4, chartH * (d.kcal / maxVal)), x = padL + i * step + (step - barW) / 2, y = padT + chartH - bh, isSel = d.date === selectedDate;
    html += `<g style="cursor:pointer" onclick="selectDate('${d.date}')"><rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${bh.toFixed(1)}" rx="7" fill="${isSel ? 'var(--red)' : 'var(--orange)'}" opacity="${isSel ? '1' : '0.55'}" /><text x="${(x + barW/2).toFixed(1)}" y="${(y - 6).toFixed(1)}" text-anchor="middle" fill="var(--text-2)" font-size="11" font-weight="600">${fmt(d.kcal)}</text><text x="${(x + barW/2).toFixed(1)}" y="${(h - 6).toFixed(1)}" text-anchor="middle" fill="${isSel ? 'var(--text)' : 'var(--text-3)'}" font-size="11" font-weight="${isSel ? '700' : '500'}">${d.date.slice(5)}</text></g>`;
  });
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.innerHTML = html;
}

function renderMealCards() {
  const cur = dailyList.find(d => d.date === selectedDate), el = document.getElementById("mealCards");
  if (!cur || !cur.rows.length) { el.innerHTML = "<div class='card-meta'>当日暂无餐次明细</div>"; return; }
  const items = [];
  cur.rows.forEach(r => {
    const food = String(r["食物"] || "").trim();
    (food.includes("|") ? food.split("|").map(s => s.trim()).filter(Boolean) : [food]).forEach(p => {
      let badge = r["餐次"] || "餐次", content = p;
      if (p.includes(":") || p.includes("：")) { const sep = p.includes(":") ? ":" : "：", idx = p.indexOf(sep); badge = p.slice(0, idx).trim(); content = p.slice(idx + 1).trim(); }
      let cls = "";
      if (badge.includes("早")) cls = "breakfast"; else if (badge.includes("午")) cls = "lunch"; else if (badge.includes("晚")) cls = "dinner"; else if (badge.includes("下") || badge.includes("加")) cls = "snack";
      items.push({ badge, content, cls });
    });
  });
  el.innerHTML = items.map(it => `<div class="meal-card ${it.cls}"><div class="meal-badge">${esc(it.badge)}</div><div class="meal-content">${esc(it.content)}</div></div>`).join("");
}

function renderStaticPanels() {
  const prof = getProfile(), keys = ["记录人", "目标方向", "性别", "年龄", "身高cm", "体重kg", "训练频率与时长", "忌口/过敏/素食", "中指第一节cm", "手机长cm", "手机宽cm", "中指全长cm"];
  const chips = keys.filter(k => prof[k] !== undefined && prof[k] !== "").map(k => `<div class="chip"><span>${esc(k)}</span><strong>${esc(prof[k])}</strong></div>`);
  document.getElementById("profileChips").innerHTML = chips.length ? chips.join("") : "<span class='card-meta'>暂无档案</span>";
  const foods = DATA.custom_foods || [];
  document.getElementById("foodsTbody").innerHTML = foods.length ? foods.map(f => `<tr><td><strong>${esc(f["食物"])}</strong></td><td>${fmt(f["蛋白"])} g</td><td>${fmt(f["碳水"])} g</td><td>${fmt(f["脂肪"])} g</td><td>${fmt(f["热量"])} kcal</td><td style="color:var(--text-3)">${esc(f["备注"])}</td></tr>`).join("") : "<tr><td colspan='6' class='card-meta'>暂无专属常吃食物，拍一张蛋白粉或燕麦标签即可永久存入</td></tr>";
  renderHistory();
}

function renderHistory() {
  const q = (document.getElementById("historySearch").value || "").trim().toLowerCase();
  const rows = [...(DATA.rows || [])].reverse().filter(r => !q || JSON.stringify(r).toLowerCase().includes(q));
  document.getElementById("historyTbody").innerHTML = rows.length ? rows.map(r => `<tr><td><strong>${esc(r["日期"])}</strong></td><td>${esc(r["餐次"])}</td><td style="max-width:420px;line-height:1.5">${esc(r["食物"]).replace(/\s*\|\s*/g, "<br>")}</td><td>${fmt(r["碳水克"])}</td><td>${fmt(r["蛋白质克"])}</td><td>${fmt(r["脂肪克"])}</td><td><strong>${fmt(r["热量千卡"])}</strong></td></tr>`).join("") : "<tr><td colspan='7' class='card-meta'>无匹配记录</td></tr>";
}

function selectDate(d) { selectedDate = d; renderDateStrip(); renderRingsAndMacros(); renderTrendChart(); renderMealCards(); }
function switchTab(name, btn) {
  document.querySelectorAll(".seg-btn").forEach(b => b.classList.remove("active")); btn.classList.add("active");
  document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active")); document.getElementById("panel-" + name).classList.add("active");
  document.getElementById("historySearch").style.display = name === "history" ? "block" : "none";
}
function toggleTheme() { const isDark = document.documentElement.getAttribute("data-theme") === "dark"; document.documentElement.setAttribute("data-theme", isDark ? "light" : "dark"); document.getElementById("themeBtn").textContent = isDark ? "深色模式" : "浅色模式"; }
function openModal() { document.getElementById("fDate").value = new Date().toISOString().slice(0, 10); document.getElementById("addModal").classList.add("open"); }
function closeModal() { document.getElementById("addModal").classList.remove("open"); }
function submitRecord() {
  const row = { "日期": document.getElementById("fDate").value, "餐次": document.getElementById("fMeal").value.trim() || "全天合计", "食物": document.getElementById("fFood").value.trim(), "分量克": num(document.getElementById("fWeight").value), "蛋白质克": num(document.getElementById("fPro").value), "碳水克": num(document.getElementById("fCarb").value), "脂肪克": num(document.getElementById("fFat").value), "热量千卡": num(document.getElementById("fKcal").value) };
  if (!row["日期"] || !row["食物"]) { alert("请填写日期和食物明细"); return; }
  DATA.rows.push(row); closeModal(); selectedDate = row["日期"]; init();
}
function downloadDataJs() {
  const content = "// 健身饮食独立数据库（方案 B：修改本文件后，刷新 HTML 看板即可生效）\nwindow.DIET_DATA = " + JSON.stringify(DATA, null, 2) + ";\n";
  const blob = new Blob([content], { type: "application/javascript;charset=utf-8" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = DATA_FILENAME; a.click();
}
function init() {
  const prof = getProfile();
  document.getElementById("pageTitle").textContent = DATA.title || "饮食与健身数据分析";
  document.getElementById("pageSub").textContent = `${prof["记录人"] || "未建档"} · ${prof["目标方向"] || "健康饮食"} · 数据源 ${DATA_FILENAME}`;
  aggregateDaily(); renderDateStrip(); renderRingsAndMacros(); renderTrendChart(); renderMealCards(); renderStaticPanels();
}
init();
</script>
</body>
</html>
"""

ENERGY_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__</title>
<style>
  :root {
    --bg: #F1F3F5;
    --card: #FFFFFF;
    --soft: #F7F8FA;
    --text: #182431;
    --text-2: #55606E;
    --text-3: #8A94A6;
    --line: #E5E8EE;
    --energy-orange: #FF6B2B;
    --energy-orange-soft: #FFF1EB;
    --energy-green: #00C48C;
    --energy-green-soft: #E6F9F3;
    --energy-blue: #0A59F7;
    --energy-blue-soft: #E8F1FF;
    --energy-amber-soft: #FFF8E6;
    --radius: 22px;
  }
  * { box-sizing: border-box; -webkit-font-smoothing: antialiased; }
  body {
    margin: 0; padding: 24px 18px 60px;
    font-family: "PingFang SC", -apple-system, BlinkMacSystemFont, sans-serif;
    background: var(--bg); color: var(--text);
  }
  .wrap { max-width: 980px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }
  .header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
  .brand { display: flex; align-items: center; gap: 10px; }
  .clover {
    width: 36px; height: 36px; border-radius: 12px;
    background: linear-gradient(135deg, #FF7A33 0%, #FF4D4F 100%);
    display: flex; align-items: center; justify-content: center; color: #fff; font-weight: 800; font-size: 16px;
  }
  .brand h1 { margin: 0; font-size: 20px; font-weight: 700; }
  .brand .sub { font-size: 12px; color: var(--text-3); margin-top: 2px; }
  .btn-group { display: flex; gap: 8px; }
  .btn {
    border: none; background: var(--card); color: var(--text); padding: 8px 14px;
    border-radius: 999px; font-size: 13px; font-weight: 600; cursor: pointer;
    box-shadow: 0 2px 8px rgba(24,36,49,0.04);
  }
  .btn.orange { background: linear-gradient(135deg, #FF7A33, #FF5722); color: #fff; }
  .date-bar { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; }
  .date-chip {
    flex: 0 0 auto; border: none; background: var(--card); color: var(--text-2);
    padding: 8px 16px; border-radius: 999px; font-size: 13px; font-weight: 600; cursor: pointer;
  }
  .date-chip.active { background: var(--energy-orange); color: #fff; box-shadow: 0 4px 12px rgba(255,107,43,0.28); }
  .hero {
    background: linear-gradient(180deg, #FFFFFF 0%, #FFFBF8 100%);
    border-radius: var(--radius); padding: 22px 24px;
    box-shadow: 0 4px 18px rgba(24,36,49,0.05);
    display: grid; grid-template-columns: 280px 1fr; gap: 24px; align-items: center;
  }
  @media (max-width: 780px) { .hero { grid-template-columns: 1fr; } }
  .gauge-box { display: flex; flex-direction: column; align-items: center; position: relative; }
  .gauge-svg { width: 230px; height: 140px; }
  .gauge-center { position: absolute; bottom: 14px; text-align: center; }
  .gauge-label { font-size: 12px; color: var(--text-3); }
  .gauge-num { font-size: 32px; font-weight: 800; color: var(--text); letter-spacing: -1px; margin: 2px 0; }
  .gauge-unit { font-size: 12px; color: var(--energy-orange); font-weight: 600; }
  .macro-panel { display: flex; flex-direction: column; gap: 14px; }
  .kpi-strip { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .kpi { background: var(--soft); border-radius: 14px; padding: 10px 12px; }
  .kpi .k { font-size: 11px; color: var(--text-3); }
  .kpi .v { font-size: 18px; font-weight: 700; margin-top: 4px; }
  .macro-row { display: flex; flex-direction: column; gap: 6px; }
  .macro-top { display: flex; justify-content: space-between; font-size: 13px; font-weight: 600; }
  .macro-top span:last-child { color: var(--text-2); font-weight: 500; }
  .track { height: 10px; background: #ECEFF4; border-radius: 999px; overflow: hidden; }
  .fill { height: 100%; border-radius: 999px; transition: width .35s; }
  .grid-2 { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 16px; }
  @media (max-width: 820px) { .grid-2 { grid-template-columns: 1fr; } }
  .card { background: var(--card); border-radius: var(--radius); padding: 20px 22px; box-shadow: 0 2px 12px rgba(24,36,49,0.04); }
  .card-hd { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
  .card-hd h2 { margin: 0; font-size: 16px; font-weight: 700; }
  .tag { font-size: 11px; padding: 3px 9px; border-radius: 999px; font-weight: 600; }
  .tag.green { background: var(--energy-green-soft); color: var(--energy-green); }
  .tag.orange { background: var(--energy-orange-soft); color: var(--energy-orange); }
  .meal-stack { display: flex; flex-direction: column; gap: 10px; }
  .meal-row { background: var(--soft); border-radius: 16px; padding: 14px 16px; display: flex; gap: 12px; align-items: flex-start; }
  .meal-dot { width: 34px; height: 34px; border-radius: 12px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; font-size: 13px; font-weight: 700; }
  .meal-dot.b { background: var(--energy-amber-soft); color: #D48806; }
  .meal-dot.l { background: var(--energy-green-soft); color: var(--energy-green); }
  .meal-dot.s { background: var(--energy-blue-soft); color: var(--energy-blue); }
  .meal-dot.d { background: var(--energy-orange-soft); color: var(--energy-orange); }
  .meal-body { flex: 1; }
  .meal-title { font-size: 14px; font-weight: 700; margin-bottom: 4px; }
  .meal-desc { font-size: 13px; color: var(--text-2); line-height: 1.55; }
  .ratio-box { display: flex; align-items: center; gap: 18px; margin-bottom: 16px; }
  .ratio-list { flex: 1; display: flex; flex-direction: column; gap: 8px; font-size: 13px; }
  .ratio-item { display: flex; justify-content: space-between; align-items: center; }
  .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 6px; }
  .chart-svg { width: 100%; height: 165px; overflow: visible; }
  .tabs { display: flex; gap: 16px; border-bottom: 1px solid var(--line); margin-bottom: 14px; }
  .tab { background: none; border: none; padding: 8px 2px 10px; font-size: 14px; font-weight: 600; color: var(--text-3); cursor: pointer; border-bottom: 2px solid transparent; }
  .tab.active { color: var(--energy-orange); border-bottom-color: var(--energy-orange); }
  .pane { display: none; }
  .pane.active { display: block; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 10px 8px; border-bottom: 1px solid var(--line); }
  th { color: var(--text-3); font-weight: 600; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { background: var(--soft); padding: 8px 12px; border-radius: 12px; font-size: 13px; }
  .chip span { color: var(--text-3); margin-right: 6px; }
</style>
</head>
<body>
<div class="wrap">
  <div class="header">
    <div class="brand">
      <div class="clover">健</div>
      <div>
        <h1 id="pageTitle">饮食能量管理</h1>
        <div class="sub" id="subInfo">数据源 __DATA_FILE__</div>
      </div>
    </div>
    <div class="btn-group">
      <button class="btn orange" onclick="downloadDataJs()">导出 __DATA_FILE__</button>
    </div>
  </div>
  <div class="date-bar" id="dateBar"></div>
  <div class="hero">
    <div class="gauge-box">
      <svg class="gauge-svg" viewBox="0 0 220 130" id="gaugeSvg"></svg>
      <div class="gauge-center">
        <div class="gauge-label" id="gaugeLabel">还可以吃</div>
        <div class="gauge-num" id="gaugeNum">0</div>
        <div class="gauge-unit" id="gaugeUnit">千卡</div>
      </div>
    </div>
    <div class="macro-panel">
      <div class="kpi-strip">
        <div class="kpi"><div class="k">今日目标</div><div class="v" id="kTarget">-</div></div>
        <div class="kpi"><div class="k">已摄入</div><div class="v" style="color:var(--energy-orange)" id="kActual">-</div></div>
        <div class="kpi"><div class="k">达成率</div><div class="v" style="color:var(--energy-green)" id="kPct">-</div></div>
      </div>
      <div id="macroBars"></div>
    </div>
  </div>
  <div class="grid-2">
    <div class="card">
      <div class="card-hd"><h2>今日饮食记录</h2><span class="tag orange" id="mealDateTag">-</span></div>
      <div class="meal-stack" id="mealStack"></div>
    </div>
    <div class="card">
      <div class="card-hd"><h2>三大营养素供能比</h2><span class="tag green">均衡分析</span></div>
      <div class="ratio-box">
        <svg width="108" height="108" viewBox="0 0 110 110" id="donutSvg"></svg>
        <div class="ratio-list" id="ratioList"></div>
      </div>
      <div class="card-hd" style="margin-top:8px;margin-bottom:8px;"><h2>近期热量趋势</h2><span style="font-size:12px;color:var(--text-3)">点击日期切换</span></div>
      <svg class="chart-svg" id="trendSvg"></svg>
    </div>
  </div>
  <div class="card">
    <div class="tabs">
      <button class="tab active" onclick="openPane('foods', this)">专属常吃食物库</button>
      <button class="tab" onclick="openPane('profile', this)">身体档案与定标</button>
      <button class="tab" onclick="openPane('history', this)">全部历史台账</button>
    </div>
    <div class="pane active" id="pane-foods">
      <table><thead><tr><th>食物</th><th>蛋白/100g</th><th>碳水/100g</th><th>脂肪/100g</th><th>热量/100g</th><th>备注</th></tr></thead><tbody id="foodsBody"></tbody></table>
    </div>
    <div class="pane" id="pane-profile"><div class="chips" id="profChips"></div></div>
    <div class="pane" id="pane-history">
      <table><thead><tr><th>日期</th><th>餐次</th><th>食物</th><th>碳水</th><th>蛋白</th><th>脂肪</th><th>热量</th></tr></thead><tbody id="histBody"></tbody></table>
    </div>
  </div>
</div>
<script src="./__DATA_FILE__"></script>
<script>
const DATA = window.DIET_DATA || { title: "饮食能量管理", profile: [], custom_foods: [], rows: [] };
const DATA_FILENAME = "__DATA_FILE__";
const num = v => { const n = parseFloat(v); return isNaN(n) ? 0 : n; };
const fmt = v => (v == null || v === "") ? "-" : (Number.isInteger(Number(v)) ? String(Number(v)) : Number(v).toFixed(1));
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let daily = [], selDate = null;
function buildDaily() {
  const map = {};
  (DATA.rows || []).forEach(r => { const d = (r["日期"] || "").trim(); if (d) (map[d] = map[d] || []).push(r); });
  daily = Object.keys(map).sort().reverse().map(d => {
    const arr = map[d], tot = arr.filter(x => (x["餐次"] || "").trim() === "全天合计"), ref = tot.length ? tot[tot.length - 1] : null;
    return {
      date: d, rows: arr,
      kcal: ref ? num(ref["热量千卡"]) : arr.reduce((a,b)=>a+num(b["热量千卡"]),0),
      pro: ref ? num(ref["蛋白质克"]) : arr.reduce((a,b)=>a+num(b["蛋白质克"]),0),
      carb: ref ? num(ref["碳水克"]) : arr.reduce((a,b)=>a+num(b["碳水克"]),0),
      fat: ref ? num(ref["脂肪克"]) : arr.reduce((a,b)=>a+num(b["脂肪克"]),0),
    };
  });
  selDate = daily[0]?.date || null;
}
function render() {
  const prof = (DATA.profile || [])[0] || {};
  document.getElementById("pageTitle").textContent = DATA.title || "饮食能量管理";
  document.getElementById("subInfo").textContent = [prof["记录人"] || "未建档", prof["目标方向"] || "健康饮食", prof["体重kg"] ? "体重 " + prof["体重kg"] + "kg" : "", "数据源 " + DATA_FILENAME].filter(Boolean).join(" · ");
  document.getElementById("dateBar").innerHTML = daily.length ? daily.map(d => `<button class="date-chip ${d.date===selDate?'active':''}" onclick="pick('${d.date}')">${esc(d.date)}</button>`).join("") : "<span style='font-size:12px;color:var(--text-3)'>暂无记录</span>";
  const cur = daily.find(d => d.date === selDate) || { date: "-", kcal: 0, pro: 0, carb: 0, fat: 0, rows: [] };
  const tKcal = num(prof["目标热量"]), tPro = num(prof["目标蛋白g"]), tCarb = num(prof["目标碳水g"]), tFat = num(prof["目标脂肪g"]);
  const pct = tKcal > 0 ? Math.min(1, cur.kcal / tKcal) : 0, r = 86, cx = 110, cy = 112, arcLen = Math.PI * r, dash = (arcLen * pct).toFixed(1);
  document.getElementById("gaugeSvg").innerHTML = `<path d="M ${cx-r} ${cy} A ${r} ${r} 0 0 1 ${cx+r} ${cy}" fill="none" stroke="#ECEFF4" stroke-width="16" stroke-linecap="round"/><path d="M ${cx-r} ${cy} A ${r} ${r} 0 0 1 ${cx+r} ${cy}" fill="none" stroke="url(#energyGrad)" stroke-width="16" stroke-linecap="round" stroke-dasharray="${dash} ${arcLen.toFixed(1)}"/><defs><linearGradient id="energyGrad" x1="0%" y1="0%" x2="100%" y2="0%"><stop offset="0%" stop-color="#00C48C"/><stop offset="100%" stop-color="#FF6B2B"/></linearGradient></defs>`;
  const diff = tKcal - cur.kcal;
  document.getElementById("gaugeLabel").textContent = tKcal > 0 ? (diff >= 0 ? "还可以吃" : "已超出预算") : "今日已摄入";
  document.getElementById("gaugeNum").textContent = tKcal > 0 ? fmt(Math.abs(diff)) : fmt(cur.kcal);
  document.getElementById("kTarget").textContent = tKcal > 0 ? fmt(tKcal) + " kcal" : "未设";
  document.getElementById("kActual").textContent = fmt(cur.kcal) + " kcal";
  document.getElementById("kPct").textContent = tKcal > 0 ? Math.round(cur.kcal / tKcal * 100) + "%" : "-";
  const bars = [{ name: "碳水化合物", v: cur.carb, t: tCarb, c: "#F7B500" }, { name: "蛋白质", v: cur.pro, t: tPro, c: "#00C48C" }, { name: "脂肪", v: cur.fat, t: tFat, c: "#0A59F7" }];
  document.getElementById("macroBars").innerHTML = bars.map(b => {
    const p = b.t > 0 ? Math.min(100, b.v / b.t * 100) : 0;
    return `<div class="macro-row"><div class="macro-top"><span>${b.name}</span><span>${fmt(b.v)} / ${b.t > 0 ? fmt(b.t) : '-'} g</span></div><div class="track"><div class="fill" style="width:${p.toFixed(1)}%;background:${b.c}"></div></div></div>`;
  }).join("");
  document.getElementById("mealDateTag").textContent = cur.date;
  const items = [];
  cur.rows.forEach(row => {
    const raw = String(row["食物"] || "");
    (raw.includes("|") ? raw.split("|").map(s=>s.trim()).filter(Boolean) : [raw]).forEach(p => {
      let head = row["餐次"] || "记录", body = p;
      if (p.includes(":") || p.includes("：")) { const i = p.includes(":") ? p.indexOf(":") : p.indexOf("："); head = p.slice(0, i).trim(); body = p.slice(i+1).trim(); }
      let cls = "s", short = "餐";
      if (head.includes("早")) { cls = "b"; short = "早"; } else if (head.includes("午")) { cls = "l"; short = "午"; } else if (head.includes("晚")) { cls = "d"; short = "晚"; } else if (head.includes("下") || head.includes("加")) { cls = "s"; short = "加"; }
      items.push({ head, body, cls, short });
    });
  });
  document.getElementById("mealStack").innerHTML = items.length ? items.map(it => `<div class="meal-row"><div class="meal-dot ${it.cls}">${it.short}</div><div class="meal-body"><div class="meal-title">${esc(it.head)}</div><div class="meal-desc">${esc(it.body)}</div></div></div>`).join("") : "<div class='meal-row'><div class='meal-desc'>暂无当日明细</div></div>";
  const eC = cur.carb * 4, eP = cur.pro * 4, eF = cur.fat * 9, sum = eC + eP + eF || 1, pC = eC/sum, pP = eP/sum, pF = eF/sum, cr = 38, circ = 2*Math.PI*cr, dC = circ*pC, dP = circ*pP, dF = circ*pF;
  document.getElementById("donutSvg").innerHTML = `<circle cx="55" cy="55" r="${cr}" fill="none" stroke="#F7B500" stroke-width="14" stroke-dasharray="${dC} ${circ}" transform="rotate(-90 55 55)"/><circle cx="55" cy="55" r="${cr}" fill="none" stroke="#00C48C" stroke-width="14" stroke-dasharray="${dP} ${circ}" stroke-dashoffset="${-dC}" transform="rotate(-90 55 55)"/><circle cx="55" cy="55" r="${cr}" fill="none" stroke="#0A59F7" stroke-width="14" stroke-dasharray="${dF} ${circ}" stroke-dashoffset="${-(dC+dP)}" transform="rotate(-90 55 55)"/>`;
  document.getElementById("ratioList").innerHTML = `<div class="ratio-item"><span><i class="dot" style="background:#F7B500"></i>碳水化合物</span><strong>${Math.round(pC*100)}%</strong></div><div class="ratio-item"><span><i class="dot" style="background:#00C48C"></i>蛋白质</span><strong>${Math.round(pP*100)}%</strong></div><div class="ratio-item"><span><i class="dot" style="background:#0A59F7"></i>脂肪</span><strong>${Math.round(pF*100)}%</strong></div>`;
  const list = [...daily].slice(0, 7).reverse(), maxV = Math.max(tKcal * 1.1, ...list.map(d => d.kcal), 500), w = 360, h = 150, padB = 24, padT = 18, step = (w - 20) / Math.max(1, list.length);
  let tHtml = "";
  if (tKcal > 0) { const ty = padT + (h - padB - padT) * (1 - tKcal / maxV); tHtml += `<line x1="10" y1="${ty}" x2="${w-10}" y2="${ty}" stroke="#00C48C" stroke-dasharray="4 4" stroke-width="1.2"/>`; }
  list.forEach((d, i) => {
    const bh = Math.max(6, (h - padB - padT) * (d.kcal / maxV)), bw = Math.min(26, step * 0.5), x = 10 + i * step + (step - bw) / 2, y = h - padB - bh, active = d.date === selDate;
    tHtml += `<g style="cursor:pointer" onclick="pick('${d.date}')"><rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="6" fill="${active ? '#FF6B2B' : '#FFD1BD'}"/><text x="${x+bw/2}" y="${y-5}" text-anchor="middle" font-size="10" fill="#55606E">${fmt(d.kcal)}</text><text x="${x+bw/2}" y="${h-6}" text-anchor="middle" font-size="10" fill="${active?'#182431':'#8A94A6'}">${d.date.slice(5)}</text></g>`;
  });
  document.getElementById("trendSvg").setAttribute("viewBox", `0 0 ${w} ${h}`);
  document.getElementById("trendSvg").innerHTML = tHtml;
  document.getElementById("foodsBody").innerHTML = (DATA.custom_foods || []).length ? DATA.custom_foods.map(f => `<tr><td><strong>${esc(f["食物"])}</strong></td><td>${fmt(f["蛋白"])}g</td><td>${fmt(f["碳水"])}g</td><td>${fmt(f["脂肪"])}g</td><td>${fmt(f["热量"])}kcal</td><td style="color:var(--text-3)">${esc(f["备注"])}</td></tr>`).join("") : "<tr><td colspan='6' style='color:var(--text-3)'>暂无专属常吃食物</td></tr>";
  const pKeys = ["记录人","目标方向","性别","年龄","身高cm","体重kg","训练频率与时长","忌口/过敏/素食","中指第一节cm","手机长cm","手机宽cm","中指全长cm"];
  document.getElementById("profChips").innerHTML = pKeys.filter(k=>prof[k]).map(k=>`<div class="chip"><span>${k}</span><strong>${esc(prof[k])}</strong></div>`).join("") || "<span style='color:var(--text-3)'>暂无档案数据</span>";
  document.getElementById("histBody").innerHTML = (DATA.rows||[]).length ? [...DATA.rows].reverse().map(r=>`<tr><td><strong>${esc(r["日期"])}</strong></td><td>${esc(r["餐次"])}</td><td>${esc(r["食物"]).replace(/\s*\|\s*/g,"<br>")}</td><td>${fmt(r["碳水克"])}</td><td>${fmt(r["蛋白质克"])}</td><td>${fmt(r["脂肪克"])}</td><td><strong>${fmt(r["热量千卡"])}</strong></td></tr>`).join("") : "<tr><td colspan='7' style='color:var(--text-3)'>暂无历史台账</td></tr>";
}
function pick(d) { selDate = d; render(); }
function openPane(name, btn) { document.querySelectorAll(".tab").forEach(b=>b.classList.remove("active")); btn.classList.add("active"); document.querySelectorAll(".pane").forEach(p=>p.classList.remove("active")); document.getElementById("pane-"+name).classList.add("active"); }
function downloadDataJs() { const b = new Blob(["window.DIET_DATA = " + JSON.stringify(DATA, null, 2) + ";\n"], {type:"application/javascript"}); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = DATA_FILENAME; a.click(); }
buildDaily(); render();
</script>
</body>
</html>
"""


def render_template(template, title, data_filename):
    return (
        template.replace("__TITLE__", html.escape(title))
        .replace("__DATA_FILE__", html.escape(data_filename))
    )


def main():
    parser = argparse.ArgumentParser(description="健身饮食前后端分离引擎（diet_data.js + 极简高级风/运动风双主题 HTML）")
    parser.add_argument("--read", help="从 diet_data.js、.json 或旧版 .html 读取内置数据")
    parser.add_argument("--input", help="输入 JSON 路径（含 rows / profile / custom_foods）")
    parser.add_argument("--xlsx", help="从旧版 Excel (.xlsx) 迁移导入")
    parser.add_argument("--output", help="输出 HTML 路径（如 饮食看板.html）")
    parser.add_argument("--data", help="独立 JS 数据文件路径（默认为输出 HTML 同目录的 diet_data.js）")
    parser.add_argument("--merge", action="store_true", help="与已有 diet_data.js 增量合并")
    parser.add_argument("--theme", choices=["minimal", "energy", "both"], default="minimal", help="前端主题：minimal（极简高级风）、energy（运动风）、both（两版都生成）")
    parser.add_argument("--title", default=None, help="网页标题")
    args = parser.parse_args()

    if args.read:
        print(json.dumps(read_store(args.read), ensure_ascii=False))
        return

    if args.xlsx:
        from build_diet_xlsx import read_existing
        xlsx_path = Path(args.xlsx).expanduser().resolve()
        incoming = read_existing(xlsx_path)
        default_out = xlsx_path.with_name(f"{xlsx_path.stem}_看板.html")
    elif args.input:
        json_path = Path(args.input).expanduser().resolve()
        incoming = json.loads(json_path.read_text(encoding="utf-8"))
        default_out = json_path.with_name(f"{json_path.stem}_看板.html")
    else:
        raise SystemExit("必须提供 --read、--input 或 --xlsx 之一")

    out_path = Path(args.output).expanduser().resolve() if args.output else default_out
    data_path = Path(args.data).expanduser().resolve() if args.data else out_path.with_name("diet_data.js")

    if args.merge and data_path.exists():
        existing = read_store(data_path)
        data = merge_data(existing, incoming)
    else:
        data = incoming

    if args.title:
        data["title"] = args.title

    payload = write_data_js(data_path, data)
    title = payload["title"]
    data_filename = data_path.name

    outputs = []
    if args.theme == "minimal":
        out_path.write_text(render_template(MINIMAL_TEMPLATE, title, data_filename), encoding="utf-8")
        outputs.append(str(out_path))
    elif args.theme == "energy":
        out_path.write_text(render_template(ENERGY_TEMPLATE, title, data_filename), encoding="utf-8")
        outputs.append(str(out_path))
    else:
        minimal_path = out_path.with_name(f"{out_path.stem}_minimal{out_path.suffix}")
        energy_path = out_path.with_name(f"{out_path.stem}_energy{out_path.suffix}")
        minimal_path.write_text(render_template(MINIMAL_TEMPLATE, f"{title}（极简高级风）", data_filename), encoding="utf-8")
        energy_path.write_text(render_template(ENERGY_TEMPLATE, f"{title}（运动风）", data_filename), encoding="utf-8")
        outputs.extend([str(minimal_path), str(energy_path)])

    print(json.dumps({
        "ok": True,
        "data_file": str(data_path),
        "outputs": outputs,
        "theme": args.theme,
        "rows": len(payload["rows"]),
        "profiles": len(payload["profile"]),
        "custom_foods": len(payload["custom_foods"]),
        "merged": bool(args.merge),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
