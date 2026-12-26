#!/usr/bin/env python3
"""Set up iTerm2 with the Agent Terminal theme, click-to-popup links and agent control.

  python3 install.py                install
  python3 install.py --allow        also let agents run `iterm` without asking (see README)
  python3 install.py --prompt       also install the Powerlevel10k prompt config
  python3 install.py --no-settings  only install files; don't change iTerm2's settings
  python3 install.py --uninstall    remove it again (backups are kept)
"""
import argparse
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent
HOME = Path.home()
BIN = HOME / ".local/bin"
STATE = HOME / ".config/iterm-open"
VENV_PY = STATE / "venv/bin/python"
PROFILES = HOME / "Library/Application Support/iTerm2/DynamicProfiles"
DOMAIN = "com.googlecode.iterm2"
GUID = "iterm-agents-theme"
START, END = "<!-- iterm-agents start -->", "<!-- iterm-agents end -->"
PLUGIN_URL = "https://iterm2.com/downloads/browser-plugin/iTermBrowserPlugin-1.0.zip"
PLUGIN = Path("/Applications/iTermBrowserPlugin.app")
TEAM = "H7V7XYVQ7D"  # iTerm2's own Apple developer team
CODEX_RULE = 'prefix_rule(pattern=["iterm"], decision="allow")\n'
GROK_RULES = '[permission]\nallow = ["Bash(iterm *)"]\n'

INSTRUCTIONS = {  # file: folder that shows the agent is in use
    HOME / ".claude/CLAUDE.md": HOME / ".claude",  # Grok reads this one too
    HOME / ".codex/AGENTS.md": HOME / ".codex",
    HOME / ".gemini/GEMINI.md": HOME / ".gemini",
}
JSON_RULES = {
    HOME / ".claude/settings.json": "Bash(iterm:*)",
    HOME / ".gemini/antigravity-cli/settings.json": "command(iterm)",
}


def say(text):
    print(f"  {text}")


def run(*cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)


def backup(path):
    if path.exists():
        folder = STATE / "backup"
        folder.mkdir(parents=True, exist_ok=True)
        name = str(path.relative_to(HOME)).replace("/", "_")
        shutil.copy2(path, folder / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}")


def without_block(text):
    return re.sub(rf"\n*{re.escape(START)}.*?{re.escape(END)}\n?", "\n", text, flags=re.S).lstrip("\n")


def url_command():
    # The quoted heredoc keeps a malicious URL from being run by the shell.
    return f"{BIN}/iterm-open url '\\(id?)' '\\(background)' <<'ITERM_OPEN_URL'\n\\(url)\nITERM_OPEN_URL\n"


def install_files():
    for d in (BIN, STATE, PROFILES):
        d.mkdir(parents=True, exist_ok=True)
    if not VENV_PY.exists():
        subprocess.run([sys.executable, "-m", "venv", str(STATE / "venv")], check=True)
    r = run(VENV_PY, "-m", "pip", "install", "-q", "--disable-pip-version-check", "iterm2")
    if r.returncode:
        sys.exit(f"Couldn't install the iterm2 Python package:\n{r.stderr}")
    for name in ("iterm", "iterm-open"):
        target = BIN / name
        backup(target)
        body = (REPO / "bin" / name).read_text().split("\n", 1)[1]
        target.write_text(f"#!{VENV_PY} -I\n{body}")
        target.chmod(0o755)
    for name in ("set_title.py", "button.py"):
        shutil.copy2(REPO / "lib" / name, STATE / name)
    theme = json.loads((REPO / "theme/theme.json").read_text())
    theme.update({
        "Name": "Agent Terminal", "Guid": GUID,
        "Semantic History": {"action": "command", "editor": "",
                             "text": f"{BIN}/iterm-open file '\\(id?)' \\1 \\2"},
    })
    popup = {"Name": "Popup", "Guid": "iterm-open-popup", "Custom Command": "No",
             "Dynamic Profile Parent Name": "Agent Terminal",
             "Close Sessions On End": 1, "Prompt Before Closing 2": 0}
    # Parent first: iTerm2 loads profiles in order.
    (PROFILES / "iterm-agents.json").write_text(json.dumps({"Profiles": [theme]}, indent=2))
    (PROFILES / "iterm-open-popup.json").write_text(json.dumps({"Profiles": [popup]}, indent=2))
    say("installed iterm, iterm-open and the Agent Terminal profile")


