#!/usr/bin/env python3
"""計算結果(.result.json) を 請求書サンプル（請求書サンプル/2025-08-31_RENT8月内装工事.pdf）と
同じ形式の HTML / PDF にする。

使い方:
  python3 tools/quote.py calc 請求書/xxx.json        → xxx.result.json
  python3 tools/invoice.py 請求書/xxx.result.json    → xxx.html / xxx.pdf

JSON で使う項目:
  宛先, 宛先担当(任意), 宛先住所(任意・改行は \\n), 書類No, 日付(請求日), 支払期限(振込期限), 件名, 備考
発行者情報は data/company.json、振込先は data/private.json の "振込先"（GitHub には送らない）。
"""
import base64
import html
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROWS_MIN = 10  # 明細欄の最低行数（サンプルは 7 行＋空欄 3 行）


def e(s):
    return html.escape(str(s if s is not None else ""))


def yen(v):
    return "" if v is None or v == "" else f"{int(v):,}円"


def slash_date(d):
    return d.replace("-", "/") if d else ""


def load_json(name):
    p = ROOT / "data" / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def img_tag(rel, cls):
    p = ROOT / rel if rel else None
    if not p or not p.exists():
        return ""
    return f'<img class="{cls}" src="data:image/png;base64,{base64.b64encode(p.read_bytes()).decode()}">'


FONT_DIR = ROOT / "assets" / "fonts"


def font_css():
    """同梱の Noto Sans JP（OFL）を埋め込む。太字も本物の太字書体になり、PDF の文字がにじまない。"""
    css = []
    for w in (400, 700):
        for sub in ("latin", "latin-ext", "japanese"):
            f = FONT_DIR / f"noto-sans-jp-{sub}-{w}-normal.woff2"
            if f.exists():
                css.append(f"@font-face {{ font-family:'NotoJP'; font-weight:{w}; "
                           f"src:url('{f.as_uri()}') format('woff2'); }}")
    return "\n".join(css)


