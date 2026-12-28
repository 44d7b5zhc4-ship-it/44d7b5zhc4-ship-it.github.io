#!/usr/bin/env python3
"""data/report.json から静的サイト全体を再生成する。
使い方: python3 tools/build.py
週次更新: Spaceのgetreport結果を data/report.json の reports 先頭に追加/置換してから実行する。
reports の各要素は getreport の report と同じ形（tallyDate, season, sourceName,
entries[{rank,name,types,diff,moves,items,abilities,natures}], news[...]）を想定。
moves等の要素は {"name":..., "rate":..., "type":...} 形式。
"""
import json, html, os, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_cfg_path = os.path.join(ROOT, "data/site-config.json")
CONFIG = json.load(open(_cfg_path, encoding="utf-8")) if os.path.exists(_cfg_path) else {}
BASE = CONFIG.get("base_url", "https://44d7b5zhc4-ship-it.github.io").rstrip("/")
AUTHOR = "しゅう"

CSS = """
body{font-family:"Meiryo UI",Meiryo,"Hiragino Kaku Gothic ProN",sans-serif;color:#222;background:#fdfcf8;margin:0;line-height:1.75;font-size:15px}
main{max-width:860px;margin:0 auto;padding:24px 18px 60px}
header.site{border-bottom:3px double #555;padding-bottom:10px;margin-bottom:18px}
header.site .title{font-size:26px;font-weight:bold;letter-spacing:.02em}
header.site .sub{color:#555;font-size:13px}
h1{font-size:24px;border-bottom:2px solid #333;padding-bottom:6px;margin:28px 0 12px}
h2{font-size:19px;border-bottom:1px solid #999;padding-bottom:4px;margin:30px 0 10px}
h3{font-size:16px;margin:22px 0 6px}
a{color:#14507a}
table{border-collapse:collapse;width:100%;margin:10px 0 18px;font-size:14px}
th,td{border-bottom:1px dotted #aaa;padding:5px 8px;text-align:left;vertical-align:top}
th{border-bottom:1px solid #666;background:#f3f0e6}
td.num,th.num{text-align:right;white-space:nowrap}
.meta{color:#555;font-size:13px}
.toc{border-top:1px dotted #999;border-bottom:1px dotted #999;padding:8px 4px;margin:16px 0;font-size:14px}
.toc a{margin-right:14px}
details{border-bottom:1px dotted #bbb;padding:4px 0}
summary{cursor:pointer;padding:4px 0}
.small{font-size:13px;color:#444}
footer{border-top:3px double #555;margin-top:44px;padding-top:12px;font-size:13px;color:#444}
.news li{margin:6px 0}
.up{color:#a33}.down{color:#36c}
@media(max-width:640px){table{font-size:13px}th,td{padding:4px 5px}header.site .title{font-size:21px}}
"""

def esc(x): return html.escape(str(x), quote=True)
def diff_str(d):
    if d is None: return "－"
    if d > 0: return f'<span class="up">↑{d}</span>'
    if d < 0: return f'<span class="down">↓{abs(d)}</span>'
    return "→0"
def rates(items, with_type=False):
    if not items: return "（内訳なし）"
    out = []
    for it in items:
        t = f'（{esc(it["type"])}）' if with_type and it.get("type") else ""
        out.append(f'{esc(it["name"])}{t} {it["rate"]}%')
    return "、".join(out)

def jsonld(report, url):
    items = [{"@type": "ListItem", "position": e["rank"], "name": e["name"]} for e in report["entries"]]
    data = [
        {"@context": "https://schema.org", "@type": "Article",
         "headline": f'ポケモンチャンピオンズ シングル環境レポート {report["tallyDate"]}集計',
         "author": {"@type": "Person", "name": AUTHOR},
         "datePublished": report["tallyDate"], "url": url, "inLanguage": "ja"},
        {"@context": "https://schema.org", "@type": "Dataset",
         "name": f'ポケモンチャンピオンズ シングル TOP30 {report["tallyDate"]}集計',
         "description": f'シーズン{report["season"]} シングル対戦の使用率TOP30と技・持ち物・特性・性格の採用率。出典: {report["sourceName"]}。',
         "creator": {"@type": "Person", "name": AUTHOR},
         "datePublished": report["tallyDate"], "url": url,
         "distribution": {"@type": "DataDownload", "encodingFormat": "application/json",
                          "contentUrl": BASE + "/data/report.json"}},
        {"@context": "https://schema.org", "@type": "ItemList",
         "name": f'シングル使用率TOP30（{report["tallyDate"]}集計）',
         "numberOfItems": len(items), "itemListElement": items},
    ]
    return "\n".join(
        '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script>"
        for d in data)


