#!/usr/bin/env python3
"""runs/ 결과를 웹 장부(index.html)가 읽는 runs/web-data.js 하나로 묶는다(로컬 파일만, 네트워크 없음)."""
import json, os
ROOT = os.path.dirname(os.path.abspath(__file__))


def main():
    data = {"profiles": {}, "docs": {}, "events": []}
    for l in open(os.path.join(ROOT, "data/events/week.jsonl"), encoding="utf-8"):
        e = json.loads(l)
        data["events"].append(e)
        data["docs"][e["doc"]] = open(os.path.join(ROOT, e["doc"]), encoding="utf-8").read().rstrip("\n").split("\n")
    for pid in ["P0", "P1", "P2", "P3"]:
        d = os.path.join(ROOT, "runs", pid)
        if not os.path.isdir(d):
            continue
        data["profiles"][pid] = {
            "profile": json.load(open(os.path.join(ROOT, "data/profiles", pid + ".json"), encoding="utf-8")),
            "summary": json.load(open(os.path.join(d, "summary.json"), encoding="utf-8")),
            "state": json.load(open(os.path.join(d, "state.json"), encoding="utf-8")),
            "ledger": [json.loads(x) for x in open(os.path.join(d, "ledger.jsonl"), encoding="utf-8")],
        }
    sp = os.path.join(ROOT, "runs", "score.json")
    data["score"] = json.load(open(sp, encoding="utf-8")) if os.path.exists(sp) else {}
    data["answer_key"] = json.load(open(os.path.join(ROOT, "data/answer_key.json"), encoding="utf-8"))
    with open(os.path.join(ROOT, "runs", "web-data.js"), "w", encoding="utf-8") as f:
        f.write("window.QN = " + json.dumps(data, ensure_ascii=False) + ";\n")


if __name__ == "__main__":
    main()
