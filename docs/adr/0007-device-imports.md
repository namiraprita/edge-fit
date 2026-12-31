# 0007 — Personal activity imports

Use one database per athlete. The macOS default for device imports is
`~/Library/Application Support/EdgeFit/workouts.sqlite3`. Other platforms
use `~/.local/share/EdgeFit/workouts.sqlite3`. An explicit `--db` overrides
the location. The SQLite file contains sensitive timestamps and is unencrypted.
The domain receives only a generated ID, sport, UTC start and elapsed duration.
Titles, routes, account fields and sensor readings are discarded.

English Garmin CSV dates need one explicit timezone. Reject ambiguous or
nonexistent local times. Split exports that span different local zones.
FIT and ZIP readers use Garmin's Python SDK, enforce file integrity and read
session summaries. Limit uncompressed FIT input to 64 MiB per import. For
a single ambiguous session use an explicit sport. Avoid inferring Barry's
or Muay Thai from a generic cardio label.

The personal API exchanges the key for a temporary bearer token in memory.
Only sync contacts Garmin. No credential is persisted by EdgeFit. One sync
requests the latest 1–99 summaries and reports unsupported activity counts.
It does not backfill history or propagate remote deletions.

CSV lacks an activity ID shared with FIT. Use UTC start to the second as
identity across device sources. Keep the existing duration if two otherwise
identical sessions differ by less than one second due to export rounding.
Larger conflicts abort the batch. This assumes no simultaneous starts and
cannot reconcile a timezone mismatch. Keep the JSON import's explicit UUIDs.

Public examples and tests must remain synthetic. Review all staged changes
before publishing. Git ignores do not protect previously tracked files.
