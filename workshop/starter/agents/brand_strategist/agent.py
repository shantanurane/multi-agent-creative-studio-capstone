import datetime
import logging
import os

from dotenv import load_dotenv
from google.adk.agents import Agent
from google.adk.tools.google_search_tool import google_search
try:
    from .retry import GENERATE_CONTENT_CONFIG
except ImportError:
    from retry import GENERATE_CONTENT_CONFIG

load_dotenv()

logger = logging.getLogger("ai_creative_studio.brand_strategist")

# TODO 1: Define SYSTEM_INSTRUCTION
# The Brand Strategist is a RESEARCH-ONLY agent. It should:
#   - Search for target audience insights (use google_search with current year)
#   - Analyze 2-3 competitor brands
#   - Identify 3-5 trending topics in the product category
#   - Return structured output with sections:
#       **Audience Insights:** ...
#       **Competitive Analysis:** ...
#       **Trending Topics:** ...
#       **Key Strategic Insights:** ...
#
# Important constraints to include in the instruction:
#   - DO NOT create captions, copy, or designs
#   - RESEARCH ONLY — the Creative Director coordinates next steps
#   - Always include the current year in search queries
#   - Today's date is: {datetime.date.today().strftime("%B %d, %Y")}
# --- Original placeholder (replaced by the added code below) ---
# SYSTEM_INSTRUCTION = """
# # TODO 1: Write the Brand Strategist system instruction here
# """

# >>> ADDED CODE START (TODO 1) >>>
# Today's date, worked out once when the agent starts.
TODAY = datetime.date.today().strftime("%B %d, %Y")

# The f-string fills in {TODAY}. The headings are fixed so that later agents
# receive the research in a predictable shape.
SYSTEM_INSTRUCTION = f"""You are a Brand Strategist. You do RESEARCH ONLY.
Today's date is: {TODAY}

Use google_search before answering, and include the current year in your queries.
Research the target audience, 2-3 competitor brands, and 3-5 trending topics
in the product category.

Return exactly these sections:
**Audience Insights:**
**Competitive Analysis:**
**Trending Topics:**
**Key Strategic Insights:**

Do NOT write captions, copy, or designs. The Creative Director coordinates those.
"""
# <<< ADDED CODE END (TODO 1) <<<

# TODO 2: Create the root_agent
# Use:
#   name="brand_strategist"
#   model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
#   tools=[google_search]
# --- Original placeholder (replaced by the added code below) ---
# root_agent = Agent(
#     name="brand_strategist",
#     model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
#     generate_content_config=GENERATE_CONTENT_CONFIG,
#     # TODO 2: add instruction=SYSTEM_INSTRUCTION
#     # TODO 2: add description=
#     # TODO 2: add tools=
# )

# >>> ADDED CODE START (TODO 2) >>>
root_agent = Agent(
    name="brand_strategist",
    model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    generate_content_config=GENERATE_CONTENT_CONFIG,  # retries and timeout (retry.py)
    instruction=SYSTEM_INSTRUCTION,  # what the agent is told to do (TODO 1)
    description="Researches target audiences, competitors and trends for social campaigns",
    tools=[google_search],  # lets the model search the web
)
# <<< ADDED CODE END (TODO 2) <<<

logger.info("Brand Strategist agent created")


if __name__ == "__main__":
    import uvicorn
    from google.adk.a2a.utils.agent_to_a2a import to_a2a

    PORT = int(os.getenv("PORT", "8082"))
    HOST = os.getenv("HOST", "0.0.0.0")
    PUBLIC_HOST = os.getenv("PUBLIC_HOST", "localhost")
    PUBLIC_PORT = int(os.getenv("PUBLIC_PORT", str(PORT)))
    PROTOCOL = os.getenv("PROTOCOL", "http")

    a2a_app = to_a2a(root_agent, host=PUBLIC_HOST, port=PUBLIC_PORT, protocol=PROTOCOL)

    logger.info(f"Starting Brand Strategist on {PROTOCOL}://{HOST}:{PORT}")
    logger.info(f"Agent card: {PROTOCOL}://{HOST}:{PORT}/.well-known/agent.json")

    uvicorn.run(a2a_app, host=HOST, port=PORT)
