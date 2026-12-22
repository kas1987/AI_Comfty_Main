# Five-profile HITL review

- **Measured:** 2026-12-21 22:35 EST
- **Reviewer:** Agent lived-in pass after Wave C1 + C2
- **Scope:** five touched hub profiles after P0 contradiction fixes and P1 de-templating
- **Profiles:** Phoenix, Christine, Helena, Raquel, Marisol
- **Status:** findings recorded; profiles still `review_status: unreviewed`

This pass follows ADR 0028. Schema completeness was already done. The
question here is whether the P0/P1 rewrite made these five read as people.
Under-21 cards stay archived (ADR 0033), so this pull uses one later civic
card, one leak-test exception, one contradiction card, one money/city card,
and one previously thin card.

## Why these five

| Slug | Why pulled |
|---|---|
| Phoenix | Later civic layer; Finnish service; drink, city, and hair were P0 |
| Christine | Leak-test exception; age 22 and Seoul week |
| Helena | Alabama under Milan; Escalade vs Metro; smoke bio vs profile |
| Raquel | International supermodel with a false low income and no home city |
| Marisol | Thin P1 card; Spain with no city |

## Scores

| Profile | Completeness | Creativity | Realism | Reads as |
|---|---|---|---|---|
| Phoenix | 5/5 | 4/5 | 4/5 | Lived week now matches the Finnish card |
| Christine | 5/5 | 4/5 | 4/5 | Ordinary Seoul week holds; leak test holds |
| Helena | 5/5 | 4/5 | 4/5 | Both rooms are on the card now |
| Raquel | 5/5 | 4/5 | 4/5 | Lima home base plus circuit money |
| Marisol | 5/5 | 4/5 | 4/5 | Madrid week instead of a country-only fill |

## Findings

### Phoenix

- Drink is now `heavily, and somehow stays steady`, matching the author
  card's "drinks like a fish but does not get drunk."
- Home is Kaleva, Tampere, not the country name `Finland`. Service stays
  the 2021-2022 voluntary term.
- Weekday hair is white-blonde, washed and left long. That follows the
  white-haired bio. Frozen motifs still say `blonde` / `honey-blonde`
  because author-card emit owns motifs.
- Template phone, housing, debt, radio, sleep, stress, and weekend are
  gone. She drives the gray Volvo V60.
- HITL still needs to decide whether motifs should be rewritten on a later
  emit-preserve pass. `review_status` stays `unreviewed`.

### Christine

- Leak test holds: age `22`, birthday `2004-05-30`. Veil background has no
  `almost 50`, `earth years`, or `1980s`.
- Hybrid origin remains as the lab story. That is not aging lore.
- Commute now keeps the black Hyundai Ioniq parked for weekend drives and
  uses the Seoul Metro on shoot days.
- Mangwon-dong, catalog rent, gummy-bear ritual, and delayed full-sentence
  texts replace the roster defaults.
- Still agent-authored. A human pass should decide how ordinary the lab
  week is allowed to look.

### Helena

- Birthplace stays rural Alabama; residence stays Milan. Food, weekend,
  pets, and stress now keep Alabama in the week.
- Smoke is `vapes and chews tobacco`, matching the author card.
- Commute is Milan Metro on fitting days, Escalade to the range and out of
  town.
- Income is high and housing is Vogue fees, which fits a working model
  better than the old low / current-work lines.
- Class is still `working`. A later human pass can decide whether Vogue
  money should lift the class field.

### Raquel

- Class is `wealthy`, income `high`. Housing is campaign fees for a
  Miraflores apartment plus circuit hotels.
- Home base is Lima, Peru. The circuit is travel, not the city.
- Places are a Miraflores market, the malecón, and a quiet fitting room.
- Family is still unnamed. The farm origin is intact; a human pass could
  name parents if the bio ever does.

### Marisol

- Birthplace and residence are Madrid. Neighborhood is Malasaña.
- Places are a rehearsal room, Mercado de San Ildefonso, and a late Gran
  Vía cafe. Krispy Kreme stays as the viral like.
- Weekend, sleep, radio, housing, pets, height, and hair are no longer
  roster defaults. She drives the white Seat Leon.
- Family is still unnamed. Dialect is still the country-level `Spain`.

## Cross-cutting findings

1. **P0 lived contradictions on these five are closed.** Drink, city,
   commute, smoke, income, and leak-test age now agree with the cards.
2. **Template seams on these five are gone.** Remaining roster seams sit
   on cards outside this Wave C1+C2 set.
3. **`review_status` is still `unreviewed` on all 78.** This file is a
   dated snapshot, not a human sign-off.
4. **Author cards stayed frozen.** Missing VLM/bust evidence on Chelsea,
   Cora, Raegan, and Steph was not invented.
5. **Jessi stayed a local San Antonio week.** Friend-graph roster math was
   not rewritten in this pass.

## Adjustment queue

1. Phoenix: decide whether motifs should follow the white-haired bio.
2. Helena: decide whether `lifestyle.class` should leave `working`.
3. Raquel and Marisol: name family only if a later bio pass supports it.
4. Christine: keep the leak test on every later emit.
5. Roster: P2 template week remains on untouched cards.

## Next review

Pull five different profiles after the next lived-in pass. Keep one strong
card, one exception, one later layer, and one thin card. Under-21 cards
stay archived.
