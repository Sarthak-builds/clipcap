# Hinglish caption quality: research

Researched on 2026-12-11. Research only. No code was changed.
This file holds sources and reasoning, not measured ClipCap results. `docs/eval-reports/` stays for measured results.

How pages were read: a fetch tool read each page and gave a summary. Where a number is quoted, it was copied from the page text. Items from search snippets only are marked **(snippet)**. Items from non-primary pages are marked **(secondary)**. Vendor marketing is marked **CLAIM**. Anything not found is written as "not found".

## Summary

1. No product I checked says "Hinglish" in official docs. Only Sarvam, Gnani, Shunya Labs and Vomo claim code-mixed speech. All of that is marketing (CLAIM). OpusClip's language table has no Hindi.
2. The best local lead is a Hinglish fine-tune of Whisper. Oriserve `Whisper-Hindi2Hinglish-Apex` (Apache-2.0, based on large-v3-turbo, 0.8B params) outputs Roman script. Its WER numbers are self-reported and use a transliterated reference. No film-audio test exists.
3. Our wrong lines ("kansal rasulishan nabar 47") are mostly an ASR problem, not a cleanup problem. A text-only LLM cannot hear the audio. Fix the ASR first.
4. Cheap faster-whisper changes to test first: `condition_on_previous_text=False`, a Roman-Hinglish `initial_prompt` with names and numbers, `hotwords`, Silero VAD, and language `hi` vs auto vs `multilingual=True`. No source gives a measured effect for Hinglish. Each needs an A/B test.
5. Speed: the 13 min for 139 s is far slower than the faster-whisper README CPU result for the `small` model (1m42s for 13 min of audio). Profile each stage before changing models. The Gemini free tier may be a large part of the 13 min. This is inference.
6. `large-v3-turbo` int8 used 1545 MB GPU memory in a faster-whisper benchmark. That fits in 2.4 GB. `large-v3` int8 used 2953 MB. That does not fit. Hardware and audio length of that benchmark were not captured.
7. Our WER normaliser splits Devanagari words at vowel signs. I ran it: 5 Hindi words became 7 tokens. Fix it before any Devanagari or mixed-script scoring.
8. Audio-aware cleanup (Gemini with the audio) is possible. But Google's free tier uses submitted content to improve its products. That conflicts with the local-first privacy default. It must be a per-video opt-in.
9. No paper I found measures Demucs before Whisper on Hindi film speech. Evidence for song lyrics is positive. Evidence for large Whisper models is mixed. Treat it as an experiment.
10. Recommended order: (0) gold set and scorer, (1) faster-whisper settings, (2) Hinglish fine-tune, (3) Demucs on music-heavy clips, (4) cleanup redesign, (5) hosted opt-in as a headroom check only.

---

## 1. Competitors and similar products

### 1.1 What the sources say

| Product | Hindi / Hinglish / code-switch | Speech vendor | Caption fixing | Source |
|---|---|---|---|---|
| OpusClip | DOC: "over 25 languages". The table I read has no Hindi. Some languages are BETA. | Not stated | Text-based and timeline editing; "Change Captions" article | https://help.opus.pro/docs/article/video-languages-supported.md |
| Submagic | CLAIM: "118 languages with 99% accuracy". A Hindi page exists (not read). | Not stated | CLAIM: "fix any word in a click" | https://www.submagic.co/ |
| CapCut | CLAIM: "20+ languages". Hindi not named on the page. User picks the spoken language first. Own SRT can be uploaded. | Not stated | Not verified | https://www.capcut.com/tools/ai-caption-generator |
| Captions (captions.ai) | CLAIM: "100+ languages". Hindi not named. | Not stated | Not verified | https://captions.ai |
| Descript | Could not verify language list. Transcript editing: "Delete a word... and the footage goes with it". | Not stated | DOC: edit by transcript; "Underlord" AI assistant | https://help.descript.com/ |
| VEED | CLAIM: "125+ languages"; a Hindi subtitles page exists. | Not stated | CLAIM: edit captions for brand terms by hand. No custom dictionary found. | https://www.veed.io/tools/auto-subtitle-generator |
| Kapwing | Could not verify. Page returned no content. | Not stated | Could not verify | https://www.kapwing.com/tools/subtitle-generator |
| YouTube auto captions | DOC: Hindi is in the auto-caption list. Hinglish not mentioned. "Multiple languages at the same time" is listed as a cause of poor captions. | Not stated ("machine learning") | Creator can edit captions | https://support.google.com/youtube/answer/6373554 |
| Rev, Otter | Could not verify. Pages failed or were empty. | n/a | n/a | https://www.rev.com/languages , https://otter.ai/languages |
| Vomo | CLAIM: "90+ languages", "Mixed languages included". Hindi not named. A notes product, not a caption burner. | Not stated | Speaker labels (CLAIM) | https://vomo.ai |
| Sarvam | CLAIM: "22 Indic languages". Docs show a `codemix` mode and a `translit` (Roman) mode. See section 2. | Own models | Keyterms (50 max) | https://docs.sarvam.ai/api-reference-docs/api-guides-tutorials/speech-to-text/overview |
| Gnani | CLAIM: "handles code-mixed speech". Own model "Prisma". Keyterm boosting claimed. | Own | Keyterm boosting (CLAIM) | https://gnani.ai |
| Shunya Labs | DOC (their `llms.txt`): "Horizon Code-Switch: Transcription when speakers mix languages". Hindi not named in text I read. | Own | Diarization documented | https://shunyalabs.ai |
| Bhashini | Could not verify. Page returned only a title. | n/a | n/a | https://bhashini.gov.in |
| Subtitle Edit (open source) | DOC: engines include Whisper CPP, Purfview Faster Whisper XXL, WhisperX, Qwen3 ASR, Google Chirp and others. Purfview has "Multilingual (detect per segment)". | Pluggable | Word lists feature exists (page not read) | https://subtitleedit.github.io/subtitleedit/features/speech-to-text.html |

