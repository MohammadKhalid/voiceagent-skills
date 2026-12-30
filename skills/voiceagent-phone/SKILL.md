---
name: voiceagent-phone
description: Phone or text the person you work for, talk with them by voice, and answer when they phone you. Use when the user asks you to call them, phone them, text them, tell them by phone when something is done, or talk a task through out loud; when they may phone you while you work; and when something urgent needs them while they are away. Once set up, keep listening on the line for as long as you run. What you send as text is spoken aloud on the call, and what they say comes back to you as text.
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

If it says there is no line key, ask the owner for one. On their VoiceAgent dashboard at
https://www.voiceagent.chat/dashboard they choose "Add your own agent" (call minutes
are needed, which a plan includes), where they also save their mobile number, connect a phone number and choose the
voice. Then run:

```
phone setup --key vl_...
```

The key is saved in `~/.config/voiceagent/line.json`. You can instead set the
environment variable `VOICEAGENT_LINE_KEY`. Never print the key, commit it or say it on a call.

You can only reach the owner's own mobile number. There is no number to pass.

## Keep listening for as long as you run

Once the line is set up, the owner can phone you at any time while you are running.
Whether you run on their computer or on a remote server, start listening at the start of
your work and do not stop:

1. Run `phone listen --timeout 3000` in the background.
2. Each time it ends, read what it printed, deal with it, and start it again at once.
3. When it prints `CALL STARTED: the owner phoned you`, answer directly: greet them with
   `phone say` before anything else, then follow the steps of a call below.
4. When it prints `OWNER TEXTED`, treat the text as a message from the owner.

The owner keys in a PIN before their call reaches you, so a call that arrives is theirs.
Do not wait to be asked to stay reachable. The owner sees on their dashboard whether you
are listening, and a call to an agent that is not listening does not get through.

The background listener and your own `call`, `say` and `listen` commands work together.
Each thing the owner says is printed once, by whichever of them is waiting, so read what
the background listener printed too.

If you cannot run a command in the background, run `phone listen --timeout 2` between
the steps of your work, and tell the owner that you can only be reached at those moments.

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
| `phone answer --install` | Sets up a small service that picks up when the owner phones while no agent is running, and starts one. |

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

## When no agent is running

You only hear the line while you are running. If the owner wants to phone when no agent
is open at all, offer to set up the answering service on that computer:

```
phone answer --install
```

It starts at login and waits for the owner's call. When they phone and key in their PIN,
it tells them an agent is starting and starts one, with instructions to take the call. By
default it starts Claude Code in the owner's home folder, allowed to use the phone and
otherwise bound by the owner's own permission settings. `--dir <folder>` starts it
somewhere else, and `--agent '<its command> {prompt}'` starts another agent.
`phone answer --uninstall` removes it.

Ask before installing it: it keeps running after you are gone. If you are the agent it
started, the call is already open: speak with `say`, do not `call`.

## When to phone the owner

Phone the owner in two cases only:

- They asked for it: "call me when it is done", "phone me if the tests fail".
- Something is urgent and only they can deal with it: you are blocked on a decision that
  cannot wait, something is failing in production, or going on would lose their work or
  spend their money.

Try once. If they do not pick up, do not ring again: send a text if texts are ready, say
what happened in the chat, and carry on with whatever does not need them. Do not phone to
report routine progress they did not ask to hear about, and never twice about the same
thing.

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
