# Japanese Anki Card Mining Pipeline

A system for mining high-quality Anki cards from Japanese-language video content
(initially: Splinter Cell Chaos Theory JP dub playthroughs) targeting N2-level
study with a focus on rough masculine speech, military/tactical register, and
casual contractions.

---

## Concerns to keep in mind

Before building anything, four real risks with this source material:

**Register mismatch with N2.** Chaos Theory dialogue is military/spy fiction —
rough masculine speech (だろ, じゃねえ, ぞ/ぜ endings), radio-filtered tactical
chatter, command forms, terse hardboiled delivery. Genuinely useful for media
comprehension and certain social registers, but N2 leans on news, essays, and
semi-formal written Japanese. Treat this deck as *enrichment* alongside N2
material, not a substitute. Otherwise you'll get very good at sounding like
Sam Fisher and awkward in a business email.

**Audio hygiene for shadowing.** Gameplay has SFX, music, radio filters,
gunfire. Shadowing against dirty audio is frustrating and reinforces
mis-hearing. Spot-check whether your clipper can isolate clean dialogue lines —
or prefer cutscenes/briefings where audio is cleaner.

**The volume trap.** Unfiltered playlist → thousands of candidate cards →
reviews outpace learning → deck bankruptcy. Apply i+1 ruthlessly. Realistic
yield is 10–20 minable lines per hour of source, not every line.

**Context loss.** Isolated lines from game dialogue often don't parse without
the situational frame. A screenshot on the front solves 80% of this.

---

## i+1 — what it actually means

i+1 is a rule for what you *mine*, not what you *watch*. Watch the episode
normally; only a fraction of lines will qualify. Your tool generates candidates;
i+1 is the keep-or-discard filter you apply afterward.

**The test, per candidate line.** Count things you can't parse on first
read/listen. Not "have I seen this before" but "do I understand it without
reaching for a dictionary."

| Unknowns | Action |
|----------|--------|
| 0 | skip — no learning value, just review tax |
| 1 | mine — that's your target |
| 2+ | defer — re-scan later |

The "1" can be a word, grammar pattern, set phrase, or unfamiliar *usage* of
a known word (you know 切る but not 思い切って). Proper nouns don't count.

**Establishing the "known" baseline.** Three tools stack well:

- **Yomitan** (browser hover dictionary) — if you reached for it, that token
  was unknown. No self-deception.
- **JPDB.io** — closest thing to an i+1 machine. Ingests media, compares
  against your known-word list, scores each sentence by unknown count.
- **Bunpro** or *Dictionary of Japanese Grammar* for grammar — if the
  construction isn't "mentally owned," mark it unknown.

**Defer, don't delete.** A 2-unknown line today is often a 1-unknown line in
a month. Tag deferred lines and re-scan periodically.

**Triage trick for near-misses.** If a line has exactly 2 unknowns and one is
a high-frequency word, make a plain vocab card for that word first. A few days
later the line is i+1 and you mine it properly.

**Sanity check on yield.** For N2 on game dialogue, expect roughly 5–15
mineable lines per episode after filtering. If you're marking 50, your
"known" bar is too strict. If you're marking 0, the material is too easy
for mining.

---

## Categories

Three card types, mapped to what the learning *target* actually is:

- **Vocab** — single word/compound you don't know. Target is the word.
- **Grammar** — a construction you don't own. Target is the pattern, not the
  words filling it. (〜てしまう, 〜ものだから, 〜に決まっている)
- **Idiom** — a fixed phrase where meaning is non-compositional. You could
  know every word individually and still miss the meaning. (手を打つ, 腹を割って話す)

The distinction matters for *card design*, not just sorting. Don't mix
categories in one card. If a line has both a vocab target and an idiom, pick
one and defer the other.

---

## Sorting algorithm

Two signals combine to determine study order.

**Signal 1 — Word frequency score.** Every unknown has a frequency rank
(JPDB, JLPT lists, or a corpus). High-frequency unknown = high priority
because it unblocks more future sentences.