def install_instructions():
    text = (REPO / "agents/instructions.md").read_text().rstrip()
    block = f"{START}\n{text}\n{END}\n"
    targets = {f for f, folder in INSTRUCTIONS.items() if folder.is_dir()}
    if (HOME / ".grok").is_dir() and not (HOME / ".claude").is_dir():
        (HOME / ".grok/rules").mkdir(exist_ok=True)
        targets.add(HOME / ".grok/rules/iterm-agents.md")
    for f in sorted(targets):
        old = f.read_text() if f.exists() else ""
        backup(f)
        kept = without_block(old).rstrip()
        f.write_text((kept + "\n\n" if kept else "") + block)
        say(f"taught {f.relative_to(HOME)}")


def edit_json_rule(path, rule, add):
    try:
        data = json.loads(path.read_text()) if path.exists() else {}
    except ValueError:
        say(f"skipped {path}: not plain JSON, edit it by hand")
        return
    allow = data.setdefault("permissions", {}).setdefault("allow", [])
    if (rule in allow) == add:
        return
    backup(path)
    allow.append(rule) if add else allow.remove(rule)
    if not allow:
        del data["permissions"]["allow"]
    if not data["permissions"]:
        del data["permissions"]
    path.write_text(json.dumps(data, indent=2) + "\n")


def allow_rules(add):
    for path, rule in JSON_RULES.items():
        if path.exists() or (add and path.parent.is_dir()):
            edit_json_rule(path, rule, add)
    rules = HOME / ".codex/rules/default.rules"
    if (HOME / ".codex").is_dir():
        old = rules.read_text() if rules.exists() else ""
        if add and CODEX_RULE not in old:
            rules.parent.mkdir(exist_ok=True)
            backup(rules)
            rules.write_text(old + ("\n" if old and not old.endswith("\n") else "") + CODEX_RULE)
        elif not add and CODEX_RULE in old:
            backup(rules)
            rules.write_text(old.replace(CODEX_RULE, ""))
    grok = HOME / ".grok/config.toml"
    if (HOME / ".grok").is_dir():
        if add and not grok.exists():
            grok.write_text(GROK_RULES)
        elif add and "Bash(iterm *)" not in grok.read_text():
            say('Grok: add "Bash(iterm *)" to [permission] allow in ~/.grok/config.toml yourself')
        elif not add and grok.exists() and grok.read_text() == GROK_RULES:
            grok.unlink()
    say("agents can run `iterm` without asking" if add else "removed the auto-approve rules")


def install_plugin():
    if PLUGIN.exists():
        return
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "plugin.zip"
        run("curl", "-fsSL", "-m", "120", "-o", archive, PLUGIN_URL)
        run("ditto", "-xk", archive, tmp)
        app = Path(tmp) / PLUGIN.name
        ok = run("codesign", "--verify", "--deep", "--strict", f'-R=anchor apple generic and certificate leaf[subject.OU] = "{TEAM}"', app)
        if ok.returncode:
            say("browser plugin: download or signature check failed; get it from https://iterm2.com/browser-plugin.html")
            return
        run("ditto", app, PLUGIN)
    say("installed iTerm2's browser plugin")


MAKE_DEFAULT = f'''
import iterm2
async def main(c):
    for p in await iterm2.PartialProfile.async_query(c, guids=["{GUID}"]):
        await p.async_make_default()
        print("ok")
iterm2.run_until_complete(main)
'''


# Cmd+right-click a link: iTerm2's own preview, which has an "Open in <default browser>" button.
PREVIEW_CLICK = "Button,1,1,c,"
POINTER_DEFAULTS = {  # what iTerm2 uses until the user changes a pointer setting
    "Button,1,1,,": "kContextMenuPointerAction", "Button,2,1,,": "kPasteFromClipboardPointerAction",
    "Gesture,ThreeFingerSwipeDown,,": "kPrevWindowPointerAction",
    "Gesture,ThreeFingerSwipeLeft,,": "kPrevTabPointerAction",
    "Gesture,ThreeFingerSwipeRight,,": "kNextTabPointerAction",
    "Gesture,ThreeFingerSwipeUp,,": "kNextWindowPointerAction",
}


