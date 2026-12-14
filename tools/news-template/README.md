# 소식·이야기 글 쓰는 틀

이 폴더는 발행기가 읽지 않는다(발행기는 `content/news/*.json` 만 본다). 새 글을 쓸 때 복사해 쓰는 견본이다.

1. `example.json` → `content/news/{슬러그}.json` 으로 복사하고 값을 채운다.
2. `example.html` → `content/news/{슬러그}.html` 로 복사하고 본문을 쓴다.
3. `cd /workspace/repo-yujin && python3 tools/publish_news.py --check` 로 검사 → 통과하면 `--check` 없이 실행.

발행기가 막는 것: 본문 1,200자 미만, `sources` 비어 있음, 슬러그·제목 중복, 같은 날 같은 축 중복.

축 코드: A 기능성 원단·가공 기술 / B 제품·착용 상식 / C 섬유·패션·제조 업계 동향 / D 회사·창업 기록 / E 용어·기초 지식.
