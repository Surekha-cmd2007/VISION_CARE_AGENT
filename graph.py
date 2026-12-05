from typing import Literal
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, OPTICS_PRICE_CHART, save_optics_booking


class OpticsBookingRequest(BaseModel):
    """An eyewear order or eye-test appointment request extracted from a customer's message."""
    customer_name: str = Field(description="Customer's name")
    phone: str = Field(default="Not provided", description="Customer's phone or WhatsApp number if given")
    service_type: Literal[
        "eye_testing",
        "single_vision",
        "bifocal",
        "progressive",
        "polycarbonate",
        "zeiss",
        "sunglasses",
        "contact_lenses",
    ] = Field(description="Requested optical service, lens type, or eyewear product")
    quantity: int = Field(description="Number of eyewear pairs/boxes or people for eye testing", ge=1)
    visit_date: str = Field(description="Preferred store visit date or delivery date as stated by the customer")
    time_or_power_note: str = Field(
        default="any",
        description="Preferred time slot (9 AM - 9 PM, Mon-Sat) or eye power/frame note if mentioned"
    )


class OpticsBookingState(TypedDict, total=False):
    message: str
    booking: dict
    approved: bool
    reply: str


extractor = llm.with_structured_output(OpticsBookingRequest)


def intake(state: OpticsBookingState) -> dict:
    """Extract optical appointment/order details and calculate the estimated price."""
    req = extractor.invoke(state["message"])
    total_estimate = OPTICS_PRICE_CHART[req.service_type] * req.quantity
    return {
        "booking": {
            **req.model_dump(),
            "total": total_estimate,
        }
    }


def manager_approval(state: OpticsBookingState) -> dict:
    """Pause execution and ask the Dilip Optics Store Manager to approve the slot or order."""
    decision = interrupt({
        "question": "Dilip Optics Manager Approval: Confirm eye-test slot / eyewear order?",
        "booking": state["booking"],
    })
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def confirm_booking(state: OpticsBookingState) -> dict:
    """Persist the confirmed appointment/order and generate a confirmation message."""
    b = state["booking"]
    save_optics_booking(b)
    service_label = b["service_type"].replace("_", " ").upper()
    return {
        "reply": (
            f"Confirmed at Dilip Optics Grand (JN Road, Rajahmundry), {b['customer_name']}! "
            f"{b['quantity']} x {service_label} on {b['visit_date']} "
            f"({b['time_or_power_note']}), Estimated Total: Rs {b['total']}. "
            f"Contact: +91 96769 55558."
        )
    }


def decline_booking(state: OpticsBookingState) -> dict:
    return {
        "reply": (
            "Sorry, that slot or lens option isn't available right now (note: we are closed on Sundays). "
            "Our Dilip Optics Grand team will contact you shortly at +91 96769 55558."
        )
    }


def after_approval(state: OpticsBookingState) -> str:
    return "confirm_booking" if state["approved"] else "decline_booking"


builder = StateGraph(OpticsBookingState)
builder.add_node("intake", intake)
builder.add_node("manager_approval", manager_approval)
builder.add_node("confirm_booking", confirm_booking)
builder.add_node("decline_booking", decline_booking)

builder.add_edge(START, "intake")
builder.add_edge("intake", "manager_approval")
builder.add_conditional_edges(
    "manager_approval",
    after_approval,
    {
        "confirm_booking": "confirm_booking",
        "decline_booking": "decline_booking",
    },
)
builder.add_edge("confirm_booking", END)
builder.add_edge("decline_booking", END)

graph = builder.compile(checkpointer=InMemorySaver())