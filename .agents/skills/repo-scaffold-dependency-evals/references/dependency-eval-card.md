# Dependency eval card

One card per candidate script, directory, or DB.

```markdown
## <name>

| Field | Value |
|-------|-------|
| Class | runtime / scaffold / pilot / historical / orphan |
| Path | `...` |
| Last evidence | date or "none" |

### Inbound (who references this?)
- grep: …
- docs: …
- tests: …

### Outbound (what does it import / write?)
- imports: …
- writes: …
- DB tables: …

### Stack fit (2026-11-30)
- Checkpoint paths valid in MODEL_HOSTS? yes/no/N/A
- Callable without retired weights? yes/no

### Decision
- [ ] keep runtime
- [ ] keep historical (in place)
- [ ] archive to `archive/retired_*`
- [ ] delete tracked + retired doc

### User grilling answer
Q# / choice: …
```

## Quick thresholds

| Signal | Lean |
|--------|------|
| 0 inbound refs, not in pytest | archive |
| Scaffold only, board still exists | keep + document |
| DB rows < 20, last use > 60d | historical / optional |
| Listed in `FOLDER_INVENTORY` spine | keep until grilling says otherwise |
| Director Notes `queue_*.py` | pilot — keep; not matrix SoT |