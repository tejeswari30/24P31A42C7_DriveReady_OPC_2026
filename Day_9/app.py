
from langgraph.types import Command
from new_team import graph


print("Welcome to Balloon Room | Sri Megaa - Day 9")
print("Type 'exit' to stop the agent.")


# Keep the same conversation thread
config = {
    "configurable": {
        "thread_id": "balloon-room-day9-test"
    }
}


while True:

    message = input("\nCustomer: ")

    if message.lower() == "exit":
        print("Thank you!")
        break

    # Run the agent workflow
    result = graph.invoke(
        {"message": message},
        config=config
    )

    # Display the agent response
    if result.get("reply"):
        print("\nAgent:", result["reply"])

    # Check whether the workflow is waiting for owner approval
    interruptions = result.get("__interrupt__", [])

    if interruptions:

        approval_details = interruptions[0].value

        print("\n========== OWNER APPROVAL ==========")
        print(approval_details["message"])

        print("\nEvent Details:")

        for key, value in approval_details["event_details"].items():
            print(f"{key}: {value}")

        print("====================================")

        # Ask the owner for a decision
        while True:

            answer = input(
                "\nOwner: Approve this enquiry? (YES/NO): "
            ).strip().lower()

            if answer in ["yes", "no"]:
                break

            print("Please enter YES or NO.")

        # Resume the paused workflow
        result = graph.invoke(
            Command(resume=answer),
            config=config
        )

        print("\nOperations Agent:", result["reply"])
