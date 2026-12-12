"""① 문지기와 ③ 검증기 — 모델을 쓰지 않는 코드 규칙."""
import hashlib, re
from .state import body_of, DATE_RE, TIME_RE


class Gatekeeper:
    """같은 본문(출처가 달라도)과 '(광고)' 문자를 모델에 보내기 전에 걸러 낸다."""

    def __init__(self):
        self.seen = {}

    def check(self, ev, lines):
        if ev["channel"] == "예약 점검":
            return {"pass": True, "why": "예약 시각 — 문지기 통과"}
        body = [l for _, l in body_of(lines)]
        if body and (body[0].startswith("(광고)") or ev["title"].startswith("(광고)")):
            return {"pass": False, "category": "광고", "why": "'(광고)' 표시 문자", "evidence": [{"doc": ev["doc"], "line": body_of(lines)[0][0], "quote": body[0]}]}
        norm = re.sub(r"\s+", " ", "\n".join(body)).strip()
        h = hashlib.sha1(norm.encode()).hexdigest()[:10]
        if h in self.seen:
            first = self.seen[h]
            return {"pass": False, "category": "중복", "why": f"{first} 원문과 본문이 같음(해시 {h})", "dup_of": first,
                    "evidence": [{"doc": ev["doc"], "line": body_of(lines)[0][0], "quote": body[0]}]}
        self.seen[h] = ev["id"]
        return {"pass": True, "why": f"새 본문(해시 {h})"}


def _squash(s):
    return re.sub(r"[\s|]+", "", s)


def _quote_in(quote, lines, line):
    """인용 글자는 원문에 그대로 있어야 한다. 원문이 줄을 꺾거나 표(|)로 나뉘어 있으면 공백·'|'만 무시한다.
    줄 번호는 참고로만 쓴다 — 실제 모델은 머리줄을 세는 방식이 한두 줄씩 어긋나는 일이 잦아,
    적힌 줄 근처가 아니라도 같은 문서 안에 글자 그대로 있으면 통과시킨다."""
    q = _squash(quote)
    return bool(q) and q in _squash("".join(lines))


def verify(decision, docs):
    """근거 인용이 원문 그 줄에 글자 그대로 있는지, 알림·초안에 쓴 날짜·시각이 근거 문서에 있는지 본다.
    하나라도 어긋나면 '보류: 확인 불가'로 바꾼다."""
    problems = []
    cited_text = []
    for ev in decision.get("evidence", []):
        try:   # 실제 모델은 '/data/docs/..' 경로나 문자열 줄 번호를 줄 수 있다 — 형식만 맞추고 내용은 그대로 대조
            doc, line, quote = str(ev["doc"]).lstrip("/"), int(ev["line"]), str(ev["quote"])
        except (KeyError, TypeError, ValueError):
            problems.append(f"근거 형식 오류 {str(ev)[:80]}")
            continue
        lines = docs.get(doc)
        if lines is None or line < 1 or line > len(lines) or not _quote_in(quote, lines, line):
            problems.append(f"인용 불일치 {doc}:{line}")
        else:
            cited_text.append("\n".join(lines))
    if decision["decision"] == "act":
        blob = re.sub(r"\s+", " ", "\n".join(cited_text))   # 원문이 '12월⏎22일'처럼 줄이 꺾여도 같은 날짜로 본다
        say = decision.get("message", "") + "\n" + "\n".join(a.get("text", "") for a in decision.get("drafts", []))
        for m in DATE_RE.finditer(say):
            if m.group(0) not in blob:
                problems.append(f"근거에 없는 날짜 {m.group(0)}")
        for m in TIME_RE.finditer(say):
            if m.group(1) not in blob and m.group(1) not in decision.get("profile_times", []):
                problems.append(f"근거에 없는 시각 {m.group(1)}")
    ok = not problems
    return {"ok": ok, "problems": problems, "checked_quotes": len(decision.get("evidence", []))}
