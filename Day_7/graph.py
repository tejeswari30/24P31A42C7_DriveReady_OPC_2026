
from typing import TypedDict
from pydantic import BaseModel, Field

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt

from tools import llm, save_event_enquiry


# 1. Event details structure
class EventDetails(BaseModel):
    customer_name: str = Field(default="", description="Customer name")
    event_type: str = Field(default="", description="Birthday, wedding, etc.")
    event_date: str = Field(default="", description="Event date")
    location: str = Field(default="", description="Event location")
    guest_count: int = Field(default=0, description="Number of guests")
    budget: str = Field(default="", description="Customer budget")
    preferences: str = Field(default="", description="Decoration preferences")


# 2. Shared workflow state
class EventState(TypedDict):
    customer_message: str
    event_details: dict
    response: str
    owner_decision: str


# 3. Sales and Support node
def sales_node(state: EventState):

    prompt = f"""
    You are the Sales and Support assistant for
    Balloon Room | Sri Megaa.

    Previously collected event details:
    {state.get("event_details", {})}

    Customer's latest message:
    {state["customer_message"]}

    Extract these details:
    Customer name, event type, event date, location,
    guest count, budget, and preferences.

    Keep previously collected details.
    Update them using the latest customer message.
    Leave unknown details empty.
    Never invent information.
    """

    result = llm.with_structured_output(EventDetails).invoke(prompt)

    new_details = result.model_dump()
    old_details = state.get("event_details", {})

    details = {}

    for field, value in new_details.items():
        if value == "" or value == 0:
            details[field] = old_details.get(field, value)
        else:
            details[field] = value

    missing = []

    for field, value in details.items():
        if value == "" or value == 0:
            missing.append(field.replace("_", " "))

    if missing:
        response = "Please provide: " + ", ".join(missing)
    else:
        response = "Event enquiry details prepared for owner approval."

    return {
        "event_details": details,
        "response": response
    }


# 4. Customer follow-up node
def customer_followup_node(state: EventState):

    missing = []

    for field, value in state["event_details"].items():
        if value == "" or value == 0:
            missing.append(field.replace("_", " "))

    answer = interrupt({
        "type": "customer_followup",
        "message": "Please provide the missing event details.",
        "missing_details": missing
    })

    return {
        "customer_message": answer
    }


# 5. Owner approval node
def owner_approval_node(state: EventState):

    decision = interrupt({
        "type": "owner_approval",
        "message": "A new event enquiry needs your approval.",
        "event_details": state["event_details"]
    })

    return {"owner_decision": decision}


# 6. Operations node
def operations_node(state: EventState):

    message = save_event_enquiry(state["event_details"])

    return {"response": message}


# 7. Decline node
def decline_node(state: EventState):

    return {
        "response": (
            "Thank you for your enquiry. The owner has not approved "
            "it at this time. Please contact us for further assistance."
        )
    }


# 8. Approval router
def approval_router(state: EventState):

    if state["owner_decision"].strip().lower() == "yes":
        return "operations"

    return "decline"


# 9. Build the graph
builder = StateGraph(EventState)

builder.add_node("sales", sales_node)
builder.add_node("customer_followup", customer_followup_node)
builder.add_node("owner_approval", owner_approval_node)
builder.add_node("operations", operations_node)
builder.add_node("decline", decline_node)

builder.add_edge(START, "sales")

# Sales checks whether details are missing
builder.add_conditional_edges(
    "sales",
    lambda state: (
        "customer_followup"
        if any(
            value == "" or value == 0
            for value in state["event_details"].values()
        )
        else "owner_approval"
    ),
    {
        "customer_followup": "customer_followup",
        "owner_approval": "owner_approval"
    }
)

# Customer provides missing details and returns to Sales
builder.add_edge("customer_followup", "sales")

# Owner decision determines the next step
builder.add_conditional_edges(
    "owner_approval",
    approval_router,
    {
        "operations": "operations",
        "decline": "decline"
    }
)

builder.add_edge("operations", END)
builder.add_edge("decline", END)


# 10. Checkpoint memory
memory = InMemorySaver()

app = builder.compile(checkpointer=memory)
