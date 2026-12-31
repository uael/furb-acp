#!/usr/bin/env python3
"""editor.py: furb as the agent of an editor that speaks the Agent Client Protocol, version 1, on stdin and stdout.

`furb link` carries each line to the daemon, so what the editor opens is a session of furb: it stands in the window too, and goes on when the editor is closed."""
import base64, hashlib, json, os, pathlib, queue, re, subprocess, sys, threading, time, uuid

HOME = pathlib.Path(os.environ.get("FURB_HOME") or pathlib.Path.home() / ".furb")
KINDS = {"bash": "execute", "read": "read", "write": "edit", "ask": "think", "page": "fetch"}
OWN = {"answer", "reply", "run", "stop", "pause", "resume", "look", "furb", "kit"}  # what he sees by itself, or never
events, sessions, waits, kits, terminals = queue.Queue(), {}, {}, set(), []  # waits: what the editor was asked, by its id

def reads(whom, stream):
  for line in stream:
    try: events.put((whom, json.loads(line)))
    except ValueError: pass
  events.put((whom, None))
def begins(whom, stream): threading.Thread(target=reads, args=(whom, stream), daemon=True).start()

def send(**message): print(json.dumps({"jsonrpc": "2.0", **message}), flush=True)
def fails(rpc, why, code=-32603): send(id=rpc, error={"code": code, "message": why})
def words(text): return {"type": "text", "text": text}
def shown(text): return {"content": [{"type": "content", "content": words(text)}]} if text else {}
def wrote(kind, name, whole, new, **ends):
  """What a call wrote: each new part for an editor with a terminal for a command, else the whole."""
  return {"_meta": {"terminal_output": {"terminal_id": name, "data": new}, **ends}} if kind == "bash" and terminals else shown(whole)
def first(text): return (text.strip().split("\n") or [""])[0][:100]

class Furb:
  """The link to the daemon. What it did not answer is said again over the next link, since a line counts once."""
  def __init__(self): self.open = {}; self.links()
  def links(self):
    self.came = False
    try: self.link = subprocess.Popen([os.environ.get("FURB") or "furb", "link"], stdin=-1, stdout=-1, text=True)
    except OSError: sys.exit('This editor does not find furb. Put "env": {"FURB": "/path/to/furb"} beside "args" in its settings')
    begins("furb", self.link.stdout)
  def say(self, do, id="", then=lambda got, why: None, **more):
    line = {"key": uuid.uuid4().hex, "do": do, **({"in": id} if id else {}), **more}
    self.open[line["key"]] = line, then
    self.put(line)
    return line["key"]
  def put(self, line):
    try: self.link.stdin.write(json.dumps(line) + "\n"); self.link.stdin.flush()
    except OSError: pass
  def hears(self, line):
    (kind, got), = line.items()
    if kind[:3] == "kit" and not self.came:  # kits in furb 0.5.0
      if not kits: kits.update(["", *[k["name"] for k in got]]); begins("editor", sys.stdin)
      self.came = True
    elif kind in ("kept", "given", "refused") and got["key"] in self.open: self.open.pop(got["key"])[1](got.get("value", got.get("row")), got.get("why", ""))
    elif kind == "state" and got["id"] in sessions: sessions[got["id"]].stands(got)
    elif kind == "rows" and got["in"] in sessions:
      for r in got["rows"]: sessions[got["in"]].row(r)
    elif kind == "grows" and got["in"] in sessions: sessions[got["in"]].grows(got["name"], got["text"], got.get("thinks"), got["from"])
  def lost(self):
    if not self.came: sys.exit("furb does not start")
    time.sleep(0.5)
    self.links()
    for s in sessions.values(): s.follows()
    for line, _ in [*self.open.values()]: self.put(line)

