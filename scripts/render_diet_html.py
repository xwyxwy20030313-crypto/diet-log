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

/* 顶部 */
.top{position:sticky;top:0;z-index:60;background:color-mix(in srgb,var(--bg) 88%,transparent);
  backdrop-filter:blur(16px);-webkit-backdrop-filter:blur(16px)}
.tb{display:flex;align-items:center;gap:10px;padding:14px 0 8px}
.tb .logo{width:34px;height:34px;border-radius:11px;background:var(--grad);display:grid;place-items:center;flex:0 0 auto}
.tb .logo svg{width:20px;height:20px}
.tb h1{font-size:18px;font-weight:700;margin:0;flex:1;line-height:1.25}
.tb h1 small{display:block;font-size:11px;font-weight:400;color:var(--sub)}
.ib{width:34px;height:34px;border-radius:50%;border:0;background:var(--card);color:var(--text);
  display:grid;place-items:center;cursor:pointer;box-shadow:var(--sh);flex:0 0 auto}
.ib.pri{background:var(--grad);color:#fff}
.ib:active{transform:scale(.94)}
.ib svg{width:17px;height:17px}

/* 日期条 */
.strip{display:flex;gap:7px;overflow-x:auto;padding:4px 0 12px;scrollbar-width:none}
.strip::-webkit-scrollbar{display:none}
.dc{flex:0 0 auto;width:54px;padding:7px 0 8px;border-radius:14px;background:var(--card);cursor:pointer;
  text-align:center;box-shadow:var(--sh);position:relative;transition:.18s;border:0;font-family:inherit;color:var(--text)}
.dc .w{font-size:10.5px;color:var(--sub2);font-weight:500}
.dc .d{font-size:17px;font-weight:700;line-height:1.25}
.dc .t{font-size:9.5px;font-weight:600;height:12px;line-height:12px;color:var(--sub2)}
.dc .t.part{color:var(--warn)}
.dc::after{content:"";position:absolute;left:50%;bottom:4px;width:16px;height:3px;border-radius:2px;
  background:var(--line2);transform:translateX(-50%)}
.dc.has::after{background:var(--green)}
.dc.on{background:var(--grad);box-shadow:0 6px 18px rgba(10,89,247,.3);color:#fff}
.dc.on .w,.dc.on .t{color:rgba(255,255,255,.85)}
.dc.on::after{background:#fff}

/* 页面切换 */
.page{display:none;animation:fade .25s ease}
.page.on{display:block}
@keyframes fade{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}

/* 卡片 */
.card{background:var(--card);border-radius:var(--r);padding:16px;box-shadow:var(--sh);margin-top:12px}
.ch{display:flex;align-items:center;gap:9px;margin-bottom:13px}
.ch .ic{width:26px;height:26px;border-radius:9px;display:grid;place-items:center;flex:0 0 auto}
.ch .ic svg{width:15px;height:15px;stroke:#fff;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.ch h2{font-size:15px;font-weight:700;margin:0;flex:1}
.ch .tg{font-size:10.5px;font-weight:600;padding:3px 8px;border-radius:6px;background:var(--card2);color:var(--sub)}
.ch .tg.real{background:color-mix(in srgb,var(--ok) 15%,transparent);color:var(--ok)}
.ch .tg.part{background:color-mix(in srgb,var(--warn) 17%,transparent);color:var(--warn)}

/* 三环 */
.hero{display:flex;gap:16px;align-items:center;flex-wrap:wrap}
.rings{position:relative;flex:0 0 auto;margin:0 auto}
.rings .mid{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center}
.rings .big{font-size:28px;font-weight:800;letter-spacing:-.02em;line-height:1}
.rings .unit{font-size:10.5px;color:var(--sub);margin-top:3px}
.ringL{display:flex;flex-direction:column;gap:9px;flex:1 1 210px;min-width:0}
.ringL .row{display:flex;align-items:center;gap:8px;min-width:0}
.ringL .dot{width:8px;height:8px;border-radius:50%;flex:0 0 auto}
.ringL .nm{font-size:12.5px;color:var(--sub);width:32px;flex:0 0 auto}
.ringL .v{font-size:14px;font-weight:700;min-width:0}
.ringL .v small{font-size:10.5px;color:var(--sub);font-weight:500}
.ringL .pg{margin-left:auto;font-size:12px;font-weight:700;flex:0 0 auto}

/* 指标格 */
.kpi{display:grid;grid-template-columns:repeat(2,1fr);gap:9px;margin-top:14px}
@media(min-width:560px){.kpi{grid-template-columns:repeat(4,1fr)}}
.kpi .k{background:var(--card2);border-radius:var(--r2);padding:10px 12px;position:relative;overflow:hidden}
.kpi .k span{display:block;font-size:11px;color:var(--sub);margin-bottom:3px}
.kpi .k b{font-size:19px;font-weight:800;letter-spacing:-.01em}
.kpi .k b small{font-size:10.5px;color:var(--sub);font-weight:500;margin-left:2px}
.kpi .k i{position:absolute;left:0;top:0;bottom:0;width:3px;border-radius:0 3px 3px 0}
.kpi .k em{display:block;font-style:normal;font-size:11px;font-weight:600;margin-top:2px}

/* 营养素条 */
.mc{margin-top:14px}
.mc .r{display:flex;align-items:baseline;gap:6px;margin-bottom:6px}
.mc .nm{font-size:13px;font-weight:600;width:44px}
.mc .v{font-size:18px;font-weight:800}
.mc .v small{font-size:10.5px;color:var(--sub);font-weight:500}
.mc .tg{margin-left:auto;font-size:11.5px;color:var(--sub)}
.bar{height:8px;border-radius:6px;background:var(--card2);overflow:hidden}
.bar i{display:block;height:100%;border-radius:6px;transition:width .5s cubic-bezier(.2,.8,.2,1)}
.mc .f{display:flex;justify-content:space-between;font-size:11.5px;color:var(--sub);margin-top:5px}
.mc .f b{font-weight:700}

/* 供能比 */
.rt{display:flex;height:12px;border-radius:6px;overflow:hidden;background:var(--card2);gap:2px}
.rt i{display:block;transition:width .5s}
.rtL{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:12px}
.rtL div{background:var(--card2);border-radius:var(--r2);padding:9px 4px;text-align:center;min-width:0}
.rtL span{display:block;font-size:11px;color:var(--sub)}
.rtL b{font-size:17px;font-weight:800}
.tip{margin-top:11px;font-size:12px;color:var(--sub);line-height:1.6;padding:10px 12px;background:var(--card2);border-radius:var(--r2)}
.tip b{color:var(--text)}

/* 餐次 */
.meal{border-radius:var(--r2);background:var(--card2);padding:12px 13px;margin-bottom:9px}
.meal:last-child{margin-bottom:0}
.meal .mh{display:flex;align-items:center;gap:8px;margin-bottom:6px;flex-wrap:wrap}
.meal .badge{font-size:12px;font-weight:700;padding:3px 9px;border-radius:7px;color:#fff;flex:0 0 auto}
.meal .mk{font-size:11.5px;color:var(--sub);margin-left:auto;text-align:right;min-width:0}
.meal .mk b{color:var(--text);font-weight:700}
.meal .mc2{font-size:13.5px;line-height:1.6;color:var(--text)}
.note{font-size:12px;color:var(--sub);line-height:1.65;background:var(--card2);padding:11px 12px;border-radius:var(--r2);margin-top:11px}
.note b{color:var(--text)}

/* 图表 */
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

/* 食物库 */
.lib{display:grid;gap:9px}
.li{background:var(--card2);border-radius:var(--r2);padding:12px 13px}
.li .lt{display:flex;align-items:center;gap:7px;flex-wrap:wrap}
.li .ln{font-size:14px;font-weight:700;flex:1}
.sc{font-size:10px;font-weight:700;padding:2px 7px;border-radius:5px}
.sc.label{background:color-mix(in srgb,var(--ok) 16%,transparent);color:var(--ok)}
.sc.estimate{background:color-mix(in srgb,var(--warn) 17%,transparent);color:var(--warn)}
.li .lm{display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin-top:9px}
.li .lm div{background:var(--card);border-radius:9px;padding:6px 4px;text-align:center}
.li .lm span{display:block;font-size:10px;color:var(--sub)}
.li .lm b{font-size:14px;font-weight:800}
.li .lm .pk b{color:var(--kcal)}.li .lm .pp b{color:var(--p)}.li .lm .pc b{color:var(--c)}.li .lm .pf b{color:var(--f)}
.li .lnt{font-size:11.5px;color:var(--sub);margin-top:8px;line-height:1.55}

/* 档案 */
.pf{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
@media(min-width:560px){.pf{grid-template-columns:repeat(3,1fr)}}
.pf div{background:var(--card2);border-radius:var(--r2);padding:10px 12px}
.pf span{display:block;font-size:11px;color:var(--sub);margin-bottom:2px}
.pf b{font-size:16px;font-weight:800}
.pf b small{font-size:10.5px;color:var(--sub);font-weight:500}
.pf b.sm{font-size:12.5px;font-weight:600;line-height:1.4;display:block}
.rule{display:flex;gap:10px;padding:9px 0;border-top:1px solid var(--line);font-size:12.5px;line-height:1.6}
.rule:first-child{border-top:0}
.rule .rk{flex:0 0 72px;font-weight:700}
.rule .rv{color:var(--sub);flex:1}

/* 搜索 */
.srch{display:flex;gap:8px;margin-bottom:11px}
.srch input{flex:1;border:1px solid var(--line2);background:var(--card2);color:var(--text);
  border-radius:11px;padding:10px 13px;font-size:14px;font-family:inherit;outline:none}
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
.rz .rt b{color:var(--text)}
mark{background:color-mix(in srgb,var(--blue) 22%,transparent);color:inherit;border-radius:3px;padding:0 2px}
.empty{text-align:center;color:var(--sub);font-size:13px;padding:34px 10px}

/* 底部导航 */
.tabbar{position:fixed;left:0;right:0;bottom:0;z-index:70;background:color-mix(in srgb,var(--card) 94%,transparent);
  backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border-top:1px solid var(--line);
  padding:6px 0 calc(6px + env(safe-area-inset-bottom))}
.tbin{display:flex;max-width:1000px;margin:0 auto}
.tb2{flex:1;border:0;background:transparent;color:var(--sub2);cursor:pointer;padding:4px 0;font-family:inherit;
  display:flex;flex-direction:column;align-items:center;gap:3px;font-size:10.5px;font-weight:600}
.tb2 svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.tb2.on{color:var(--blue)}
.tb2:active{transform:scale(.92)}

.toast{position:fixed;left:50%;bottom:96px;transform:translate(-50%,16px);background:var(--text);color:var(--bg);
  padding:10px 18px;border-radius:999px;font-size:13px;font-weight:600;opacity:0;pointer-events:none;transition:.25s;z-index:99}
.toast.on{opacity:1;transform:translate(-50%,0)}
.foot{color:var(--sub2);font-size:11px;text-align:center;line-height:1.7;margin:16px 0 8px}

/* 弹窗 */
.modal-mask{display:none;position:fixed;inset:0;background:rgba(0,0,0,.48);backdrop-filter:blur(6px);
  align-items:center;justify-content:center;z-index:99;padding:16px}
.modal-mask.open{display:flex}
.modal{background:var(--card);border-radius:20px;padding:22px;width:100%;max-width:460px;
  box-shadow:0 20px 50px rgba(0,0,0,.28);display:flex;flex-direction:column;gap:12px}
.modal h3{margin:0;font-size:17px}
.form-row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.field{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--sub)}
.field input,.field textarea{padding:9px 11px;border-radius:10px;border:1px solid var(--line2);
  background:var(--card2);color:var(--text);font-size:13px;font-family:inherit;outline:none}
.field input:focus,.field textarea:focus{border-color:var(--blue)}
.modal-footer{display:flex;justify-content:flex-end;gap:8px;margin-top:4px}
.mbtn{border:0;border-radius:999px;padding:8px 16px;font-size:13px;font-weight:600;cursor:pointer;font-family:inherit}
.mbtn.ghost{background:var(--card2);color:var(--sub)}
.mbtn.pri{background:var(--grad);color:#fff}
</style>
</head>
<body>

<div class="top">
  <div class="wrap">
    <div class="tb">
      <div class="logo"><svg viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12h4l2.5-6 4 12 2.5-6H21"/></svg></div>
      <h1 id="pageTitle">__TITLE__<small id="sub">—</small></h1>
      <button class="ib pri" id="btnAdd" title="记一笔"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg></button>
      <button class="ib" id="btnTheme" title="切换深浅色"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button>
      <button class="ib" id="btnExport" title="导出 __DATA_FILE__"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m0 0l-4-4m4 4l4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/></svg></button>
    </div>
    <div class="strip" id="strip"></div>
  </div>
</div>

<div class="wrap">
  <!-- 今日 -->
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

  <!-- 趋势 -->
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
        <span><i class="sw" style="background:var(--kcal)"></i>已摄入</span>
        <span><i class="sw" style="background:var(--warn);opacity:.6"></i>非全天</span>
        <span><i class="sw d"></i>目标参考线</span>
        <span>点柱子可切到那天</span>
      </div>
      <div class="tip" id="trendTip"></div>
    </section>
  </div>

  <!-- 台账 -->
  <div class="page" id="p-log">
    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#FF4D4F,#FF8082)"><svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg></span>
        <h2>历史台账搜索</h2><span class="tg" id="resCount"></span></div>
      <div class="srch">
        <input id="q" type="search" placeholder="搜食物名 / 日期 / 餐次，如：燕麦、乳清、香蕉、12-08">
        <button id="btnClear">清空</button>
      </div>
      <div class="res" id="res"></div>
    </section>
  </div>

  <!-- 食物库 -->
  <div class="page" id="p-lib">
    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#00C9A7,#3FE0C2)"><svg viewBox="0 0 24 24"><path d="M4 5h16v14H4zM4 10h16M9 5v14"/></svg></span>
        <h2>专属常吃食物库</h2><span class="tg">每 100g / 100ml</span></div>
      <div class="lib" id="lib"></div>
    </section>
  </div>

  <!-- 我的 -->
  <div class="page" id="p-me">
    <section class="card">
      <div class="ch"><span class="ic" style="background:var(--grad)"><svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/></svg></span>
        <h2>个人档案与目标</h2></div>
      <div class="pf" id="pf"></div>
      <div class="tip" id="pfRule"></div>
    </section>
    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#FF9A3C,#FFB766)"><svg viewBox="0 0 24 24"><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M4 9h16"/></svg></span>
        <h2>拍照定标尺寸</h2></div>
      <div class="pf" id="cal"></div>
      <div class="tip" id="calNote"></div>
    </section>
    <section class="card">
      <div class="ch"><span class="ic" style="background:linear-gradient(135deg,#8E6BFF,#B39BFF)"><svg viewBox="0 0 24 24"><path d="M12 3v18M6 7h12M6 12h12M6 17h12"/></svg></span>
        <h2>称重与估算口径</h2></div>
      <div id="rules"></div>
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
      <button class="mbtn ghost" id="btnCancel">取消</button>
      <button class="mbtn pri" id="btnSubmit">添加到看板</button>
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
  document.body.innerHTML = '<div class="wrap"><div class="card" style="margin-top:30px"><div class="ch"><h2>未找到数据</h2></div><div class="tip">同目录下需要 '+DATA_FILENAME+'（内容为 window.DIET_DATA = {...}）。请把数据文件和本页面放在同一个文件夹里。</div></div></div>';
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
var state = { date: null, range: 14, metric: "kcal", q: "", page: "today" };

var $ = function(id){ return document.getElementById(id); };
function num(v){ var n = parseFloat(v); return isNaN(n) ? 0 : n; }
function esc(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]; }); }
function fmt(v, d){ if(v == null || v === "" || isNaN(v)) return "—"; return String(d == null ? Math.round(Number(v)) : +Number(v).toFixed(d)); }
function getProfile(){ return (DATA.profile && DATA.profile[0]) || {}; }
function getTargets(){
  var p = getProfile();
  return { kcal: num(p["目标热量"]), p: num(p["目标蛋白g"]), c: num(p["目标碳水g"]), f: num(p["目标脂肪g"]) };
}
function validDate(d){ return /^\d{4}-\d{2}-\d{2}$/.test(d); }
function wk(d){ if(!validDate(d)) return ""; var p = d.split("-"); return WK[new Date(+p[0], +p[1]-1, +p[2]).getDay()]; }
function md(d){ if(!validDate(d)) return d; var p = d.split("-"); return (+p[1]) + "月" + (+p[2]) + "日"; }
function toast(t){ var el = $("toast"); el.textContent = t; el.classList.add("on"); clearTimeout(el._t); el._t = setTimeout(function(){ el.classList.remove("on"); }, 2000); }
function hl(t, q){ if(!q) return esc(t); var i = t.toLowerCase().indexOf(q.toLowerCase()); if(i < 0) return esc(t);
  return esc(t.slice(0,i)) + "<mark>" + esc(t.slice(i, i+q.length)) + "</mark>" + esc(t.slice(i+q.length)); }

function st(v, t){
  if(!t || t <= 0) return {k:"var(--sub)", t:"未设目标"};
  var r = v / t;
  if(r < 0.9) return {k:"var(--warn)", t:"还差 " + fmt(t - v)};
  if(r > 1.1) return {k:"var(--over)", t:"超出 " + fmt(v - t)};
  return {k:"var(--ok)", t: r >= 0.98 ? "刚好达标" : "还差 " + fmt(t - v)};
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

function renderHeader(){
  var prof = getProfile();
  var titleText = DATA.title || "饮食与健身数据分析";
  $("pageTitle").innerHTML = esc(titleText) + '<small id="sub">' +
    esc(prof["记录人"] || "未建档") + " · " + esc(prof["目标方向"] || "健康饮食") + " · 数据源 " + esc(DATA_FILENAME) + "</small>";
}

function renderStrip(){
  if(!DAYS.length){
    $("strip").innerHTML = '<span style="font-size:12px;color:var(--sub)">暂无记录，点右上角「+」即可记一笔</span>';
    return;
  }
  $("strip").innerHTML = DAYS.map(function(d){
    var p = validDate(d.date) ? d.date.split("-") : ["", "", d.date];
    var cls = "dc" + (d.date === state.date ? " on" : "") + " has";
    var t = d.partial ? "部分" : "";
    var wStr = validDate(d.date) ? ("周" + wk(d.date)) : "记录";
    return '<button class="'+cls+'" data-date="'+esc(d.date)+'"><div class="w">'+wStr+'</div>'+
      '<div class="d num">'+esc(p[2])+'</div><div class="t'+(d.partial?" part":"")+'">'+t+'</div></button>';
  }).join("");
}

function renderDay(){
  var d = dayOf(state.date);
  var TG = getTargets();
  if(!d){
    $("dayTitle").textContent = "今日营养达成";
    $("dayTag").innerHTML = "";
    $("rings").innerHTML = "";
    $("ringL").innerHTML = '<div class="empty">暂无记录</div>';
    $("kpi").innerHTML = "";
    $("mc").innerHTML = "";
    $("rt").innerHTML = "";
    $("rtL").innerHTML = "";
    $("rtTip").textContent = "暂无数据";
    $("meals").innerHTML = '<div class="empty">暂无当日餐次明细</div>';
    $("noteBox").style.display = "none";
    return;
  }
  var L = d.ledger;
  $("dayTitle").textContent = (validDate(d.date) ? (md(d.date) + " 周" + wk(d.date)) : d.date) + " · 营养达成";
  $("dayTag").innerHTML = d.partial ? '<span class="tg part">非全天 / 分餐记录</span>' : '<span class="tg real">全天合计</span>';

  var S = 156, cx = S / 2;
  var rings = [["kcal", cx - 3, "var(--kcal)", 11], ["p", cx - 19, "var(--p)", 10], ["c", cx - 34, "var(--c)", 10]];
  var svg = '<svg width="'+S+'" height="'+S+'" viewBox="0 0 '+S+' '+S+'">';
  rings.forEach(function(r){
    var R = r[1], C = 2 * Math.PI * R, t = TG[r[0]], pct = t > 0 ? (L[r[0]] / t) : 0;
    svg += '<circle cx="'+cx+'" cy="'+cx+'" r="'+R+'" fill="none" stroke="var(--card2)" stroke-width="'+r[3]+'"/>';
    svg += '<circle cx="'+cx+'" cy="'+cx+'" r="'+R+'" fill="none" stroke="'+r[2]+'" stroke-width="'+r[3]+'" stroke-linecap="round" stroke-dasharray="'+C.toFixed(1)+'" stroke-dashoffset="'+(C * (1 - Math.min(1, pct))).toFixed(1)+'" transform="rotate(-90 '+cx+' '+cx+')"/>';
  });
  svg += '</svg>';
  $("rings").innerHTML = svg + '<div class="mid"><div class="big num">'+fmt(L.kcal)+'</div><div class="unit">kcal 已摄入</div></div>';

  $("ringL").innerHTML = [["kcal","热量","var(--kcal)"],["p","蛋白","var(--p)"],["c","碳水","var(--c)"]].map(function(a){
    var v = L[a[0]], t = TG[a[0]], isK = a[0] === "kcal";
    var pctStr = t > 0 ? (fmt(v / t * 100) + "%") : "—";
    var tgtStr = t > 0 ? (" / " + fmt(t) + (isK ? " kcal" : " g")) : (isK ? " kcal" : " g");
    return '<div class="row"><i class="dot" style="background:'+a[2]+'"></i><span class="nm">'+a[1]+'</span>'+
      '<span class="v num">'+fmt(v, isK ? 0 : 1)+'<small>'+tgtStr+'</small></span>'+
      '<span class="pg num" style="color:'+a[2]+'">'+pctStr+'</span></div>';
  }).join("");

  var sK = st(L.kcal, TG.kcal), sP = st(L.p, TG.p), sC = st(L.c, TG.c), sF = st(L.f, TG.f);
  var kCard = function(col, title, val, unit, dec, s, tgt, customNote){
    var numStr = tgt > 0 ? fmt(Math.abs(tgt - val), dec) : fmt(val, dec);
    var noteStr = tgt > 0 ? customNote : "未设目标";
    return '<div class="k"><i style="background:'+col+'"></i><span>'+title+'</span><b class="num">'+numStr+'<small>'+unit+'</small></b><em style="color:'+s.k+'">'+noteStr+'</em></div>';
  };
  $("kpi").innerHTML =
    kCard("var(--kcal)", TG.kcal > 0 ? "热量差额" : "总热量", L.kcal, "kcal", 0, sK, TG.kcal, (L.kcal > TG.kcal ? "超出 " : "还差 ") + fmt(L.kcal / (TG.kcal || 1) * 100) + "% 达成") +
    kCard("var(--p)", TG.p > 0 ? "蛋白差额" : "蛋白质", L.p, "g", 1, sP, TG.p, sP.t) +
    kCard("var(--c)", TG.c > 0 ? "碳水差额" : "碳水", L.c, "g", 1, sC, TG.c, sC.t) +
    kCard("var(--f)", TG.f > 0 ? "脂肪差额" : "脂肪", L.f, "g", 1, sF, TG.f, sF.t);

  $("mc").innerHTML = [["p","蛋白质"],["c","碳水"],["f","脂肪"]].map(function(a){
    var k = a[0], v = L[k], t = TG[k], s = st(v, t), r = t > 0 ? (v / t) : 0;
    return '<div class="mc"><div class="r"><span class="nm">'+a[1]+'</span>'+
      '<span class="v num" style="color:var(--'+k+')">'+fmt(v, 1)+'<small> g</small></span>'+
      '<span class="tg num">'+(t > 0 ? ("目标 " + fmt(t) + " g") : "未设目标")+'</span></div>'+
      '<div class="bar"><i style="width:'+Math.min(100, r * 100).toFixed(1)+'%;background:var(--'+k+')"></i></div>'+
      '<div class="f"><span>'+(t > 0 ? ('达成 <b class="num">'+fmt(r * 100)+'%</b>') : "自由记录")+'</span><span><b style="color:'+s.k+'">'+s.t+(t > 0 ? " g" : "")+'</b></span></div></div>';
  }).join("");

  var kp = L.p * 4, kc = L.c * 4, kf = L.f * 9, sum = kp + kc + kf;
  if(sum > 0){
    var rp = kp / sum * 100, rc = kc / sum * 100, rf = kf / sum * 100;
    $("rt").innerHTML = '<i style="width:'+rp.toFixed(1)+'%;background:var(--p)"></i><i style="width:'+rc.toFixed(1)+'%;background:var(--c)"></i><i style="width:'+rf.toFixed(1)+'%;background:var(--f)"></i>';
    $("rtL").innerHTML = [["蛋白",rp,"var(--p)"],["碳水",rc,"var(--c)"],["脂肪",rf,"var(--f)"]].map(function(a){
      return '<div><span>'+a[0]+'</span><b class="num" style="color:'+a[2]+'">'+fmt(a[1], 1)+'%</b></div>';
    }).join("");
    var tip = [];
    if(rp < 15) tip.push("蛋白供能偏低（健身人群一般建议 15–25%）");
    if(rp > 35) tip.push("蛋白供能偏高");
    if(rf > 35) tip.push("脂肪供能偏高（建议 ≤30%）");
    if(rc < 40) tip.push("碳水供能偏低");
    $("rtTip").innerHTML = "按 4 / 4 / 9 kcal 每克换算，三大营养素供能合计 <b class='num'>"+fmt(sum)+" kcal</b>"+
      (tip.length ? "；" + tip.join("；") + "。" : "；三大营养素配比在常规区间内。") +
      (d.partial ? " <b>注意：当日为非全天记录，占比仅供参考。</b>" : "");
  } else {
    $("rt").innerHTML = "";
    $("rtL").innerHTML = "";
    $("rtTip").textContent = "当日暂无三大营养素数值";
  }

  var bg = {
    "早":"linear-gradient(135deg,#FF9A3C,#FFB766)",
    "午":"linear-gradient(135deg,#0A59F7,#3D7EFF)",
    "晚":"linear-gradient(135deg,#8E6BFF,#B39BFF)",
    "加":"linear-gradient(135deg,#00C9A7,#3FE0C2)"
  };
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
      var bBg = "var(--blue)";
      if(badge.indexOf("早") >= 0) bBg = bg["早"];
      else if(badge.indexOf("午") >= 0) bBg = bg["午"];
      else if(badge.indexOf("晚") >= 0) bBg = bg["晚"];
      else if(badge.indexOf("下") >= 0 || badge.indexOf("加") >= 0 || badge.indexOf("补") >= 0) bBg = bg["加"];
      var meta = singlePart ? ('<b>'+fmt(r["热量千卡"])+'</b> kcal · 蛋白 <b>'+fmt(r["蛋白质克"], 1)+'</b> · 碳水 <b>'+fmt(r["碳水克"], 1)+'</b> · 脂肪 <b>'+fmt(r["脂肪克"], 1)+'</b> g') : "";
      items.push({ badge: badge, content: content, bg: bBg, meta: meta });
    });
  });
  $("meals").innerHTML = items.length ? items.map(function(it){
    return '<div class="meal"><div class="mh"><span class="badge" style="background:'+it.bg+'">'+esc(it.badge)+'</span>'+
      (it.meta ? '<span class="mk num">'+it.meta+'</span>' : '')+
      '</div><div class="mc2">'+esc(it.content)+'</div></div>';
  }).join("") : '<div class="empty">暂无当日餐次明细</div>';

  var nt = "";
  if(d.partial) nt += "<b>非全天：</b>当前日期仅有分餐/阶段记录，系统已按已有记录累加。<br>";
  nt += "<b>台账汇总：</b>当日合计 <b>"+fmt(L.kcal)+" kcal</b>（蛋白 "+fmt(L.p,1)+"g / 碳水 "+fmt(L.c,1)+"g / 脂肪 "+fmt(L.f,1)+"g"+(L.grams>0?" / 共 "+fmt(L.grams,1)+"g":"")+"）。";
  $("noteBox").innerHTML = nt;
  $("noteBox").style.display = "block";
}

