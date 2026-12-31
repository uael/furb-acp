# /// script
# dependencies = ["pyte", "agent-client-protocol"]
# ///
"""The stories of acp, each with its planted fault."""
import pathlib, sys
from play import prove
here = pathlib.Path(__file__).parent

prove(str(here), {
  "any-client.acp": (r"""acp real 9 | An editor that speaks ACP drives furb
$ echo R0lGODdhAQABAIAAAP///////ywAAAAAAQABAAACAkQBADs= | base64 -d > red.gif; echo none > ~/token; printf '\n[kits.maker]\nfrom = "%s"\nplays = "%s"\n' $R/check/maker $P >> $FURB_HOME/furb.toml
do {"do": "set", "name": "kits.providers.accounts", "value": [{"name": "main", "of": "quill", "token": {"file": "~/token"}}], "place": "person"}
model await write("a.txt", "one")\nawait bash("echo a line of it")\nc = await ask(bool, "Paint it red?", "@people")\nsay(f"It is red: {c}")
model c = await ask(str, "Which color?", "@people")\nsay(f"So {c}")
model await bash("sleep 77")
$ PYTHON -B $FURB_HOME/kits/acp/client.py red.gif
see it works, asks and answers
see the next words answer a question, and he can stop it
see he sets the model and its effort
see he opens it again, and deletes it
read [image 
""".replace("PYTHON", sys.executable), ('if n is not None: furb.say("answer"', 'if None: furb.say("answer"')),
  "any-client.own": (r"""acp real 2 | An agent of his own that npx begins stands in the list
$ printf '#!/bin/sh\n' > ../npx; chmod +x ../npx; echo '{"settings": {"agents": {"mine": "npx -y mine"}}}' | PATH="$(cd ..; pwd):$PATH" python3 -B $FURB_HOME/kits/acp/models.py models
see acp/mine": {"model": "another""", (" and name not in own", "")),
  "any-client.lost": (r"""acp real 2 | An editor that finds no furb says what to set
$ FURB=../none python3 -B $FURB_HOME/kits/acp/editor.py < /dev/null 2>&1; true
see does not find furb""", ("except OSError: sys.exit('This", "except KeyError: sys.exit('This")),
  "any-client.agents": ("""acp window 9 | An agent of another maker answers in a session, works there with its own tools, and remembers
do {"do": "set", "name": "kits.acp.agents", "value": {"painter": "PYTHON -B HERE/client.py agent"}, "place": "person"}
run me.model = "acp/painter"
open 120x40
type Paint it
key enter
see/40 painted 1
see/20 Done
gone Let me look
$ furb ask main "How often?" --type int
see 2
holds grep '"waits": ""' ../h/sessions/*/jobs/reply*/out
""".replace("PYTHON", sys.executable).replace("HERE", str(here)), ('**agent.call(way,', '**agent.call("none",')),
})