class Session:
  def __init__(self, id, rpc, given, new=False, past=False):
    self.id, self.rpc, self.given, self.new, self.state, self.last = id, rpc, given, new, {}, 0
    self.turns, self.calls, self.asked, self.own, self.had, self.spoke = [], {}, {}, set(), {}, None  # a turn: request, row, whether a model reads it
    sessions[id] = self
    furb.say("models", id, lambda got, why: self.takes(got or [], past))
  def takes(self, models, past):
    self.models = models
    self.past(1 << 53, []) if past else self.follows(1)
  def past(self, before, later):
    """All that was said, page by page, for an editor that opens it again."""
    def comes(got, why):
      if why: return self.gone(why)
      rows = got["rows"] + later
      if got["rows"] and not got.get("first"): return self.past(got["rows"][0]["row"], rows)
      for r in rows:
        if r["did"] == "back": rows = [one for one in rows if not r["to"] <= one["row"] < r["row"]]
      for r in rows: self.row(r, True)
      self.follows()
    furb.say("past", self.id, comes, before=before, most=500)
  def follows(self, most=0): furb.say("open", self.id, lambda got, why: why and self.gone(why), **({"after": self.last} if self.last else {"most": most}))
  def gone(self, why):
    sessions.pop(self.id, None)
    if self.rpc is not None: fails(self.rpc, why, -32002)

  def tell(self, what, **more): send(method="session/update", params={"sessionId": self.id, "update": {"sessionUpdate": what, **more}})
  def chunk(self, who, text, id):
    """A part of what somebody says. An editor joins them, so an empty line parts two messages."""
    if self.spoke and self.spoke[0] == who and self.spoke[1] != id: text = "\n\n" + text
    self.spoke = who, id
    self.tell(who + "_chunk", content=words(text), messageId=id)
  def row(self, r, past=False):
    self.last = max(self.last, r["row"])
    did, name = r["did"], r.get("name", "")
    if did == "said" and r["who"][:1] == "@" and r.get("key") not in self.own: self.chunk("user_message", r["text"], f"said{r['row']}")
    elif did == "told" and r.get("fault"): self.chunk("agent_thought", r["fault"]["why"], f"fault{r['row']}")
    elif did == "call" and r["by"][:5] not in ("", "first"): self.begun(name, r["kind"], r["words"], r)
    elif did == "ended" and name in self.calls:
      of, why, value = self.calls.pop(name), r.get("error", ""), r.get("value")
      said = "\n".join(filter(None, (value.rstrip() if of == "bash" and isinstance(value, str) else "", why)))
      self.tell("tool_call_update", toolCallId=name, status="failed" if why else "completed", **({"title": of(value)} if callable(of) and not why else {}), **wrote(of, name, said, said.encode()[self.had.get(name, (0,))[0]:].decode(errors="ignore"), terminal_exit={"terminal_id": name, "exit_code": int(bool(why))}))
  def begun(self, name, kind, given, r):
    if kind == "say":
      if given[0][:1] in ("", "@"): self.chunk("agent_message", given[2], name)
      return
    if kind in OWN or kind == "ask" and given[0][:1] == "@": return
    self.calls[name], self.spoke = kind, None
    more = {"title": first(given[0]) if kind == "bash" else f"{kind} {first(' '.join(one for one in given if isinstance(one, str)))}"}
    if kind == "bash" and terminals: more.update(content=[{"type": "terminal", "terminalId": name}], _meta={"terminal_info": {"terminal_id": name}})
    if kind in ("read", "write"):
      path = os.path.join(given[1 if kind == "read" else 2], os.path.expanduser(given[0]))
      more = {"title": f"{kind.capitalize()} {given[0]}", "locations": [{"path": path}]}
    self.tell("tool_call", toolCallId=name, kind=KINDS.get(kind, "other"), status="in_progress", **more)
    if kind == "write":
      def differs(got, why): got and self.tell("tool_call_update", toolCallId=name, content=[{"type": "diff", "path": path, "oldText": got["words"][3] or None, "newText": got["words"][1] or ""}])
      furb.say("whole", self.id, differs, row=r["row"]) if r.get("left") else differs(r, "")
  def grows(self, name, text, thinks, at):
    """What a model thinks and what a command writes, while no row holds it."""
    data, (had, tail) = text.encode(), self.had.get(name, (0, ""))
    text = data[max(0, had - at):].decode(errors="ignore")
    self.had[name] = max(had, at + len(data)), (tail + text)[-4000:]
    if text and thinks: self.chunk("agent_thought", text, name)
    elif text and name in self.calls: self.tell("tool_call_update", toolCallId=name, **wrote(self.calls[name], name, self.had[name][1], text))

  def stands(self, state):
    was, self.state = self.state, state
    if self.rpc is not None:
      send(id=self.rpc, result={**({"sessionId": self.id} if self.new else {}), "configOptions": self.options()})
      self.rpc = None
      self.serves(self.given.get("mcpServers"))
    elif state["model"] != was["model"]: self.tell("config_option_update", configOptions=self.options())
    if state["window"] and (state["used"], state["window"]) != (was.get("used"), was.get("window")): self.tell("usage_update", used=state["used"], size=state["window"])
    if title(state) != title(was): self.tell("session_info_update", title=title(state))
    if state["commands"] != was.get("commands"): self.tell("available_commands_update", availableCommands=[{"name": c["name"], "description": c["about"], **({"input": {"hint": " ".join(w["name"] for w in c["words"])}} if c["words"] else {})} for c in state["commands"]])
    names = {q["name"] for q in state["asks"]}
    for name in [name for name in self.asked if name not in names]:
      if (id := self.asked.pop(name)) in waits: del waits[id]; send(method="$/cancel_request", params={"requestId": id})
    for q in state["asks"]:
      if q["name"] not in self.asked: self.asks(q)
    self.settles()
  def settles(self):
    """End the request of the editor once the agent rests, or waits for words of the person."""
    s = self.state
    if not self.turns or any(row is None or (s["read"] if reads and s["does"] in ("rests", "asks") else s["row"]) < row for _, row, reads in self.turns) or s["does"] in ("works", "waits", "opens") or s["does"] == "asks" and all(self.asked.values()): return
    if s["does"] in ("paused", "halted"): self.chunk("agent_message", s.get("why") or "This session is paused. /resume lets it go on.", f"why{s['row']}")
    self.ends("end_turn")
  def ends(self, why):
    for rpc, *_ in self.turns: send(id=rpc, result={"stopReason": why})
    self.turns = []
  def asks(self, q):
    """A question with few answers is a card of the editor. Any other one is a message, which the next words answer."""
    form, name = q["form"], q["name"]
    those = form.get("options", []) if form["kind"] == "one" else [{"value": True, "label": "Yes"}, {"value": False, "label": "No"}] if form["kind"] == "yes" else []
    if not those or not self.turns:
      self.asked[name] = ""
      return self.chunk("agent_message", "\n".join([q["text"], *[f"- {one['label']}" for one in those or form.get("options", [])]]), name)
    self.asked[name], title = f"furb-{name}-{self.id}", first(q["text"])
    self.calls[name] = lambda value: f"{title} {next((one['label'] for one in those if one['value'] == value), value)}"
    def chosen(got):
      n = (got.get("outcome") or {}).get("optionId")
      if n is not None: furb.say("answer", self.id, name=name, value=those[int(n)]["value"])
    waits[self.asked[name]] = chosen
    send(id=self.asked[name], method="session/request_permission", params={"sessionId": self.id, "toolCall": {"toolCallId": name, "title": title, "kind": "other", "status": "pending", **shown(q["text"] if q["text"].strip() != title else "")},
      "options": [{"optionId": str(n), "name": one["label"], "kind": "reject_once" if one["value"] is False else "allow_once"} for n, one in enumerate(those)]})

  def prompt(self, rpc, blocks):
    turn, text = [rpc, None, False], said(blocks)
    self.turns.append(turn)
    def kept(got, why):
      if why: self.turns = [one for one in self.turns if one is not turn]; return fails(rpc, why)
      turn[1] = got
      self.settles()
    def ran(got, why):
      if got or why: self.chunk("agent_message", str(got or why), rpc_)
      turn[1] = 0
      self.settles()
    rpc_ = f"command{rpc}"
    q = next((q for q in self.state["asks"] if self.asked.get(q["name"]) == ""), None)
    if code := self.code(text): furb.say("run", self.id, ran, code=code)
    elif q: furb.say("answer", self.id, kept, name=q["name"], value=typed(q["form"], text))
    else:
      turn[2] = True
      self.own.add(furb.say("say", self.id, kept, text=text))
  def code(self, text):
    """A command as the program that it is: each word fills an argument, and the last one takes all that is left."""
    name, _, rest = text[1:].partition(" ")
    if text[:1] != "/": return ""
    if name in ("pause", "resume", "stop"): return f"{name}({rest.strip()!r})"
    given = next((c["words"] for c in self.state["commands"] if c["name"] == name), None)
    if given is None: return ""
    def value(w, word): return str(word in ("yes", "on")) if word in ("yes", "on", "no", "off") and word not in w["choices"] else word if re.fullmatch(r"-?\d+(\.\d+)?", word) and w["type"] != "str" else repr(word)
    return f"{name}({', '.join(map(value, given, rest.split(None, max(0, len(given) - 1))))})"
  def cancels(self):
    if self.turns: furb.say("run", self.id, code="stop()")
    self.ends("cancelled")

  def model(self):
    """The model and its effort, one name in furb."""
    name, _, level = self.state["model"].rpartition("/")
    return (name, level) if level in self.efforts(name) else (self.state["model"], "")
  def efforts(self, name): return next((m["efforts"] for m in self.models if m["name"] == name), [])
  def options(self):
    name, level = self.model()
    efforts = self.efforts(name)
    def option(id, title, of, now, values): return {"id": id, "name": title, "category": of, "type": "select", "currentValue": now, "options": values}
    return [option("model", "Model", "model", name, [{"value": m["name"], "name": m["name"], "description": m.get("why") or m.get("version") or ""} for m in [*self.models, *[{"name": name}] * all(m["name"] != name for m in self.models)]]),
      *[option("effort", "Effort", "thought_level", level or "default", [{"value": one, "name": one.capitalize()} for one in ["default", *efforts]])] * bool(efforts)]
  def sets(self, rpc, key, value):
    name, level = self.model()
    if key == "model": name, level = value, level if level in self.efforts(value) else ""
    else: level = "" if value == "default" else value
    now = "/".join(filter(None, (name, level)))
    def done(got, why):
      if why: return fails(rpc, why)
      self.state["model"] = now
      send(id=rpc, result={"configOptions": self.options()})
    furb.say("run", self.id, done, code=f"me.model = {now!r}")
  def serves(self, servers):
    """The servers of tools that the editor names count in this session alone, by the kit mcp."""
    if not servers: return
    pairs = lambda those: {one["name"]: one["value"] for one in those or []}
    those = {s["name"]: {"url": s["url"], "headers": pairs(s.get("headers"))} if "url" in s else {"command": s["command"], "args": s.get("args", []), "env": pairs(s.get("env"))} for s in servers}
    def told(got, why): why and self.chunk("agent_message", f"The MCP servers of this editor stay out: {why}", "servers")
    def turned(got, why):
      if why: self.chunk("agent_message", "The MCP servers of this editor need one more kit. Type /install uael/furb-mcp, then open this session again", "servers")
      else: furb.say("set", self.id, told, name="kits.mcp.servers", value=those, place="session")
    furb.say("set", self.id, turned, name="kits.mcp.on", value=True, place="session")

