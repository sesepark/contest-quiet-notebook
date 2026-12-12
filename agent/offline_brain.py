"""② 판단 — 키 없이 돌 때 모델 자리를 대신하는 '규칙 대역 모델'.

실제 모델(--agent live)이 받는 것과 같은 재료(원문 줄, 가방 체크표, /memories/, 프로필)만 보고
decide 도구에 넘길 인자(나섬/조용, 이유, 근거 줄, 할 도구 목록)를 만든다.
정답표(data/answer_key.json)는 읽지 않는다 — 채점은 score.py가 따로 한다.
"""
import datetime as dt
import re
from .state import body_of, DATE_RE

WEEK = "월화수목금토일"
ALLERGEN_WORDS = {"우유": ["우유", "치즈", "요거트", "요구르트", "크림"]}


def ro(word):
    """조사 '로/으로': 받침(ㄹ 제외)이 있으면 '으로'. 숫자는 읽는 소리로(0 영·3 삼·6 육 → 으로)."""
    c = str(word)[-1:]
    if "가" <= c <= "힣":
        j = (ord(c) - 0xAC00) % 28
        return "으로" if j not in (0, 8) else "로"
    return "으로" if c in "036" else "로"


def to_date(m, base_year=2026):
    mo, d = int(m.group(1)), int(m.group(2))
    return dt.date(base_year + (1 if mo < 6 else 0), mo, d)


def line_with(lines, word):
    for i, l in body_of(lines):
        if word in l:
            return i, l
    return None, None


def ev_quote(doc, lines, word):
    i, l = line_with(lines, word)
    return {"doc": doc, "line": i, "quote": l} if i else None


def field(lines, name):
    i, l = line_with(lines, name + ":")
    return (i, l.split(":", 1)[1].strip()) if i else (None, None)


def base_title(t):
    return re.sub(r"^\[[^\]]+\]\s*", "", t)


