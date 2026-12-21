#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""유진바이오텍스 홈페이지 「소식·이야기」 발행기.

content/news/{slug}.json  (머리말 정보)  +  content/news/{slug}.html (본문 조각)
        ↓  python3 tools/publish_news.py
news/{slug}.html · news.html(목록 1쪽) · news/page-N.html · sitemap.xml · robots.txt
data/news.json (발행 대장) · index.html 의 '최신 소식 3편' 자리

원칙 (형제님 지시 2026-12-13·12-14):
- 확인되지 않은 사실은 쓰지 않는다. sources 가 비어 있으면 발행하지 않는다.
- 본문 1,200자 미만이면 발행하지 않는다(얇은 페이지 금지).
- 같은 slug·같은 제목은 두 번 발행하지 않는다. 같은 날 같은 축은 한 편만.

쓰는 법
  python3 tools/publish_news.py --check     # 발행 없이 검사만
  python3 tools/publish_news.py             # 새 글 발행 + 목록·첫화면·사이트맵 갱신
  python3 tools/publish_news.py --sync      # 목록·첫화면·사이트맵만 다시 맞춤
"""
import datetime
import hashlib
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(ROOT, "content", "news")
OUTDIR = os.path.join(ROOT, "news")
DATA = os.path.join(ROOT, "data")
LEDGER = os.path.join(DATA, "news.json")
CALENDAR = os.path.join(DATA, "news-calendar.json")
SITE = "https://jinhwoikoo24-netizen.github.io/yujinbiotex/"
MIN_CHARS = 1200
PER_PAGE = 20
MARK_START = "<!-- LATEST_NEWS:START -->"
MARK_END = "<!-- LATEST_NEWS:END -->"

AXES = {
    "A": "기능성 원단·가공 기술",
    "B": "제품·착용 상식",
    "C": "섬유·패션 업계 동향",
    "D": "회사·창업 기록",
    "E": "용어·기초 지식",
}

NAV = [
    ("index.html#about", "회사소개", "about"),
    ("index.html#business", "사업분야", "business"),
    ("index.html#tech", "기술", "tech"),
    ("patent.html", "특허", "patent"),
    ("news.html", "소식", "news"),
    ("videos.html", "영상", "videos"),
    ("index.html#history", "연혁", "history"),
    ("index.html#contact", "오시는 길", "contact"),
]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def text_len(fragment):
    t = re.sub(r"<[^>]+>", " ", fragment)
    t = html.unescape(t)
    return len(re.sub(r"\s+", "", t))


def load_ledger():
    if os.path.exists(LEDGER):
        return json.loads(read(LEDGER))
    return []


# ---------------------------------------------------------------- 여백 장식
# 형제님 지시(2026-12-15): "유진 텍스타일 그 홈페이지에도 그거 다 작성해서 다 넣어 줘.
# 여백 없이." 이어 "누르고 들어간 화면 안에도 그 여백들도 채워 줘야지" → 소식 목록과
# 글 화면에도 같은 그림을 넣는다. 발행기는 이 화면들을 통째로 다시 만들므로, 장식은
# 반드시 여기 템플릿에 있어야 다음 발행에도 남는다. 그림은 assets/deco/*.svg(직접 그린 것).
# 순수 장식 — aria-hidden, pointer-events:none, alt="", 인쇄에서 빠진다.
DECO_VER = "20261215d"

# (그림 이름, 좌/우, 위쪽 %, 너비 px, 동물이면 True)
DECO_LIST_HEAD = [("신문", "l", 24, 145), ("카메라", "r", 22, 150)]
DECO_LIST_BODY = [("겨울-가지", "l", 5, 150), ("참새", "r", 20, 118, True),
                  ("카메라", "r", 45, 140), ("여름-해바라기", "l", 59, 140),
                  ("겨울-눈송이2", "l", 81, 115), ("커피잔", "r", 90, 118)]
DECO_LIST_GAP = ["신문", "카메라"]
# 첫 화면 「최신 소식」 자리 — 발행기가 이 블록을 통째로 다시 만들므로 여기에 둔다
DECO_HOME_NEWS = [("신문", "l", 11, 150), ("카메라", "r", 36, 145), ("참새", "l", 65, 110, True),
                  ("겨울-가지", "r", 72, 112)]

# 글 화면은 슬러그로 골라 글마다 조금씩 다르게 (같은 글은 늘 같은 그림)
ARTICLE_HEAD_POOL = [
    [("신문", "l", 22, 145), ("카메라", "r", 18, 150)],
    [("바늘실", "l", 20, 145), ("콤파스", "r", 24, 150)],
    [("말풍선", "l", 22, 140), ("휴대폰", "r", 18, 145)],
    [("커피잔", "l", 20, 140), ("쇼핑백", "r", 22, 145)],
    [("계단", "l", 22, 145), ("가을-단풍가지", "r", 20, 150)],
    [("참새", "l", 20, 120, True), ("봄-개나리", "r", 18, 140)],
]
ARTICLE_BODY_POOL = [
    [("여름-해바라기", "l", 10, 140), ("겨울-눈송이2", "r", 32, 118), ("봄-새싹", "l", 68, 125)],
    [("겨울-가지", "l", 12, 145), ("나비", "r", 36, 110), ("커피잔", "l", 72, 130)],
    [("가을-낙엽", "l", 9, 135), ("고양이", "r", 28, 135, True), ("여름-꽃", "l", 66, 120)],
    [("우산", "l", 11, 140), ("참새", "r", 34, 115, True), ("겨울-가지", "l", 70, 125)],
    [("쇼핑백", "l", 10, 130), ("바늘실", "r", 30, 140), ("봄-개나리", "l", 68, 120)],
    [("계단", "l", 12, 140), ("말풍선", "r", 32, 130), ("여름-나뭇잎", "l", 72, 120)],
]


def deco(prefix, items, note):
    """섹션 여는 태그 바로 뒤에 들어갈 장식 묶음 — 본문 980px 바깥 여백에만 놓는다."""
    rows = "".join(
        '      <img class="sdeco__i sdeco__i--%s" src="%sassets/deco/%s.svg" alt="" '
        'width="200" height="200" loading="lazy" decoding="async"%s style="top:%d%%;--w:%dpx">\n'
        % (side, prefix, name, ' data-warm="1"' if warm else "", top, width)
        for (name, side, top, width, warm) in [(i + (False,))[:5] if len(i) == 4 else i for i in items]
    )
    return ('  <!-- %s -->\n  <div class="sdeco" aria-hidden="true">\n%s  </div>\n' % (note, rows))


def gapse(prefix, names):
    imgs = "".join('<img src="%sassets/deco/%s.svg" alt="" width="44" height="44" '
                   'loading="lazy" decoding="async">' % (prefix, n) for n in names)
    return '  <div class="gapse" aria-hidden="true">%s</div>\n' % imgs


def head(title, desc, url, prefix, jsonld=None, extra_css="", og_type="website"):
    nav = "".join(
        '<a href="%s%s"%s>%s</a>' % (prefix, href, ' aria-current="page"' if key == "news" else "", label)
        for href, label, key in NAV
    )
    ld = ""
    if jsonld:
        ld = '\n<script type="application/ld+json">%s</script>' % json.dumps(jsonld, ensure_ascii=False)
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc, quote=True)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="{og_type}">
<meta property="og:site_name" content="유진바이오텍스">
<meta property="og:title" content="{html.escape(title, quote=True)}">
<meta property="og:description" content="{html.escape(desc, quote=True)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}img/yujinbiotex-hero.jpg">
<meta property="og:locale" content="ko_KR">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(title, quote=True)}">
<meta name="twitter:description" content="{html.escape(desc, quote=True)}">
<meta name="theme-color" content="#faf7f2">
<link rel="stylesheet" href="{prefix}assets/news.css?v={DECO_VER}">{extra_css}{ld}
</head>
<body>
<header>
  <div class="wrap">
    <a class="brand" href="{prefix}index.html">유진바이오텍스<small>YUJIN BIOTEX</small></a>
    <nav class="mainnav" aria-label="주요 메뉴">{nav}</nav>
  </div>
</header>
"""