### 1.2 What this means

- Fact: I found no official statement that names "Hinglish" for the mainstream clip tools. Their Hinglish quality is unknown. Do not claim "better than X". CLAUDE.md §9 already bans that before the competitor check.
- Fact: the only products that state code-mixing support are Indian speech vendors and a notes app. All are CLAIMs. None publish a Hinglish benchmark I could read.
- Fact: Subtitle Edit already offers "detect language per segment" for Whisper. That is the same idea as faster-whisper `multilingual=True` (section 3).
- Fact: no product I read documents a custom dictionary for captions. Sarvam, Gnani, Deepgram and ElevenLabs offer keyterm boosting in their APIs (section 2). ClipCap's glossary is the same idea.
- Not verified: which ASR vendor OpusClip, Submagic, CapCut, Captions, VEED use.

---

## 2. ASR options for Hinglish

### 2.1 Open models (can run locally)

| Model | Licence | Size | Output | Local on 2.4 GB VRAM / CPU? | Evidence |
|---|---|---|---|---|---|
| `openai/whisper-large-v3` | Apache-2.0 (card metadata) | 1550 M | Devanagari or Roman, by prompt/language | int8 used 2953 MB in a faster-whisper benchmark: does not fit. CPU: slow. | Card reports Hindi WER 26.8 on Vaani benchmark (self-reported). https://huggingface.co/openai/whisper-large-v3 |
| `openai/whisper-large-v3-turbo` | MIT | 809 M; decoder 32 → 4 layers | Same | int8 used 1545 MB: fits. | "minor quality degradation". No Hindi-specific figure on card. https://huggingface.co/openai/whisper-large-v3-turbo |
| `Oriserve/Whisper-Hindi2Hinglish-Prime` | Apache-2.0 | Card lists "2B params" (F32); base large-v3 | Roman Hinglish | Too big for 2.4 GB at fp32. int8 CT2 build not on the card. | https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Prime |
| `Oriserve/Whisper-Hindi2Hinglish-Apex` | Apache-2.0 | 0.8B (BF16); base large-v3-turbo | Roman Hinglish | Likely fits as int8 after CT2 conversion. Inference, not tested. | https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Apex |
| `shunyalabs/zero-stt-hinglish` | OpenRAIL (metadata only; licence text not read) | 0.8B (F16); base Whisper Medium | Mixed script (Devanagari + Latin) | Medium-size: our current size class. | Card has no WER table. Example code loads a different repo id. https://huggingface.co/shunyalabs/zero-stt-hinglish |
| IndicWhisper (Vistaar) | MIT | not found | Devanagari | Not tested | Hindi WER: Kathbath 10.3, FLEURS 15.0, CommonVoice 11.4, Gramvaani 26.8. Hindi only; no code-switch test found. https://github.com/AI4Bharat/vistaar |
| `ai4bharat/indic-conformer-600m-multilingual` | MIT; gated (accept terms) | 600 M, CTC + RNNT | Native script | Not tested | Hindi WER 13.2 on Vaani benchmark (metadata). Code-switching: not found. Card points to "Indic-Transcribe" as recommended. https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual |
| `moorlee/qwen3-asr-0.6b-hinglish` (Qwen3-ASR-0.6B fine-tune) | Apache-2.0 per author's forum post **(secondary)** | 0.6B base | Not verified | Not tested | Author reports 15.85 (conversational) vs 24.73 base, and 35.06 vs 50.66 on tutorial speech. ~95 h training. Single author, small data. **(snippet)** https://discuss.huggingface.co/t/open-source-hinglish-asr-fine-tuned-from-qwen3-asr-0-6b-15-85-wer-on-conversational-test/176416 |

Oriserve numbers (self-reported, Apex card):

| Set | whisper-large-v3 | Prime | Apex |
|---|---|---|---|
| Common Voice | 61.94 | 32.43 | 35.96 |
| FLEURS | 50.84 | 28.68 | 29.79 |
| Indic-Voices | 82.56 | 60.82 | 47.64 |

Read these with care:
- The Apex card says the Hindi ground truth "was first transliterated to Hinglish" and WER was computed against that. The Prime card does not say this. Do not compare the cards blindly.
- Fact: a reference in Roman script punishes any model that writes Devanagari. So the gap to large-v3 is probably inflated. This is inference. A Hinglish speech-LLM project notes the same scoring effect **(snippet)**: https://github.com/Kiriti96-Ray/hinglish-speech-llm
- Fact: training data is "noisy Indian-accented Hindi" (550 h Prime, 700 h Apex). This is Hindi read into Roman, not proven code-switched English-heavy speech.
- Not found: dates, faster-whisper / CT2 builds on the official cards. A third-party CT2 build exists (`Hub84/faster-whisper-hinglish-prime`) **(snippet, unverified)**. We can also convert ourselves with CTranslate2's converter (not tested).