**Signal 2 — i+1 readiness score.** A card is "ready" if it's currently i+1
given your known list. A card is "blocked" if it still has 2+ unknowns. This
creates a dependency graph: learning card A (frequent word) unblocks card B
(which had A as its second unknown).

**Combined formula:**

```
priority = (8 - target_zipf) × readiness_multiplier

readiness_multiplier:
  i+1 ready now       → 1.0
  1 unknown away      → 1.5
  2+ unknowns away    → 3.0
```

Lower priority = study sooner.

**In practice:**
1. Extract all unknowns across your candidate pool
2. Sort *unknowns* by frequency — build vocab cards for the top ones first
3. Each time you mark a word known, re-score pending candidates — some flip
   from blocked to ready
4. Mine newly-ready lines next

Cap each session at 10–15 new cards. Without a cap, the frequency sort just
becomes a new way to mine too many cards.

---

## Architecture: local pre-filter + LLM classification

```
Stage 1 (local)   janome tokenize → filter against known words → readiness tier
Stage 2 (LLM)     batch classify ready candidates → category/target/card content
Stage 3 (score)   combine readiness + target frequency → priority
Stage 4 (output)  ranked list, Anki-ready CSV
```

**Cost boundary.** Everything in Stage 1 runs on your laptop in milliseconds.
The LLM only sees sentences that passed the i+1 filter. For a 25-min episode
yielding ~150 candidates from your clipper, ~60 surviving stage 1, you're
looking at 6 batched API calls — under a cent at Haiku 4.5 prices with the
batch API discount.

**Division of labor.** Local code decides "is this i+1 for me?" The LLM can't
guess what you personally know. The LLM decides "given the unknowns, what's
the actual learning target, what category, what card content?" Regex and
dictionaries fall over here — especially for idioms (which survive
conjugation), grammar patterns, and register notes (spotting 〜ちまう as
rough contraction of 〜てしまう).

**Batch, don't loop.** One API call per sentence is slow and expensive. Send
10 sentences per call. Use the Message Batches API for overnight runs — 50%
off for non-realtime work.

**LLM output schema (JSON, per candidate):**

```json
{
  "category": "vocab | grammar | idiom",
  "target_form": "string (front of card)",
  "target_reading": "かな",
  "target_gloss": "short English",
  "register_note": "string or null",
  "usage_note": "string",
  "extra_examples": ["example1", "example2"],
  "blocking_difficulty": "string or null"
}
```

The `blocking_difficulty` field catches cases where a line is technically
i+1 by vocab count but wraps that unknown in a construction you don't own
yet — e.g. 即座に as a secondary unknown, 〜たら conditional, 尽くせ imperative.

**Settings for consistency:** temperature 0, strict JSON schema, few-shot
example in the prompt. LLMs drift less when output shape is rigid.

---

## Edge case: grammar-only sentences

The pure i+1 vocab filter drops sentences where every word is known but the
*grammar* is novel. Example: `やばい、見つかっちまった。` — all content words
in the known list, but 〜ちまう is the pattern worth studying.

Two fixes:

1. **Local regex screen** for grammar patterns you care about — let those
   sentences through to the LLM even with 0 unknowns.
2. **Send 0-unknown sentences to the LLM anyway** with "only return a card if
   there's a meaningful grammar/idiom target." Cheap because most return null.

Option 2 is simpler and catches patterns you haven't thought to regex for yet.

---

## Vocab card template

**Field schema:**

```
1. Sentence              目標を排除しろ。
2. SentenceAudio         [sound:sc_ep03_0142.mp3]
3. Image                 [sc_ep03_0142.jpg]
4. TargetWord            排除
5. TargetReading         はいじょ
6. TargetGloss           elimination, removal (tactical)
7. SentenceTranslation   Eliminate the target.
8. UsageNote             Noun + する. Combat/security register.
9. Register              military / tactical
10. Source               Splinter Cell CT · Ep03 · 01:42
11. Tags                 #sc-ct #military #ep03 #char-sam
```

`TargetReading` is its own field, not embedded in `TargetWord`. Keeps it
filterable and lets you hide it on the front. `SentenceTranslation` is
separate from `TargetGloss` — gloss is what you're learning, translation is
the safety net you reveal only when stuck. Mixing them trains you to read
English instead of Japanese.

