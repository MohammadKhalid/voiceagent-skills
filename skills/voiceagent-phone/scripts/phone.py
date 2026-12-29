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

Needs Python 3.8+ and nothing else. It only makes outgoing HTTPS requests.

Exit codes: 0 done, 1 refused (the reason is printed), 2 wrong usage,
3 nothing was heard before the timeout.
"""

from __future__ import annotations

import argparse
import json
import os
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
            "No line key. The owner creates one at https://www.voiceagent.chat/dashboard/tools "
            '("Agent phone line"). Then run: phone.py setup --key vl_...'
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


def _listen(timeout: float, until: Optional[List[str]] = None) -> Dict[str, Any]:
    """Wait for events. Returns {"events": [...], "call": {...} or None}."""
    deadline = time.monotonic() + timeout
    seen: List[Dict[str, Any]] = []
    call: Optional[Dict[str, Any]] = None
    while True:
        left = deadline - time.monotonic()
        wait = max(0, min(POLL_SECONDS, int(left)))
        try:
            answer = _request("GET", f"/events?wait={wait}", timeout=wait + 20)
        except Refused as error:
            if error.code != "NETWORK" or left <= 0:
                raise
            time.sleep(2)  # a dropped connection: ask again
            continue
        call = answer.get("call")
        seen.extend(answer.get("events") or [])
        wanted = [event for event in seen if until is None or event.get("type") in until]
        if wanted or left <= 0:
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
    result = _listen(args.ring_timeout, until=["call_started", "call_ended"])
    if args.json:
        print(json.dumps(result))
    else:
        for event in result["events"]:
            _print_event(event)
        if not result["events"]:
            print("Still ringing. Run listen to find out what happens.")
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
