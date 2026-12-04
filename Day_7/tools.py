import os
import csv
from dotenv import load_dotenv
from langchain_groq import ChatGroq

# Load API key from .env file
load_dotenv()

# Connect to Groq LLM
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0.2,
    max_retries=3
)

# File to store approved event enquiries
DATA_FILE = "data/event_enquiries.csv"


def save_event_enquiry(event_details):
    """
    Save an event enquiry only after owner approval.
    """

    os.makedirs("data", exist_ok=True)

    file_exists = os.path.isfile(DATA_FILE)

    with open(DATA_FILE, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=event_details.keys()
        )

        if not file_exists:
            writer.writeheader()

        writer.writerow(event_details)

    return "Approved event enquiry saved successfully."