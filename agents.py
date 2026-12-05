import logging
from typing import Literal, Optional
from pydantic import BaseModel, Field
from langchain.agents import create_agent
from langgraph.types import interrupt
from tools import (
    llm,
    PRICES,
    get_product_price,
    check_slot_availability,
    search_faq,
    save_request,
)

log = logging.getLogger("optics_team")


class OpticalRequest(BaseModel):
    request_type: Literal["appointment", "order"] = Field(
        description="'appointment' if booking a computerized eye test or store visit; 'order' if ordering spectacles, lenses, sunglasses, or contact lenses"
    )
    name: str = Field(description="Customer's name")
    phone: str = Field(description="Customer's 10-digit mobile / WhatsApp number")
    service_or_item: Literal[
        "Eye Testing",
        "Prescription Spectacles",
        "Sunglasses",
        "Contact Lenses",
        "Lenses Only",
    ] = Field(description="Primary service or eyewear product requested")
    lens_type: Optional[
        Literal["Single Vision", "Bifocal", "Progressive", "Polycarbonate", "Zeiss", "Not Applicable"]
    ] = Field(
        default=None,
        description="Lens type if applicable, 'Not Applicable' for eye-test-only or non-prescription sunglasses, None if not yet specified"
    )
    power: Optional[str] = Field(
        default="Pending Eye Test",
        description="Prescription power details if shared by customer, or 'Pending Eye Test' / 'Not Applicable'"
    )
    date: str = Field(description="Preferred store visit date or delivery/pickup date as stated by customer")
    time_slot: str = Field(description="Preferred time slot (e.g., 11:00 AM, evening, morning)")


class RequestCheck(BaseModel):
    complete: bool = Field(
        description="True ONLY if request_type, name, phone, service_or_item, lens_type, date, and time_slot are ALL given"
    )
    request: Optional[OpticalRequest] = Field(
        default=None, description="Fill only when complete is true"
    )


OPTICS_PROMPT = """You are the WhatsApp & Store Virtual Assistant for Dilip Optics Grand, Rajahmundry.

STORE DETAILS:
- Location: Door No. 80-31-13, Near Reliance Digital / Ravindra Bharathi School, JN Road, Gandhipuram, Rajahmundry – 533103.
- Timings: 9:00 AM – 9:00 PM (Closed on Sundays).
- Contact: +91 96769 55558.
- Offerings: Computerized eye testing, prescription spectacles/frames, fashion sunglasses, contact lenses, and Single Vision, Bifocal, Progressive, Polycarbonate, and Zeiss lenses.

Use get_product_price, check_slot_availability, and search_faq; never guess prices or slots.

IMPORTANT RULES:
- Support both English and Telugu (respond in the language the customer uses, or friendly Telugu-English mix if appropriate).
- Remember all details from previous messages and combine them; never re-ask for provided info.
- Guide customers smoothly: identify need (Eye Testing, Spectacles, Sunglasses, Contact Lenses), check if they have a prescription/lens preference, and collect Name, Phone number, preferred Date, and Time Slot (between 9 AM and 9 PM, Mon–Sat).
- For Eye Testing only or non-prescription Sunglasses, treat lens_type as "Not Applicable".
- Ask only for missing details, one or two questions at a time.
- Once all required details are collected, share the estimated price (if ordering eyewear) and inform the customer that our Store Manager will confirm their appointment/order shortly.

Keep replies warm, helpful, and under 65 words."""

optics_agent = create_agent(
    model=llm,
    tools=[get_product_price, check_slot_availability, search_faq],
    system_prompt=OPTICS_PROMPT,
)

checker = llm.with_structured_output(
    RequestCheck,
    method="json_schema",
)


