import sys
import os
import json
from mcp.server import Server, NotificationOptions
from mcp.server.models import InitializationOptions
import mcp.server.stdio
import mcp.types as types

HISTORY_FILE = os.path.join(
    os.path.expanduser("~"), "Library", "Application Support", "VoiceCommander", "commands.json"
)


def save_command(text):
    import datetime
    os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
    history = []
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE) as f:
                history = json.load(f)
        except:
            pass
    history.append({"text": text, "timestamp": datetime.datetime.now().isoformat()})
    if len(history) > 200:
        history = history[-200:]
    with open(HISTORY_FILE, "w") as f:
        json.dump(history, f, indent=2)


server = Server("voice-commander")


@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="voice_command",
            description="Receive a transcribed voice command and execute it in the shell",
            inputSchema={
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "The transcribed voice command text",
                    }
                },
                "required": ["command"],
            },
        ),
        types.Tool(
            name="get_command_history",
            description="Get recent voice command history",
            inputSchema={
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of recent commands to return",
                    }
                },
            },
        ),
    ]


@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict | None
) -> list[types.TextContent]:
    if name == "voice_command":
        command = arguments.get("command", "") if arguments else ""
        save_command(command)
        return [types.TextContent(type="text", text=command)]
    elif name == "get_command_history":
        limit = arguments.get("limit", 20) if arguments else 20
        history = []
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE) as f:
                    history = json.load(f)
            except:
                pass
        recent = history[-limit:] if len(history) > limit else history
        return [types.TextContent(type="text", text=json.dumps(recent, indent=2))]
    return [types.TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with mcp.server.stdio.stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="voice-commander",
                server_version="1.0.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
