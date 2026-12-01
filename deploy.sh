#!/usr/bin/env bash
# 유진바이오텍스 홈페이지 → GitHub Pages 배포 / 이후 내용 수정 시 재배포용
# Pickle 의 GitHub 연결에는 저장소 생성·Pages 설정 권한이 없다(403).
# 그래서 2026-12-01 배포는 'gh-pages' 브랜치 푸시 = GitHub 자동 Pages 활성화 방식으로 했다.
# Pages 설정(브랜치)은 API 로 바꿀 수 없으므로, 앞으로도 gh-pages 브랜치로 배포한다.
#   내용 수정 → commit → 아래 두 줄 중 하나
#     git push origin main
#     git push origin main:gh-pages        # 실제 공개 사이트 갱신
set -eu
OWNER=jinhwoikoo24-netizen
REPO=yujinbiotex
BASE="https://$OWNER.github.io/$REPO"
cd "$(dirname "$0")"

git remote get-url origin >/dev/null 2>&1 || git remote add origin "https://github.com/$OWNER/$REPO.git"
git -c commit.gpgsign=false push origin main
git -c commit.gpgsign=false push origin main:gh-pages

sleep 20
gh api "repos/$OWNER/$REPO/pages" --jq '{status,html_url,source}'
curl -s -o /dev/null -w "index: %{http_code}\n" -L "$BASE/"
curl -s -o /dev/null -w "hero:  %{http_code}\n" -L "$BASE/img/yujinbiotex-hero.jpg"