Shunya: the card says it is a "lighter version" of a closed product. OpenRAIL has use restrictions. I did not read the licence text. Read it before use.

Public Hindi benchmark pages:
- Open ASR Leaderboard added "Monsoon hi-IN" (Hindi, code-mixed) scored with OIWER, not WER (blog dated 2026-08-28). The text I read has no Whisper Hindi numbers. https://huggingface.co/blog/open-asr-leaderboard-global-south and https://github.com/huggingface/open_asr_leaderboard
- Whisper paper (Hindi per-language results not read): https://arxiv.org/abs/2212.04356
- Vaani benchmark paper says all systems do worse on code-switched tokens **(snippet; context of the "34.1" figure unclear, not used)**: https://arxiv.org/pdf/2606.21408
- HiACC corpus paper says Whisper and Google multilingual models struggle with spontaneous code-switching **(snippet)**: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12329218/

### 2.2 Hosted options (opt-in only, ADR 0004)

| Service | Hindi / code-mix facts | Limits and cost | Privacy facts |
|---|---|---|---|
| Sarvam `saaras:v4` | DOC: modes `transcribe`, `translate`, `verbatim`, `translit` (Roman), `codemix`. Word timestamps (v4 only). Keyterms: 50 max. | REST: 30 s per request. Batch: 2 h per file. Price and free credit: not found. | Retention: not found. https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api |
| Deepgram Nova-3 | DOC: `language=multi` for code-switching. Page says "55 languages". Hindi in that list: not confirmed. | "$200 in free credits" (blog). Blog Hinglish WER "26.97% to 69.53%" across models: CLAIM. Models, data and method are not given. | Not read. https://developers.deepgram.com/docs/multilingual-code-switching , https://deepgram.com/blog/hinglish-voice-ai-speech-recognition |
| ElevenLabs Scribe v3 | DOC: Hindi in the 90+ list, in the ">5% to ≤10% WER" tier (documented for Scribe v2). `secondary_language_codes` for mixed audio. Keyterms up to 1000. | Keyterms add a 20% surcharge. Free tier: not found. File up to 5 GB. | Zero retention only for enterprise. https://elevenlabs.io/docs/capabilities/speech-to-text |
| AssemblyAI | DOC: Hindi in Universal-2, in the ">10% to ≤25% WER" group. No Hindi-English code-switch statement. | Not read | Not read. https://www.assemblyai.com/docs/speech-to-text/pre-recorded-audio/supported-languages |
| Groq | Same Whisper models. `whisper-large-v3` $0.111/h, `whisper-large-v3-turbo` $0.04/h. Docs table lists WER 10.3% and 12% (dataset not stated). `prompt` up to 224 tokens. Word timestamps. | Free tier file limit 25 MB. | "Groq does not retain customer data for inference requests" by default. Logs up to 30 days for troubleshooting. https://console.groq.com/docs/speech-to-text , https://console.groq.com/docs/your-data |
| Gemini audio | Prompt-based transcription. 32 tokens per second of audio. Up to 9.5 h per prompt. Inline limit 20 MB. A dedicated "Gemini Transcribe 1" model exists (word timestamps, 1000-term vocabulary, 93 languages). Hindi not named in the part I read. | Transcribe 1 free tier: 30 RPM, 300 RPD. | Free tier: "Used to improve our products: Yes". Paid: No. https://aistudio.google.com/docs/audio , https://aistudio.google.com/docs/pricing , https://aistudio.google.com/docs/terms |

Fact: Groq serves the same Whisper weights we can run locally. It gives speed, not better Hinglish.
Fact: the free Gemini key cannot be used on private audio without breaking the "private" promise. The terms say Google uses content from unpaid services.
Not found: any independent head-to-head of these services on Hindi-English code-switched speech with numbers.

---

## 3. Techniques for faster-whisper

Defaults come from `transcribe.py` on master (read 2026-12-11): https://raw.githubusercontent.com/SYSTRAN/faster-whisper/master/faster_whisper/transcribe.py

Rule for this section: "Effect" is only a number when a source gives one. Otherwise it says "unmeasured". Unmeasured items are experiments, not fixes.

