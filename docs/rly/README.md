# RLY render-lab notes (this hub)

Veil cast canon lives in `D:\.135_Veil_RLY` (`VEIL_RLY_ROOT`). Profiles,
identity locks, registries, HITL reviews, analysis sidecars, the playbook,
and the HITL viewer moved there. Isolated Cast PNGs stay in
`D:\.136_Veil_RLY_Media`.

This folder keeps the render-lab artifacts that `.000_CUI` still owns:

- [`BENCH_METHODOLOGY.md`](BENCH_METHODOLOGY.md) — confined Krea-2 lab cookbook
- [`STUDIO_CATALOG.md`](STUDIO_CATALOG.md) — studio catalog notes
- [`bust_baseline.md`](bust_baseline.md), [`bust_shelf_lab.md`](bust_shelf_lab.md)
- [`bust_baseline/`](bust_baseline/), [`bust_round2/`](bust_round2/), [`bust_angles/`](bust_angles/), [`bust_side_series/`](bust_side_series/)
- [`lab_krea2_author_ab/`](lab_krea2_author_ab/), [`xy-matrix/`](xy-matrix/)
- [`schema/rly_bust_baseline_v1.sql`](schema/rly_bust_baseline_v1.sql), [`schema/rly_author_corpus_v1.sql`](schema/rly_author_corpus_v1.sql)

Cast prompt alignments resolve through `scripts/rly_cast_paths.py` to
`D:\.135_Veil_RLY\cast\registries\prompt_alignments.json` unless
`VEIL_RLY_ROOT` overrides the sibling default. Author media dual-read resolves
through `resolve_author_dir_result()` to `D:\.136_Veil_RLY_Media\author\{slug}\`
(override `VEIL_RLY_MEDIA_ROOT`) with fail-closed containment and whole-folder
precedence — see [`docs/adr/0052-rly-hub-author-vault-dual-read-and-meter-method-ids.md`](../adr/0052-rly-hub-author-vault-dual-read-and-meter-method-ids.md).
