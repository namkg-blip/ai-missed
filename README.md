# AI가 놓친 인기

공연 표는 몇 배에 불리는데 AI 추천에는 잘 안 나오는 가수를 맞히는 게임입니다.
표가 뜨거웠던 가수 55명을 GenRank.com 지수(AI 6곳의 추천)와 맞대어 매주 다섯 문제를 새로 냅니다.

- 사이트: https://namkg-blip.github.io/ai-missed/
- 시연 영상(2분 23초): https://youtu.be/etlbFLFddIE

출처: GenRank.com

## 누가 언제 쓰나
- 팬: 내 가수가 AI에게 몇 번 불리는지 확인하고 가수별 공유 카드를 퍼뜨립니다.
- 기획사와 마케터: 어느 AI가 우리 가수를 빼먹는지, AI가 어떤 출처를 읽고 답하는지 봅니다.

## 화면
- 맞히기 게임(첫 화면 전체): 장르 단추(전체, K-Pop, 발라드, 트로트)를 고르면 그 장르 문제로 새 판이 시작됩니다. GenRank 질문 하나에 함께 오른 두 가수를 놓고, 재판매 글 수를 실마리로 AI 6곳이 누구를 더 자주 말했는지 맞힙니다. 답을 고르면 실제 횟수와 GenRank 가수 쪽, 질문 쪽 링크가 나옵니다. 다섯 문제를 풀면 점수와 다음 할 일, 결과 공유가 나오고 이번 주 내 최고 점수가 남습니다. 문제는 손으로 적지 않고 매주 값에서 새로 만듭니다(`quiz.json`).
- 내 가수 찾기(가수 자료 쪽 `artists.html`): 이름을 넣으면 그 자리에서 AI 6곳별 횟수, 표 열기와 AI 추천, 지난주 자리가 나옵니다. 주소에 `?a=가수이름` 이 붙어 따로 열립니다.
- 내 가수 저장: 저장한 가수는 다음에 열 때 첫 화면과 가수 자료 쪽에 그 주 자리와 지난번 자리가 먼저 보입니다(브라우저 저장소). 주간 피드 `feed.xml` 과 달력 일정 `weekly.ics` 로 매주 달라진 값을 받을 수 있습니다.
- 결과 뒤에 할 일: 결과 공유, AI에게 같은 질문 직접 묻기(질문 복사, 네이버와 구글), GenRank 질문 제안 글 복사
- 놓친 인기 순위: 표 열기(재판매 글 수와 웃돈)와 AI 추천(장르 안 순위)의 틈이 큰 순서. 줄마다 GenRank 의 장르 쪽과 가수 쪽으로 가는 링크가 있습니다.
- 가수 쪽(가수마다 주소가 따로 있음): AI 6곳별 언급 횟수, 질문마다 이번 주 답에서 몇 번째로 나왔는지, 같은 질문에 AI가 말한 이름, 공유 카드, GenRank 가수 쪽 링크
- AI가 읽는 출처: AI가 답의 근거로 든 매체
- 어떻게 쟀나

## 코드에서 볼 곳
| 볼 것 | 파일 |
|---|---|
| 상태 알림(불러오는 중, 응답이 늦을 때, 실패와 다시 불러오기, 빈 결과, 없는 이름, 갱신 지연) | assets/app.js 의 state, fetchData, find 와 갱신 지연 띠 |
| 가수 찾기와 `?a=가수이름` 주소, 뒤로 가기 | assets/app.js 의 find, show, fromUrl |
| 내 가수 저장과 다시 열었을 때 맨 위 표시 | assets/app.js 의 load, store, renderMine |
| 결과에 따라 달라지는 다음 할 일 | assets/app.js 의 nextStep, page_home.py 의 next_step |
| 휴대폰 배치(720px 이하) | assets/style.css 의 @media 묶음, sitelib.py 의 scatter_svg(narrow) |
| 가수마다 따로 열리는 주소와 그 쪽의 제목, 설명, 공유 그림 | page_artist.py 의 build_artists, sitelib.py 의 page 와 make_card |
| GenRank 장르 쪽, 가수 쪽, 질문 쪽 링크 | sitelib.py 의 rank_rows 와 case_block, page_artist.py |
| 점수 계산(표 열기, AI 추천, 틈) | sitelib.py 의 build_rows |
| 주간 갱신 일정과 값 저장 | .github/workflows/weekly.yml 의 schedule, refresh.py |
| 맞히기 게임의 문제 만들기(겨루기, 몇 번) | page_quiz.py 의 make_pool |
| 게임 진행, 점수 저장, 게임의 상태 알림 | assets/quiz.js 의 start, ask, answer, finish, fetchQuiz |
| 첫 화면(게임만)과 가수 자료 쪽(artists.html) | page_home.py |
| 출처 쪽, 방법 쪽, data.json, feed.xml, weekly.ics | page_misc.py |

