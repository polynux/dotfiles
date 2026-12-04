#!/usr/bin/env python3
"""Keeps VIctory's windows out of the way: any window opened by a process
started from a VIctory checkout (the game under Wine, the native build, the
agents' test binaries) floats on workspace 1 and gives focus back to the
window that had it. Matches by process ancestry, not by class or title, so it
also catches windows that name themselves late or not at all.

Every window it sees is logged to ~/.cache/victory-windows.log.
"""

import json
import os
import socket
import subprocess
import time

SIG = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
RUNTIME = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
SOCKET = f"{RUNTIME}/hypr/{SIG}/.socket2.sock"
LOG = os.path.expanduser("~/.cache/victory-windows.log")
MARKERS = ("victory",)  # in an ancestor's command line or working directory


def hyprctl(*args):
    return subprocess.run(["hyprctl", *args], capture_output=True, text=True).stdout


def ancestry(pid):
    seen = []
    while pid > 1 and len(seen) < 64:
        try:
            cmd = open(f"/proc/{pid}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")
            cwd = os.readlink(f"/proc/{pid}/cwd")
            stat = open(f"/proc/{pid}/stat").read()
            ppid = int(stat.rsplit(")", 1)[1].split()[1])
        except OSError:
            break
        seen.append((pid, cmd.strip()[:160], cwd))
        pid = ppid
    return seen


def is_victory(chain):
    return any(m in (cmd + " " + cwd).lower() for _, cmd, cwd in chain for m in MARKERS)


def log(line):
    with open(LOG, "a") as f:
        f.write(time.strftime("%F %T ") + line + "\n")


def main():
    # Recent focus, newest last: the window to give focus back to is the
    # newest one that isn't the window just opened.
    active = json.loads(hyprctl("activewindow", "-j") or "{}")
    history = [active["address"]] if active.get("address") else []
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.connect(SOCKET)
    buf = b""
    while True:
        data = sock.recv(65536)
        if not data:
            return
        buf += data
        while b"\n" in buf:
            raw, buf = buf.split(b"\n", 1)
            event, _, arg = raw.decode(errors="replace").partition(">>")
            if event == "activewindowv2" and arg:
                address = "0x" + arg if not arg.startswith("0x") else arg
                history = [a for a in history if a != address][-15:] + [address]
            if event != "openwindow":
                continue
            address = "0x" + arg.split(",", 1)[0]
            clients = json.loads(hyprctl("clients", "-j") or "[]")
            client = next((c for c in clients if c["address"] == address), None)
            if client is None:
                continue
            chain = ancestry(client["pid"])
            victory = is_victory(chain)
            log(f"open {address} class={client['class']!r} title={client['title']!r} "
                f"pid={client['pid']} victory={victory} chain={[c[1][:60] for c in chain[:6]]}")
            if not victory:
                continue
            last_focus = next((a for a in reversed(history) if a != address), None)
            target = f'window = "address:{address}"'
            batch = [f"dispatch hl.dsp.window.move({{ workspace = 1, follow = false, {target} }})"]
            if not client["floating"]:
                batch.append(f'dispatch hl.dsp.window.float({{ action = "set", {target} }})')
            if last_focus and last_focus != address:
                batch.append(f'dispatch hl.dsp.focus({{ window = "address:{last_focus}" }})')
            out = "; ".join(hyprctl(*b.split(" ", 1)).strip() for b in batch)
            log(f"  moved: {out.strip()!r}")


if __name__ == "__main__":
    while True:
        try:
            main()
        except Exception as error:  # the compositor restarted, or a socket hiccup
            log(f"error: {error!r}")
            time.sleep(2)
