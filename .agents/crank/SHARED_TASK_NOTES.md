# Shared Task Notes — miga.db pipeline wiring
> Cross-wave context for workers.

## Key facts
- miga.db at D:\.000_CUI\miga.db (7 tables, all empty)
- ACTS dict in ethnicity_sweep HAS "pos", "neg", "loras", "seeds" keys for every act
- pos_text/neg_text in act_sweep are module-level derivations, safe to re-derive in run_sweep
- Path(__file__).resolve().parent.parent / "miga.db" resolves correctly
- dry_run=True must produce zero DB writes