FOOTER = f"""
<footer>
  <div class="wrap">
    유진바이오텍스 · 대표 구진회 · 692-17-02862 · 032-511-6201 · 인천광역시 부평구 경인로1009번길 5<br>
    <a href="{{prefix}}index.html">회사 홈페이지</a> · <a href="{{prefix}}news.html">소식·이야기 전체</a>
  </div>
</footer>
</body>
</html>
"""


def render_article(m, body, ledger):
    slug = m["slug"]
    url = SITE + "news/%s.html" % slug
    prefix = "../"
    axis = AXES.get(m["axis"], m.get("axis", ""))
    title = "%s | 유진바이오텍스 소식" % m["h1"]
    ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": m["h1"],
        "description": m["description"],
        "datePublished": m["date"],
        "dateModified": m.get("updated", m["date"]),
        "inLanguage": "ko-KR",
        "url": url,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "author": {"@type": "Organization", "name": "유진바이오텍스"},
        "publisher": {"@type": "Organization", "name": "유진바이오텍스"},
        "about": axis,
        "isAccessibleForFree": True,
    }
    srcs = "".join("<li>%s</li>" % (s.get("text") if isinstance(s, dict) else html.escape(str(s)))
                   for s in m["sources"])
    src_links = ""
    links = [s.get("url") for s in m["sources"] if isinstance(s, dict) and s.get("url")]
    if links:
        src_links = '<p>원문 링크: %s</p>' % " · ".join(
            '<a href="%s" target="_blank" rel="noopener">%s</a>' % (u, html.escape(u)) for u in links)
    related = [x for x in sorted(ledger, key=lambda y: (y["date"], y.get("slot", 0)), reverse=True)
               if x["slug"] != slug][:3]
    if m.get("related"):
        picked = [x for s in m["related"] for x in ledger if x["slug"] == s]
        related = (picked + related)[:3]
    rel = "".join(
        '<a class="relcard" href="../news/%s.html"><b>%s</b><span>%s · %s</span></a>'
        % (x["slug"], html.escape(x["h1"]), x["date"], html.escape(AXES.get(x.get("axis", ""), "")))
        for x in related)
    tags = "".join('<span class="tag">%s</span> ' % html.escape(t) for t in ([axis] + m.get("tags", [])))
    _k = hashlib.md5(slug.encode("utf-8")).digest()[0]
    deco_head = deco(prefix, ARTICLE_HEAD_POOL[_k % len(ARTICLE_HEAD_POOL)], "머리말 옆 여백 — 이 글 주제에 맞춘 그림")
    deco_body = deco(prefix, ARTICLE_BODY_POOL[_k % len(ARTICLE_BODY_POOL)], "본문 좌우 여백 — 글자를 가리지 않는다")
    gap = gapse(prefix, [i[0] for i in ARTICLE_HEAD_POOL[_k % len(ARTICLE_HEAD_POOL)]])
    return f"""{head(title, m["description"], url, prefix, ld, og_type="article")}
<main>
<div class="pagehead sdeco-host">
{deco_head}  <div class="wrap">
    <div class="crumb"><a href="../index.html">홈</a><span>/</span><a href="../news.html">소식·이야기</a><span>/</span>{html.escape(axis)}</div>
    <div>{tags}</div>
    <h1>{html.escape(m["h1"])}</h1>
    <p class="meta">{m["date"]} · 유진바이오텍스</p>
    <p class="lead">{m["lead"]}</p>
  </div>
</div>
{gap}<section class="section sdeco-host">
{deco_body}  <div class="wrap">
    <div class="prose">
{body}
    </div>
    <div class="sources">
      <h2>이 글의 근거</h2>
      <ul>{srcs}</ul>
      {src_links}
      <p class="checked">자료 확인일 {m.get("checked", m["date"])}. 확인된 내용만 적었고, 아직 시험기관 성적서를 받지 못한 성능은 결과로 쓰지 않았습니다. 수치와 일정은 원본 서류를 기준으로 했습니다.</p>
    </div>
    <div class="btnrow">
      <a class="btn" href="../news.html">소식 목록으로</a>
      <a class="btn" href="../index.html">회사 홈페이지로</a>
    </div>
    <h2 style="font-size:17px; margin:44px 0 0; padding-bottom:8px; border-bottom:1px solid var(--line)">함께 보기</h2>
    <div class="relgrid">{rel}</div>
  </div>
</section>
</main>
{FOOTER.replace("{prefix}", prefix)}"""


