
from graph import app
from langgraph.types import Command


# Start a conversation
config = {
    "configurable": {
        "thread_id": "event-001"
    }
}

customer_message = input("Customer: ")

# Start the workflow
result = app.invoke(
    {
        "customer_message": customer_message,
        "event_details": {},
        "response": "",
        "owner_decision": ""
    },
    config=config
)

# Handle customer follow-up and owner approval interrupts
while "__interrupt__" in result:

    interrupt_data = result["__interrupt__"][0].value

    print("\n", interrupt_data)

    if interrupt_data["type"] == "customer_followup":

        customer_reply = input("\nCustomer: ")

        result = app.invoke(
            Command(resume=customer_reply),
            config=config
        )

    elif interrupt_data["type"] == "owner_approval":

        decision = input("\nOwner approval (yes/no): ").strip().lower()

        result = app.invoke(
            Command(resume=decision),
            config=config
        )


print("\n--- AGENT RESPONSE ---")
print(result.get("response", ""))
