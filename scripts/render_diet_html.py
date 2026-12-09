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
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>__TITLE__</title>
<style>
:root{
  --bg:#F2F2F7; --card:#FFFFFF; --card2:#F7F7FA; --text:#1C1C1E; --sub:#8E8E93; --sub2:#AEAEB2;
  --line:rgba(60,60,67,.10); --line2:rgba(60,60,67,.18);
  --accent:#FF2D55; --p:#FF9500; --c:#34C759; --f:#5856D6; --kcal:#FF2D55;
  --ok:#34C759; --warn:#FF9500; --over:#FF3B30; --info:#007AFF;
  --shadow:0 1px 2px rgba(0,0,0,.04),0 8px 24px rgba(0,0,0,.05);
  --r:22px; --r2:14px;
}
html[data-theme="dark"]{
  --bg:#000000; --card:#1C1C1E; --card2:#2C2C2E; --text:#F5F5F7; --sub:#98989F; --sub2:#636366;
  --line:rgba(235,235,245,.10); --line2:rgba(235,235,245,.20);
  --accent:#FF375F; --p:#FF9F0A; --c:#30D158; --f:#5E5CE6; --kcal:#FF375F;
  --ok:#30D158; --warn:#FF9F0A; --over:#FF453A; --info:#0A84FF;
  --shadow:0 1px 2px rgba(0,0,0,.3),0 8px 24px rgba(0,0,0,.35);
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;padding:0}
body{
  background:var(--bg); color:var(--text);
  font:15px/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Text","PingFang SC","Microsoft YaHei",system-ui,sans-serif;
  -webkit-font-smoothing:antialiased; padding-bottom:60px;
}
.num{font-variant-numeric:tabular-nums;font-feature-settings:"tnum"}
.wrap{max-width:1120px;margin:0 auto;padding:0 16px}

/* 顶部 */
header.top{position:sticky;top:0;z-index:50;background:color-mix(in srgb,var(--bg) 82%,transparent);
  backdrop-filter:saturate(180%) blur(20px);-webkit-backdrop-filter:saturate(180%) blur(20px);
  border-bottom:1px solid var(--line)}
.topbar{display:flex;align-items:center;gap:10px;padding:12px 0 10px;flex-wrap:wrap}
.topbar h1{font-size:20px;font-weight:700;letter-spacing:-.02em;margin:0;flex:1;min-width:180px}
.topbar h1 small{display:block;font-size:11px;font-weight:500;color:var(--sub);letter-spacing:0;margin-top:1px}
.btn{border:0;background:var(--card);color:var(--text);border-radius:999px;padding:8px 14px;font-size:13px;
  font-weight:600;cursor:pointer;box-shadow:var(--shadow);display:inline-flex;align-items:center;gap:6px;font-family:inherit}
