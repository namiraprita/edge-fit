# 0004 — Calculate weekly metrics locally

Accepted for Phase 3.

Use one reporting zone across both weeks. Assign each session's full duration
to the date it started. Local calendar dates handle daylight saving transitions
without assuming every week lasts 168 hours. This cannot reconstruct original
travel zones from UTC alone.

Count each active date once across sports. Compare absolute totals so an
empty previous week needs no division. A zero means no recorded activity.
The report does not infer completeness, intensity or recovery.

Compute from the repository snapshot in Python for now. This reads the full
history but keeps the rules independent of SQLite. Add bounded reads if
history grows. Only aggregated fields reach the CLI summary. Its size scales
with the number of sports, independent of the number of sessions. Verify
token counts with each model before reserving response space.