def title(state): return state.get("first") or state.get("name")
def said(blocks):
  """What the person wrote, as in the window: a file as @path, an image as ![name](path)."""
  out = []
  for one in blocks:
    of = one.get("resource") or {}
    if one["type"] == "text": out.append(one["text"])
    elif one["type"] == "resource_link": out.append("@" + one["uri"][7:] if one["uri"][:7] == "file://" else one["uri"])
    elif of.get("text") is not None: out.append(f"\n{of['uri']}:\n```\n{of['text']}\n```\n")
    elif one["type"] == "image":
      data = base64.b64decode(one["data"])
      path = HOME / "images" / f"{hashlib.sha256(data).hexdigest()[:16]}.{one['mimeType'].split('/')[-1]}"
      path.parent.mkdir(parents=True, exist_ok=True)
      path.write_bytes(data)
      out.append(f"\n![{path.name}]({path})\n")
  return "".join(out).strip()
def typed(form, text):
  """The words of a person as the value that a question asks for. The daemon refuses what does not fit."""
  kind = form["kind"]
  if kind == "many": return [typed({**form, "kind": "one"}, one.strip()) for one in text.split(",")]
  if kind == "yes": return text.strip().lower() in ("yes", "y", "ok", "true")
  if kind == "one": return next((one["value"] for one in form["options"] if text.strip() in (one["label"], str(one["value"]))), text)
  try: return text if kind == "text" else json.loads(text)
  except ValueError: return text