function renderChart(){
  var M = METRIC[state.metric], list = DAYS.slice(-state.range), TG = getTargets(), target = TG[state.metric];
  if(!list.length){
    $("chart").innerHTML = '<div class="empty">暂无趋势数据</div>';
    $("trendTip").textContent = "记录饮食后即可在此查看摄入变化与目标达成趋势。";
    return;
  }
  var W = 860, H = 270, padL = 46, padR = 14, padT = 28, padB = 46;
  var maxVal = Math.max.apply(null, list.map(function(d){ return d.ledger[state.metric]; }));
  var max = Math.max(target > 0 ? target * 1.15 : 0, maxVal * 1.15, 10);
  var n = list.length, bw = (W - padL - padR) / n, bar = Math.min(34, bw * 0.56);
  var y = function(v){ return padT + (H - padT - padB) * (1 - v / max); };
  var s = '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="xMidYMid meet">';
  for(var i=0;i<=4;i++){
    var v = max * i / 4, yy = y(v);
    s += '<line x1="'+padL+'" y1="'+yy.toFixed(1)+'" x2="'+(W-padR)+'" y2="'+yy.toFixed(1)+'" stroke="var(--line)" stroke-width="1"/>';
    s += '<text x="'+(padL-8)+'" y="'+(yy+4).toFixed(1)+'" text-anchor="end" font-size="11" fill="var(--sub2)">'+fmt(v)+'</text>';
  }
  if(target > 0){
    var ty = y(target);
    s += '<line x1="'+padL+'" y1="'+ty.toFixed(1)+'" x2="'+(W-padR)+'" y2="'+ty.toFixed(1)+'" stroke="var(--sub)" stroke-width="1.5" stroke-dasharray="5 4"/>';
    s += '<text x="'+(padL+4)+'" y="'+(ty-6).toFixed(1)+'" text-anchor="start" font-size="11" font-weight="700" fill="var(--sub)">目标 '+fmt(target)+' '+M.u+'</text>';
  }
  list.forEach(function(d, i){
    var v = d.ledger[state.metric], cx = padL + bw * i + bw / 2, x = cx - bar / 2, yy = y(v), h = Math.max(2, H - padB - yy), sel = d.date === state.date;
    s += '<g data-date="'+esc(d.date)+'" style="cursor:pointer">';
    s += '<rect x="'+(padL+bw*i)+'" y="'+padT+'" width="'+bw+'" height="'+(H-padT-padB)+'" fill="transparent"/>';
    s += '<rect x="'+x.toFixed(1)+'" y="'+yy.toFixed(1)+'" width="'+bar.toFixed(1)+'" height="'+h.toFixed(1)+'" rx="5" fill="'+M.col+'" opacity="'+(d.partial?0.55:1)+'"/>';
    if(sel) s += '<rect x="'+(x-3).toFixed(1)+'" y="'+(yy-3).toFixed(1)+'" width="'+(bar+6).toFixed(1)+'" height="'+(h+3).toFixed(1)+'" rx="7" fill="none" stroke="var(--blue)" stroke-width="2.5"/>';
    s += '<text x="'+cx.toFixed(1)+'" y="'+(yy-8).toFixed(1)+'" text-anchor="middle" font-size="10.5" font-weight="'+(sel?800:600)+'" fill="'+(sel?"var(--text)":"var(--sub)")+'">'+fmt(v)+'</text>';
    var p = validDate(d.date) ? d.date.split("-") : ["", "", d.date];
    s += '<text x="'+cx.toFixed(1)+'" y="'+(H-padB+17)+'" text-anchor="middle" font-size="11.5" font-weight="'+(sel?800:600)+'" fill="'+(sel?"var(--blue)":"var(--sub)")+'">'+esc(p[1] ? (p[1]+"-"+p[2]) : d.date)+'</text>';
    s += '<text x="'+cx.toFixed(1)+'" y="'+(H-padB+31)+'" text-anchor="middle" font-size="10" fill="var(--sub2)">'+(d.partial?"部分":(validDate(d.date)?"周"+wk(d.date):""))+'</text></g>';
  });
  s += '</svg>';
  $("chart").innerHTML = s;

  var cnt = 0, hit = 0;
  DAYS.forEach(function(d){
    if(!d.partial){
      cnt++;
      if(target > 0 && d.ledger[state.metric] >= target * 0.9 && d.ledger[state.metric] <= target * 1.1) hit++;
    }
  });
  $("trendTip").innerHTML = "<b>统计：</b>共记录 "+DAYS.length+" 天，其中 "+cnt+" 天为全天完整记录"+
    (target > 0 ? ("，当前指标达标（目标 ±10%）"+hit+" 天。") : "（设置目标后可自动统计达标天数）。");
}

