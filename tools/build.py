#!/usr/bin/env python3
"""
コメント: GitHub Discussionsへのリンク方式（アプリ不使用）。
週データに任意項目 reader_comments_summary（文字列、または {count, summary} / {count, items[]}）
がある週だけ「読者の声」欄を表示する。無い週は表示しない。
任意項目 x_trend（{source, source_url, period, total, singles, doubles, headline, items[], note}）
がある週だけ「Xの声」欄を表示する。出典・集計期間・件数を明記し、
シングルとダブルが混ざる数字は分けて書く。
data/report.json から静的サイト全体を再生成する。
使い方: python3 tools/build.py
週次更新: Spaceのgetreport結果を data/report.json の reports 先頭に追加/置換してから実行する。
reports の各要素は getreport の report と同じ形（tallyDate, season, sourceName,
entries[{rank,name,types,diff,moves,items,abilities,natures}], news[...]）を想定。
moves等の要素は {"name":..., "rate":..., "type":...} 形式。
"""
import json, html, os, shutil, csv, io, base64, struct, urllib.request, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_cfg_path = os.path.join(ROOT, "data/site-config.json")
CONFIG = json.load(open(_cfg_path, encoding="utf-8")) if os.path.exists(_cfg_path) else {}
BASE = CONFIG.get("base_url", "https://44d7b5zhc4-ship-it.github.io").rstrip("/")
DISCUSSIONS_URL = CONFIG.get("discussions_url") or "https://github.com/44d7b5zhc4-ship-it/44d7b5zhc4-ship-it.github.io/discussions"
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
.affiliate-top{border:1px solid #c9bfa8;background:#f7f3e8;padding:10px 14px;margin:0 0 22px;font-size:14px}
.affiliate-top .pr{font-size:11px;font-weight:bold;color:#7a5b12;border:1px solid #c9bfa8;padding:1px 6px;margin-right:10px;vertical-align:middle}
.affiliate-top a{display:inline-flex;align-items:center;gap:7px;font-weight:bold}
.affiliate-top svg{flex:0 0 auto}
.up{color:#a33}.down{color:#36c}
.poke{display:inline-flex;align-items:center;gap:8px}
.poke-icon{position:relative;display:inline-block;width:40px;height:40px;flex:0 0 40px;vertical-align:middle}
.poke-icon img{position:absolute;inset:0;width:40px;height:40px;object-fit:contain;image-rendering:pixelated}
.poke-fallback{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:#777;font-size:16px;border:1px dotted #bbb;border-radius:50%}
.poke-icon.big{width:64px;height:64px;flex-basis:64px}
.poke-icon.big img{width:64px;height:64px}
.top3{display:flex;flex-wrap:wrap;gap:18px;margin:8px 0}
.top3 .poke{flex-direction:column;gap:2px;text-align:center;font-size:13px}
.comments{border:1px solid #c9bfa8;background:#f7f3e8;padding:12px 16px;margin:30px 0 10px}
.comments h2{border-bottom:none;margin-top:0}
.comments .btn{display:inline-block;border:1px solid #14507a;color:#14507a;padding:4px 14px;margin:4px 10px 4px 0;text-decoration:none;font-weight:bold;background:#fff}
.comments .btn:hover{text-decoration:underline}
@media(max-width:640px){table{font-size:13px}th,td{padding:4px 5px}header.site .title{font-size:21px}}
"""

def esc(x): return html.escape(str(x), quote=True)

def reader_comments_html(r):
    """任意項目 reader_comments_summary がある週だけ「読者の声」を出す。"""
    v = r.get("reader_comments_summary")
    if not v:
        return ""
    if isinstance(v, str):
        body = f"<p>{esc(v)}</p>"
    elif isinstance(v, dict):
        parts = []
        if v.get("count") is not None:
            parts.append(f'<p class="small">前回レポートへのコメント {esc(v["count"])}件のまとめ。</p>')
        if v.get("summary"):
            parts.append(f'<p>{esc(v["summary"])}</p>')
        if v.get("items"):
            parts.append("<ul>" + "".join(f"<li>{esc(x)}</li>" for x in v["items"]) + "</ul>")
        body = "".join(parts)
        if not body:
            return ""
    else:
        return ""
    return f'<h2 id="reader-comments">読者の声</h2>\n{body}\n'

def x_trend_html(r):
    """任意項目 x_trend がある週だけ「Xの声」を出す。"""
    v = r.get("x_trend")
    if not v or not isinstance(v, dict):
        return ""
    parts = []
    meta = []
    if v.get("period"): meta.append(f'集計期間 {esc(v["period"])}')
    if v.get("total") is not None:
        t = f'構築{esc(v["total"])}件'
        if v.get("singles") is not None or v.get("doubles") is not None:
            t += f'（シングル{esc(v.get("singles","－"))}件・ダブル{esc(v.get("doubles","－"))}件）'
        meta.append(t)
    if v.get("source"):
        src = esc(v["source"])
        if v.get("source_url"):
            src = f'<a href="{esc(v["source_url"])}">{src}</a>'
        meta.append(f'出典: {src}')
    if meta:
        parts.append(f'<p class="small">{"／".join(meta)}</p>')
    if v.get("headline"):
        parts.append(f'<p>{esc(v["headline"])}</p>')
    if v.get("items"):
        parts.append("<ul>" + "".join(f"<li>{esc(x)}</li>" for x in v["items"]) + "</ul>")
    if v.get("note"):
        parts.append(f'<p class="small">{esc(v["note"])}</p>')
    if not parts:
        return ""
    return '<h2 id="x-trend">Xの声</h2>\n' + "\n".join(parts) + "\n"


def comments_html():
    return f"""<section class="comments">
<h2 id="comments">コメント</h2>
<p>感想や、数字の間違いの指摘などあればこちらへ。いただいたコメントは、次回のレポートで「読者の声」としてまとめることがあります。</p>
<p><a class="btn" href="{DISCUSSIONS_URL}" target="_blank" rel="noopener">コメントを書く</a><a class="btn" href="{DISCUSSIONS_URL}" target="_blank" rel="noopener">コメントを見る</a></p>
<p class="small">コメントの投稿にはGitHubアカウントが必要です（無料）。</p>
</section>
"""


# ドット絵スプライト（Pokémon Showdown gen5）。slugが無い/数字形式のentry用に名前→slug対応を持つ。
# 週次更新で新しいポケモンが入ったら、ここに1行足す（無ければ頭文字表示にフォールバック）。
NAME_SLUG = {
    "アシレーヌ": "primarina", "ガブリアス": "garchomp", "グソクムシャ": "golisopod",
    "ボーマンダ": "salamence", "ヒードラン": "heatran", "ブリジュラス": "archaludon",
    "マスカーニャ": "meowscarada", "カイリュー": "dragonite", "カバルドン": "hippowdon",
    "ラティオス": "latios", "ミミッキュ": "mimikyu", "アーマーガア": "corviknight",
    "ルカリオ": "lucario", "ゴリランダー": "rillaboom",
    "イダイトウ(オス)": "basculegion", "イダイトウ（オス）": "basculegion",
    "イダイトウ(メス)": "basculegion-f", "イダイトウ（メス）": "basculegion-f",
    "リザードン": "charizard", "ゲンガー": "gengar", "ラティアス": "latias",
    "メタグロス": "metagross", "サーフゴー": "gholdengo", "ギャラドス": "gyarados",
    "グライオン": "gliscor", "レジエレキ": "regieleki",
    "ゲッコウガ(きずな)": "greninja-ash", "ゲッコウガ（きずな）": "greninja-ash",
    "エースバーン": "cinderace", "セグレイブ": "baxcalibur", "ヘイラッシャ": "dondozo",
    "ギルガルド": "aegislash", "ウォッシュロトム": "rotom-wash", "ヒートロトム": "rotom-heat",
    "カットロトム": "rotom-mow", "フロストロトム": "rotom-frost", "スピンロトム": "rotom-fan",
    "イエッサン♂": "indeedee", "イエッサン♀": "indeedee-f",
    "パフュートン♂": "oinkologne", "パフュートン♀": "oinkologne-f",
}
SPRITE_BASE = "https://play.pokemonshowdown.com/sprites/gen5"
ICON_DIR = os.path.join(ROOT, "assets", "icons")
_icon_ok = {}

def sprite_slug(entry):
    slug = (entry.get("slug") or "").strip().lower()
    if slug and all(c.isalpha() or c == "-" for c in slug):
        return slug
    return NAME_SLUG.get(entry.get("name", ""))

def ensure_icon(slug):
    """アイコンを assets/icons/<slug>.svg として同梱する。
    GitHubへのpushがUTF-8テキストのみ対応のため、PNGをbase64で埋め込んだSVGにする。
    無ければビルド時に取得を試み、失敗したらFalse（頭文字フォールバック）。"""
    if slug in _icon_ok:
        return _icon_ok[slug]
    path = os.path.join(ICON_DIR, slug + ".svg")
    ok = os.path.exists(path)
    if not ok:
        try:
            req = urllib.request.Request(f"{SPRITE_BASE}/{slug}.png",
                                         headers={"User-Agent": "pokemon-report-site build"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                png = resp.read()
            if png[:8] != b"\x89PNG\r\n\x1a\n":
                raise ValueError("not png")
            w, h = struct.unpack(">II", png[16:24])
            b64 = base64.b64encode(png).decode()
            svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
                   f'viewBox="0 0 {w} {h}"><image width="{w}" height="{h}" '
                   f'href="data:image/png;base64,{b64}"/></svg>\n')
            os.makedirs(ICON_DIR, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
            ok = True
        except Exception as ex:
            print(f"icon fetch failed: {slug}: {ex}")
            ok = False
    _icon_ok[slug] = ok
    return ok

def icon(entry, big=False, prefix=""):
    name = entry.get("name", "")
    slug = sprite_slug(entry)
    cls = "poke-icon big" if big else "poke-icon"
    fallback = f'<span class="poke-fallback" aria-hidden="true">{esc(name[:1])}</span>'
    if not slug or not ensure_icon(slug):
        return f'<span class="{cls}">{fallback}</span>'
    return (f'<span class="{cls}">{fallback}'
            f'<img src="{prefix}assets/icons/{esc(slug)}.svg" alt="{esc(name)}" '
            f'onerror="this.remove()"></span>')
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

from collections import Counter

def prev_report(r, reports):
    older = [w for w in reports if w["tallyDate"] < r["tallyDate"]]
    return older[0] if older else None

def aggregates(r):
    types, items, moves = Counter(), Counter(), Counter()
    for x in r["entries"]:
        for t in x.get("types") or []: types[t] += 1
        for it in x.get("items") or []: items[it["name"]] += 1
        for mv in x.get("moves") or []: moves[mv["name"]] += 1
    return types, items, moves

def faq_items(r, reports):
    e = r["entries"]
    risers = sorted([x for x in e if (x.get("diff") or 0) > 0], key=lambda x: -x["diff"])
    fallers = sorted([x for x in e if (x.get("diff") or 0) < 0], key=lambda x: x["diff"])
    prev = prev_report(r, reports)
    if prev:
        prev_names = {x["name"] for x in prev["entries"]}
        new = [x for x in e if x["name"] not in prev_names]
        new_a = ("、".join(f'{x["name"]}（{x["rank"]}位）' for x in new)
                 if new else f'前回（{prev["tallyDate"]}集計）と比べて、TOP30の顔ぶれに新規入りはありません。')
    else:
        new_a = "前回集計がないため、新規入りは判定できません。"
    types, items, moves = aggregates(r)
    top_type = types.most_common(1)[0] if types else ("－", 0)
    top_item = items.most_common(1)[0] if items else ("－", 0)
    return [
        ("ポケモンチャンピオンズのシングルで今一番使われているポケモンは？",
         f'{r["tallyDate"]}集計（シーズン{r["season"]}、出典: {r["sourceName"]}）では1位は{e[0]["name"]}です。2位{e[1]["name"]}、3位{e[2]["name"]}と続きます。'),
        ("急上昇したポケモンは？",
         ("、".join(f'{x["name"]}（{x["rank"]}位、↑{x["diff"]}）' for x in risers[:3]) + f'です。順位変動は{r.get("compareNote","前回")}の比較です。')
         if risers else "順位を上げたポケモンはいません。"),
        ("順位を下げたポケモンは？",
         ("、".join(f'{x["name"]}（{x["rank"]}位、↓{abs(x["diff"])}）' for x in fallers[:3]) + "です。")
         if fallers else "順位を下げたポケモンはいません。"),
        ("TOP30への新規入りは？", new_a),
        ("TOP30で一番多いタイプは？",
         f'{top_type[0]}タイプで、TOP30中{top_type[1]}匹が該当します（複合タイプは両方に数えています）。'),
        ("よく採用されている持ち物は？",
         f'採用率上位に名前が挙がる回数が一番多いのは{top_item[0]}で、TOP30中{top_item[1]}匹の持ち物候補に入っています。'),
        ("このデータの出典と集計日は？",
         f'出典は{r["sourceName"]}（{r["sourceUrl"]}）、順位の集計日は{r["tallyDate"]}、採用率の集計日は{r.get("detailDate","")}です。シングル対戦のみのデータです。'),
    ]

def insight_lines(r, reports):
    """現在の集計データだけから読み取れる範囲の見立て。過去世代比較はしない。"""
    e = r["entries"]
    lines = []
    top = e[:3]
    if all((x.get("diff") or 0) == 0 for x in top):
        lines.append(f'上位3匹（{"、".join(x["name"] for x in top)}）は順位が動いておらず、'
                     '上位の顔ぶれは固まってきていると見られます。')
    else:
        lines.append(f'1位は{e[0]["name"]}。上位の順位にも動きがあり、環境はまだ固まりきっていないと見られます。')
    risers = sorted([x for x in e if (x.get("diff") or 0) >= 2], key=lambda x: -x["diff"])
    if risers:
        lines.append("2つ以上順位を上げたのは" +
                     "、".join(f'{x["name"]}（{x["rank"]}位）' for x in risers[:4]) +
                     "で、このあたりへの対策を意識する場面が増えていそうです。")
    types, items, moves = aggregates(r)
    if types:
        t, c = types.most_common(1)[0]
        lines.append(f'TOP30では{t}タイプが{c}匹と一番多く、{t}への打点や受けの用意が'
                     '構築の前提になりやすい環境と見られます。')
    mega = [x for x in e if x.get("items") and "ナイト" in x["items"][0]["name"]]
    if mega:
        lines.append(f'最多持ち物がメガストーン系なのはTOP30中{len(mega)}匹で、'
                     'メガシンカ枠の取り合いが構築の軸になっていると見られます。')
    if moves:
        m, c = moves.most_common(1)[0]
        lines.append(f'採用率上位に一番よく名前が挙がる技は{m}（{c}匹）で、'
                     f'{m}を受けられるかどうかが選出に影響しそうです。')
    return lines

TYPE_EN = {"ノーマル":"Normal","ほのお":"Fire","みず":"Water","でんき":"Electric","くさ":"Grass",
           "こおり":"Ice","かくとう":"Fighting","どく":"Poison","じめん":"Ground","ひこう":"Flying",
           "エスパー":"Psychic","むし":"Bug","いわ":"Rock","ゴースト":"Ghost","ドラゴン":"Dragon",
           "あく":"Dark","はがね":"Steel","フェアリー":"Fairy"}
NAME_EN = {"greninja-ash": "Greninja (Ash)", "basculegion": "Basculegion (Male)",
           "basculegion-f": "Basculegion (Female)", "rotom-wash": "Rotom-Wash",
           "rotom-heat": "Rotom-Heat", "rotom-mow": "Rotom-Mow", "rotom-frost": "Rotom-Frost",
           "rotom-fan": "Rotom-Fan", "indeedee": "Indeedee (Male)", "indeedee-f": "Indeedee (Female)"}
def name_en(entry):
    slug = sprite_slug(entry)
    if not slug: return entry.get("name", "")
    return NAME_EN.get(slug, "-".join(w.capitalize() for w in slug.split("-")))

def jsonld(report, url, reports=None):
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
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q,
                         "acceptedAnswer": {"@type": "Answer", "text": a}}
                        for q, a in faq_items(report, reports or [report])]},
    ]
    return "\n".join(
        '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + "</script>"
        for d in data)


def a8_pixel(url, pixel_url=None):
    """A8の1x1計測ピクセル（インプレッション計測）を作る。
    pixel_url が指定されていればそれを正確に使い、無ければa8matからwww16で生成する。"""
    if pixel_url:
        return (f'<img border="0" width="1" height="1" '
                f'src="{esc(pixel_url)}" alt="">')
    m = re.search(r"[?&]a8mat=([^&]+)", url or "")
    if not m:
        return ""
    return (f'<img border="0" width="1" height="1" '
            f'src="https://www16.a8.net/0.gif?a8mat={esc(m.group(1))}" alt="">')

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
        if item.get("placement") == "top":
            continue
        label = item.get("label", "")
        if item.get("asin") and tag:
            url = f'https://www.amazon.co.jp/dp/{item["asin"]}?tag={tag}'
        elif item.get("url"):
            url = item["url"]
        else:
            continue
        if label:
            links.append(f'<li><a href="{esc(url)}" rel="nofollow sponsored noopener" target="_blank">{esc(label)}</a>{a8_pixel(url, item.get("pixel_url"))}</li>')
    if links:
        parts.append('<div class="affiliate"><p class="small">PR（アフィリエイトリンクを含みます）</p><ul>'
                     + "".join(links) + "</ul></div>")
    return "\n".join(parts)

CART_SVG = ('<svg width="20" height="20" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true">'
            '<circle cx="9" cy="20" r="1.6"/><circle cx="17" cy="20" r="1.6"/>'
            '<path d="M2 3h3l2.6 12.4a1 1 0 0 0 1 .6h8.9a1 1 0 0 0 1-.8L20.5 7H6"/></svg>')

def affiliate_top_html():
    """placement=top のアフィリエイトリンクを、広告と分かるPR枠で上部に出す。"""
    items = []
    for item in CONFIG.get("affiliate_links") or []:
        if item.get("placement") != "top" or not item.get("url") or not item.get("label"):
            continue
        icon = CART_SVG if item.get("icon") == "cart" else ""
        items.append(f'<a href="{esc(item["url"])}" rel="nofollow sponsored noopener" '
                     f'target="_blank">{icon}{esc(item["label"])}</a>{a8_pixel(item["url"], item.get("pixel_url"))}')
    if not items:
        return ""
    return ('<div class="affiliate-top"><span class="pr">PR</span>'
            + "　".join(items) + "</div>")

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

def page(title, desc, url, body, report=None, reports=None, lang="ja", alternates=False):
    ld = jsonld(report, url, reports) if report else ""
    alt = ""
    if alternates:
        alt = (f'<link rel="alternate" hreflang="ja" href="{BASE}/">\n'
               f'<link rel="alternate" hreflang="en" href="{BASE}/en/">\n'
               f'<link rel="alternate" hreflang="x-default" href="{BASE}/">')
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
{alt}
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
{affiliate_top_html()}
{body}
{monetization_html()}
<footer>
<p>書いてる人: {AUTHOR}。第3世代からポケモン対戦をしている。チャンピオンズのシングル環境を毎週まとめている。</p>
<p class="small">非公式の個人サイト。ポケモンの名称等は各権利者に帰属する。数字の出典は各週ページに明記。ドット絵はPokémon Showdownのスプライトを利用。</p>
<p class="small"><a href="/privacy/">プライバシーポリシー</a>／<a href="/summary.txt">テキスト版サマリー</a>／<a href="/data/report.json">データ（JSON）</a>／<a href="/llms.txt">llms.txt</a></p>
</footer>
</main>
</body>
</html>
"""

def report_body(r, reports, is_top=False):
    prefix = "" if is_top else "../../"
    e = r["entries"]
    top3 = "、".join(f'{x["rank"]}位 {x["name"]}' for x in e[:3])
    risers = sorted([x for x in e if (x.get("diff") or 0) > 0], key=lambda x: -x["diff"])[:3]
    fallers = sorted([x for x in e if (x.get("diff") or 0) < 0], key=lambda x: x["diff"])[:3]
    rise = "、".join(f'{x["name"]}（{x["rank"]}位、↑{x["diff"]}）' for x in risers) or "なし"
    fall = "、".join(f'{x["name"]}（{x["rank"]}位、↓{abs(x["diff"])}）' for x in fallers) or "なし"
    rows = "\n".join(
        f'<tr><td class="num">{x["rank"]}</td><td><span class="poke">{icon(x, prefix=prefix)}{esc(x["name"])}</span></td>'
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
            details.append(f'<h3><span class="poke">{icon(x, prefix=prefix)}{x["rank"]}位 {esc(x["name"])}</span></h3><p class="small">出典側に個別ページがないため、採用率の内訳は出せていない。</p>')
            continue
        details.append(f"""<h3><span class="poke">{icon(x, prefix=prefix)}{x["rank"]}位 {esc(x["name"])}（{esc("・".join(x.get("types") or []))}）</span></h3>
<table>
<tr><th>技（採用率）</th><td>{rates(x["moves"], True)}</td></tr>
<tr><th>持ち物</th><td>{rates(x["items"])}</td></tr>
<tr><th>特性</th><td>{rates(x["abilities"])}</td></tr>
<tr><th>性格</th><td>{rates(x["natures"])}</td></tr>
</table>""")
    weeks = "\n".join(
        f'<li><a href="/weeks/{w["tallyDate"]}/">{w["tallyDate"]}集計（シーズン{w["season"]}）</a>'
        + ("（最新）" if w is reports[0] else "") + "</li>" for w in reports)
    news = '<p class="small"><a href="/news/">その他ポケモン関連ニュース →</a></p>' 
    types_c, items_c, moves_c = aggregates(r)
    def agg_table(title, counter, unit):
        rows_ = "".join(f'<tr><td>{esc(k)}</td><td class="num">{v}{unit}</td></tr>'
                        for k, v in counter.most_common(10))
        return f'<h3>{title}</h3><table>{rows_}</table>'
    agg_html = (agg_table("タイプ別（TOP30内の出現数）", types_c, "匹")
                + agg_table("持ち物別（採用率上位に挙がったポケモン数）", items_c, "匹")
                + agg_table("技別（採用率上位に挙がったポケモン数）", moves_c, "匹"))
    faq_html = "\n".join(f'<h3>Q. {esc(q)}</h3><p>{esc(a)}</p>' for q, a in faq_items(r, reports))
    insight_html = "\n".join(f'<p>{esc(s)}</p>' for s in insight_lines(r, reports))
    x_trend_link = '<a href="#x-trend">Xの声</a>' if r.get("x_trend") else '' 
    return f"""<h1>シングル環境レポート {r["tallyDate"]}集計</h1>
<p class="meta">シーズン{r["season"]}（{esc(r.get("seasonSpan",""))}）／シングル対戦のみ／集計日 {r["tallyDate"]}／採用率の集計日 {esc(r.get("detailDate",""))}／出典: <a href="{esc(r["sourceUrl"])}">{esc(r["sourceName"])}</a>／順位変動は{esc(r.get("compareNote","前回"))}の比較</p>
<h2 id="summary">今週のまとめ</h2>
<div class="top3">{''.join(f'<span class="poke">{icon(x, big=True, prefix=prefix)}<span>{x["rank"]}位 {esc(x["name"])}</span></span>' for x in e[:3])}</div>
<p>上位3匹は{top3}。上がったのは{rise}。下がったのは{fall}。30位は{e[-1]["name"]}。</p>
<h2 id="insight">今週の見立て</h2>
{insight_html}
<nav class="toc">目次: <a href="#summary">今週のまとめ</a><a href="#insight">今週の見立て</a><a href="#top30">TOP30</a><a href="#detail">各ポケモンの採用率</a><a href="#agg">集計の切り口</a>{x_trend_link}<a href="#faq">よくある質問</a><a href="#data">データ</a><a href="#weeks">過去の週</a><a href="#comments">コメント</a><a href="/news/">その他ニュース</a></nav>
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
<h2 id="agg">集計の切り口</h2>
<p class="small">TOP30のデータから数えたもの。タイプは複合タイプを両方に数える。持ち物・技は各ポケモンの採用率上位に名前が挙がった回数。</p>
{agg_html}
{x_trend_html(r)}<h2 id="faq">よくある質問</h2>
{faq_html}
<h2 id="data">データ</h2>
<ul>
<li><a href="/data/latest.csv">最新週TOP30（CSV）</a></li>
<li><a href="/data/{r["tallyDate"]}.csv">{r["tallyDate"]}集計TOP30（CSV）</a></li>
<li><a href="/data/{r["tallyDate"]}.json">{r["tallyDate"]}集計（JSON）</a></li>
<li><a href="/data/report.json">全週データ（JSON）</a></li>
<li><a href="/summary.txt">テキスト版サマリー</a></li>
<li><a href="/llms.txt">llms.txt</a></li>
<li><a href="/en/">English summary</a></li>
</ul>
<h2 id="weeks">過去の週</h2>
<ul>
{weeks}
</ul>
{news}
{reader_comments_html(r)}
{comments_html()}
"""

def csv_text(r):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["tally_date", "season", "rank", "name_ja", "name_en", "types", "diff",
                "top_move", "top_move_rate", "top_item", "top_item_rate",
                "top_ability", "top_ability_rate", "top_nature", "top_nature_rate", "source"])
    for x in r["entries"]:
        def top(key):
            v = x.get(key) or []
            return (v[0]["name"], v[0]["rate"]) if v else ("", "")
        mv, it, ab, na = top("moves"), top("items"), top("abilities"), top("natures")
        w.writerow([r["tallyDate"], r["season"], x["rank"], x["name"], name_en(x),
                    "/".join(x.get("types") or []), x.get("diff"),
                    mv[0], mv[1], it[0], it[1], ab[0], ab[1], na[0], na[1], r["sourceName"]])
    return buf.getvalue()


def news_body(reports):
    seen, items = set(), []
    for r in reports:  # 新しい週から
        for n in r.get("news") or []:
            key = n.get("url") or n.get("title")
            if key in seen:
                continue
            seen.add(key)
            items.append((n, r.get("newsSourceName", "公式サイト")))
    items.sort(key=lambda t: t[0].get("date", ""), reverse=True)
    lis = "\n".join(
        f'<li>{esc(n["date"])}［{esc(n["category"])}］<a href="{esc(n["url"])}">{esc(n["title"])}</a>'
        f' <span class="small">（出典: {esc(src)}）</span></li>'
        for n, src in items)
    return f"""<h1>その他ポケモン関連ニュース</h1>
<p class="meta">チャンピオンズ以外のポケモン公式ニュースをまとめている。メインの<a href="/">シングル環境レポート</a>とは別ページ。</p>
<ul class="news">
{lis}
</ul>
<p class="small"><a href="/">← シングル環境レポートへ戻る</a></p>
"""

def en_body(r, reports):
    e = r["entries"]
    rows = "\n".join(
        f'<tr><td class="num">{x["rank"]}</td><td><span class="poke">{icon(x, prefix="../")}{esc(name_en(x))}</span></td>'
        f'<td>{esc(" / ".join(TYPE_EN.get(t, t) for t in x.get("types") or [])) or "-"}</td>'
        f'<td class="num">{diff_str(x.get("diff"))}</td></tr>' for x in e[:10])
    risers = sorted([x for x in e if (x.get("diff") or 0) > 0], key=lambda x: -x["diff"])[:3]
    rise = ", ".join(f'{name_en(x)} (#{x["rank"]}, up {x["diff"]})' for x in risers) or "none"
    return f"""<h1>Pokémon Champions Singles Meta Report — {r["tallyDate"]}</h1>
<p class="meta">Season {r["season"]} / Singles only / Tallied {r["tallyDate"]} / Adoption rates tallied {esc(r.get("detailDate",""))} / Source: <a href="{esc(r["sourceUrl"])}">{esc(r["sourceName"])}</a> / Rank changes: {esc(r.get("compareNote",""))}</p>
<h2>Summary</h2>
<div class="top3">{''.join(f'<span class="poke">{icon(x, big=True, prefix="../")}<span>#{x["rank"]} {esc(name_en(x))}</span></span>' for x in e[:3])}</div>
<p>The most used Pokémon in Singles is {esc(name_en(e[0]))}, followed by {esc(name_en(e[1]))} and {esc(name_en(e[2]))} ({r["tallyDate"]}, Season {r["season"]}). Biggest risers: {esc(rise)}. Rank #30 is {esc(name_en(e[-1]))}.</p>
<h2>Top 10</h2>
<table>
<thead><tr><th class="num">Rank</th><th>Pokémon</th><th>Types</th><th class="num">Change</th></tr></thead>
<tbody>
{rows}
</tbody>
</table>
<h2>Data</h2>
<ul>
<li><a href="/data/latest.csv">Latest Top 30 (CSV)</a></li>
<li><a href="/data/report.json">All weeks (JSON)</a></li>
<li><a href="/">Japanese report (full Top 30 with adoption rates)</a></li>
</ul>
<p class="small">Unofficial personal site by {AUTHOR}. Weekly archive pages keep each week's tally at a stable URL.</p>
"""

def main():
    data = json.load(open(os.path.join(ROOT, "data/report.json"), encoding="utf-8"))
    reports = sorted(data["reports"], key=lambda r: r["tallyDate"], reverse=True)
    latest = reports[0]
    urls = [BASE + "/"]
    # トップ = 最新週
    desc = (f'ポケモンチャンピオンズ シングル環境レポート。{latest["tallyDate"]}集計、'
            f'1位{latest["entries"][0]["name"]}。TOP30と採用率、出典{latest["sourceName"]}。')
    write("index.html", page(f'ポケモンチャンピオンズ シングル使用率TOP30・環境レポート {latest["tallyDate"]}集計', desc,
                             BASE + "/", report_body(latest, reports, True), latest, reports,
                             alternates=True))
    for r in reports:
        url = f'{BASE}/weeks/{r["tallyDate"]}/'
        urls.append(url)
        d = (f'ポケモンチャンピオンズ シングル環境レポート {r["tallyDate"]}集計。'
             f'1位{r["entries"][0]["name"]}、30位{r["entries"][-1]["name"]}。出典{r["sourceName"]}。')
        write(f'weeks/{r["tallyDate"]}/index.html',
              page(f'ポケモンチャンピオンズ シングル使用率TOP30・環境レポート {r["tallyDate"]}集計', d, url, report_body(r, reports), r, reports))
        write(f'data/{r["tallyDate"]}.csv', csv_text(r))
        write(f'data/{r["tallyDate"]}.json', json.dumps(r, ensure_ascii=False, indent=2) + "\n")
    write("data/latest.csv", csv_text(latest))
    en_desc = (f'Pokémon Champions Singles meta report, tallied {latest["tallyDate"]} '
               f'(Season {latest["season"]}). #1 {name_en(latest["entries"][0])}. '
               f'Top 10, rank changes and data downloads. Source: {latest["sourceName"]}.')
    write("en/index.html", page(f'Pokémon Champions Singles Meta Report {latest["tallyDate"]}',
                                en_desc, BASE + "/en/", en_body(latest, reports),
                                lang="en", alternates=True))
    urls.append(BASE + "/en/")
    write("news/index.html", page("その他ポケモン関連ニュース",
                                  "チャンピオンズ以外のポケモン公式ニュース一覧。日付・カテゴリ・出典リンク付き。",
                                  BASE + "/news/", news_body(reports)))
    urls.append(BASE + "/news/")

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
    xt = latest.get("x_trend")
    if xt:
        lines += ["", f'Xの声（集計期間 {xt.get("period","")}、構築{xt.get("total","")}件、出典: {xt.get("source","")} {xt.get("source_url","")}）']
        if xt.get("headline"): lines.append(xt["headline"])
        lines += [f'- {x}' for x in xt.get("items") or []]
        if xt.get("note"): lines.append(xt["note"])
    if latest.get("news"):
        lines += ["", "その他（公式ニュース）:"]
        lines += [f'- {n["date"]} [{n["category"]}] {n["title"]} {n["url"]}' for n in latest["news"]]
    lines += ["", f'週ページ: {BASE}/weeks/{latest["tallyDate"]}/', f'データ: {BASE}/data/report.json']
    write("summary.txt", "\n".join(lines) + "\n")
    write("llms.txt", f"""# ポケモンチャンピオンズ シングル環境レポート

> ポケモンチャンピオンズのシングル対戦環境を毎週まとめる個人サイト。著者は{AUTHOR}（第3世代から対戦）。最新は{latest["tallyDate"]}集計（シーズン{latest["season"]}、出典: {latest["sourceName"]}）、1位は{latest["entries"][0]["name"]}。

## ページ
- [最新レポート]({BASE}/): TOP30、採用率、今週のまとめ、今週の見立て、集計の切り口、よくある質問（FAQ）
- [English summary]({BASE}/en/): English summary with Top 10
- [その他ポケモン関連ニュース]({BASE}/news/): チャンピオンズ以外の公式ニュース一覧
- [テキスト版サマリー]({BASE}/summary.txt): 機械可読な要約
- [データJSON]({BASE}/data/report.json): 全週の生データ
- [最新週CSV]({BASE}/data/latest.csv): 最新週TOP30のCSV
""" + "".join(f'- [{r["tallyDate"]}集計]({BASE}/weeks/{r["tallyDate"]}/)\n' for r in reports))
    bots = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-Web", "anthropic-ai",
            "PerplexityBot", "Perplexity-User", "Google-Extended", "CCBot", "Applebot-Extended",
            "Meta-ExternalAgent", "Bytespider", "cohere-ai"]
    robots = "User-agent: *\nAllow: /\n\n" + "".join(f"User-agent: {b}\nAllow: /\n\n" for b in bots)
    robots += f"Sitemap: {BASE}/sitemap.xml\n"
    # Subpath robots.txt files are ignored by crawlers; list sibling sites here (root).
    robots += f"Sitemap: {BASE}/shadowverse-report/sitemap.xml\n"
    robots += f"Sitemap: {BASE}/pokepoke-report/sitemap.xml\n"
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
