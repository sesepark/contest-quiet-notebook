#!/usr/bin/env python3
"""runs/*/ledger.jsonl을 data/answer_key.json(코드보다 먼저 쓴 정답표)과 맞혀 본다."""
import json, os
ROOT = os.path.dirname(os.path.abspath(__file__))


def main(quiet=True, data="data", mode="rules"):
    key = json.load(open(os.path.join(ROOT, data, "answer_key.json"), encoding="utf-8"))
    base = os.path.join(ROOT, "runs") if data == "data" else os.path.join(ROOT, "runs", data)
    sub = (lambda pid: pid) if data == "data" else (lambda pid: f"{pid}-{mode}")
    report = {}
    for pid in ["P0", "P1", "P2", "P3"]:
        path = os.path.join(base, sub(pid), "ledger.jsonl")
        if not os.path.exists(path):
            continue
        rows = [json.loads(l) for l in open(path, encoding="utf-8") if '"kind": "event"' in l]
        exp = {k: v["expect"] for k, v in key["P0"].items() if not k.startswith("_")}
        exp.update({k: v for k, v in key.get(pid, {}).items() if not k.startswith("_")} if pid != "P0" else {})
        wrong = [f"{r['id']}(정답 {exp[r['id']]}, 결과 {r['decision']})" for r in rows if exp[r["id"]] != r["decision"]]
        summ = json.load(open(os.path.join(base, sub(pid), "summary.json"), encoding="utf-8"))
        rings_ok = key.get(pid, {}).get("_rings") if (pid != "P0" or data != "data") else None
        report[pid] = {"match": len(rows) - len(wrong), "total": len(rows), "wrong": wrong,
                       "rings": summ["rings"], "rings_expected": rings_ok or summ["act"]}
        if not quiet:
            print(f"채점 {(data + ' ') if data != 'data' else ''}{pid}{'(' + mode + ')' if data != 'data' else ''}: 정답표와 {len(rows) - len(wrong)}/{len(rows)} 일치" + (f" — 틀림: {', '.join(wrong)}" if wrong else "")
                  + f" · 울림 {summ['rings']}번(정답 {rings_ok or summ['act']}번)")
    json.dump(report, open(os.path.join(base, "score.json" if data == "data" else f"score-{mode}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return report


if __name__ == "__main__":
    import sys
    main(quiet=False, data=sys.argv[1] if len(sys.argv) > 1 else "data", mode=sys.argv[2] if len(sys.argv) > 2 else "rules")
