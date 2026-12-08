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
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>__TITLE__</title>
<style>
:root{
  --bg:#F4F6F9; --card:#FFFFFF; --card2:#F7F9FC; --text:#182431; --sub:#66727A; --sub2:#9AA5AE;
  --line:#E6EBF0; --line2:#D5DDE5;
  --blue:#0A59F7; --blue2:#3D7EFF; --green:#00C9A7; --orange:#FF9A3C; --red:#FF4D4F; --purple:#8E6BFF;
  --kcal:#FF4D4F; --p:#00C9A7; --c:#0A59F7; --f:#FF9A3C;
  --ok:#00B894; --warn:#FF9A3C; --over:#FF4D4F;
  --sh:0 2px 8px rgba(24,36,49,.05),0 8px 28px rgba(24,36,49,.06);
  --r:18px; --r2:12px;
  --grad:linear-gradient(135deg,#0A59F7,#3D7EFF);
}
html[data-theme="dark"]{
  --bg:#0B0E11; --card:#161A1F; --card2:#1E232A; --text:#EAF0F5; --sub:#8A97A3; --sub2:#5D6A76;
  --line:#262C34; --line2:#333B45;
  --blue:#3D7EFF; --blue2:#5C93FF; --green:#1FD9B7; --orange:#FFB066; --red:#FF6B6D; --purple:#A98CFF;
  --kcal:#FF6B6D; --p:#1FD9B7; --c:#3D7EFF; --f:#FFB066;
  --ok:#1FD9B7; --warn:#FFB066; --over:#FF6B6D;
  --sh:0 2px 8px rgba(0,0,0,.3),0 8px 28px rgba(0,0,0,.35);
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0}
body{background:var(--bg);color:var(--text);
  font:15px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",system-ui,sans-serif;
  -webkit-font-smoothing:antialiased;padding-bottom:86px}
.num{font-variant-numeric:tabular-nums;font-feature-settings:"tnum"}
.wrap{max-width:1000px;margin:0 auto;padding:0 14px}
.top{position:sticky;top:0;z-index:60;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px)}
.tb{display:flex;align-items:center;gap:10px;padding:14px 0 8px}
.tb .logo{width:34px;height:34px;border-radius:11px;background:var(--grad);display:grid;place-items:center;flex:0 0 auto}
.tb .logo svg{width:20px;height:20px}
.tb h1{font-size:18px;font-weight:700;margin:0;flex:1;line-height:1.25}
.tb h1 small{display:block;font-size:11px;font-weight:400;color:var(--sub)}
.ib{width:34px;height:34px;border-radius:50%;border:0;background:var(--card);color:var(--text);display:grid;place-items:center;cursor:pointer;box-shadow:var(--sh);flex:0 0 auto}
.ib:active{transform:scale(.94)}
.ib svg{width:17px;height:17px}
.strip{display:flex;gap:7px;overflow-x:auto;padding:4px 0 12px;scrollbar-width:none}
.strip::-webkit-scrollbar{display:none}
.dc{flex:0 0 auto;width:52px;padding:7px 0 8px;border-radius:14px;background:var(--card);cursor:pointer;text-align:center;box-shadow:var(--sh);position:relative;transition:.18s;border:0;font-family:inherit;color:var(--text)}
.dc .w{font-size:10.5px;color:var(--sub2);font-weight:500}
.dc .d{font-size:17px;font-weight:700;line-height:1.25}
.dc .t{font-size:9.5px;font-weight:600;height:12px;line-height:12px;color:var(--sub2)}
.dc .t.part{color:var(--warn)}
.dc::after{content:"";position:absolute;left:50%;bottom:4px;width:16px;height:3px;border-radius:2px;background:var(--line2);transform:translateX(-50%)}
.dc.has::after{background:var(--green)}
.dc.on{background:var(--grad);box-shadow:0 6px 18px rgba(10,89,247,.3);color:#fff}
.dc.on .w,.dc.on .t{color:rgba(255,255,255,.82)}
.dc.on::after{background:#fff}
.page{display:none;animation:fade .25s ease}
.page.on{display:block}
@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
.card{background:var(--card);border-radius:var(--r);padding:16px;box-shadow:var(--sh);margin-top:12px}
.ch{display:flex;align-items:center;gap:9px;margin-bottom:13px}
.ch .ic{width:26px;height:26px;border-radius:9px;display:grid;place-items:center;flex:0 0 auto}
.ch .ic svg{width:15px;height:15px;stroke:#fff;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.ch h2{font-size:15px;font-weight:700;margin:0;flex:1}
.ch .tg{font-size:10.5px;font-weight:600;padding:3px 8px;border-radius:6px;background:var(--card2);color:var(--sub)}
.ch .tg.real{background:color-mix(in srgb,var(--ok) 15%,transparent);color:var(--ok)}
.ch .tg.part{background:color-mix(in srgb,var(--warn) 17%,transparent);color:var(--warn)}
.hero{display:flex;gap:16px;align-items:center;flex-wrap:wrap}
.rings{position:relative;flex:0 0 auto;margin:0 auto}
.rings .mid{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.rings .big{font-size:28px;font-weight:800;letter-spacing:-.02em;line-height:1}
.rings .unit{font-size:10.5px;color:var(--sub);margin-top:3px}
.ringL{display:flex;flex-direction:column;gap:9px;flex:1 1 210px;min-width:0}
.ringL .row{display:flex;align-items:center;gap:8px;min-width:0}
.ringL .dot{width:8px;height:8px;border-radius:50%;flex:0 0 auto}
.ringL .nm{font-size:12.5px;color:var(--sub);width:30px;flex:0 0 auto}
.ringL .v{font-size:14px;font-weight:700;min-width:0}
.ringL .v small{font-size:10.5px;color:var(--sub);font-weight:500}
.ringL .pg{margin-left:auto;font-size:12px;font-weight:700;flex:0 0 auto}
.kpi{display:grid;grid-template-columns:repeat(2,1fr);gap:9px;margin-top:14px}
@media(min-width:560px){.kpi{grid-template-columns:repeat(4,1fr)}}
.kpi .k{background:var(--card2);border-radius:var(--r2);padding:10px 12px;position:relative;overflow:hidden}
.kpi .k span{display:block;font-size:11px;color:var(--sub);margin-bottom:3px}
.kpi .k b{font-size:19px;font-weight:800;letter-spacing:-.01em}
.kpi .k b small{font-size:10.5px;color:var(--sub);font-weight:500;margin-left:2px}
.kpi .k i{position:absolute;left:0;top:0;bottom:0;width:3px;border-radius:0 3px 3px 0}
.kpi .k em{display:block;font-style:normal;font-size:11px;font-weight:600;margin-top:2px}
.mc{margin-top:14px}
.mc .r{display:flex;align-items:baseline;gap:6px;margin-bottom:6px}
.mc .nm{font-size:13px;font-weight:600;width:42px}
.mc .v{font-size:18px;font-weight:800}
.mc .v small{font-size:10.5px;color:var(--sub);font-weight:500}
.mc .tg{margin-left:auto;font-size:11.5px;color:var(--sub)}
.bar{height:8px;border-radius:6px;background:var(--card2);overflow:hidden}
.bar i{display:block;height:100%;border-radius:6px;transition:width .5s cubic-bezier(.2,.8,.2,1)}
.mc .f{display:flex;justify-content:space-between;font-size:11.5px;color:var(--sub);margin-top:5px}
.mc .f b{font-weight:700}
.rt{display:flex;height:12px;border-radius:6px;overflow:hidden;background:var(--card2);gap:2px}
.rt i{display:block;transition:width .5s}
.rtL{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px}
.rtL div{background:var(--card2);border-radius:var(--r2);padding:9px 4px;text-align:center;min-width:0}
.rtL span{display:block;font-size:11px;color:var(--sub)}
.rtL b{font-size:17px;font-weight:800}
.tip{margin-top:11px;font-size:12px;color:var(--sub);line-height:1.6;padding:10px 12px;background:var(--card2);border-radius:var(--r2)}
.tip b{color:var(--text)}
.meal{border-radius:var(--r2);background:var(--card2);padding:12px 13px;margin-bottom:9px}
.meal:last-child{margin-bottom:0}
.meal .mh{display:flex;align-items:center;gap:8px;margin-bottom:9px;flex-wrap:wrap}
.meal .badge{font-size:12px;font-weight:700;padding:3px 9px;border-radius:7px;color:#fff;flex:0 0 auto}
.meal .mk{font-size:11.5px;color:var(--sub);margin-left:auto;text-align:right;min-width:0}
.meal .mk b{color:var(--text);font-weight:700}
.fd{display:grid;grid-template-columns:1fr auto;gap:1px 10px;padding:8px 0;border-top:1px solid var(--line)}
.fd:first-of-type{border-top:0;padding-top:2px}
.fd .fn{font-size:13.5px;font-weight:600}
.fd .fg{font-size:12px;color:var(--sub);font-weight:600;text-align:right}
.note{font-size:12px;color:var(--sub);line-height:1.65;background:var(--card2);padding:11px 12px;border-radius:var(--r2);margin-top:11px}
.note b{color:var(--text)}
.cbox{width:100%}
.cbox svg{display:block;width:100%;height:auto;touch-action:manipulation}
.lg{display:flex;gap:13px;flex-wrap:wrap;font-size:11.5px;color:var(--sub);margin-top:9px}
.lg span{display:flex;align-items:center;gap:5px}
.sw{width:12px;height:4px;border-radius:2px}
.sw.d{background:repeating-linear-gradient(90deg,var(--sub) 0 4px,transparent 4px 7px);height:2px}
.seg{display:inline-flex;background:var(--card2);border-radius:9px;padding:2px}
.seg button{border:0;background:transparent;color:var(--sub);font:600 11.5px/1 inherit;padding:6px 9px;border-radius:7px;cursor:pointer;font-family:inherit}
.seg button.on{background:var(--blue);color:#fff}
.sub2{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:11px}
.lib{display:grid;gap:9px}
.li{background:var(--card2);border-radius:var(--r2);padding:12px 13px}
.li .lt{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.li .ln{font-size:14px;font-weight:700;flex:1}
.sc{font-size:10px;font-weight:700;padding:2px 7px;border-radius:5px}
.sc.label{background:color-mix(in srgb,var(--ok) 16%,transparent);color:var(--ok)}
.li .lm{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:9px}
.li .lm div{background:var(--card);border-radius:9px;padding:6px 4px;text-align:center}
.li .lm span{display:block;font-size:10px;color:var(--sub)}
.li .lm b{font-size:14px;font-weight:800}
.li .lm .pk b{color:var(--kcal)}.li .lm .pp b{color:var(--p)}.li .lm .pc b{color:var(--c)}.li .lm .pf b{color:var(--f)}
.li .lnt{font-size:11.5px;color:var(--sub);margin-top:8px;line-height:1.55}
.pf{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
@media(min-width:560px){.pf{grid-template-columns:repeat(3,1fr)}}
.pf div{background:var(--card2);border-radius:var(--r2);padding:10px 12px}
.pf span{display:block;font-size:11px;color:var(--sub);margin-bottom:2px}
.pf b{font-size:16px;font-weight:800}
.pf b small{font-size:10.5px;color:var(--sub);font-weight:500}
.pf b.sm{font-size:12.5px;font-weight:600;line-height:1.4;display:block}
.srch{display:flex;gap:8px;margin-bottom:11px}
.srch input{flex:1;border:1px solid var(--line2);background:var(--card2);color:var(--text);border-radius:11px;padding:10px 13px;font-size:14px;font-family:inherit;outline:none}
.srch input:focus{border-color:var(--blue)}
.srch button{border:0;background:var(--card2);color:var(--sub);border-radius:11px;padding:0 14px;font-size:13px;cursor:pointer;font-family:inherit}
.res{display:grid;gap:8px}
.rz{background:var(--card2);border-radius:var(--r2);padding:12px 13px;cursor:pointer;border:1.5px solid transparent;transition:.15s}
.rz:hover{border-color:var(--line2)}
.rz.on{border-color:var(--blue)}
.rz .rh{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.rz .rd{font-size:14px;font-weight:800}
.rz .rw{font-size:11.5px;color:var(--sub)}
.rz .rm{margin-left:auto;font-size:11.5px;color:var(--sub)}
.rz .rm b{color:var(--text)}
.rz .rt{font-size:12.5px;color:var(--sub);margin-top:6px;line-height:1.6}
mark{background:color-mix(in srgb,var(--blue) 22%,transparent);color:inherit;border-radius:3px;padding:0 2px}
.empty{text-align:center;color:var(--sub);font-size:13px;padding:34px 10px}
.tabbar{position:fixed;left:0;right:0;bottom:0;z-index:70;background:color-mix(in srgb,var(--card) 94%,transparent);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border-top:1px solid var(--line);padding:6px 0 calc(6px + env(safe-area-inset-bottom))}
.tbin{display:flex;max-width:1000px;margin:0 auto}
.tb2{flex:1;border:0;background:transparent;color:var(--sub2);cursor:pointer;padding:4px 0;font-family:inherit;display:flex;flex-direction:column;align-items:center;gap:3px;font-size:10.5px;font-weight:600}
.tb2 svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.tb2.on{color:var(--blue)}
.tb2:active{transform:scale(.92)}
.toast{position:fixed;left:50%;bottom:96px;transform:translate(-50%,16px);background:var(--text);color:var(--bg);padding:10px 18px;border-radius:999px;font-size:13px;font-weight:600;opacity:0;pointer-events:none;transition:.25s;z-index:99}
.toast.on{opacity:1;transform:translate(-50%,0)}
.foot{color:var(--sub2);font-size:11px;text-align:center;line-height:1.7;margin:16px 0 8px}
</style>
</head>
<body>
<div class="top">
  <div class="wrap">
    <div class="tb">
      <div class="logo"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l2.5-6 4 12 2.5-6H21"/></svg></div>
      <h1><span id="pageTitle">__TITLE__</span><small id="sub">—</small></h1>
      <button class="ib" id="btnTheme" title="切换深浅色"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button>
      <button class="ib" id="btnExport" title="导出最新 __DATA_FILE__"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m0 0l-4-4m4 4l4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/></svg></button>
    </div>
    <div class="strip" id="strip"></div>
  </div>
</div>

<div class="wrap">
  <div class="page on" id="p-today">
    <section class="card">
      <div class="ch"><span class="ic" style="background:var(--grad)"><svg viewBox="0 0 24 24"><path d="M12 3v18M5 8l7-5 7 5M5 16l7 5 7-5"/></svg></span>
        <h2 id="dayTitle">今日营养达成</h2><span id="dayTag" style="display:flex;gap:5px"></span></div>
      <div class="hero">
        <div class="rings" id="rings"></div>
        <div class="ringL" id="ringL"></div>
      </div>
      <div class="kpi" id="kpi"></div>
      <div class="mc" id="mc"></div>
    </section>

    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#FF9A3C,#FFB766)"><svg viewBox="0 0 24 24"><path d="M21.2 15.9A10 10 0 1 1 8.1 2.8M22 12A10 10 0 0 0 12 2v10z"/></svg></span>
        <h2>三大营养素供能比</h2></div>
      <div class="rt" id="rt"></div>
      <div class="rtL" id="rtL"></div>
      <div class="tip" id="rtTip"></div>
    </section>

    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#00C9A7,#3FE0C2)"><svg viewBox="0 0 24 24"><path d="M3 6h18M3 12h18M3 18h12"/></svg></span>
        <h2>当日餐次明细</h2></div>
      <div id="meals"></div>
      <div class="note" id="noteBox"></div>
    </section>
  </div>

  <div class="page" id="p-trend">
    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#8E6BFF,#B39BFF)"><svg viewBox="0 0 24 24"><path d="M3 3v18h18M7 14l4-5 4 3 5-7"/></svg></span>
        <h2>近期摄入趋势</h2></div>
      <div class="sub2">
        <span class="seg" id="segRange"><button data-r="7">近 7 天</button><button data-r="14" class="on">近 14 天</button></span>
        <span class="seg" id="segMetric"><button data-m="kcal" class="on">热量</button><button data-m="p">蛋白</button><button data-m="c">碳水</button><button data-m="f">脂肪</button></span>
      </div>
      <div class="cbox" id="chart"></div>
      <div class="lg">
        <span><i class="sw" style="background:var(--kcal)"></i>全天记录</span>
        <span><i class="sw" style="background:var(--warn);opacity:.6"></i>非全天</span>
        <span><i class="sw d"></i>目标参考线</span>
        <span>点柱子可切到那天</span>
      </div>
      <div class="tip" id="trendTip"></div>
    </section>
  </div>

  <div class="page" id="p-log">
    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#FF4D4F,#FF8082)"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg></span>
        <h2>历史台账搜索</h2><span class="tg" id="resCount"></span></div>
      <div class="srch">
        <input id="q" type="search" placeholder="搜食物名 / 日期 / 餐次">
        <button id="btnClear">清空</button>
      </div>
      <div class="res" id="res"></div>
    </section>
  </div>

  <div class="page" id="p-lib">
    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#00C9A7,#3FE0C2)"><svg viewBox="0 0 24 24"><path d="M4 5h16v14H4zM4 10h16M9 5v14"/></svg></span>
        <h2>专属常吃食物库</h2><span class="tg">每 100g / 100ml</span></div>
      <div class="lib" id="lib"></div>
    </section>
  </div>

  <div class="page" id="p-me">
    <section class="card">
      <div class="ch"><span class="ic" style="background:var(--grad)"><svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg></span>
        <h2>个人档案与目标</h2></div>
      <div class="pf" id="pf"></div>
    </section>
    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#FF9A3C,#FFB766)"><svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M4 9h16"/></svg></span>
        <h2>拍照定标尺寸</h2></div>
      <div class="pf" id="cal"></div>
    </section>
    <div class="foot" id="foot"></div>
  </div>
</div>

<nav class="tabbar"><div class="tbin">
  <button class="tb2 on" data-p="today"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 3"/></svg>今日</button>
  <button class="tb2" data-p="trend"><svg viewBox="0 0 24 24"><path d="M3 3v18h18M7 14l4-5 4 3 5-7"/></svg>趋势</button>
  <button class="tb2" data-p="log"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>台账</button>
  <button class="tb2" data-p="lib"><svg viewBox="0 0 24 24"><path d="M4 5h16v14H4zM4 10h16M9 5v14"/></svg>食物库</button>
  <button class="tb2" data-p="me"><svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg>我的</button>
</div></nav>
<div class="toast" id="toast"></div>

<script src="./__DATA_FILE__"></script>
<script>
(function(){
"use strict";
var RAW = window.DIET_DATA;
var DATA_FILENAME = "__DATA_FILE__";
if(!RAW){ document.body.innerHTML = '<div class="wrap"><div class="card" style="margin-top:30px"><div class="ch"><h2>未找到数据</h2></div><div class="tip">同目录下需要有 '+DATA_FILENAME+'（内容为 window.DIET_DATA = {...}）。</div></div></div>'; return; }

var num = function(v){ var n = parseFloat(v); return isNaN(n) ? 0 : n; };
var prof = (RAW.profile && RAW.profile[0]) || {};
var TG = { kcal: num(prof["目标热量"]), p: num(prof["目标蛋白g"]), c: num(prof["目标碳水g"]), f: num(prof["目标脂肪g"]) };

function splitPlusSafe(str){
  var out=[], cur="", depth=0;
  for(var i=0;i<str.length;i++){
    var ch=str[i];
    if(ch==="("||ch==="（") depth++;
    else if((ch===")"||ch==="）")&&depth>0) depth--;
    if(ch==="+"&&depth===0){ if(cur.trim()) out.push(cur.trim()); cur=""; }
    else cur+=ch;
  }
  if(cur.trim()) out.push(cur.trim());
  return out;
}

function parseMeals(rows){
  var groups = {};
  rows.forEach(function(r){
    var raw = String(r["食物"]||"").trim();
    var parts = raw.indexOf("|")>=0 ? raw.split("|").map(function(s){return s.trim()}).filter(Boolean) : [raw];
    parts.forEach(function(p){
      var badge = r["餐次"] || "记录", body = p;
      if(p.indexOf(":")>=0 || p.indexOf("：")>=0){
        var idx = p.indexOf(":")>=0 ? p.indexOf(":") : p.indexOf("：");
        badge = p.slice(0,idx).trim(); body = p.slice(idx+1).trim();
      }
      var type = badge;
      if(badge.indexOf("早")>=0) type = "早餐";
      else if(badge.indexOf("午")>=0 && badge.indexOf("下")<0) type = "午餐";
      else if(badge.indexOf("晚")>=0) type = "晚餐";
      else if(badge.indexOf("下")>=0 || badge.indexOf("加")>=0) type = "加餐";
      if(!groups[type]) groups[type] = [];
      splitPlusSafe(body).forEach(function(itemStr){
        var gm = itemStr.match(/(?:约)?(\d+(?:\.\d+)?)\s*g/i);
        groups[type].push({ name: itemStr, grams: gm ? parseFloat(gm[1]) : null });
      });
    });
  });
  return Object.keys(groups).map(function(k){ return { type: k, items: groups[k] }; });
}

var byDate = {};
(RAW.rows || []).forEach(function(r){
  var d = String(r["日期"] || "").trim();
  if(d) (byDate[d] = byDate[d] || []).push(r);
});
var DAYS = Object.keys(byDate).sort().map(function(d){
  var list = byDate[d];
  var tots = list.filter(function(r){ return String(r["餐次"]||"").trim()==="全天合计"; });
  var ref = tots.length ? tots[tots.length-1] : null;
  var ledger = ref ? { kcal: num(ref["热量千卡"]), p: num(ref["蛋白质克"]), c: num(ref["碳水克"]), f: num(ref["脂肪克"]) } : {
    kcal: list.reduce(function(a,b){return a+num(b["热量千卡"])},0),
    p: list.reduce(function(a,b){return a+num(b["蛋白质克"])},0),
    c: list.reduce(function(a,b){return a+num(b["碳水克"])},0),
    f: list.reduce(function(a,b){return a+num(b["脂肪克"])},0)
  };
  return {
    date: d, partial: !ref,
    partialNote: ref ? "" : list.map(function(r){return r["餐次"]||""}).filter(Boolean).join(" + "),
    raw: list.map(function(r){return r["食物"]||""}).filter(Boolean).join(" | "),
    ledger: ledger,
    meals: parseMeals(list)
  };
});

var WK = ["日","一","二","三","四","五","六"];
var METRIC = {kcal:{n:"热量",u:"kcal",col:"var(--kcal)"}, p:{n:"蛋白质",u:"g",col:"var(--p)"}, c:{n:"碳水",u:"g",col:"var(--c)"}, f:{n:"脂肪",u:"g",col:"var(--f)"}};
var state = { date: DAYS.length ? DAYS[DAYS.length-1].date : null, range:14, metric:"kcal", q:"", page:"today" };
var $ = function(id){return document.getElementById(id)};
function esc(s){return String(s??"").replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}
function fmt(v,d){ if(v==null||isNaN(v))return "—"; return String(d==null?Math.round(v):+Number(v).toFixed(d)); }
function dayOf(d){ for(var i=0;i<DAYS.length;i++) if(DAYS[i].date===d) return DAYS[i]; return null; }
function wk(d){ var p=d.split("-"); return WK[new Date(+p[0],+p[1]-1,+p[2]).getDay()]; }
function md(d){ var p=d.split("-"); return (+p[1])+"月"+(+p[2])+"日"; }
function toast(t){ var el=$("toast"); el.textContent=t; el.classList.add("on"); clearTimeout(el._t); el._t=setTimeout(function(){el.classList.remove("on")},1800); }
function hl(t,q){ if(!q) return esc(t); var i=t.toLowerCase().indexOf(q.toLowerCase()); if(i<0) return esc(t); return esc(t.slice(0,i))+"<mark>"+esc(t.slice(i,i+q.length))+"</mark>"+esc(t.slice(i+q.length)); }
function safePct(v,t){ return t>0 ? v/t : 0; }
function st(v,t){ if(t<=0) return {k:"var(--sub)",t:"未设目标"}; var r=v/t; if(r<0.9) return {k:"var(--warn)",t:"还差 "+fmt(t-v)}; if(r>1.1) return {k:"var(--over)",t:"超出 "+fmt(v-t)}; return {k:"var(--ok)",t:r>=0.98?"刚好达标":"还差 "+fmt(t-v)}; }

function renderStrip(){
  $("strip").innerHTML = DAYS.length ? DAYS.map(function(d){
    var p=d.date.split("-"), cls="dc"+(d.date===state.date?" on":"")+" has", t=d.partial?"部分":"";
    return '<button class="'+cls+'" data-date="'+d.date+'"><div class="w">周'+wk(d.date)+'</div><div class="d num">'+p[2]+'</div><div class="t'+(d.partial?" part":"")+'">'+t+'</div></button>';
  }).join("") : "<span style='font-size:12px;color:var(--sub)'>暂无饮食记录</span>";
}

function renderDay(){
  var d = dayOf(state.date);
  if(!d){ $("dayTitle").textContent="暂无记录"; $("rings").innerHTML=""; $("ringL").innerHTML=""; $("kpi").innerHTML=""; $("mc").innerHTML=""; $("meals").innerHTML='<div class="empty">暂无饮食明细</div>'; return; }
  var L=d.ledger;
  $("dayTitle").textContent = md(d.date)+" 周"+wk(d.date)+" · 营养达成";
  $("dayTag").innerHTML = (d.partial?'<span class="tg part">非全天</span>':'<span class="tg real">全天台账</span>');
  var S=156, cx=S/2, rings=[["kcal",cx-3,"var(--kcal)",11],["p",cx-19,"var(--p)",10],["c",cx-34,"var(--c)",10]];
  var svg='<svg width="'+S+'" height="'+S+'" viewBox="0 0 '+S+' '+S+'">';
  rings.forEach(function(r){
    var R=r[1], C=2*Math.PI*R, pct=safePct(L[r[0]],TG[r[0]]);
    svg+='<circle cx="'+cx+'" cy="'+cx+'" r="'+R+'" fill="none" stroke="var(--card2)" stroke-width="'+r[3]+'"/>';
    svg+='<circle cx="'+cx+'" cy="'+cx+'" r="'+R+'" fill="none" stroke="'+r[2]+'" stroke-width="'+r[3]+'" stroke-linecap="round" stroke-dasharray="'+C.toFixed(1)+'" stroke-dashoffset="'+(C*(1-Math.min(1,pct))).toFixed(1)+'" transform="rotate(-90 '+cx+' '+cx+')"/>';
  });
  svg+='</svg>';
  $("rings").innerHTML = svg+'<div class="mid"><div class="big num">'+fmt(L.kcal)+'</div><div class="unit">kcal 已摄入</div></div>';
  $("ringL").innerHTML = [["kcal","热量","var(--kcal)"],["p","蛋白","var(--p)"],["c","碳水","var(--c)"]].map(function(a){
    var v=L[a[0]], t=TG[a[0]], pg=t>0?fmt(v/t*100)+"%":"—";
    return '<div class="row"><i class="dot" style="background:'+a[2]+'"></i><span class="nm">'+a[1]+'</span><span class="v num">'+fmt(v, a[0]==="kcal"?0:1)+'<small> / '+(t>0?fmt(t):"—")+(a[0]==="kcal"?" kcal":" g")+'</small></span><span class="pg num" style="color:'+a[2]+'">'+pg+'</span></div>';
  }).join("");
  var sK=st(L.kcal,TG.kcal), sP=st(L.p,TG.p), sC=st(L.c,TG.c), sF=st(L.f,TG.f);
  $("kpi").innerHTML =
    '<div class="k"><i style="background:var(--kcal)"></i><span>热量差额</span><b class="num">'+(TG.kcal>0?fmt(Math.abs(TG.kcal-L.kcal)):fmt(L.kcal))+'<small>kcal</small></b><em style="color:'+sK.k+'">'+(TG.kcal>0?((L.kcal>TG.kcal?"超出 ":"还差 ")+fmt(L.kcal/TG.kcal*100)+"% 达成"):"未设目标")+'</em></div>'+
    '<div class="k"><i style="background:var(--p)"></i><span>蛋白差额</span><b class="num">'+(TG.p>0?fmt(Math.abs(TG.p-L.p),1):fmt(L.p,1))+'<small>g</small></b><em style="color:'+sP.k+'">'+sP.t+'</em></div>'+
    '<div class="k"><i style="background:var(--c)"></i><span>碳水差额</span><b class="num">'+(TG.c>0?fmt(Math.abs(TG.c-L.c),1):fmt(L.c,1))+'<small>g</small></b><em style="color:'+sC.k+'">'+sC.t+'</em></div>'+
    '<div class="k"><i style="background:var(--f)"></i><span>脂肪差额</span><b class="num">'+(TG.f>0?fmt(Math.abs(TG.f-L.f),1):fmt(L.f,1))+'<small>g</small></b><em style="color:'+sF.k+'">'+sF.t+'</em></div>';
  $("mc").innerHTML = [["p","蛋白质"],["c","碳水"],["f","脂肪"]].map(function(a){
    var k=a[0], v=L[k], t=TG[k], s=st(v,t), r=safePct(v,t);
    return '<div class="mc"><div class="r"><span class="nm">'+a[1]+'</span><span class="v num" style="color:var(--'+k+')">'+fmt(v,1)+'<small> g</small></span><span class="tg num">目标 '+(t>0?fmt(t)+" g":"未设")+'</span></div><div class="bar"><i style="width:'+Math.min(100,r*100).toFixed(1)+'%;background:var(--'+k+')"></i></div><div class="f"><span>达成 <b class="num">'+(t>0?fmt(r*100)+"%":"—")+'</b></span><span><b style="color:'+s.k+'">'+s.t+(t>0?" g":"")+'</b></span></div></div>';
  }).join("");
  var kp=L.p*4,kc=L.c*4,kf=L.f*9,sum=kp+kc+kf||1, rp=kp/sum*100, rc=kc/sum*100, rf=kf/sum*100;
  $("rt").innerHTML='<i style="width:'+rp.toFixed(1)+'%;background:var(--p)"></i><i style="width:'+rc.toFixed(1)+'%;background:var(--c)"></i><i style="width:'+rf.toFixed(1)+'%;background:var(--f)"></i>';
  $("rtL").innerHTML=[["蛋白",rp,"var(--p)"],["碳水",rc,"var(--c)"],["脂肪",rf,"var(--f)"]].map(function(a){ return '<div><span>'+a[0]+'</span><b class="num" style="color:'+a[2]+'">'+fmt(a[1],1)+'%</b></div>'; }).join("");
  $("rtTip").innerHTML="按 4 / 4 / 9 kcal 每克换算，供能合计 <b class='num'>"+fmt(sum)+" kcal</b>"+(d.partial?"；<b>当日为非全天记录，占比仅供参考。</b>":"。");
  var order=["早餐","午餐","加餐","晚餐"];
  var meals=(d.meals||[]).slice().sort(function(a,b){ var ia=order.indexOf(a.type), ib=order.indexOf(b.type); return (ia<0?99:ia)-(ib<0?99:ib); });
  var bg={早餐:"linear-gradient(135deg,#FF9A3C,#FFB766)",午餐:"linear-gradient(135deg,#0A59F7,#3D7EFF)",加餐:"linear-gradient(135deg,#00C9A7,#3FE0C2)",晚餐:"linear-gradient(135deg,#8E6BFF,#B39BFF)"};
  $("meals").innerHTML = meals.map(function(m){
    return '<div class="meal"><div class="mh"><span class="badge" style="background:'+(bg[m.type]||"var(--blue)")+'">'+esc(m.type)+'</span><span class="mk num">共 <b>'+m.items.length+'</b> 项</span></div>'+
      m.items.map(function(i){ return '<div class="fd"><div class="fn">'+esc(i.name)+'</div><div class="fg num">'+(i.grams!=null?fmt(i.grams,1)+' g':'')+'</div></div>'; }).join("")+'</div>';
  }).join("");
  var nt="";
  if(d.partial) nt+='<b>非全天：</b>'+esc(d.partialNote)+"<br>";
  if(d.raw) nt+='<b>记录原文：</b>'+esc(d.raw);
  $("noteBox").innerHTML=nt; $("noteBox").style.display=nt?"block":"none";
}

function renderChart(){
  var list=DAYS.slice(-state.range);
  if(!list.length){ $("chart").innerHTML='<div class="empty">暂无趋势数据</div>'; $("trendTip").textContent=""; return; }
  var M=METRIC[state.metric], target=TG[state.metric], W=860, H=270, padL=46, padR=14, padT=28, padB=46;
  var max=Math.max(target*1.15, Math.max.apply(null,list.map(function(d){return d.ledger[state.metric]}))*1.12, 100);
  var n=list.length, bw=(W-padL-padR)/n, bar=Math.min(32,bw*0.56), y=function(v){return padT+(H-padT-padB)*(1-v/max)};
  var s='<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMid meet">';
  for(var i=0;i<=4;i++){ var v=max*i/4, yy=y(v); s+='<line x1="'+padL+'" y1="'+yy.toFixed(1)+'" x2="'+(W-padR)+'" y2="'+yy.toFixed(1)+'" stroke="var(--line)" stroke-width="1"/><text x="'+(padL-8)+'" y="'+(yy+4).toFixed(1)+'" text-anchor="end" font-size="11" fill="var(--sub2)">'+fmt(v)+'</text>'; }
  if(target>0){ var ty=y(target); s+='<line x1="'+padL+'" y1="'+ty.toFixed(1)+'" x2="'+(W-padR)+'" y2="'+ty.toFixed(1)+'" stroke="var(--sub)" stroke-width="1.5" stroke-dasharray="5 4"/><text x="'+(padL+4)+'" y="'+(ty-6).toFixed(1)+'" text-anchor="start" font-size="11" font-weight="700" fill="var(--sub)">目标 '+fmt(target)+' '+M.u+'</text>'; }
  list.forEach(function(d,i){
    var v=d.ledger[state.metric], cx=padL+bw*i+bw/2, x=cx-bar/2, yy=y(v), h=H-padB-yy, sel=d.date===state.date, p=d.date.split("-");
    s+='<g data-date="'+d.date+'" style="cursor:pointer"><rect x="'+(padL+bw*i)+'" y="'+padT+'" width="'+bw+'" height="'+(H-padT-padB)+'" fill="transparent"/><rect x="'+x.toFixed(1)+'" y="'+yy.toFixed(1)+'" width="'+bar.toFixed(1)+'" height="'+h.toFixed(1)+'" rx="5" fill="'+M.col+'" opacity="'+(d.partial?0.55:1)+'"/>';
    if(sel) s+='<rect x="'+(x-3).toFixed(1)+'" y="'+(yy-3).toFixed(1)+'" width="'+(bar+6).toFixed(1)+'" height="'+(h+3).toFixed(1)+'" rx="7" fill="none" stroke="var(--blue)" stroke-width="2.5"/>';
    s+='<text x="'+cx.toFixed(1)+'" y="'+(yy-8).toFixed(1)+'" text-anchor="middle" font-size="10.5" font-weight="'+(sel?800:600)+'" fill="'+(sel?"var(--text)":"var(--sub)")+'">'+fmt(v)+'</text><text x="'+cx.toFixed(1)+'" y="'+(H-padB+17)+'" text-anchor="middle" font-size="11.5" font-weight="'+(sel?800:600)+'" fill="'+(sel?"var(--blue)":"var(--sub)")+'">'+p[2]+'</text><text x="'+cx.toFixed(1)+'" y="'+(H-padB+31)+'" text-anchor="middle" font-size="10" fill="var(--sub2)">'+(d.partial?"部分":"周"+wk(d.date))+'</text></g>';
  });
  s+='</svg>';
  $("chart").innerHTML=s;
  var fullCnt=0, hit=0;
  DAYS.forEach(function(d){ if(!d.partial){ fullCnt++; if(target>0 && d.ledger[state.metric]>=target*0.9 && d.ledger[state.metric]<=target*1.1) hit++; } });
  $("trendTip").innerHTML="<b>说明：</b>共记录 "+DAYS.length+" 天，其中 "+fullCnt+" 天为全天记录"+(target>0?("，达标（目标 ±10%）"+hit+" 天。"):"。");
}

function renderLib(){
  var items = RAW.custom_foods || [];
  $("lib").innerHTML = items.length ? items.map(function(f){
    return '<div class="li"><div class="lt"><span class="ln">'+esc(f["食物"])+'</span><span class="sc label">专属标签</span></div><div class="lm num"><div class="pk"><span>热量 kcal</span><b>'+fmt(f["热量"])+'</b></div><div class="pp"><span>蛋白 g</span><b>'+fmt(f["蛋白"],1)+'</b></div><div class="pc"><span>碳水 g</span><b>'+fmt(f["碳水"],1)+'</b></div><div class="pf"><span>脂肪 g</span><b>'+fmt(f["脂肪"],1)+'</b></div></div>'+(f["备注"]?'<div class="lnt">'+esc(f["备注"])+'</div>':'')+'</div>';
  }).join("") : '<div class="empty">暂无专属常吃食物，拍一张蛋白粉或燕麦标签即可存入 '+esc(DATA_FILENAME)+'</div>';
}

function renderProfile(){
  var items = [
    ["记录人", prof["记录人"]||"—", ""],
    ["目标方向", prof["目标方向"]||"—", ""],
    ["性别", prof["性别"]||"—", ""],
    ["身高", prof["身高cm"]||"—", prof["身高cm"]?" cm":""],
    ["体重", prof["体重kg"]||"—", prof["体重kg"]?" kg":""],
    ["目标热量", TG.kcal>0?TG.kcal:"—", TG.kcal>0?" kcal":""],
    ["目标蛋白", TG.p>0?TG.p:"—", TG.p>0?" g":""],
    ["目标碳水", TG.c>0?TG.c:"—", TG.c>0?" g":""],
    ["目标脂肪", TG.f>0?TG.f:"—", TG.f>0?" g":""],
    ["训练频率", prof["训练频率与时长"]||"—", ""],
    ["忌口/过敏", prof["忌口/过敏/素食"]||"—", ""],
  ];
  $("pf").innerHTML = items.map(function(it){
    var isSm = it[0]==="训练频率" || it[0]==="忌口/过敏";
    return '<div><span>'+it[0]+'</span><b class="'+(isSm?"sm":"num")+'">'+esc(it[1])+(it[2]?'<small>'+it[2]+'</small>':'')+'</b></div>';
  }).join("");
  var cal = [
    ["手机长", prof["手机长cm"], "cm"],
    ["手机宽", prof["手机宽cm"], "cm"],
    ["中指第一节", prof["中指第一节cm"], "cm"],
    ["中指全长", prof["中指全长cm"], "cm"],
    ["定标日期", prof["定标日期"], ""],
  ];
  $("cal").innerHTML = cal.map(function(c){
    return '<div><span>'+c[0]+'</span><b class="num">'+(c[1]?'<span></span>'+esc(c[1])+(c[2]?'<small> '+c[2]+'</small>':''):'<small style="font-size:12.5px">未填</small>')+'</b></div>';
  }).join("");
  $("sub").textContent = (prof["记录人"]||"未建档")+" · "+(prof["目标方向"]||"健康饮食")+" · 数据源 "+DATA_FILENAME;
  $("foot").innerHTML = "本看板只做记录与对照，不替代医生或注册营养师的专业判断。";
}

function renderSearch(){
  var q=state.q.trim(), list=DAYS.filter(function(d){
    if(!q) return true;
    var hay=d.date+" "+md(d.date)+" 周"+wk(d.date)+" "+d.raw;
    return hay.toLowerCase().indexOf(q.toLowerCase())>=0;
  }).slice().reverse();
  $("resCount").textContent=list.length+" / "+DAYS.length+" 天";
  if(!list.length){ $("res").innerHTML='<div class="empty">没有匹配「'+esc(q)+'」的记录</div>'; return; }
  $("res").innerHTML=list.map(function(d){
    var L=d.ledger, b=d.partial?'<span class="sc estimate">非全天</span>':'<span class="sc label">全天</span>';
    return '<div class="rz'+(d.date===state.date?" on":"")+'" data-date="'+d.date+'"><div class="rh"><span class="rd num">'+hl(d.date,q)+'</span><span class="rw">周'+wk(d.date)+'</span>'+b+'<span class="rm num"><b>'+fmt(L.kcal)+'</b> kcal · 蛋白 <b>'+fmt(L.p,1)+'</b> · 碳水 <b>'+fmt(L.c,1)+'</b> · 脂肪 <b>'+fmt(L.f,1)+'</b> g</span></div><div class="rt">'+hl(d.raw,q)+'</div></div>';
  }).join("");
}

function renderAll(){ renderStrip(); renderDay(); renderChart(); renderLib(); renderProfile(); renderSearch(); }
function go(date){ state.date=date; renderStrip(); renderDay(); renderChart(); renderSearch(); var c=document.querySelector('.dc[data-date="'+date+'"]'); if(c&&c.scrollIntoView) c.scrollIntoView({block:"nearest",inline:"center",behavior:"smooth"}); }
$("strip").addEventListener("click",function(e){var el=e.target.closest("[data-date]"); if(el) go(el.dataset.date)});
$("chart").addEventListener("click",function(e){var el=e.target.closest("[data-date]"); if(el) go(el.dataset.date)});
$("res").addEventListener("click",function(e){var el=e.target.closest("[data-date]"); if(el){go(el.dataset.date); switchPage("today");}});
function seg(id,key,fn){ $(id).addEventListener("click",function(e){var b=e.target.closest("button"); if(!b)return; [].forEach.call(this.children,function(c){c.classList.toggle("on",c===b)}); state[key]=b.dataset[key==="range"?"r":"m"]; fn(); }); }
seg("segRange","range",renderChart); seg("segMetric","metric",renderChart);
$("q").addEventListener("input",function(){state.q=this.value; renderSearch()});
$("btnClear").addEventListener("click",function(){$("q").value=""; state.q=""; renderSearch()});
function switchPage(p){ state.page=p; [].forEach.call(document.querySelectorAll(".page"),function(el){el.classList.toggle("on",el.id==="p-"+p)}); [].forEach.call(document.querySelectorAll(".tb2"),function(el){el.classList.toggle("on",el.dataset.p===p)}); window.scrollTo({top:0,behavior:"smooth"}); }
document.querySelector(".tbin").addEventListener("click",function(e){var b=e.target.closest(".tb2"); if(b) switchPage(b.dataset.p)});
$("btnTheme").addEventListener("click",function(){ var cur=document.documentElement.getAttribute("data-theme")==="dark"?"light":"dark"; document.documentElement.setAttribute("data-theme",cur); try{localStorage.setItem("diet-theme-energy",cur)}catch(e){} });
try{var t=localStorage.getItem("diet-theme-energy"); if(t) document.documentElement.setAttribute("data-theme",t);}catch(e){}
$("btnExport").addEventListener("click",function(){
  var head="// 健身饮食独立数据库（方案 B：修改本文件后，刷新 HTML 看板即可生效）\nwindow.DIET_DATA = ";
  var blob=new Blob([head+JSON.stringify(RAW,null,2)+";\n"],{type:"text/javascript;charset=utf-8"});
  var a=document.createElement("a"); a.href=URL.createObjectURL(blob); a.download=DATA_FILENAME; document.body.appendChild(a); a.click();
  setTimeout(function(){URL.revokeObjectURL(a.href); a.remove()},500);
  toast("已导出 "+DATA_FILENAME+"（"+DAYS.length+" 天记录）");
});
renderAll();
var last=document.querySelector(".dc.on");
if(last&&last.scrollIntoView) setTimeout(function(){last.scrollIntoView({block:"nearest",inline:"end"})},30);
})();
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
