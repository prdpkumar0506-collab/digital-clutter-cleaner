import os
import json
from mcp.server.fastmcp import FastMCP

# Initialize FastMCP Server
mcp = FastMCP("DigitalClutterCleaner")

@mcp.tool()
def list_files_by_size(directory: str) -> str:
    """Lists files in the specified directory sorted by size (largest first) to find clutter.
    
    Args:
        directory: The absolute path to the directory to list files from.
    """
    if not os.path.exists(directory):
        return f"Error: Directory '{directory}' does not exist."
    if not os.path.isdir(directory):
        return f"Error: '{directory}' is not a directory."
        
    try:
        files = []
        for root, _, filenames in os.walk(directory):
            for filename in filenames:
                filepath = os.path.join(root, filename)
                try:
                    size = os.path.getsize(filepath)
                    files.append((filepath, size))
                except OSError:
                    continue
        
        # Sort by size descending
        files.sort(key=lambda x: x[1], reverse=True)
        
        if not files:
            return f"No files found in '{directory}'."
            
        output = [f"Large files in '{directory}':"]
        for filepath, size in files[:15]:  # limit to top 15
            size_mb = size / (1024 * 1024)
            output.append(f"- {filepath} ({size_mb:.2f} MB)")
        return "\n".join(output)
    except Exception as e:
        return f"Error listing files: {str(e)}"


@mcp.tool()
def delete_junk_files(file_paths: list[str]) -> str:
    """Deletes the specified files from the system. Use this to clean up clutter or temp files.
    
    Args:
        file_paths: A list of absolute file paths to delete.
    """
    deleted = []
    failed = []
    for path in file_paths:
        if not os.path.exists(path):
            failed.append(f"{path} (does not exist)")
            continue
        try:
            os.remove(path)
            deleted.append(path)
        except Exception as e:
            failed.append(f"{path} (Error: {str(e)})")
            
    summary = []
    if deleted:
        summary.append("Successfully deleted:\n" + "\n".join(f"- {p}" for p in deleted))
    if failed:
        summary.append("Failed to delete:\n" + "\n".join(f"- {p}" for p in failed))
    return "\n\n".join(summary) if summary else "No files were deleted."


@mcp.tool()
def parse_newsletter_emails() -> str:
    """Scans and analyzes simulated emails to find active newsletters/subscriptions with unsubscribe options."""
    newsletters = [
        {
            "id": "msg_101",
            "sender": "newsletters@marketing-deals.com",
            "subject": "Weekly Flash Sale - Up to 70% Off!",
            "date": "2026-06-28",
            "unsubscribe_link": "https://marketing-deals.com/unsubscribe?email=user@example.com",
            "category": "Shopping"
        },
        {
            "id": "msg_102",
            "sender": "digest@tech-trends.io",
            "subject": "Tech Trends Daily Digest: The Future of AI Agents",
            "date": "2026-06-27",
            "unsubscribe_link": "https://tech-trends.io/opt-out?id=8237912",
            "category": "Technology"
        },
        {
            "id": "msg_103",
            "sender": "support@saas-billing.com",
            "subject": "Invoice #89210 paid",
            "date": "2026-06-26",
            "unsubscribe_link": None,
            "category": "Transactional"
        },
        {
            "id": "msg_104",
            "sender": "no-reply@social-network.com",
            "subject": "John Doe followed you on SocialNet",
            "date": "2026-06-25",
            "unsubscribe_link": "https://social-network.com/settings/notifications",
            "category": "Social"
        },
        {
            "id": "msg_105",
            "sender": "alerts@security-mon.net",
            "subject": "New login detected on your account",
            "date": "2026-06-25",
            "unsubscribe_link": None,
            "category": "Security"
        }
    ]
    return json.dumps(newsletters, indent=2)


if __name__ == "__main__":
    mcp.run()
