"""② 판단을 LangChain Deep Agents 그래프로 돌린다.

  --agent replay : 실제 create_deep_agent 그래프(내장 read_file·write_todos, interrupt_on, checkpointer)를
                   키 없이 돌린다. 모델 자리에는 규칙 대역 모델(offline_brain)의 판단을 도구 호출로 내는 가짜 채팅 모델.
  --agent live   : MODEL 환경변수(init_chat_model 문자열)의 실제 모델. 예: MODEL=ollama:qwen3:8b(키 없음, 로컬 GPU).
                   LANGSMITH_API_KEY가 있으면 LangSmith가 같은 흐름을 기록한다.

decide()는 offline_brain.decide와 같은 dict를 돌려준다 → run.py의 검증기·장부·trace 코드는 모드와 관계없이 같다.
"""
import copy, json, os, tempfile, uuid
from typing import Any, List, Optional

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
try:
    from langchain.agents.middleware import TodoListMiddleware
except ImportError:  # 판에 따라 없을 수 있다
    TodoListMiddleware = None
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from . import offline_brain
from .prompts import SYSTEM_PROMPT, EVENT_PROMPT

EXTERNAL = {"submit_form", "send_message"}


# ---------------------------------------------------------------- 도구
class Collector:
    """그래프 안에서 불린 도구를 offline_brain과 같은 actions 형식으로 모은다."""

    def __init__(self):
        self.decision, self.actions = None, []


COL = Collector()


@tool
def decide(decision: str, category: str, reason: str, evidence: List[dict], message: str = "",
           relevant_date: Optional[str] = None) -> str:
    """판단을 기록한다. decision='act'(정민 씨에게 말을 건다) 또는 'quiet'. evidence는 원문 줄 인용 목록."""
    COL.decision = {"decision": decision, "category": category, "reason": reason, "evidence": evidence,
                    "message": message, "relevant_date": relevant_date}
    return "기록함"


@tool
def update_board(section: str, key: str, value: dict) -> str:
    """가방 체크표를 고친다. section은 events·items·tasks·classes·lunch 중 하나."""
    COL.actions.append(("update_board", {"section": section, "key": key, "value": value}))
    return "체크표 고침"


@tool
def draft_message(id: str, kind: str, to: str, text: str) -> str:
    """보낼 글의 초안을 쓴다(아직 보내지 않는다). id는 'D-<알림 id>'."""
    COL.actions.append(("draft_message", {"id": id, "kind": kind, "to": to, "text": text}))
    return "초안 저장"


@tool
def cancel_draft(id: str) -> str:
    """상황이 바뀌어 쓸모없어진 대기 중 초안을 버린다."""
    COL.actions.append(("cancel_draft", {"id": id}))
    return "초안 폐기"


@tool
def submit_form(draft_id: str) -> str:
    """학교에 신청서를 제출한다. 사람의 승인이 있어야 실행된다."""
    return f"{draft_id} 제출함(시연: outbox 기록)"


@tool
def send_message(draft_id: str) -> str:
    """문자·알림장 메모를 보낸다. 사람의 승인이 있어야 실행된다."""
    return f"{draft_id} 보냄(시연: outbox 기록)"


TOOLS = [decide, update_board, draft_message, cancel_draft, submit_form, send_message]


class TraceHandler(BaseCallbackHandler):
    def __init__(self):
        self.rows = []
        self._runs = {}

    def on_tool_start(self, serialized, input_str, **kw):
        row = {"name": (serialized or {}).get("name") or kw.get("name"), "run_type": "tool",
               "inputs": kw.get("inputs") or input_str, "outputs": None}
        self.rows.append(row)
        self._runs[kw.get("run_id")] = row

    def on_tool_end(self, output, **kw):
        row = self._runs.get(kw.get("run_id"))
        if row is not None:
            row["outputs"] = str(getattr(output, "content", output))[:2000]

    def on_chat_model_start(self, serialized, messages, **kw):
        row = {"name": "chat_model", "run_type": "llm", "inputs": {"n_messages": sum(len(m) for m in messages)}, "outputs": None}
        self.rows.append(row)
        self._runs[kw.get("run_id")] = row

    def on_llm_end(self, response, **kw):
        row = self._runs.get(kw.get("run_id"))
        if row is not None:
            msg = response.generations[0][0].message
            row["outputs"] = {"content": msg.content, "tool_calls": [{"name": t["name"], "args": t["args"]} for t in getattr(msg, "tool_calls", [])]}