function renderLib(){
  var items = DATA.custom_foods || [];
  if(!items.length){
    $("lib").innerHTML = '<div class="empty">暂无专属常吃食物，拍一张蛋白粉、燕麦或牛奶营养成分表即可永久存入。</div>';
    return;
  }
  $("lib").innerHTML = items.map(function(f){
    return '<div class="li"><div class="lt"><span class="ln">'+esc(f["食物"])+'</span><span class="sc label">专属标签</span></div>'+
      '<div class="lm num"><div class="pk"><span>热量 kcal</span><b>'+fmt(f["热量"])+'</b></div><div class="pp"><span>蛋白 g</span><b>'+fmt(f["蛋白"], 1)+'</b></div>'+
      '<div class="pc"><span>碳水 g</span><b>'+fmt(f["碳水"], 1)+'</b></div><div class="pf"><span>脂肪 g</span><b>'+fmt(f["脂肪"], 1)+'</b></div></div>'+
      (f["备注"] ? '<div class="lnt">'+esc(f["备注"])+'</div>' : '')+'</div>';
  }).join("");
}

function renderProfile(){
  var P = getProfile();
  var cell = function(n, v, u, sm){
    var empty = (v === undefined || v === null || v === "");
    return '<div><span>'+esc(n)+'</span><b class="'+(sm?"sm":"num")+'">'+(empty ? '<small style="font-size:12.5px">未填</small>' : (esc(v) + (u ? '<small> '+u+'</small>' : '')))+'</b></div>';
  };
  $("pf").innerHTML =
    cell("记录人", P["记录人"], "", false) +
    cell("性别", P["性别"], "", false) +
    cell("身高", P["身高cm"], "cm", false) +
    cell("体重", P["体重kg"], "kg", false) +
    cell("目标方向", P["目标方向"], "", false) +
    cell("目标热量", P["目标热量"], "kcal", false) +
    cell("目标蛋白", P["目标蛋白g"], "g", false) +
    cell("目标碳水", P["目标碳水g"], "g", false) +
    cell("目标脂肪", P["目标脂肪g"], "g", false) +
    cell("训练频率", P["训练频率与时长"], "", true) +
    cell("忌口/过敏", P["忌口/过敏/素食"], "", true);

  $("pfRule").innerHTML = "<b>建档状态：</b>" + esc(P["状态"] || "未建档") +
    (P["最后更新"] ? (" · 更新于 " + esc(P["最后更新"])) : "") +
    "<br><b>口径说明：</b>碳蛋白脂按体重（g/kg）计算，维生素与矿物质按性别和年龄段固定参考值核对。";

  $("cal").innerHTML =
    cell("手机长", P["手机长cm"], "cm", false) +
    cell("手机宽", P["手机宽cm"], "cm", false) +
    cell("中指第一节", P["中指第一节cm"], "cm", false) +
    cell("中指全长", P["中指全长cm"], "cm", false) +
    cell("定标日期", P["定标日期"], "", false);

  $("calNote").textContent = (P["手机长cm"] && P["中指全长cm"])
    ? "已完成拍照量尺定标：拍餐食照时把手机或手平放在食物旁同一平面，估重误差可收窄至约 ±15%。"
    : "尚未完成拍照定标：量好中指第一节、手机长宽和左右手中指全长（cm）并在对话报数即可保存。";

  var rules = [
    { item: "数据优先级", rule: "包装营养标签 > 用户报克数 > 人工核实表 > 1677 条食物成分表 > 估重区间" },
    { item: "能量口径", rule: "优先取标签或食物表能量值，缺失时按蛋白×4 + 碳水×4 + 脂肪×9 估算" },
    { item: "熟食折干", rule: "熟米饭、熟面条、熟饼不直接套干粉数值，按含水率或熟食密度表折算" },
    { item: "去皮称重", rule: "连勺或连碗称重时自动扣除自报空重，只记录可食部分净重" }
  ];
  $("rules").innerHTML = rules.map(function(r){
    return '<div class="rule"><span class="rk">'+esc(r.item)+'</span><span class="rv">'+esc(r.rule)+'</span></div>';
  }).join("");

  $("foot").innerHTML = "独立数据库 " + esc(DATA_FILENAME) + " · 共 " + (DATA.rows || []).length + " 条明细记录<br>" +
    "数据源：《中国食物成分表标准版（第 6 版）》与用户个人标签库<br>本看板只做饮食记录与对照，不替代医生或注册营养师的专业判断。";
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
    var b = d.partial ? '<span class="sc estimate">非全天</span>' : '<span class="sc label">全天合计</span>';
    return '<div class="rz'+(d.date === state.date ? " on" : "")+'" data-date="'+esc(d.date)+'">'+
      '<div class="rh"><span class="rd num">'+hl(d.date, q)+'</span><span class="rw">'+(validDate(d.date)?"周"+wk(d.date):"")+'</span>'+b+
      '<span class="rm num"><b>'+fmt(L.kcal)+'</b> kcal · 蛋白 <b>'+fmt(L.p,1)+'</b> · 碳水 <b>'+fmt(L.c,1)+'</b> · 脂肪 <b>'+fmt(L.f,1)+'</b> g</span></div>'+
      '<div class="rt">'+hl(foods, q)+'</div></div>';
  }).join("");
}

