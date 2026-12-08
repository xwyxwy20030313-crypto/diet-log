#!/usr/bin/env python3
"""健身饮食前后端分离引擎（方案 B：独立 diet_data.js 数据库 + 极简趋势版/运动能量盘版双主题 HTML 前端）。"""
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


MINIMAL_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__</title>
<style>
  :root {
    --bg: #F2F2F7;
    --card: #FFFFFF;
    --text: #000000;
    --text-2: #3C3C43;
    --text-3: #8E8E93;
    --sep: rgba(60, 60, 67, 0.16);
    --accent-red: #FF2D55;
    --accent-orange: #FF9500;
    --accent-green: #34C759;
    --accent-blue: #007AFF;
    --radius: 16px;
  }
  [data-theme="dark"] {
    --bg: #000000;
    --card: #1C1C1E;
    --text: #FFFFFF;
    --text-2: #EBEBF5;
    --text-3: #8E8E93;
    --sep: rgba(84, 84, 88, 0.45);
  }
  * { box-sizing: border-box; -webkit-font-smoothing: antialiased; }
  body {
    margin: 0; padding: 28px 18px 64px;
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "SF Pro Text", "PingFang SC", sans-serif;
    background: var(--bg); color: var(--text);
  }
  .page { max-width: 820px; margin: 0 auto; display: flex; flex-direction: column; gap: 22px; }
  .nav-head { display: flex; justify-content: space-between; align-items: center; }
  .nav-head h1 { margin: 0; font-size: 34px; font-weight: 700; letter-spacing: -0.8px; }
  .nav-right { display: flex; align-items: center; gap: 10px; }
  .avatar {
    width: 34px; height: 34px; border-radius: 50%; background: var(--accent-blue); color: #fff;
    display: flex; align-items: center; justify-content: center; font-weight: 700; font-size: 14px;
  }
  .pill-btn {
    border: none; background: var(--card); color: var(--accent-blue); padding: 7px 13px;
    border-radius: 999px; font-size: 13px; font-weight: 600; cursor: pointer;
  }
  .sec-hd { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: -10px; padding: 0 4px; }
  .sec-hd h2 { margin: 0; font-size: 20px; font-weight: 700; letter-spacing: -0.4px; }
  .seg-dates {
    display: flex; background: rgba(118,118,128,0.12); padding: 3px; border-radius: 10px; gap: 2px; overflow-x: auto;
  }
  .seg-d {
    flex: 1; border: none; background: transparent; color: var(--text); padding: 6px 10px;
    border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer; white-space: nowrap;
  }
  .seg-d.active { background: var(--card); box-shadow: 0 2px 6px rgba(0,0,0,0.08); }
  .pinned-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }
  @media (max-width: 640px) { .pinned-grid { grid-template-columns: 1fr; } }
  .health-card {
    background: var(--card); border-radius: var(--radius); padding: 14px 16px;
    display: flex; flex-direction: column; justify-content: space-between; gap: 12px;
    cursor: pointer; transition: transform .12s;
  }
  .health-card:active { transform: scale(0.985); }
  .hc-top { display: flex; justify-content: space-between; align-items: center; font-size: 13px; font-weight: 600; }
  .hc-cat { display: flex; align-items: center; gap: 6px; }
  .hc-dot { width: 8px; height: 8px; border-radius: 50%; }
  .hc-time { font-size: 12px; color: var(--text-3); font-weight: 500; }
  .hc-body { display: flex; justify-content: space-between; align-items: flex-end; gap: 10px; }
  .hc-val { font-family: "SF Pro Rounded", -apple-system, sans-serif; font-size: 30px; font-weight: 700; letter-spacing: -0.8px; line-height: 1; }
  .hc-unit { font-size: 14px; font-weight: 600; color: var(--text-3); margin-left: 3px; }
  .hc-sub { font-size: 12px; color: var(--text-3); margin-top: 5px; }
  .spark { width: 92px; height: 38px; flex-shrink: 0; }
  .chart-card { background: var(--card); border-radius: var(--radius); padding: 18px 20px; }
  .cc-meta { font-size: 12px; font-weight: 600; color: var(--text-3); text-transform: uppercase; letter-spacing: 0.4px; }
  .cc-big { font-family: "SF Pro Rounded", -apple-system, sans-serif; font-size: 28px; font-weight: 700; margin: 4px 0 2px; }
  .cc-big span { font-size: 14px; color: var(--text-3); font-weight: 600; margin-left: 4px; }
  .cc-range { font-size: 13px; color: var(--text-3); margin-bottom: 14px; }
  .main-chart { width: 100%; height: 175px; overflow: visible; }
  .ios-list { background: var(--card); border-radius: var(--radius); overflow: hidden; }
  .ios-row {
    padding: 13px 16px; display: flex; justify-content: space-between; align-items: flex-start; gap: 14px; position: relative;
  }
  .ios-row + .ios-row::before {
    content: ""; position: absolute; top: 0; left: 16px; right: 0; height: 0.5px; background: var(--sep);
  }
  .ios-label { font-size: 14px; font-weight: 600; min-width: 92px; }
  .ios-val { font-size: 14px; color: var(--text-2); line-height: 1.5; flex: 1; text-align: left; }
  .ios-right { font-size: 13px; color: var(--text-3); white-space: nowrap; }
