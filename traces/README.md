# 실행 기록 색인

`python3 run.py`가 프로필마다 알림 28건과 사람 결정(U1~U3)을 하나씩 기록한다. 파일 한 줄이 run 하나다
(`run_id`, `parent_run_id`, `name`, `run_type`, `inputs`, `outputs`, `ts`, `mode`). LangSmith의 실행 계층을 참고해 주요 필드만 남긴 자체 기록이다(LangSmith로 보낸 기록은 아니다).
`mode`가 `rules`면 규칙 대역 모델 재생, `replay`·`live`면 Deep Agents 그래프에서 실제로 일어난 호출이다.

| 기록 | 무슨 장면 | 볼 곳 |
|---|---|---|
| `P0/E03.jsonl` | 나섬 · 새 일정 → 체크표에 학예회·흰 티 추가 | `decide`, `update_board` |
| `P0/E06.jsonl` | 나섬 · 신청서 초안 → `submit_form` 승인 요청(interrupt) | `draft_message`, `submit_form`의 `interrupt` |
| `P0/E04.jsonl` | 조용 · 중복 — 문지기가 모델 호출 전에 거름 | `gatekeeper` 출력 `dup_of: E03` |
| `P0/E20.jsonl` | 조용 · 이미 해결 — 흰 티는 체크표에 있고 배송 완료 | `decide.reason` |
| `P0/E14.jsonl` | 나섬 · 정정 — 장소·시각 변경, 옛 공지(E03)도 근거로 | `evidence` 3줄, `update_board` |
| `P0/E18.jsonl` | 나섬 · 상태 반전 — 대기 중 초안 폐기 | `cancel_draft` |
| `P0/U3.jsonl` | 사람의 거절 → `/memories/`에 저장 | `Command.resume`, `remember` |
| `P0/E26.jsonl` | 조용 · 거절 기억 — 같은 요청을 다시 묻지 않음 | `read_file /memories/decisions.md` |
| `P1/E11.jsonl` | 개인화 · 알레르기 없음 → 같은 알림에 조용 (`P0/E11.jsonl`과 비교) | `decide.decision` |

장부 전체는 `runs/P*/ledger.jsonl`, 채점은 `runs/score.json`.