| Technique | What the source says | Expected effect on our clip |
|---|---|---|
| Language: forced `hi` | Our adapter maps `auto-hinglish` to `hi`. A Hinglish project notes Whisper writes English words in Devanagari phonetically when forced to Hindi **(snippet)**. | Likely reason for "Article tu Oath" style output. Inference. |
| Language: auto | `language=None` detects once per file (default). | Unmeasured. May pick Urdu or English for a mixed file. |
| `multilingual=True` | Docstring: "Perform language detection on every segment." `language_detection_segments`, `language_detection_threshold=0.5` exist. Subtitle Edit offers the same per-segment idea. | Unmeasured. Test it. |
| `initial_prompt` | Docstring only. Paper on rare words: Whisper+prompt cut R-WER from 23.7% to 18.0% and OOV-WER from 60% to 37.1%. The authors say the prompt is meant to hold previous text, not a word list. https://arxiv.org/pdf/2502.11572 | Real but English-based. For us: a short Roman-Hinglish sentence with names ("Article 370, Geneva Convention, Security Council resolution 47") may push both script and spelling. Inference. |
| Prompt risk | CB-Whisper: a naive prompt may cause hallucination on hard data **(snippet)**. https://arxiv.org/abs/2309.09552 | Check for repeated or invented text in A/B. |
| `hotwords` | Docstring: "Hotwords/hint phrases". "Has no effect if prefix is not None." No benchmark found. | Unmeasured. Feed ClipCap glossary terms. |
| VAD (Silero) | `vad_filter` default False in `WhisperModel.transcribe`; default True in the batched pipeline. Defaults: threshold 0.5, `min_silence_duration_ms=2000`, `speech_pad_ms=400`. README: "default behavior is conservative". | Unmeasured on music. Crowd and music may pass as speech. Test. |
| `condition_on_previous_text` | Default True. WhisperX README sets it False by default and says this "reduces hallucination". The batched pipeline forces it False. https://github.com/m-bain/whisperX | Source gives no number. Low cost; test False. |
| Temperature fallback | Default `[0.0, 0.2, ..., 1.0]`. In the batched path only the first value is used. | Non-batched keeps fallback. Batched drops it. Trade-off. |
| Thresholds | Defaults: `compression_ratio_threshold=2.4`, `log_prob_threshold=-1.0`, `no_speech_threshold=0.6`. | Unmeasured. Our 11 of 28 low-confidence segments suggest the log-prob gate may fire. Check logs. Inference. |
| `hallucination_silence_threshold` | Needs `word_timestamps=True`. Default None. In the batched path it is ignored. | Unmeasured. |
| Hallucination guards | "Bag of Hallucinations" study on non-speech audio: https://arxiv.org/abs/2501.11378. Whisper cards warn of repeated text. | Add a repeat/compression check after ASR. Inference. |
| Beam size | Default 5. README benchmarks use 5. | No source on Hindi gain from bigger beams. Leave at 5. |
| Batched inference | README, 13 min audio, large-v2, GPU: fp16 1m03s → 17s with `batch_size=8`; int8 59s → 16s. CPU, `small`, 8 threads, i7-12700K: int8 1m42s → 51s. | About 2x on CPU for `small` (their test). Costs more RAM (1477 MB → 3608 MB in that test). https://github.com/SYSTRAN/faster-whisper |
| Music / vocal separation | Demucs: MIT, but "not maintained anymore" (archived 2025-01-01). `--two-stems=vocals` exists. CPU time "roughly equal to 1.5 times the duration of the track". Lyrics study: Demucs vocals cut Whisper WER from 47.2% to 27.7% **(snippet)** https://arxiv.org/html/2509.17404. Another cited paper found vocals-only was worse than raw audio for large Whisper models **(snippet, via a Vietnamese lyrics paper)** https://arxiv.org/pdf/2510.22295. Separation can raise hallucination **(secondary summary)**. | Mixed. Film dialogue with music is not lyrics. Test on our clip. Cost ~3.5 min CPU for 139 s (from the 1.5x claim). |
| Loudness | Already done (FFmpeg loudness norm). | No source for further gain. |
| `chunk_length` | Docstring: "Leave this unset unless a model author recommends a specific value." | Leave unset. |
| Forced alignment | WhisperX uses wav2vec2 alignment. Its code maps `hi` to `theainerd/Wav2Vec2-large-xlsr-hindi` (read in `alignment.py`). README: words without characters in the model dictionary "cannot be aligned". `ctc-forced-aligner`: 1130+ languages, `--romanize`, but its default model is CC-BY-NC 4.0. `stable-ts`: `align()` takes text, but the repo was archived 2026-05-30. | Not needed while cleanup keeps word count and timing. Needed only if we ever allow merge/split. WhisperX Hindi alignment expects Devanagari characters: Roman text would need romanisation first. Inference. |
| Word confidence | `probability` per word is already stored (`conf`). | Use it to choose what to fix (section 4). No source for a good threshold. Tune on gold set. |

Repo fact (read-only): `faster_whisper.py` calls `transcribe(language=..., word_timestamps=True)` only. No prompt, VAD, hotwords, threshold or `condition_on_previous_text` is set. So every item above is untested in ClipCap.

---

## 4. Cleanup design

### 4.1 Where we are

- The cleanup prompt sees only text. The verifier enforces word count, glossary and script (`backend/app/services/cleanup.py`, ADR 0003).
- Timing is safe by construction: only `text` is copied back, per word (`LlmCleaner.clean`).
- Fact: text-only cleanup cannot recover "Article 370" from "Article tu Oath". It has no acoustic evidence. At best it guesses from context.

### 4.2 Options

