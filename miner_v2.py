"""
Anki card miner v2 — local pre-filter + LLM classification.

Stage 1 (local):  janome tokenize → filter against known words → readiness tier
Stage 2 (LLM):    batch classify i+1/i+2 candidates → category/target/card content
Stage 3 (score):  combine readiness + target frequency → priority
Stage 4 (output): ranked list, Anki-ready CSV
"""

import json
import os
import csv
from janome.tokenizer import Tokenizer
from wordfreq import zipf_frequency

# ---------------------------------------------------------------
# CONFIG
# ---------------------------------------------------------------
USE_MOCK_LLM = True          # flip to False once ANTHROPIC_API_KEY is set
LLM_BATCH_SIZE = 10
LLM_MODEL = "claude-haiku-4-5-20251001"  # cheap + fast for mining

# ---------------------------------------------------------------
# INPUTS
# ---------------------------------------------------------------
CANDIDATES = [
    "目標地点に到達した。",
    "こちらサム、作戦を開始する。",
    "敵に見つかったら即座に排除しろ。",
    "状況を報告しろ。",
    "動くな、手を上げろ。",
    "くそっ、しくじっちまった。",
    "この情報は機密扱いだ。",
    "腹を割って話そうじゃないか。",
    "監視カメラを無効化する必要がある。",
    "やばい、見つかっちまった。",
    "状況は一変した。",
    "任務遂行に全力を尽くせ。",
    "俺は行く、援護を頼む。",
    "敵の動きに注意を払え。",
    "手を打たなければならない。",
]

KNOWN_WORDS = {
    "する", "ある", "いる", "なる", "いう", "行く", "来る", "見る", "聞く",
    "これ", "それ", "あれ", "この", "その", "俺", "私",
    "目標", "地点", "作戦", "開始", "敵", "状況", "報告", "手", "情報",
    "カメラ", "必要", "任務", "全力", "動き", "注意",
    "到達", "見つかる", "動く", "上げる", "話す", "頼む", "払う",
    "こちら", "くそ", "やばい",
}

LEARNER_PROFILE = (
    "Roughly N3 moving toward N2. Studying via Splinter Cell Chaos Theory JP dub. "
    "Specifically interested in rough masculine / military speech patterns, "
    "casual contractions (〜ちまう, 〜じゃねえ), and imperative forms."
)

# ---------------------------------------------------------------
# STAGE 1 — local pre-filter
# ---------------------------------------------------------------
tokenizer = Tokenizer()
CONTENT_POS = {"名詞", "動詞", "形容詞", "副詞"}
SKIP_SUBPOS = {"非自立", "代名詞", "数", "接尾", "固有名詞"}


def extract_unknowns(sentence: str, known: set):
    unknowns = []
    for tok in tokenizer.tokenize(sentence):
        feats = tok.part_of_speech.split(",")
        if feats[0] not in CONTENT_POS or feats[1] in SKIP_SUBPOS:
            continue
        lemma = tok.base_form if tok.base_form != "*" else tok.surface
        if lemma in known or tok.surface in known:
            continue
        unknowns.append({
            "lemma": lemma,
            "surface": tok.surface,
            "pos": feats[0],
            "zipf": zipf_frequency(lemma, "ja"),
        })
    return unknowns


def readiness_tier(n_unknowns: int):
    if n_unknowns == 0:
        return "skip", 99.0
    if n_unknowns == 1:
        return "ready", 1.0
    if n_unknowns == 2:
        return "soon", 1.5
    return "defer", 3.0


# ---------------------------------------------------------------
# STAGE 2 — LLM classification
# ---------------------------------------------------------------
PROMPT_TEMPLATE = """You are helping a Japanese learner mine Anki cards from game dialogue.

Learner profile: {profile}

For each sentence below, I've already identified the unknown words from a tokenizer.
Your job: determine the single best LEARNING TARGET for this card.

Rules:
- category must be exactly one of: "vocab", "grammar", "idiom"
- If the sentence contains an idiom (non-compositional fixed phrase), prefer idiom
- If the unknown is a grammar pattern or construction (not just a lexeme), prefer grammar
- Otherwise vocab — pick the most useful unknown word to study
- For grammar/idiom, provide 2 parallel example sentences showing the pattern
- `blocking_difficulty`: flag any additional grammar above the target that might
  block comprehension even though it's not the target
- `register_note`: especially flag rough masculine, military, archaic forms

Return a JSON array, one object per input sentence, in the same order.
Schema:
{{
  "category": "vocab|grammar|idiom",
  "target_form": "string (what goes on card front)",
  "target_reading": "かな",
  "target_gloss": "short English",
  "register_note": "string or null",
  "usage_note": "string",
  "extra_examples": ["example1", "example2"],
  "blocking_difficulty": "string or null"
}}

Inputs:
{items}

Output ONLY the JSON array, nothing else."""