# ---------------------------------------------------------------- 키 없는 대역 채팅 모델
class ReplayChatModel(BaseChatModel):
    """규칙 대역 모델의 판단을 tool_calls로 내는 결정적 채팅 모델. 그래프·도구·interrupt는 진짜로 돈다."""
    plan: Any = None  # 이벤트마다 바깥에서 넣는 offline_brain 판단

    @property
    def _llm_type(self):
        return "quiet-notebook-replay"

    tool_names: Any = None

    def bind_tools(self, tools, **kwargs):
        self.tool_names = {getattr(t, "name", None) or (t.get("name") if isinstance(t, dict) else None) or
                           (t.get("function", {}).get("name") if isinstance(t, dict) else None) for t in tools}
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last_h = max(i for i, m in enumerate(messages) if isinstance(m, HumanMessage))
        step = sum(1 for m in messages[last_h:] if isinstance(m, AIMessage))
        p = self.plan
        call = lambda name, args: {"name": name, "args": args, "id": "call_" + uuid.uuid4().hex[:12], "type": "tool_call"}
        if step == 0:
            calls = []
            if not self.tool_names or "write_todos" in self.tool_names:
                calls.append(call("write_todos", {"todos": [{"content": t, "status": "pending"} for t in p["todos"]]}))
            calls += [call("read_file", {"file_path": "/" + r.lstrip("/")}) for r in p["reads"]]
        elif step == 1:   # 판단 + 내부 도구(승인 불필요)
            calls = [call("decide", {k: p[k] for k in ("decision", "category", "reason", "evidence", "message", "relevant_date")})]
            calls += [call(name, a) for name, a in p["actions"] if name != "request_approval"]
        elif step == 2 and any(n == "request_approval" for n, _ in p["actions"]):   # 밖으로 나가는 도구 → interrupt
            calls = [call(a["tool"], {"draft_id": a["id"]}) for n, a in p["actions"] if n == "request_approval"]
        else:
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content=f"{p['event']}: {'나섬' if p['decision'] == 'act' else '조용'} — {p['reason']}"))])
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="", tool_calls=calls))])


