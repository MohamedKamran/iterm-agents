# iterm-agents

An iTerm2 setup where links open as popups and your AI agents can use the terminal like you do.

- **Theme**: light and dark colors that follow macOS, MesloLGS NF font, normal slim tabs.
- **Click to popup**: Cmd+click a file, image, PDF or link and it opens over your current tab.
- **Agent control**: Claude Code, Codex, Grok and Gemini (Antigravity) can work as a team in visible panes, open tabs, splits and whole layouts, talk to each other, and see what you have open in Neovim.

## Install

You need macOS, Python 3.9+ and iTerm2 3.7.10 or later (older versions lack floating panes).

```sh
brew install --cask font-meslo-for-powerlevel10k
git clone https://github.com/MohamedKamran/iterm-agents && cd iterm-agents
python3 install.py
```

Then open a new iTerm2 window and start new agent sessions. macOS may ask whether an app can control iTerm; click Allow.

| Option | What it does |
|---|---|
| `--allow` | Lets agents run `iterm` without asking. Read [Security](#security) first. |
| `--prompt` | Also installs the Powerlevel10k prompt config (your old `~/.p10k.zsh` is backed up) |
| `--no-settings` | Only installs files and leaves iTerm2's settings alone |
| `--uninstall` | Removes it again |

`--prompt` needs [Powerlevel10k](https://github.com/romkatv/powerlevel10k#installation) itself. Neovim and ffmpeg are optional.

## What opens where

| Cmd+click | Opens in |
|---|---|
| Text, code, folder | Neovim, at the line number |
| Image | the popup itself; any key closes it |
| Web page, PDF, SVG | iTerm2's browser |
| Video, audio | `ffplay`, in its own window |
| Programs | Finder, never launched |

To use your normal browser instead:

- Click **`[ ↗ open in browser ]`** above the popup's top right corner. It opens the link you clicked, even if you have since moved to another page.
- **Option+Cmd+click** a link to open it there directly.
- **Cmd+right-click** a link for iTerm2's preview, which has an "Open in Safari" (or whichever browser is your default) button.

## Agents

Just ask in plain words: "run the server in a split", "ask codex to review this", "look at what I have open in vim". Or use it yourself:

```sh
iterm split right "npm run dev"
iterm ask codex "review the diff" --wait      # message another agent
iterm btw claude "what are you working on?"   # side question, doesn't stop its work
iterm side gemini "explain this error"        # new agent in a popup
iterm vim                                     # what's open in Neovim
```

### Teams

Ask any of them: "make a team of codex, gemini and grok to find why login is slow". The one you ask leads: it gives each agent a task in its own pane of a new tab, waits for their reports, can challenge them, and combines the answers. The commands behind it:

```sh
iterm swarm start login -g "Find why login is slow" \
    -a "codex@high: profile the queries" \
    -a "ideas=gemini@high: list unusual causes" \
    -a "skeptic=claude: try to disprove the theories"
iterm swarm wait login                        # prints every report once all are done
iterm swarm say login skeptic "check the cache theory too"
iterm swarm stop login                        # closes the panes, keeps the reports
```

Each task is `[ROLE=]AGENT[/MODEL][@EFFORT]: TASK`. Agents waiting on a trust or approval question show as `NEEDS USER`; answer those yourself. Prompts and reports are kept in `~/.config/iterm-open/swarms`, also after uninstalling, until you delete them.

### Layouts

A layout is a list of tabs:

```sh
iterm layout - <<'EOF'
[{"name": "agents", "split": "right", "panes": [
    {"split": "down", "panes": ["claude", "codex"]},
    {"split": "down", "panes": ["grok", "agy"]}]},
 {"name": "code", "split": "right", "panes": ["nvim .", "claude"]}]
EOF
```

`iterm --help` lists everything.

## What it changes

- Adds `iterm` and `iterm-open` to `~/.local/bin`, and a private Python environment in `~/.config/iterm-open`
- Adds the profiles Agent Terminal (made the default), Popup and Popup Browser. Your own profiles aren't edited.
- Sets iTerm2's URL handler, turns on its Python API, and binds Cmd+right-click to its web preview
- Installs iTerm2's official browser plugin after checking its signature
- Adds a marked section to the global instructions of the agents you have

Files it edits are backed up in `~/.config/iterm-open/backup`. After uninstalling, pick your old default profile again in iTerm2's settings. If you used `--prompt`, restore your old `~/.p10k.zsh` from the backup folder.

## Security

`iterm` can type any command into a normal terminal. With `--allow`, an agent can therefore get around its own sandbox and approval prompts. Without it, each agent follows its usual approval rules.

- `iterm ask` and `iterm btw` refuse to type into a pane they detect is showing an approval or trust question. This is pattern matching, not a guarantee, and `iterm send` doesn't check.
- Agents can read any pane and any file open in Neovim. `iterm vim` hides the contents of `.env` files only.
- Teams and agents messaging each other use quota on each agent.

## License

MIT