## 화면 그림과 디자인
첫 화면은 맞히기 게임 한 칸이 주인공입니다. 표, 산점도, 찾기 칸은 `artists.html`(가수 자료)로 옮겼습니다.

| 데스크톱 첫 화면 | 데스크톱에서 답을 고른 뒤 |
|---|---|
| ![데스크톱 첫 화면](docs/desktop-1.jpg) | ![데스크톱 답](docs/desktop-2.jpg) |

375px 너비 휴대폰 화면입니다. 답 단추는 세로로 쌓이고, 표는 칸 묶음으로, 산점도는 좁은 화면용 그림으로 바뀝니다.

| 첫 화면 | 답을 고른 뒤 | 가수 찾은 결과 | 한 그림 | 가수 쪽 |
|---|---|---|---|---|
| ![휴대폰 첫 화면](docs/mobile-1.jpg) | ![휴대폰 게임 답](docs/mobile-5.jpg) | ![휴대폰 찾은 결과](docs/mobile-2.jpg) | ![휴대폰 산점도](docs/mobile-3.jpg) | ![휴대폰 가수 쪽](docs/mobile-4.jpg) |

디자인에서 정한 것(`assets/style.css` 머리에도 적혀 있습니다)
- 색은 뜻이 있는 두 가지만: 빨강은 표의 열기(재판매 글, 웃돈), 파랑은 AI의 답. 바탕은 표 종이 색, 글자는 먹색
- 그라데이션, 그림자, 이모지 아이콘 없음. 글꼴 한 가지에 굵기 900과 400의 대비
- 지금 답해야 하는 칸만 먹색 2px 테두리, 읽기만 하는 칸은 옅은 1px
- 휴대폰에서 답 단추 높이 64px 이상, 가로 넘침 없음

## 화면이 알리는 상태
- 게임 문제를 불러오는 중, 늦어질 때, 실패하면 다시 불러오기 단추, 낼 문제가 없는 주의 안내
- 가수 값을 불러오는 중, 2.5초가 넘으면 늦어진다는 글, 실패하면 다시 불러오기 단추
- 찾는 이름이 없을 때 안내와 전체 표, GenRank 음악 순위로 가는 길
- 측정 주가 17일 넘게 지나면 갱신이 늦다는 띠, 답을 아직 받지 못한 질문은 다음 갱신 때 싣는다는 글

## 쓴 GenRank API (v2, 전부 GET)
| 경로 | 쓰임 |
|---|---|
| /categories | 음악 장르 카테고리와 질문 수 |
| /categories/content-music/rankings | 음악 아티스트 순위에서 가수 찾기 |
| /entities/{id}/overview | 가수별 장르 순위, 질문별·AI별 4주 언급 수 |
| /questions/{slug}/results | 질문마다 AI 6곳이 말한 이름과 순서, 인용 출처의 도메인 |

응답은 주 단위로 저장하고(cache/<주>/) 같은 주에는 다시 부르지 않습니다. 키는 환경 변수 GENRANK_API_KEY 로만 받고 화면과 저장소에 두지 않습니다. GenRank 값은 이 사이트가 다루는 가수 것만, 화면에 쓰는 항목만 data/genrank.json 에 남깁니다(답변 전문과 인용 글 주소는 저장소에 두지 않습니다). 하루 한도에 맞춰 GR_BUDGET 으로 새 호출 수를 나누어 받고, 같은 주에 받은 값은 이어 씁니다.

## 표 데이터
data/tickets.json 은 공개된 재판매 글 가운데 정가의 1.5배 이상을 부른 글을 가수별로 묶은 집계입니다(글 수, 웃돈 중앙값, 90번째 백분위, 최고, 글을 본 기간, 뺀 글 수). 낱개 글과 판매자 정보는 담지 않습니다. 값은 글에 적힌 부른 값입니다. 집계를 만드는 build_gap.py 는 저장소 밖의 원장(TICKET_LEDGER)을 읽으며, 뮤지컬과 가수를 정할 수 없는 글은 뺍니다.

## 만드는 법
```
python -X utf8 refresh.py      # GenRank 값 받기 (주 1회, 약 100건)
python -X utf8 build_site.py   # site/ 에 정적 쪽 생성 (sitelib.py, page_*.py, assets/ 를 함께 씀)
```
배포 주소가 정해지면 BASE_URL 환경 변수를 주어 canonical, og:image, sitemap 을 만듭니다. 사이트는 임시 폴더에 다 만들고 검사한 뒤 한 번에 바꿉니다. .github/workflows/weekly.yml 이 주마다 값을 받아 다시 만들어 올립니다.

## 계산
- 표 열기 = 재판매 글 수 백분위 x 0.6 + 웃돈 중앙값 백분위 x 0.4 (다루는 가수 안에서)
- AI 추천 = 장르 안 순위를 100점으로 바꾼 값(1위 100, 순위에 없으면 0)
- 틈 = 표 열기 - AI 추천

이 작품은 AI 코딩 도구의 도움을 받아 만들었습니다.
