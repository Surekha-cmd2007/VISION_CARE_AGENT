import logging
import uuid
from langgraph.types import Command
from langgraph.errors import GraphRecursionError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[
        logging.FileHandler("optics_team.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

from team import graph

print("Welcome to Dilip Optics Grand! Type a customer message, or start with 'Manager:' for store requests. 'quit' to stop.")

thread_id = str(uuid.uuid4())
config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 15}

while True:
    msg = input("\n> ").strip()

    if msg.lower() == "quit":
        break

    if not msg:
        continue

    try:
        # Check if previous order/appointment finished; if so, start a fresh thread_id
        current_state = graph.get_state(config).values
        if current_state.get("approved") is not None:
            thread_id = str(uuid.uuid4())
            config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 15}

        result = graph.invoke({"message": msg, "done": []}, config)

        if "__interrupt__" in result:
            interrupt_data = result["__interrupt__"][0].value

            if "order" in interrupt_data:
                o = interrupt_data["order"]
                print(
                    f"STORE MANAGER, approve custom order? {o['name']} ({o['phone']}) · "
                    f"{o['item']} ({o.get('lens_type', 'Standard')}) · "
                    f"Power: {o.get('power', 'Pending Eye Test')} · Est. Rs {o['total']}"
                )
            elif "appointment" in interrupt_data:
                a = interrupt_data["appointment"]
                print(
                    f"STORE MANAGER, confirm eye test / visit? {a['name']} ({a['phone']}) · "
                    f"{a['service']} · {a['date']} at {a['time_slot']}"
                )
            else:
                print(f"STORE MANAGER, approve request? {interrupt_data}")

            result = graph.invoke(Command(resume=input("yes / no: ")), config)

        print("Bot:", result.get("reply", "Namaste! Welcome to Dilip Optics Grand. How can I help you today?"))

    except GraphRecursionError:
        print("Bot: Sorry, that took longer than expected. Please call or WhatsApp our Rajahmundry store at +91 96769 55558.")

    except Exception:
        logging.getLogger("optics_team").exception("error")
        print("Bot: Sorry, something went wrong. Please try again or contact Dilip Optics Grand at +91 96769 55558.")