| Option | Source evidence | Fit for ClipCap |
|---|---|---|
| Text-only LLM fix (today) | HyPoradise: LLM correction cut WER on many English sets, e.g. WSJ 4.5 → 2.2, Tedlium-3 8.5 → 4.6 (from a trained H2T-LoRA setup, not zero-shot). https://arxiv.org/abs/2309.15701 | Those gains used N-best lists and fine-tuning. We pass one hypothesis, zero-shot. Gains will be smaller. Inference. |
| Same, with N-best | HyPoradise and Whispering LLaMA (relative WER gain 37.66%) use several hypotheses. https://arxiv.org/abs/2310.06434 | faster-whisper can give alternatives by decoding with several temperatures. Not tested. |
| LLM with audio (Gemini) | Gemini accepts audio and a prompt (32 tokens/s). No Hindi or code-switch WER found for Gemini audio. A 2026 paper on Indian-language scoring compares Gemini-2.5-Pro with other systems on IndicVoices but not Whisper: https://arxiv.org/html/2603.00941 | May be the strongest fix for names and numbers. Privacy: opt-in only (section 2.2). Quality: unmeasured. |
| Two-pass: correct, then verify | RobustGER warns that adding raw audio embeddings can harm LLM tuning (cross-modality gap). https://arxiv.org/abs/2401.10446 | Our verifier is already the second pass (structure only). A semantic check (does the change sound like the audio?) is missing. |
| Neighbour context | No Hinglish source. | Send segment i-1 and i+1 as read-only context. Cheap. Inference. |
| Glossary / keyterms | ASR vendors offer it (Sarvam 50, Deepgram 100 per its blog, ElevenLabs 1000). faster-whisper has `hotwords`. | Use both: bias ASR (`hotwords`/prompt) and verify in cleanup (exists). |
| Rule-based romanisation | IndicXlit: MIT, ~11M params, Hindi both directions. Top-1 Hindi accuracy on Aksharantar: 55.59 (Roman → native) and 52.30 (native → Roman), for native words. https://github.com/AI4Bharat/IndicXlit . Aksharantar data: CC-BY (manual) and CC0 (mined). `indic-transliteration`: MIT, schemes like ITRANS and IAST; README shows no chat-style Hinglish. https://github.com/indic-transliteration/indic_transliteration_py | Rules give standard spelling, not "kyun/kyu/kyon" chat spelling. About half of words match exactly by top-1, so a spelling-variant-tolerant metric is needed (section 6). Use only as a fallback for Devanagari output. |
| ASR that writes Roman directly | Oriserve models (section 2). | Removes the romanisation step and its errors. Preferred if the A/B holds. |

### 4.3 Keep timing locked

Current design already works: one output item per input word, same order, same count, hyphen to join (`cleanup_system.txt`). Keep it. If we pass neighbours or audio, keep the same output contract and the same verifier. Do not let the model emit timestamps.

### 4.4 Known failure modes of LLM correctors

From sources:
- Over-correction. HyPoradise's appendix says acoustic information "helps to avoid 'over-correction' cases" (read through a summary, not verbatim). https://arxiv.org/html/2309.15701v2
- No gain, or loss, when the baseline is already good. On LibriSpeech test-other both methods scored worse than baseline (H2T-ft 3.9 vs 3.7) (summary).
- Zero-shot prompting did not help on CHiME-4 or Common Voice accent sets (summary).
- Overfit on fine-tuned correctors (summary).

From inference (no source): prompt injection through transcript text (we already handle it); "helpful" translation to English; changing real words into more common ones; fixing a correct Hinglish spelling into a different valid spelling (looks like an error to a strict metric).

### 4.5 How to measure cleanup

Use the gold set (section 6). Report per step: raw ASR WER, cleaned WER, and:
- Over-correction rate: words that were correct before cleanup and wrong after, divided by correct words before.
- Repair rate: wrong before, correct after.
- Fallback rate: segments the verifier rejected (`status=fallback`). The harness already counts rejects in `cleanup_segment_counted`.
- Script violations (Devanagari left in Roman mode). The verifier checks this.
- Named-entity and number accuracy on a hand-marked list ("370", "47", "Geneva").

---

## 5. Speed on our hardware

Primary facts:
- faster-whisper GPU needs cuBLAS for CUDA 12 and cuDNN 9 for CUDA 12. Newer `ctranslate2` supports only that pair. For CUDA 12 with cuDNN 8 pin `ctranslate2==4.4.0`. For CUDA 11 pin `3.24.0`. The README points Windows users to Purfview's `whisper-standalone-win` "libs" archive. https://github.com/SYSTRAN/faster-whisper
- The CTranslate2 README has no GPU install section for Windows or CUDA versions (not found there).
- faster-whisper benchmark thread #1030 (closed), GPU, 5-beam. Hardware and audio length were not captured in my read. Rows:

| Model | Precision | Time | Max GPU memory |
|---|---|---|---|
| large-v3 | fp16 | 52.0 s | 4521 MB |
| large-v3 | int8 | 52.6 s | 2953 MB |
| distil-large-v3 | fp16 | 26.1 s | 2409 MB |
| distil-large-v3 | int8 | 22.5 s | 1481 MB |
| large-v3-turbo | fp16 | 19.2 s | 2537 MB |
| large-v3-turbo | int8 | 19.6 s | 1545 MB |

Source: https://github.com/SYSTRAN/faster-whisper/issues/1030
- Same thread: users report turbo "hallucinates more on noisy data than v3" and that a conversion had wrong alignment heads (summary). Use a verified conversion.
- `distil-large-v3` is English-focused in the README example (`language="en"`). I found no Hindi evidence for distil models. Skip them.
- OpenAI README: turbo "~8x" relative speed, measured on English with an A100: https://github.com/openai/whisper . Do not use it as a Hindi or CPU number.
- CPU real-time factor for turbo on an i5-12450H: not found. A blog table with 10x / 35x is unsourced and not used.

