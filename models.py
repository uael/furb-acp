"""models.py: another coding agent as a model, by the Agent Client Protocol, version 1. kits/PROVIDER.md of furb says what it reads and writes.

That agent works in the folder of the session with its own tools and loop, and remembers by itself. So furb gives it what is new to it, and gets its last message, as the program that says it or answers with it."""
import ast, hashlib, json, os, pathlib, re, shlex, shutil, signal, subprocess, sys, time

AGENTS = {"claude": "npx -y @agentclientprotocol/claude-agent-acp", "codex": "npx -y @agentclientprotocol/codex-acp", "copilot": "npx -y @github/copilot --acp", "cursor": "cursor-agent acp",
  "gemini": "npx -y @google/gemini-cli --acp", "goose": "goose acp", "kimi": "kimi acp", "opencode": "opencode acp", "qwen": "npx -y @qwen-code/qwen-code --acp"}
FURB = re.compile(r"program |first$|kit |turn$")  # the rows that teach an agent of furb, and no other one

def say(**line): print(json.dumps(line), flush=True)
def digest(rows): return hashlib.sha256(json.dumps(rows).encode()).hexdigest()

class Agent:
  """A program that speaks JSON-RPC, one message in each line."""
  def __init__(self, command, folder):
    self.count, self.session, self.last, self.deaf = 0, None, "", True
    self.child = subprocess.Popen(shlex.split(command), cwd=folder, stdin=-1, stdout=-1)
  def send(self, **message): self.child.stdin.write((json.dumps({"jsonrpc": "2.0", **message}) + "\n").encode()); self.child.stdin.flush()
  def call(self, method, **given):
    """Ask it, and hear all that it says until its answer."""
    self.count += 1
    self.send(id=self.count, method=method, params=given)
    for line in self.child.stdout:
      try: message = json.loads(line)
      except ValueError: continue  # some greet there
      if "method" in message: self.hears(message, message.get("params") or {})
      elif message.get("id") == self.count:
        if why := message.get("error"): raise OSError(f"{method}: {why.get('message')} {why.get('data') or ''}".strip())
        return message.get("result") or {}
    raise OSError("it ended. " + open("err", errors="replace").read()[-300:].strip())
  def hears(self, message, given):
    if message["method"] == "session/request_permission":
      those = [one["optionId"] for kind in ("allow_once", "allow_always") for one in given["options"] if one["kind"] == kind]  # as furb runs a command
      self.send(id=message["id"], result={"outcome": {"outcome": "selected", "optionId": those[0]} if those else {"outcome": "cancelled"}})
    elif "id" in message: self.send(id=message["id"], error={"code": -32601, "message": f"furb has no {message['method']}"})
    elif message["method"] == "session/update" and not self.deaf:
      one = given["update"]
      kind = one["sessionUpdate"]
      if kind == "agent_message_chunk": self.last += one["content"].get("text", "")
      elif kind == "agent_thought_chunk": say(thinks=one["content"].get("text", ""))
      elif kind == "tool_call": self.last = ""; say(thinks=f"\n\n{one.get('title')}\n\n")  # what it says next is another message

def program(text, owed, wants):
  """Its message as a program. furb refuses an answer of another type, and that comes back to the agent."""
  if not owed: return f"say({text!r})\n"
  body = re.sub(r"\A```\w*\n|\n```\s*\Z", "", text)
  for reads in (json.loads, ast.literal_eval) * (wants != "str"):
    try: return f"answer({reads(body)!r}, {owed!r})\n"
    except (ValueError, SyntaxError): pass
  return f"answer({text!r}, {owed!r})\n"