def render(res):
    co = load_json("company.json")
    priv = load_json("private.json")
    bank = res.get("振込先") or priv.get("振込先", "")
    # 請求書は個人事業主として出す（ユーザー指定）：private.json の「請求書発行者」を優先。
    # 会社名・登録番号は空（インボイス未登録）
    co = {**co, **priv.get("請求書発行者", {})}
    seal = img_tag(co.get("請求書印", "assets/丸印_五角.png"), "seal")

    rows = []
    for l in res["明細"]:
        k = l.get("種別", "明細")
        if k == "空行":
            continue
        if k in ("見出し", "注記"):
            rows.append(f'<tr><td>{e(l["品名"])}</td><td></td><td></td><td></td><td></td></tr>')
            continue
        name = l["品名"] + (f'　{l["規格"]}' if l.get("規格") else "")
        rows.append(f'<tr><td>{e(name)}</td><td class="r">{yen(l.get("単価")) if l.get("単価") is not None else yen(l.get("金額"))}</td>'
                    f'<td class="r">{e(l.get("数量") or (1 if l.get("単価") is None else ""))}</td>'
                    f'<td>{e(l.get("単位"))}</td><td class="r">{yen(l.get("金額"))}</td></tr>')
    while len(rows) < ROWS_MIN:
        rows.append('<tr><td></td><td></td><td></td><td></td><td></td></tr>')

    rate = int(round(float(res.get("税率", 0.10)) * 100))
    t8 = res["小計"] if rate == 8 else 0
    t10 = res["小計"] if rate == 10 else 0
    tax8 = res["消費税"] if rate == 8 else 0
    tax10 = res["消費税"] if rate == 10 else 0
    to_name = res.get("宛先", "")
    to_person = f'{res["宛先担当"]} 様' if res.get("宛先担当") else f"{to_name} 様"
    to_addr = "<br>".join(e(x) for x in str(res.get("宛先住所", "")).split("\n") if x)
    reg = f'<div>登録番号：{e(co["登録番号"])}</div>' if co.get("登録番号") else ""

    return f"""<!doctype html><html lang="ja"><head><meta charset="utf-8">
<title>御請求書 - {e(res.get('件名',''))}</title>
<style>
@page {{ size: A4; margin: 0; }}
{font_css()}
* {{ box-sizing:border-box; }}
body {{ font-synthesis:none; margin:0; background:#fff; color:#000; font-family:"NotoJP","IPAPGothic","IPAGothic","Hiragino Sans","Yu Gothic",sans-serif; }}
.page {{ width:210mm; height:297mm; padding:10mm 8mm; font-size:9pt; position:relative; }}
.pageno {{ text-align:right; font-size:8pt; }}
.no {{ margin:8mm 0 0 auto; width:53mm; border-bottom:1px solid #000; padding-bottom:1mm; }}
.head {{ display:flex; justify-content:space-between; align-items:flex-end; }}
.left {{ width:89mm; margin-left:10mm; }}
.right {{ width:59mm; position:relative; }}
h1 {{ margin:2mm 0 3mm; background:#1a86d8; color:#fff; font-size:15pt; font-weight:bold;
     padding:1.5mm 3mm; border-radius:1.5mm; }}
.to1 {{ font-size:10.5pt; }}
.to2 {{ font-size:12pt; text-align:right; border-bottom:1px solid #000; padding:1.5mm 0 0.5mm; }}
.toaddr {{ margin-top:1mm; line-height:1.5; min-height:14mm; }}
.greet {{ margin-top:8mm; line-height:2; white-space:nowrap; }}
.kv {{ margin-top:3mm; }}
.kv div {{ display:flex; border-bottom:1px solid #000; padding:1mm 0 0.6mm; }}
.kv div span:first-child {{ width:36mm; }}
.kv div.amt span:last-child {{ margin-left:auto; }}
.kv div.amt {{ padding-top:2mm; }}
.me {{ line-height:1.45; position:relative; margin-bottom:9mm; }}
.me .nm {{ font-size:10pt; }}
.me .tanto {{ border-bottom:1px solid #000; padding:1mm 0 0.8mm; margin-top:1mm; }}
.seal {{ position:absolute; right:-1mm; top:1mm; width:9.5mm; opacity:.85; }}
table {{ border-collapse:collapse; width:100%; }}
.items {{ margin-top:8mm; table-layout:fixed; }}
.items th {{ background:#eee; font-weight:normal; text-align:left; }}
.items th, .items td {{ border:1px solid #000; height:7mm; padding:0 1.3mm; }}
.r {{ text-align:right; }}
.sumwrap {{ display:flex; justify-content:flex-end; }}
.sum {{ width:46.5%; }}
.sum td {{ border:1px solid #000; height:7mm; padding:0 1.3mm; }}
.sum td.k {{ background:#eee; width:46%; }}
.sum tr.tax td {{ height:5.5mm; font-size:7pt; }}
.sum tr.tax span {{ display:inline-block; }}
.bik {{ margin-top:2.5mm; border:1px solid #000; }}
.bik .h {{ background:#eee; text-align:center; border-bottom:1px solid #000; padding:0.8mm; }}
.bik .b {{ min-height:19mm; padding:1.5mm; white-space:pre-wrap; }}
.bank {{ margin-top:1.5mm; line-height:1.9; }}
</style></head><body><div class="page">
<div class="pageno">1/1 ページ</div>
<div class="no">No. {e(res.get('書類No',''))}</div>
<div class="head">
 <div class="left">
  <h1>御請求書</h1>
  <div class="to1">{e(to_name)}</div>
  <div class="to2">{e(to_person)}</div>
  <div class="toaddr">{to_addr}</div>
  <div class="greet">平素は格別のお引き立てを賜り厚く御礼申し上げます。下記の通り<br>ご請求申し上げます。</div>
  <div class="kv">
   <div><span>請求日</span><span>{e(slash_date(res.get('日付', date.today().isoformat())))}</span></div>
   <div><span>振込期限</span><span>{e(slash_date(res.get('支払期限','')))}</span></div>
   <div><span>件名</span><span>{e(res.get('件名',''))}</span></div>
   <div class="amt"><span>御請求金額（税込）</span><span>{yen(res['合計'])}</span></div>
  </div>
 </div>
 <div class="right">
  <div class="me">{seal}
   {f'<div class="nm">{e(co["会社名"])}</div>' if co.get('会社名') else ''}
   <div>〒{e(co.get('郵便番号',''))}</div>
   <div>{e(co.get('住所1',''))}{e(co.get('住所2',''))}</div>
   <div>Tel:{e(co.get('TEL','').replace('-', ''))}</div>
   {reg}
   <div class="tanto">担当：　{e(co.get('担当者',''))}</div>
  </div>
 </div>
</div>
<table class="items"><colgroup><col style="width:47.5%"><col style="width:15.5%"><col style="width:7.8%"><col style="width:7.8%"><col></colgroup>
<tr><th>名称</th><th>単価</th><th>数量</th><th>単位</th><th>金額</th></tr>
{''.join(rows)}
</table>
<div class="sumwrap"><table class="sum">
<tr><td class="k">小計</td><td class="r">{yen(res['小計'])}</td></tr>
<tr><td class="k">消費税</td><td class="r">{yen(res['消費税'])}</td></tr>
<tr><td class="k">合計</td><td class="r">{yen(res['合計'])}</td></tr>
<tr class="tax"><td colspan="2"><span style="width:22%">8%対象</span><span style="width:24%;text-align:right">{yen(t8)}</span>
 <span style="width:6%;text-align:center">|</span><span style="width:24%">消費税額</span><span style="width:23%;text-align:right">{yen(tax8)}</span></td></tr>
<tr class="tax"><td colspan="2"><span style="width:22%">10%対象</span><span style="width:24%;text-align:right">{yen(t10)}</span>
 <span style="width:6%;text-align:center">|</span><span style="width:24%">消費税額</span><span style="width:23%;text-align:right">{yen(tax10)}</span></td></tr>
</table></div>
<div class="bik"><div class="h">備考</div><div class="b">{e(res.get('備考',''))}</div></div>
<div class="bank">お支払いは下記銀行口座へ振り込みくださいますようお願い申し上げます。<br>【振込先】<br>口座： {e(bank) or '（振込先未登録）'}</div>
</div></body></html>"""


def main():
    src = Path(sys.argv[1])
    res = json.loads(src.read_text(encoding="utf-8"))
    stem = src.name.replace(".result.json", "")
    out_html = src.with_name(stem + ".html")
    out_html.write_text(render(res), encoding="utf-8")
    out_pdf = src.with_name(stem + ".pdf")
    subprocess.run(["node", str(ROOT / "tools" / "pdf.js"), str(out_html), str(out_pdf)], check=True)
    print(f"→ {out_html}\n→ {out_pdf}")


if __name__ == "__main__":
    main()
