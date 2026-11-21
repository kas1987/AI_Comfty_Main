---
id: learning-2026-03-28-pr23-taxonomy-arc
type: learning
date: 2026-03-28
category: architecture
confidence: high
---

# Learning: arc_pr23_taxonomy.py Pattern — Taxonomy-Driven Reference Generation

## What We Learned

Taxonomy reference scripts should be structured around a flat list of named entries
(each with slug, category, dest, pose tokens, scene tokens, NEG, dimensions) rather
than looping over archetype JSONs. This separates "what to generate" (taxonomy entries)
from "who to generate" (base character). One consistent character (Russian, PR23 S+)
used across all entries enables direct visual comparison between poses/backgrounds/scenes.

## Why It Matters

When building reference taxonomy images, visual consistency across entries is more
important than archetype diversity. Using a single fixed archetype makes the taxonomy
a true vocabulary reference: differences between images come from pose/scene tokens,
not from character variation.

## Source

Created arc_pr23_taxonomy.py during PR23 taxonomy RPI phase (2026-03-28).
25 taxonomy entries: 10 poses, 7 backgrounds, 8 scenes.

---

# Learning: Selective Knowledge Architecture — Skill Files as Minimal Context Units

## What We Learned

The right pattern for minimizing agent token overhead is: encode domain knowledge in
focused skill files and reference them selectively per task type, NOT by loading the
full KNOWLEDGE-CONSTITUTION.md + all skills in every agent call. The current nsfw-*
skill architecture is already doing this correctly. The next improvement layer is
per-archetype compiled context files (one 1-page file per archetype with ONLY the
tokens, seed, and checkpoint needed for that archetype's production run).

## Why It Matters

A session reviewing Korean face validation doesn't need the D-cup sag formula.
A session running PR23 taxonomy generation doesn't need CRP ethnicity anchors.
Selective context = fewer tokens consumed = faster agent cycles.

## Source

User question: "how can we minimize having to use so many tokens to get agents and LLMs
to understand a knowledge base we already have or been using"
