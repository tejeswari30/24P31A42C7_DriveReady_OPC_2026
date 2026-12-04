
import logging
from typing import TypedDict, Literal

from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt
from langgraph.checkpoint.memory import InMemorySaver

from agents import marketing_agent, sales_agent
from new_tools import save_event_enquiry, extract_event_details


# Configure logging
logging.basicConfig(
    filename="day9_team.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


# Required event details
REQUIRED_FIELDS = [
    "customer_name",
    "event_type",
    "event_date",
    "location",
    "guest_count",
    "budget",
    "preferences"
]


# Shared information between agents
class EventState(TypedDict, total=False):
    message: str
    conversation_history: str
    next: str
    reply: str
    event_details: dict
    approved: bool


# Supervisor decides which agent should work
def supervisor(state: EventState):

    message = state["message"].lower()

    if any(word in message for word in [
        "instagram", "post", "promotion", "advertisement"
    ]):
        selected_agent = "marketing"

    else:
        selected_agent = "sales"

    logging.info("Supervisor selected: %s", selected_agent)

    return {"next": selected_agent}


# Marketing Agent
def marketing_node(state: EventState):

    logging.info("Marketing Agent started")

    reply = marketing_agent(state["message"])

    logging.info("Marketing Agent completed")

    return {
        "reply": reply
    }


# Sales and Support Agent
def sales_node(state: EventState):

    logging.info("Sales Agent started")

    previous_history = state.get("conversation_history", "")

    # Give previous conversation to the Sales Agent
    context = f"""
    Previous conversation:
    {previous_history}

    Latest customer message:
    {state["message"]}

    Remember all details already provided.
    Ask only for information that is still missing.
    Do not ask the customer to repeat existing details.
    """

    reply = sales_agent(context)

    # Store the latest conversation
    updated_history = (
        previous_history
        + f"\nCustomer: {state['message']}"
        + f"\nSales Agent: {reply}\n"
    )

    # Extract event details from conversation
    event_details = extract_event_details(updated_history)

    # Check whether all required details are available
    missing_fields = [
        field for field in REQUIRED_FIELDS
        if not event_details.get(field)
    ]

    if not missing_fields:
        next_step = "operations"
        logging.info("All event details collected")
    else:
        next_step = "FINISH"
        logging.info("Some event details are still missing")

    logging.info("Sales Agent completed")

    return {
        "reply": reply,
        "conversation_history": updated_history,
        "event_details": event_details,
        "next": next_step
    }


# Operations Agent
def operations_node(state: EventState):

    logging.info("Operations Agent started")

    # Pause the workflow and request owner approval
    approval = interrupt({
        "message": "Owner approval is required before saving this enquiry.",
        "event_details": state.get("event_details", {})
    })

    # Save only when the owner approves
    if str(approval).strip().lower() == "yes":

        reply = save_event_enquiry(state["event_details"])

        logging.info("Owner approved and enquiry saved")

        return {
            "reply": reply,
            "approved": True
        }

    # Do not save if the owner rejects
    logging.info("Owner rejected the enquiry")

    return {
        "reply": "Owner rejected the enquiry. It was not saved.",
        "approved": False
    }


# Route from Supervisor
def route_agent(state: EventState) -> Literal["marketing", "sales"]:
    return state["next"]


# Route after Sales Agent
def route_after_sales(state: EventState) -> Literal["operations", "FINISH"]:
    return state["next"]


# Build the team workflow
builder = StateGraph(EventState)

builder.add_node("supervisor", supervisor)
builder.add_node("marketing", marketing_node)
builder.add_node("sales", sales_node)
builder.add_node("operations", operations_node)

# Starting point
builder.add_edge(START, "supervisor")

# Supervisor routing
builder.add_conditional_edges(
    "supervisor",
    route_agent,
    {
        "marketing": "marketing",
        "sales": "sales"
    }
)

# Marketing ends after preparing a draft
builder.add_edge("marketing", END)

# Sales routing
builder.add_conditional_edges(
    "sales",
    route_after_sales,
    {
        "operations": "operations",
        "FINISH": END
    }
)

# Operations ends after owner approval or rejection
builder.add_edge("operations", END)


# Enable conversation memory and checkpointing
memory = InMemorySaver()

# Compile the graph
graph = builder.compile(checkpointer=memory)

logging.info("Day 9 Balloon Room Agent Team initialized successfully")
