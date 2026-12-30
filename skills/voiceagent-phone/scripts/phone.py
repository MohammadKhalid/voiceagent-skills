#!/usr/bin/env python3
"""Phone or text your owner from any coding agent, through a VoiceAgent line.

What you pass to `call` and `say` is spoken aloud to the owner on a phone call.
What the owner says comes back from `listen` as text. `text` sends a text message.

    phone.py setup --key vl_...        save the line key once (or set VOICEAGENT_LINE_KEY)
    phone.py status                    is the line ready, is a call open
    phone.py call "The deploy failed. Do you want me to roll back?"
    phone.py listen                    wait until the owner says or texts something
    phone.py say "Rolling back now."   speak on the open call
    phone.py say "All done. Bye." --hangup
    phone.py hangup
    phone.py text "Deploy is green."
    phone.py answer                    with no agent running: pick up when the owner phones, and start one
    phone.py answer --install          the same, started at login and kept running

Needs Python 3.8+ and nothing else. It only makes outgoing HTTPS requests.

Exit codes: 0 done, 1 refused (the reason is printed), 2 wrong usage,
3 nothing was heard before the timeout.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_URL = "https://www.voiceagent.chat/api/line"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "voiceagent" / "line.json"
# One request waits this long for the owner before asking again.
POLL_SECONDS = 25


class Refused(Exception):
    def __init__(self, message: str, code: Optional[str] = None):
        super().__init__(message)
        self.code = code


def _config() -> Dict[str, str]:
    try:
        saved = json.loads(CONFIG.read_text())
        return saved if isinstance(saved, dict) else {}
    except (OSError, ValueError):
        return {}


def _settings() -> Dict[str, str]:
    saved = _config()
    key = os.environ.get("VOICEAGENT_LINE_KEY") or saved.get("key") or ""
    url = os.environ.get("VOICEAGENT_LINE_URL") or saved.get("url") or DEFAULT_URL
    if not key:
        raise Refused(
            "No line key. On https://www.voiceagent.chat/dashboard the owner chooses "
            '"Add your own agent" and copies its key. '
            "Then run: phone.py setup --key vl_..."
        )
    return {"key": key, "url": url.rstrip("/")}


def _request(method: str, path: str, body: Optional[Dict[str, Any]] = None, timeout: float = 30) -> Dict[str, Any]:
    settings = _settings()
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        settings["url"] + path,
        data=data,
        method=method,
        headers={
            "Authorization": "Bearer " + settings["key"],
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "voiceagent-phone-skill/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as error:
        try:
            answer = json.loads(error.read().decode("utf-8") or "{}")
        except ValueError:
            answer = {}
        raise Refused(answer.get("error") or f"The line answered {error.code}.", answer.get("code")) from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise Refused(f"The line could not be reached: {error}", "NETWORK") from error


def _print_event(event: Dict[str, Any]) -> None:
    kind = event.get("type")
    if kind == "speech":
        print(f"OWNER SAID: {event.get('text', '')}")
    elif kind == "text":
        print(f"OWNER TEXTED: {event.get('text', '')}")
    elif kind == "call_started":
        who = "the owner phoned you" if event.get("direction") == "inbound" else "the owner picked up"
        print(f"CALL STARTED: {who}")
    elif kind == "call_ended":
        print(f"CALL ENDED: {event.get('reason', 'completed')}")
    else:
        print(f"{str(kind).upper()}: {json.dumps(event)}")


def _print_call(call: Optional[Dict[str, Any]]) -> None:
    if call:
        print(f"(a call is {call.get('status')}: use say to speak, listen to hear)")
    else:
        print("(no call is open)")


def _listen(
    timeout: float, until: Optional[List[str]] = None, wake: bool = False, ringing: bool = False
) -> Dict[str, Any]:
    """Wait for events. Returns {"events": [...], "call": {...} or None}.

    With wake, only a call the owner placed is taken; everything else is left for the
    agent that answers it. With ringing, also stop once the call is no longer ringing:
    a listener running in the background may have been given that news first.
    """
    deadline = time.monotonic() + timeout
    seen: List[Dict[str, Any]] = []
    call: Optional[Dict[str, Any]] = None
    while True:
        left = deadline - time.monotonic()
        wait = max(0, min(5 if ringing else POLL_SECONDS, int(left)))
        try:
            answer = _request("GET", f"/events?wait={wait}" + ("&wake=1" if wake else ""), timeout=wait + 20)
        except Refused as error:
            if error.code != "NETWORK" or left <= 0:
                raise
            time.sleep(2)  # a dropped connection: ask again
            continue
        call = answer.get("call")
        seen.extend(answer.get("events") or [])
        wanted = [event for event in seen if until is None or event.get("type") in until]
        if wanted or left <= 0 or (ringing and (call or {}).get("status") != "ringing"):
            return {"events": seen, "call": call}


def cmd_setup(args: argparse.Namespace) -> int:
    saved = _config()
    saved["key"] = args.key.strip()
    if args.url:
        saved["url"] = args.url.strip().rstrip("/")
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(saved))
    try:
        os.chmod(CONFIG, 0o600)
    except OSError:
        pass
    print(f"Saved to {CONFIG}.")
    return cmd_status(args)


def cmd_status(args: argparse.Namespace) -> int:
    answer = _request("GET", "/status")
    if getattr(args, "json", False):
        print(json.dumps(answer))
        return 0
    print(f"Line number: {answer.get('phone_number') or 'none chosen yet'}")
    if not answer.get("owner_number_saved"):
        print("Calls: not ready. The owner has not saved their mobile number in the dashboard.")
    elif answer.get("calls_accepted"):
        print("Calls: ready.")
    else:
        print("Calls: ready. On the first call the owner is asked to press 1 before they hear you.")
    texting = answer.get("texting") or {}
    print("Texts: ready." if texting.get("ready") else f"Texts: not ready. {texting.get('reason', '')}")
    _print_call(answer.get("call"))
    return 0


def cmd_call(args: argparse.Namespace) -> int:
    answer = _request("POST", "/call", {"say": args.text})
    if args.json and args.no_wait:
        print(json.dumps(answer))
        return 0
    print("Ringing the owner.")
    if args.no_wait:
        return 0
    result = _listen(args.ring_timeout, until=["call_started", "call_ended"], ringing=True)
    if args.json:
        print(json.dumps(result))
    else:
        for event in result["events"]:
            _print_event(event)
        status = (result["call"] or {}).get("status")
        if not result["events"]:
            # The news went to a listener in the background: say what the call is now.
            if status == "live":
                print("CALL STARTED: the owner picked up")
            elif status == "ringing":
                print("Still ringing. Run listen to find out what happens.")
            else:
                print("CALL ENDED: the call was not connected. Your background listener printed why.")
        _print_call(result["call"])
    return 0


def cmd_say(args: argparse.Namespace) -> int:
    body: Dict[str, Any] = {"text": args.text}
    if args.hangup:
        body["hangup"] = True
    answer = _request("POST", "/say", body)
    if args.json:
        print(json.dumps(answer))
    else:
        print("Said." + (" The call ends after it is spoken." if args.hangup else ""))
    return 0


def cmd_listen(args: argparse.Namespace) -> int:
    result = _listen(args.timeout)
    if args.json:
        print(json.dumps(result))
    else:
        for event in result["events"]:
            _print_event(event)
        if not result["events"]:
            print(f"Nothing heard in {int(args.timeout)} seconds.")
        _print_call(result["call"])
    return 0 if result["events"] else 3


def cmd_hangup(args: argparse.Namespace) -> int:
    answer = _request("POST", "/hangup")
    print(json.dumps(answer) if args.json else ("Call ended." if answer.get("ended") else "No call was open."))
    return 0


def cmd_text(args: argparse.Namespace) -> int:
    answer = _request("POST", "/text", {"text": args.text})
    print(json.dumps(answer) if args.json else "Text sent. A reply arrives through listen.")
    return 0


# ── Picking up when the owner phones ─────────────────────────────────────────

SERVICE = "chat.voiceagent.phone"
GREETINGS = {
    "en": "Hi. One moment, I am starting your agent.",
    "de": "Hallo. Einen Moment, ich starte deinen Agenten.",
}
NOT_STARTED = {
    "en": "I could not start your agent. Please check the computer it runs on. Goodbye.",
    "de": "Ich konnte deinen Agenten nicht starten. Bitte sieh auf dem Computer nach. Auf Wiederhören.",
}
AGENT_PROMPT = (
    "The person you work for has just phoned you on your VoiceAgent phone line. The call is "
    "live right now and they are waiting. They have been told that you are starting.\n\n"
    "Use the voiceagent-phone skill. Its instructions are in {skill} and its script is run as: "
    "{phone}\n\n"
    'First run `say` with one short sentence that greets them and asks what they need. Then run '
    "`listen`, and follow the skill's steps of a call until the matter is settled. End the call "
    "yourself with `say ... --hangup`.\n\n"
    "Nobody is at the screen to approve anything. Before something that cannot be undone, say "
    "what you are about to do on the call and wait for a clear yes."
)


def _log(message: str) -> None:
    print(time.strftime("%Y-%m-%d %H:%M:%S ") + message, flush=True)


def _phone_command() -> str:
    return f"{shlex.quote(sys.executable or 'python3')} {shlex.quote(str(Path(__file__).resolve()))}"


def _agent_command(template: Optional[str], prompt: str) -> List[str]:
    """The command that starts an agent with this prompt."""
    if template:
        parts = shlex.split(template)
        if any("{prompt}" in part for part in parts):
            return [part.replace("{prompt}", prompt) for part in parts]
        return parts + [prompt]
    claude = shutil.which("claude")
    if not claude:
        raise Refused(
            "No agent to start. Install Claude Code, or name your agent's command with "
            "--agent, for example: --agent 'codex exec {prompt}'"
        )
    # The agent may always use the phone. Everything else follows the owner's own settings.
    return [claude, "-p", prompt, "--allowedTools", f"Bash({_phone_command()}:*)"]


def _spoken(lines: Dict[str, str], language: str) -> str:
    return lines.get((language or "en")[:2].lower(), lines["en"])


def _answer_one(args: argparse.Namespace, language: str) -> None:
    """The owner is on the line: say so, run an agent until it is done, then tidy up."""
    _request("POST", "/say", {"text": args.greeting or _spoken(GREETINGS, language)})
    prompt = AGENT_PROMPT.format(skill=Path(__file__).resolve().parent.parent / "SKILL.md", phone=_phone_command())
    started = time.monotonic()
    try:
        command = _agent_command(args.agent, prompt)
        _log("The owner phoned. Starting: " + command[0])
        code = subprocess.call(command, cwd=args.dir or str(Path.home()), stdin=subprocess.DEVNULL)
    except (OSError, Refused) as error:
        _log(f"The agent could not be started: {error}")
        code = 127
    _log(f"The agent finished with code {code} after {int(time.monotonic() - started)} seconds.")
    if not _request("GET", "/status").get("call"):
        return
    # The agent left the call open. Never leave the owner on a line nobody is on.
    try:
        if code != 0 and time.monotonic() - started < 20:
            _request("POST", "/say", {"text": _spoken(NOT_STARTED, language), "hangup": True})
        else:
            _request("POST", "/hangup")
    except Refused:
        pass  # the call was already ending


def _service_file() -> Path:
    if sys.platform == "darwin":
        return Path.home() / "Library" / "LaunchAgents" / f"{SERVICE}.plist"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd" / "user" / "voiceagent-phone.service"


def _service_log() -> Path:
    return CONFIG.parent / "answer.log"


def _run(*command: str) -> int:
    return subprocess.call(list(command), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _install(args: argparse.Namespace) -> int:
    """Start `answer` at login and keep it running (launchd on macOS, systemd on Linux)."""
    from xml.sax.saxutils import escape

    _settings()  # refuse now when there is no key
    _agent_command(args.agent, "")  # and when there is no agent to start
    command = [sys.executable or "python3", str(Path(__file__).resolve()), "answer"]
    folder = str(Path(args.dir or Path.home()).expanduser().resolve())
    command += ["--dir", folder]
    for name in ("agent", "greeting"):
        if getattr(args, name):
            command += [f"--{name}", getattr(args, name)]
    path, log = _service_file(), _service_log()
    path.parent.mkdir(parents=True, exist_ok=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    # The service starts with a bare PATH: give it the one that finds the agent now.
    search = os.environ.get("PATH", "")
    if sys.platform == "darwin":
        words = "".join(f"<string>{escape(part)}</string>" for part in command)
        path.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
            f'<plist version="1.0"><dict><key>Label</key><string>{SERVICE}</string>'
            f"<key>ProgramArguments</key><array>{words}</array>"
            f"<key>EnvironmentVariables</key><dict><key>PATH</key><string>{escape(search)}</string></dict>"
            "<key>RunAtLoad</key><true/><key>KeepAlive</key><true/><key>ThrottleInterval</key><integer>30</integer>"
            f"<key>StandardOutPath</key><string>{escape(str(log))}</string>"
            f"<key>StandardErrorPath</key><string>{escape(str(log))}</string></dict></plist>\n"
        )
        target = f"gui/{os.getuid()}"
        _run("launchctl", "bootout", f"{target}/{SERVICE}")
        if _run("launchctl", "bootstrap", target, str(path)) != 0:
            raise Refused(f"The service was written to {path}, but launchctl would not start it.")
    elif sys.platform.startswith("linux"):
        path.write_text(
            "[Unit]\nDescription=VoiceAgent phone: pick up when the owner phones\n\n"
            f"[Service]\nExecStart={' '.join(shlex.quote(part) for part in command)}\n"
            f"Environment=PATH={search}\nRestart=always\nRestartSec=30\n"
            f"StandardOutput=append:{log}\nStandardError=append:{log}\n\n"
            "[Install]\nWantedBy=default.target\n"
        )
        _run("systemctl", "--user", "daemon-reload")
        if _run("systemctl", "--user", "enable", "--now", path.name) != 0:
            raise Refused(f"The service was written to {path}, but systemctl would not start it.")
    else:
        raise Refused("Installing works on macOS and Linux. Here, keep `phone.py answer` running yourself.")
    print(f"Installed. The owner can phone the line at any time, and an agent starts in {folder}.")
    print(f"Its log is {log}. Remove it with: phone.py answer --uninstall")
    return 0


def _uninstall() -> int:
    path = _service_file()
    if sys.platform == "darwin":
        _run("launchctl", "bootout", f"gui/{os.getuid()}/{SERVICE}")
    elif sys.platform.startswith("linux"):
        _run("systemctl", "--user", "disable", "--now", path.name)
    existed = path.exists()
    if existed:
        path.unlink()
    print("Removed." if existed else "It was not installed.")
    return 0


def cmd_answer(args: argparse.Namespace) -> int:
    if args.uninstall:
        return _uninstall()
    if args.install:
        return _install(args)
    if args.dir:
        args.dir = str(Path(args.dir).expanduser())
        if not Path(args.dir).is_dir():
            raise Refused(f"There is no folder {args.dir}.")
    _agent_command(args.agent, "")  # refuse now, not when the phone rings
    language = str(_request("GET", "/status").get("language") or "en")
    _log("Waiting for the owner to phone. Stop with Ctrl+C.")
    while True:
        try:
            result = _listen(3000, wake=True)
            call = result.get("call") or {}
            ours = [e for e in result["events"] if e.get("call_id") and e.get("call_id") == call.get("call_id")]
            if ours and call.get("status") == "live":
                _answer_one(args, language)
        except Refused as error:
            # The line may be down or the key replaced: keep trying, slowly.
            _log(f"REFUSED{f' ({error.code})' if error.code else ''}: {error}")
            time.sleep(30)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Phone or text your owner through a VoiceAgent line.")
    parser.add_argument("--json", action="store_true", help="print the raw answer")
    # --json is accepted before or after the command.
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print the raw answer")
    subparsers = parser.add_subparsers(dest="command", required=True)

    class commands:  # every command takes the shared flags
        @staticmethod
        def add_parser(name: str, **kwargs: Any) -> argparse.ArgumentParser:
            return subparsers.add_parser(name, parents=[shared], **kwargs)

    setup = commands.add_parser("setup", help="save the line key")
    setup.add_argument("--key", required=True)
    setup.add_argument("--url", help="only for a self-hosted or test server")
    setup.set_defaults(run=cmd_setup)

    commands.add_parser("status", help="is the line ready").set_defaults(run=cmd_status)

    call = commands.add_parser("call", help="phone the owner and say this first")
    call.add_argument("text")
    call.add_argument("--no-wait", action="store_true", help="return while it is still ringing")
    call.add_argument("--ring-timeout", type=float, default=75)
    call.set_defaults(run=cmd_call)

    say = commands.add_parser("say", help="speak on the open call")
    say.add_argument("text")
    say.add_argument("--hangup", action="store_true", help="end the call after this is spoken")
    say.set_defaults(run=cmd_say)

    listen = commands.add_parser("listen", help="wait for the owner to say or text something")
    listen.add_argument("--timeout", type=float, default=120, help="seconds to wait (default 120)")
    listen.set_defaults(run=cmd_listen)

    commands.add_parser("hangup", help="end the open call").set_defaults(run=cmd_hangup)

    text = commands.add_parser("text", help="send the owner a text message")
    text.add_argument("text")
    text.set_defaults(run=cmd_text)

    answer = commands.add_parser("answer", help="with no agent running, start one when the owner phones")
    answer.add_argument("--dir", help="the folder the agent starts in (default: your home folder)")
    answer.add_argument(
        "--agent",
        help="the command that starts your agent; {prompt} is replaced by what it is told "
        "(default: claude -p, allowed to use the phone)",
    )
    answer.add_argument("--greeting", help="what the owner hears while the agent starts")
    answer.add_argument("--install", action="store_true", help="start at login and keep running")
    answer.add_argument("--uninstall", action="store_true", help="remove what --install set up")
    answer.set_defaults(run=cmd_answer)

    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except Refused as error:
        print(f"REFUSED{f' ({error.code})' if error.code else ''}: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
