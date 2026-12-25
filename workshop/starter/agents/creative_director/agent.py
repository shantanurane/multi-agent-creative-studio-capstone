import logging
import os

from google.adk.agents import Agent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.plugins.logging_plugin import LoggingPlugin
from google.adk.tools import FunctionTool
from google.adk.tools.agent_tool import AgentTool
try:
    from .retry import RETRY_CONFIG
    from .display_image_tool import display_image
    from .get_image_links_tool import get_image_links
except ImportError:
    from retry import RETRY_CONFIG
    from display_image_tool import display_image
    from get_image_links_tool import get_image_links

try:
    from .prompt import SYSTEM_INSTRUCTION_TEMPLATE
except ImportError:
    from prompt import SYSTEM_INSTRUCTION_TEMPLATE  # direct execution fallback

logger = logging.getLogger("ai_creative_studio.creative_director")
logger.setLevel(logging.INFO)


def create_creative_director():
    """
    Create the Creative Director orchestrator.
    Reads specialist URLs from environment variables at runtime.
    """
    # Read specialist URLs from environment
    copywriter_url = os.getenv("COPYWRITER_AGENT_URL")
    designer_url = os.getenv("DESIGNER_AGENT_URL")
    strategist_url = os.getenv("STRATEGIST_AGENT_URL")
    critic_url = os.getenv("CRITIC_AGENT_URL")
    pm_url = os.getenv("PM_AGENT_URL")

    available_agents_list = []
    agent_tools = [
        FunctionTool(func=display_image),
        FunctionTool(func=get_image_links),
    ]

    # TODO 2: For each specialist URL that is set, create a RemoteA2aAgent
    # and wrap it in an AgentTool, then append to agent_tools.
    #
    # Pattern for each specialist:
    #
    # if strategist_url:
    #     available_agents_list.append(
    #         "- **brand_strategist**: Researches market trends, competitors, and audience insights"
    #     )
    #     strategist_agent = RemoteA2aAgent(
    #         name="brand_strategist",
    #         description="Brand strategist for market research and competitive insights",
    #         agent_card=f"{strategist_url}/.well-known/agent.json",
    #     )
    #     agent_tools.append(AgentTool(agent=strategist_agent))
    #
    # Repeat for: copywriter_url, designer_url, critic_url, pm_url
    # >>> ADDED CODE START (TODO 2) >>>
    # The same pattern for all five, written once as a loop: (URL, name, what it does).
    specialists = [
        (strategist_url, "brand_strategist", "Researches market trends, competitors, and audience insights"),
        (copywriter_url, "copywriter", "Writes Instagram captions with hashtags and calls to action"),
        (designer_url, "designer", "Creates visual concepts and generates images"),
        (critic_url, "critic", "Reviews captions and images and says what needs revision"),
        (pm_url, "project_manager", "Builds the timeline, tasks, budget and milestones"),
    ]
    for url, name, description in specialists:
        if not url:
            continue  # this specialist is not configured, so leave it out
        available_agents_list.append(f"- **{name}**: {description}")
        # A local stand-in for an agent running on another server (talks A2A).
        remote_agent = RemoteA2aAgent(
            name=name,
            description=description,
            agent_card=f"{url.rstrip('/')}/.well-known/agent.json",
        )
        # AgentTool lets the Director call it like a function and get the reply back.
        agent_tools.append(AgentTool(agent=remote_agent))
    # <<< ADDED CODE END (TODO 2) <<<

    available_agents_text = (
        "\n".join(available_agents_list)
        if available_agents_list
        else "No specialist agents configured. Set agent URLs in environment variables."
    )

    # --- Original call (replaced by the added code below) ---
    # system_instruction = SYSTEM_INSTRUCTION_TEMPLATE.format(
    #     available_agents=available_agents_text
    # )
    # >>> ADDED CODE START (configurable revision loop) >>>
    # How many times rejected work may be revised and re-reviewed (default 1).
    max_revision_rounds = int(os.getenv("MAX_REVISION_ROUNDS") or "1")
    system_instruction = SYSTEM_INSTRUCTION_TEMPLATE.format(
        available_agents=available_agents_text,
        max_revision_rounds=max_revision_rounds,
    )
    # <<< ADDED CODE END (configurable revision loop) <<<

    from google.genai import types
    generation_config = types.GenerateContentConfig(
        max_output_tokens=20000,
        temperature=0.2,
        http_options=types.HttpOptions(
            retry_options=RETRY_CONFIG,
            timeout=120_000,  # 120 second timeout for model calls
        ),
    )

    agent = Agent(
        name="creative_director",
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        description="Creative Director orchestrator that coordinates specialist agents",
        instruction=system_instruction,
        tools=agent_tools,
        generate_content_config=generation_config,
    )

    # TODO 3: Wrap the agent in an App with EventsCompactionConfig
    # This prevents token limit failures in long 5-agent workflows.
    #
    # Hint:
    # from google.adk.apps import App
    # from google.adk.apps.app import EventsCompactionConfig
    # from google.adk.apps.llm_event_summarizer import LlmEventSummarizer
    # from google.adk.models import Gemini
    #
    # compaction_config = EventsCompactionConfig(
    #     summarizer=LlmEventSummarizer(llm=Gemini(model_id="gemini-2.5-flash")),
    #     compaction_interval=3,
    #     overlap_size=1,
    # )
    # app = App(
    #     name="creative_director",
    #     root_agent=agent,
    #     events_compaction_config=compaction_config,
    #     plugins=[LoggingPlugin()],
    # )
    # return agent, app

    # --- Original placeholder (replaced by the added code below) ---
    # # Placeholder return until App is configured
    # from google.adk.apps import App
    # app = App(name="creative_director", root_agent=agent, plugins=[LoggingPlugin()])
    # return agent, app
    # >>> ADDED CODE START (TODO 3) >>>
    from google.adk.apps import App
    from google.adk.apps.app import EventsCompactionConfig
    from google.adk.apps.llm_event_summarizer import LlmEventSummarizer
    from google.adk.models import Gemini

    compaction_config = EventsCompactionConfig(
        # The hint above says model_id, but the field is `model` (model_id is ignored).
        summarizer=LlmEventSummarizer(
            llm=Gemini(model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"))
        ),
        compaction_interval=3,  # summarize after every 3 user turns
        overlap_size=1,  # keep 1 earlier turn so the summaries connect
    )
    app = App(
        name="creative_director",
        root_agent=agent,
        events_compaction_config=compaction_config,
        plugins=[LoggingPlugin()],
    )
    return agent, app
    # <<< ADDED CODE END (TODO 3) <<<


root_agent, root_app = create_creative_director()
