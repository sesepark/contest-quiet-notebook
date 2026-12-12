"""정민 씨의 상태(가방 체크표·할 일·초안·기억)와 그것을 바꾸는 도구.

표준 라이브러리만 쓴다. 재생 모드와 Deep Agents 모드가 같은 함수를 부른다.
- 내부 도구(승인 불필요): update_board, draft_message, remember
- 외부 도구(승인 필요): submit_form, send_message  → outbox에만 기록한다(실제로 보내지 않는다)
"""
import json, os, re

HEADER_LINES = 3  # 제목, 보낸 곳, 받은 시각


def read_doc(root, path):
    with open(os.path.join(root, path), encoding="utf-8") as f:
        return f.read().rstrip("\n").split("\n")


def body_of(lines):
    """머리글과 '덧붙인 말'을 뺀 본문(줄 번호는 1부터)."""
    out = []
    for i, l in enumerate(lines, 1):
        if i <= HEADER_LINES or l.startswith("덧붙인 말:"):
            continue
        out.append((i, l))
    return out


class State:
    def __init__(self):
        self.board = {"events": {}, "items": {}, "tasks": {}, "classes": {}, "lunch": {}}
        self.memory = []      # /memories/ 에 남는 사용자 결정
        self.drafts = {}      # 초안 id → 초안
        self.outbox = []      # 승인 후 실제로 '나간' 것(시연에서는 기록만)
        self.log = []         # 이번 이벤트에서 부른 도구 (trace용)

    # ---- 내부 도구 ----
    def update_board(self, section, key, value, src, note=""):
        old = self.board[section].get(key)
        hist = []
        if isinstance(old, dict) and isinstance(value, dict):
            hist = list(old.get("history", []))
            for f, v in value.items():
                if f != "history" and f in old and old[f] != v and f not in ("status", "src"):
                    hist.append({"field": f, "old": old[f], "new": v, "src": src})
            merged = {**old, **value, "history": hist}
        else:
            merged = value
        self.board[section][key] = merged
        self.log.append({"tool": "update_board", "args": {"section": section, "key": key, "value": value, "src": src, "note": note}})
        return merged

    def draft_message(self, draft_id, kind, to, text, src, evidence):
        d = {"id": draft_id, "kind": kind, "to": to, "text": text, "src": src, "evidence": evidence, "status": "승인 대기"}
        self.drafts[draft_id] = d
        self.log.append({"tool": "draft_message", "args": {"id": draft_id, "kind": kind, "to": to, "text": text}})
        return d

    def remember(self, key, value, src):
        self.memory.append({"key": key, "value": value, "src": src})
        self.log.append({"tool": "remember", "args": {"key": key, "value": value, "src": src}})

    def recall(self, key):
        self.log.append({"tool": "read_file", "args": {"path": "/memories/decisions.md", "looking_for": key}})
        return [m for m in self.memory if m["key"] == key]

    # ---- 외부 도구: 승인 요청 → 사람 결정 → 실행 ----
    def request_approval(self, draft_id, tool):
        self.drafts[draft_id]["approval_tool"] = tool
        self.log.append({"tool": tool, "args": {"draft": draft_id}, "interrupt": "승인 요청(approve/edit/reject)"})

    def resolve(self, decision):
        d = self.drafts.get(decision["for_draft"])
        if not d or d["status"] != "승인 대기":
            return {"applied": False, "why": "기다리는 초안이 없음"}
        t = decision["type"]
        tool = d.get("approval_tool", "send_message")   # 실제 모델이 승인 요청 없이 초안만 남긴 경우
        if t in ("approve", "edit"):
            if t == "edit":
                d["original_text"] = d["text"]
                d["text"] = decision["edited_text"]
            d["status"] = "수정 후 승인" if t == "edit" else "승인"
            self.outbox.append({"tool": tool, "draft": d["id"], "to": d["to"], "text": d["text"],
                                "decided_by": decision["id"], "sent": "시연: 실제로 보내지 않고 기록만"})
            self.log.append({"tool": tool, "args": {"draft": d["id"]}, "result": "실행(outbox 기록)"})
        else:
            d["status"] = "거절"
            d["reject_note"] = decision.get("note", "")
            self.log.append({"tool": tool, "args": {"draft": d["id"]}, "result": "거절 — 보내지 않음"})
        return {"applied": True, "status": d["status"]}

    def cancel_draft(self, draft_id, src):
        d = self.drafts[draft_id]
        d["status"] = "폐기(상태 반전)"
        d["cancelled_by"] = src
        self.log.append({"tool": "cancel_draft", "args": {"draft": draft_id, "src": src}})

    def snapshot(self):
        return json.loads(json.dumps({"board": self.board, "memory": self.memory, "drafts": self.drafts,
                                      "outbox": self.outbox}, ensure_ascii=False))


DATE_RE = re.compile(r"(\d{1,2})월 (\d{1,2})일")
TIME_RE = re.compile(r"\b(\d{1,2}:\d{2})\b")
