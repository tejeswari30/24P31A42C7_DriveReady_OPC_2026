
import logging
from typing import TypedDict, Literal

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from agents import marketing_agent, sales_agent, operations_agent
from new_tools import save_event_enquiry, extract_event_details


# Configure logging
logging.basicConfig(
    filename="team.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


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

    elif any(word in message for word in [
        "save", "approved", "process enquiry"
    ]):
        selected_agent = "operations"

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
        "reply": reply,
        "next": "FINISH"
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

    logging.info("Sales Agent completed event detail extraction")

    return {
        "reply": reply,
        "conversation_history": updated_history,
        "event_details": event_details,
        "next": "FINISH"
    }


# Operations Agent
def operations_node(state: EventState):

    logging.info("Operations Agent started")

    # Check owner approval before saving
    if not state.get("approved", False):
        logging.warning("Enquiry rejected or missing owner approval")

        return {
            "reply": "Owner approval is required before saving this enquiry.",
            "next": "FINISH"
        }

    # Save approved event enquiry
    reply = save_event_enquiry(state.get("event_details", {}))

    logging.info("Approved event enquiry saved successfully")

    return {
        "reply": reply,
        "next": "FINISH"
    }


# Route request to the selected agent
def route_agent(state: EventState) -> Literal[
    "marketing", "sales", "operations", "FINISH"
]:
    return state["next"]


# Build the team workflow
builder = StateGraph(EventState)

builder.add_node("supervisor", supervisor)
builder.add_node("marketing", marketing_node)
builder.add_node("sales", sales_node)
builder.add_node("operations", operations_node)

builder.add_edge(START, "supervisor")

builder.add_conditional_edges(
    "supervisor",
    route_agent,
    {
        "marketing": "marketing",
        "sales": "sales",
        "operations": "operations",
        "FINISH": END
    }
)

builder.add_edge("marketing", END)
builder.add_edge("sales", END)
builder.add_edge("operations", END)


# Enable conversation memory
memory = InMemorySaver()

team = builder.compile(checkpointer=memory)

logging.info("Balloon Room Agent Team initialized successfully")