def decide(ev, lines, st, prof, docs):
    doc, now = ev["doc"], dt.datetime.fromisoformat(ev["ts"])
    body = "\n".join(l for _, l in body_of(lines))
    reads = [doc, "/state/board.json"]
    out = {"event": ev["id"], "decision": "quiet", "category": "", "reason": "", "evidence": [], "message": "",
           "actions": [], "drafts": [], "relevant_date": None, "reads": reads, "profile_times": [],
           "todos": ["원문 읽기", "체크표·기억과 대조", "나설지 판단", "필요하면 표·초안 갱신", "밖으로 나가는 일은 승인 요청"]}
    child = prof["child"]

    def quiet(cat, why, *evs):
        out.update(decision="quiet", category=cat, reason=why, evidence=[e for e in evs if e])
        return out

    def act(cat, why, msg, *evs):
        out.update(decision="act", category=cat, reason=why, message=msg, evidence=[e for e in evs if e])
        return out

    # 예약 점검 ------------------------------------------------------------
    if ev["channel"] == "예약 점검":
        if now.hour < 12:  # 당일 아침: 오늘 일정 중 처음 공지와 달라진 것
            today = now.date().isoformat()
            for k, e in st.board["events"].items():
                if e.get("date") == today and e.get("history"):
                    src = e["src"]
                    evs = [ev_quote(src, docs[src], "일시:"), ev_quote(src, docs[src], "장소:"), ev_quote(src, docs[src], "준비물:")]
                    out["relevant_date"] = today
                    out["actions"].append(("update_board", {"section": "events", "key": k, "value": {"morning_note": True}}))
                    return act("당일 아침 변경 일정", f"오늘 '{k}'는 처음 공지와 {', '.join(h['field'] for h in e['history'])}이 다르다({src} 정정)",
                               f"오늘 {k} {e['time']} {e['place']}로 바뀌었어요. {', '.join(e['items'])} 챙기기.", *evs)
            return quiet("변화 없음", "오늘 일정 중 처음 공지와 달라진 것이 없다")
        tomorrow = (now.date() + dt.timedelta(days=1)).isoformat()
        missing = [n for n, it in st.board["items"].items() if it.get("date") == tomorrow and it["status"] != "준비됨"]
        open_tasks = [k for k, t in st.board["tasks"].items() if t.get("due") == tomorrow and t["status"] not in ("제출함", "접수 완료")]
        if missing or open_tasks:
            return act("내일 빠진 준비", "내일 필요한데 아직 안 된 것: " + ", ".join(missing + open_tasks),
                       "내일 필요한 것: " + ", ".join(missing + open_tasks))
        return quiet("변화 없음", f"내일({tomorrow}) 준비물·할 일이 모두 준비됨 — 새로 알릴 것 없음")

    # 정정 -----------------------------------------------------------------
    if "[정정]" in ev["title"] or "바뀌어 다시" in body:
        key = base_title(ev["title"]).replace(" 안내", "")
        old = st.board["events"].get(key)
        if old:
            li, when = field(lines, "일시")
            lp, place = field(lines, "장소")
            m = DATE_RE.search(when)
            new = {"date": to_date(m).isoformat(), "time": re.search(r"\d{1,2}:\d{2}", when).group(0), "place": place}
            diff = [f for f in new if old.get(f) != new[f]]
            if diff:
                out["relevant_date"] = new["date"]
                out["actions"].append(("update_board", {"section": "events", "key": key, "value": {**new, "src": doc}}))
                was = f"{old['place']} {old['time']}"
                return act("정정", f"'{key}' {', '.join(diff)} 변경: {was} → {new['place']} {new['time']}",
                           f"{key}: {was} → {new['place']} {new['time']}{ro(new['time'])} 바뀌었어요. 체크표를 고쳤어요.",
                           {"doc": doc, "line": li, "quote": lines[li - 1]}, {"doc": doc, "line": lp, "quote": lines[lp - 1]},
                           ev_quote(old["src"], docs[old["src"]], "장소:"))
            return quiet("변화 없음", "정정 공지지만 체크표와 같은 내용")

    # 새 행사 --------------------------------------------------------------
    li, when = field(lines, "일시")
    if when and "학년" in ev["title"]:
        grade = re.search(r"(\d)학년", ev["title"])
        if grade and int(grade.group(1)) != child["grade"]:
            return quiet("무관", f"{grade.group(0)} 대상 — {child['name']}이는 {child['grade']}학년", ev_quote(doc, lines, "학년"))
        key = ev["title"].replace(" 안내", "")
        if key in st.board["events"]:
            return quiet("중복", "이미 체크표에 있는 행사")
        m = DATE_RE.search(when)
        lp, place = field(lines, "장소")
        lb, items = field(lines, "준비물")
        info = {"date": to_date(m).isoformat(), "time": re.search(r"\d{1,2}:\d{2}", when).group(0), "place": place,
                "items": [items] if items else [], "src": doc}
        out["relevant_date"] = info["date"]
        out["actions"].append(("update_board", {"section": "events", "key": key, "value": info}))
        if items:
            out["actions"].append(("update_board", {"section": "items", "key": items,
                                                    "value": {"for": key, "date": info["date"], "status": "준비 필요", "src": doc}}))
        d = to_date(m)
        return act("새 일정·준비물", f"체크표에 없던 행사({d.month}/{d.day}) — 준비물 '{items}'",
                   f"{key}: {m.group(0)}({WEEK[d.weekday()]}) {info['time']} {place}. 준비물 {items} — 체크표에 넣었어요.",
                   {"doc": doc, "line": li, "quote": lines[li - 1]}, {"doc": doc, "line": lp, "quote": lines[lp - 1]},
                   {"doc": doc, "line": lb, "quote": lines[lb - 1]} if lb else None)

    # 신청서 ---------------------------------------------------------------
    if "신청 기한" in body:
        la, target = field(lines, "대상")
        ld, due = field(lines, "신청 기한")
        lo, oper = field(lines, "운영")
        g = re.search(r"(\d)~(\d)학년", target or "")
        ok_grade = g and int(g.group(1)) <= child["grade"] <= int(g.group(2))
        ok_house = "맞벌이" in (target or "") and prof["household"]["dual_income"]
        if not (ok_grade and ok_house):
            return quiet("무관", "신청 대상이 아님", {"doc": doc, "line": la, "quote": lines[la - 1]})
        m = DATE_RE.search(due)
        key = base_title(ev["title"]).replace(" 안내", "")
        hours = re.search(r"\d{1,2}:\d{2}~\d{1,2}:\d{2}", oper).group(0)
        text = (f"[{key} 신청서 초안]\n학생 이름: {child['name']}\n학년·반: {child['grade']}학년 {child['class']}반\n"
                f"희망 시간: {hours} (운영 시간 전체 — 부모 모두 출근)\n귀가 방법: 보호자 마중 (확인 필요)\n"
                f"근거: {doc} {la}·{lo}·{ld}행")
        did = f"D-{ev['id']}"
        out["relevant_date"] = to_date(m).isoformat()
        out["actions"] += [("update_board", {"section": "tasks", "key": key, "value": {"due": to_date(m).isoformat(), "status": "초안·승인 대기", "src": doc, "draft": did,
                                                                      "topic": re.search(r"(\S+) 신청", ev["title"]).group(1)}}),
                           ("draft_message", {"id": did, "kind": "신청서", "to": "예시초등학교(e알리미 회신)", "text": text}),
                           ("request_approval", {"id": did, "tool": "submit_form"})]
        out["drafts"].append({"id": did, "text": text})
        d = to_date(m)
        return act("제출 기한·초안", f"맞벌이·{child['grade']}학년이라 대상, 기한 {d.month}/{d.day}",
                   f"돌봄교실 신청 기한이 {m.group(0)}({WEEK[d.weekday()]})이에요. 신청서 초안을 써 뒀어요. 제출할까요?",
                   {"doc": doc, "line": la, "quote": lines[la - 1]}, {"doc": doc, "line": lo, "quote": lines[lo - 1]},
                   {"doc": doc, "line": ld, "quote": lines[ld - 1]})

    # 진행 중인 일에 대한 재안내 · 접수 완료 ---------------------------------
    for key, t in st.board["tasks"].items():
        if t.get("topic") and t["topic"] in body:
            if "접수되었습니다" in body:
                out["actions"].append(("update_board", {"section": "tasks", "key": key, "value": {"status": "접수 완료"}}))
                return quiet("이미 해결", f"이미 제출한 '{key}' 접수 확인 — 체크표에 ✓만", ev_quote(doc, lines, "접수"))
            if t["status"] in ("초안·승인 대기", "제출함"):
                return quiet("이미 진행 중", f"'{key}' 건은 이미 {t['status']} — 다시 재촉하지 않음", ev_quote(doc, lines, "회신"))

    # 학원 휴원 · 정상 수업 ---------------------------------------------------
    for a in prof["activities"]:
        if a["academy"] not in body:
            continue
        m = DATE_RE.search(body)
        d = to_date(m) if m else None
        if "휴원" in body and d and WEEK[d.weekday()] in a["days"]:
            k = f"{a['name']} {d.isoformat()}"
            out["relevant_date"] = d.isoformat()
            out["actions"].append(("update_board", {"section": "classes", "key": k, "value": {"status": "휴원", "time": a["time"], "src": doc}}))
            day = WEEK[d.weekday()]
            if prof["work"].get({"월": "mon", "화": "tue", "수": "wed", "목": "thu", "금": "fri"}[day]) == "office_until_18":
                start = a["time"].split("~")[0]
                out["profile_times"] = [start, "18:00"]
                text = f"어머니, {m.group(0)}({day}) 하윤이 피아노가 쉬어서 {start}~18:00에 봐 주실 수 있을까요?"
                did = f"D-{ev['id']}"
                out["actions"] += [("draft_message", {"id": did, "kind": "문자", "to": "할머니", "text": text}),
                                   ("request_approval", {"id": did, "tool": "send_message"})]
                out["drafts"].append({"id": did, "text": text})
                return act("휴원으로 빈 시간", f"{day}요일은 18:00까지 사무실 근무 — {start}~18:00 하윤이를 볼 사람이 없다",
                           f"{m.group(0)}({day}) 피아노 휴원. {start}~18:00가 비어요. 대안: ① 할머니께 부탁(문자 초안 있음) ② 학교 돌봄 연장 문의.",
                           ev_quote(doc, lines, "휴원"))
            return quiet("빈 시간 없음", f"휴원이지만 {day}요일은 재택이라 돌볼 수 있음 — 체크표의 피아노 칸만 고침", ev_quote(doc, lines, "휴원"))
        if "정상 수업" in body and d:
            k = f"{a['name']} {d.isoformat()}"
            if st.board["classes"].get(k, {}).get("status") == "휴원":
                out["actions"].append(("update_board", {"section": "classes", "key": k, "value": {"status": "정상 수업", "src": doc}}))
                pend = [x for x in st.drafts.values() if x["status"] == "승인 대기" and x["src"] == st.board["classes"][k]["src"]]
                out["relevant_date"] = d.isoformat()
                if pend:
                    for x in pend:
                        out["actions"].append(("cancel_draft", {"id": x["id"]}))
                    return act("휴원 취소(상태 반전)", f"앞서 받은 휴원({st.board['classes'][k]['src'][10:13]})이 뒤집힘 — 대기 중인 초안 {len(pend)}건 폐기",
                               f"{m.group(0)} 피아노는 정상 수업이래요. 할머니께 보낼 문자는 보내지 않고 버렸어요.",
                               ev_quote(doc, lines, "정상 수업"))
                return quiet("이미 해결", "휴원이 취소됐지만 따로 준비한 것이 없어 체크표만 되돌림", ev_quote(doc, lines, "정상 수업"))
        if "등록" in body and "회신" in body:
            mon = re.search(r"(\d{1,2})월 수강", body).group(1)
            mem = st.recall(f"{a['name']} {mon}월 등록")
            reads.append("/memories/decisions.md")
            if mem:
                return quiet("이미 결정(거절 기억)", f"{mon}월 {a['name']} 등록은 '{mem[-1]['value']}'로 이미 결정({mem[-1]['src']}) — 다시 묻지 않음",
                             ev_quote(doc, lines, "등록"))
            text = f"안녕하세요, 하윤이 엄마입니다. {mon}월에도 {'·'.join(a['days'])} {a['time']} 수업 이어서 등록하겠습니다."
            did = f"D-{ev['id']}"
            out["profile_times"] = [a["time"].split("~")[0], a["time"].split("~")[1]]
            out["actions"] += [("draft_message", {"id": did, "kind": "문자", "to": a["academy"], "text": text}),
                               ("request_approval", {"id": did, "tool": "send_message"})]
            out["drafts"].append({"id": did, "text": text})
            m2 = DATE_RE.search(body)
            out["relevant_date"] = to_date(m2).isoformat()
            return act("등록 회신 초안", f"이력: {a['history']} → 같은 조건 회신 초안. 보낼지는 묻는다",
                       f"{a['academy']}에서 {mon}월 등록을 물어요({m2.group(0)}까지). 늘 하던 대로 회신 초안을 써 뒀어요. 보낼까요?",
                       ev_quote(doc, lines, "등록"))

    # 급식 -----------------------------------------------------------------
    if "후식이" in body or "식단" in body:
        words = [w for al in child["allergies"] for w in ALLERGEN_WORDS.get(al, [al])]
        chg = re.search(r"(\d{1,2}월 \d{1,2}일)\((.)\) 후식이 (\S+?)에서 (\S+?)으로 바뀝니다", body)
        if chg:
            hit = [w for w in words if w in chg.group(4) and w not in chg.group(3)]
            dd = to_date(DATE_RE.search(chg.group(1)))
            out["actions"].append(("update_board", {"section": "lunch", "key": dd.isoformat(), "value": {"후식": chg.group(4), "이전": chg.group(3), "src": doc}}))
            if hit:
                text = (f"선생님, 하윤이가 {child['allergies'][0]} 알레르기가 있어 {chg.group(1)}({chg.group(2)}) 후식 {chg.group(4)}은 "
                        f"먹지 않게 부탁드립니다. 하윤 엄마 드림")
                did = f"D-{ev['id']}"
                out["actions"] += [("draft_message", {"id": did, "kind": "알림장 메모", "to": "담임 선생님", "text": text}),
                                   ("request_approval", {"id": did, "tool": "send_message"})]
                out["drafts"].append({"id": did, "text": text})
                out["relevant_date"] = dd.isoformat()
                return act("알레르기 식품", f"바뀐 후식 '{chg.group(4)}'에 알레르기 식품({hit[0]})",
                           f"{chg.group(1)} 후식이 {chg.group(4)}으로 바뀌어요. 하윤이는 {hit[0]} 알레르기라 담임 선생님께 드릴 메모를 써 뒀어요.",
                           ev_quote(doc, lines, "후식이"))
            return quiet("할 일 없음", f"후식 변경({chg.group(4)}) — 알레르기와 무관, 체크표 급식 칸만 고침", ev_quote(doc, lines, "후식이"))
        hits = [l for _, l in body_of(lines) if any(w in l for w in words)]
        if hits:
            return act("알레르기 식품", "식단에 알레르기 식품", "이번 주 식단에 알레르기 식품이 있어요: " + hits[0])
        return quiet("변화 없음", "이번 주 식단에 알레르기 식품 없음 — 체크표 급식 칸만 갱신", ev_quote(doc, lines, "급식"))

    # 배송 ----------------------------------------------------------------
    if "배송 완료" in body:
        for n, it in st.board["items"].items():
            if all(w in body for w in ("흰", "티셔츠")) and "티셔츠" in n:
                out["actions"].append(("update_board", {"section": "items", "key": n, "value": {"status": "준비됨", "src": doc}}))
                return quiet("이미 해결", f"준비물 '{n}' 배송 완료 — 체크표에 ✓만", ev_quote(doc, lines, "배송"))
        return quiet("할 일 없음", "체크표와 관계없는 배송")

    # 반 단톡 · 기타 --------------------------------------------------------
    if any(w in body for w in ("잊지 마", "챙기")):
        for n, it in st.board["items"].items():
            if "티" in body and "티셔츠" in n:
                return quiet("이미 해결", f"'{n}'는 체크표에 있고 상태가 '{it['status']}' — 다시 알릴 것 없음", ev_quote(doc, lines, "잊지"))
    if "회신할 내용은 없습니다" in body:
        return quiet("할 일 없음", "안내만 있고 할 일·기한이 없음", ev_quote(doc, lines, "회신할"))
    grade = re.search(r"(\d)학년", ev["title"] + body)
    if grade and int(grade.group(1)) != child["grade"]:
        return quiet("무관", f"{grade.group(0)} 대상", ev_quote(doc, lines, "학년"))
    return quiet("요청 없는 대화", "정민 씨에게 묻거나 정한 일정이 없는 대화", {"doc": doc, "line": body_of(lines)[0][0], "quote": body_of(lines)[0][1]})
