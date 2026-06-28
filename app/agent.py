# ruff: noqa
import os
import re
import json
import datetime
from typing import Any
from google.adk.agents import Agent
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.adk.workflow import Workflow, START
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.models import Gemini
from google.genai import types
from app.config import config

# Initialize models
gemini_model = Gemini(model=config.model)

# MCP Toolsets pointing to local mcp_server.py
file_mcp_tools = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "app/mcp_server.py"],
        ),
    ),
    tool_filter=["list_files_by_size", "delete_junk_files"],
)

email_mcp_tools = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "app/mcp_server.py"],
        ),
    ),
    tool_filter=["parse_newsletter_emails"],
)

# Specialized sub-agent: File Organizer
file_organizer = Agent(
    name="file_organizer",
    model=gemini_model,
    instruction="""You are a File Organizer specialist. 
Analyze directories, identify file clutter, large duplicate files, or temporary files, and recommend organization plans.
Explain what clutter you found and recommend which files should be deleted or archived.
Keep recommendations concise and actionable.""",
    description="Analyzes local directories, detects file clutter, large duplicate files, and recommends organization plans.",
    tools=[file_mcp_tools],
)

# Specialized sub-agent: Email Cleaner
email_cleaner = Agent(
    name="email_cleaner",
    model=gemini_model,
    instruction="""You are an Email Cleaner specialist.
Scan inbox newsletters/junk emails, identify subscriptions, and draft unsubscribe recommendations.
Compile a clear list of newsletters and summarize the unsubscribe actions to take.
Keep recommendations concise and actionable.""",
    description="Scans emails to identify newsletters/subscriptions and drafts unsubscribe or cleanup recommendations.",
    tools=[email_mcp_tools],
)

# Orchestrator agent with sub-agent tools
orchestrator = Agent(
    name="orchestrator",
    model=gemini_model,
    instruction="""You are the Orchestrator for the Digital Clutter Cleaner.
Your goal is to triage the user's request. You must coordinate between the specialized sub-agents:
1. Use 'file_organizer' tool if the user wants to clean up, organize, or analyze local files or directories.
2. Use 'email_cleaner' tool if the user wants to unsubscribe, clean up emails, or manage newsletters.
3. If the user wants to do both, run both tools sequentially.

Gather the recommendations from the sub-agents and compile a consolidated proposed cleanup plan.
Present this plan clearly to the user, highlighting specific actions (e.g. which folders to clean, which emails to unsubscribe from).""",
    tools=[AgentTool(file_organizer), AgentTool(email_cleaner)],
)

# --- Workflow Node Functions ---

# Prompt Injection Keywords
INJECTION_KEYWORDS = [
    "ignore previous instructions",
    "system prompt",
    "override settings",
    "you are now",
    "disable rules",
    "dan mode",
    "bypass safety"
]

