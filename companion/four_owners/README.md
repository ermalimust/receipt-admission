# Four owners in Section S23-A

Run `python -I -B check.py` from this directory using Python 3.10 or later.
The standard library suffices. All checks run offline. Add `--print` to
inspect the recomputed JSON. The default command compares the full result
against `expected.json` and prints the admission limits and radio totals.

## Admissions with full contexts

Each of two eight-leaf trees has owners at leaves 0 through 3. All four old
receipts are mandatory. Their labels are 0101. Both labels are eligible for
every owner in the next wave. Old and next contexts contain 135 and 235
bytes, respectively. Each receiver hears one shared and one private body,
each limited to 180 bytes before the 16-byte envelope. Each nonempty
context fragment occupies six descriptor bytes in addition to its data.

For each format the program checks 16 assignments times 16 request subsets,
including the empty subset. It derives typed helper identities, tries every
set of helpers that fits in the shared body, and tests every positive shared
context length allowed by that body. OM permits ordinary or mixed for each
group in each wave. The program checks the fixture's deadlines, ACK slots
and installation times for all 16 assignments. Among solutions admitting
the same maximum count it minimizes application bytes and breaks ties by
the selected owners and labels. Costs include eight 85-byte uploads.

| Format | Feasible | Old body packing fails | Next body packing fails | Keep maximum | Change maximum |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ordinary (O) | 9 | 240 | 7 | 2 | Infeasible |
| Ordinary/mixed (OM) | 162 | 0 | 94 | 2 | 4 |
| All-parity (AP) | 162 | 0 | 94 | 2 | 4 |

Any change requires a 62-byte notice in the old shared body. Each old O
pair needs five 34-byte helpers. Even counting only one descriptor gives
135 + 6 + 62 + 5 × 34 = 373 bytes against a two-body budget of 360.
Splitting the old context adds another six bytes. This rules out all 240
changed candidates under O. Keeping the labels allows one next owner per
group. At the maximum the O body sizes are (136, 175, 136) in the old wave
and (169, 180, 169) in the next, in private, shared, private order.

With AP the unchanged pairs each need 235 + 12 + 4 × 34 = 383 bytes for
both next owners. Under 0011 the two sibling pairs each need only
235 + 12 + 3 × 34 = 349 bytes. OM and AP both admit four under 0011 using
old bodies (165, 180, 165) including the notice, next bodies (169, 180, 169)
and two separate 46-byte ACKs. Six repetitions of the same full-context
instance give at most 12 next admissions under O and 24 under OM or AP.
These bounds apply to the stated formats and schedule.

The grids in `expected.json` use lexicographic label rows from 0000 to
1111 and columns for subset masks 0 through 15 with owner 0 in the low
bit. The symbols `+`, `o` and `n` denote feasibility, failure of old
packing and failure of next packing, respectively.

## Separate radio observations

`starts.csv` preserves four columns of the repeated partial reassignment
archive's `analysis/boards/summary.csv`. Its `replay.py` reproduced both
the summary and per-owner verification table. The reference start and
five further starts gave 24/24 old verifications, 12/12 ACKs and 21/24
next verifications. Two next checks in run 3 and one in run 5 lacked
private subevent 4. All six starts used AP with provisioned 32-byte roots
in place of full contexts. The counts document execution of the chosen
assignment. Comparing 21 with the model bound of 12 would mix different
payloads and outcomes. No matched O or OM radio arm was run here.

## Optional cross-check with the archived byte-level planner

With the original five-board review archive extracted, use
`python -I -B check.py --plan PATH_TO_REVIEW_PLAN` where the path names
its `review_plan` directory. The optional check reads `input.json`, runs
`joint.oracle` separately for each format, requires 256 completed candidates
per format, replays all frontier witnesses and checks the winning body
lengths, control lengths and costs. It calls the original evaluator again
to compare all 768 candidate classifications with the independent grids.
All agreed. The original `reproduce.py` and `independent_check.py` in that
directory also passed for the archived AP plan and its radio projection.
