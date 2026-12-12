// 조용한 알림장 — 웹 장부. runs/web-data.js(window.QN)만 읽는다.
(function () {
  const D = window.QN;
  const DAY = { "14": "월", "15": "화", "16": "수", "17": "목", "18": "금" };
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const hm = ts => ts.slice(11, 16);
  const dd = ts => ts.slice(8, 10);
  const CAT_ACT = "act";

  function kpiHTML(pid) {
    const s = D.profiles[pid].summary, sc = D.score[pid] || {};
    return [["들어온 알림", s.events + "건"], ["나섬", s.act + "건", "act"], ["조용", s.quiet + "건", "quiet"],
      ["휴대폰이 울린 횟수", s.rings + "번"], ["정답표와 일치", (sc.match ?? "-") + "/" + (sc.total ?? "-")]]
      .map(([k, v, c]) => `<div class="k ${c || ""}"><span>${k}</span><b>${v}</b></div>`).join("");
  }

  function stripHTML(pid) {
    return D.profiles[pid].ledger.filter(r => r.kind === "event").map(r =>
      `<i class="dot ${r.decision}${r.drafts.length ? " ask" : ""}" title="${r.id} ${esc(r.title)}"></i>`).join("");
  }

  function rowHTML(r, sel) {
    if (r.kind === "user") {
      const m = { approve: "승인", edit: "수정 후 승인", reject: "거절" }[r.decision_type];
      return `<div class="row user"><time>${hm(r.ts)}</time><i class="dot user"></i><span class="t">정민 씨 <b>${m}</b> → ${r.for} 초안</span><em class="chip u">${r.id}</em></div>`;
    }
    return `<div class="row ${r.decision}${sel ? " sel" : ""}" data-id="${r.id}"><time>${hm(r.ts)}</time><i class="dot ${r.decision}${r.drafts.length ? " ask" : ""}"></i>` +
      `<span class="t"><small>${esc(r.channel)}</small> ${esc(r.title)}</span><em class="chip">${r.decision === "act" ? "나섬 · " : ""}${esc(r.category)}</em></div>`;
  }

  function timelineHTML(pid, selId) {
    const rows = D.profiles[pid].ledger;
    let out = "", cur = "";
    for (const r of rows) {
      if (dd(r.ts) !== cur) { cur = dd(r.ts); out += `<h3>12월 ${+cur}일 (${DAY[cur]})</h3>`; }
      out += rowHTML(r, r.id === selId);
    }
    return out;
  }

  function docHTML(path, hl) {
    const lines = D.docs[path] || [];
    return `<ol class="doc">` + lines.map((l, i) => `<li class="${hl.includes(i + 1) ? "hl" : ""}${i < 3 ? " head" : ""}"><span>${i + 1}</span>${esc(l)}</li>`).join("") + `</ol>`;
  }

  function detailHTML(pid, id) {
    const r = D.profiles[pid].ledger.find(x => x.id === id);
    if (!r) return "";
    const hl = r.evidence.filter(e => e.doc === r.doc).map(e => e.line);
    const other = r.evidence.filter(e => e.doc !== r.doc);
    const tools = r.tools.map(t => `<li><code>${esc(t.tool)}</code> ${esc(t.args.key || t.args.id || t.args.draft || t.args.path || "")}${t.interrupt ? ` <b class="ask">⏸ ${esc(t.interrupt)}</b>` : ""}${t.result ? " → " + esc(t.result) : ""}</li>`).join("");
    return `<div class="dhead ${r.decision}"><b>${r.decision === "act" ? "나섬" : r.decision === "hold" ? "보류" : "조용"}</b> ${r.id} · ${esc(r.category)}</div>` +
      `<p class="why">${esc(r.reason)}</p>` + (r.message ? `<p class="msg">💬 ${esc(r.message)}</p>` : "") +
      docHTML(r.doc, hl) + (other.length ? `<p class="also">함께 본 근거: ${other.map(e => `${e.doc.slice(10, 13)} ${e.line}행 「${esc(e.quote)}」`).join(", ")}</p>` : "") +
      `<p class="gate">문지기: ${esc(r.gate)} · 검증기: 근거 ${r.verifier.checked_quotes}줄 ${r.verifier.ok ? "확인" : "불일치"}</p>` +
      (tools ? `<ul class="tools">${tools}</ul>` : `<p class="gate">부른 도구 없음 — 아무것도 하지 않음</p>`);
  }

  function boardHTML(pid) {
    const st = D.profiles[pid].state, b = st.board;
    const src = s => s.slice(10, 13);
    let rows = [];
    for (const [k, e] of Object.entries(b.events)) {
      let det = `${e.time} ${e.place}`;
      for (const h of (e.history || [])) det = det.replace(h.new, `<s>${esc(h.old)}</s> → <b>${esc(h.new)}</b>`);
      rows.push([e.date, "행사", k, det, e.history?.length ? "정정 반영" : "확정", src(e.src)]);
    }
    for (const [n, it] of Object.entries(b.items)) rows.push([it.date, "준비물", n, "", (it.status === "준비됨" ? "✓ " : "□ ") + it.status, src(it.src)]);
    for (const [k, t] of Object.entries(b.tasks)) rows.push([t.due, "제출", k, t.due.slice(5).replace("-", "/") + "까지", (t.status === "접수 완료" ? "✓ " : "") + t.status, src(t.src)]);
    for (const [k, c] of Object.entries(b.classes)) rows.push([k.split(" ")[1], "학원", k.split(" ")[0], c.time || "", c.status === "정상 수업" ? "<s>휴원</s> → <b>정상 수업</b>" : c.status, src(c.src)]);
    for (const [d, l] of Object.entries(b.lunch)) {
      const memo = st.drafts["D-" + src(l.src)];
      rows.push([d, "급식", "후식", `<s>${esc(l["이전"])}</s> → <b>${esc(l["후식"])}</b>`, memo ? "담임 메모 " + memo.status : "알레르기 무관", src(l.src)]);
    }
    rows.sort((a, b2) => a[0].localeCompare(b2[0]));
    return `<table class="board"><thead><tr><th>날짜</th><th>무엇</th><th>내용</th><th>상태</th><th>근거</th></tr></thead><tbody>` +
      rows.map(r => `<tr><td>${r[0].slice(5).replace("-", "/")} (${DAY[r[0].slice(8, 10)]})</td><td>${r[1]}</td><td>${esc(r[2])}${r[3] ? `<br><span class="sub">${r[3]}</span>` : ""}</td><td>${r[4]}</td><td>${r[5]}</td></tr>`).join("") +
      `</tbody></table>` + (st.memory.length ? `<p class="mem">기억(/memories/): ${st.memory.map(m => `${esc(m.key)} — “${esc(m.value)}” (${m.src})`).join(", ")}</p>` : "");
  }

  function draftsHTML(pid) {
    const st = D.profiles[pid].state;
    return Object.values(st.drafts).map(d => `<div class="draft s-${d.status.slice(0, 2)}"><div class="dh"><b>${esc(d.kind)}</b> → ${esc(d.to)} <span class="badge">${esc(d.status)}</span></div>` +
      `<pre>${esc(d.text)}</pre>${d.original_text ? `<p class="sub">처음 초안: ${esc(d.original_text)}</p>` : ""}${d.reject_note ? `<p class="sub">거절 이유(기억함): ${esc(d.reject_note)}</p>` : ""}${d.cancelled_by ? `<p class="sub">${d.cancelled_by}에서 휴원이 취소돼 보내지 않음</p>` : ""}</div>`).join("") || `<p class="sub">초안 없음</p>`;
  }

  window.QNR = { kpiHTML, stripHTML, timelineHTML, detailHTML, boardHTML, draftsHTML, docHTML };

  const tl = document.getElementById("timeline");
  if (!tl) return;
  function render() {
    const [pidRaw, idRaw] = (location.hash.slice(1) || window.QN_DEFAULT || "").split("/");
    const pid = D.profiles[pidRaw] ? pidRaw : "P0";
    const id = idRaw || "E14";
    document.getElementById("tabs").innerHTML = Object.entries(D.profiles).map(([k, p]) =>
      `<a href="#${k}/${id}" class="${k === pid ? "on" : ""}"><b>${k}</b> ${esc(p.profile.changed)}</a>`).join("");
    document.getElementById("kpi").innerHTML = kpiHTML(pid);
    document.getElementById("strip").innerHTML = stripHTML(pid);
    tl.innerHTML = timelineHTML(pid, id);
    document.getElementById("detail").innerHTML = detailHTML(pid, id);
    document.getElementById("board").innerHTML = boardHTML(pid);
    document.getElementById("drafts").innerHTML = draftsHTML(pid);
    tl.querySelectorAll(".row[data-id]").forEach(el => el.onclick = () => { location.hash = `${pid}/${el.dataset.id}`; });
  }
  window.addEventListener("hashchange", render);
  render();
})();
