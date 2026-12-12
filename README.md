# 조용한 알림장 (Quiet Notebook)

**맞벌이 학부모에게 한 주 동안 온 학교·학원 알림 28건 가운데 20건은 조용히 넘기고, 8건에만 바로 쓰는 표와 초안을 들고 나서는 LangChain Deep Agents 개인 에이전트.**

![웹 장부 — 정정된 학예회 공지와 가방 체크표](docs/img/ledger-P0-E14.png)

- **웹에서 바로 보기(설치 없이):** https://sesepark.github.io/contest-quiet-notebook/
- **터미널 한 줄(키 없이):** `git clone https://github.com/sesepark/contest-quiet-notebook.git && cd contest-quiet-notebook && python3 run.py`
- 심사용 고정 버전: 대회에 함께 낸 소스 ZIP(이 저장소는 그 뒤에 고쳐질 수 있다)
- 2026 LangChain Personal Agent Hackathon 출품작 · 팀 박세환(개인)

> 모든 인물·학교·학원·알림은 새로 쓴 **가상 데이터**입니다.

## 누구의 어떤 수고를 줄이나

정민 씨(38, 회사원, 가상 인물)는 맞벌이로 1학년 딸 하윤이를 키웁니다. 가정통신문, 학교 홈페이지, 반 단톡, 학원 문자, 쇼핑몰 문자가 하루에도 여러 번 옵니다.
알림 앱은 새 글마다 울리고, 정민 씨는 매번 열어서 '이게 할 일인가?'를 직접 따집니다. 가상의 한 주(12/14~18) 28건 중 실제로 할 일이 생긴 것은 8건이었습니다.

| 하고 싶은 일 | 지금은 | 조용한 알림장으로 |
|---|---|---|
| 준비물 챙기기 | 가정통신문·단톡·홈페이지를 각각 열어 본다 | 가방 체크표에 한 줄로 들어오고, 사면 ✓ |
| 정정 알아채기 | 같은 제목의 공지를 다시 열어 차이를 찾는다 | 바뀐 칸만 취소선: ~~강당 10:00~~ → 시청각실 10:30 |
| 제출 기한 지키기 | 신청서를 처음부터 쓰고 독촉 문자를 또 받는다 | 근거 줄이 붙은 신청서 초안 → [승인] 한 번 |
| 학원 휴원 대처 | 빈 시간을 직접 계산하고 가족에게 연락한다 | 빈 시간과 대안, 문자 초안. 휴원이 취소되면 초안도 버린다 |
| 같은 공지 두 번 | 올 때마다 울린다 | 본문이 같으면 문지기가 걸러 아무 말도 하지 않는다 |

## 한 주 동안 실제로 한 일 (`python3 run.py`의 결과)

| 숫자 | 값 |
|---|---|
| 들어온 알림 | 28건 |
| 나섬(정민 씨에게 말을 건 것) | 8건 — 새 일정, 신청 기한, 휴원으로 빈 시간, 알레르기 식품, 정정, 등록 회신, 휴원 취소, 당일 아침 |
| 조용(말을 걸지 않은 것) | 20건 — 중복 4, 광고 3, 이미 해결·진행 중 5, 대화·무관·할 일 없음 5, 변화 없음 3 |
| 승인을 물은 것 | 4건 → 승인 1, 수정 후 승인 1, 거절 1, 상태 반전으로 폐기 1 |
| 미리 써 둔 정답표와 일치 | 실험 프로필 P0(기본)~P3 모두 28/28 (`python3 score.py`) |

### 정정·반전·거절
- **정정** — 수 09:00 E14 “학예회 장소와 시간이 바뀌어…” → 체크표 ~~본관 1층 강당 10:00~~ → 본관 3층 시청각실 10:30. 2분 뒤 단톡 재게시(E15)는 중복으로 거름. 금 07:00 당일 아침에 한 줄 알림(E25).
- **상태 반전** — 화 E09 휴원 → 목 15~18시가 비어 할머니께 보낼 문자 초안. 수 E18 “정상 수업합니다” → 초안을 **보내지 않고 폐기**, 체크표 복원.
- **거절 기억** — 수 E16 1월 등록 회신 초안 → 정민 씨 거절(“1월은 방학이라 쉰다”) → `/memories/`에 저장 → 금 E26 재안내에 **조용**.

