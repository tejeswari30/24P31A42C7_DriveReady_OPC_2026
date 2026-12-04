
import os
import asyncio
import logging

from dotenv import load_dotenv

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters
)

from langgraph.types import Command
from new_team import graph


# Load environment variables
load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OWNER_CHAT_ID = os.getenv("OWNER_CHAT_ID")


# Configure logging
logging.basicConfig(
    filename="bot.log",
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


# Store pending customer requests
pending_requests = {}


# Get Telegram user ID
async def myid(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    chat_id = update.effective_chat.id

    await update.message.reply_text(
        f"Your Telegram Chat ID is: {chat_id}"
    )


# Start command
async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    await update.message.reply_text(
        "Welcome to Balloon Room | Sri Megaa!\n"
        "Please tell us about your event enquiry."
    )


# Handle customer messages
async def customer_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    customer_chat_id = update.effective_chat.id

    message = update.message.text

    # Prevent customers from impersonating the owner
    if message.lower().startswith("owner:"):
        message = message.split(":", 1)[1].strip()

    # Create a separate conversation thread
    thread_id = f"customer_{customer_chat_id}"

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    try:

        # Run the agent workflow
        result = await asyncio.to_thread(
            graph.invoke,
            {"message": message},
            config
        )

        reply = result.get("reply", "")

        if reply:
            await update.message.reply_text(reply)

        # Check whether owner approval is required
        interruptions = result.get("__interrupt__", [])

        if interruptions:

            if not OWNER_CHAT_ID:
                logging.error("OWNER_CHAT_ID is missing")

                await update.message.reply_text(
                    "Your enquiry is received, but owner notification "
                    "is not configured yet."
                )
                return

            details = interruptions[0].value["event_details"]

            # Create approval buttons
            keyboard = [
                [
                    InlineKeyboardButton(
                        "YES - Approve",
                        callback_data=f"yes|{thread_id}"
                    ),
                    InlineKeyboardButton(
                        "NO - Reject",
                        callback_data=f"no|{thread_id}"
                    )
                ]
            ]

            reply_markup = InlineKeyboardMarkup(keyboard)

            details_text = "\n".join(
                f"{key}: {value}"
                for key, value in details.items()
            )

            # Send approval request to owner
            await context.bot.send_message(
                chat_id=int(OWNER_CHAT_ID),
                text=(
                    "New Event Enquiry\n\n"
                    "Owner approval is required.\n\n"
                    f"{details_text}"
                ),
                reply_markup=reply_markup
            )

            # Remember the customer conversation
            pending_requests[thread_id] = customer_chat_id

            logging.info("Owner approval request sent")

    except Exception:

        logging.exception("Customer message processing failed")

        await update.message.reply_text(
            "Sorry, something went wrong. Please try again."
        )


# Handle owner approval buttons
async def approval_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    # Verify owner identity before accepting the decision
    if str(query.from_user.id) != str(OWNER_CHAT_ID):

        await query.answer(
            "Only the authorized owner can approve this enquiry.",
            show_alert=True
        )
        return

    await query.answer()

    decision, thread_id = query.data.split("|", 1)

    # Check whether this request is waiting for approval
    customer_chat_id = pending_requests.get(thread_id)

    if customer_chat_id is None:

        await query.edit_message_text(
            "This approval request is no longer available."
        )
        return

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    try:

        # Resume the paused workflow
        result = await asyncio.to_thread(
            graph.invoke,
            Command(resume=decision),
            config
        )

        # Inform the owner
        await query.edit_message_text(
            f"Owner decision: {decision.upper()}\n\n"
            f"{result.get('reply', '')}"
        )

        # Inform the customer
        await context.bot.send_message(
            chat_id=customer_chat_id,
            text=(
                "Your event enquiry has been approved."
                if decision == "yes"
                else "Your event enquiry was not approved."
            )
        )

        # Remove completed request
        pending_requests.pop(thread_id, None)

        logging.info(
            "Owner decision recorded: %s",
            decision
        )

    except Exception:

        logging.exception("Approval processing failed")

        await query.edit_message_text(
            "Unable to process the approval. Please contact support."
        )


# Start the Telegram bot
def main():

    if not BOT_TOKEN:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN is missing from the .env file."
        )

    if not OWNER_CHAT_ID:
        raise ValueError(
            "OWNER_CHAT_ID is missing from the .env file."
        )

    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )

    application.add_handler(
        CommandHandler("start", start)
    )

    application.add_handler(
        CommandHandler("myid", myid)
    )

    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            customer_message
        )
    )

    application.add_handler(
        CallbackQueryHandler(approval_callback)
    )

    print("Balloon Room Telegram Bot is running...")

    application.run_polling()


if __name__ == "__main__":
    main()