.btn:active{transform:scale(.97)}
.btn.pri{background:var(--accent);color:#fff}
.btn.ghost{background:transparent;box-shadow:none;border:1px solid var(--line2);color:var(--sub)}

/* 日期条 */
.datestrip{display:flex;gap:8px;overflow-x:auto;padding:2px 0 12px;scrollbar-width:none}
.datestrip::-webkit-scrollbar{display:none}
.dchip{flex:0 0 auto;min-width:64px;padding:8px 6px;border-radius:16px;background:var(--card);
  border:1.5px solid transparent;cursor:pointer;text-align:center;box-shadow:var(--shadow);transition:.15s;position:relative}
.dchip .w{font-size:11px;color:var(--sub);font-weight:600}
.dchip .d{font-size:19px;font-weight:700;letter-spacing:-.02em;line-height:1.15}
.dchip .m{font-size:10px;color:var(--sub2)}
.dchip .bar{height:3px;border-radius:2px;background:var(--line);margin-top:6px;overflow:hidden}
.dchip .bar i{display:block;height:100%;border-radius:2px}
.dchip.on{border-color:var(--accent);background:color-mix(in srgb,var(--accent) 8%,var(--card))}
.dchip.on .d{color:var(--accent)}
.dchip.part .w::after{content:"部分";display:block;font-size:9px;color:var(--warn);font-weight:600}

/* 布局 */
.grid{display:grid;gap:16px;margin-top:16px}
@media(min-width:860px){ .g2{grid-template-columns:1.05fr 1fr} .g2b{grid-template-columns:1fr 1fr} }
.card{background:var(--card);border-radius:var(--r);padding:18px;box-shadow:var(--shadow)}
.card h2{font-size:13px;font-weight:700;color:var(--sub);margin:0 0 14px;letter-spacing:.02em;
  display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.card h2 .tag{font-size:10px;font-weight:600;padding:2px 7px;border-radius:999px;background:var(--card2);color:var(--sub)}
.card h2 .tag.part{background:color-mix(in srgb,var(--warn) 16%,transparent);color:var(--warn)}
.card h2 .tag.real{background:color-mix(in srgb,var(--ok) 16%,transparent);color:var(--ok)}
.card h2 .sp{flex:1}

/* 热量主卡 */
.hero{display:flex;gap:18px;align-items:center}
.ring{position:relative;flex:0 0 auto}
.ring svg{display:block}
.ring .mid{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.ring .big{font-size:30px;font-weight:800;letter-spacing:-.03em;line-height:1}
.ring .unit{font-size:11px;color:var(--sub);margin-top:2px;font-weight:600}
.heroR{flex:1;min-width:0}
.kv{display:flex;justify-content:space-between;align-items:baseline;padding:7px 0;border-bottom:1px solid var(--line)}
.kv:last-child{border-bottom:0}
.kv .k{color:var(--sub);font-size:13px}
.kv .v{font-weight:700;font-size:15px}
.pill{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:700}
.pill.ok{background:color-mix(in srgb,var(--ok) 15%,transparent);color:var(--ok)}
.pill.lack{background:color-mix(in srgb,var(--warn) 16%,transparent);color:var(--warn)}
.pill.over{background:color-mix(in srgb,var(--over) 15%,transparent);color:var(--over)}
.pill.none{background:var(--card2);color:var(--sub)}

/* 营养素条 */
.macros{display:grid;gap:14px}
.macro .top{display:flex;align-items:baseline;gap:6px;margin-bottom:7px}
.macro .nm{font-size:13px;font-weight:700;width:44px}
.macro .val{font-size:22px;font-weight:800;letter-spacing:-.02em}
.macro .val small{font-size:11px;font-weight:600;color:var(--sub);margin-left:2px}
.macro .tgt{margin-left:auto;font-size:12px;color:var(--sub);font-weight:600}
.track{height:10px;border-radius:999px;background:var(--card2);overflow:hidden;position:relative}
.track i{position:absolute;left:0;top:0;bottom:0;border-radius:999px;transition:width .5s cubic-bezier(.2,.8,.2,1)}
.track .mark{position:absolute;top:-3px;bottom:-3px;width:2px;background:var(--text);opacity:.35;border-radius:1px}
.macro .ft{display:flex;justify-content:space-between;margin-top:6px;font-size:11.5px;color:var(--sub)}
.macro .ft b{font-weight:700}

/* 供能比 */
.ratio{display:flex;height:14px;border-radius:999px;overflow:hidden;background:var(--card2)}
.ratio i{display:block;transition:width .5s}
.ratioL{display:flex;gap:16px;margin-top:12px;flex-wrap:wrap}
.ratioL div{display:flex;align-items:center;gap:6px;font-size:12.5px}
.dot{width:9px;height:9px;border-radius:3px;flex:0 0 auto}
.ratioL b{font-size:15px;font-weight:800}
.ratioL span{color:var(--sub)}
.hint{margin-top:12px;font-size:12px;color:var(--sub);background:var(--card2);padding:9px 12px;border-radius:12px;line-height:1.55}

/* 图表 */
.chartbox{width:100%;overflow:hidden}
.chartbox svg{display:block;width:100%;height:auto;touch-action:manipulation}
.legend{display:flex;gap:14px;flex-wrap:wrap;font-size:11.5px;color:var(--sub);margin-top:10px}
.legend span{display:flex;align-items:center;gap:5px}
.lg{width:14px;height:4px;border-radius:2px}
.lg.dash{background:repeating-linear-gradient(90deg,var(--sub) 0 4px,transparent 4px 7px);height:2px}
.seg{display:inline-flex;background:var(--card2);border-radius:10px;padding:2px}
.seg button{border:0;background:transparent;color:var(--sub);font:600 12px/1 inherit;padding:6px 11px;border-radius:8px;cursor:pointer;font-family:inherit}
.seg button.on{background:var(--card);color:var(--text);box-shadow:0 1px 3px rgba(0,0,0,.12)}

/* 餐次 */
.meals{display:grid;gap:10px}
.meal{background:var(--card2);border-radius:var(--r2);padding:12px 14px;border-left:3.5px solid var(--info)}
.meal.breakfast{border-left-color:var(--p)}
.meal.lunch{border-left-color:var(--c)}
.meal.snack{border-left-color:var(--f)}
.meal.dinner{border-left-color:var(--accent)}
.meal .mh{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.meal .mt{font-size:12.5px;font-weight:700;color:var(--sub)}
.meal .mk{font-size:11.5px;color:var(--sub);font-weight:600;margin-left:auto}
.meal .mc{font-size:13.5px;line-height:1.6;color:var(--text)}
.raw{margin-top:12px;font-size:12px;color:var(--sub);background:var(--card2);padding:10px 12px;border-radius:12px;line-height:1.6}
.raw b{color:var(--text)}

/* 列表 */
.lib{display:grid;gap:8px}
.li{background:var(--card2);border-radius:var(--r2);padding:12px 14px}
.li .lt{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.li .ln{font-size:14px;font-weight:700}
.src{font-size:10px;font-weight:700;padding:2px 7px;border-radius:999px}
.src.label{background:color-mix(in srgb,var(--ok) 16%,transparent);color:var(--ok)}
.src.estimate{background:color-mix(in srgb,var(--warn) 16%,transparent);color:var(--warn)}
.li .lmac{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:9px}
.li .lmac div{background:var(--card);border-radius:10px;padding:6px 8px;text-align:center}
.li .lmac span{display:block;font-size:10.5px;color:var(--sub);font-weight:600}
.li .lmac b{font-size:14px;font-weight:800}
.li .lmac .pk b{color:var(--kcal)} .li .lmac .pp b{color:var(--p)} .li .lmac .pc b{color:var(--c)} .li .lmac .pf b{color:var(--f)}
.li .lnote{font-size:12px;color:var(--sub);margin-top:8px;line-height:1.55}
.pf{display:grid;grid-template-columns:repeat(auto-fit,minmax(115px,1fr));gap:8px;margin-bottom:12px}
.pf div{background:var(--card2);border-radius:var(--r2);padding:10px 12px}
.pf span{display:block;font-size:11px;color:var(--sub);font-weight:600}
.pf b{font-size:16px;font-weight:800}
.pf b small{font-size:11px;color:var(--sub);font-weight:600}

/* 搜索 */
.search{display:flex;gap:8px;margin-bottom:12px;flex-wrap:wrap}
.search input{flex:1;min-width:180px;border:1px solid var(--line2);background:var(--card2);color:var(--text);
  border-radius:12px;padding:10px 14px;font-size:14px;font-family:inherit;outline:none}
.search input:focus{border-color:var(--accent)}
.res{display:grid;gap:8px;max-height:460px;overflow:auto;padding-right:2px}
.rz{background:var(--card2);border-radius:var(--r2);padding:12px 14px;cursor:pointer;border:1.5px solid transparent;transition:.15s}
.rz:hover{border-color:var(--line2)}
.rz.on{border-color:var(--accent)}
.rz .rh{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.rz .rd{font-size:14px;font-weight:800}
.rz .rw{font-size:11.5px;color:var(--sub);font-weight:600}
.rz .rt{font-size:12.5px;color:var(--sub);margin-top:6px;line-height:1.6}
.rz .rt b{color:var(--text)}
mark{background:color-mix(in srgb,var(--accent) 22%,transparent);color:inherit;border-radius:3px;padding:0 2px}
.empty{text-align:center;color:var(--sub);font-size:13px;padding:30px 10px}

footer{color:var(--sub2);font-size:11.5px;text-align:center;margin-top:24px;line-height:1.7;padding:0 16px}
.toast{position:fixed;left:50%;bottom:28px;transform:translate(-50%,20px);background:var(--text);color:var(--bg);
  padding:10px 18px;border-radius:999px;font-size:13px;font-weight:600;opacity:0;pointer-events:none;transition:.25s;z-index:99}
.toast.on{opacity:1;transform:translate(-50%,0)}

/* 弹窗 */
.modal-mask{display:none;position:fixed;inset:0;background:rgba(0,0,0,.45);backdrop-filter:blur(6px);
  align-items:center;justify-content:center;z-index:99;padding:16px}
.modal-mask.open{display:flex}
.modal{background:var(--card);border-radius:20px;padding:22px;width:100%;max-width:460px;
  box-shadow:0 20px 50px rgba(0,0,0,.25);display:flex;flex-direction:column;gap:12px}
.modal h3{margin:0;font-size:17px}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.field{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--sub)}
.field input,.field textarea{padding:9px 11px;border-radius:10px;border:1px solid var(--line2);
  background:var(--card2);color:var(--text);font-size:13px;font-family:inherit;outline:none}
.field input:focus,.field textarea:focus{border-color:var(--accent)}
.modal-footer{display:flex;justify-content:flex-end;gap:8px;margin-top:4px}
</style>
</head>
<body>

<header class="top">
  <div class="wrap">
    <div class="topbar">
      <h1 id="pageTitle">__TITLE__<small id="sub">—</small></h1>
      <button class="btn" id="btnAdd">+ 记一笔</button>
      <button class="btn ghost" id="btnTheme" title="切换深浅色">深色</button>
      <button class="btn pri" id="btnExport">导出 __DATA_FILE__</button>
    </div>
    <div class="datestrip" id="strip"></div>
  </div>
</header>

<div class="wrap">
  <div class="grid g2">
    <!-- 当日达成 -->
    <section class="card">
      <h2><span id="dayTitle">当日营养达成</span><span class="sp"></span><span id="dayTag"></span></h2>
      <div class="hero">
        <div class="ring" id="ring"></div>
        <div class="heroR" id="heroR"></div>
      </div>
      <div class="macros" id="macros" style="margin-top:16px"></div>
    </section>

    <!-- 供能比 + 餐次 -->
    <section class="card">
      <h2>三大营养素供能比</h2>
      <div class="ratio" id="ratio"></div>
      <div class="ratioL" id="ratioL"></div>
      <div class="hint" id="ratioHint"></div>
      <h2 style="margin-top:22px">当日餐次明细</h2>
      <div class="meals" id="meals"></div>
      <div class="raw" id="rawBox"></div>
    </section>
  </div>

  <!-- 趋势 -->
  <section class="card" style="margin-top:16px">
    <h2>近期摄入趋势<span class="sp"></span>
      <span class="seg" id="segRange"><button data-r="7">近 7 天</button><button data-r="14" class="on">近 14 天</button></span>
      <span class="seg" id="segMetric"><button data-m="kcal" class="on">热量</button><button data-m="p">蛋白</button><button data-m="c">碳水</button><button data-m="f">脂肪</button></span>
    </h2>
    <div class="chartbox" id="chart"></div>
    <div class="legend">
      <span><i class="lg" style="background:var(--kcal)"></i>已摄入</span>
      <span><i class="lg dash"></i>目标参考线</span>
      <span><i class="lg" style="background:var(--warn);opacity:.55"></i>非全天记录</span>
      <span>点柱子可直接切到那天</span>
    </div>
  </section>

  <div class="grid g2b" style="margin-top:16px">
    <!-- 常吃食物库 -->
    <section class="card">
      <h2>专属常吃食物库<span class="tag">每 100g / 100ml</span></h2>
      <div class="lib" id="lib"></div>
    </section>

    <!-- 个人档案 -->
    <section class="card">
      <h2>个人档案与目标</h2>
      <div class="pf" id="pf"></div>
      <div class="hint" id="pfRule"></div>
      <h2 style="margin-top:20px">拍照定标尺寸</h2>
      <div class="pf" id="cal"></div>
      <div class="hint" id="calNote"></div>
    </section>
  </div>

  <!-- 历史台账 -->
  <section class="card" style="margin-top:16px">
    <h2>历史台账搜索<span class="sp"></span><span class="tag" id="resCount"></span></h2>
    <div class="search">
      <input id="q" type="search" placeholder="搜食物名、日期、餐次，例如：燕麦 / 乳清 / 香蕉 / 12-08">
      <button class="btn ghost" id="btnClear">清空</button>
    </div>
    <div class="res" id="res"></div>
  </section>

  <footer id="foot"></footer>
</div>

<div class="toast" id="toast"></div>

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
      <button class="btn ghost" id="btnCancel">取消</button>
      <button class="btn pri" id="btnSubmit">添加到看板</button>
    </div>
  </div>
</div>

<script src="./__DATA_FILE__"></script>
<script>
(function(){
"use strict";
var DATA = window.DIET_DATA;
var DATA_FILENAME = "__DATA_FILE__";
if(!DATA){
  document.body.innerHTML = '<div class="wrap"><div class="card" style="margin-top:40px"><h2>未找到数据</h2><div class="hint">同目录下需要 '+DATA_FILENAME+'（内容为 window.DIET_DATA = {...}）。请把数据文件和本页面放在同一个文件夹里。</div></div></div>';
  return;
}

var WK = ["日","一","二","三","四","五","六"];
var METRIC = {
  kcal:{n:"热量", u:"kcal", col:"var(--kcal)"},
  p:{n:"蛋白质", u:"g", col:"var(--p)"},
  c:{n:"碳水", u:"g", col:"var(--c)"},
  f:{n:"脂肪", u:"g", col:"var(--f)"}
};
var DAYS = [];
var state = { date: null, range: 14, metric: "kcal", q: "" };

var $ = function(id){ return document.getElementById(id); };
function num(v){ var n = parseFloat(v); return isNaN(n) ? 0 : n; }
function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]; }); }
function fmt(v, d){ if(v == null || v === "" || isNaN(v)) return "—"; var n = d == null ? Math.round(Number(v)) : +Number(v).toFixed(d); return String(n); }
function getProfile(){ return (DATA.profile && DATA.profile[0]) || {}; }
function getTargets(){
  var p = getProfile();
  return { kcal: num(p["目标热量"]), p: num(p["目标蛋白g"]), c: num(p["目标碳水g"]), f: num(p["目标脂肪g"]) };
}
function validDate(d){ return /^\d{4}-\d{2}-\d{2}$/.test(d); }
function wk(d){ if(!validDate(d)) return ""; var p = d.split("-"); return WK[new Date(+p[0], +p[1]-1, +p[2]).getDay()]; }
function md(d){ if(!validDate(d)) return d; var p = d.split("-"); return (+p[1]) + "月" + (+p[2]) + "日"; }
function toast(t){ var el = $("toast"); el.textContent = t; el.classList.add("on"); clearTimeout(el._t); el._t = setTimeout(function(){ el.classList.remove("on"); }, 2000); }
function hl(text, q){
  if(!q) return esc(text);
  var i = text.toLowerCase().indexOf(q.toLowerCase());
  if(i < 0) return esc(text);
  return esc(text.slice(0,i)) + "<mark>" + esc(text.slice(i, i+q.length)) + "</mark>" + esc(text.slice(i+q.length));
}

function buildDaily(){
  var byDate = {};
  (DATA.rows || []).forEach(function(r){
    var d = String(r["日期"] || "").trim();
    if(!d) return;
    if(!byDate[d]) byDate[d] = [];
    byDate[d].push(r);
  });
  DAYS = Object.keys(byDate).sort().map(function(d){
    var list = byDate[d];
    var totals = list.filter(function(r){ return String(r["餐次"] || "").trim() === "全天合计"; });
    var ref = totals.length ? totals[totals.length - 1] : null;
    var sumGrams = list.reduce(function(a,b){ return a + num(b["分量克"]); }, 0);
    return {
      date: d,
      rows: list,
      partial: !ref,
      ledger: {
        kcal: ref ? num(ref["热量千卡"]) : list.reduce(function(a,b){ return a + num(b["热量千卡"]); }, 0),
        p: ref ? num(ref["蛋白质克"]) : list.reduce(function(a,b){ return a + num(b["蛋白质克"]); }, 0),
        c: ref ? num(ref["碳水克"]) : list.reduce(function(a,b){ return a + num(b["碳水克"]); }, 0),
        f: ref ? num(ref["脂肪克"]) : list.reduce(function(a,b){ return a + num(b["脂肪克"]); }, 0),
        grams: ref && num(ref["分量克"]) > 0 ? num(ref["分量克"]) : sumGrams
      }
    };
  });
  if(!state.date || !DAYS.some(function(x){ return x.date === state.date; })){
    state.date = DAYS.length ? DAYS[DAYS.length - 1].date : null;
  }
}

function dayOf(d){ for(var i=0;i<DAYS.length;i++) if(DAYS[i].date===d) return DAYS[i]; return null; }

function statusOf(v, t){
  if(!t || t <= 0) return {k:"none", t:"未设目标"};
  var r = v / t;
  if(r < 0.9) return {k:"lack", t:"还差 " + fmt(t - v)};
  if(r > 1.1) return {k:"over", t:"超出 " + fmt(v - t)};
  return {k:"ok", t: r >= 0.98 ? "刚好达标" : "还差 " + fmt(t - v)};
}

function renderHeader(){
  var prof = getProfile();
  var titleText = DATA.title || "饮食与健身数据分析";
  $("pageTitle").innerHTML = esc(titleText) + '<small id="sub">' +
    esc(prof["记录人"] || "未建档") + " · " + esc(prof["目标方向"] || "健康饮食") + " · 数据源 " + esc(DATA_FILENAME) + "（修改后刷新即生效）</small>";
}

function renderStrip(){
  if(!DAYS.length){ $("strip").innerHTML = '<div class="hint" style="margin:0">暂无饮食记录，点击右上角「+ 记一笔」或在对话里报餐即可开始。</div>'; return; }
  var TG = getTargets();
  $("strip").innerHTML = DAYS.map(function(d){
    var cls = "dchip" + (d.date === state.date ? " on" : "") + (d.partial ? " part" : "");
    var pct = TG.kcal > 0 ? Math.min(100, Math.round(d.ledger.kcal / TG.kcal * 100)) : 0;
    var col = TG.kcal <= 0 ? "var(--sub2)" : (pct >= 90 && pct <= 110 ? "var(--ok)" : (pct < 90 ? "var(--warn)" : "var(--over)"));
    var p = validDate(d.date) ? d.date.split("-") : ["", "", d.date];
    var wStr = validDate(d.date) ? ("周" + wk(d.date)) : "记录";
    var ymStr = validDate(d.date) ? (p[0] + "." + p[1]) : "";
    return '<div class="'+cls+'" data-date="'+esc(d.date)+'">'+
      '<div class="w">'+wStr+'</div>'+
      '<div class="d num">'+esc(p[2])+'</div>'+
      '<div class="m num">'+esc(ymStr)+'</div>'+
      '<div class="bar"><i style="width:'+pct+'%;background:'+col+'"></i></div></div>';
  }).join("");
}

function renderDay(){
  var d = dayOf(state.date);
  var TG = getTargets();
  if(!d){
    $("dayTitle").textContent = "当日营养达成";
    $("dayTag").innerHTML = "";
    $("ring").innerHTML = "";
    $("heroR").innerHTML = '<div class="empty">暂无记录</div>';
    $("macros").innerHTML = "";
    $("ratio").innerHTML = "";
    $("ratioL").innerHTML = "";
    $("ratioHint").textContent = "暂无数据";
    $("meals").innerHTML = "";
    $("rawBox").style.display = "none";
    return;
  }
  var L = d.ledger;
  $("dayTitle").textContent = (validDate(d.date) ? (md(d.date) + " 周" + wk(d.date)) : d.date) + " · 营养达成";
  $("dayTag").innerHTML = d.partial ? '<span class="tag part">非全天 / 分餐记录</span>' : '<span class="tag real">全天合计</span>';

  var pct = TG.kcal > 0 ? L.kcal / TG.kcal : 0;
  var R = 58, C = 2 * Math.PI * R, off = C * (1 - Math.min(1, pct));
  var col = TG.kcal <= 0 ? "var(--info)" : (pct < 0.9 ? "var(--warn)" : (pct > 1.1 ? "var(--over)" : "var(--ok)"));
  $("ring").innerHTML = '<svg width="140" height="140" viewBox="0 0 140 140">'+
    '<circle cx="70" cy="70" r="'+R+'" fill="none" stroke="var(--card2)" stroke-width="14"/>'+
    '<circle cx="70" cy="70" r="'+R+'" fill="none" stroke="'+col+'" stroke-width="14" stroke-linecap="round" '+
    'stroke-dasharray="'+C.toFixed(1)+'" stroke-dashoffset="'+off.toFixed(1)+'" transform="rotate(-90 70 70)"/></svg>'+
    '<div class="mid"><div class="big num">'+fmt(L.kcal)+'</div><div class="unit">kcal 已摄入</div></div>';

  var st = statusOf(L.kcal, TG.kcal);
  $("heroR").innerHTML =
    '<div class="kv"><span class="k">目标热量</span><span class="v num">'+(TG.kcal > 0 ? fmt(TG.kcal) + " kcal" : "未设目标")+'</span></div>'+
    '<div class="kv"><span class="k">达成率</span><span class="v num">'+(TG.kcal > 0 ? fmt(pct * 100) + "%" : "—")+'</span></div>'+
    '<div class="kv"><span class="k">差额</span><span class="v"><span class="pill '+st.k+'">'+st.t+(TG.kcal > 0 ? " kcal" : "")+'</span></span></div>'+
    '<div class="kv"><span class="k">当日食物总重</span><span class="v num">'+(L.grams > 0 ? fmt(L.grams) + " g" : "—")+'</span></div>';

  $("macros").innerHTML = [["p","蛋白质"],["c","碳水"],["f","脂肪"]].map(function(a){
    var k = a[0], v = L[k], t = TG[k], s = statusOf(v, t), r = t > 0 ? v / t : 0;
    var markHtml = t > 0 ? '<span class="mark" style="left:calc('+Math.min(100, (t / Math.max(t, v)) * 100).toFixed(1)+'% - 1px)"></span>' : "";
    return '<div class="macro"><div class="top"><span class="nm">'+a[1]+'</span>'+
      '<span class="val num" style="color:var(--'+k+')">'+fmt(v, 1)+'<small>g</small></span>'+
      '<span class="tgt num">'+(t > 0 ? ("目标 " + fmt(t) + "g") : "未设目标")+'</span></div>'+
      '<div class="track"><i style="width:'+Math.min(100, r * 100).toFixed(1)+'%;background:var(--'+k+')"></i>'+markHtml+'</div>'+
      '<div class="ft"><span>'+(t > 0 ? ('达成 <b class="num">'+fmt(r * 100)+'%</b>') : "自由记录")+'</span>'+
      '<span><b style="color:var(--'+(s.k==="none"?"sub":s.k)+')">'+s.t+(t > 0 ? "g" : "")+'</b></span></div></div>';
  }).join("");

  var kp = L.p * 4, kc = L.c * 4, kf = L.f * 9, sum = kp + kc + kf;
  if(sum > 0){
    var rp = kp / sum * 100, rc = kc / sum * 100, rf = kf / sum * 100;
    $("ratio").innerHTML = '<i style="width:'+rp.toFixed(1)+'%;background:var(--p)"></i>'+
      '<i style="width:'+rc.toFixed(1)+'%;background:var(--c)"></i>'+
      '<i style="width:'+rf.toFixed(1)+'%;background:var(--f)"></i>';
    $("ratioL").innerHTML = [["蛋白",rp,"var(--p)"],["碳水",rc,"var(--c)"],["脂肪",rf,"var(--f)"]].map(function(a){
      return '<div><i class="dot" style="background:'+a[2]+'"></i><span>'+a[0]+'</span><b class="num">'+fmt(a[1], 1)+'%</b></div>';
    }).join("");
    var tip = [];
    if(rp < 15) tip.push("蛋白供能偏低（健身人群一般建议 15–25%）");
    if(rp > 35) tip.push("蛋白供能偏高");
    if(rf > 35) tip.push("脂肪供能偏高（常规建议不超过 30%）");
    if(rc < 40) tip.push("碳水供能偏低");
    $("ratioHint").innerHTML = "按 4 / 4 / 9 kcal 每克换算，三大营养素供能合计 <b class='num'>"+fmt(sum)+" kcal</b>"+
      (tip.length ? "；" + tip.join("；") + "。" : "；三大营养素配比在常规区间内。") +
      (d.partial ? " <b>注意：当日为非全天记录，占比仅供参考。</b>" : "");
  } else {
    $("ratio").innerHTML = "";
    $("ratioL").innerHTML = "";
    $("ratioHint").textContent = "当日暂无三大营养素数值";
  }

  var items = [];
  d.rows.forEach(function(r){
    var food = String(r["食物"] || "").trim();
    var parts = food.indexOf("|") >= 0 ? food.split("|").map(function(s){ return s.trim(); }).filter(Boolean) : [food];
    var singlePart = parts.length === 1;
    parts.forEach(function(p){
      var badge = String(r["餐次"] || "餐次"), content = p;
      var sepIdx = -1;
      if(p.indexOf(":") > 0 && p.indexOf(":") <= 12) sepIdx = p.indexOf(":");
      else if(p.indexOf("：") > 0 && p.indexOf("：") <= 12) sepIdx = p.indexOf("：");
      if(sepIdx > 0){ badge = p.slice(0, sepIdx).trim(); content = p.slice(sepIdx + 1).trim(); }
      var cls = "";
      if(badge.indexOf("早") >= 0) cls = "breakfast";
      else if(badge.indexOf("午") >= 0) cls = "lunch";
      else if(badge.indexOf("晚") >= 0) cls = "dinner";
      else if(badge.indexOf("下") >= 0 || badge.indexOf("加") >= 0 || badge.indexOf("补") >= 0) cls = "snack";
      var meta = singlePart ? (fmt(r["热量千卡"]) + " kcal · 蛋 " + fmt(r["蛋白质克"], 1) + "g · 碳 " + fmt(r["碳水克"], 1) + "g · 脂 " + fmt(r["脂肪克"], 1) + "g") : "";
      items.push({ badge: badge, content: content, cls: cls, meta: meta });
    });
  });
  $("meals").innerHTML = items.length ? items.map(function(it){
    return '<div class="meal '+it.cls+'"><div class="mh"><span class="mt">'+esc(it.badge)+'</span>'+
      (it.meta ? '<span class="mk num">'+it.meta+'</span>' : '')+
      '</div><div class="mc">'+esc(it.content)+'</div></div>';
  }).join("") : '<div class="empty">当日暂无餐次明细</div>';

  var rawHtml = "";
  if(d.partial) rawHtml += "<b>非全天：</b>当前日期仅有分餐/阶段记录，系统已按当日已有行累加。<br>";
  rawHtml += "<b>台账汇总：</b>当日合计 <b>"+fmt(L.kcal)+" kcal</b>（蛋白 "+fmt(L.p,1)+"g / 碳水 "+fmt(L.c,1)+"g / 脂肪 "+fmt(L.f,1)+"g"+(L.grams>0?" / 共 "+fmt(L.grams,1)+"g":"")+"）。";
  $("rawBox").innerHTML = rawHtml;
  $("rawBox").style.display = "block";
}

function renderChart(){
  var M = METRIC[state.metric];
  var list = DAYS.slice(-state.range);
  var TG = getTargets();
  var target = TG[state.metric];
  if(!list.length){ $("chart").innerHTML = '<div class="empty">暂无趋势数据</div>'; return; }
  var W = 860, H = 260, padL = 48, padR = 14, padT = 26, padB = 44;
  var maxVal = Math.max.apply(null, list.map(function(d){ return d.ledger[state.metric]; }));
  var max = Math.max(target > 0 ? target * 1.15 : 0, maxVal * 1.15, 10);
  var n = list.length, bw = (W - padL - padR) / n, bar = Math.min(36, bw * 0.58);
  var y = function(v){ return padT + (H - padT - padB) * (1 - v / max); };
  var svg = '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMid meet" role="img">';
  for(var i=0;i<=4;i++){
    var v = max * i / 4, yy = y(v);
    svg += '<line x1="'+padL+'" y1="'+yy.toFixed(1)+'" x2="'+(W-padR)+'" y2="'+yy.toFixed(1)+'" stroke="var(--line)" stroke-width="1"/>';
    svg += '<text x="'+(padL-8)+'" y="'+(yy+4).toFixed(1)+'" text-anchor="end" font-size="11" fill="var(--sub)">'+fmt(v)+'</text>';
  }
  if(target > 0){
    var ty = y(target);
    svg += '<line x1="'+padL+'" y1="'+ty.toFixed(1)+'" x2="'+(W-padR)+'" y2="'+ty.toFixed(1)+'" stroke="var(--sub)" stroke-width="1.5" stroke-dasharray="5 4"/>';
    svg += '<text x="'+(padL+4)+'" y="'+(ty-6).toFixed(1)+'" text-anchor="start" font-size="11" font-weight="700" fill="var(--sub)">目标 '+fmt(target)+' '+M.u+'</text>';
  }
  list.forEach(function(d, i){
    var v = d.ledger[state.metric], cx = padL + bw * i + bw / 2, x = cx - bar / 2, yy = y(v), h = Math.max(2, H - padB - yy);
    var sel = d.date === state.date;
    var op = d.partial ? 0.55 : 1;
    svg += '<g class="b" data-date="'+esc(d.date)+'" style="cursor:pointer">';
    svg += '<rect x="'+(padL+bw*i)+'" y="'+padT+'" width="'+bw+'" height="'+(H-padT-padB)+'" fill="transparent"/>';
    svg += '<rect x="'+x.toFixed(1)+'" y="'+yy.toFixed(1)+'" width="'+bar.toFixed(1)+'" height="'+h.toFixed(1)+'" rx="6" fill="'+M.col+'" opacity="'+op+'"/>';
    if(sel) svg += '<rect x="'+(x-3).toFixed(1)+'" y="'+(yy-3).toFixed(1)+'" width="'+(bar+6).toFixed(1)+'" height="'+(h+3).toFixed(1)+'" rx="8" fill="none" stroke="var(--text)" stroke-width="2"/>';
    svg += '<text x="'+cx.toFixed(1)+'" y="'+(yy-7).toFixed(1)+'" text-anchor="middle" font-size="10.5" font-weight="'+(sel?800:600)+'" fill="'+(sel?"var(--text)":"var(--sub)")+'">'+fmt(v)+'</text>';
    var p = validDate(d.date) ? d.date.split("-") : ["", "", d.date];
    svg += '<text x="'+cx.toFixed(1)+'" y="'+(H-padB+16)+'" text-anchor="middle" font-size="11.5" font-weight="'+(sel?800:600)+'" fill="'+(sel?"var(--text)":"var(--sub)")+'">'+esc(p[1] ? (p[1]+"-"+p[2]) : d.date)+'</text>';
    svg += '<text x="'+cx.toFixed(1)+'" y="'+(H-padB+30)+'" text-anchor="middle" font-size="10" fill="var(--sub2)">'+(d.partial?"部分":(validDate(d.date)?"周"+wk(d.date):""))+'</text>';
    svg += '</g>';
  });
  svg += '</svg>';
  $("chart").innerHTML = svg;
}

function renderLib(){
  var items = DATA.custom_foods || [];
  if(!items.length){
    $("lib").innerHTML = '<div class="empty">暂无专属常吃食物，拍一张蛋白粉、燕麦或牛奶营养成分表即可永久存入。</div>';
    return;
  }
  $("lib").innerHTML = items.map(function(f){
    return '<div class="li"><div class="lt"><span class="ln">'+esc(f["食物"])+'</span>'+
      '<span class="src label">专属标签</span></div>'+
      '<div class="lmac num"><div class="pk"><span>热量 kcal</span><b>'+fmt(f["热量"])+'</b></div>'+
      '<div class="pp"><span>蛋白 g</span><b>'+fmt(f["蛋白"], 1)+'</b></div>'+
      '<div class="pc"><span>碳水 g</span><b>'+fmt(f["碳水"], 1)+'</b></div>'+
      '<div class="pf"><span>脂肪 g</span><b>'+fmt(f["脂肪"], 1)+'</b></div></div>'+
      (f["备注"] ? '<div class="lnote">'+esc(f["备注"])+'</div>' : '')+'</div>';
  }).join("");
}

function renderProfile(){
  var P = getProfile();
  var cell = function(k, val, unit){
    var empty = (val === undefined || val === null || val === "");
    return '<div><span>'+esc(k)+'</span><b class="num">'+(empty ? '<small style="font-size:12px">未填</small>' : (esc(val) + (unit ? '<small> '+unit+'</small>' : '')))+'</b></div>';
  };
  $("pf").innerHTML =
    cell("记录人", P["记录人"], "") +
    cell("性别", P["性别"], "") +
    cell("身高", P["身高cm"], "cm") +
    cell("体重", P["体重kg"], "kg") +
    cell("目标方向", P["目标方向"], "") +
    cell("目标热量", P["目标热量"], "kcal") +
    cell("目标蛋白", P["目标蛋白g"], "g") +
    cell("目标碳水", P["目标碳水g"], "g") +
    cell("目标脂肪", P["目标脂肪g"], "g") +
    cell("训练频率", P["训练频率与时长"], "") +
    cell("忌口/过敏", P["忌口/过敏/素食"], "");

  $("pfRule").innerHTML = "<b>建档状态：</b>" + esc(P["状态"] || "未建档") +
    (P["最后更新"] ? (" · 更新于 " + esc(P["最后更新"])) : "") +
    "<br><b>口径说明：</b>碳蛋白脂按 g/kg 体重计算，微量元素按 DRIs 2023 固定值核对；对话中可随时重报体重与目标。";

  $("cal").innerHTML =
    cell("手机长", P["手机长cm"], "cm") +
    cell("手机宽", P["手机宽cm"], "cm") +
    cell("中指第一节", P["中指第一节cm"], "cm") +
    cell("中指全长", P["中指全长cm"], "cm") +
    cell("定标日期", P["定标日期"], "");
  $("calNote").textContent = (P["手机长cm"] && P["中指全长cm"])
    ? "已完成拍照量尺定标：以后拍餐食照放手机或手在旁同一平面，估重误差可收窄到约 ±15%。"
    : "尚未完成拍照定标：量一下中指第一节、手机长宽、左右手中指全长（cm）并在对话报数即可写入档案。";
}

function renderSearch(){
  var q = state.q.trim();
  var list = DAYS.filter(function(d){
    if(!q) return true;
    var hay = d.date + " " + md(d.date) + " 周" + wk(d.date) + " " +
      d.rows.map(function(r){ return (r["餐次"]||"") + " " + (r["食物"]||""); }).join(" ");
    return hay.toLowerCase().indexOf(q.toLowerCase()) >= 0;
  }).slice().reverse();
  $("resCount").textContent = list.length + " / " + DAYS.length + " 天";
  if(!list.length){ $("res").innerHTML = '<div class="empty">没有匹配「'+esc(q)+'」的记录</div>'; return; }
  $("res").innerHTML = list.map(function(d){
    var L = d.ledger;
    var foods = d.rows.map(function(r){ return String(r["食物"] || ""); }).join(" ｜ ");
    var badge = d.partial ? '<span class="src estimate">非全天</span>' : '<span class="src label">全天合计</span>';
    return '<div class="rz'+(d.date === state.date ? " on" : "")+'" data-date="'+esc(d.date)+'">'+
      '<div class="rh"><span class="rd num">'+hl(d.date, q)+'</span><span class="rw">'+(validDate(d.date)?"周"+wk(d.date):"")+'</span>'+badge+
      '<span class="rw num" style="margin-left:auto">'+fmt(L.kcal)+' kcal · 蛋白 '+fmt(L.p,1)+'g · 碳水 '+fmt(L.c,1)+'g · 脂肪 '+fmt(L.f,1)+'g</span></div>'+
      '<div class="rt">'+hl(foods, q)+'</div></div>';
  }).join("");
}

function renderFoot(){
  $("foot").innerHTML = "独立数据库 " + esc(DATA_FILENAME) + " · 共 " + (DATA.rows || []).length + " 条明细记录<br>" +
    "热量优先取包装标签或《中国食物成分表标准版（第 6 版）》能量值，缺失时按 Atwater（4/4/9 kcal/g）估算；本看板仅供饮食记录与参考。";
}

function renderAll(){ renderHeader(); renderStrip(); renderDay(); renderChart(); renderLib(); renderProfile(); renderSearch(); renderFoot(); }

function go(date){
  state.date = date;
  renderStrip(); renderDay(); renderChart(); renderSearch();
  var chip = document.querySelector('.dchip[data-date="'+date+'"]');
  if(chip && chip.scrollIntoView) chip.scrollIntoView({block:"nearest",inline:"center",behavior:"smooth"});
}

$("strip").addEventListener("click", function(e){ var el = e.target.closest("[data-date]"); if(el) go(el.dataset.date); });
$("chart").addEventListener("click", function(e){ var el = e.target.closest("[data-date]"); if(el) go(el.dataset.date); });
$("res").addEventListener("click", function(e){ var el = e.target.closest("[data-date]"); if(el) go(el.dataset.date); });
$("segRange").addEventListener("click", function(e){ var b = e.target.closest("button"); if(!b) return;
  state.range = +b.dataset.r; [].forEach.call(this.children, function(c){ c.classList.toggle("on", c === b); }); renderChart(); });
$("segMetric").addEventListener("click", function(e){ var b = e.target.closest("button"); if(!b) return;
  state.metric = b.dataset.m; [].forEach.call(this.children, function(c){ c.classList.toggle("on", c === b); }); renderChart(); });
$("q").addEventListener("input", function(){ state.q = this.value; renderSearch(); });
$("btnClear").addEventListener("click", function(){ $("q").value = ""; state.q = ""; renderSearch(); });

$("btnTheme").addEventListener("click", function(){
  var cur = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", cur);
  this.textContent = cur === "dark" ? "浅色" : "深色";
  try{ localStorage.setItem("diet-theme", cur); }catch(e){}
});
try{
  var savedTheme = localStorage.getItem("diet-theme");
  if(savedTheme){
    document.documentElement.setAttribute("data-theme", savedTheme);
    $("btnTheme").textContent = savedTheme === "dark" ? "浅色" : "深色";
  }
}catch(e){}

$("btnExport").addEventListener("click", function(){
  var txt = "// 健身饮食独立数据库（方案 B：直接修改本文件，刷新 HTML 看板即可生效）\nwindow.DIET_DATA = " + JSON.stringify(DATA, null, 2) + ";\n";
  var blob = new Blob([txt], {type:"application/javascript;charset=utf-8"});
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob); a.download = DATA_FILENAME;
  document.body.appendChild(a); a.click();
  setTimeout(function(){ URL.revokeObjectURL(a.href); a.remove(); }, 500);
  toast("已导出 " + DATA_FILENAME + "（" + DAYS.length + " 天记录）");
});

$("btnAdd").addEventListener("click", function(){
  $("fDate").value = new Date().toISOString().slice(0, 10);
  $("addModal").classList.add("open");
});
$("btnCancel").addEventListener("click", function(){ $("addModal").classList.remove("open"); });
$("btnSubmit").addEventListener("click", function(){
  var row = {
    "日期": $("fDate").value,
    "餐次": $("fMeal").value.trim() || "全天合计",
    "食物": $("fFood").value.trim(),
    "分量克": num($("fWeight").value),
    "蛋白质克": num($("fPro").value),
    "碳水克": num($("fCarb").value),
    "脂肪克": num($("fFat").value),
    "热量千卡": num($("fKcal").value)
  };
  if(!row["日期"] || !row["食物"]){ alert("请填写日期和食物明细"); return; }
  DATA.rows.push(row);
  $("addModal").classList.remove("open");
  state.date = row["日期"];
  buildDaily(); renderAll();
  toast("已添加到看板，记得点击右上角「导出 " + DATA_FILENAME + "」覆盖本地文件");
});

buildDaily();
renderAll();
var last = document.querySelector('.dchip.on');
if(last && last.scrollIntoView) setTimeout(function(){ last.scrollIntoView({block:"nearest",inline:"end"}); }, 30);
})();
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