### 개인화 — 한 줄만 바꿔 같은 28건을 다시 돌린다
| 실행 | 바꾼 것 | 달라진 행동 | 나섬 | 휴대폰이 울린 횟수 |
|---|---|---|---|---|
| P0 | — | 기준 | 8 | 8 |
| P1 | 아이 알레르기: 우유 → 없음 | E11(후식 우유푸딩) 나섬 → 조용 | 7 | 7 |
| P2 | 목요일 근무: 사무실 → 재택 | E09·E18 나섬 → 조용(빈 시간이 없음, 체크표만 고침) | 6 | 6 |
| P3 | 알림: 즉시 → 저녁 8시 묶음 | 판단은 같고 오늘·내일 일만 바로 울림 | 8 | 5 |

## 실행

```bash
python3 run.py                    # 설치·키 없이, 프로필 P0~P3 재생 + 채점 + 웹 장부 데이터 생성
python3 run.py --profile P1       # 프로필 하나만
python3 run.py --ask              # 승인 요청이 오면 터미널에서 직접 승인/수정/거절
python3 score.py                  # 장부와 정답표 대조

pip install -r requirements.txt
python run.py --agent replay      # 실제 create_deep_agent 그래프 + 키 없는 대역 모델
MODEL=anthropic:<모델> python run.py --agent live   # 실제 모델. LANGSMITH_API_KEY가 있으면 LangSmith에도 기록
MODEL=ollama:qwen3:8b python run.py --agent live --data data-new   # 키 없이 로컬 모델로(pip install langchain-ollama)
python3 run.py --data data-new    # 처음 보는 양식 12건을 대역 모델로
```
결과: `runs/P*/가방체크표.md`, `runs/P*/drafts/`, `runs/P*/ledger.jsonl`(모든 판단과 이유), `traces/P*/<id>.jsonl`(실행 기록), `index.html`(웹 장부).

## 구현 범위

### 흐름
```
이벤트 재생(data/events/week.jsonl, 예약 시각)
 → ① 문지기(코드): 본문 해시로 중복, '(광고)' 문자 — 모델을 부르기 전에 거르고 이유를 장부에
 → ② Deep Agent(create_deep_agent): write_todos → read_file(원문·/state/board.json·/memories/·/profile.json)
        → decide(act|quiet, 이유, 근거 [문서:줄 인용]) → update_board · draft_message · cancel_draft
        → submit_form · send_message 는 interrupt_on(approve / edit / reject) 으로 멈춤 → Command(resume)
 → ③ 검증기(코드): 인용이 원문에 글자 그대로 있는지(공백·줄바꿈만 무시), 알림·초안의 날짜·시각이 근거에 있는지 → 아니면 '보류'
 → 결과: 가방 체크표 · 초안 · outbox(시연: 기록만) · ledger · traces
```

### Deep Agents가 맡는 단계
1. `write_todos`로 이 알림을 처리할 단계를 적는다.
2. 내장 `read_file`로 원문, 가방 체크표, `/memories/`(거절 이력), 프로필을 읽는다(FilesystemBackend, virtual_mode).
3. `decide` 도구로 나섬/조용과 이유, 원문 줄 인용을 남긴다.
4. 내부 도구 `update_board`·`draft_message`·`cancel_draft`를 부른다.
5. 밖으로 나가는 `submit_form`·`send_message`는 `interrupt_on`으로 멈추고, 사람 결정(U1 승인·U2 수정·U3 거절)을 `Command(resume={"decisions":[...]})`로 받는다. 상태 반전으로 버린 초안의 멈춘 thread는 거절로 닫는다.

### 새로 구현한 것 / 기존 자산
| 새로 구현(이 저장소) | 기존 자산 |
|---|---|
| 문지기(`agent/gate.py`), 검증기, 상태·도구(`agent/state.py`), 규칙 대역 모델(`agent/offline_brain.py`), Deep Agents 그래프 구성과 키 없는 채팅 모델(`agent/graph.py`), 재생기·trace 기록(`run.py`), 채점기(`score.py`), 웹 장부(`index.html`, `assets/`), 가상 한 주 데이터 28건·프로필 4개·정답표 | `deepagents`, LangChain, LangGraph(그래프, 내장 파일 도구, interrupt, checkpointer). 글꼴 IBM Plex Sans KR(오픈 폰트 라이선스 OFL, 사용자 PC에 있을 때). 참가자의 다른 작품 코드는 쓰지 않았다 |

