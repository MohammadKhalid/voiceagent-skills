# VoiceAgent Phone

A skill that lets your coding agent phone you, or text you.

Your agent writes plain text and you hear it spoken on a phone call. What you say is
transcribed and goes back to the agent as text. It works with any agent that reads
[Agent Skills](https://agentskills.io): Claude Code, Cursor, Codex, Gemini CLI,
GitHub Copilot, OpenCode and others.

```
You:    I'm going for lunch. Call me if the migration fails.
Agent:  (20 minutes later, your phone rings)
        "Hi, it's your coding agent. The migration failed at step three with a
        timeout. Do you want me to roll back, or raise the timeout and retry?"
You:    "Raise it to sixty seconds and retry."
Agent:  "Okay, raising it to sixty seconds and retrying now."
```

## What you need

1. A [VoiceAgent](https://www.voiceagent.chat) account with a phone number.
2. On the dashboard, choose **Add your own agent** (you need call minutes, which a plan includes). Save your
   mobile number, connect a phone number, choose its voice and copy its key (`vl_...`). The key can only phone and text
   your own mobile. It cannot do anything else on your account.

## Install

**Any agent, with the skills CLI**

```sh
npx skills add MohammadKhalid/voiceagent-skills
```

**Claude Code**

```
/plugin marketplace add MohammadKhalid/voiceagent-skills
/plugin install voiceagent-phone@voiceagent
```

**Cursor**

Customize, then "From GitHub Repository", then this repository's address.

**By hand**

Copy the folder `skills/voiceagent-phone` into your agent's skills folder:

| Agent | Folder |
| --- | --- |
| Claude Code | `~/.claude/skills/` |
| Cursor, Codex, Gemini CLI, GitHub Copilot, OpenCode, Devin | `~/.agents/skills/` |

```sh
git clone https://github.com/MohammadKhalid/voiceagent-skills
mkdir -p ~/.agents/skills
cp -r voiceagent-skills/skills/voiceagent-phone ~/.agents/skills/
```

## Give the agent the key

Tell your agent: "Set up the phone skill with this key: vl_..." It runs

```sh
python3 skills/voiceagent-phone/scripts/phone.py setup --key vl_...
```

which saves the key in `~/.config/voiceagent/line.json`. Or set the environment
variable `VOICEAGENT_LINE_KEY` yourself.

Then try it: "Call me and tell me a joke."

The first call asks you to press 1, to confirm that the number is yours and that you
want calls from your agent. That happens once.

## What the agent can do

| Command | What it does |
| --- | --- |
| `phone.py call "..."` | Phones you and says this first. |
| `phone.py say "..."` | Speaks on the open call. `--hangup` ends the call after it. |
| `phone.py listen` | Waits for what you say or text. |
| `phone.py text "..."` | Sends you a text message. |
| `phone.py hangup` | Ends the call. |
| `phone.py status` | Whether calls and texts are ready. |
| `phone.py answer` | With no agent running, waits for your call and starts one to take it. |

The skill teaches the agent to keep you informed while it works, so you are not left
listening to silence, and to ask before it does anything that cannot be undone.

## Calling your agent

Your agent listens on the line for as long as it is running, on your computer or on a
remote server. Phone the agent's number from your mobile, key in your 6-digit PIN, and it
answers. The dashboard shows whether it is listening, and keeps your PIN for you.

The agent phones you when you asked it to, or when something urgent needs you. It tries
once.

To phone when no agent is open at all, install the answering service once:

```sh
python3 skills/voiceagent-phone/scripts/phone.py answer --install
```

It starts at login and waits for your call. When you phone and key in your PIN, it starts
an agent, and the agent takes the call. By default that is Claude Code in your home
folder, allowed to use the phone and otherwise bound by your own permission settings, so
decide there what an agent you reach by phone may do without asking. Add `--dir <folder>`
to start it somewhere else, or `--agent 'codex exec {prompt}'` for another agent. Remove
the service with `answer --uninstall`. It works on macOS and Linux; elsewhere keep
`phone.py answer` running yourself.

## Text messages

Text messages work on a number that can send them: a number from your own Twilio
account with messaging turned on, or any VoiceAgent number once text messaging is
available for it. `phone.py status` tells the agent whether texts are ready.

## Safety

- The line reaches one number only: the mobile saved in your dashboard.
- A call you place reaches the agent only after the PIN. Caller ID alone is not trusted.
- The key is separate from your account's API keys and can be replaced at any time.
- The script makes outgoing HTTPS requests to `www.voiceagent.chat` and nothing else.

## Without the script

The API is six small HTTPS requests. See
[skills/voiceagent-phone/references/api.md](skills/voiceagent-phone/references/api.md).

## License

MIT
