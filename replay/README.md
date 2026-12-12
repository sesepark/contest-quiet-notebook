# --agent replay 실행 기록 (Colab, 2026-12-11)

실제 `create_deep_agent` 그래프(deepagents 0.7.49, langgraph 1.3.2, Python 3.13, CPU)에 키 없는 결정적 채팅 모델을 끼워
`python run.py --agent replay --profile P0~P3`을 차례로 돌리고 `python score.py`로 채점한 결과다.

| 프로필 | 바꾼 것 | 정답표 일치 | 울림 |
|---|---|---|---|
| P0 | 기본 | 28/28 | 8번 |
| P1 | 아이 알레르기: 우유 → 없음 | 28/28 | 7번 |
| P2 | 목요일 근무: 사무실 → 재택 | 28/28 | 6번 |
| P3 | 알림 방식: 즉시 → 저녁 8시 묶음 | 28/28 | 5번 |

- `run.log`: 설치·네 번의 실행·채점의 전체 콘솔 출력(색 코드만 지움). 네 프로필의 28건 판단 줄과 채점 결과가 모두 들어 있다.
- `steps.json`: 명령별 종료 코드와 걸린 시간. `pip-freeze.txt`: 설치된 패키지 판.
- `P*_summary.json`, `P*_ledger.jsonl`, `P*_state.json`: 실행 결과 사본.
- `traces/trace_<프로필>_<알림>.jsonl`: 그래프 안에서 일어난 호출(write_todos, read_file, update_board, draft_message, decide, 승인 대기)을 LangSmith의 실행 계층을 참고한 자체 JSONL로 남긴 것(LangSmith로 보낸 기록은 아니다).

판단을 낸 것은 실제 언어 모델이 아니라 규칙 대역 모델이다(`agent/offline_brain.py`).
Colab에서 결과를 내려받을 때 압축 풀기가 중간에 실패해 일부 사본 파일(P0 장부, P2 요약 등)과 trace 몇 개가 빠졌다.
빠진 프로필의 결과도 `run.log`에서 확인할 수 있다.