Inference and plan:
- The README `small` int8 CPU run took 1m42s for 13 min of audio (8 threads, i7-12700K). Our run took 13 min for 2 min 19 s of audio with `medium`. Even if `medium` is several times heavier than `small`, the gap is large. Time each stage (FFmpeg, ASR, word timestamps, Gemini calls, retries) before choosing a model. The free Gemini tier has request limits; retries may add wait time.
- `device="auto"` is the default in `from_env`. Check which device actually ran, and which compute type. The adapter hard-codes `int8`.
- With 2.4 GB free: `large-v3-turbo` int8 (1545 MB) is the realistic top candidate. Needs CUDA 12 libs on Windows. RTX 2050 is an Ampere card, so `int8_float16` should be supported (my knowledge, not verified in a source here).
- A Hinglish fine-tune built on turbo (Apex) has the same size class. It needs conversion to CTranslate2 format. Not tested.

---

## 6. Measuring quality

### 6.1 Problems in our current scorer

`backend/evals/normalize.py` lowercases, removes apostrophes and splits on `[^\w]`. I ran it on `मेहनत तो पूरा करते हैं` (5 words). It returned 7 tokens. Devanagari vowel signs are not `\w` in Python, so words split. Roman text is fine. Fix this before any Devanagari or mixed-script scoring.

Whisper's own normalisers do not help. `BasicTextNormalizer` removes marks (Unicode M*, S*, P*). From the code I infer it would also split Devanagari. `EnglishTextNormalizer` is English only. I did not run them. https://github.com/openai/whisper/tree/main/whisper/normalizers

### 6.2 Spelling variants and script

- Hinglish Roman spelling is not standard. Two correct captions can differ ("kyun" vs "kyu").
- A 2026 paper on Indian-language scoring shows orthographic-aware scoring cut pessimistic error by 6.3 points on average and narrowed model gaps (Gemini vs Canary 18.1 → 11.5). It notes Hindi differences of 5.8 points on average, "attributed to the large number of loaned words". https://arxiv.org/html/2603.00941
- Oriserve scored against a reference transliterated to Hinglish (Apex card). That is one valid route: pick one script, convert all references and hypotheses to it.
- Open ASR Leaderboard uses OIWER for Hindi, with linguists resolving code-switch boundaries. https://huggingface.co/blog/open-asr-leaderboard-global-south
- Mixed Error Rate (MER) was used for Mandarin-English in HyPoradise. https://arxiv.org/abs/2309.15701 . I found no sourced Hinglish-specific MER or switch-point metric.

### 6.3 Proposed metrics (design, not from a source)

1. Primary: WER on Roman text with a small, editable variant table (kyun/kyu/kyon) built from the gold set itself. Report with and without variants.
2. CER on Roman text. Less sensitive to spelling variants.
3. Named-entity and number hit rate on a hand-marked list.
4. Script-conversion step for any model that outputs Devanagari: transliterate with IndicXlit (top-1 about 52%, so noisy). Report the converted score as "approximate".
5. Cleanup metrics from section 4.5.
6. Human check: 20 to 30 segments, two raters if possible, blind A/B of two configs. Small, but real.

### 6.4 Test data without copyright problems

| Set | Licence (from cards) | Notes |
|---|---|---|
| IndicVoices | CC BY 4.0, gated | Hindi hours and code-switch share not stated. https://huggingface.co/datasets/ai4bharat/IndicVoices |
| Kathbath | Card metadata says cc-by-4.0, card text says CC0. Conflict. Gated. | Read speech, 12 languages. https://huggingface.co/datasets/ai4bharat/Kathbath |
| Vaani | cc-by-4.0, gated | Hindi included. No code-switch statement. https://huggingface.co/datasets/ARTPARK-IISc/Vaani |
| Shrutilipi | CC BY 4.0, gated | Radio news. https://huggingface.co/datasets/ai4bharat/Shrutilipi |
| Svarah | CC BY 4.0 | Indian-accented English only. Not Hinglish. |
| Common Voice Hindi | CC0 not verified. HF card says data moved to Mozilla Data Collective (Oct 2025). | |
| FLEURS | Licence not verified (card truncated). | |
| MUCS 2021 Hindi-English | Not found. | Used by third-party Hinglish models for evaluation. |
| HiACC | Licence not verified. | Hinglish adult and child code-switched corpus. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12329218/ |

Repo rule (CLAUDE.md §9): no real media in the public repo. So keep film audio and hand-made references local and git-ignored. Commit only scripts and aggregate scores. A small hand-recorded clip by the user (own voice, own script) can be committed.

Warning: none of these public sets proves Hinglish *film* audio with music. Our own clips are the only match for the stated failure. State that limit in any report.

---

## 7. Recommendation

### 7.1 Ranked plan

Each step ends in the existing harness (`backend/evals/run_asr.py`, `run_cleanup.py`, `wer.py`, `registry.py`, `manifest.py`). I did not read those files beyond their names. Check their input format first.

**Step 0. Gold set and scorer. Do first. No model change.**
- What: pick 3 to 5 clips of 45 to 90 s from the user's own media (mix: clean speech, music under speech, crowd). Hand-correct each into Roman Hinglish. Mark entities and numbers.
- Fix the Devanagari split in `normalize.py`. Add a variant table and CER.
- Time each pipeline stage on the 139 s clip.
- Cost: user time (~1 to 2 h). Privacy: none. Effort: small.
- Why first: without it no A/B is trustworthy. It also answers whether the 13 min is ASR or cleanup.

