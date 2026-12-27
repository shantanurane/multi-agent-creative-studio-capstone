"""Live check of the Critic's output contract. Makes 2 small Gemini text calls (no images).

Run from workshop/starter/ with Google Cloud credentials set up:

    uv run python tests/check_critic_format.py

A known-good and a known-bad set of captions go to the real Critic agent. It must
return the three headings the Creative Director parses, APPROVED for the good one,
and NEEDS_REVISION for the bad one.
"""
import asyncio
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))

from google.adk.runners import InMemoryRunner  # noqa: E402
from google.genai import types  # noqa: E402

from critic.agent import root_agent  # noqa: E402

GOOD = """Review this campaign for EcoFlow, a smart water bottle that tracks hydration, for health-conscious millennials. No images yet.
Caption 1 (inspirational): Your best day starts with one glass. EcoFlow remembers the sips so you can chase the goal. Tap to see your streak and tell us your daily target below. #EcoFlow #Hydration #SmartBottle #WellnessRoutine #HealthyHabits #Millennials #DrinkMore
Caption 2 (educational): Did you know even 2% dehydration can dull focus? EcoFlow tracks your intake and nudges you at the right time. Save this post for your next desk break and set your first goal today. #EcoFlow #HydrationTips #FocusBoost #SmartBottle #WellnessTips #HealthyLiving
Caption 3 (community): Meet the 7-day streak squad. Share your EcoFlow milestone with #EcoFlowStreak and we will feature our favourites every Friday. Tag a friend who needs the push. #EcoFlow #EcoFlowStreak #HydrationGoals #SmartBottle #WellnessCommunity #HabitBuilding"""

BAD = """Review this campaign for EcoFlow, a smart water bottle. No images yet.
Caption 1: buy bottle
Caption 2: water is good
Caption 3: bottle bottle"""


async def ask_critic(text: str) -> str:
    runner = InMemoryRunner(agent=root_agent, app_name="critic_check")
    session = await runner.session_service.create_session(app_name="critic_check", user_id="tester")
    reply = ""
    async for event in runner.run_async(
        user_id="tester",
        session_id=session.id,
        new_message=types.Content(role="user", parts=[types.Part(text=text)]),
    ):
        if event.content and event.content.parts:
            reply += "".join(part.text or "" for part in event.content.parts)
    return reply


def verdict(reply: str) -> dict:
    return {
        "headings": all(h in reply for h in ["**POSTS REVIEW:**", "**VISUALS REVIEW:**", "**OVERALL ASSESSMENT:**"]),
        "all_approved": (re.findall(r"All Approved:\s*(YES|NO)", reply) or [None])[0],
    }


async def main() -> int:
    good, bad = verdict(await ask_critic(GOOD)), verdict(await ask_critic(BAD))
    checks = {
        "good sample: all headings present": good["headings"],
        "good sample: All Approved is YES": good["all_approved"] == "YES",
        "bad sample: all headings present": bad["headings"],
        "bad sample: All Approved is NO": bad["all_approved"] == "NO",
    }
    for name, ok in checks.items():
        print(("PASS  " if ok else "FAIL  ") + name)
    return 0 if all(checks.values()) else 1


sys.exit(asyncio.run(main()))
