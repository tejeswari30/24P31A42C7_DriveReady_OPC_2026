
from team import team


print("Welcome to Balloon Room | Sri Megaa")
print("Type 'exit' to stop the agent.")


# Same thread ID keeps the conversation connected
config = {
    "configurable": {
        "thread_id": "balloon-room-customer-001"
    },
    "recursion_limit": 10
}


# Required event details
required_fields = [
    "customer_name",
    "event_type",
    "event_date",
    "location",
    "guest_count",
    "budget",
    "preferences"
]


approval_handled = False


while True:

    message = input("\nYou: ")

    if message.lower() == "exit":
        print("Thank you!")
        break


    # Run the agent team with recursion limit
    result = team.invoke(
        {
            "message": message
        },
        config=config
    )

    print("\nAgent:", result["reply"])


    # Get extracted event details
    event_details = result.get("event_details", {})


    # Find missing details
    missing_fields = [
        field for field in required_fields
        if not event_details.get(field)
    ]


    # Ask owner approval only when all details are available
    if not missing_fields and not approval_handled:

        print("\n========== EVENT ENQUIRY ==========")

        for key, value in event_details.items():
            print(f"{key}: {value}")

        print("===================================")

        print("\nOwner approval required.")

        # Keep asking until a valid response is received
        while True:

            approval = input(
                "\nOwner: Do you approve this enquiry? (YES/NO): "
            ).strip().upper()

            if approval == "YES":

                approval_result = team.invoke(
                    {
                        "message": "Process approved enquiry",
                        "approved": True
                    },
                    config=config
                )

                print("\nOperations Agent:", approval_result["reply"])

                approval_handled = True
                break


            elif approval == "NO":

                print(
                    "\nOperations Agent: Owner rejected the enquiry. "
                    "It has NOT been saved."
                )

                approval_handled = True
                break


            else:
                print("Invalid response. Please enter YES or NO.")