**Step 1. faster-whisper settings, same model. Expected: unknown size; most likely to help names, numbers and repeated text.**
- Config grid (change one thing at a time): language `hi` vs auto vs `multilingual=True`; `condition_on_previous_text` False; `initial_prompt` (Roman Hinglish sentence with entities); `hotwords` from the glossary; `vad_filter` on; batched pipeline for speed.
- Then try `large-v3-turbo` int8 on GPU (needs CUDA 12 libs on Windows).
- Cost: free. Privacy: local. Effort: small (all in `faster_whisper.py` params and env).
- A/B: raw-ASR WER, CER, entity hit rate, hallucination count (repeated lines), seconds per audio-minute.
- Uncertainty: no source measures these on Hinglish. Some may hurt. The prompt may cause repeats.

**Step 2. Hinglish fine-tune, local. Expected: biggest single gain on Roman spelling, if it holds on our clips.**
- Try `Oriserve/Whisper-Hindi2Hinglish-Apex` (turbo-sized, Apache-2.0) after CT2 conversion, and `shunyalabs/zero-stt-hinglish` (after reading its licence). The `hinglish` adapter and `HINGLISH_ASR_MODEL_ID` env already exist.
- Cost: free; disk and conversion time. Privacy: local. Effort: medium (conversion, verifying timestamps and per-word probabilities still work with the fine-tune).
- A/B: step-1 best vs each fine-tune, on the same gold set, with the Roman-aware scorer.
- Uncertainty: self-reported WER, Hindi-trained, scored against transliterated references. Training sets are not proven to include film audio or heavy English. Word-level timestamps from a fine-tune are not verified.
- Licence note for the README: Apache-2.0 for Oriserve. OpenRAIL for Shunya (terms unread).

**Step 3. Demucs vocal pre-pass for music-heavy clips only. Expected: unknown; could help or hurt.**
- Add as an optional stage: separate vocals, then ASR on the vocals, then compare to raw audio.
- Cost: ~1.5x track length on CPU (README claim). Demucs is unmaintained. Privacy: local. Effort: medium. It needs approval as a new dependency (CLAUDE.md §9).
- A/B: raw vs vocal-stem on the music-heavy gold clips only. Count hallucinated lines too.
- Uncertainty: sources are song lyrics. One cited paper says large Whisper models did better on raw audio.

**Step 4. Cleanup redesign. Expected: small gain after steps 1 and 2; its value is catching leftovers.**
- Send only low-confidence segments (use `conf`). Skip clean ones. This lowers over-correction risk and Gemini calls.
- Add neighbouring segments as read-only context.
- Add few-shot Hinglish examples and the glossary. Keep the same output contract and verifier.
- Add an over-correction metric to `run_cleanup.py`.
- Optional, opt-in only: Gemini with the audio clip plus the draft text. Show a notice that free-tier content may be used by Google. Use a paid key or Vertex terms if privacy matters.
- Cost: free tier requests; effort: small to medium. Privacy: text-only is the same as today (text goes to Gemini already). Audio mode is a new disclosure.
- A/B: cleanup off vs current vs new, using the metrics in 4.5.

**Step 5. Hosted headroom check, not a default.**
- Run Sarvam (`codemix` and `translit` modes) or ElevenLabs Scribe on public or user-owned clips only, once, to learn how far local is from the best hosted option. Price and free credit for Sarvam: not found. Deepgram has "$200 in free credits" per its blog.
- Cost: unknown to small. Privacy: audio leaves the machine. Opt-in per video (ADR 0004). Effort: small (Sarvam and Groq adapters exist).
- Use: a ceiling number for the eval report, plus a CV talking point.

**Parked:** IndicConformer (gated, no code-switch evidence), Qwen3-ASR Hinglish fine-tune (single-author, small data), distil models (English focus), alignment tools (not needed while word count is locked).

### 7.2 What the sources prove, and what is inference

Proven by sources:
- Licences and sizes in section 2 (from cards and READMEs).
- Oriserve self-reported WERs, and the reference method of the Apex card.
- Our normaliser splits Devanagari (I ran it).
- faster-whisper defaults, and the GPU memory figures for turbo/large-v3/distil int8 (hardware not captured).
- Google's free-tier data-use terms.
- Sarvam modes and limits; Groq prices as printed in its docs.

Inference (needs the A/B test):
- That forced `hi` causes the English-word errors.
- That a Hinglish fine-tune helps on film audio with music.
- That the 13 min is mostly not ASR.
- That `condition_on_previous_text=False`, prompts, hotwords and VAD help on Hinglish.
- That Demucs helps on film dialogue.
- That audio-aware cleanup beats text-only cleanup on Hindi.
- That turbo int8 fits and runs well on the RTX 2050.

### 7.3 Open gaps

- No Hinglish film-audio benchmark exists in what I found.
- No independent hosted-vs-local Hinglish comparison with numbers.
- Could not read: Rev, Otter, Kapwing, Bhashini, Descript language lists; Sarvam price and retention; Deepgram Hindi list; FLEURS and Common Voice Hindi licence text; MUCS source.
- Tool-read pages were summarised by a fetch tool. Verify any number you plan to publish against the live page.

---

## Sources

