"""Offline checks: no Google Cloud calls, no cost. Run from workshop/starter/:

    uv run python tests/offline_checks.py

Uses fake Gemini/Storage clients to check the Designer and Critic tools, the
Notion error hint, and the Director's configurable revision limit.
"""
import asyncio
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
os.environ.setdefault("GCS_IMAGES_BUCKET", "fake-bucket")

failures = []


def check(name, ok):
    print(("PASS  " if ok else "FAIL  ") + name)
    if not ok:
        failures.append(name)


# --- Designer: image bytes -> upload -> gs:// address; empty reply -> clear error
from designer import image_gen_tool as designer_tool  # noqa: E402

designer_tool.genai.Client = MagicMock()
designer_tool.storage.Client = MagicMock()
part = MagicMock()
part.inline_data.data, part.inline_data.mime_type = b"img", "image/png"
reply = designer_tool.genai.Client.return_value.models.generate_content.return_value
reply.candidates = [MagicMock()]
reply.candidates[0].content.parts = [part]
ctx = MagicMock(save_artifact=AsyncMock())
result = asyncio.run(designer_tool.generate_image("demo", "a bottle", "1:1", ctx))
check("designer returns a gs:// address", result["status"] == "success" and result["gcs_uri"].startswith("gs://fake-bucket/campaign-images/demo-"))
reply.candidates = []
result = asyncio.run(designer_tool.generate_image("demo", "a bottle", "1:1", ctx))
check("designer reports an empty reply as an error", result["status"] == "error")

# --- Critic image tool: structured result, retry config sent, failure -> error (never a score)
from critic import image_review_tool as critic_tool  # noqa: E402

critic_tool.genai.Client = MagicMock()
generate = critic_tool.genai.Client.return_value.models.generate_content
generate.return_value.text = json.dumps({"score": 6, "approval_status": "NEEDS_REVISION", "what_works": "a", "issues": "b", "suggestions": "c"})
review = critic_tool.review_image("gs://fake/x.jpg", "demo", "ctx")
check("critic tool parses the structured review", review.status == "success" and review.score == 6)
retry = generate.call_args.kwargs["config"].http_options.retry_options
check("critic tool sends retry settings", retry.attempts >= 2 and 429 in retry.http_status_codes)
generate.side_effect = RuntimeError("404 not found")
failed = critic_tool.review_image("gs://fake/folder/", "demo", "ctx")
check("critic tool reports a failed review as an error with no score", failed.status == "error" and failed.score is None)

# --- Project Manager: Notion error hint and property-name rule
from project_manager import agent as pm  # noqa: E402

tool = SimpleNamespace(name="API-post-page")
body = {"status": 400, "code": "validation_error", "message": "bad property"}
hint = pm.handle_notion_error(tool, {}, None, {"content": [{"text": json.dumps(body)}]})
check("Notion validation_error gets a specific recovery hint", "EXACTLY" in hint["content"][0]["text"])
instruction = pm.get_system_instruction("db1", "db2")
check("Notion rules include the property-name and Planning-status rules", "Never wrap a name in" in instruction and "Status to Planning" in instruction)
check("no Notion text without Notion", "Projects database ID" not in pm.get_system_instruction())

# --- Director: revision limit comes from the template
from creative_director.prompt import SYSTEM_INSTRUCTION_TEMPLATE as template  # noqa: E402

text = template.format(available_agents="x", max_revision_rounds=3)
check("Director prompt uses MAX_REVISION_ROUNDS", "for this campaign: **3**" in text)
check("Director prompt asks for a Critic re-review after a revision", "REQUIRED after every revision" in text)

print()
print("ALL CHECKS PASSED" if not failures else f"{len(failures)} CHECK(S) FAILED")
sys.exit(1 if failures else 0)