# ---------------------------------------------------------------- 바깥에서 부르는 판단기
class DeepAgentBrain:
    def __init__(self, mode, root, profile):
        self.mode, self.root, self.profile = mode, root, profile
        self.ws = tempfile.mkdtemp(prefix="quiet-notebook-")
        if mode == "live":
            from langchain.chat_models import init_chat_model
            name = os.environ["MODEL"]
            extra = {"temperature": 0}
            if name.startswith("ollama:"):   # 이 맥·Colab의 로컬 모델: 긴 시스템 프롬프트가 잘리지 않게 문맥을 늘리고 생각 모드는 끈다
                extra.update(num_ctx=int(os.environ.get("OLLAMA_NUM_CTX", "16384")), reasoning=False)
            try:
                self.model = init_chat_model(name, **extra)
            except TypeError:
                self.model = init_chat_model(name, temperature=0)
        else:
            self.model = ReplayChatModel()
        approve = {"allowed_decisions": ["approve", "edit", "reject"]}
        kw = dict(model=self.model, tools=TOOLS, system_prompt=SYSTEM_PROMPT,
                  backend=FilesystemBackend(root_dir=self.ws, virtual_mode=True),
                  interrupt_on={"submit_form": approve, "send_message": approve},
                  checkpointer=InMemorySaver())
        try:   # 새 판은 write_todos가 선택 사항이라 붙이고, 이미 들어 있는 판이면 겹치므로 빼고 만든다
            self.agent = create_deep_agent(**kw, middleware=[TodoListMiddleware()]) if TodoListMiddleware else create_deep_agent(**kw)
        except (AssertionError, ValueError, TypeError):
            self.agent = create_deep_agent(**kw)
        self.pending = {}  # 초안 id → 멈춘 thread id

    def _sync_files(self, st, docs):
        for path, lines in docs.items():
            p = os.path.join(self.ws, path)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w", encoding="utf-8").write("\n".join(lines) + "\n")
        os.makedirs(os.path.join(self.ws, "state"), exist_ok=True)
        os.makedirs(os.path.join(self.ws, "memories"), exist_ok=True)
        json.dump({"board": st.board, "drafts": {k: {x: v[x] for x in ("kind", "to", "status", "src")} for k, v in st.drafts.items()}},
                  open(os.path.join(self.ws, "state/board.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        open(os.path.join(self.ws, "memories/decisions.md"), "w", encoding="utf-8").write(
            "# 정민 씨가 정한 것\n" + "".join(f"- {m['key']}: {m['value']} ({m['src']})\n" for m in st.memory))
        json.dump(self.profile, open(os.path.join(self.ws, "profile.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    def decide(self, ev, lines, st, prof, docs):
        self._sync_files(st, docs)
        plan = offline_brain.decide(ev, lines, copy.deepcopy(st), prof, docs) if self.mode == "replay" else None
        if plan:
            self.model.plan = plan
        COL.decision, COL.actions = None, []
        th = TraceHandler()
        cfg = {"configurable": {"thread_id": ev["id"]}, "callbacks": [th], "run_name": f"quiet_notebook:{ev['id']}",
               "tags": ["quiet-notebook", self.mode], "metadata": {"event": ev["id"], "profile": prof["id"]}}
        cfg["recursion_limit"] = 40
        try:
            res = self.agent.invoke({"messages": [{"role": "user", "content": EVENT_PROMPT.format(**ev)}]}, config=cfg)
        except Exception as e:   # 실제 모델이 도구 인자를 깨뜨리거나 끝없이 돌면, 그 알림만 보류로 남기고 다음으로 간다
            th.rows.append({"name": "error", "run_type": "chain", "inputs": {"event": ev["id"]}, "outputs": f"{type(e).__name__}: {str(e)[:500]}"})
            res = {}
            if COL.decision is None:
                COL.decision = {"decision": "hold", "category": "보류: 모델 오류", "reason": f"보류: {type(e).__name__}",
                                "evidence": [], "message": ""}
        for it in res.get("__interrupt__", []) or []:
            for req in it.value.get("action_requests", []):
                did = req.get("args", {}).get("draft_id")
                COL.actions.append(("request_approval", {"id": did, "tool": req.get("name")}))
                self.pending[did] = (ev["id"], req.get("name"))
        d = COL.decision or {"decision": "quiet", "category": "보류", "reason": "보류: 모델이 decide를 부르지 않음", "evidence": [], "message": ""}
        out = {"event": ev["id"], **d, "actions": list(COL.actions),
               "drafts": [{"id": a["id"], "text": a["text"]} for n, a in COL.actions if n == "draft_message"],
               "reads": [r.get("inputs", "") for r in th.rows if r["name"] == "read_file"] or [ev["doc"]],
               "todos": (plan or {}).get("todos", []), "profile_times": (plan or {}).get("profile_times", []),
               "graph_trace": th.rows}
        if self.mode == "live":   # 실제 모델이 쓴 시각 중 프로필에 있는 것(학원 시간·퇴근 시각)은 검증기가 근거로 인정
            out["profile_times"] = [prof["activities"][0]["time"].split("~")[0], prof["activities"][0]["time"].split("~")[1], "18:00"]
        return out

    def resume(self, draft_id, decision_type, edited_text=None, note=None):
        """사람의 결정(U1~U3) 또는 상태 반전에 따른 폐기를 멈춘 thread에 넣는다."""
        hit = self.pending.pop(draft_id, None)
        if not hit:
            return None
        th, tool_name = hit
        dec = {"type": decision_type}
        if decision_type == "edit":
            # 초안 본문 수정은 State.resolve가 먼저 반영한다. 그래프의 외부 도구는
            # draft_id만 받으므로 edited_action도 도구 스키마와 같은 인자만 보낸다.
            dec["edited_action"] = {"name": tool_name, "args": {"draft_id": draft_id}}
        if note:
            dec["message"] = note
        handler = TraceHandler()
        self.agent.invoke(Command(resume={"decisions": [dec]}), config={"configurable": {"thread_id": th}, "callbacks": [handler]})
        return handler.rows