def build_llm_request(candidates_with_unknowns):
    items = []
    for i, (sentence, unknowns) in enumerate(candidates_with_unknowns):
        u_str = ", ".join(f"{u['lemma']}({u['pos']})" for u in unknowns) or "none"
        items.append(f"{i+1}. {sentence}  [unknowns: {u_str}]")
    return PROMPT_TEMPLATE.format(profile=LEARNER_PROFILE, items="\n".join(items))


def call_llm_real(prompt: str):
    """Real Anthropic API call. Requires ANTHROPIC_API_KEY env var."""
    import anthropic
    client = anthropic.Anthropic()
    resp = client.messages.create(
        model=LLM_MODEL,
        max_tokens=4000,
        temperature=0,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text


def call_llm_mock(prompt: str):
    """Hand-authored responses simulating what Claude would return for this test set."""
    return json.dumps(MOCK_RESPONSES)


MOCK_RESPONSES = [
    # 敵に見つかったら即座に排除しろ。
    {
        "category": "vocab",
        "target_form": "排除",
        "target_reading": "はいじょ",
        "target_gloss": "elimination, removal (often tactical/military)",
        "register_note": "military / tactical register",
        "usage_note": "Noun + する verb. Used for neutralizing threats, removing obstacles.",
        "extra_examples": ["障害を排除する。", "容疑者を排除しろ。"],
        "blocking_difficulty": "即座に (adverb 'immediately') may also be unknown; 〜たら conditional and imperative 〜しろ both present.",
    },
    # 状況を動くな手を上げろ (wait — this was skipped in stage 1)
    # くそっ、しくじっちまった。
    {
        "category": "grammar",
        "target_form": "〜ちまう",
        "target_reading": "ちまう",
        "target_gloss": "casual/rough contraction of 〜てしまう (completed action with regret/finality)",
        "register_note": "rough masculine, colloquial",
        "usage_note": "Contraction of 〜てしまう. Signals regret, completion, or things going wrong. Very common in masculine casual speech and military/action dialogue.",
        "extra_examples": ["忘れちまった。", "やっちまったな。"],
        "blocking_difficulty": "しくじる (to mess up) is also unknown — but the grammar point is the primary takeaway.",
    },
    # この情報は機密扱いだ。
    {
        "category": "vocab",
        "target_form": "機密扱い",
        "target_reading": "きみつあつかい",
        "target_gloss": "classified status, confidential handling",
        "register_note": "formal / military / bureaucratic",
        "usage_note": "Compound of 機密 (confidential) + 扱い (handling/treatment). Common in security/intelligence contexts.",
        "extra_examples": ["この文書は機密扱いとなる。", "極秘扱いの情報。"],
        "blocking_difficulty": None,
    },
    # 腹を割って話そうじゃないか。
    {
        "category": "idiom",
        "target_form": "腹を割って話す",
        "target_reading": "はらをわってはなす",
        "target_gloss": "to speak frankly / open up / have a heart-to-heart",
        "register_note": "neutral-to-masculine, slightly direct",
        "usage_note": "Literally 'split one's belly and speak' — means drop pretenses. Often in negotiations, confrontations, or male bonding.",
        "extra_examples": ["一度腹を割って話し合おう。", "腹を割って本音を言ってくれ。"],
        "blocking_difficulty": "〜じゃないか (seeking agreement/push) adds suggestive/confrontational nuance.",
    },
    # 監視カメラを無効化する必要がある。
    {
        "category": "vocab",
        "target_form": "無効化",
        "target_reading": "むこうか",
        "target_gloss": "to disable, nullify, render invalid",
        "register_note": "technical / tactical",
        "usage_note": "Noun + する. Common in hacking/security/tactical contexts. 監視 (surveillance) is a useful supporting word.",
        "extra_examples": ["セキュリティを無効化する。", "警報を無効化しろ。"],
        "blocking_difficulty": None,
    },
    # 状況は一変した。
    {
        "category": "vocab",
        "target_form": "一変",
        "target_reading": "いっぺん",
        "target_gloss": "complete change, sudden shift (する verb)",
        "register_note": "neutral, slightly literary",
        "usage_note": "Noun + する. Strong 'everything changed at once' nuance. Common in news and dramatic narration.",
        "extra_examples": ["風景が一変した。", "彼の態度が一変した。"],
        "blocking_difficulty": None,
    },
    # 任務遂行に全力を尽くせ。
    {
        "category": "vocab",
        "target_form": "遂行",
        "target_reading": "すいこう",
        "target_gloss": "execution, carrying out (of a mission/task)",
        "register_note": "formal / military",
        "usage_note": "Noun + する. Pairs naturally with 任務 (mission), 計画, 職務. Core military-register word.",
        "extra_examples": ["任務を遂行する。", "計画の遂行に集中しろ。"],
        "blocking_difficulty": "尽くせ is imperative of 尽くす (to exhaust/devote) — another masculine command form.",
    },
    # 俺は行く、援護を頼む。
    {
        "category": "vocab",
        "target_form": "援護",
        "target_reading": "えんご",
        "target_gloss": "backup, covering fire, support (tactical)",
        "register_note": "military / tactical",
        "usage_note": "Noun + する. Combat support context. 援護射撃 (covering fire) is a common compound.",
        "extra_examples": ["援護を頼む。", "仲間を援護しろ。"],
        "blocking_difficulty": None,
    },
    # 手を打たなければならない。
    {
        "category": "idiom",
        "target_form": "手を打つ",
        "target_reading": "てをうつ",
        "target_gloss": "to take action / take measures (before a problem worsens)",
        "register_note": "neutral, slightly formal",
        "usage_note": "Not literal 'to hit'. Means proactive countermeasures, often against a developing situation.",
        "extra_examples": ["早めに手を打とう。", "何か手を打たないとまずい。"],
        "blocking_difficulty": "〜なければならない (must) — learner likely knows but worth noting.",
    },
]


def parse_llm_json(text: str):
    # strip markdown fences if present
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)


