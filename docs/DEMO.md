# Demo script

A 4–5 minute screen recording, to be recorded later. Use a video you own or have a licence for. Do not show `.env` or any key on screen.

**Before you record**

- `cp .env.example .env`, fill in your keys, then `docker compose --profile langfuse up --build`.
- Open three windows: terminal, Langfuse (http://localhost:3000), and the API docs (http://localhost:8000/docs).
- Pick one 2–3 minute Hinglish clip. Test it once first.
- Set `CLIPFORGE_PRICE_IN_PER_MTOK` and `CLIPFORGE_PRICE_OUT_PER_MTOK` if you want cost on screen.

## Script

| Time | Do | Say |
|---|---|---|
| 0:00 | Show the README title and the architecture diagram. | "ClipForge turns a long video into captioned clips. It is built for Hinglish, where Hindi and English mix in one sentence." |
| 0:30 | Show `docs/eval-reports/`. | "I built the evaluation first. Every number in the README comes from a report in this folder. If a report is missing, the README says *not measured yet*." Show a real report only if one exists. |
| 1:00 | Upload the clip: `POST /projects` in the API docs. | "The API returns at once. A worker runs the job." |
| 1:20 | `GET /projects/{id}` until status is `done`. | "Steps are saved one by one. If the worker stops, a re-run skips finished steps and does not pay for ASR twice." |
| 1:50 | Open Langfuse and the trace for this project. | "One trace per job. I see the latency of each step, the tokens, the cost, and any error. Keys and secrets are redacted." |
| 2:20 | Show the low-confidence words (`find_low_confidence`) in the caption. | "The model is not sure about these words. The system flags them. It does not hide them." |
| 2:40 | In `/chat`, type: "Fix the spelling of the word X in the second line." | "The agent uses MCP tools. It cannot change the caption directly." |
| 3:10 | Show the returned diff. Do not approve yet. | "A write tool returns a diff. Nothing is saved until I approve." |
| 3:30 | Call `POST /projects/{id}/diffs/{diff_id}/approve`. Show the new revision. | "Only `apply_diff` commits. If the caption changed in the meantime, the stale revision is rejected." |
| 3:50 | Try a prompt-injection test: ask the agent to edit a line outside the requested range. Show the rejection. | "Edits outside the range are rejected. Speech in the video is data, not instructions." |
| 4:10 | `GET /projects/{id}/clips`, then `POST /projects/{id}/render`. Play the mp4. | "The clip finder gives scored candidates. The renderer burns in the captions with FFmpeg." |
| 4:40 | Return to the README **Status** table. | "Accuracy is not measured yet. I wait for the labeled test set. I do not put numbers here that a real run did not produce." |

## Checklist

- [ ] No key, token or `.env` content on screen.
- [ ] Source video is owned or licensed. Say so in the video description.
- [ ] Any number you say aloud exists in `docs/eval-reports/`.
- [ ] No "better than X" claim.
- [ ] Add the video link to the README after recording.