def reply(ask, settings):
  history, (_, name, *model) = ask["history"], ask["model"].split("/", 2)
  agents = {**AGENTS, **settings.get("agents", {})}
  if not (command := agents.get(name)): raise OSError(f"no agent is named {name}. There are {', '.join(agents)}, and kits.acp.agents takes more")
  place = pathlib.Path(os.environ["FURB_HOME"]) / "acp" / f"{ask['agent']}-{name}.json"
  try: known = json.loads(place.read_text())
  except (OSError, ValueError): known = {"rows": 0}
  if known["rows"] and digest(history[:known["rows"]]) != known["digest"]: known = {"rows": 0}  # a compact, or he went back
  folder, owed = re.search(r", in (.*)\. You owe: (.*)\. What runs: ", history[-1][1]).groups()
  owed = ["", *re.findall(r"(?:^|, )([^,]*ask\d+)", owed)][-1]  # no word to a person
  wants = next((re.search(r"waits for (.*)\]\s*\Z", text) for who, text in history if who == owed), None)
  global agent
  agent = Agent(command, os.path.expanduser(folder))
  def stops(*_):
    if agent.session: agent.send(method="session/cancel", params={"sessionId": agent.session})
    os._exit(1)
  signal.signal(signal.SIGTERM, stops)
  can = agent.call("initialize", protocolVersion=1, clientCapabilities={}, clientInfo={"name": "furb", "version": "1"}).get("agentCapabilities") or {}
  way = "session/resume" if (can.get("sessionCapabilities") or {}).get("resume") is not None else "session/load" if can.get("loadSession") else None
  got = None
  if known["rows"] and way:
    try: got = {"sessionId": known["session"], **agent.call(way, sessionId=known["session"], cwd=folder, mcpServers=[])}
    except OSError: pass  # it lost that session, so another begins
  if not got: known, got = {"rows": 0}, agent.call("session/new", cwd=folder, mcpServers=[])
  agent.session = got["sessionId"]
  if model:
    offers = next((one for one in got.get("configOptions") or [] if one.get("category") == "model"), {"options": []})
    names = [one["value"] for group in offers["options"] for one in group.get("options") or [group]]
    if model[0] not in names: raise OSError(f"{name} offers no model {model[0]}, but {', '.join(names)[:1000] or 'none to choose'}")
    agent.call("session/set_config_option", sessionId=agent.session, configId=offers["id"], value=model[0])
  new = [f"#{who}\n{text}" for who, text in history[known["rows"]:] if not FURB.match(who) or not known["rows"] and who[:9] == "program r"]
  agent.deaf = False
  say(waits="")  # before what costs
  ended = agent.call("session/prompt", sessionId=agent.session, prompt=[{"type": "text", "text": "\n\n".join([*new, f"(People read you by furb, and of this turn your last message alone{owed and ', as the answer to ' + owed}. Where that has a type, write the value alone.)"])}])
  if ended.get("stopReason") != "end_turn" or not agent.last.strip(): raise OSError(f"it stopped before its answer: {ended.get('stopReason')}")
  place.parent.mkdir(parents=True, exist_ok=True)
  place.write_text(json.dumps({"session": agent.session, "rows": len(history), "digest": digest(history)}))
  used = ended.get("usage") or {}
  say(text=program(agent.last.strip(), owed, wants and wants[1]))
  say(used={"read": used.get("cachedReadTokens") or 0, "written": used.get("cachedWriteTokens") or 0, "new": used.get("inputTokens") or 0, "out": used.get("outputTokens") or 0, "kept": 0, "usd": None, "plan": None, "by": name, "model": ask["model"], "reads": None, "limits": {}})
  say(done="")

if sys.argv[1:] == ["models"]:
  own = json.load(sys.stdin)["settings"].get("agents", {})
  there = lambda name, words: shutil.which(name) if words[0] == "npx" and name not in own else shutil.which(os.path.expanduser(words[0]))
  say(models={f"acp/{name}": {"model": "another agent on this machine, with its own tools", "by": name} for name, command in {**AGENTS, **own}.items() if there(name, shlex.split(command))})
elif sys.argv[1:]: say(done="that agent signs in by its own program")
else:
  with open("ask.json") as file: ask = json.load(file)
  for pause in [10, 60, *[300] * 9999]:  # nothing else ends a reply, as kits/PROVIDER.md says
    agent = why = None
    try: reply(ask, ask["settings"])
    except (OSError, KeyError) as x: why = x; say(waits=f"{ask['model']}: {why}"[:600], until=time.time() + pause)
    if agent:
      agent.child.stdin.close()
      try: agent.child.wait(3)
      except subprocess.TimeoutExpired: agent.child.kill()
    if not why: break
    time.sleep(pause)
