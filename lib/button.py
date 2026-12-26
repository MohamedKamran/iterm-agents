"""button.py URL BROWSER_SESSION: a one-line clickable button above a browser popup.

Runs in its own small floating pane. A click opens URL in the default browser and
closes the popup. Closing the popup closes the button.
"""
import asyncio
import os
import subprocess
import sys
import termios
import tty

import iterm2

URL, BROWSER = sys.argv[1:3]
ME = os.environ["ITERM_SESSION_ID"].split(":")[-1]
LABEL = "[ ↗ open in browser ]"


async def find(app, sid):
    for _ in range(20):
        session = app.get_session_by_id(sid)
        if session:
            return session
        await asyncio.sleep(0.1)
        await app.async_refresh()
    sys.exit("popup is gone")


async def main(connection):
    app = await iterm2.async_get_app(connection)
    me, browser = await find(app, ME), await find(app, BROWSER)

    # Shrink to one row and sit just above the popup's top right corner.
    cell = me.frame.size.width / me.grid_size.width
    page = browser.frame
    width = cell * (len(LABEL) + 6)
    right = page.origin.x + page.size.width
    frame = iterm2.Frame(iterm2.Point(right - width, 0), iterm2.Size(width, 10))
    await me.async_set_floating_frame(frame)
    await app.async_refresh()
    height = me.frame.size.height  # iTerm2 enforces a minimum
    overlap = height + 2 - page.origin.y
    if overlap > 0:  # small window: move the popup's top edge down to make room
        page.origin.y += overlap
        page.size.height -= overlap
        await browser.async_set_floating_frame(page)
    frame.origin.y = page.origin.y - height - 2
    await me.async_set_floating_frame(frame)
    await browser.async_activate(select_tab=False, order_window_front=False)

    # Hide the cursor; report clicks and focus (the first click may only focus the pane).
    sys.stdout.write(f"\033]0;default browser\a\033[2J\033[H\033[?25l\033[1m {LABEL}\033[0m\033[?1000h\033[?1006h\033[?1004h")
    sys.stdout.flush()
    await asyncio.sleep(0.5)
    termios.tcflush(0, termios.TCIFLUSH)

    clicked = asyncio.Event()

    def on_input():
        data = os.read(0, 1024)
        if b"\033[<0;" in data or b"\033[I" in data or data in (b"\r", b"\n"):
            clicked.set()

    asyncio.get_running_loop().add_reader(0, on_input)

    async def popup_closed():
        async with iterm2.SessionTerminationMonitor(connection) as monitor:
            while await monitor.async_get() != BROWSER:
                pass

    closed = asyncio.create_task(popup_closed())
    await asyncio.wait({closed, asyncio.create_task(clicked.wait())}, return_when=asyncio.FIRST_COMPLETED)
    if clicked.is_set():
        # Closing the popup can hand focus here, which isn't a click.
        await asyncio.sleep(0.3)
        await app.async_refresh()
        if not closed.done() and app.get_session_by_id(BROWSER):
            subprocess.run(["open", URL])
            await browser.async_close(force=True)
    os._exit(0)


tty.setcbreak(0)
iterm2.run_until_complete(main)
