# Project: Japanese Anki Card Mining Pipeline

You are continuing a project that was started in a claude.ai chat session. The
full design reasoning is in `DESIGN.md` — read it first if you haven't.

## What this is

A pipeline for mining high-quality Anki cards from Japanese video content,
initially from Splinter Cell Chaos Theory JP dub playthroughs. The owner is
targeting JLPT N2, currently ~N3, and is specifically interested in rough
masculine / military register, casual contractions (〜ちまう, 〜じゃねえ),
and imperative forms common in this source material.

## Architecture (four stages)

1. **Local pre-filter** (janome + wordfreq) — tokenize, match against known-word
   list, rate readiness (skip / ready / soon / defer)
2. **LLM classification** (Claude Haiku 4.5) — batch-classify ready candidates
   into vocab/grammar/idiom with canonical_id for dedup
3. **Score** — combine word frequency + readiness into priority
4. **Output** — ranked CSV for Anki import, routed to three note types

See `DESIGN.md` for the full rationale behind each stage, the i+1 rule, the
parallel-examples principle for grammar cards, and the LLM-emits-canonical_id
approach to pattern deduplication (explicitly *not* TF-IDF — see the doc for
why).

## Repo contents

- `DESIGN.md` — design doc, full rationale
- `README.md` — quick start
- `miner.py` — v1 prototype, pure local pipeline
- `miner_v2.py` — v2 prototype with mock LLM layer (flip `USE_MOCK_LLM = False`
  once API key is set up)
- `subtitle_editor.html` — standalone web app for cleaning subtitles before
  mining; supports YouTube embed, local video files, SRT/VTT import/export,
  and a "mining JSON" export that feeds directly into the miner
- `anki_cards.csv` — example output from miner_v2

## Known unfinished work

The prototypes cover stages 1–4 at a baseline level. Explicitly not yet done:

- **Pattern registry & dedup routing.** The LLM should emit `canonical_id` +
  `family_id` per card, and on existing matches the code should append to the
  existing card's `ParallelExample` fields rather than create a duplicate.
  Registry lives in `pattern_registry.json` (doesn't exist yet).
- **0-unknown grammar pass.** Stage 1 drops all-known sentences that contain
  novel grammar (e.g. 〜ちまう in a sentence where you know every word).
  Fix: send those to the LLM too with "return null unless meaningful pattern
  present."
- **Anki package output.** Currently emits CSV; upgrade to `.apkg` via the
  `genanki` library so note templates ship with the cards.
- **Audio/image fields.** The miner candidate dict doesn't yet carry
  `audio_path`, `image_path`, `source_ref` — needs to match the schema
  exported by `subtitle_editor.html` (mining JSON).
- **Prompt caching.** 90% off cached input tokens once registry > ~1KB. Cache
  the prompt template + registry.
- **Known-word sync.** Currently hardcoded set in Python; should load from
  Anki "mature" tag export.

## Three card templates

See `DESIGN.md` for full field schemas. Summary:

- **Vocab** — sentence + audio + image + target word/reading/gloss + usage
  note + separate translation behind reveal toggle
- **Grammar** — sentence + audio + image + pattern form + rule + **two
  parallel examples** (non-negotiable — one doesn't teach a pattern) +
  contrast note showing the standard/neutral equivalent
- **Idiom** — sentence + audio + image + phrase + figurative meaning +
  literal breakdown + usage register

Color-code at render time: purple for vocab, teal for grammar, (suggest a
third ramp for idioms — coral probably).

## Style and constraints

- Japanese-aware: use `<ruby>` furigana only on target kanji, not all
- Registers matter: `register_note` field should call out rough-masculine,
  military/tactical, formal, etc. — the owner is studying this source
  specifically for those registers
- All output should work in Anki's dark mode (card CSS must include a
  `.nightMode .card` variant)

## When working on this

- Python 3.10+, dependencies: `janome wordfreq mecab-python3 unidic-lite
  ipadic anthropic`
- Test data is embedded in `miner_v2.py` as `CANDIDATES` + `KNOWN_WORDS`
- The owner uses Claude Code on Bedrock at work — you may hit similar
  patterns they're already comfortable with
- API key goes in `ANTHROPIC_API_KEY` env var; default model for mining is
  Haiku 4.5
- For real mining runs, use the Message Batches API (50% discount, async)

## How to continue

First message from the owner will probably tell you what to work on next.
If it's open-ended, the most useful next step is implementing the pattern
registry + dedup routing, since it's blocking the append-don't-duplicate
behavior that makes grammar cards actually useful at scale.
