# Glossary

## Captions

**Caption JSON**: The single source of truth for one project. Holds segments, words, styles, clips and a revision number.
_Avoid_: transcript file, captions file

**Segment**: A span of speech with start and end time and a list of words. Has a status: ok, flagged or fallback.
_Avoid_: sentence, chunk

**Word**: One spoken word with text, start, end, confidence and language tag.
_Avoid_: token

**Caption line**: One displayed line made by splitting a segment under length, duration and pause limits.
_Avoid_: subtitle, cue

**Revision**: An integer that rises by one on every committed edit. Used to reject stale writes.
_Avoid_: version

**Script**: The writing system of caption text: Romanized or Devanagari.
_Avoid_: alphabet, font

**Style preset**: A named set of caption look values (font, color, outline, position, highlight).
_Avoid_: theme, template

## Speech recognition

**Hinglish**: Speech that mixes Hindi and English in one sentence.
_Avoid_: code-mixed text (use only when talking to linguists)

**Transcriber**: The interface every ASR backend implements. Returns segments and words with times and confidence.
_Avoid_: ASR engine, STT

**WER**: Word error rate against a reference transcript after normalization and the variants table.

**Reference transcript**: A hand-corrected text for one test clip, written under the labeling guide.
_Avoid_: ground truth, gold

**Labeling guide**: The written spelling and normalization rules for reference transcripts.

**Variants table**: A list of accepted spellings for one Hindi word. WER does not count them as errors.

**Cleanup**: The LLM step that fixes spelling and script of ASR text without changing word count or timing.
_Avoid_: correction, post-processing

**Verifier**: The check that rejects a cleanup result if word count, timing or glossary terms change.

**Low-confidence segment**: A segment whose confidence is under the configured threshold.

**Glossary term**: A creator-defined name or brand word that cleanup must keep (P1).

## Agent

**Diff**: A proposed set of caption changes with the base revision. Not applied until approved.
_Avoid_: patch, change set

**Approval**: The user's yes that lets `apply_diff` commit a diff.

**Quality loop**: The LangGraph graph that retries low-confidence segments and verifies cleanup.

**Editing agent**: The LangGraph agent that calls the MCP tools from the editor chat box.

**Failure-mode suite**: The 40 eval cases that test the editing agent on known failure categories.

## Clips

**Clip**: A 15–60 s range of the source video proposed or chosen for a vertical short.
_Avoid_: reel, short (use for the platform format only)

**Clip candidate**: A clip proposed by the clip finder with a score and a reason.
