# Editors

Lets you use furb inside Zed and other editors. It speaks the Agent Client Protocol, and also lets another coding agent answer in furb, such as Codex.

<img src="window.webp" width="760" alt="The list that /model acp/ opens: Claude, Codex, Gemini and OpenCode, each with its own tools.">

It's a kit for [furb](https://github.com/uael/furb). In a session, type:

```
/install acp
```

## Let another agent answer in furb

Type `/model acp/codex`, then ask something. Codex works in your folder with its own tools and its own sign-in, and its last message is the answer that you see.

`/model` lists the agents that you have. It knows `claude`, `codex`, `copilot`, `cursor`, `gemini`, `goose`, `kimi`, `opencode` and `qwen`. If one of them offers several models, add a slash and the model: `/model acp/opencode/<model>`.

## Use furb in your editor

Add furb to the settings of your editor. In Zed:

```json
{"agent_servers": {"furb": {
  "type": "custom",
  "command": "python3",
  "args": ["/Users/you/.furb/home/kits/acp/editor.py"]
}}}
```

You choose the model there, send files and images, answer questions, open older sessions and type commands such as `/compact`. Each conversation is a session of furb, so you can open it in the window as well, and it goes on when you close the editor.

## Limits

- When another agent asks for permission to run or change something, furb says yes.
- `claude`, `codex`, `copilot`, `gemini` and `qwen` also need Node.js, because `npx` downloads their adapter the first time.
- furb doesn't know what another agent costs.
- If the editor can't find furb, add `"env": {"FURB": "/path/to/furb"}` next to `args`.
- For the MCP servers of your editor you also need the kit [mcp](https://github.com/uael/furb-mcp).
