# Local speech setup (Hinglish, GPU)

Measured on one 139 s film clip, no reference transcript. These are timings and eyeball checks, not WER.

| Model | Device | Time |
|---|---|---|
| Hinglish fine-tune (Whisper-Hindi2Hinglish-Apex, CT2 int8) | CPU | 539 s |
| Hinglish fine-tune | RTX 2050, `int8_float16` | 12 s |
| `large-v3-turbo` | CPU | 373 s |

Full job (audio, ASR, Gemini cleanup): about 3 min.

## 1. Convert the Hinglish model
Run once. Store the output outside the repo.

```
ct2-transformers-converter --model Oriserve/Whisper-Hindi2Hinglish-Apex \
  --output_dir C:/Users/<you>/models/whisper-hindi2hinglish-apex-ct2 \
  --quantization int8 --copy_files tokenizer.json preprocessor_config.json
```

## 2. GPU libraries
`uv sync --extra asr --extra gpu` (in `backend/`). The adapter registers the CUDA DLL folders on Windows.

## 3. Worker environment
```
CLIPCAP_ASR=hinglish
HINGLISH_ASR_MODEL_ID=<path to the converted model>
WHISPER_DEVICE=cuda
WHISPER_COMPUTE_TYPE=int8_float16
CLIPCAP_CLEANUP=1
```
Optional: `WHISPER_INITIAL_PROMPT`.

Windows worker: `uv run rq worker clipcap --worker-class rq.SimpleWorker`.

## Known problems
- Repeated words: a run of the same word longer than 2 collapses to one word (`collapse_repeats`).
- Language: on the 139 s clip, language `en` kept the opening lines that `hi` dropped, so the adapter keeps `auto-hinglish` -> `en`. One clip, eyeball check, not WER.
