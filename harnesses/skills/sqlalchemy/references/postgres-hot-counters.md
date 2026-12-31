# PostgreSQL hot counters

Apply this reference only when PostgreSQL is the active dialect and concurrent
transactions increment the same logical counter. Start with one atomic statement;
a hot row is a measured scaling problem, not a reason to pre-build sharding.

## Choose the semantic first

| Need | Use |
|---|---|
| Distinct allocated numbers; gaps are acceptable | A PostgreSQL sequence. `nextval()` is atomic and multiuser-safe, but values are not reclaimed on rollback. |
| Exact transactional value; the row already exists | `UPDATE ... SET value = value + :delta RETURNING value` |
| Exact transactional value; the row may not exist | PostgreSQL `INSERT ... ON CONFLICT DO UPDATE ... RETURNING value` |
| At-least-once command/event delivery | A unique operation/event row in the same transaction; mutate the counter only when that row is inserted |
| One logical counter exceeds its measured lock-wait budget | Shard the counter only if reads may sum rows and no caller needs one globally ordered post-increment value |

Do not use a sequence for a gapless business number or rollback-sensitive count.
Do not use a sharded counter when each write must return one exact global value;
that requirement reintroduces serialization.

## Increment an existing row

Keep arithmetic in PostgreSQL. A Python read-modify-write (`SELECT`, `value +=
delta`, `UPDATE`) loses updates unless it adds locking, and the extra round trip
still buys nothing for a plain increment.

```python
from sqlalchemy import update

stmt = (
    update(CounterORM)
    .where(CounterORM.key == key)
    .values(value=CounterORM.value + delta)
    .returning(CounterORM.value)
)
value = (await session.execute(stmt)).scalar_one()
```

`UPDATE` already acquires the row lock required to serialize writers. Do not add
`SELECT ... FOR UPDATE` unless later decisions depend on other values read from
the locked row. Treat `NoResultFound` as a missing-counter contract, not as zero.

Put bounds in the same statement so the check and write are atomic:

```python
stmt = (
    update(CounterORM)
    .where(
        CounterORM.key == key,
        CounterORM.value + delta >= 0,
    )
    .values(value=CounterORM.value + delta)
    .returning(CounterORM.value)
)
value = (await session.execute(stmt)).scalar_one_or_none()
```

A `None` result means no row satisfied the key and bound. If callers must
distinguish "missing" from "bound rejected", model that distinction explicitly;
do not restore a read-before-write race.

## Create or increment atomically

Use the PostgreSQL dialect insert and an explicit unique conflict target. The
existing value comes from the target column; the incoming delta comes from
`excluded`.

```python
from sqlalchemy.dialects.postgresql import insert

stmt = insert(CounterORM).values(key=key, value=delta)
stmt = stmt.on_conflict_do_update(
    index_elements=[CounterORM.key],
    set_={"value": CounterORM.value + stmt.excluded.value},
).returning(CounterORM.value)
value = (await session.execute(stmt)).scalar_one()
```

`ON CONFLICT DO UPDATE` guarantees one atomic insert-or-update outcome under
concurrency. Keep the unique key and the update expression visible; do not hide
this PostgreSQL contract behind a generic cross-dialect upsert abstraction.

## Transaction and retry contract

- Keep the transaction short. Never hold the counter row lock across network
  I/O, user input, sleeps, or unrelated work.
- When one transaction updates several counters, acquire them in one stable
  key order to reduce deadlocks.
- A serialization failure (`40001`) or deadlock (`40P01`) aborts the transaction;
  retry the whole transaction, never only its last statement.
- A direct increment is not idempotent. After a lost connection, commit outcome
  can be unknown; blindly retrying may count twice.
- For redelivered or outcome-unknown operations, require a stable
  `operation_id`. Insert it into a table with a unique constraint and apply the
  delta in the same transaction only when that insert succeeds. If audit and
  rebuild matter, keep those immutable events as the source of truth.

Do not add an advisory lock around a row update. It creates a second lock
protocol without removing the row lock, and every writer must cooperate for it
to be correct.

## Prove heat before changing the shape

The single-row design has a hard serialization ceiling: concurrent writers to
one row wait for that row. First shorten transactions and measure:

- request latency and timeout rate around the increment;
- `pg_stat_activity.wait_event_type = 'Lock'` and blocking sessions;
- `pg_stat_user_tables.n_tup_upd`, `n_tup_hot_upd`, and `n_dead_tup` for the
  counter table.

Keep the mutable value out of indexes so updates can qualify for PostgreSQL HOT.
Lower table `fillfactor` only after table statistics show insufficient HOT
updates; it reserves page space and costs storage. Partitioning the table does
not help when every writer still updates the same row.

If same-row lock waits remain outside the service budget, split one logical
counter into fixed shards selected by a stable writer/request hash and sum the
shards on read. Record the accepted staleness, read amplification, shard count,
and resharding procedure before migration. Do not add background aggregation or
caching until that read path is itself measured.

## Review checklist

1. Is the operation atomic SQL rather than Python read-modify-write?
2. Does it return the database-computed value when the caller needs it?
3. Is create-or-increment an explicit PostgreSQL upsert with a unique target?
4. Are bounds checked in the write statement?
5. Can retries or delivery duplicate the increment, and if so, where is the
   unique operation ID enforced?
6. Is the transaction short and multi-counter lock order stable?
7. Is the value absent from indexes, unless a measured read path requires one?
8. Is sharding justified by observed lock waits and compatible read semantics?