def render_list(ledger, page, pages):
    prefix = ""
    url = SITE + ("news.html" if page == 1 else "news/page-%d.html" % page)
    title = "소식·이야기 | 유진바이오텍스" + ("" if page == 1 else " %d쪽" % page)
    desc = "유진바이오텍스가 원단·공정·제품·업계 동향·회사 기록을 매일 다섯 편씩 정리해 올립니다. 확인된 자료만 근거로 씁니다."
    pp = "" if page == 1 else "../"
    items = sorted(ledger, key=lambda x: (x["date"], -x.get("slot", 0)), reverse=True)
    chunk = items[(page - 1) * PER_PAGE: page * PER_PAGE]
    out, last_day = [], None
    for it in chunk:
        if it["date"] != last_day:
            d = datetime.date.fromisoformat(it["date"])
            wd = "월화수목금토일"[d.weekday()]
            out.append('<p class="daygroup">%s (%s)</p>' % (it["date"], wd))
            out.append('<ul class="newslist">')
            last_day = it["date"]
        out.append(
            '<li><a href="%s"><span class="tag">%s</span><h3>%s</h3>'
            '<p class="sum">%s</p><p class="line">%s · %s</p></a></li>'
            % (("news/%s.html" % it["slug"]) if page == 1 else ("%s.html" % it["slug"]),
               html.escape(AXES.get(it.get("axis", ""), "")), html.escape(it["h1"]),
               html.escape(it["description"]), it["date"], html.escape(AXES.get(it.get("axis", ""), ""))))
    # 날짜 묶음마다 ul 을 닫아 준다
    dates = []
    for it in chunk:
        if not dates or dates[-1] != it["date"]:
            dates.append(it["date"])
    html_items = []
    idx = 0
    for seg in out:
        if seg.startswith('<p class="daygroup">'):
            if html_items:
                html_items.append("</ul>")
        html_items.append(seg)
    if html_items:
        html_items.append("</ul>")
    listing = "\n".join(html_items) if chunk else "<p>아직 올린 글이 없습니다.</p>"

    def plink(p):
        if page == 1:
            return "news.html" if p == 1 else "news/page-%d.html" % p
        return "../news.html" if p == 1 else "page-%d.html" % p

    pager = []
    if page > 1:
        pager.append('<a href="%s">← 새 글</a>' % plink(page - 1))
    for p in range(1, pages + 1):
        pager.append('<a href="%s">%d</a>' % (plink(p), p) if p != page else "<span>%d</span>" % p)
    if page < pages:
        pager.append('<a href="%s">이전 글 더 보기 →</a>' % plink(page + 1))

    nav_prefix = pp
    deco_head = deco(nav_prefix, DECO_LIST_HEAD, "머리말 옆 여백 — 소식 화면")
    deco_body = deco(nav_prefix, DECO_LIST_BODY, "목록 좌우 여백 — 글·카드를 가리지 않는다")
    gap = gapse(nav_prefix, DECO_LIST_GAP)
    nav = "".join(
        '<a href="%s%s"%s>%s</a>' % (nav_prefix, href, ' aria-current="page"' if key == "news" else "", label)
        for href, label, key in NAV)
    ld = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": "유진바이오텍스 소식·이야기",
        "url": url,
        "inLanguage": "ko-KR",
        "publisher": {"@type": "Organization", "name": "유진바이오텍스"},
    }
    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<meta name="description" content="{html.escape(desc, quote=True)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="유진바이오텍스">