**Card 1 — Listening (the primary card):**

Front: audio plays automatically + image. No text. You hear the line, see
the scene, try to parse it.

Back: audio replays, sentence shown, target word + reading + gloss, usage
note, register. Translation and source behind reveal toggles
(`{{hint:Field}}`). The reveal friction is what stops you from defaulting
to English.

**Card 2 — Production (optional):**

Same note, different card. Front shows gloss + reading; back shows the
sentence. Tests recall, not just recognition. Worth turning on once a card
matures via Card 1. Two cards per note doubles reviews — start with just
Card 1 enabled.

**Styling that matters:**

- Sentence at 24px+, target word visibly larger or bolded
- Furigana via `<ruby>` only on new/target kanji, not every kanji
- Image dimmed (`opacity: 0.85`) so it provides context without competing
- Dark mode that actually works (`#e8e6e3` on `#1e1e1e`, not white-on-black)

**Don't add** a "literal translation" or "grammar breakdown" field to vocab
cards. That's idiom and grammar territory. Vocab stays lean — one word, one
meaning, one example, one image. The discipline is what makes them
reviewable in 8 seconds instead of 40.

---

## Grammar card template

**Why two parallel examples — the core principle:**

A single example doesn't teach a pattern. It teaches *that specific sentence*.
Your brain memorizes "見つかっちまった" as a phrase, not 〜ちまう as a
transformation rule. You'll recognize the sentence on review and feel like
you know it, but freeze on 食べちまった in the wild.

Two examples force *abstraction*. When you see:

- 見つかっちまった (got found out — passive verb)
- 忘れちまった (forgot — transitive verb)

…your brain extracts what's *common* between them. The common part is the
rule: 〜て form + しまう → 〜ちまう. The varying part (verb stem, meaning
context) is noise to filter out. That subtraction is the actual learning event.

Three is better than two for nuanced patterns; two is the floor.

The examples should *vary along the dimensions you want generalized* and stay
constant along the dimensions where the rule is fixed:

| Pattern | Vary | Hold constant |
|---------|------|---------------|
| 〜ちまう | verb type, subject, register context | the contraction itself |
| 〜なければならない | verb, formality | the obligation meaning |
| 〜じゃないか | speaker stance (challenge/agreement/realization) | the seeking-response function |

If both examples vary in *the same way*, you've shown one example twice.

**Field schema:**

```
1. Sentence              やばい、見つかっちまった。
2. SentenceAudio         [sound:sc_ep04_0823.mp3]
3. Image                 [sc_ep04_0823.jpg]
4. PatternForm           〜ちまう
5. PatternReading        ちまう
6. PatternMeaning        casual contraction of 〜てしまう
7. UsageRule             Signals completion with regret/finality. Rough masculine register.
8. ParallelExample1      忘れちまった。 (forgot — transitive)
9. ParallelExample1Gloss I forgot.
10. ParallelExample2     やっちまったな。 (did it / messed up — set phrase)
11. ParallelExample2Gloss Well, I did it now (regret).
12. ContrastNote         Standard form: 見つかってしまった。Same meaning, neutral register.
13. SentenceTranslation  Crap, I got spotted.
14. Source               Splinter Cell CT · Ep04 · 08:23
15. Tags                 #sc-ct #grammar #contraction #rough-masculine #ep04
```

Two fields doing real work that doesn't exist on vocab cards:

- **ContrastNote.** Grammar lives in opposition to other grammar. 〜ちまう
  only makes sense as the casual sibling of 〜てしまう. 〜たら makes sense
  against 〜ば and 〜と. Without contrast, you learn an isolated form and
  miss the *choice* the speaker made.
- **ParallelExampleNGloss.** Each example needs its own translation. The
  point is to see *the same pattern producing different meanings*.

**Don't make a separate production card for grammar.** Grammar production
cards (English → Japanese pattern) sound useful but are notoriously
low-yield. Patterns produce in context, not on demand. Better to encounter
the pattern in 30 different mined sentences than drill 1 pattern with 30
cloze deletions. Trust input frequency over output drilling for grammar.

