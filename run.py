#!/usr/bin/env python3
"""조용한 알림장 — 가상 한 주(알림 28건)를 다시 튼다.

  python3 run.py                     # 설치·키 없이: 표준 라이브러리 재생(규칙 대역 모델), 프로필 P0~P3 모두
  python3 run.py --profile P1        # 프로필 하나만
  python3 run.py --agent replay      # pip install -r requirements.txt 뒤: 실제 create_deep_agent 그래프 + 대역 모델(키 없음)
  MODEL=anthropic:claude-sonnet-4-5 python3 run.py --agent live   # 실제 모델 (+LANGSMITH_API_KEY 있으면 LangSmith trace)
  python3 run.py --ask               # 승인 요청이 오면 터미널에서 직접 승인/수정/거절
  python3 run.py --data data-new     # 규칙을 다 만든 뒤에 쓴 새 양식 알림 12건(표·PDF 줄바꿈·단톡 내보내기·이모지·알레르기 번호)
  MODEL=ollama:qwen3:8b python3 run.py --agent live --data data-new   # 같은 12건을 실제 언어 모델로
"""
import argparse, datetime as dt, json, os, shutil, sys, uuid

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from agent.state import State, read_doc            # noqa: E402
from agent.gate import Gatekeeper, verify          # noqa: E402
from agent import offline_brain                    # noqa: E402

GRAY, RED, BLUE, BOLD, END = "\033[90m", "\033[31m", "\033[34m", "\033[1m", "\033[0m"


def load(data="data"):
    evs = [json.loads(l) for l in open(os.path.join(ROOT, data, "events/week.jsonl"), encoding="utf-8")]
    decs = [json.loads(l) for l in open(os.path.join(ROOT, data, "decisions.jsonl"), encoding="utf-8") if l.strip()]
    docs = {e["doc"]: read_doc(ROOT, e["doc"]) for e in evs}
    return evs, decs, docs


def apply_actions(st, dec, ev):
    for name, a in dec["actions"]:
        try:
            _apply(st, dec, ev, name, a)
        except Exception as e:   # 실제 모델이 낸 도구 인자가 체크표 형식과 다르면 그 도구만 건너뛰고 기록한다
            st.log.append({"tool": name, "args": a, "skipped": f"{type(e).__name__}: {e}"[:200]})


def _apply(st, dec, ev, name, a):
    if True:
        if name == "update_board":
            st.update_board(a["section"], a["key"], a["value"], ev["id"])
        elif name == "draft_message":
            st.draft_message(a["id"], a["kind"], a["to"], a["text"], ev["doc"], dec["evidence"])
        elif name == "request_approval":
            st.request_approval(a["id"], a["tool"])
        elif name == "cancel_draft":
            st.cancel_draft(a["id"], ev["id"])


def ring_time(dec, ev, prof):
    if dec["decision"] != "act":
        return None
    t = dt.datetime.fromisoformat(ev["ts"])
    n = prof["notify"]
    if n["mode"] == "immediate":
        return ev["ts"]
    rel = dec.get("relevant_date")
    try:
        rel = dt.date.fromisoformat(str(rel)[:10]) if rel else None
    except ValueError:
        rel = None
    if rel and rel <= t.date() + dt.timedelta(days=1):
        return ev["ts"]          # 오늘·내일 일은 바로
    batch = t.replace(hour=20, minute=0)
    return batch.isoformat(timespec="minutes") if t < batch else ev["ts"]


class Tracer:
    """LangSmith의 실행 계층(run_id·parent_run_id·run_type·inputs·outputs)을 참고해 주요 필드만 남기는 자체 JSONL 기록.
    LangSmith로 보내는 것이 아니다. 문지기·검증기 같은 바깥 코드의 기록도 같은 파일에 섞인다."""

    def __init__(self, path, mode):
        self.path, self.rows, self.mode = path, [], mode

    def add(self, name, run_type, inputs, outputs, parent=None, ts=None):
        rid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{self.path}/{len(self.rows)}/{name}"))
        self.rows.append({"run_id": rid, "parent_run_id": parent, "name": name, "run_type": run_type,
                          "inputs": inputs, "outputs": outputs, "ts": ts, "mode": self.mode})
        return rid

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as f:
            for r in self.rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")