### 실행 모드와 검증 상태
| 모드 | 판단하는 것 | 상태 |
|---|---|---|
| `python3 run.py` | 규칙 대역 모델이 실제 모델과 같은 재료(원문 줄·체크표·기억·프로필)만 보고 decide 인자를 만든다. 정답표는 읽지 않는다 | 설치·키 없이 P0~P3 28/28 확인 |
| `--agent replay` | 실제 `create_deep_agent` 그래프 안에서, 위 판단을 도구 호출로 내는 결정적 채팅 모델 | Colab(Python 3.13, CPU)에서 `deepagents` 0.7.49·`langgraph` 1.3.2를 설치해 2026-12-11에 P0~P3을 돌렸고 모두 28/28, 울림 8·7·6·5로 기본 실행과 같았다. 그래프 안의 모델·도구 호출 기록은 [`replay/`](replay/README.md)에 있다 |
| `--agent live` | `MODEL`의 실제 모델 | 2026-12-12 Colab T4에서 Ollama Qwen3 8B(API 키 없음)로 두 번 돌렸다. 1차는 새 양식 12건 중 2건만 맞았고 원래 28건은 E16에서 멈췄다. 원문 줄바꿈을 못 받던 검증기와 승인 처리 버그를 고친 2차에서는 **원래 28건을 끝까지 돌려 19/28**, **새 양식 12건 4/12**가 정답표와 맞았다. 주로 넘겨야 할 알림에 괜히 나서서 틀렸고(28건 중 7건), 그런 알림도 초안과 승인 요청까지만 갔다. 기록: [`live/run2-2026-12-12/`](live/run2-2026-12-12/README.md), 1차와 고친 것: [`live/run1-2026-12-12/`](live/run1-2026-12-12/README.md) |

### 알려진 한계
- 데이터는 가상의 한 주(28건)뿐이다. 실제 e알리미·카카오톡 연동은 없고 파일을 재생한다(공고가 허용한 로컬 이벤트 재생).
- `traces/`와 replay 기록은 규칙 대역 모델이 낸 판단의 재생 기록이다. 그래프·도구·승인 대기는 실제 Deep Agents가 돌렸지만, 판단을 낸 것은 실제 언어 모델이 아니다. LangSmith 링크는 아직 없다. 실제 언어 모델(Qwen3 8B, 8B 로컬 모델)의 정확도는 원래 28건 19/28로 아직 대역 모델(28/28)에 못 미친다(위 표). 검증기는 '12/22'와 '12월 22일'을 같은 날짜로 보지 못해 맞는 알림 2건을 보류했다.
- 규칙 대역 모델은 이 데이터의 문장 꼴('일시:', '(광고)' 등)에 맞춰 짰다. 처음 보는 양식 12건(`data-new/`, 정답표를 먼저 써 둠)에서는 12건 중 6건만 맞았고 나서야 할 6건을 모두 놓쳤다. 다른 학교 양식이면 규칙을 고치거나 실제 모델 모드를 써야 한다.
- '제출'·'문자 보내기'는 `outbox`에 기록만 하고 실제로 보내지 않는다.
- 실제로 쓸 때 아이 건강 정보(알레르기)는 컴퓨터 밖으로 보내지 않도록 로컬 모델(`MODEL=ollama:...`)을 권한다.

## 실행 기록 색인
대표 기록은 [`traces/README.md`](traces/README.md)에 있다. 한 줄에 기록 하나다. LangSmith의 실행 계층(`run_id`, `parent_run_id`, `run_type`, `inputs`, `outputs`)을 참고해 주요 필드만 남긴 자체 기록이고, LangSmith로 보낸 기록은 아니다. 문지기·검증기 같은 바깥 코드의 기록도 같은 파일에 들어 있다. 실제 Deep Agents 그래프로 돌린 기록은 [`replay/README.md`](replay/README.md)에 있다.

## 폴더
```
run.py  score.py  export_web.py  index.html  assets/
agent/  gate.py(문지기·검증기)  state.py(상태·도구)  offline_brain.py(규칙 대역 모델)  graph.py(Deep Agents)  prompts.py
data/   events/week.jsonl  docs/E01~E28.md  profiles/P0~P3.json  decisions.jsonl  answer_key.json
runs/   P0~P3/(ledger.jsonl, state.json, 가방체크표.md, drafts/, summary.json)  score.json  web-data.js
traces/ P0~P3/<id>.jsonl  README.md
replay/ --agent replay의 Colab 실행 기록(run.log, traces/, 채점 결과)
live/   --agent live(실제 언어 모델 Qwen3 8B)의 Colab 실행 기록과 무엇을 고쳤는지
```

## AI 활용
참가자가 미리 적어 둔 정보와 기준을 바탕으로 AI(Claude Opus 5.5)가 조사·기획·코드·데이터·문서를 만들었다. 도우미 AI 가운데 Codex(OpenAI)는 `agent/graph.py`를 최신 Deep Agents API와 대조해 고칠 점을 냈고, 로컬 Qwen은 기획과 영상 내레이션을 검토했다. `--agent live` 실행에서 알림을 판단한 모델은 Google Colab에서 Ollama로 띄운 Qwen3 8B다. 화면은 실행 결과를 코드로 그린 것이다.

## 라이선스
MIT