**Pair-tag related grammar cards.** When mining 〜ちまう, tag it
`#contraction-te-shimau`. When mining 〜じまう (voiced variant), use the
same tag. Same with imperative cluster (〜しろ, 〜せ, 〜くれ all →
`#imperative-rough`). Then study tag-grouped sessions to lock in family
relationships. This is where Splinter Cell mining compounds.

---

## Pattern deduplication & registry

When mining multiple sentences containing the same pattern (you *will* —
Sam Fisher says 〜ちまう constantly), don't make a fresh grammar card per
encounter. Make *one* card on first encounter, then for subsequent
encounters add the new sentence to the **ParallelExample** fields of the
existing card.

This converts "8 redundant 〜ちまう cards clogging my queue" into "1
well-supported 〜ちまう card with 6 in-context examples from the actual
show I watched."

**The matching engine — why TF-IDF doesn't work here.**

TF-IDF compares documents by bag of words — tuned for "are these two
paragraphs about similar topics." Grammar patterns aren't documents.
They're short, structured forms (2–5 chars), and the meaningful variation
is *grammatical*, not lexical.

Failures TF-IDF would produce:

- 〜ちまう and 〜じまう are the same pattern (voiced variant). TF-IDF sees
  zero character overlap → marks them different.
- 〜なければならない and 〜なきゃならない are the same pattern. High
  overlap, but the *contraction itself* is the meaningful variation TF-IDF
  treats as noise.
- 〜たら (conditional) and 〜たらどう (suggestion) are *different*
  patterns. TF-IDF sees high overlap → merges them when it shouldn't.

The signal you want isn't word frequency. It's morphological identity.

**The three-layer approach that does work:**

**Layer 1 — LLM emits a canonical_id, not just a string.** Force the schema
to include normalized identifiers:

```json
{
  "pattern_form_surface": "〜ちまう",
  "canonical_id": "te-shimau-contracted",
  "family_id": "te-shimau",
  "variants": ["〜ちまう", "〜じまう"],
  "standard_equivalent": "〜てしまう",
  "register": "rough-masculine"
}
```

`family_id` groups cross-register variants. `canonical_id` is the actual
node. The LLM does the morphological analysis you'd otherwise need a
hand-built rule table for.

**Layer 2 — exact match on canonical_id.**

```python
existing = load_grammar_cards()  # keyed by canonical_id
result = llm_classify(new_sentence)
key = result["canonical_id"]

if key in existing:
    append_example_to_card(existing[key], new_sentence)
else:
    create_card(result)
```

No similarity scoring. The LLM has done the hard part by emitting a stable
identifier. To prevent ID drift, **provide the existing registry in the
prompt**: "Here are existing canonical_ids: [list]. Reuse one if it
matches; only invent new if genuinely novel." Costs ~50–200 tokens per
call, well worth it. Plus temperature 0 + strict JSON schema for
deterministic naming.

**Layer 3 — Levenshtein safety net.** When the LLM emits a canonical_id
that doesn't exist, before creating a fresh card, check whether it's a
near-miss of an existing one (Levenshtein ≤ 2):

```python
if key not in existing:
    candidates = [k for k in existing if levenshtein(key, k) <= 2]
    if candidates:
        flag_for_review(new=key, possible_matches=candidates)
    else:
        create_card(result)
```

Catches `te-shimau-contracted` vs `te-shimau-contraction` — same intent,
slight wording drift. Flags instead of auto-merging — you eyeball it.

**The registry as a first-class artifact.** Don't regenerate it from the
deck each run. Maintain it as a versioned JSON file:

```json
{
  "te-shimau-standard": {
    "form": "〜てしまう",
    "family": "te-shimau",
    "register": "neutral",
    "first_seen": "2026-04-15",
    "card_id": "anki:1729..."
  },
  "te-shimau-contracted": {
    "form": "〜ちまう",
    "family": "te-shimau",
    "register": "rough-masculine",
    "first_seen": "2026-04-17",
    "card_id": "anki:1730...",
    "linked_to": "te-shimau-standard"
  }
}
```