def run_dir(kind, pid, data="data", agent_mode="rules"):
    """기본 한 주는 runs/P0처럼, 새 양식 데이터(--data data-new)는 runs/data-new/P0-live처럼 따로 둔다."""
    return os.path.join(ROOT, kind, pid) if data == "data" else os.path.join(ROOT, kind, data, f"{pid}-{agent_mode}")


def run_profile(pid, agent_mode="rules", ask=False, quiet_print=False, trace=True, data="data"):
    evs, decs, docs = load(data)
    prof = json.load(open(os.path.join(ROOT, f"data/profiles/{pid}.json"), encoding="utf-8"))
    out = run_dir("runs", pid, data, agent_mode)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(os.path.join(out, "drafts"))
    st, gate, ledger = State(), Gatekeeper(), []
    brain, agent_obj = offline_brain.decide, None
    if agent_mode in ("replay", "live"):
        from agent.graph import DeepAgentBrain     # pip install -r requirements.txt 필요
        agent_obj = DeepAgentBrain(mode=agent_mode, root=ROOT, profile=prof)
        brain = agent_obj.decide
    timeline = sorted([("E", e["ts"], e) for e in evs] + [("U", d["ts"], d) for d in decs], key=lambda x: (x[1], x[0]))
    p = (lambda *a: None) if quiet_print else print
    p(f"\n{BOLD}▶ 프로필 {pid}: {prof['changed']}{END}  (판단: {'규칙 대역 모델' if agent_mode == 'rules' else 'Deep Agents ' + agent_mode})")
    for kind, ts, item in timeline:
        st.log = []
        tr = Tracer(os.path.join(run_dir("traces", pid, data, agent_mode), f"{item['id']}.jsonl"), agent_mode)
        if kind == "U":
            d = dict(item, for_draft="D-" + item["for"])
            if ask and d["for_draft"] in st.drafts and st.drafts[d["for_draft"]]["status"] == "승인 대기":
                d = ask_user(st.drafts[d["for_draft"]], d)
            res = st.resolve(d)
            graph_rows = agent_obj.resume(d["for_draft"], d["type"], d.get("edited_text"), d.get("note")) if agent_obj and res["applied"] else None
            if d["type"] == "reject" and res["applied"]:
                st.remember(d.get("remember_key", d["for"]), d.get("note", ""), d["id"])   # 거절 이유를 /memories/에
            row = {"id": d["id"], "ts": ts, "kind": "user", "decision_type": d["type"], "for": d["for"],
                   "result": res, "tools": st.log}
            ledger.append(row)
            root = tr.add("human_decision", "chain", {"Command.resume": {"decisions": [{"type": d["type"], **({"edited_text": d["edited_text"]} if d.get("edited_text") else {}), **({"message": d["note"]} if d.get("note") else {})}]}}, res, ts=ts)
            for t in st.log:
                tr.add(t["tool"], "tool", t["args"], {k: v for k, v in t.items() if k not in ("tool", "args")}, root, ts)
            for gr in graph_rows or []:
                tr.add(gr["name"], gr["run_type"], gr["inputs"], gr["outputs"], root, ts)
            trace and res["applied"] and tr.save()
            mark = {"approve": "승인", "edit": "수정 후 승인", "reject": "거절"}[d["type"]]
            p(f"  {ts[5:16].replace('T', ' ')}  {BLUE}{d['id']} 정민 씨 {mark}{END} → {d['for']} 초안 {res.get('status', res.get('why'))}")
            continue
        ev, lines = item, docs[item["doc"]]
        root = tr.add("quiet_notebook.handle_event", "chain", {"event": ev}, None, ts=ts)
        g = gate.check(ev, lines)
        tr.add("gatekeeper", "tool", {"doc": ev["doc"]}, g, root, ts)
        if not g["pass"]:
            dec = {"event": ev["id"], "decision": "quiet", "category": g["category"], "reason": g["why"],
                   "evidence": g["evidence"], "message": "", "actions": [], "drafts": [], "by": "gatekeeper"}
        else:
            agent_id = tr.add("deep_agent" if agent_mode != "rules" else "offline_brain(규칙 대역 모델)", "chain", {"messages": [{"role": "user", "content": f"새 이벤트 {ev['id']} ({ev['channel']}) — {ev['doc']}"}]}, None, root, ts)
            dec = brain(ev, lines, st, prof, docs)
            if dec.get("graph_trace"):      # Deep Agents 그래프에서 실제로 일어난 모델·도구 호출
                for gr in dec["graph_trace"]:
                    tr.add(gr["name"], gr["run_type"], gr["inputs"], gr["outputs"], agent_id, ts)
            else:                           # 규칙 대역 모델: 같은 단계를 같은 이름으로 남긴다
                tr.add("write_todos", "tool", {"todos": dec.get("todos", [])}, "ok", agent_id, ts)
                for r in dec.get("reads", []):
                    tr.add("read_file", "tool", {"file_path": r}, (docs.get(r) if r in docs else "(상태 파일 읽음)"), agent_id, ts)
                tr.add("decide", "tool", {k: dec[k] for k in ("decision", "category", "reason", "evidence", "message")}, "기록함", agent_id, ts)
            dec["by"] = "deep_agent" if agent_mode != "rules" else "rules"
        v = verify(dec, docs)
        tr.add("verifier", "tool", {"decision": dec["decision"], "evidence": dec["evidence"]}, v, root, ts)
        if not v["ok"]:
            dec.update(decision="hold", category="보류: 확인 불가", reason="; ".join(v["problems"]), actions=[], message="")
        apply_actions(st, dec, ev)
        if agent_obj:   # 상태 반전으로 버린 초안은 멈춰 있던 그래프 thread도 거절로 닫는다
            for name, a in dec["actions"]:
                if name == "cancel_draft":
                    agent_obj.resume(a["id"], "reject", note=f"{ev['id']}에서 상태가 뒤집혀 폐기")
        for t in st.log:
            tr.add(t["tool"], "tool", t["args"], {k: v2 for k, v2 in t.items() if k not in ("tool", "args")}, root, ts)
        ring = ring_time(dec, ev, prof)
        row = {"id": ev["id"], "ts": ts, "kind": "event", "channel": ev["channel"], "sender": ev["sender"], "title": ev["title"],
               "doc": ev["doc"], "gate": g["why"] if g["pass"] else "걸러냄: " + g["category"], "decision": dec["decision"],
               "category": dec["category"], "reason": dec["reason"], "evidence": dec["evidence"], "message": dec.get("message", ""),
               "drafts": [x["id"] for x in dec.get("drafts", [])], "verifier": v, "ring": ring, "by": dec["by"], "tools": st.log}
        ledger.append(row)
        tr.rows[0]["outputs"] = {"decision": dec["decision"], "reason": dec["reason"], "ring": ring}
        trace and tr.save()
        if dec["decision"] == "act":
            p(f"  {ts[5:16].replace('T', ' ')}  {RED}{BOLD}나섬{END} {ev['id']} {ev['title']}  → {dec['message']}")
        else:
            p(f"  {GRAY}{ts[5:16].replace('T', ' ')}  조용 {ev['id']} {ev['title']} — {dec['category']}: {dec['reason']}{END}")
    # 저장
    with open(os.path.join(out, "ledger.jsonl"), "w", encoding="utf-8") as f:
        for r in ledger:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    snap = st.snapshot()
    json.dump(snap, open(os.path.join(out, "state.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for d in st.drafts.values():
        open(os.path.join(out, "drafts", f"{d['id']}.md"), "w", encoding="utf-8").write(
            f"# {d['kind']} → {d['to']}\n상태: {d['status']}\n근거: " + ", ".join(f"{e['doc']}:{e['line']}" for e in d["evidence"]) + "\n\n" + d["text"] + "\n")
    open(os.path.join(out, "가방체크표.md"), "w", encoding="utf-8").write(safe_board(st, evs))
    ev_rows = [r for r in ledger if r["kind"] == "event"]
    summary = {"profile": pid, "changed": prof["changed"], "events": len(ev_rows),
               "act": sum(r["decision"] == "act" for r in ev_rows), "quiet": sum(r["decision"] == "quiet" for r in ev_rows),
               "hold": sum(r["decision"] == "hold" for r in ev_rows), "rings": len({r["ring"] for r in ev_rows if r["ring"]}),
               "approval_requests": sum(1 for d in st.drafts.values()),
               "draft_status": {d["id"]: d["status"] for d in st.drafts.values()}, "mode": agent_mode, "data": data}
    json.dump(summary, open(os.path.join(out, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    p(f"{BOLD}  = 알림 {summary['events']}건: 나섬 {summary['act']} · 조용 {summary['quiet']} · 보류 {summary['hold']} · 울림 {summary['rings']}번{END}")
    return summary


def safe_board(st, evs):
    try:
        return render_board(st, evs)
    except Exception:   # 실제 모델이 다른 모양으로 채운 체크표는 그대로 보여 준다
        return "# 체크표(원자료)\n\n```json\n" + json.dumps(st.board, ensure_ascii=False, indent=1) + "\n```\n"


def render_board(st, evs):
    b = st.board
    L = [f"# 하윤이 가방 체크표 ({evs[0]['ts'][:10]} ~ {evs[-1]['ts'][:10]})", "", "| 날짜 | 무엇 | 내용 | 상태 | 근거 |", "|---|---|---|---|---|"]
    for k, e in sorted(b["events"].items(), key=lambda x: x[1]["date"]):
        det = f"{e['time']} {e['place']}"
        for h in e.get("history", []):
            det = det.replace(h["new"], f"~~{h['old']}~~ → {h['new']}")
        L.append(f"| {e['date'][5:]} | {k} | {det} | 정정 반영 | {e['src'][10:13]} |" if e.get("history") else f"| {e['date'][5:]} | {k} | {det} | 확정 | {e['src'][10:13]} |")
    for n, it in b["items"].items():
        L.append(f"| {it['date'][5:]} | 준비물 | {n} | {'✓ ' if it['status'] == '준비됨' else '□ '}{it['status']} | {it['src'][10:13]} |")
    for k, t in b["tasks"].items():
        L.append(f"| {t['due'][5:]}까지 | 제출 | {k} | {'✓ ' if t['status'] == '접수 완료' else ''}{t['status']} | {t['src'][10:13]} |")
    for k, c in b["classes"].items():
        L.append(f"| {k.split()[1][5:]} | 학원 | {k.split()[0]} {c.get('time', '')} | {'~~휴원~~ → 정상 수업' if c['status'] == '정상 수업' else c['status']} | {c['src'][10:13]} |")
    for d, l in b["lunch"].items():
        memo = st.drafts.get("D-" + l["src"][10:13])
        L.append(f"| {d[5:]} | 급식 | 후식 ~~{l['이전']}~~ → {l['후식']} | {'담임 메모 ' + memo['status'] if memo else '변경(알레르기 무관)'} | {l['src'][10:13]} |")
    L += ["", "## 기억(/memories/)"] + [f"- {m['key']}: {m['value']} ({m['src']})" for m in st.memory]
    return "\n".join(L) + "\n"


def ask_user(draft, default):
    print(f"\n{BOLD}승인 요청{END} {draft['id']} → {draft['to']}\n{draft['text']}\n[a]승인 [e]수정 [r]거절 (엔터 = 기록된 결정 '{default['type']}')")
    c = input("> ").strip().lower()
    if c == "a":
        return dict(default, type="approve")
    if c == "e":
        return dict(default, type="edit", edited_text=input("고친 글: "))
    if c == "r":
        return dict(default, type="reject", note=input("이유(기억에 남음): "))
    return default


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", choices=["P0", "P1", "P2", "P3"])
    ap.add_argument("--agent", choices=["rules", "replay", "live"], default="rules")
    ap.add_argument("--ask", action="store_true")
    ap.add_argument("--data", default="data", help="알림 묶음 폴더. data-new = 규칙을 만든 뒤에 쓴 새 양식 12건(P0만)")
    a = ap.parse_args()
    pids = [a.profile] if a.profile else (["P0"] if a.data != "data" else ["P0", "P1", "P2", "P3"])
    for pid in pids:
        shutil.rmtree(run_dir("traces", pid, a.data, a.agent), ignore_errors=True)
    res = [run_profile(pid, a.agent, a.ask, data=a.data) for pid in pids]
    import score, export_web
    score.main(quiet=False, data=a.data, mode=a.agent)
    if a.data == "data":
        export_web.main()