def consultation(state: dict) -> dict:
    history = state.get("history", [])

    messages = history + [
        {"role": "user", "content": state["message"]}
    ]

    result = optics_agent.invoke({"messages": messages})
    reply = result["messages"][-1].content

    conversation = messages + [
        {"role": "assistant", "content": reply}
    ]

    conversation_text = "\n".join(
        msg["content"] for msg in conversation
    )

    check = checker.invoke(conversation_text)

    is_complete = bool(
        check.complete and check.request and check.request.lens_type is not None
    )

    update = {
        "reply": reply,
        "history": conversation,
        "done": state.get("done", []) + ["consultation"],
        "awaiting_customer": not is_complete,
    }

    if is_complete:
        req = check.request.model_dump()
        if req["request_type"] == "order":
            # Maps nicely to the runner script's `if "order" in interrupt_data:` block
            base_price = PRICES.get(req["service_or_item"], 0)
            lens_price = PRICES.get(req["lens_type"], 0)
            update["order"] = {
                "name": req["name"],
                "phone": req["phone"],
                "item": req["service_or_item"],
                "lens_type": req["lens_type"],
                "power": req["power"],
                "date": req["date"],
                "time_slot": req["time_slot"],
                "total": base_price + lens_price,
            }
        else:
            # Maps nicely to the runner script's `elif "appointment" in interrupt_data:` block
            update["appointment"] = {
                "name": req["name"],
                "phone": req["phone"],
                "service": req["service_or_item"],
                "date": req["date"],
                "time_slot": req["time_slot"],
            }
        update["awaiting_customer"] = False

    log.info(
        "consultation: order=%s appointment=%s",
        update.get("order"),
        update.get("appointment"),
    )

    return update


def marketing(state: dict) -> dict:
    post = llm.invoke([
        (
            "system",
            "You write short, engaging WhatsApp & Instagram promotional posts for Dilip Optics Grand "
            "(JN Road, Rajahmundry — 15+ years in vision care, Zeiss & Progressive lenses, fashion frames, computerized eye testing). "
            "Under 45 words. Never invent prices or discounts not provided.",
        ),
        ("human", state["message"]),
    ]).content
    log.info("marketing: promo post written")
    return {
        "post": post,
        "reply": "Draft promo post for Dilip Optics Grand:\n" + post,
        "done": state.get("done", []) + ["marketing"],
    }


def manager_approval(state: dict) -> dict:
    if state.get("order"):
        payload = {
            "question": "Approve this optical order?",
            "order": state["order"],
        }
    elif state.get("appointment"):
        payload = {
            "question": "Confirm this eye test / store visit appointment?",
            "appointment": state["appointment"],
        }
    else:
        payload = {
            "question": "Approve this optical request?",
            "message": state.get("message", ""),
        }

    decision = interrupt(payload)
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("manager_approval: approved=%s", approved)
    return {"approved": approved}


def operations(state: dict) -> dict:
    if state.get("order"):
        o = state["order"]
        save_request({"type": "order", **o})
        slip = (
            f"ORDER SLIP · Dilip Optics Grand (JN Road, Rajahmundry)\n"
            f"Customer: {o['name']} ({o['phone']})\n"
            f"Item: {o['item']} · Lens: {o['lens_type']} · Power: {o['power']}\n"
            f"Visit/Pickup: {o['date']} at {o['time_slot']}\n"
            f"Estimated Total: Rs {o['total']}"
        )
        log.info("operations: saved optical order for Rs %s", o["total"])
        reply_msg = f"Order Confirmed, {o['name']}!\n{slip}"
    else:
        a = state["appointment"]
        save_request({"type": "appointment", **a})
        slip = (
            f"APPOINTMENT PASS · Dilip Optics Grand (JN Road, Rajahmundry)\n"
            f"Guest: {a['name']} ({a['phone']})\n"
            f"Service: {a['service']}\n"
            f"Slot: {a['date']} at {a['time_slot']}\n"
            f"Location: Near Reliance Digital, JN Road, Gandhipuram"
        )
        log.info("operations: saved eye test appointment for %s", a["name"])
        reply_msg = f"Appointment Confirmed, {a['name']}!\n{slip}"

    return {
        "confirmation_slip": slip,
        "reply": reply_msg,
        "done": state.get("done", []) + ["operations"],
    }


def decline(state: dict) -> dict:
    log.info("decline: store manager declined request")
    return {
        "reply": (
            "Sorry, that slot or custom lens option isn't available right now (note: we are closed on Sundays). "
            "Our store team will call you shortly or you can reach us at +91 96769 55558."
        )
    }