function renderAll(){ renderHeader(); renderStrip(); renderDay(); renderChart(); renderLib(); renderProfile(); renderSearch(); }

function go(date){
  state.date = date; renderStrip(); renderDay(); renderChart(); renderSearch();
  var c = document.querySelector('.dc[data-date="'+date+'"]');
  if(c && c.scrollIntoView) c.scrollIntoView({block:"nearest", inline:"center", behavior:"smooth"});
}

$("strip").addEventListener("click", function(e){ var el = e.target.closest("[data-date]"); if(el) go(el.dataset.date); });
$("chart").addEventListener("click", function(e){ var el = e.target.closest("[data-date]"); if(el) go(el.dataset.date); });
$("res").addEventListener("click", function(e){ var el = e.target.closest("[data-date]"); if(el){ go(el.dataset.date); switchPage("today"); } });
function seg(id, key, fn){ $(id).addEventListener("click", function(e){ var b = e.target.closest("button"); if(!b) return;
  [].forEach.call(this.children, function(c){ c.classList.toggle("on", c === b); }); state[key] = b.dataset[key === "range" ? "r" : "m"]; fn(); }); }
seg("segRange", "range", renderChart);
seg("segMetric", "metric", renderChart);
$("q").addEventListener("input", function(){ state.q = this.value; renderSearch(); });
$("btnClear").addEventListener("click", function(){ $("q").value = ""; state.q = ""; renderSearch(); });