def classify_batch(candidates_with_unknowns):
    if not candidates_with_unknowns:
        return []
    prompt = build_llm_request(candidates_with_unknowns)
    raw = call_llm_mock(prompt) if USE_MOCK_LLM else call_llm_real(prompt)
    return parse_llm_json(raw)


# ---------------------------------------------------------------
# STAGE 3 — score & sort
# ---------------------------------------------------------------
def compute_priority(tier_mult: float, unknowns: list):
    if not unknowns:
        return 999.0
    # study common targets first → higher zipf = lower priority number
    target_zipf = max(u["zipf"] for u in unknowns)
    return (8 - target_zipf) * tier_mult


# ---------------------------------------------------------------
# PIPELINE
# ---------------------------------------------------------------
stage1 = []
for sentence in CANDIDATES:
    unknowns = extract_unknowns(sentence, KNOWN_WORDS)
    tier, mult = readiness_tier(len(unknowns))
    stage1.append({
        "sentence": sentence,
        "unknowns": unknowns,
        "tier": tier,
        "priority": compute_priority(mult, unknowns),
    })

# send only non-skip candidates to LLM
to_classify = [(c["sentence"], c["unknowns"]) for c in stage1 if c["tier"] != "skip"]
llm_results = classify_batch(to_classify)

# merge LLM results back
llm_iter = iter(llm_results)
for c in stage1:
    c["llm"] = next(llm_iter) if c["tier"] != "skip" else None

# sort
stage1.sort(key=lambda c: c["priority"])

# ---------------------------------------------------------------
# STAGE 4 — display + Anki CSV
# ---------------------------------------------------------------
print("=" * 72)
print("RANKED MINING CANDIDATES (local filter + LLM classification)")
print("=" * 72)

for i, c in enumerate(stage1, 1):
    if c["tier"] == "skip":
        continue
    llm = c["llm"]
    print(f"\n[{i}] priority={c['priority']:.2f}  tier={c['tier']}  ({len(c['unknowns'])} unknown)")
    print(f"    {c['sentence']}")
    print(f"    → {llm['category'].upper()}: {llm['target_form']} 「{llm['target_reading']}」")
    print(f"      {llm['target_gloss']}")
    if llm["register_note"]:
        print(f"      register: {llm['register_note']}")
    print(f"      usage: {llm['usage_note']}")
    if llm["extra_examples"]:
        print(f"      examples: {' / '.join(llm['extra_examples'])}")
    if llm["blocking_difficulty"]:
        print(f"      ⚠ blocking: {llm['blocking_difficulty']}")

skipped = [c for c in stage1 if c["tier"] == "skip"]
print(f"\n{'=' * 72}")
print(f"SKIPPED (all-known): {len(skipped)} — " + ", ".join(c["sentence"] for c in skipped))

# Emit Anki CSV
out_path = "/home/claude/anki_cards.csv"
with open(out_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["sentence", "category", "target_form", "reading", "gloss",
                "register", "usage_note", "extra_examples", "blocking", "priority"])
    for c in stage1:
        if c["tier"] == "skip":
            continue
        l = c["llm"]
        w.writerow([c["sentence"], l["category"], l["target_form"], l["target_reading"],
                    l["target_gloss"], l["register_note"] or "", l["usage_note"],
                    " | ".join(l["extra_examples"]), l["blocking_difficulty"] or "",
                    f"{c['priority']:.2f}"])

print(f"\nAnki CSV written: {out_path}")
