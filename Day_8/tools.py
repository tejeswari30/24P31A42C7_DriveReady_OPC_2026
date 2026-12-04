
import os
import csv
import json
import logging

import gspread

from dotenv import load_dotenv
from langchain_groq import ChatGroq


# Load environment variables from .env
load_dotenv()


# Connect to Groq LLM
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0.2,
    max_retries=3
)


# Configure logging
log = logging.getLogger("team")


# File to store approved event enquiries if Google Sheets fails
DATA_FILE = "data/event_enquiries.csv"


# Connect to Google Sheets
gc = gspread.service_account(filename="credentials.json")

sheet = gc.open_by_key(os.environ["SHEET_ID"]).sheet1


# 1. Extract event details from conversation
def extract_event_details(conversation_history):
    """
    Extract customer event details from conversation history.
    Unknown details are stored as None.
    """

    prompt = f"""
    Extract event information from this conversation.

    Return ONLY a valid JSON object with these fields:
    {{
        "customer_name": null,
        "event_type": null,
        "event_date": null,
        "location": null,
        "guest_count": null,
        "budget": null,
        "preferences": null
    }}

    Rules:
    - Use only information explicitly provided by the customer.
    - Do not invent or assume any information.
    - Use null for missing information.
    - Return only JSON, without Markdown or explanations.

    Conversation:
    {conversation_history}
    """

    response = llm.invoke(prompt).content.strip()

    # Remove Markdown code fences if returned
    if response.startswith("```"):
        response = response.split("\n", 1)[1]
        response = response.rsplit("```", 1)[0]

    return json.loads(response)


# 2. Save approved event enquiry
def save_event_enquiry(event_details):
    """
    Save an event enquiry to Google Sheets.
    If Google Sheets fails, save it to CSV.
    """

    row = [
        event_details["customer_name"],
        event_details["event_type"],
        event_details["event_date"],
        event_details["location"],
        event_details["guest_count"],
        event_details["budget"],
        event_details["preferences"]
    ]

    try:
        # Save enquiry to Google Sheets
        sheet.append_row(row)

        log.info(
            "Google Sheets: enquiry saved for %s",
            event_details["customer_name"]
        )

        return "Approved event enquiry saved successfully to Google Sheets."

    except Exception:
        log.exception("Google Sheets failed. Saving to CSV instead.")

        # Save enquiry to CSV as backup
        os.makedirs("data", exist_ok=True)

        file_exists = os.path.isfile(DATA_FILE)

        with open(DATA_FILE, "a", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(
                file,
                fieldnames=[
                    "customer_name",
                    "event_type",
                    "event_date",
                    "location",
                    "guest_count",
                    "budget",
                    "preferences"
                ]
            )

            if not file_exists:
                writer.writeheader()

            writer.writerow(event_details)

        return "Google Sheets unavailable. Enquiry saved to CSV instead."
