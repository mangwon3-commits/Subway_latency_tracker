# 새벽 알람 에이전트 (Subway Latency Tracker)

내가 출근·등교할 때 타는 열차를 시간표에서 정해 두면, 밤사이 올라온 공지·기사(파업, 준법투쟁, 장애, 사고, 폭설)를 AI가 읽고 그 열차가 얼마나 늦을지 예측합니다. 아침에는 이렇게 알려 줍니다.

> 07:32 산본 출발 열차는 약 15~35분 지연될 예정이라, 사당에 08:19~08:39에 도착할 예정입니다. 08:30까지 가려면 07:22 열차를 타세요. 그래서 알람을 10분 당겨 06:30에 깨웠어요.

## 어떻게 판단하나

```mermaid
flowchart LR
  A["밤사이 글<br/>공지·기사·노조 발표"] --> B["① 글 이해 (LLM)<br/>종류·상태·노선·아침 영향·근거"]
  B --> C["② 사건 장부 (규칙)<br/>철회·복구 글이면 지움"]
  T["시간표<br/>내가 탈 열차"] --> D
  H["평소 지연 기준표<br/>노선·방향·시간대"] --> D
  C --> D["③ 열차 지연 예측<br/>a~b분 → 도착 XX~YY"]
  D --> E["④ 알람 판단<br/>늦으면 앞 열차·알람 당김(상한)"]
```

| 단계 | 누가 | 근거 |
|---|---|---|
| ① 글 이해 | Claude(구조화 출력) | 「파업 철회」처럼 낱말만 보면 틀리는 글을 구분한다. 화면에 「키워드 규칙이었다면」을 나란히 보여 준다 |
| ② 사건 장부 | 규칙 | 같은 노선의 노사·장애·날씨 사건을 쌓고, 철회·복구 글이 오면 지운다 |
| ③ 지연 예측 | 기준표 + 가정값 | 평소: 서울교통공사 「노선별 지연시간 정보」(2025-09~2026-08 평일, 지연증명서 기준 시간대 최대 지연). 사건: `app/config.py`의 `EVENT_EXTRA_MIN`(가정값) |
| ④ 알람 | 규칙 | 당기는 폭 상한, 확신 낮으면 알림만, 마감(평소 알람 − 상한)이 지나면 알림만 |

한계(발표에서도 밝힌다)
- 공개 지연 자료는 열차 한 대가 아니라 「그 시간대 최대 지연」이다. 그래서 예측 범위는 넉넉하게(보수적으로) 나온다.
- 시간표는 지금 시연용 가상 시간표다(`data/timetable_demo.json`). 서울교통공사 열차시간표 API로 바꿀 자리가 `app/engine/timetable.py`에 있다.
- 사건별 추가 지연은 가정값이다.

## 실행

```bash
pip install -r requirements-dev.txt
```
필요한 패키지를 설치한다.

```bash
cp .env.example .env
```
설정 파일을 만든다. `.env`에 `ANTHROPIC_API_KEY`를 넣는다(키가 없으면 `LLM_PROVIDER=rule`로 키워드 규칙만 쓴다).

```bash
python tasks.py run
```
로컬 서버를 켠다. 브라우저에서 http://localhost:8000 을 연다.

| 명령 | 하는 일 |
|---|---|
| `python tasks.py check` | 비밀 값 검사 + pytest. PR 전과 CI에서 |
| `python tasks.py smoke --url http://<주소>` | 배포 주소에서 health → 밤 재생 한 건 → 초기화 |
| `python tasks.py zip` | 제출용 코드 ZIP(`dist/`). git이 관리하는 파일만 담아 `.env`가 들어갈 수 없다 |
| `python -I tools/build_base_table.py` | 평소 지연 기준표 다시 만들기 |
| `python -I tools/build_nights.py` | `data/items/*.jsonl`로 밤 재생 자료 만들기 |
| `python -I eval/run_eval.py` | 글 이해 평가(키워드 규칙 대 LLM) |

## 배포

GitHub Actions(`ci.yml`: 검사·빌드, `deploy.yml`: ECR → EKS). 저장소 Variables에 `AWS_ROLE_ARN`, `AWS_REGION`, `ECR_REPOSITORY`, `EKS_CLUSTER`, `K8S_NAMESPACE`, Secrets에 `ANTHROPIC_API_KEY`, `DEMO_TOKEN`을 넣는다. 파드는 1개(메모리 저장), `strategy: Recreate`.

## 폴더

| 경로 | 내용 |
|---|---|
| `app/main.py` | FastAPI. `/app`(화면), `/api/*`, `/health` |
| `app/engine/llm.py` | LLM 어댑터. 실패하면 키워드 규칙 |
| `app/engine/rules.py` | 키워드 규칙(기준선) |
| `app/engine/predict.py` | 사건 장부, 지연 예측, 알람 판단 |
| `app/engine/timetable.py` | 시간표에서 열차 찾기 |
| `data/` | 기준표, 시연용 사용자·시간표, 밤 재생 자료, 수집한 글 |
| `docs/USER_MANUAL.md` | 사용자 매뉴얼(제출용) |