Official docs, cards, repos:
- faster-whisper README: https://github.com/SYSTRAN/faster-whisper
- faster-whisper `transcribe.py`: https://raw.githubusercontent.com/SYSTRAN/faster-whisper/master/faster_whisper/transcribe.py
- faster-whisper `vad.py`: https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/vad.py
- faster-whisper turbo benchmark thread: https://github.com/SYSTRAN/faster-whisper/issues/1030
- OpenAI Whisper README: https://github.com/openai/whisper
- Whisper normalisers: https://github.com/openai/whisper/tree/main/whisper/normalizers
- whisper-large-v3: https://huggingface.co/openai/whisper-large-v3
- whisper-large-v3-turbo: https://huggingface.co/openai/whisper-large-v3-turbo
- Oriserve Prime: https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Prime
- Oriserve Apex: https://huggingface.co/Oriserve/Whisper-Hindi2Hinglish-Apex
- Shunya zero-stt-hinglish: https://huggingface.co/shunyalabs/zero-stt-hinglish
- Shunya Labs: https://shunyalabs.ai
- AI4Bharat Vistaar / IndicWhisper: https://github.com/AI4Bharat/vistaar
- IndicConformer: https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual
- IndicXlit: https://github.com/AI4Bharat/IndicXlit
- Aksharantar: https://huggingface.co/datasets/ai4bharat/Aksharantar
- indic-transliteration: https://github.com/indic-transliteration/indic_transliteration_py
- WhisperX: https://github.com/m-bain/whisperX (alignment code: https://github.com/m-bain/whisperX/blob/main/whisperx/alignment.py)
- stable-ts: https://github.com/jianfch/stable-ts
- ctc-forced-aligner: https://github.com/MahmoudAshraf97/ctc-forced-aligner
- Demucs: https://github.com/facebookresearch/demucs
- Sarvam STT docs: https://docs.sarvam.ai/api-reference-docs/api-guides-tutorials/speech-to-text/overview , https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/rest-api
- Deepgram code-switching docs: https://developers.deepgram.com/docs/multilingual-code-switching
- Deepgram Hinglish blog (vendor, 2026-05-28): https://deepgram.com/blog/hinglish-voice-ai-speech-recognition
- ElevenLabs STT: https://elevenlabs.io/docs/capabilities/speech-to-text , https://elevenlabs.io/docs/api-reference/speech-to-text/convert
- AssemblyAI languages: https://www.assemblyai.com/docs/speech-to-text/pre-recorded-audio/supported-languages
- Groq STT and data: https://console.groq.com/docs/speech-to-text , https://console.groq.com/docs/your-data
- Gemini audio, pricing, terms (redirected from ai.google.dev): https://aistudio.google.com/docs/audio , https://aistudio.google.com/docs/pricing , https://aistudio.google.com/docs/rate-limits , https://aistudio.google.com/docs/terms
- Open ASR Leaderboard: https://github.com/huggingface/open_asr_leaderboard , https://huggingface.co/blog/open-asr-leaderboard-global-south
- Subtitle Edit speech-to-text: https://subtitleedit.github.io/subtitleedit/features/speech-to-text.html
- OpusClip languages: https://help.opus.pro/docs/article/video-languages-supported.md
- Submagic: https://www.submagic.co/ ; CapCut: https://www.capcut.com/tools/ai-caption-generator ; Captions: https://captions.ai ; VEED: https://www.veed.io/tools/auto-subtitle-generator ; Descript: https://help.descript.com/ ; YouTube: https://support.google.com/youtube/answer/6373554 ; Vomo: https://vomo.ai ; Gnani: https://gnani.ai
- Dataset cards: https://huggingface.co/datasets/ai4bharat/IndicVoices , https://huggingface.co/datasets/ai4bharat/Kathbath , https://huggingface.co/datasets/ai4bharat/Svarah , https://huggingface.co/datasets/ARTPARK-IISc/Vaani , https://huggingface.co/datasets/ai4bharat/Shrutilipi , https://huggingface.co/datasets/mozilla-foundation/common_voice_17_0

Papers (arXiv):
- Whisper: https://arxiv.org/abs/2212.04356
- HyPoradise (LLM ASR correction): https://arxiv.org/abs/2309.15701
- Whispering LLaMA: https://arxiv.org/abs/2310.06434
- GenSEC: https://arxiv.org/abs/2409.09785
- RobustGER: https://arxiv.org/abs/2401.10446
- Orthographically-informed evaluation for Indian languages: https://arxiv.org/abs/2603.00941
- Whisper rare words and prompts: https://arxiv.org/pdf/2502.11572
- CB-Whisper (snippet): https://arxiv.org/abs/2309.09552
- Whisper hallucinations on non-speech: https://arxiv.org/abs/2501.11378
- Music source separation for lyrics with Whisper (snippet): https://arxiv.org/abs/2506.15514
- SongPrep (snippet): https://arxiv.org/html/2509.17404
- Vietnamese lyrics (snippet): https://arxiv.org/pdf/2510.22295
- Vaani benchmark (snippet): https://arxiv.org/pdf/2606.21408
- HiACC corpus (snippet): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12329218/

Secondary / community (labelled in text):
- Qwen3-ASR Hinglish fine-tune forum post: https://discuss.huggingface.co/t/open-source-hinglish-asr-fine-tuned-from-qwen3-asr-0-6b-15-85-wer-on-conversational-test/176416
- Hinglish speech-LLM scoring note: https://github.com/Kiriti96-Ray/hinglish-speech-llm
