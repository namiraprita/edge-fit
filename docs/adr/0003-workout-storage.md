ADR 0003. Workout imports, storage and weekly metrics
===================================================

**Accepted.** This record combines storage, weekly analytics and device imports (0003, 0004 and 0007).

Each athlete has a local SQLite file. The application uses a repository interface. The adapter owns SQL and transactions. A conflicting record aborts the batch, and reimporting matching records can fill missing measurements.

Identity and dates
------------------

- JSON uses a stable UUID, a supported sport, a timezone-aware start and a positive duration.
- CSV, FIT and Garmin sessions use UTC start time to the second for cross-source identity. A duration difference below one second can reflect rounding. Simultaneous starts and incorrect export zones can cause conflicts.
- Store UTC timestamps and integer microseconds. The original travel zone cannot be reconstructed. For calendar reports, group both weeks in the same reporting zone and assign the full session to its start date.
- Count each active date once across sports. Compare absolute totals with the preceding Monday-to-Sunday week. An empty log cannot establish that someone rested.

Privacy and limits
------------------

Use one profile per athlete. Files are unencrypted. Keep exports and credentials outside Git and use synthetic fixtures. Session summaries may include distance, timer, load and heart-rate zones. Daily readings are stored separately. Route traces, account details and activity titles are excluded.

The CLI parses a batch before writing it, and analytics read the full snapshot in Python. This keeps rules independent of SQLite but costs memory for large histories. Consider bounded reads if that becomes a bottleneck.

[Import formats and limits](../usage.md#personal-workouts)
