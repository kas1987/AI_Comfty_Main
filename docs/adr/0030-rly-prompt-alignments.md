# ADR 0030: RLY prompt alignments pin first-run identity clauses

- **Status:** Accepted
- **Implementation:** Done (`scripts/rly_prompt_alignment.py`, `docs/rly/prompt_alignments.json`, `docs/rly/prompt_alignment.schema.json`)
- **Verified by:** `python scripts/rly_prompt_alignment.py validate`, `pytest scripts/hub_tests/test_rly_prompt_alignment.py`, `python scripts/audit_rly_atlas.py --strict`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

The 82 RLY LoRA cards now have hub profiles and, where lock-ready, identity
locks. Prompting is still split. Measured 2026-12-21 on
`Models\loras\Krea2\characters\RLY_Thot` and
`D:\.121_Studio_Media\.01_StudioShoot\nsfw\characters`:

- 62 cards have never been rendered.
- 13 cards have only Civitai example stills.
- 7 cards have studio stills: Adeline, Alessia, Amelia, Aspen, Farrah,
  Kendall, Trinity.
- Only Aspen has a generated-still consensus, and that rollup already drifted
  large against the author-card small bust.
- Hub profile `prompt_clauses.body` currently writes the intended Veil body
  (`large bust, heavy teardrop`) on all 82 cards. 78 of those Veil clauses
  disagree with the author-card identity body.
- Four cards have no author appearance: Chelsea, Cora, Raegan, Steph. Their
  appearance clause stays `trigger {word}`.
- Annika's trained trigger is `rllyannika`. The filename says `rlyannika`.
- Irena's filename omits the trigger token. The card trigger remains
  `rlyirena`.
- Paige has both v1 and v1.1 weights. The live card pins v1.
- Georgia, Ione, Taliya, and Winnie are under 21.

ADR 0008–0010 already separate identity lock, prompt body, and Veil target.
Host and strength stay unlocked until a graded pass. Repeatable body stays
unlocked until a controlled repeat prompt pass.

## Decision

1. **This hub owns a tracked prompt-alignment roster for all 82 live cards.**
   The record is `docs/rly/prompt_alignments.json`, schema
   `docs/rly/prompt_alignment.schema.json`, validator
   `scripts/rly_prompt_alignment.py`.
2. **First-run identity prompts use the author card.** `first_run_prompt` is
   the appearance clause plus the author-card body clause. Trigger comes from
   the live card, not from the filename.
3. **The Veil body stays a separate intended prompt.** `veil_prompt` keeps the
   hub profile body clause. It does not rewrite the identity lock or the
   first-run identity prompt.
4. **Do not invent missing look.** A card with no author appearance stays
   trigger-only. A missing body clause stays null.
5. **Repeatable body, host, and strength stay unlocked.** This record does not
   pin a checkpoint or a LoRA strength.
6. **Under-21 studio first runs stay withheld.** Identity clauses may still be
   recorded. Sexual studio generation for those four cards is out of this
   pass.
7. **Conflicts stay listed.** Filename trigger drift, extra LoRA versions,
   photoshoot-board look, and identity-versus-Veil body splits do not silently
   override the pinned clauses.

## Consequences

- Unrun adult cards now have a first-run identity prompt that can be used
  without guessing hair, eyes, or author-card bust class.
- A later controlled prompt pass can lock `repeatable` and, if proven, the
  Veil body target. This record does not do that.
- GPU first runs remain a later step. Host and strength stay unlocked, and
  this loop does not queue stills.

## Validation

- `python scripts/rly_prompt_alignment.py census`
- `python scripts/rly_prompt_alignment.py validate`
- `python scripts/rly_prompt_alignment.py validate --no-workstation`
- `pytest scripts/hub_tests/test_rly_prompt_alignment.py`
- `python scripts/audit_rly_atlas.py --strict`
- `python scripts/audit_adrs.py --strict`
