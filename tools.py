import csv
import os
import chromadb
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain.tools import tool

load_dotenv()  # reads GROQ_API_KEY from .env
llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)

PRICES = {
    "Eye Testing": 0,
    "Prescription Spectacles": 1200,
    "Sunglasses": 1500,
    "Contact Lenses": 900,
    "Lenses Only": 0,
    "Single Vision": 800,
    "Bifocal": 1200,
    "Progressive": 2500,
    "Polycarbonate": 1500,
    "Zeiss": 3500,
    "Not Applicable": 0,
}

AVAILABLE_SLOTS = {
    "Eye Testing": ["10:00 AM", "11:30 AM", "2:00 PM", "4:30 PM", "6:30 PM", "8:00 PM"],
    "Prescription Spectacles": ["10:00 AM", "12:00 PM", "3:00 PM", "5:30 PM", "7:30 PM"],
    "Sunglasses": ["10:00 AM", "12:00 PM", "3:00 PM", "5:30 PM", "7:30 PM"],
    "Contact Lenses": ["10:30 AM", "1:00 PM", "4:00 PM", "6:30 PM"],
    "Lenses Only": ["10:30 AM", "1:00 PM", "4:00 PM", "6:30 PM"],
}

FAQS = {
    "location": "Dilip Optics Grand is located at Door No. 80-31-13, Near Reliance Digital / Near Ravindra Bharathi School, Jawaharlal Nehru Road (JN Road), Gandhipuram, Rajahmundry – 533103.",
    "timings": "We are open Monday to Saturday from 9:00 AM to 9:00 PM. The store is closed on Sundays.",
    "contact": "You can call or WhatsApp Dilip Optics Grand directly at +91 96769 55558.",
    "eye_testing": "We offer computerized eye testing and vision examinations by trained optometrists. Computerized eye testing is complimentary with frame/lens orders or available via prior slot booking.",
    "lens_types": "We dispense Single Vision, Bifocal, Progressive (no-line multifocal), impact-resistant Polycarbonate, and genuine Zeiss precision lenses.",
    "bifocal_vs_progressive": "Bifocal lenses have a visible line separating distance and near vision, while Progressive lenses give a smooth, seamless transition across distance, intermediate, and reading zones without any visible line.",
    "prescription": "You can bring an existing doctor's or optometrist's prescription, share it on WhatsApp, or get a fresh computerized eye checkup done at our JN Road store.",
    "delivery_time": "Standard single-vision spectacles are usually ready within 24 to 48 hours. Custom Progressive or Zeiss lenses typically take 3 to 5 working days.",
    "payment_gst": "We accept UPI, credit/debit cards, and cash. GST invoices are available as we are a registered proprietorship firm.",
    "brands_frames": "We stock a wide collection of contemporary fashion eyewear, lightweight frames, rimless designs, and UV-protected sunglasses.",
    "contact_lenses": "We offer daily, monthly, and toric soft contact lenses along with fitting guidance and lens care solutions.",
    "experience": "Dilip Optics Grand has been serving Rajahmundry for over 15 years (established 2011–2013) with a 4.7-star customer rating.",
}


def save_request(record: dict, path: str = "data/optics_requests.csv") -> None:
    """Append one approved optical order or eye-test appointment to the CSV file."""
    os.makedirs("data", exist_ok=True)
    is_new = not os.path.exists(path)
    fieldnames = [
        "type",
        "name",
        "phone",
        "item",
        "service",
        "lens_type",
        "power",
        "date",
        "time_slot",
        "total",
    ]
    row = {field: record.get(field, "") for field in fieldnames}
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


client = chromadb.PersistentClient(path="data/chroma")
faq = client.get_or_create_collection(name="dilip_optics_grand_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))


@tool
def get_product_price(service_or_item: str, lens_type: str = "Not Applicable") -> str:
    """Get the estimated starting price in rupees for an optical service, eyewear item, and lens type.

    Args:
        service_or_item: One of "Eye Testing", "Prescription Spectacles", "Sunglasses", "Contact Lenses", or "Lenses Only"
        lens_type: One of "Single Vision", "Bifocal", "Progressive", "Polycarbonate", "Zeiss", or "Not Applicable"
    """
    matched_item = next(
        (k for k in PRICES if k.lower() == service_or_item.lower().strip()), None
    )
    matched_lens = next(
        (k for k in PRICES if k.lower() == lens_type.lower().strip()), None
    )

    if matched_item is None:
        return (
            f"'{service_or_item}' is not recognized. Available services/items: "
            "Eye Testing, Prescription Spectacles, Sunglasses, Contact Lenses, Lenses Only."
        )
    if matched_lens is None:
        return (
            f"'{lens_type}' is not recognized. Available lens types: "
            "Single Vision, Bifocal, Progressive, Polycarbonate, Zeiss, Not Applicable."
        )

    total = PRICES[matched_item] + PRICES[matched_lens]
    if matched_item == "Eye Testing":
        return "Computerized Eye Testing at Dilip Optics Grand: Rs 0 (Complimentary checkup)."
    return (
        f"Estimated starting price for {matched_item} ({matched_lens}): Rs {total} "
        "(final price depends on frame brand and prescription power)."
    )


@tool
def check_slot_availability(service: str, date: str = "today") -> str:
    """Check available store visit or computerized eye-testing slots for a given date."""
    if "sunday" in date.lower():
        return (
            "Dilip Optics Grand is closed on Sundays. Please choose a slot between "
            "Monday and Saturday (9:00 AM – 9:00 PM)."
        )

    for key, slots in AVAILABLE_SLOTS.items():
        if key.lower() == service.lower().strip():
            return (
                f"Available slots for {key} on {date} at Dilip Optics Grand (JN Road): "
                f"{', '.join(slots)}."
            )

    return (
        f"Available services: {', '.join(AVAILABLE_SLOTS.keys())}. "
        "Store hours: 9:00 AM – 9:00 PM (Mon–Sat)."
    )


@tool
def search_faq(question: str) -> str:
    """Search Dilip Optics Grand's store details and FAQs: address/location, timings,
    contact number, eye testing, lens types (Bifocal vs Progressive, Zeiss, Polycarbonate),
    prescriptions, delivery time, GST billing, and contact lenses."""
    results = faq.query(query_texts=[question], n_results=3)
    return "\n".join(results["documents"][0])