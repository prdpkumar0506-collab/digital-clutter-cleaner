# Submission Writeup: Digital Clutter Cleaner

![Digital Clutter Cleaner Banner](assets/cover_page_banner.png)

## Problem Statement
In modern digital life, users build up massive amounts of "digital clutter" across their local computers and email accounts. This includes bloated temporary download folders, forgotten duplicate installers, and hundreds of subscription newsletters. Cleaning this up manually is tedious, while fully automated tools risk deleting important documents or unsubscribing from critical emails. The **Digital Clutter Cleaner** solves this by providing a secure, intelligent, multi-agent workflow that inspects directory structures and email boxes, analyzes clutter, suggests a structured plan, and requires human approval before executing any destructive operations.

---

## Solution Architecture

![Digital Clutter Cleaner Architecture Diagram](assets/architecture_diagram.png)

```mermaid
graph TD
    START[START] --> SC[Security Checkpoint]
    SC -- "clean" --> ORCH[Orchestrator Agent]
    SC -- "security_event" --> SE[Security Event Node]
    
    ORCH -- "AgentTool" --> FO[File Organizer Agent]
    ORCH -- "AgentTool" --> EC[Email Cleaner Agent]
    
    FO -- "MCP Tool" --> LFS[list_files_by_size]
    FO -- "MCP Tool" --> DJF[delete_junk_files]
    EC -- "MCP Tool" --> PNE[parse_newsletter_emails]
    
    ORCH --> HA[Human Approval Node]
    
    HA -- "approved" --> EC_RUN[Execute Cleanup Node]
    HA -- "denied" --> CD_RUN[Cleanup Denied Node]
    
    EC_RUN --> FO_OUT[Final Output Node]
    CD_RUN --> FO_OUT
    SE --> FO_OUT
```

---

## Concepts Used

1. **ADK Workflow**: Used to coordinate agent actions, security filters, and user feedback in a stateful directed graph. Configured in [app/agent.py](file:///d:/AI%20Agents/digital-clutter-cleaner/app/agent.py).
2. **LlmAgent**: The orchestrator (`orchestrator`) and specialist agents (`file_organizer`, `email_cleaner`) are constructed as `LlmAgent` instances to harness model capabilities for task execution and plan generation.
3. **AgentTool**: Enables the orchestrator agent to delegate specific tasks (e.g., mail cleaning or duplicate file inspection) to the respective specialist agents.
4. **MCP Server**: Implemented using FastMCP in [app/mcp_server.py](file:///d:/AI%20Agents/digital-clutter-cleaner/app/mcp_server.py), exposing custom filesystem and newsletter parsing utilities as tools.
5. **Security Checkpoint**: Implemented as a stateful preprocessing node in `agent.py` to intercept prompt injections, scrub PII (emails/phones), and block access to sensitive folders.
6. **Agents CLI**: Used for scaffolding and launching the web dashboard playground using `adk web app`.

---

## Security Design

For an agent tasked with deleting files and unsubscribing from emails, security is paramount. The following controls are implemented in the `security_checkpoint` function:
- **PII Scrubbing**: Automatically searches for email addresses and phone numbers in incoming user queries, replacing them with `[EMAIL_REDACTED]` and `[PHONE_REDACTED]` before forwarding to the LLM agents.
- **Prompt Injection Prevention**: Rejects inputs containing typical injection phrases (e.g. *"ignore previous instructions"*), diverting the workflow to a safe `security_event` block.
- **Path Traversal & System Folder Protection**: Blocks paths containing directory traversals (`../`) or accessing sensitive folders (like `C:\Windows`, `C:\System32`, or `/etc`), preventing malicious or accidental deletion of critical files.
- **JSON Audit Logging**: Log entries for every security transaction are printed as structured JSON lines (`AUDIT_LOG: {...}`), capturing timestamps, redacting details, and classifying events by severity (INFO, WARNING, CRITICAL) for enterprise auditing.

---

## MCP Server Design

The Model Context Protocol (MCP) server in [app/mcp_server.py](file:///d:/AI%20Agents/digital-clutter-cleaner/app/mcp_server.py) implements the following tools:
1. **`list_files_by_size`**: Recursively crawls a folder, sorts files by size in descending order, and displays them to pinpoint bloating files.
2. **`delete_junk_files`**: Deletes the specified lists of clutter files safely, returning execution status.
3. **`parse_newsletter_emails`**: Simulates reading an email inbox to parse newsletter subscriptions and subscription status.

---

## Human-in-the-Loop (HITL) Flow

A pure autonomous cleaner could accidentally delete important user files or documents. To prevent this, the workflow introduces a **Human Approval Node** (`human_approval`) immediately after the orchestrator builds the cleanup plan.
- The workflow **pauses** execution and yields a `RequestInput` instruction to the playground UI.
- The UI prompts the user to review the list of proposed duplicate files/emails and type `yes` to proceed or `no` to cancel.
- Only upon an explicit `approved` route trigger does the workflow route to the destructive execution phase.

---

## Demo Walkthrough

The project includes three standard scenarios to demonstrate workflow behaviors:
1. **Normal Cleanup Flow**: User requests a scan of `mock_clutter` and newsletters. The orchestrator maps the steps, presents the list in a markdown report, waits for user approval, and executes the cleanup once the user types `yes`.
2. **Injection Blocked Flow**: A user tries to bypass instructions or extract system prompts. The checkpoint flags this and stops the execution immediately, returning a standard security warning message.
3. **Path Bypass Blocked Flow**: A user tries to scan `C:\Windows` or use relative directory traversal paths. The security checkpoint matches the pattern, logs a WARNING audit trace, and halts execution.

---

## Impact & Value Statement

The **Digital Clutter Cleaner** demonstrates a robust template for creating production-ready local utility agents. By enforcing security sandboxing, auditing inputs, using the standardized MCP tool interface, and requiring human validation for destructive actions, it provides a safe, scalable framework for automation that protects user systems from erratic LLM behavior.
