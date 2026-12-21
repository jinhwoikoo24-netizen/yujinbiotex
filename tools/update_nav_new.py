#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""유진바이오텍스 상단 메뉴 'NEW' 배지의 날짜(data-new)를 데이터에서 다시 계산해 모든 쪽에 반영한다.

메뉴별 날짜를 정하는 곳
  소식(news.html)  ← data/news.json 글들의 가장 최근 date
  영상(videos.html) ← videos.html 아래 「영상을 고른 기준」의 확인 날짜
                      (영상 추가 작업이 매일 이 날짜를 오늘로 고친다)

- 모든 쪽(루트 *.html, news/*.html)의 <nav> 안에서 news.html · videos.html 링크
  (한 nav 에 한 메뉴는 첫 링크만)에
  <span class="nav-new" data-new="YYYY-MM-DD" hidden>NEW ...</span> 를 붙이고 날짜를 맞춘다.
- assets/js/nav-new.js 가 브라우저에서 오늘 날짜(KST)와 data-new 가 같은 배지만 보여 준다.
  그래서 다음 날이 되면 다시 배포하지 않아도 배지가 저절로 사라진다.
- tools/publish_news.py 가 발행 마지막에 이 파일을 부른다.
  유진바이오텍스 영상 추가 작업도 videos.html 을 고친 뒤 이 파일을 돌린다.

쓰는 법
  python3 tools/update_nav_new.py          # 배지 날짜 갱신 + 모든 쪽에 배지·스크립트 넣기
  python3 tools/update_nav_new.py --check  # 고치지 않고 검사만 (바꿀 것이 있으면 exit 1)
"""
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KST = datetime.timezone(datetime.timedelta(hours=9))
DATA = os.path.join(ROOT, "data")
NEWS_DATA = os.path.join(DATA, "news.json")
VIDEOS_PAGE = os.path.join(ROOT, "videos.html")
SCRIPT_SRC = "assets/js/nav-new.js?v=20261221b"
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NAV_NEW_SCRIPT_RE = re.compile(
    r'[ \t]*<script\b[^>]*src="[^"]*assets/js/nav-new\.js[^"]*"[^>]*></script>\n?')
# 「2026년 12월 21일에 각 영상 페이지를 직접 열어 …」 (영상 추가 작업이 고치는 확인 날짜)
VIDEO_DATE_RE = re.compile(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일에\s*각 영상 페이지를")

# (링크 href 끝말, 날짜 열쇠, 메뉴 이름)
MENUS = (
    ("news.html", "news", "소식"),
    ("videos.html", "videos", "영상"),
)

NAV_RE = re.compile(r"(<nav\b[^>]*>)(.*?)(</nav>)", re.S)
ANCHOR_RE = re.compile(r'(<a\b[^>]*\bhref="([^"]+)"[^>]*>)(.*?)(</a>)', re.S)
BADGE_RE = re.compile(
    r'\s*(?:<span class="nav-new"[^>]*>.*?</span></span>|<span class="nav-new"[^>]*>[^<]*</span>)',
    re.S,
)


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)


def today_kst():
    return datetime.datetime.now(KST).date().isoformat()


def badge_html(date):
    return ('<span class="nav-new" data-new="%s" hidden>NEW'
            '<span class="sr-only"> (오늘 새 글)</span></span>' % (date or ""))


def latest_news():
    items = json.loads(read(NEWS_DATA))
    dates = [x.get("date") for x in items
             if isinstance(x, dict) and isinstance(x.get("date"), str) and DATE_RE.match(x["date"])]
    return max(dates) if dates else None


def latest_videos():
    m = VIDEO_DATE_RE.search(read(VIDEOS_PAGE))
    if not m:
        return None
    y, mo, d = (int(x) for x in m.groups())
    return "%04d-%02d-%02d" % (y, mo, d)


def process_nav(body, dates):
    for suffix, key, _label in MENUS:
        date = dates.get(key)
        state = {"seen": False}

        def repl_anchor(m, state=state, suffix=suffix, date=date):
            href = m.group(2)
            if not (href == suffix or href.endswith("/" + suffix)):
                return m.group(0)
            if state["seen"]:
                return m.group(0)      # 한 nav 안에 같은 메뉴 링크가 두 번 있으면 첫 링크에만 붙인다
            state["seen"] = True
            inner = BADGE_RE.sub("", m.group(3)).rstrip()
            return m.group(1) + inner + badge_html(date) + m.group(4)

        body = ANCHOR_RE.sub(repl_anchor, body)
    return body


def process_page(s, dates, prefix):
    s = NAV_RE.sub(lambda m: m.group(1) + process_nav(m.group(2), dates) + m.group(3), s)
    s = NAV_NEW_SCRIPT_RE.sub("", s)
    tag = '<script src="%s%s" defer></script>\n' % (prefix, SCRIPT_SRC)
    if "</body>" in s:
        s = s.replace("</body>", tag + "</body>", 1)
    else:
        s = s + "\n" + tag
    return s


def page_files():
    """(상대 경로, 자산 경로 앞머리) — 루트 *.html 과 news/*.html 만. modoomall/ 은 건드리지 않는다."""
    out = []
    for fn in sorted(os.listdir(ROOT)):
        if fn.endswith(".html"):
            out.append((fn, ""))
    news_dir = os.path.join(ROOT, "news")
    if os.path.isdir(news_dir):
        for fn in sorted(os.listdir(news_dir)):
            if fn.endswith(".html"):
                out.append((os.path.join("news", fn), "../"))
    return out


def run(check_only=False, quiet=False):
    today = today_kst()
    dates = {"news": latest_news(), "videos": latest_videos()}

    changed = []
    for rel, prefix in page_files():
        p = os.path.join(ROOT, rel)
        s = read(p)
        new = process_page(s, dates, prefix)
        if new != s:
            changed.append(rel)
            if not check_only:
                write(p, new)

    if not quiet:
        print("오늘(KST): %s" % today)
        for suffix, key, label in MENUS:
            print("  %s(%s): data-new=%s" % (label, suffix, dates.get(key) or "없음"))
        print("  배지·스크립트 고친 쪽: %d개" % len(changed))
        if check_only:
            if changed:
                print("  고쳐야 할 쪽: %s%s" % (", ".join(changed[:8]),
                                             " 외 %d쪽" % (len(changed) - 8) if len(changed) > 8 else ""))
            else:
                print("  검사 통과: 모든 쪽이 최신입니다")
    return dates, changed


def main(argv=None):
    args = set(sys.argv[1:] if argv is None else argv)
    check_only = "--check" in args
    _dates, changed = run(check_only=check_only)
    if check_only and changed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