def asked(rpc, method, given):
  """One request of the editor."""
  s = sessions.get(given.get("sessionId"))
  if method == "initialize":
    if '"terminal_output": true' in json.dumps(given): terminals.append(True)
    send(id=rpc, result={"protocolVersion": 1, "agentInfo": {"name": "furb", "version": "1"}, "agentCapabilities": {
      "loadSession": True, "promptCapabilities": {"image": "images" in kits, "embeddedContext": True}, "mcpCapabilities": {"http": True}, "sessionCapabilities": {"list": {}, "resume": {}, "delete": {}, "close": {}}}})
  elif method == "session/new": furb.say("begin", "", lambda got, why: fails(rpc, why) if why else Session(got["id"], rpc, given, new=True), folder=given["cwd"])
  elif method in ("session/load", "session/resume"): Session(given["sessionId"], rpc, given, past=method == "session/load")
  elif method == "session/list":
    at = given.get("cwd")
    def listed(got, why):
      if why: return fails(rpc, why)
      send(id=rpc, result={"sessions": [{"sessionId": s["id"], "cwd": s["folder"], "title": title(s), "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(s["last"]))} for s in sorted(got, key=lambda s: -s["last"]) if s["by"][:1] == "@" and (not at or s["folder"] == os.path.realpath(at))]})
    furb.say("sessions", "", listed, ended=True, **({"folder": at} if at else {}))
  elif method == "session/delete": sessions.pop(given["sessionId"], None); furb.say("remove", given["sessionId"], lambda got, why: fails(rpc, why, -32002 if "no session" in why else -32603) if why else send(id=rpc, result={}))
  elif method not in ("session/prompt", "session/cancel", "session/close", "session/set_config_option"): rpc is None or fails(rpc, f"furb has no {method}", -32601)
  elif not s: rpc is None or fails(rpc, f"{method}: no such session is open", -32002)
  elif method == "session/prompt": s.prompt(rpc, given["prompt"])
  elif method == "session/cancel": s.cancels()
  elif method == "session/close": s.cancels(); furb.say("close", s.id); del sessions[s.id]; send(id=rpc, result={})
  else: s.sets(rpc, given["configId"], given["value"])

furb = Furb()
while True:
  whom, line = events.get()
  if whom == "furb": furb.lost() if line is None else furb.hears(line)
  elif line is None: break  # the editor is closed, and its sessions go on
  elif "method" in line: asked(line.get("id"), line["method"], line.get("params") or {})
  elif line.get("id") in waits: waits.pop(line["id"])(line.get("result") or {})
furb.link.stdin.close()
