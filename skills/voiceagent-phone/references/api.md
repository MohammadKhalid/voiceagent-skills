# The line API

Base URL: `https://www.voiceagent.chat/api/line`

Every request carries the line key: `Authorization: Bearer vl_...`

A body can be JSON, or plain text. Plain text is taken as the text to say or send.
A request that cannot be done answers with a 4xx status and
`{"error": "what is wrong and what to do", "code": "SHORT_CODE"}`.

| Request | Body | Answer |
| --- | --- | --- |
| `GET /status` | | `phone_number`, `owner_number_saved`, `calls_accepted`, `texting` (`ready`, and `reason` when not), `call` (the open call, or null) |
| `POST /call` | `{"say": "first thing to say"}` | The call, `status: "ringing"`. It rings in the background. |
| `POST /say` | `{"text": "...", "hangup": false}` | Queues the text to be spoken on the open call. With `"hangup": true` the call ends after it is spoken. |
| `GET /events?wait=25` | | Waits up to `wait` seconds (50 at most) for something new. `{"events": [...], "call": {...} or null}` |
| `POST /hangup` | | Ends the open call. |
| `POST /text` | `{"text": "..."}` | Sends a text message to the owner. |

## Events

```json
{"id": 41, "type": "call_started", "direction": "outbound", "call_id": "...", "at": "..."}
{"id": 42, "type": "speech", "text": "Yes, roll it back.", "call_id": "...", "at": "..."}
{"id": 43, "type": "text", "text": "ok", "at": "..."}
{"id": 44, "type": "call_ended", "reason": "completed", "call_id": "...", "at": "..."}
```

`reason` is one of `completed`, `hung_up`, `no_answer`, `busy`, `declined`, `failed`.

Each event is given once. To read from a known point instead, pass `after=<id>`: you
get every event with a higher id, whether or not it was given before.

With `wake=1` you are given only a `call_started` for a call the owner placed. Everything
else is kept for the agent that answers it. A service that waits for the owner to phone,
and then starts an agent, asks this way (`phone.py answer`).

## With curl

```sh
export KEY=vl_...
export LINE=https://www.voiceagent.chat/api/line

curl -s -X POST $LINE/call -H "Authorization: Bearer $KEY" -d 'The deploy failed. Roll back?'
curl -s "$LINE/events?wait=25" -H "Authorization: Bearer $KEY"
curl -s -X POST $LINE/say -H "Authorization: Bearer $KEY" -d 'Rolling back now.'
curl -s -X POST $LINE/say -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
  -d '{"text": "Done. Bye.", "hangup": true}'
curl -s -X POST $LINE/text -H "Authorization: Bearer $KEY" -d 'Deploy is green.'
```

## Limits

- One open call at a time per line.
- A `say` is cut at 1,500 characters and a text message at 1,200.
- A number that has not yet pressed 1 to allow calls can be rung 3 times a day.
- Calls use the account's call minutes. Text messages use its tokens.