function switchPage(p){
  state.page = p;
  [].forEach.call(document.querySelectorAll(".page"), function(el){ el.classList.toggle("on", el.id === "p-" + p); });
  [].forEach.call(document.querySelectorAll(".tb2"), function(el){ el.classList.toggle("on", el.dataset.p === p); });
  window.scrollTo({top:0, behavior:"smooth"});
}
document.querySelector(".tbin").addEventListener("click", function(e){ var b = e.target.closest(".tb2"); if(b) switchPage(b.dataset.p); });

$("btnTheme").addEventListener("click", function(){
  var cur = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", cur);
  try{ localStorage.setItem("diet-theme-energy", cur); }catch(e){}
});
try{ var t = localStorage.getItem("diet-theme-energy"); if(t) document.documentElement.setAttribute("data-theme", t); }catch(e){}

$("btnExport").addEventListener("click", function(){
  var head = "// 健身饮食独立数据库（方案 B：直接修改本文件，刷新 HTML 看板即可生效）\nwindow.DIET_DATA = ";
  var blob = new Blob([head + JSON.stringify(DATA, null, 2) + ";\n"], {type:"text/javascript;charset=utf-8"});
  var a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = DATA_FILENAME;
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
  buildDaily(); renderAll(); switchPage("today");
  toast("已添加到看板，记得点右上角导出覆盖 " + DATA_FILENAME);
});

buildDaily();
renderAll();
var last = document.querySelector(".dc.on");
if(last && last.scrollIntoView) setTimeout(function(){ last.scrollIntoView({block:"nearest", inline:"end"}); }, 30);
if(location.hash){ var hp = location.hash.slice(1); if($("p-" + hp)) switchPage(hp); }
window.addEventListener("hashchange", function(){ var hp = location.hash.slice(1); if($("p-" + hp)) switchPage(hp); });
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