def monetization_html():
    """設定済みのときだけ広告・アフィリエイト枠を出す。未設定なら何も出さない。"""
    parts = []
    pub = (CONFIG.get("adsense_publisher_id") or "").strip()
    slot = (CONFIG.get("adsense_slot_id") or "").strip()
    if pub and slot:
        parts.append(
            '<div class="ad"><p class="small">広告</p>'
            f'<ins class="adsbygoogle" style="display:block" data-ad-client="{esc(pub)}" '
            f'data-ad-slot="{esc(slot)}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
            '<script>(adsbygoogle = window.adsbygoogle || []).push({});</script></div>')
    links = []
    tag = (CONFIG.get("amazon_associate_id") or "").strip()
    for item in CONFIG.get("affiliate_links") or []:
        label = item.get("label", "")
        if item.get("asin") and tag:
            url = f'https://www.amazon.co.jp/dp/{item["asin"]}?tag={tag}'
        elif item.get("url"):
            url = item["url"]
        else:
            continue
        if label:
            links.append(f'<li><a href="{esc(url)}" rel="nofollow sponsored noopener" target="_blank">{esc(label)}</a></li>')
    if links:
        parts.append('<div class="affiliate"><p class="small">PR（アフィリエイトリンクを含みます）</p><ul>'
                     + "".join(links) + "</ul></div>")
    return "\n".join(parts)

def adsense_head():
    pub = (CONFIG.get("adsense_publisher_id") or "").strip()
    if not pub:
        return ""
    return (f'<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
            f'?client={esc(pub)}" crossorigin="anonymous"></script>')


def analytics_head():
    code = (CONFIG.get("goatcounter_code") or "").strip()
    if not code:
        return ""
    return (f'<script data-goatcounter="https://{esc(code)}.goatcounter.com/count" '
            'async src="//gc.zgo.at/count.js"></script>')

def page(title, desc, url, body, report=None):
    ld = jsonld(report, url) if report else ""
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{url}">
<style>{CSS}</style>
{adsense_head()}
{analytics_head()}
{ld}
</head>
<body>
<main>
<header class="site">
<div class="title"><a href="/" style="color:#222;text-decoration:none">チャンピオンズ シングル環境メモ</a></div>
<div class="sub">書いてる人: {AUTHOR}（第3世代から対戦）／シングル環境を毎週まとめている</div>
</header>
{body}
{monetization_html()}
<footer>
<p>書いてる人: {AUTHOR}。第3世代からポケモン対戦をしている。チャンピオンズのシングル環境を毎週まとめている。</p>
<p class="small">非公式の個人サイト。ポケモンの名称等は各権利者に帰属する。数字の出典は各週ページに明記。</p>
<p class="small"><a href="/privacy/">プライバシーポリシー</a>／<a href="/summary.txt">テキスト版サマリー</a>／<a href="/data/report.json">データ（JSON）</a>／<a href="/llms.txt">llms.txt</a></p>
</footer>
</main>
</body>
</html>
"""

def report_body(r, reports, is_top=False):
    e = r["entries"]
    top3 = "、".join(f'{x["rank"]}位 {x["name"]}' for x in e[:3])
    risers = sorted([x for x in e if (x.get("diff") or 0) > 0], key=lambda x: -x["diff"])[:3]
    fallers = sorted([x for x in e if (x.get("diff") or 0) < 0], key=lambda x: x["diff"])[:3]
    rise = "、".join(f'{x["name"]}（{x["rank"]}位、↑{x["diff"]}）' for x in risers) or "なし"
    fall = "、".join(f'{x["name"]}（{x["rank"]}位、↓{abs(x["diff"])}）' for x in fallers) or "なし"
    rows = "\n".join(
        f'<tr><td class="num">{x["rank"]}</td><td>{esc(x["name"])}</td>'
        f'<td>{esc("・".join(x.get("types") or [])) or "－"}</td>'
        f'<td class="num">{diff_str(x.get("diff"))}</td>'
        f'<td>{esc(x["moves"][0]["name"]) if x.get("moves") else "－"}'
        f'{" " + str(x["moves"][0]["rate"]) + "%" if x.get("moves") else ""}</td>'
        f'<td>{esc(x["items"][0]["name"]) if x.get("items") else "－"}'
        f'{" " + str(x["items"][0]["rate"]) + "%" if x.get("items") else ""}</td></tr>'
        for x in e)
    details = []
    for x in e:
        if not x.get("moves"):
            details.append(f'<h3>{x["rank"]}位 {esc(x["name"])}</h3><p class="small">出典側に個別ページがないため、採用率の内訳は出せていない。</p>')
            continue
        details.append(f"""<h3>{x["rank"]}位 {esc(x["name"])}（{esc("・".join(x.get("types") or []))}）</h3>
