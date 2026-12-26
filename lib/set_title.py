"""set_title.py TITLE SESSION_ID: set the title of the tab holding SESSION_ID."""
import sys

import iterm2


async def main(connection):
    title, sid = sys.argv[1:3]
    app = await iterm2.async_get_app(connection)
    for w in app.windows:
        for t in w.tabs:
            if any(s.session_id == sid for s in t.all_sessions):
                # Titles are interpolated strings; drop backslashes so text stays text.
                await t.async_set_title(title.replace("\\", ""))
                return
    sys.exit(f"iterm: no tab contains session {sid}")

iterm2.run_until_complete(main)
