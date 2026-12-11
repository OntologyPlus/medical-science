"""Run with: python -m app.agent_worker [--once] [--scheduler]."""
import argparse
import asyncio
from app.services.agent_runtime import run_once, schedule_tick


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--scheduler", action="store_true")
    args = parser.parse_args()
    while True:
        if args.scheduler:
            await asyncio.to_thread(schedule_tick)
        else:
            await run_once()
        if args.once:
            break
        await asyncio.sleep(2)


if __name__ == "__main__":
    asyncio.run(main())
