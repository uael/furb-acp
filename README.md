# Editors and other agents, a kit of [furb](https://github.com/uael/furb2)

It speaks the [Agent Client Protocol](https://agentclientprotocol.com), in both ways.

To begin, type `/install uael/furb-acp`.

Try this first: `/model acp/codex`, then ask something. Codex answers here, with its own sign-in.

**furb in your editor.** `editor.py` is its agent, in Zed so:

```json
{"agent_servers": {"furb": {"type": "custom", "command": "python3", "args": ["/Users/you/.furb/home/kits/acp/editor.py"]}}}
```

- What you open there is a session of furb, also in its window, and goes on when the editor is closed.
- You see each command and change, what the model thinks and how full its context is.
- You choose the model and its effort, open older sessions, delete one, and send files, commands such as `/compact`, and images once the kit `images` is on.
- A question with a few answers is a card. Any other is a message, which your next words answer.
- The MCP servers of the editor count in that session by the kit `mcp`.

**Another agent in furb.** `/model acp/codex` lets the agent of another maker answer: claude, codex, copilot, cursor, gemini, goose, kimi, opencode and qwen, or one of yours by `kits.acp.agents`. It works in your folder with its own tools and sign-in, and its last message is its answer. `acp/opencode/<name>` takes one of its models.
