import json
import logging
from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from tools import llm
from agents import consultation, marketing, manager_approval, operations, decline

log = logging.getLogger("optics_team")


class OpticsTeamState(TypedDict, total=False):
    message: str
    reply: str
    order: dict | None
    appointment: dict | None
    approved: bool | None
    confirmation_slip: str
    post: str
    done: list
    next: str
    history: list
    awaiting_customer: bool


class Decision(BaseModel):
    next: Literal["marketing", "consultation", "operations", "FINISH"]
    reason: str = Field(description="One short reason")


SUPERVISOR_PROMPT = """You manage the Dilip Optics Grand (Rajahmundry) virtual assistant team. Choose who works next.
- marketing: the STORE MANAGER asks for a promotional post, eye-care campaign, festival offer, or store announcement (messages starting "Manager:").
- consultation: a CUSTOMER asks about eye testing, frames, spectacles, lens types (Single Vision, Bifocal, Progressive, Polycarbonate, Zeiss), sunglasses, contact lenses, store location/timings, or wants to book an eye test / order eyewear.
- operations: a complete eyewear order or eye-test appointment exists (has_request is true) and hasn't been processed yet.
- FINISH: the request has been fully handled.
Each worker acts at most once per request."""

decider = llm.with_structured_output(Decision)


def supervisor(state: OpticsTeamState) -> dict:
    done = state.get("done", [])
    has_request = bool(state.get("order") or state.get("appointment"))

    if state.get("approved") is not None:
        nxt, why = "FINISH", "order or appointment handled"

    elif has_request:
        nxt, why = "operations", "complete order/appointment awaiting store manager approval"

    elif "operations" in done or "decline" in done:
        nxt, why = "FINISH", "customer request completed"

    elif "consultation" in done:
        nxt, why = "FINISH", "customer answered"

    elif state.get("awaiting_customer"):
        nxt, why = "consultation", "customer is answering a pending optical enquiry or booking question"

    elif "marketing" in done:
        nxt, why = "FINISH", "promo post drafted"

    else:
        summary = {
            "message": state["message"],
            "done": done,
            "has_request": has_request,
        }

        d = decider.invoke([
            ("system", SUPERVISOR_PROMPT),
            ("human", json.dumps(summary)),
        ])

        # Prevent routing to operations before consultation creates an order/appointment
        if d.next == "operations" and not has_request:
            nxt, why = "consultation", "needs consultation to collect and validate request details first"
        else:
            nxt, why = d.next, d.reason

    log.info("supervisor -> %s (%s)", nxt, why)
    return {"next": nxt}

def route(state: OpticsTeamState) -> str:
    return state["next"]


def after_approval(state: OpticsTeamState) -> str:
    return "operations" if state["approved"] else "decline"


builder = StateGraph(OpticsTeamState)
for name, fn in [
    ("supervisor", supervisor),
    ("consultation", consultation),
    ("marketing", marketing),
    ("manager_approval", manager_approval),
    ("operations", operations),
    ("decline", decline),
]:
    builder.add_node(name, fn)

builder.add_edge(START, "supervisor")
builder.add_conditional_edges(
    "supervisor",
    route,
    {
        "consultation": "consultation",
        "marketing": "marketing",
        "operations": "manager_approval",  # operations ALWAYS goes through store manager approval
        "FINISH": END,
    },
)
builder.add_conditional_edges(
    "manager_approval",
    after_approval,
    {
        "operations": "operations",
        "decline": "decline",
    },
)
for name in ["consultation", "marketing", "operations", "decline"]:
    builder.add_edge(name, "supervisor")  # everyone reports back

graph = builder.compile(checkpointer=InMemorySaver())