# 0003 — Import small batches into local SQLite

Accepted for Phase 2.

The CLI parses the complete JSON array before opening storage. The application
depends on a WorkoutRepository protocol. Only the SQLite adapter knows SQL,
connection lifetimes and transaction handling. The domain remains unchanged.

Use one transaction per batch. Keep the supplied UUID as the primary key.
An exact replay is safe to skip. Conflicting values abort the batch so an
import cannot silently overwrite an existing session. Future data sources
must supply stable IDs or maintain a mapping. There is no fuzzy deduplication.

Store starts as fixed-width UTC timestamps for chronological sorting and
durations as integer microseconds to preserve Python timedelta precision.
The original local offset is lost. Revisit local timezone storage before
grouping sessions by the athlete's calendar day.

Reading the full file and listing all rows keeps the first implementation
small. Revisit streaming and pagination for large exports.