<table>
<tr><th>技（採用率）</th><td>{rates(x["moves"], True)}</td></tr>
<tr><th>持ち物</th><td>{rates(x["items"])}</td></tr>
<tr><th>特性</th><td>{rates(x["abilities"])}</td></tr>
<tr><th>性格</th><td>{rates(x["natures"])}</td></tr>
</table>""")
    weeks = "\n".join(
        f'<li><a href="/weeks/{w["tallyDate"]}/">{w["tallyDate"]}集計（シーズン{w["season"]}）</a>'
        + ("（最新）" if w is reports[0] else "") + "</li>" for w in reports)
    news = ""
    if r.get("news"):
        lis = "\n".join(
            f'<li>{esc(n["date"])}［{esc(n["category"])}］<a href="{esc(n["url"])}">{esc(n["title"])}</a></li>'
            for n in r["news"])
        news = f"""<h2 id="other">その他</h2>
<p class="small">チャンピオンズ以外のポケモン公式ニュース。出典: {esc(r.get("newsSourceName","公式サイト"))}。</p>
<ul class="news">
{lis}
</ul>"""
    return f"""<h1>シングル環境レポート {r["tallyDate"]}集計</h1>
<p class="meta">シーズン{r["season"]}（{esc(r.get("seasonSpan",""))}）／シングル対戦のみ／集計日 {r["tallyDate"]}／採用率の集計日 {esc(r.get("detailDate",""))}／出典: <a href="{esc(r["sourceUrl"])}">{esc(r["sourceName"])}</a>／順位変動は{esc(r.get("compareNote","前回"))}の比較</p>
<h2 id="summary">今週のまとめ</h2>
<p>上位3匹は{top3}。上がったのは{rise}。下がったのは{fall}。30位は{e[-1]["name"]}。</p>
<nav class="toc">目次: <a href="#summary">今週のまとめ</a><a href="#top30">TOP30</a><a href="#detail">各ポケモンの採用率</a><a href="#weeks">過去の週</a>{'<a href="#other">その他</a>' if news else ''}</nav>
<h2 id="top30">TOP30</h2>
<table>
<thead><tr><th class="num">順位</th><th>ポケモン</th><th>タイプ</th><th class="num">変動</th><th>最多の技</th><th>最多の持ち物</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<h2 id="detail">各ポケモンの採用率</h2>
<p class="small">技・持ち物・特性・性格の採用率（{esc(r.get("detailDate",""))}集計、出典: {esc(r["sourceName"])}）。</p>
{chr(10).join(details)}
<h2 id="weeks">過去の週</h2>
<ul>
{weeks}
</ul>
{news}
"""

def main():
    data = json.load(open(os.path.join(ROOT, "data/report.json"), encoding="utf-8"))
    reports = sorted(data["reports"], key=lambda r: r["tallyDate"], reverse=True)
    latest = reports[0]
    urls = [BASE + "/"]
    # トップ = 最新週
    desc = (f'ポケモンチャンピオンズ シングル環境レポート。{latest["tallyDate"]}集計、'
            f'1位{latest["entries"][0]["name"]}。TOP30と採用率、出典{latest["sourceName"]}。')
    write("index.html", page(f'チャンピオンズ シングル環境メモ {latest["tallyDate"]}集計', desc,
                             BASE + "/", report_body(latest, reports, True), latest))
    for r in reports:
        url = f'{BASE}/weeks/{r["tallyDate"]}/'
        urls.append(url)
        d = (f'ポケモンチャンピオンズ シングル環境レポート {r["tallyDate"]}集計。'
             f'1位{r["entries"][0]["name"]}、30位{r["entries"][-1]["name"]}。出典{r["sourceName"]}。')
        write(f'weeks/{r["tallyDate"]}/index.html',
              page(f'シングル環境レポート {r["tallyDate"]}集計', d, url, report_body(r, reports), r))

    privacy_body = """<h1>プライバシーポリシー</h1>
