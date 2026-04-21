# Anki Japanese Mining Pipeline

A pipeline for mining high-quality Anki cards from Japanese video content.
Local pre-filter (janome + known-word list) → LLM classification (Claude
Haiku) → ranked Anki CSV.

## Files

- **DESIGN.md** — full design document. Read this first. Covers i+1
  filtering, three-card-type system, sorting algorithm, vocab/grammar
  card templates, pattern deduplication via canonical_id registry, API
  setup and cost.
- **miner.py** — v1 prototype. Pure local pipeline (janome + wordfreq +
  hand-built grammar regex). Useful as a baseline.
- **miner_v2.py** — v2 prototype with LLM classification stage. Mock LLM
  layer included so you can run without an API key. Flip `USE_MOCK_LLM`
  to `False` once you have one.
- **anki_cards.csv** — example output from miner_v2.py.

## Quick start

```bash
pip install janome wordfreq mecab-python3 unidic-lite ipadic anthropic yt-dlp
python miner_v2.py
```

## Download a YouTube video

```bash
python download.py "https://www.youtube.com/watch?v=VIDEO_ID"
```

Downloads to `./downloads/`: the `.mp4`, Japanese `.vtt` subtitles (manual
preferred, auto-generated fallback), and an `.info.json` metadata file.
Import the `.vtt` into `subtitle_editor.html` to clean subtitles before mining.

Output goes to `anki_cards.csv` and stdout.

## To run with real LLM

1. Sign up at platform.claude.com (free $5 credit, no card required)
2. Get an API key from the console
3. `export ANTHROPIC_API_KEY=sk-ant-...`
4. In `miner_v2.py`, set `USE_MOCK_LLM = False`
5. Set a monthly spend limit in the console as a safety net

For this workload, expect ~$0.07 per episode at standard rates,
~$0.035 with the Message Batches API.

## Where to extend

The current scripts are prototypes covering Stages 1–4. Not yet implemented
(see DESIGN.md for full specs):

- **Pattern registry & dedup** — load existing `pattern_registry.json`,
  pass to LLM in prompt, route results to append-vs-create
- **0-unknown grammar pass** — send all-known sentences to LLM with
  "return null unless meaningful pattern present" to catch grammar-only
  mining opportunities
- **Anki package output** — write `.apkg` directly instead of CSV (use
  `genanki` library)
- **Audio/image fields** — wire candidate dict to include audio_path,
  image_path, source_ref from your YouTube clipper
- **Prompt caching** — cache the registry + prompt template (90% off
  input tokens once registry > 1KB)
- **Known-word sync** — read from Anki "mature" tag export instead of
  hardcoded set
