"""An editor and an agent for the check, made of the official SDK of the protocol, so that somebody else says what the protocol is."""
import asyncio, base64, os, pathlib, sys, acp

def words(text): return acp.schema.TextContentBlock(type="text", text=text)
def says(text): return acp.schema.AgentMessageChunk(session_update="agent_message_chunk", content=words(text))

class Editor(acp.Client):
  def __init__(self): self.heard = []
  async def session_update(self, session_id, update, **_): self.heard.append(update)
  async def request_permission(self, session_id, tool_call, options, **_): return acp.RequestPermissionResponse(outcome={"outcome": "selected", "optionId": options[0].option_id})
  def text(self, who="agent"): return "".join(one.content.text for one in self.heard if one.session_update == f"{who}_message_chunk")
  def those(self, kind): return [one for one in self.heard if one.session_update == kind]

async def main():
  editor, here = Editor(), os.getcwd()
  def opens(): return acp.spawn_agent_process(editor, "/usr/bin/python3", "-B", str(pathlib.Path(__file__).parent / "editor.py"), env=dict(os.environ), transport_kwargs={"stderr": None})
  async with opens() as (furb, _):
    can = (await furb.initialize(protocol_version=1, client_capabilities=acp.schema.ClientCapabilities(field_meta={"terminal_output": True}))).agent_capabilities
    assert can.prompt_capabilities.image and can.load_session
    talk = await furb.new_session(cwd=here, mcp_servers=[])
    id, option = talk.session_id, {one.id: one for one in talk.config_options}
    say = lambda *blocks: asyncio.wait_for(furb.prompt(session_id=id, prompt=[*blocks]), 60)
    image = base64.b64encode(pathlib.Path(sys.argv[1]).read_bytes()).decode()
    ended = await say(words("Look at this"), acp.schema.ImageContentBlock(type="image", mime_type="image/gif", data=image))
    assert ended.stop_reason == "end_turn" and "It is red: True" in editor.text(), [ended, *editor.heard]
    assert any(one.content and one.content[0].type == "diff" and one.content[0].new_text == "one" for one in editor.those("tool_call_update"))
    assert "a line of it" in str([one.field_meta for one in editor.those("tool_call_update")])
    assert ("Paint it red? Yes", "completed") in [(one.title, one.status) for one in editor.those("tool_call_update")]
    assert editor.those("usage_update")[-1].used > 0 and editor.those("available_commands_update")
    print("it works, asks and answers")
    await say(words("Go on"))
    assert editor.text().endswith("Which color?"), editor.text()
    await say(words("blue"))
    assert editor.text().endswith("So blue"), editor.text()
    long = asyncio.create_task(say(words("Take long")))
    while not any(one.title == "sleep 77" for one in editor.those("tool_call")): await asyncio.sleep(0.1)
    await furb.cancel(session_id=id)
    assert (await long).stop_reason == "cancelled"
    print("the next words answer a question, and he can stop it")
    levels = [one.value for one in next(one for one in (await furb.set_config_option(config_id="model", session_id=id, value="quill-small")).config_options if one.id == "effort").options]
    now = (await furb.set_config_option(config_id="effort", session_id=id, value=levels[-1])).config_options
    assert [one.current_value for one in now] == ["quill-small", levels[-1]]
    print("he sets the model and its effort")
  editor.heard = []
  async with opens() as (furb, _):
    await furb.initialize(protocol_version=1)
    those = (await furb.list_sessions(cwd=here)).sessions
    assert id in [one.session_id for one in those], those
    await furb.load_session(cwd=here, session_id=id, mcp_servers=[acp.schema.McpServerStdio(name="desk", command="true", args=[], env=[])])
    assert "Look at this" in editor.text("user") and "So blue" in editor.text()
    assert any("a line of it" in str(one.content) and one.status == "completed" for one in editor.those("tool_call_update"))
    while "uael/furb-mcp" not in editor.text(): await asyncio.sleep(0.1)  # that kit is not here
    await furb.delete_session(session_id=id)
    assert id not in [one.session_id for one in (await furb.list_sessions(cwd=here)).sessions]
    print("he opens it again, and deletes it")

class Painter(acp.Agent):
  """It remembers how often it was asked in its one session."""
  def on_connect(self, conn): self.conn = conn
  async def initialize(self, protocol_version, **_): return acp.InitializeResponse(protocol_version=1, agent_capabilities={"sessionCapabilities": {"resume": {}}})
  async def new_session(self, cwd, **_): pathlib.Path("asked").write_text(""); return acp.NewSessionResponse(session_id="wall")
  async def resume_session(self, cwd, session_id, **_): return acp.schema.ResumeSessionResponse()
  async def prompt(self, prompt, session_id, **_):
    with open("asked", "a") as file: file.write("x")
    await self.conn.session_update(session_id, says("Let me look."))
    await self.conn.session_update(session_id, acp.schema.ToolCallStart(session_update="tool_call", tool_call_id="1", title="paint"))
    times = len(pathlib.Path("asked").read_text())
    await self.conn.session_update(session_id, says(str(times) if "waits for int" in prompt[0].text else f"painted {times}"))
    return acp.PromptResponse(stop_reason="end_turn")

asyncio.run(acp.run_agent(Painter()) if sys.argv[1] == "agent" else main())