</style>
</head>
<body>
<div class="page">
  <div class="nav-head">
    <h1>摘要</h1>
    <div class="nav-right">
      <button class="pill-btn" onclick="downloadDataJs()">导出 __DATA_FILE__</button>
      <button class="pill-btn" id="themeBtn" onclick="toggleTheme()">深色</button>
      <div class="avatar" id="avatarChar">U</div>
    </div>
  </div>
  <div class="seg-dates" id="dateSeg"></div>
  <div class="sec-hd">
    <h2>置顶项目</h2>
    <span style="font-size:13px;color:var(--text-3)" id="goalBadge">饮食摘要</span>
  </div>
  <div class="pinned-grid" id="pinnedGrid"></div>
  <div class="sec-hd">
    <h2>趋势</h2>
    <span style="font-size:13px;color:var(--text-3)">点击上方营养卡片切换指标</span>
  </div>
  <div class="chart-card">
    <div class="cc-meta" id="chartMetricName">膳食能量</div>
    <div class="cc-big" id="chartAvg">-</div>
    <div class="cc-range" id="chartRange">近期记录平均值</div>
    <svg class="main-chart" id="detailChart"></svg>
  </div>
  <div class="sec-hd">
    <h2>当日膳食明细</h2>
    <span style="font-size:13px;color:var(--text-3)" id="mealDateSub">-</span>
  </div>
  <div class="ios-list" id="mealList"></div>
  <div class="sec-hd">
    <h2>专属常吃食物库</h2>
    <span style="font-size:13px;color:var(--text-3)">每 100g 实拍标签</span>
  </div>
  <div class="ios-list" id="foodList"></div>
  <div class="sec-hd">
    <h2>健康详细信息</h2>
    <span style="font-size:13px;color:var(--text-3)">档案与定标</span>
  </div>
  <div class="ios-list" id="profileList"></div>