<meta property="og:title" content="{html.escape(title, quote=True)}">
<meta property="og:description" content="{html.escape(desc, quote=True)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}img/yujinbiotex-hero.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#faf7f2">
<link rel="stylesheet" href="{nav_prefix}assets/news.css?v={DECO_VER}">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<header>
  <div class="wrap">
    <a class="brand" href="{nav_prefix}index.html">유진바이오텍스<small>YUJIN BIOTEX</small></a>
    <nav class="mainnav" aria-label="주요 메뉴">{nav}</nav>
  </div>
</header>
<main>
<div class="pagehead sdeco-host">
{deco_head}  <div class="wrap">
    <div class="crumb"><a href="{nav_prefix}index.html">홈</a><span>/</span>소식·이야기</div>
    <h1>소식·이야기</h1>
    <p class="lead">원단과 공정, 제품을 고르는 기준, 섬유 업계 동향, 회사가 겪은 일을 매일 다섯 편씩 정리합니다. 확인된 자료만 근거로 쓰고, 아직 받지 못한 시험 결과는 결과로 쓰지 않습니다.</p>
  </div>
</div>
{gap}  <section class="section section--tight sdeco-host">
{deco_body}  <div class="wrap">
    {listing}
    <div class="pager">{"".join(pager)}</div>
    <div class="sources" style="margin-top:34px">
      <h2>이 페이지의 원칙</h2>
      <p style="font-size:14.5px; margin:0">회사 홈페이지에 공개되는 글입니다. 원문에 없는 수치·인증·수상·거래처·가격·생산능력은 쓰지 않습니다. 성능 수치는 시험기관 성적서를 받은 뒤에만 결과로 적고, 그전에는 ‘성적서 취득 중’으로만 밝힙니다. 후기·평점은 실제로 받은 것만 올립니다.</p>
    </div>
  </div>