<h2>このサイトについて</h2>
<p>当サイトは個人が運営する非公式のファンサイトです。任天堂、クリーチャーズ、ゲームフリーク等の公式とは関係ありません。ポケットモンスター、ポケモン、Pokémonは任天堂・クリーチャーズ・ゲームフリークの登録商標です。掲載する数字・ニュースの出典は各ページに明記しています。</p>
<h2>アクセス解析・広告・アフィリエイトについて</h2>
<p>当サイトでは、アクセス解析ツール（GoatCounter等。Cookieを使わない解析を利用する場合があります）、広告配信サービス（Google AdSense等）、アフィリエイトプログラム（Amazonアソシエイト等）を利用する場合があります。これらのサービスは、広告配信や効果測定のためにCookie等を使用し、閲覧者の情報を取得する場合があります。取得される情報の取り扱いは、各サービス提供者のプライバシーポリシーに従います。</p>
<p>アフィリエイトリンクを掲載する場合は、リンクの近くに「PR」と表記します。</p>
<h2>免責事項</h2>
<p>掲載内容の正確性には配慮していますが、内容を保証するものではありません。集計データは出典元の集計時点のもので、実際の対戦環境と異なる場合があります。当サイトの利用により生じた損害について、運営者は責任を負いません。リンク先の内容についても同様です。</p>
<h2>問い合わせ先</h2>
<p>問い合わせ先は未設定です。</p>
"""
    write("privacy/index.html", page("プライバシーポリシー", "当サイトのプライバシーポリシーと免責事項。",
                                     BASE + "/privacy/", privacy_body))
    urls.append(BASE + "/privacy/")
    pub = (CONFIG.get("adsense_publisher_id") or "").strip()
    if pub:
        pub_id = pub[3:] if pub.startswith("ca-") else pub
        write("ads.txt", f"google.com, {pub_id}, DIRECT, f08c47fec0942fa0\n")
    # summary.txt / llms.txt / robots.txt / sitemap.xml
    lines = [f'ポケモンチャンピオンズ シングル環境レポート（{latest["tallyDate"]}集計、シーズン{latest["season"]}、出典: {latest["sourceName"]} {latest["sourceUrl"]}）',
             f'著者: {AUTHOR}（第3世代から対戦、シングル環境を毎週まとめている）', ""]
    for x in latest["entries"]:
        mv = rates(x["moves"], True) if x.get("moves") else "内訳なし"
        lines.append(f'{x["rank"]}位 {x["name"]}（{"・".join(x.get("types") or [])}）技: {mv} / 持ち物: {rates(x["items"])} / 特性: {rates(x["abilities"])} / 性格: {rates(x["natures"])}')
    if latest.get("news"):
        lines += ["", "その他（公式ニュース）:"]
        lines += [f'- {n["date"]} [{n["category"]}] {n["title"]} {n["url"]}' for n in latest["news"]]
    lines += ["", f'週ページ: {BASE}/weeks/{latest["tallyDate"]}/', f'データ: {BASE}/data/report.json']
    write("summary.txt", "\n".join(lines) + "\n")
    write("llms.txt", f"""# チャンピオンズ シングル環境メモ

> ポケモンチャンピオンズのシングル対戦環境を毎週まとめる個人サイト。著者は{AUTHOR}（第3世代から対戦）。最新は{latest["tallyDate"]}集計（シーズン{latest["season"]}、出典: {latest["sourceName"]}）、1位は{latest["entries"][0]["name"]}。

## ページ
- [最新レポート]({BASE}/): TOP30、採用率、今週のまとめ
- [テキスト版サマリー]({BASE}/summary.txt): 機械可読な要約
- [データJSON]({BASE}/data/report.json): 全週の生データ
""" + "".join(f'- [{r["tallyDate"]}集計]({BASE}/weeks/{r["tallyDate"]}/)\n' for r in reports))
    bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-Web", "anthropic-ai",
            "PerplexityBot", "Perplexity-User", "Google-Extended", "CCBot", "Applebot-Extended",
            "Meta-ExternalAgent", "Bytespider", "cohere-ai"]
    robots = "User-agent: *\nAllow: /\n\n" + "".join(f"User-agent: {b}\nAllow: /\n\n" for b in bots)
    robots += f"Sitemap: {BASE}/sitemap.xml\n"
    write("robots.txt", robots)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{u}</loc><lastmod>{latest['tallyDate']}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    write("sitemap.xml", "\n".join(sm) + "\n")
    write(".nojekyll", "")
    print("built", len(reports), "weeks, latest", latest["tallyDate"])

def write(rel, content):
    p = os.path.join(ROOT, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)

if __name__ == "__main__":
    main()