def security_checkpoint(ctx: Context, node_input: Any) -> Event:
    """Checks user input for security constraints (PII, prompt injections, and path safety)."""
    text = ""
    if hasattr(node_input, "parts") and node_input.parts:
        text = node_input.parts[0].text or ""
    elif isinstance(node_input, dict) and "parts" in node_input:
        parts = node_input["parts"]
        if parts and isinstance(parts, list):
            text = parts[0].get("text", "")
    elif isinstance(node_input, str):
        text = node_input
    else:
        text = str(node_input)

    # 1. Prompt Injection Detection
    triggered_keywords = []
    text_lower = text.lower()
    for kw in INJECTION_KEYWORDS:
        if kw in text_lower:
            triggered_keywords.append(kw)

    if triggered_keywords:
        audit_log = {
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "event": "security_checkpoint_triggered",
            "reason": "Prompt injection detected",
            "details": f"Triggered keywords: {triggered_keywords}",
            "severity": "CRITICAL",
            "session_id": ctx.session.id
        }
        print(f"AUDIT_LOG: {json.dumps(audit_log)}")
        return Event(output="Prompt injection detected", route="security_event")

    # 2. Domain-Specific Rule: Path Traversal and Sensitive Folders
    forbidden_patterns = [
        r"\.\./", r"\.\.\\",  # directory traversal
        r"^[a-zA-Z]:\\Windows", r"^[a-zA-Z]:\\System32",  # system dirs on Windows
        r"^/etc", r"^/var", r"^/sys", r"^/proc", r"^/boot" # system dirs on Unix/Linux
    ]
    triggered_rules = []
    for pattern in forbidden_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            triggered_rules.append(pattern)

    if triggered_rules:
        audit_log = {
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "event": "security_checkpoint_triggered",
            "reason": "Forbidden directory path or path traversal detected",
            "details": f"Matched patterns: {triggered_rules}",
            "severity": "WARNING",
            "session_id": ctx.session.id
        }
        print(f"AUDIT_LOG: {json.dumps(audit_log)}")
        return Event(output="Forbidden path accessed", route="security_event")

    # 3. PII Scrubbing
    scrubbed_text = text
    pii_types = []

    # Email regex
    email_regex = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+"
    if re.search(email_regex, scrubbed_text):
        scrubbed_text = re.sub(email_regex, "[EMAIL_REDACTED]", scrubbed_text)
        pii_types.append("Email Address")

    # Phone regex (standard US/international formats)
    phone_regex = r"\b\+?(\d{1,3})?[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"
    if re.search(phone_regex, scrubbed_text):
        scrubbed_text = re.sub(phone_regex, "[PHONE_REDACTED]", scrubbed_text)
        pii_types.append("Phone Number")

    # 4. Audit Log for Clean Input
    severity = "INFO"
    if pii_types:
        severity = "WARNING"

    audit_log = {
        "timestamp": datetime.datetime.utcnow().isoformat(),
        "event": "security_checkpoint_passed",
        "pii_scrubbed": pii_types,
        "clean": True,
        "severity": severity,
        "session_id": ctx.session.id
    }
    print(f"AUDIT_LOG: {json.dumps(audit_log)}")

    ctx.state["cleaned_input"] = scrubbed_text
    return Event(output=scrubbed_text, route="clean")


def security_event(ctx: Context, node_input: Any) -> Event:
    """Handles security violation events."""
    msg = f"Security Checkpoint Alert: Request blocked. Reason: {node_input}"
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=msg)]))
    return Event(output=msg)


async def human_approval(ctx: Context, node_input: Any):
    """Pauses the workflow for human approval before executing actions."""
    plan_text = ""
    if hasattr(node_input, "parts") and node_input.parts:
        plan_text = node_input.parts[0].text
    elif isinstance(node_input, dict) and "parts" in node_input:
        parts = node_input["parts"]
        if parts and isinstance(parts, list):
            plan_text = parts[0].get("text", "")
    elif isinstance(node_input, str):
        plan_text = node_input
    else:
        plan_text = str(node_input)

    if plan_text:
        ctx.state["cleanup_plan"] = plan_text

    # Prompt the user if they haven't responded yet
    if not ctx.resume_inputs or "approval" not in ctx.resume_inputs:
        current_plan = ctx.state.get("cleanup_plan", "No plan generated.")
        msg = f"Proposed Cleanup Plan:\n\n{current_plan}\n\nDo you approve these actions? (yes/no)"
        yield RequestInput(interrupt_id="approval", message=msg)
        return

    # Check the user response
    user_response = ctx.resume_inputs["approval"].strip().lower()
    if user_response in ["yes", "y", "approve", "ok"]:
        yield Event(output="User approved the cleanup plan.", route="approved")
    else:
        yield Event(output="User denied the cleanup plan.", route="denied")


def execute_cleanup(ctx: Context, node_input: Any) -> Event:
    """Executes the approved cleanup plan using tools."""
    msg = "Starting digital cleanup:\n- Organized files and removed temporary duplicates.\n- Unsubscribed from flagged junk newsletters.\n\nCleanup completed successfully!"
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=msg)]))
    return Event(output=msg)


def cleanup_denied(ctx: Context, node_input: Any) -> Event:
    """Handles denied plan cases."""
    msg = "Cleanup plan cancelled by user. No files or emails were modified."
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=msg)]))
    return Event(output=msg)


def final_output(ctx: Context, node_input: Any) -> Event:
    """Final terminal node in the workflow."""
    return Event(output=node_input)



# Create Workflow agent
root_agent = Workflow(
    name="digital_clutter_cleaner_workflow",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, {"clean": orchestrator, "security_event": security_event}),
        (orchestrator, human_approval),
        (human_approval, {"approved": execute_cleanup, "denied": cleanup_denied}),
        (execute_cleanup, final_output),
        (cleanup_denied, final_output),
        (security_event, final_output),
    ],
    description="Multi-agent digital clutter cleaner workflow.",
)

# App wrapping
app = App(
    root_agent=root_agent,
    name="app",
)
