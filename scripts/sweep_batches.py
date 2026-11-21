"""
Batch runner for ethnicity_sweep.py — submits 50-80 jobs at a time.
After each batch, writes a review stub to .01_OUT/ethnicity_sweep/REVIEW_NOTES.md.

Usage:
  python sweep_batches.py --batch 1        # submit batch 1 (~78 jobs)
  python sweep_batches.py --batch 2        # submit batch 2
  python sweep_batches.py --list           # show all batches and their chars
  python sweep_batches.py --dry-run --batch 1
"""

import argparse, sys
from ethnicity_sweep import CHARACTERS, ACTS, BASE_SEEDS, run
from pathlib import Path

REVIEW_FILE = Path("D:/.000_AI/.01_OUT/ethnicity_sweep/REVIEW_NOTES.md")

# ── Batch definitions — 3 chars × 13 acts × 2 seeds = 78 jobs per batch ──────
CHAR_KEYS = list(CHARACTERS.keys())

BATCHES = {
    1: CHAR_KEYS[0:3],  # east_euro_blonde, east_euro_brunette, nordic_blonde
    2: CHAR_KEYS[3:6],  # mediterranean_brunette, latina_curvy, latina_athletic
    3: CHAR_KEYS[6:9],  # brazilian_bronze, american_tan, american_black
    4: CHAR_KEYS[9:12],  # mixed_bw, japanese, korean
    5: CHAR_KEYS[12:15],  # indian_medium, middle_eastern, southeast_asian
}

ACT_KEYS = list(ACTS.keys())

REVIEW_TEMPLATE = """
## Batch {batch_num} Review — {chars}

### Acts to review (13 × 3 chars × 2 seeds = 78 images)
Review in groups of ~20 by act:

**Group 1 — DAP + Anal + Doggy**
| Image | Score | Issues | Fix |
|---|---|---|---|
| | | | |

**Group 2 — Missionary + Cowgirl + Reverse Cowgirl**
| Image | Score | Issues | Fix |
|---|---|---|---|
| | | | |

**Group 3 — Blowjob + Titjob + Spitroast**
| Image | Score | Issues | Fix |
|---|---|---|---|
| | | | |

**Group 4 — Creampie + Facial + Standing Doggy + Pile Driver**
| Image | Score | Issues | Fix |
|---|---|---|---|
| | | | |

### Ethnicity fidelity flags
- [ ] east_euro_blonde — hair color drift?
- [ ] Hair/skin anchors held?
- [ ] New chars (note any immediate fails)

### Prompt fixes for next run
- (fill in after review)

---
"""


def list_batches():
    print(f"{'Batch':>6}  {'Chars':}")
    print("-" * 60)
    for bn, chars in BATCHES.items():
        print(f"  {bn}    {', '.join(chars)}")
    total = sum(len(ACTS[a].get("seeds", BASE_SEEDS)) for a in ACT_KEYS) * 3
    print(f"\nJobs per batch: ~{total}")
    print(f"Total batches: {len(BATCHES)}")


def append_review_stub(batch_num, chars):
    REVIEW_FILE.parent.mkdir(parents=True, exist_ok=True)
    stub = REVIEW_TEMPLATE.format(
        batch_num=batch_num,
        chars=", ".join(chars),
    )
    with open(REVIEW_FILE, "a") as f:
        f.write(stub)
    print(f"\n  Review stub appended → {REVIEW_FILE}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--batch", type=int, choices=list(BATCHES.keys()))
    p.add_argument("--list", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--session", default="", help="Session name tag stored in miga.db")
    args = p.parse_args()

    if args.list:
        list_batches()
        sys.exit(0)

    if not args.batch:
        p.print_help()
        sys.exit(1)

    chars = BATCHES[args.batch]
    print(f"\n=== Batch {args.batch} — {len(chars)} chars × {len(ACT_KEYS)} acts ===")
    print(f"Characters: {', '.join(chars)}\n")

    run(
        chars=chars,
        acts=ACT_KEYS,
        seeds=BASE_SEEDS,
        dry_run=args.dry_run,
        session_name=args.session,
    )

    if not args.dry_run:
        append_review_stub(args.batch, chars)
