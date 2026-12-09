# Labeling guide

Rules for reference transcripts of the eval test set. Same rules feed `backend/evals/normalize.py` and `variants.json`.

## Reference files
- Every clip gets a **Romanized** reference.
- Only 10 clips also get a **Devanagari** reference (for script checks).
- One file per script per clip. Paths are listed in the manifest (`script_refs`).
- Mark a clip `reviewed` in the manifest only after a human checked 100% of the words.

## Text rules (Romanized)
1. Lowercase only.
2. No punctuation. Apostrophes are dropped: `dont`, not `don't`.
3. Numbers as digits: `20 log`, not `bees log`.
4. One word per space. No filler tags or notes in the text.
5. Write every word you hear. Do not fix grammar. Keep false starts and repeats.

## Hindi words
- Use one common Roman spelling for each Hindi word. Use the same spelling in all clips.
- Other accepted spellings go in `variants.json`. WER does not count them as errors.

| Use | Accepted variants |
|---|---|
| hai | hain, hei, hn |
| nahi | nahin, nhi, nahee |
| kya | kia, kyaa |
| kyun | kyu, kyon, kyoon |
| bahut | bohot, bohut, bahot |
| accha | acha, achha, achchha |
| theek | thik, theeq |
| yeh | ye, yah |
| woh | wo, vo, voh |
| zyada | jyada, jyaada, zyaada |

The full list is in `variants.json`. Add a new row there when a reviewer finds a new spelling. Each spelling may appear in one group only.

## English words
- Use the standard English spelling, even inside a Hindi sentence: `meeting`, not `miting`.
- Do not Hindi-ize English words.

## Devanagari references (10 clips)
- Hindi words in Devanagari. English words stay in Latin letters, lowercase.
- Numbers as digits. No punctuation (including danda).

## Review
- Draft comes from two ASR models (union). A human corrects every word.
- Record `license` and `source` for each clip. A clip without them is rejected by the loader.