</section>
</main>
{FOOTER.replace("{prefix}", nav_prefix)}"""


def update_index(ledger):
    p = os.path.join(ROOT, "index.html")
    s = read(p)
    if MARK_START not in s or MARK_END not in s:
        raise SystemExit("index.html 에 최신 소식 자리 표시(%s)가 없습니다" % MARK_START)
    latest = sorted(ledger, key=lambda x: (x["date"], -x.get("slot", 0)), reverse=True)[:3]
    cards = "".join(
        '<a href="news/%s.html"><span class="tag">%s</span><b>%s</b><span class="d">%s</span></a>'
        % (it["slug"], html.escape(AXES.get(it.get("axis", ""), "")), html.escape(it["h1"]), it["date"])
        for it in latest)
    news_deco = deco("", DECO_HOME_NEWS, "최신 소식 — 신문·카메라")
    block = f"""{MARK_START}
<section id="news" class="sdeco-host">
{news_deco}  <div class="wrap">
    <p class="eyebrow">NEWS</p>
    <h2>최신 소식</h2>
    <p class="lead">원단·공정·제품·업계 동향을 매일 다섯 편씩 올립니다.</p>
    <div class="latest">{cards}</div>
    <div style="margin-top:26px"><a class="tag" href="news.html" style="text-decoration:none">소식 전체 보기 →</a></div>
  </div>
