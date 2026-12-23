import asyncio
import logging
import os

from app.polling import poll_ndrs
from app.reminders import process_reminders
from app.opt_out_recovery import process_opt_out_recovery
from app.voice_worker import process_voice_calls


logger = logging.getLogger("uvicorn.error")


WORKER_STATUS = {
    "polling": "not_started",
    "last_poll": None,
    "last_reminder_check": None
}


async def polling_loop():

    api_key = os.getenv("TMS_API_KEY")

    interval = int(
        os.getenv("POLL_INTERVAL_SECONDS", "300")
    )

    if not api_key:

        WORKER_STATUS["polling"] = "missing_api_key"
        return

    while True:

        try:

            WORKER_STATUS["polling"] = "running"

            result = await poll_ndrs(api_key)

            WORKER_STATUS["last_poll"] = result

            WORKER_STATUS["polling"] = "waiting"

            logger.info("NDR polling completed: %s", result)

        except Exception as error:

            WORKER_STATUS["polling"] = "retry_pending"

            logger.warning(
                "NDR polling failed: %s",
                type(error).__name__
            )

        await asyncio.sleep(max(interval, 10))


async def reminder_loop():

    check_interval = int(
        os.getenv("REMINDER_CHECK_SECONDS", "15")
    )

    reminder_delay = int(
        os.getenv("REMINDER_AFTER_SECONDS", "900")
    )

    escalation_delay = int(
        os.getenv("ESCALATE_AFTER_SECONDS", "900")
    )

    while True:

        try:

            result = await process_reminders(
                reminder_delay,
                escalation_delay
            )

            WORKER_STATUS["last_reminder_check"] = result

            if result["reminders_sent"] or result["escalated"]:

                logger.info(
                    "Reminder processing completed: %s",
                    result
                )

        except Exception as error:

            logger.warning(
                "Reminder processing failed: %s",
                type(error).__name__
            )

        await asyncio.sleep(max(check_interval, 5))


async def opt_out_recovery_loop():

    while True:

        try:

            result = await process_opt_out_recovery()

            WORKER_STATUS["last_opt_out_recovery"] = result

        except Exception as error:

            logger.warning(
                "Opt-out recovery failed: %s",
                type(error).__name__
            )

        await asyncio.sleep(60)



async def voice_loop():

    try:

        interval = int(
            os.getenv("VOICE_CHECK_SECONDS", "15")
        )

    except ValueError:

        interval = 15

    while True:

        try:

            result = await process_voice_calls()

            WORKER_STATUS["last_voice_check"] = result

            if result.get("attempted"):

                logger.info(
                    "Voice processing completed: %s",
                    result
                )

        except Exception as error:

            logger.warning(
                "Voice processing failed: %s",
                type(error).__name__
            )

        await asyncio.sleep(max(interval, 5))


def start_background_tasks():

    if os.getenv(
        "BACKGROUND_ENABLED", "false"
    ).lower() != "true":

        return []

    return [
        asyncio.create_task(polling_loop()),
        asyncio.create_task(reminder_loop()),
        asyncio.create_task(opt_out_recovery_loop()),
        asyncio.create_task(voice_loop()),
    ]


async def stop_background_tasks(tasks):

    for task in tasks:
        task.cancel()

    if tasks:

        await asyncio.gather(
            *tasks,
            return_exceptions=True
        )