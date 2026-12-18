# English summary

**Diputado de Distrito** is a research study without official standing. Using only official public data, it draws a map of Spain divided into single-member districts and shows what would have happened with the real votes of elections already held.

## What it does

- Each province is split into districts that each elect **one** representative, instead of the current closed provincial party lists. Across Spain this gives **407 districts**.
- Districts are drawn from census sections (INE), with population from the INE municipal register. Votes for 2023 come from official Ministry of the Interior results by polling station; votes for 2011 to 2019 come from a third-party source (the Observatorio Electoral de las Naciones) and are checked against the official BOE results, not against the Interior; current seats come from the Official State Gazette (BOE).
- **The drawing never uses election results.** Votes are added afterwards, on a map that already existed.

## Drawing rules

1. Districts of similar population.
2. Whole municipalities whenever possible; a municipality is split only if it is too large for one district or equal populations cannot be reached otherwise.
3. Each district is one contiguous piece.

Every district is checked one by one; if a check fails, the map is not published.

## Counting votes

The map shows two ways of electing the representative: **plurality in the district**, and a **two-round** variant in which the votes of eliminated parties go to the finalist of their own bloc. The two-round variant is a hypothesis, not a forecast. It can be viewed with three blocs, two blocs, or no coalitions.

## Verify it yourself

Published files carry a digital fingerprint (SHA-256) that shows they have not changed since publication. The source code is under AGPL-3.0-only (a commercial licence is available on request); maps and data are CC BY 4.0.

## Limits

This is a simulation with votes cast under the current system. It is not an official proposal and has no legal value. Population changes, so districts would need updating.

Full method (in Spanish): [Cómo se hace este mapa](metodo.md).
