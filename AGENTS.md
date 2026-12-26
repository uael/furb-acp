# The kit acp: other agents in furb, and furb in an editor

`models.py` makes a model of another agent, and `editor.py` makes furb an agent of an editor.

| Question | Decision | Weight, and the strongest other |
|---|---|---|
| An image that a person pastes in the editor | `editor.py` puts it into `images` of the home of furb, and the words hold `![name](path)`, which the kit `images` shows to the model. Without that kit the editor hears that furb takes none | 88. The image as a file and a word to look at it (45): a reply more, and a kit that is off by default |
| The effort of the model | A choice of its own beside the model, of the category `thought_level`, from the efforts that the provider names | 90. Each model once for each effort in one list (35): five times as many rows |
| A session that the editor deletes | It goes with its log into the trash of the system, by the line `remove` | 84. Hidden from the list alone (55): he believes that it is gone |
| An agent that is paused, or that misses something outside, such as a model | It is told once as a message, with the command that ends it, and the request ends (`settles`), since many editors send nothing while one is open | 87. A question with one answer (40): a form that nobody can fill in, since what is missing ends it. The request stays open (30): he cannot type the command |
| What a command writes | A terminal, by `_meta`, where the editor names `terminal_output` there, as Zed does. Else the whole as text | 90. Text for all (40): Zed 1.33 then draws the command alone, and nothing opens it |

- The official documents answer with Markdown: `page("https://agentclientprotocol.com/protocol/v1/prompt-turn.md")`.
- A real agent with no key and no cost: `opencode acp` offers models that end in `-free`, so `acp/opencode/opencode/deepseek-v4.1-flash-free` plays `models.py` whole in 5 s, with a file that it writes and a second ask in the same session.
- A real client with no window: `npx -y acpx@latest --agent "python3 editor.py" ...`. `client.py` is an editor and an agent made of the official SDK, and `check.py` plays both.
- A real Zed with no screen of a person: Linux, `Xvfb`, `ZED_ALLOW_EMULATED_GPU=1` with `lvp` of Mesa, and `xdotool`. Its `No changes to review` stands for each agent that writes files itself.
- Play it as `uv run .. check.py` and not as `uv run .. python check.py`: that passes over the dependencies in its head, so the agent of the check cannot import `acp`, and the play only says that `painted 1` never shows.
- `models.py` reads what it owes from the words of a `turn`, since `ask.json` has no field for it. A change of these words breaks it in silence: play `any-client.agents` after each.