</div>
<script src="./__DATA_FILE__"></script>
<script>
const DATA = window.DIET_DATA || { profile: [], custom_foods: [], rows: [] };
const DATA_FILENAME = "__DATA_FILE__";
const num = v => { const n = parseFloat(v); return isNaN(n) ? 0 : n; };
const fmt = v => (v == null || v === "") ? "-" : (Number.isInteger(Number(v)) ? Number(v).toLocaleString("en-US") : Number(v).toFixed(1));
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let daily = [], selDate = null, activeMetric = "kcal";
const METRICS = [
  { key: "kcal", name: "膳食能量", unit: "千卡", color: "var(--accent-red)", targetKey: "目标热量" },
  { key: "pro", name: "蛋白质", unit: "克", color: "var(--accent-green)", targetKey: "目标蛋白g" },
  { key: "carb", name: "碳水化合物", unit: "克", color: "var(--accent-orange)", targetKey: "目标碳水g" },
  { key: "fat", name: "总脂肪", unit: "克", color: "var(--accent-blue)", targetKey: "目标脂肪g" },
];
function buildDaily() {
  const map = {};
  (DATA.rows || []).forEach(r => { const d = (r["日期"] || "").trim(); if (d) (map[d] = map[d] || []).push(r); });
  daily = Object.keys(map).sort().reverse().map(d => {
    const arr = map[d];
    const tot = arr.filter(x => (x["餐次"] || "").trim() === "全天合计");
    const ref = tot.length ? tot[tot.length - 1] : null;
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
function miniSpark(key, color) {
  const arr = [...daily].slice(0, 7).reverse();
  if (!arr.length) return "";
  const maxV = Math.max(...arr.map(d => d[key]), 1), bw = 9, gap = 4;
  return arr.map((d, i) => {
    const h = Math.max(4, Math.round(d[key] / maxV * 32)), isSel = d.date === selDate;
    return `<rect x="${i*(bw+gap)}" y="${36-h}" width="${bw}" height="${h}" rx="3" fill="${isSel ? color : 'rgba(142,142,147,0.28)'}"/>`;
  }).join("");
}
function render() {
  const prof = (DATA.profile || [])[0] || {};
  document.getElementById("avatarChar").textContent = (prof["记录人"] || "U").slice(0, 1).toUpperCase();
  document.getElementById("goalBadge").textContent = [prof["记录人"], prof["目标方向"], prof["体重kg"] ? prof["体重kg"] + "kg" : ""].filter(Boolean).join(" · ") || "健康摘要";
  document.getElementById("dateSeg").innerHTML = daily.length ? daily.map(d =>
    `<button class="seg-d ${d.date===selDate?'active':''}" onclick="pickDate('${d.date}')">${esc(d.date)}</button>`
  ).join("") : "<div style='padding:6px 10px;font-size:13px;color:var(--text-3)'>暂无记录</div>";
  const cur = daily.find(d => d.date === selDate) || { date: "-", kcal: 0, pro: 0, carb: 0, fat: 0, rows: [] };
  document.getElementById("pinnedGrid").innerHTML = METRICS.map(m => {
    const val = cur[m.key], target = num(prof[m.targetKey]);
    const diff = target > 0 ? target - val : null;
    const sub = diff === null ? "未设每日目标" : (diff >= 0 ? `距目标还差 ${fmt(diff)} ${m.unit}` : `超出目标 ${fmt(Math.abs(diff))} ${m.unit}`);
    const ring = activeMetric === m.key ? `outline: 2px solid ${m.color};` : "";
    return `<div class="health-card" style="${ring}" onclick="pickMetric('${m.key}')">
      <div class="hc-top"><span class="hc-cat" style="color:${m.color}"><i class="hc-dot" style="background:${m.color}"></i>${m.name}</span><span class="hc-time">${cur.date === "-" ? "-" : cur.date.slice(5)} &rsaquo;</span></div>
      <div class="hc-body"><div><div><span class="hc-val">${fmt(val)}</span><span class="hc-unit">${m.unit}</span></div><div class="hc-sub">${sub}</div></div><svg class="spark" viewBox="0 0 92 38">${miniSpark(m.key, m.color)}</svg></div>
    </div>`;
  }).join("");
  const m = METRICS.find(x => x.key === activeMetric) || METRICS[0];
  const list = [...daily].slice(0, 14).reverse();
  const avg = list.length ? list.reduce((a,b)=>a+b[m.key],0) / list.length : 0;
  const target = num(prof[m.targetKey]);
  document.getElementById("chartMetricName").textContent = m.name;
  document.getElementById("chartAvg").innerHTML = `平均 ${fmt(avg)}<span>${m.unit}/天</span>`;
  document.getElementById("chartRange").textContent = `共 ${list.length} 天记录 · 每日目标 ${target > 0 ? fmt(target) + ' ' + m.unit : '未设'}`;
  const maxV = Math.max(target * 1.15, ...list.map(d => d[m.key]), 10);
  const w = 760, h = 165, padL = 10, padR = 44, padT = 14, padB = 24, cw = w - padL - padR, ch = h - padT - padB;
  const step = cw / Math.max(1, list.length), bw = Math.min(34, step * 0.45);
  let svg = "";
  [0, 0.5, 1].forEach(ratio => {
    const gy = padT + ch * (1 - ratio);
    svg += `<line x1="${padL}" y1="${gy}" x2="${w-padR}" y2="${gy}" stroke="var(--sep)" stroke-width="1"/>`;
    svg += `<text x="${w-padR+6}" y="${gy+4}" font-size="11" fill="var(--text-3)">${fmt(Math.round(maxV * ratio))}</text>`;
  });
  if (target > 0) {
    const ty = padT + ch * (1 - target / maxV);
    svg += `<line x1="${padL}" y1="${ty}" x2="${w-padR}" y2="${ty}" stroke="${m.color}" stroke-dasharray="4 4" stroke-width="1.4" opacity="0.75"/>`;
  }
  list.forEach((d, i) => {
    const bh = Math.max(5, ch * (d[m.key] / maxV)), x = padL + i * step + (step - bw) / 2, y = padT + ch - bh, isSel = d.date === selDate;
    svg += `<g style="cursor:pointer" onclick="pickDate('${d.date}')"><rect x="${x}" y="${y}" width="${bw}" height="${bh}" rx="6" fill="${m.color}" opacity="${isSel ? 1 : 0.35}"/><text x="${x+bw/2}" y="${h-6}" text-anchor="middle" font-size="11" fill="${isSel?'var(--text)':'var(--text-3)'}" font-weight="${isSel?'700':'500'}">${d.date.slice(5)}</text></g>`;
  });
  document.getElementById("detailChart").setAttribute("viewBox", `0 0 ${w} ${h}`);
  document.getElementById("detailChart").innerHTML = svg;
  document.getElementById("mealDateSub").textContent = cur.date;
  const meals = [];
  cur.rows.forEach(r => {
    const raw = String(r["食物"] || "");
    (raw.includes("|") ? raw.split("|").map(s=>s.trim()).filter(Boolean) : [raw]).forEach(p => {
      let head = r["餐次"] || "记录", body = p;
      if (p.includes(":") || p.includes("：")) { const i = p.includes(":") ? p.indexOf(":") : p.indexOf("："); head = p.slice(0, i).trim(); body = p.slice(i+1).trim(); }
      meals.push({ head, body });
    });
  });
  document.getElementById("mealList").innerHTML = meals.length ? meals.map(it => `<div class="ios-row"><div class="ios-label">${esc(it.head)}</div><div class="ios-val">${esc(it.body)}</div></div>`).join("") : "<div class='ios-row'><div class='ios-val' style='color:var(--text-3)'>暂无餐次记录</div></div>";
  document.getElementById("foodList").innerHTML = (DATA.custom_foods || []).length ? DATA.custom_foods.map(f => `<div class="ios-row"><div class="ios-label" style="min-width:150px">${esc(f["食物"])}</div><div class="ios-val">蛋白 ${fmt(f["蛋白"])}g · 碳水 ${fmt(f["碳水"])}g · 脂肪 ${fmt(f["脂肪"])}g<div style="font-size:12px;color:var(--text-3);margin-top:2px">${esc(f["备注"])}</div></div><div class="ios-right">${fmt(f["热量"])} 千卡</div></div>`).join("") : "<div class='ios-row'><div class='ios-val' style='color:var(--text-3)'>暂无常吃食物标签，拍一张包装营养成分表即可存入</div></div>";
  const pKeys = ["记录人","目标方向","性别","年龄","身高cm","体重kg","训练频率与时长","忌口/过敏/素食","中指第一节cm","手机长cm","手机宽cm","中指全长cm"];
  const pRows = pKeys.filter(k=>prof[k] !== undefined && prof[k] !== "");
  document.getElementById("profileList").innerHTML = pRows.length ? pRows.map(k => `<div class="ios-row"><div class="ios-label">${k}</div><div class="ios-val" style="text-align:right;color:var(--text-3)">${esc(prof[k])}</div></div>`).join("") : "<div class='ios-row'><div class='ios-val' style='color:var(--text-3)'>暂无档案数据</div></div>";
}
function pickDate(d) { selDate = d; render(); }
function pickMetric(k) { activeMetric = k; render(); }
function toggleTheme() { const d = document.documentElement.getAttribute("data-theme") === "dark"; document.documentElement.setAttribute("data-theme", d ? "light" : "dark"); document.getElementById("themeBtn").textContent = d ? "深色" : "浅色"; }
function downloadDataJs() { const b = new Blob(["window.DIET_DATA = " + JSON.stringify(DATA, null, 2) + ";\\n"], {type:"application/javascript"}); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = DATA_FILENAME; a.click(); }
buildDaily(); render();
</script>
</body>
</html>
"""

ENERGY_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>__TITLE__</title>
<style>
  :root {
    --bg: #F1F3F5; --card: #FFFFFF; --soft: #F7F8FA; --text: #182431; --text-2: #55606E; --text-3: #8A94A6; --line: #E5E8EE;
    --energy-orange: #FF6B2B; --energy-orange-soft: #FFF1EB; --energy-green: #00C48C; --energy-green-soft: #E6F9F3;
    --energy-blue: #0A59F7; --energy-blue-soft: #E8F1FF; --energy-amber-soft: #FFF8E6; --radius: 22px;
  }
  * { box-sizing: border-box; -webkit-font-smoothing: antialiased; }
  body { margin: 0; padding: 24px 18px 60px; font-family: "PingFang SC", -apple-system, BlinkMacSystemFont, sans-serif; background: var(--bg); color: var(--text); }
  .wrap { max-width: 980px; margin: 0 auto; display: flex; flex-direction: column; gap: 16px; }
  .header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
  .brand { display: flex; align-items: center; gap: 10px; }
  .clover { width: 36px; height: 36px; border-radius: 12px; background: linear-gradient(135deg, #FF7A33 0%, #FF4D4F 100%); display: flex; align-items: center; justify-content: center; color: #fff; font-weight: 800; font-size: 16px; }
  .brand h1 { margin: 0; font-size: 20px; font-weight: 700; }
  .brand .sub { font-size: 12px; color: var(--text-3); margin-top: 2px; }
  .btn { border: none; background: var(--card); color: var(--text); padding: 8px 14px; border-radius: 999px; font-size: 13px; font-weight: 600; cursor: pointer; }
  .btn.orange { background: linear-gradient(135deg, #FF7A33, #FF5722); color: #fff; }
  .date-bar { display: flex; gap: 8px; overflow-x: auto; padding-bottom: 2px; }
  .date-chip { flex: 0 0 auto; border: none; background: var(--card); color: var(--text-2); padding: 8px 16px; border-radius: 999px; font-size: 13px; font-weight: 600; cursor: pointer; }
  .date-chip.active { background: var(--energy-orange); color: #fff; box-shadow: 0 4px 12px rgba(255,107,43,0.28); }
  .hero { background: linear-gradient(180deg, #FFFFFF 0%, #FFFBF8 100%); border-radius: var(--radius); padding: 22px 24px; box-shadow: 0 4px 18px rgba(24,36,49,0.05); display: grid; grid-template-columns: 280px 1fr; gap: 24px; align-items: center; }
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
      <div><h1>运动健康 · 饮食管理</h1><div class="sub" id="subInfo">数据源 __DATA_FILE__</div></div>
    </div>
    <div><button class="btn orange" onclick="downloadDataJs()">导出 __DATA_FILE__</button></div>
  </div>
  <div class="date-bar" id="dateBar"></div>
  <div class="hero">
    <div class="gauge-box">
      <svg class="gauge-svg" viewBox="0 0 220 130" id="gaugeSvg"></svg>
      <div class="gauge-center"><div class="gauge-label" id="gaugeLabel">还可以吃</div><div class="gauge-num" id="gaugeNum">0</div><div class="gauge-unit">千卡</div></div>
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
    <div class="card"><div class="card-hd"><h2>今日饮食记录</h2><span class="tag orange" id="mealDateTag">-</span></div><div class="meal-stack" id="mealStack"></div></div>
    <div class="card">
      <div class="card-hd"><h2>三大营养素供能比</h2><span class="tag green">均衡分析</span></div>
      <div class="ratio-box"><svg width="108" height="108" viewBox="0 0 110 110" id="donutSvg"></svg><div class="ratio-list" id="ratioList"></div></div>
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
    <div class="pane active" id="pane-foods"><table><thead><tr><th>食物</th><th>蛋白/100g</th><th>碳水/100g</th><th>脂肪/100g</th><th>热量/100g</th><th>备注</th></tr></thead><tbody id="foodsBody"></tbody></table></div>
    <div class="pane" id="pane-profile"><div class="chips" id="profChips"></div></div>
    <div class="pane" id="pane-history"><table><thead><tr><th>日期</th><th>餐次</th><th>食物</th><th>碳水</th><th>蛋白</th><th>脂肪</th><th>热量</th></tr></thead><tbody id="histBody"></tbody></table></div>
  </div>
</div>
<script src="./__DATA_FILE__"></script>
<script>
const DATA = window.DIET_DATA || { profile: [], custom_foods: [], rows: [] };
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
    return { date: d, rows: arr, kcal: ref ? num(ref["热量千卡"]) : arr.reduce((a,b)=>a+num(b["热量千卡"]),0), pro: ref ? num(ref["蛋白质克"]) : arr.reduce((a,b)=>a+num(b["蛋白质克"]),0), carb: ref ? num(ref["碳水克"]) : arr.reduce((a,b)=>a+num(b["碳水克"]),0), fat: ref ? num(ref["脂肪克"]) : arr.reduce((a,b)=>a+num(b["脂肪克"]),0) };
  });
  selDate = daily[0]?.date || null;
}
function render() {
  const prof = (DATA.profile || [])[0] || {};
  document.getElementById("subInfo").textContent = [prof["记录人"] || "未建档", prof["目标方向"] || "健康饮食", prof["体重kg"] ? "体重 " + prof["体重kg"] + "kg" : "", "数据源 " + DATA_FILENAME].filter(Boolean).join(" · ");
  document.getElementById("dateBar").innerHTML = daily.map(d => `<button class="date-chip ${d.date===selDate?'active':''}" onclick="pick('${d.date}')">${esc(d.date)}</button>`).join("");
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
  document.getElementById("histBody").innerHTML = (DATA.rows||[]).length ? [...DATA.rows].reverse().map(r=>`<tr><td><strong>${esc(r["日期"])}</strong></td><td>${esc(r["餐次"])}</td><td>${esc(r["食物"]).replace(/\\s*\\|\\s*/g,"<br>")}</td><td>${fmt(r["碳水克"])}</td><td>${fmt(r["蛋白质克"])}</td><td>${fmt(r["脂肪克"])}</td><td><strong>${fmt(r["热量千卡"])}</strong></td></tr>`).join("") : "<tr><td colspan='7' style='color:var(--text-3)'>暂无历史台账</td></tr>";
}
function pick(d) { selDate = d; render(); }
function openPane(name, btn) { document.querySelectorAll(".tab").forEach(b=>b.classList.remove("active")); btn.classList.add("active"); document.querySelectorAll(".pane").forEach(p=>p.classList.remove("active")); document.getElementById("pane-"+name).classList.add("active"); }
function downloadDataJs() { const b = new Blob(["window.DIET_DATA = " + JSON.stringify(DATA, null, 2) + ";\\n"], {type:"application/javascript"}); const a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = DATA_FILENAME; a.click(); }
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
    parser = argparse.ArgumentParser(description="健身饮食前后端分离引擎（diet_data.js + 极简趋势版/运动能量盘版双主题 HTML）")
    parser.add_argument("--read", help="从 diet_data.js、.json 或旧版 .html 读取内置数据")
    parser.add_argument("--input", help="输入 JSON 路径（含 rows / profile / custom_foods）")
    parser.add_argument("--xlsx", help="从旧版 Excel (.xlsx) 迁移导入")
    parser.add_argument("--output", help="输出 HTML 路径（如 饮食看板.html）")
    parser.add_argument("--data", help="独立 JS 数据文件路径（默认为输出 HTML 同目录的 diet_data.js）")
    parser.add_argument("--merge", action="store_true", help="与已有 diet_data.js 增量合并")
    parser.add_argument("--theme", choices=["minimal", "energy", "both"], default="minimal", help="前端主题：minimal（极简趋势版）、energy（运动能量盘版）、both（两版都生成）")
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
        minimal_path.write_text(render_template(MINIMAL_TEMPLATE, f"{title}（极简趋势版）", data_filename), encoding="utf-8")
        energy_path.write_text(render_template(ENERGY_TEMPLATE, f"{title}（运动能量盘版）", data_filename), encoding="utf-8")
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