def set_preview_click(add):
    raw = subprocess.run(["defaults", "export", DOMAIN, "-"], capture_output=True).stdout
    actions = plistlib.loads(raw).get("PointerActions") if raw else None
    if not actions:
        if not add:
            return
        actions = {k: {"Action": v} for k, v in POINTER_DEFAULTS.items()}
    if add:
        actions.setdefault(PREVIEW_CLICK, {"Action": "kQuickLookAction"})
    elif actions.get(PREVIEW_CLICK, {}).get("Action") == "kQuickLookAction":
        del actions[PREVIEW_CLICK]
    run("defaults", "write", DOMAIN, "PointerActions", plistlib.dumps(actions).decode())
    run("defaults", "write", DOMAIN, "QuickLookUsesBrowserEngine", "-bool", "true" if add else "false")


def install_settings():
    old = run("defaults", "read", DOMAIN, "UrlHandlerCommand").stdout.strip()
    if old and "iterm-open url" not in old:
        (STATE / "previous-url-handler.txt").write_text(old)
        say(f"replaced your old URL handler (saved in {STATE}/previous-url-handler.txt)")
    run("defaults", "write", DOMAIN, "UrlHandlerCommand", "-string", url_command())
    run("defaults", "write", DOMAIN, "EnableAPIServer", "-bool", "true")
    set_preview_click(True)
    install_plugin()
    try:
        made = "ok" in run(VENV_PY, "-I", "-c", MAKE_DEFAULT, timeout=30).stdout
    except subprocess.TimeoutExpired:
        made = False
    if made:
        say("Agent Terminal is now your default profile")
    else:
        say("LAST STEP: restart iTerm2, then Settings > Profiles > Agent Terminal >"
            " Other Actions > Set as Default")


def install_prompt():
    target = HOME / ".p10k.zsh"
    backup(target)
    shutil.copy2(REPO / "theme/p10k.zsh", target)
    say("installed ~/.p10k.zsh. If Powerlevel10k isn't set up yet, see the README")


def uninstall(settings):
    for f in (BIN / "iterm", BIN / "iterm-open", STATE / "set_title.py", STATE / "button.py",
              *(PROFILES / n for n in ("iterm-agents.json", "iterm-open-popup.json", "iterm-open-link.json"))):
        f.unlink(missing_ok=True)
    shutil.rmtree(STATE / "venv", ignore_errors=True)
    for f in (*INSTRUCTIONS, HOME / ".grok/rules/iterm-agents.md"):
        if f.exists() and START in f.read_text():
            backup(f)
            f.write_text(without_block(f.read_text()))
    allow_rules(False)
    if settings and "iterm-open url" in run("defaults", "read", DOMAIN, "UrlHandlerCommand").stdout:
        run("defaults", "delete", DOMAIN, "UrlHandlerCommand")
        set_preview_click(False)
    say(f"removed. Backups are still in {STATE}/backup. The browser plugin and iTerm2's"
        " Python API setting were left as they are.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("allow", "prompt", "no-settings", "uninstall"):
        p.add_argument(f"--{flag}", action="store_true")
    a = p.parse_args()
    if sys.platform != "darwin":
        sys.exit("iTerm2 only runs on macOS.")
    if a.uninstall:
        return uninstall(not a.no_settings)
    install_files()
    install_instructions()
    if a.allow:
        allow_rules(True)
    if a.prompt:
        install_prompt()
    if not a.no_settings:
        install_settings()
    for tool, why in (("nvim", "opening text files (falls back to vim)"), ("ffplay", "video and audio")):
        if not shutil.which(tool):
            say(f"optional: brew install {'neovim' if tool == 'nvim' else 'ffmpeg'}  ({why})")
    if str(BIN) not in os.environ.get("PATH", "").split(":"):
        say('add this to ~/.zshrc: export PATH="$HOME/.local/bin:$PATH"')
    print("\nDone. Open a new iTerm2 window and start new agent sessions.")


if __name__ == "__main__":
    main()
