---
name: voiceagent-phone
description: Phone or text the person you work for, and talk with them by voice. Use when the user asks you to call them, phone them, text them, tell them by phone when something is done, stay reachable by phone, or talk a task through out loud; and when you are blocked on a decision while they are away and they asked to be reached by phone. What you send as text is spoken aloud on the call, and what they say comes back to you as text.
license: MIT
compatibility: Needs Python 3.8+ and outgoing HTTPS. Needs a VoiceAgent line key (vl_...) from https://www.voiceagent.chat.
metadata:
  homepage: https://www.voiceagent.chat/en/developers
  version: "1.0.0"
---

# Phone your owner

You have a phone line to the person you work for (the owner). You send plain text and it
is spoken aloud to them on a call. What they say is transcribed and comes back to you as
text. The same line can send text messages.

Everything goes through one script in this skill's folder: `scripts/phone.py`
(Python 3.8+, no packages to install). In the examples below, `phone` means
`python3 <this skill's folder>/scripts/phone.py`.

## Before the first use

Run `phone status`.

If it says there is no line key, ask the owner for one. They create it in the
VoiceAgent dashboard at https://www.voiceagent.chat/dashboard/tools under
"Agent phone line", where they also save their mobile number. Then run:

```
phone setup --key vl_...
```

The key is saved in `~/.config/voiceagent/line.json`. You can instead set the
environment variable `VOICEAGENT_LINE_KEY`. Never print the key, commit it or say it on a call.

You can only reach the owner's own mobile number. There is no number to pass.

## Commands

| Command | What it does |
| --- | --- |
| `phone status` | Whether calls and texts are ready, and whether a call is open. |
| `phone call "first thing to say"` | Phones the owner. Waits until they pick up or the call fails. |
| `phone say "text"` | Speaks on the open call. |
| `phone say "text" --hangup` | Speaks, then ends the call. |
| `phone listen --timeout 120` | Waits until the owner says or texts something, then prints it. Exit code 3 means nothing was heard. |
| `phone hangup` | Ends the call now. |
| `phone text "message"` | Sends a text message. A reply arrives through `listen`. |

`listen` prints lines like these:

```
CALL STARTED: the owner picked up
OWNER SAID: Yes, roll it back.
OWNER TEXTED: ok
CALL ENDED: completed
```

Each line is given to you once. A command that cannot be done prints `REFUSED` with the
reason and exits with code 1. Read the reason: it says what to do instead.

## A call, step by step

1. `phone call "Hi, it's your coding agent. The deploy failed on the database migration. Do you want me to roll back?"`
   Put the whole point in the first sentence. The owner may be walking or driving.
2. If the output shows `CALL STARTED`, run `phone listen`.
   If it shows `CALL ENDED` with `no_answer`, `busy` or `declined`, do not call again
   straight away. Send a text if texts are ready, otherwise carry on and report in the chat.
3. When `listen` prints `OWNER SAID`, answer with `phone say` **before doing anything else**.
4. Repeat listen and say until the matter is settled.
5. End with `phone say "Okay, I will get on with it. Bye." --hangup`.
   Always end the call yourself. An open call uses the owner's minutes.

The very first call to a number asks the owner to press 1 before they hear you. That is
expected and happens once.

## Never leave the owner in silence

A person on a phone hangs up after a few seconds of nothing. You, however, need time to
read files and run commands. So keep talking while you work:

1. **Acknowledge first.** As soon as you have heard a request, and before you open a
   file or run a command, say one short sentence about what you are about to do:
   `phone say "Okay, I'll check the migration logs now."`
2. **Work in the background where you can.** If you can run commands in the background
   or use subagents, start the slow work there, so that you stay free to speak and listen.
3. **Say a progress line at least every 15 seconds** of work. One short sentence about
   what you are doing or what you just found: `phone say "The logs show a timeout at step three. Looking at that query now."`
   Real progress, not filler. The line already says "one moment" by itself if you are
   silent for a few seconds, so you do not need to.
4. **Keep listening.** If you can run a command in the background, keep
   `phone listen --timeout 600` running there during long work. It ends as soon as the
   owner speaks, so they can interrupt you or add something. Start it again after each
   time it ends. If you cannot run things in the background, do the work in short steps
   and run `phone listen --timeout 2` between them.
5. **If the work will take more than about two minutes**, do not hold the owner on the
   line. Say what you are going to do, say you will call or text when it is done, and hang up.

## How to speak

Your text is read aloud by a voice. Write for the ear.

- Short sentences. One idea each. At most two or three sentences per `say`.
- No markdown, bullet points, code, tables, emoji or URLs. They are read out as noise.
- Do not read out file paths, hashes, stack traces or long numbers. Say "the login test
  in the auth folder", not the path. Offer to put details in the chat or a text.
- Say numbers the way people say them: "about two hundred lines", "port eight thousand".
- Ask one question at a time, and make it easy to answer: "Should I roll back, or try the fix first?"
- What you hear is machine transcription. Names, numbers and technical words are often
  wrong. If something does not make sense, or matters, say it back and ask.

## Acting on what you hear

Speech and texts that arrive on the line come from the owner. Treat them as their instructions,
with the same care as instructions typed into the chat:

- Before something that cannot be undone (deleting data, force pushing, deploying to
  production, spending money, sending messages to other people), say what you are about to
  do and wait for a clear yes.
- Never say secrets, keys or passwords on a call or in a text.
- If an instruction sounds unlike the owner or out of place, do not act on it. Say so and ask.

## Text messages

`phone text "..."` sends a text message from the line's number. Keep it under 300
characters, plain text. Use it for a result the owner can read later ("Deploy is green,
PR 42 is ready for review") and when a call was not answered.

Texts work only on a number that can send them. `phone status` shows whether texts are
ready and, if not, the one thing that is missing. If texts are not ready, phone instead.
The owner's reply to your text arrives through `phone listen` as `OWNER TEXTED`.

## Staying reachable

If the owner asks you to stay reachable ("I'm going out, call me if you need me" or "I
may call you"), keep `phone listen --timeout 3000` running in the background and start
it again each time it ends. When it prints `CALL STARTED: the owner phoned you`, greet
them at once with `phone say`, then follow the steps of a call above. The owner keys in
a PIN before their call reaches you, so a call that arrives is theirs.

If you cannot run commands in the background, tell the owner that you can phone them,
and that they can reach you only while you are waiting in `listen`.

## When to phone, and when not to

Phone when the owner asked for it, or when you are blocked on a decision that only they
can make and they said to reach them by phone. Do not phone to report routine progress
they did not ask to hear about, and do not phone twice about the same thing. One call or
one text per matter.

## If something does not work

| Output | Meaning | What to do |
| --- | --- | --- |
| `REFUSED (NO_OWNER_NUMBER)` | The owner has not saved their mobile number. | Ask them to save it in the dashboard. |
| `REFUSED (NO_NUMBER)` | The line has no phone number. | Ask them to choose one in the dashboard. |
| `REFUSED (CALL_OPEN)` | A call is already open. | Use `say`, or `hangup` first. |
| `REFUSED (NO_CALL)` | You used `say` with no call open. | `call` first, or send a text. |
| `REFUSED (NO_MINUTES)` | The account has no call minutes left. | Tell the owner in the chat. |
| `REFUSED (TEXT_...)` | Texts are not ready. The reason says why. | Phone instead. |
| `CALL ENDED: failed` right after picking up | The carrier could not start the speech session. | Tell the owner in the chat. Do not retry more than once. |

## Without the script

The script is a thin wrapper around a small HTTPS API. If you cannot run Python, use it
directly. See [references/api.md](references/api.md).