Two reasons it matters:

1. **It's your "grammar known list,"** the grammar equivalent of your vocab
   known list from stage 1. Lets you tell the LLM "the learner already
   owns these patterns, don't propose them as targets unless the line
   demonstrates an unfamiliar usage."
2. **It enables family-aware review.** When you mature 〜てしまう, tell
   Anki "introduce 〜ちまう next via the linked_to field." Spaced
   repetition that follows the morphological tree is dramatically more
   efficient than treating each card as independent.

Same architecture for idioms — `canonical_id` is the dictionary form
(`hara-wo-waru`), `family_id` groups idioms with shared body parts
(`hara-idioms`).

---

## Shadowing layer

Once you've passed comprehension on a card, the shadowing pass is a
separate ritual, not a separate card. Add a "shadowing done" boolean to
your review habit:

1. Audio plays → you shadow aloud → flip
2. Self-grade prosody, not just meaning
3. If shadowing was wobbly, manually reset interval or tag `#shadowing-redo`

You don't need a third card type. A third card multiplies reviews without
proportional gain — shadowing benefits more from frequency than spacing.

---

## Tag taxonomy

```
#sc-ct                  source: Splinter Cell Chaos Theory
#ep03                   episode marker
#char-sam #char-lambert character (matters for register study)
#military #tactical     register/domain
#imperative             grammar pattern (cross-cuts vocab cards too)
#rough-masculine        speech style
#mined-2026-04          when added (for cohort analysis later)
```

`tag:char-sam` lets you do a Sam-Fisher-only shadowing session. Adding
the cohort tag means six months from now you can ask "are my April cards
retaining better than my June cards" — useful signal on whether your
mining filter is improving.

---

## API setup & cost

Sign up at **platform.claude.com**. Anthropic gives ~$5 in free credits
with no credit card required. Separate from any claude.ai subscription.

**Cost math for this workload (Haiku 4.5 at $1/$5 per MTok):**

- Per batch (10 sentences + registry context):
  - Input: ~1,600 tokens × $1/1M = $0.0016
  - Output: ~2,000 tokens × $5/1M = $0.0100
  - Total: **~$0.011 per batch**
- Per episode (~6 batches): **~$0.07**
- With Message Batches API (50% off): **~$0.035 per episode**

The free $5 credit covers **70–140 episodes** before you spend a cent.

**Recommended onboarding:**

1. Start with the free $5 — no payment method needed
2. Run your first real episode, watch token counts in the console dashboard
3. If committing, add $10–$20 in credits with usage alerts at $5 and $10
4. Set a monthly **spend limit** (e.g. $20). Caps damage from buggy loops
   firing 10,000 calls.

**Cost levers to add later:**

- **Prompt caching** — 90% off cached input tokens. Your registry +
  prompt template are cache candidates (don't change between batches).
  Worth implementing once registry > ~1KB.
- **Batch API** — 50% off, async (24h turnaround). Perfect for nightly
  mining: queue candidates after watching, cards ready by morning.

---

## End-to-end flow

```
Watch episode
  → YouTube clipper tool generates candidate sentences (audio + image + transcript)
  → Stage 1: tokenize, score against known words, rate readiness
  → Stage 2: LLM batch-classifies ready candidates with registry context
  → Stage 2.5: dedup against registry — append to existing OR create new
  → Stage 3: priority score (frequency × readiness)
  → Stage 4: ranked CSV → Anki import → routed to vocab/grammar/idiom note types
  → Cap session at 10–15 new cards
  → After review session, deferred lines re-scanned (some now ready)
```

Inputs the clipper needs to produce per candidate: `sentence`, `audio_path`,
`image_path`, `source_ref` (episode + timestamp).

Inputs you maintain: `known_words.txt` (Anki/JPDB export, updated nightly),
`pattern_registry.json` (grows as you mine), `prompt_template.txt`.

Outputs: ranked CSV/JSON ready for Anki import, with one column = card
category so it routes to three different note types with three different
templates.