</section>
{MARK_END}"""
    s = s[:s.index(MARK_START)] + block + s[s.index(MARK_END) + len(MARK_END):]
    write(p, s)


def update_sitemap(ledger):
    today = datetime.date.today().isoformat()
    latest = max([x["date"] for x in ledger], default=today)
    urls = [(SITE, latest, "daily", "1.0"), (SITE + "news.html", latest, "daily", "0.9"),
            (SITE + "videos.html", latest, "monthly", "0.8")]
    pages = (len(ledger) + PER_PAGE - 1) // PER_PAGE
    for p in range(2, pages + 1):
        urls.append((SITE + "news/page-%d.html" % p, latest, "daily", "0.6"))
    for it in sorted(ledger, key=lambda x: (x["date"], -x.get("slot", 0)), reverse=True):
        urls.append((SITE + "news/%s.html" % it["slug"], it["date"], "monthly", "0.7"))
    body = "".join(
        "  <url><loc>%s</loc><lastmod>%s</lastmod><changefreq>%s</changefreq><priority>%s</priority></url>\n"
        % (u, lm, cf, pr) for u, lm, cf, pr in urls)
    write(os.path.join(ROOT, "sitemap.xml"),
          '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + body + "</urlset>\n")
    write(os.path.join(ROOT, "robots.txt"),
          "User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % SITE)
    return len(urls)


def update_nav_badges():
    """상단 메뉴 'NEW' 배지 날짜를 데이터에서 다시 계산해 모든 쪽에 반영한다 (tools/update_nav_new.py)."""
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import update_nav_new
        dates, changed = update_nav_new.run(quiet=True)
        print("메뉴 NEW 배지: 소식 %s · 영상 %s — %d쪽 갱신" % (
            dates.get("news") or "없음", dates.get("videos") or "없음", len(changed)))
    except Exception as e:
        print("메뉴 NEW 배지 갱신 실패:", type(e).__name__, str(e)[:120])


def main():
    args = set(sys.argv[1:])
    check_only = "--check" in args
    sync_only = "--sync" in args
    rebuild = "--rebuild" in args
    os.makedirs(CONTENT, exist_ok=True)
    ledger = load_ledger()
    have = {x["slug"] for x in ledger}
    titles = {x["h1"] for x in ledger}
    new, problems = [], []
    if os.path.isdir(CONTENT):
        for fn in sorted(f for f in os.listdir(CONTENT) if f.endswith(".json")):
            m = json.loads(read(os.path.join(CONTENT, fn)))
            slug = m["slug"]
            bodyp = os.path.join(CONTENT, slug + ".html")
            if not os.path.exists(bodyp):
                problems.append("%s: 본문 파일 %s.html 이 없습니다" % (slug, slug))
                continue
            body = read(bodyp)
            n = text_len(body)
            if n < MIN_CHARS:
                problems.append("%s: 본문 %d자 (최소 %d자)" % (slug, n, MIN_CHARS))
            if not m.get("sources"):
                problems.append("%s: sources 가 비어 있습니다" % slug)
            if m.get("axis") not in AXES:
                problems.append("%s: axis 는 %s 중 하나여야 합니다" % (slug, "/".join(AXES)))
            if slug in have:
                continue
            if m["h1"] in titles:
                problems.append("%s: 같은 제목의 글이 이미 있습니다" % slug)
                continue
            new.append((m, body, n))
    if problems:
        print("발행 중단 — 아래를 고치세요:")
        for x in problems:
            print("  -", x)
        return 1
    # 같은 날 같은 축이 두 번 나오지 않게
    seen = {}
    for it in ledger:
        seen.setdefault((it["date"], it.get("axis")), []).append(it["slug"])
    for m, _b, _n in new:
        key = (m["date"], m["axis"])
        if key in seen:
            problems.append("%s: %s 에 %s 축 글이 이미 있습니다(%s)" % (m["slug"], m["date"], m["axis"], seen[key][0]))
        seen.setdefault(key, []).append(m["slug"])
    if problems:
        print("발행 중단 — 축이 겹칩니다:")
        for x in problems:
            print("  -", x)
        return 1

    per_day = {}
    for m, _b, _n in new:
        per_day[m["date"]] = per_day.get(m["date"], 0) + 1
    if check_only:
        print("검사 통과: 새 글 %d편, 기존 %d편" % (len(new), len(ledger)))
        for d in sorted(per_day):
            print("  %s — %d편" % (d, per_day[d]))
        return 0

    if rebuild:
        for it in ledger:
            jp = os.path.join(CONTENT, it["slug"] + ".json")
            bp = os.path.join(CONTENT, it["slug"] + ".html")
            if not (os.path.exists(jp) and os.path.exists(bp)):
                continue
            m = json.loads(read(jp))
            body = read(bp)
            m.setdefault("checked", m["date"])
            it.update({"h1": m["h1"], "title": m["title"], "description": m["description"],
                       "lead": m["lead"], "axis": m["axis"], "slot": m.get("slot", 1),
                       "tags": m.get("tags", []), "chars": text_len(body), "sources": m["sources"]})
            write(os.path.join(OUTDIR, "%s.html" % m["slug"]), render_article(m, body, ledger))
            print("다시 만듦:", m["slug"], "(%d자)" % it["chars"])
        write(LEDGER, json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")

    if not sync_only and not rebuild:
        for m, body, n in new:
            m = dict(m)
            m.setdefault("checked", m["date"])
            write(os.path.join(OUTDIR, "%s.html" % m["slug"]), render_article(m, body, ledger + [
                {"slug": x[0]["slug"], "h1": x[0]["h1"], "date": x[0]["date"], "axis": x[0]["axis"]} for x in new]))
            ledger.append({
                "slug": m["slug"], "h1": m["h1"], "title": m["title"], "description": m["description"],
                "lead": m["lead"], "date": m["date"], "axis": m["axis"], "slot": m.get("slot", 1),
                "tags": m.get("tags", []), "chars": n, "sources": m["sources"],
                "url": SITE + "news/%s.html" % m["slug"],
            })
            print("발행:", m["slug"], "(%d자)" % n)
        if new:
            write(LEDGER, json.dumps(ledger, ensure_ascii=False, indent=2) + "\n")

    pages = max(1, (len(ledger) + PER_PAGE - 1) // PER_PAGE)
    for p in range(1, pages + 1):
        path = os.path.join(ROOT, "news.html") if p == 1 else os.path.join(OUTDIR, "page-%d.html" % p)
        write(path, render_list(ledger, p, pages))
    # 쪽이 줄었을 때 남은 옛 쪽 파일 정리
    for fn in os.listdir(OUTDIR):
        mm = re.fullmatch(r"page-(\d+)\.html", fn)
        if mm and int(mm.group(1)) > pages:
            os.remove(os.path.join(OUTDIR, fn))
    update_index(ledger)
    n_urls = update_sitemap(ledger)
    print("목록: news.html (%d편, %d쪽)" % (len(ledger), pages))
    print("사이트맵: %d개 주소" % n_urls)
    update_nav_badges()
    return 0


if __name__ == "__main__":
    sys.exit(main())
