#!/usr/bin/env python3
"""Writes the independently authored held-out likelihood documents (results/revised/corpus/likelihood/<category>/*.txt)
and provenance.json. Every document is original text written for this gate; none is produced by R0 or R0M-KV and none is copied from
a repository, the recovered corpus or the repo-text streams. Licence for all documents: CC0-1.0."""
import json, pathlib
OUT = pathlib.Path(__file__).resolve().parents[1] / "corpus" / "likelihood"
DOCS = {}
def doc(cat, name, text): DOCS[(cat, name)] = text.strip("\n") + "\n"

doc("code", "ring_buffer_py", '''
class RingBuffer:
    """Fixed-capacity FIFO that overwrites the oldest entry when full."""

    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._data = [None] * capacity
        self._head = 0
        self._size = 0

    def push(self, item):
        tail = (self._head + self._size) % len(self._data)
        if self._size == len(self._data):
            self._data[self._head] = item
            self._head = (self._head + 1) % len(self._data)
        else:
            self._data[tail] = item
            self._size += 1

    def pop(self):
        if not self._size:
            raise IndexError("pop from empty buffer")
        item = self._data[self._head]
        self._data[self._head] = None
        self._head = (self._head + 1) % len(self._data)
        self._size -= 1
        return item

    def __iter__(self):
        for i in range(self._size):
            yield self._data[(self._head + i) % len(self._data)]

    def __len__(self):
        return self._size
''')
doc("code", "lru_go", '''
package lru

import "container/list"

type entry[K comparable, V any] struct {
	key K
	val V
}

// Cache is a least-recently-used cache with a fixed number of entries.
type Cache[K comparable, V any] struct {
	cap   int
	order *list.List
	items map[K]*list.Element
}

func New[K comparable, V any](cap int) *Cache[K, V] {
	return &Cache[K, V]{cap: cap, order: list.New(), items: make(map[K]*list.Element, cap)}
}

func (c *Cache[K, V]) Get(k K) (V, bool) {
	if el, ok := c.items[k]; ok {
		c.order.MoveToFront(el)
		return el.Value.(*entry[K, V]).val, true
	}
	var zero V
	return zero, false
}

func (c *Cache[K, V]) Put(k K, v V) {
	if el, ok := c.items[k]; ok {
		el.Value.(*entry[K, V]).val = v
		c.order.MoveToFront(el)
		return
	}
	c.items[k] = c.order.PushFront(&entry[K, V]{k, v})
	if c.order.Len() > c.cap {
		last := c.order.Back()
		c.order.Remove(last)
		delete(c.items, last.Value.(*entry[K, V]).key)
	}
}
''')
doc("code", "tokenizer_rs", '''
#[derive(Debug, PartialEq)]
pub enum Tok {
    Num(f64),
    Plus,
    Minus,
    Star,
    Slash,
    LParen,
    RParen,
}

pub fn tokenize(src: &str) -> Result<Vec<Tok>, String> {
    let chars: Vec<char> = src.chars().collect();
    let mut i = 0;
    let mut out = Vec::new();
    while i < chars.len() {
        let c = chars[i];
        match c {
            ' ' | '\\t' => i += 1,
            '+' => { out.push(Tok::Plus); i += 1 }
            '-' => { out.push(Tok::Minus); i += 1 }
            '*' => { out.push(Tok::Star); i += 1 }
            '/' => { out.push(Tok::Slash); i += 1 }
            '(' => { out.push(Tok::LParen); i += 1 }
            ')' => { out.push(Tok::RParen); i += 1 }
            '0'..='9' | '.' => {
                let start = i;
                while i < chars.len() && (chars[i].is_ascii_digit() || chars[i] == '.') {
                    i += 1;
                }
                let text: String = chars[start..i].iter().collect();
                out.push(Tok::Num(text.parse().map_err(|_| format!("bad number {text:?}"))?));
            }
            other => return Err(format!("unexpected {other:?} at {i}")),
        }
    }
    Ok(out)
}
''')
doc("code", "debounce_ts", '''
export function debounce<A extends unknown[]>(fn: (...args: A) => void, waitMs: number) {
  let timer: ReturnType<typeof setTimeout> | undefined;
  let lastArgs: A | undefined;

  const debounced = (...args: A) => {
    lastArgs = args;
    if (timer !== undefined) clearTimeout(timer);
    timer = setTimeout(() => {
      timer = undefined;
      const a = lastArgs as A;
      lastArgs = undefined;
      fn(...a);
    }, waitMs);
  };

  debounced.cancel = () => {
    if (timer !== undefined) clearTimeout(timer);
    timer = undefined;
    lastArgs = undefined;
  };

  debounced.flush = () => {
    if (timer === undefined) return;
    clearTimeout(timer);
    timer = undefined;
    const a = lastArgs as A;
    lastArgs = undefined;
    fn(...a);
  };

  return debounced;
}
''')
doc("code", "histogram_sql", '''
-- Daily active accounts with a rolling seven-day mean, by plan tier.
WITH daily AS (
    SELECT
        date_trunc('day', e.occurred_at)::date AS day,
        a.plan_tier,
        COUNT(DISTINCT e.account_id)           AS active_accounts
    FROM events e
    JOIN accounts a ON a.id = e.account_id
    WHERE e.occurred_at >= now() - interval '60 days'
      AND e.kind IN ('login', 'api_call')
    GROUP BY 1, 2
)
SELECT
    day,
    plan_tier,
    active_accounts,
    ROUND(AVG(active_accounts) OVER (
        PARTITION BY plan_tier
        ORDER BY day
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 2) AS mean_7d
FROM daily
ORDER BY plan_tier, day;
''')
doc("code", "retry_sh", '''
#!/usr/bin/env bash
# retry N DELAY cmd... : run cmd until it succeeds, sleeping DELAY seconds (doubling) between attempts.
set -u

retry() {
    local attempts=$1 delay=$2
    shift 2
    local n=1
    until "$@"; do
        local rc=$?
        if (( n >= attempts )); then
            echo "retry: giving up after $n attempts (last exit $rc): $*" >&2
            return "$rc"
        fi
        echo "retry: attempt $n failed (exit $rc), sleeping ${delay}s" >&2
        sleep "$delay"
        delay=$(( delay * 2 ))
        n=$(( n + 1 ))
    done
}

retry 4 2 curl --fail --silent --show-error "https://status.example.org/healthz"
''')

doc("docs", "backup_runbook", '''
# Restoring the metrics store from a nightly snapshot

Use this procedure when the metrics store has lost data or will not start after an upgrade. It assumes snapshots are taken at 02:10 UTC and kept for fourteen days on the backup volume.

## Before you start

1. Confirm the failure is in the store and not in the collectors. If the collectors are still sending but the dashboards are empty, check the query gateway first; restoring will not help.
2. Announce the restore in the operations channel. Writes made after the snapshot will be lost, so tell the owners of any batch jobs to pause.
3. Check free space. The restore needs about 1.4 times the snapshot size on the data volume.

## Procedure

Stop the store service and move the damaged data directory aside instead of deleting it; you may need it for the post-incident review. Then list the available snapshots, pick the newest one that predates the problem, and run the restore command with the snapshot name. The command verifies checksums before it writes anything, and it refuses to run if the data directory is not empty.

When the restore finishes, start the service and wait for the readiness probe to pass. The first few minutes of queries will be slow because caches are cold. Compare the point count of one busy series with the figure in the snapshot manifest; a difference of more than a fraction of a percent means the wrong snapshot was used.

## After the restore

Replay the buffered writes from the collectors' spool directory if it still holds data from the gap. Record the snapshot name, the time the restore began and ended, and the amount of data lost in the incident ticket.
''')
doc("docs", "api_pagination", '''
## Pagination

List endpoints return at most 100 items per response. To read more, pass the `cursor` value from the previous response's `next_cursor` field. When `next_cursor` is `null`, you have reached the end of the collection.

Cursors are opaque. Do not parse them, store them for longer than an hour, or reuse them with different filter parameters; a cursor created for one query returns a `400 invalid_cursor` error if it is combined with another.

Items are ordered by creation time, newest first. New items created while you are paging appear on earlier pages only, so a full traversal never returns the same item twice, but it also does not include items created after the first request.

The `limit` parameter accepts values from 1 to 100 and defaults to 25. Requests above the maximum are clamped rather than rejected, and the response includes a `X-Limit-Applied` header with the value actually used.

Rate limits apply per token. A client that walks a large collection should read the `Retry-After` header on any `429` response and wait that many seconds before continuing.
''')
doc("docs", "release_process", '''
# How we cut a release

Releases happen every second Thursday from the `main` branch. The release manager for the week owns the checklist below; anyone can volunteer to be backup.

**Code freeze.** At noon on Wednesday the manager creates a `release/x.y` branch. Only fixes for problems found during verification may land there, and each fix needs a link to the issue that justifies it.

**Verification.** The full integration suite runs against the branch on three operating systems. A failure that also reproduces on `main` is recorded but does not block the release; a failure that appears only on the branch does.

**Notes.** The changelog is generated from merged pull request titles. The manager reads it for tone and removes anything internal, such as refactors with no user-visible effect, before publishing.

**Publishing.** Tag the branch, build the artifacts from the tag in the clean builder image, upload them, and only then announce. If a step fails after the tag exists, do not move the tag: cut a new patch version instead.
''')
doc("docs", "glossary_storage", '''
Write-ahead log: an append-only file in which every change is recorded before it is applied to the main data files. After a crash the database replays the log to bring the data files back to a consistent state.

Checkpoint: the moment at which all changes up to a given log position have been flushed to the main data files, so that older log segments can be recycled. Frequent checkpoints shorten recovery but increase write traffic.

Compaction: the background process that merges several sorted files into fewer, larger ones and drops entries that have been overwritten or deleted. It trades extra disk and CPU use for faster reads and less wasted space.

Tombstone: a marker written in place of a deleted key. It must be kept until every older copy of the key has been compacted away, otherwise the deleted value could reappear.

Read amplification: the number of files or pages a lookup must consult to find one value. Bloom filters reduce it by letting the engine skip files that cannot contain the key.
''')
doc("docs", "migration_guide", '''
# Moving from the v1 configuration format to v2

The v2 format replaces the flat `key = value` file with nested sections. Most settings keep their names; the changes below are the ones that need attention.

`listen` is now `server.listen` and takes a list, so a single address must be written as `["0.0.0.0:8080"]`. The old comma-separated string is rejected with a clear error rather than guessed at.

`log_level` moves to `logging.level` and no longer accepts numeric values. Use `debug`, `info`, `warn` or `error`.

Timeouts are written with units: `30s`, `500ms`, `2m`. A bare number is an error, because v1 used seconds for some options and milliseconds for others and the loader cannot tell which you meant.

You can convert a file automatically with `confctl upgrade old.conf > new.toml`. The tool keeps comments next to the setting they described and prints a warning for every option it could not map. Review those warnings before deploying; an unmapped option is silently ignored by v2.
''')
doc("docs", "style_guide_errors", '''
## Writing error messages

An error message answers three questions in this order: what failed, why, and what the reader can do about it. "Could not open config" answers only the first. "Could not open /etc/app/config.toml: permission denied. Run the tool as a user who can read it or pass --config." answers all three.

Name the thing that failed using the words the user typed, not internal identifiers. If the user wrote `--port`, say `--port`, not `listen_port`.

Do not blame the reader and do not apologise. Avoid exclamation marks and capital letters used for emphasis.

Keep the first line short enough to fit in a terminal, and put detail such as stack traces after it, behind a flag. When a message can be produced by more than one cause, list the causes from most to least likely instead of picking one.

Never include secrets in a message. Tokens and passwords must be replaced with a placeholder, even in debug output.
''')

doc("debugging", "off_by_one_thread", '''
**Subject: nightly export drops the last row of every file**

Since the 3.4 upgrade, each CSV produced by the nightly export is missing its final record. Row counts in the manifest are correct (e.g. 18,204) but the files contain 18,203 data rows. It happens for every table, which made me suspect the writer rather than the query.

I added logging around the loop. The batch loop reads in pages of 500. For the last page of 204 rows it logs "page 37: 204 rows" and then "flushed 203". So the loss is after the read.

Reply from Marta: Look at how the loop decides it is done. I bet it checks `if len(page) < page_size: break` *before* writing the page, so the short final page is skipped. That would also explain why tables whose size is an exact multiple of 500 look fine: the last page is full, so the break never fires early.

I tried that table: 17,500 rows, all present. That matches. Moving the write above the check fixes it in my test; opening a patch now with a regression test that exports 501 rows and asserts all 501 appear.
''')
doc("debugging", "stacktrace_keyerror", '''
Traceback (most recent call last):
  File "/srv/app/worker.py", line 88, in handle
    plan = PLANS[job["tier"]]
KeyError: 'enterprise-legacy'

Notes from triage:

The job payload comes from the billing sync. The tier name 'enterprise-legacy' does not exist in the PLANS table, which was last edited in March. Searching the history shows the name was introduced by the importer for accounts migrated from the old system; those accounts were supposed to be mapped to 'enterprise' on import, but the mapping only runs when the account has a contract id.

Three accounts have no contract id, which is why only a handful of jobs fail and why the failures started the day the migration batch ran.

Short term: add the three accounts' contract ids by hand and requeue their jobs. Long term: the worker should not index the table directly; it should raise an error naming the account and the unknown tier, and the importer should reject unmapped tiers instead of passing them through.
''')
doc("debugging", "flaky_test", '''
test_scheduler_runs_jobs_in_order failed on CI 3 times out of the last 40 runs and never locally.

What the test does: it submits five jobs with priorities 5, 3, 3, 1, 2 and asserts that they run in the order 1, 2, 3, 3, 5, and that the two priority-3 jobs keep their submission order.

First guess was timing, but the test uses a fake clock. Second guess was the heap: Python's heapq is not stable, so two entries with equal priority may come out in either order if the tie is broken by comparing the job objects. On CI that comparison would raise TypeError, not reorder, so I checked the code. The entries are (priority, job) tuples and Job defines __lt__ by name. The two priority-3 jobs are named "b" and "a" in the test data, so they swap whenever the comparison is used.

It is deterministic given the same heap layout, but the layout depends on insertion order, and the test builds the job list from a set. Set order varies with hash randomisation, which CI enables and my machine does not.

Fix: add a monotonically increasing sequence number as the second element of the tuple, so ties are broken by submission order, and build the test list from a list.
''')
doc("debugging", "memory_growth", '''
The ingest service grows from 400 MB to about 6 GB over three days and is then killed by the container limit. A heap profile taken at the 2 GB mark shows 71% of live bytes in a map called `pendingAcks`.

Entries are added when a message is read from the queue and removed when the downstream confirms it. If the downstream times out, the confirmation never arrives, and nothing removes the entry. The timeout path logs a warning and returns; I count roughly 40 such warnings per hour, which at about 1.5 KB per message and 24 hours matches the growth rate within a few percent.

Why did this start recently? The downstream timeout was lowered from 30 s to 5 s two weeks ago, and slow confirmations that used to arrive in time now exceed it.

The fix has two parts. On timeout, delete the entry and put the message back on the retry queue. And bound the map: if it passes 10,000 entries, stop reading from the queue until it drains, so a downstream outage causes backpressure instead of an out-of-memory kill.
''')
doc("debugging", "timezone_bug", '''
Customer report: reminders for appointments on the morning of March 31st are sent an hour late, but only for customers in Europe, and only this week.

Reproduction: schedule a reminder for 08:00 Europe/Berlin on 2025-03-31 with an offset of 24 hours. Expected send time is 08:00 on March 30. Actual send time is 09:00 on March 30.

That is the day clocks changed. The code computes `reminder = appointment_utc - timedelta(hours=24)` and then converts to local time. Subtracting 24 absolute hours across the transition lands one local hour off, because March 30 itself was only 23 hours long in Berlin: 24 absolute hours before 08:00 on the 31st is 09:00 local time on the 30th.

The requirement says "the same wall-clock time on the previous day". That is calendar arithmetic, not duration arithmetic. Convert the appointment to the local zone first, subtract one calendar day, then attach the zone again and convert to UTC. The test should cover both transition dates and an ordinary week.
''')
doc("debugging", "deadlock_notes", '''
Two requests hang forever whenever they touch the same pair of accounts in opposite directions. Thread dumps show thread A holding the lock on account 17 and waiting for 42, while thread B holds 42 and waits for 17.

The transfer function takes `from_account.lock` and then `to_account.lock`. A transfer from 17 to 42 and a simultaneous transfer from 42 to 17 therefore acquire the locks in opposite orders, which is the textbook recipe for a deadlock.

The standard remedy is a global lock order. Sort the two accounts by id and always lock the lower id first, regardless of the direction of the transfer. A transfer from an account to itself must be handled before locking, otherwise the same non-reentrant lock is taken twice.

Alternatives I rejected: a single global lock (serialises all transfers and will not scale), and lock timeouts with retry (hides the bug and adds latency under contention).
''')

doc("reasoning", "scheduling_puzzle", '''
Four tasks must run on one machine, one at a time. Task P takes 3 hours, Q takes 2, R takes 4 and S takes 1. Q cannot start until P has finished. S must finish before R starts. The machine is available from 09:00 and the work must be finished by 19:00.

First find the total time: 3 + 2 + 4 + 1 = 10 hours. Starting at 09:00 and running without gaps, the last task ends at 19:00, so there is no slack and every gap would cause a miss.

Now the order. P comes before Q, and S comes before R, but the two pairs are independent. The possible orders are the interleavings of (P, Q) with (S, R): six of them. All six finish at 19:00 because the durations are fixed, so the deadline does not choose between them. If the customer cares about when R is done, the best choice is S, R, P, Q... which finishes R at 14:00, whereas P, Q, S, R finishes R at 19:00.
''')
doc("reasoning", "estimation_cache", '''
A service handles 1,200 requests per second. 80% of requests are reads, and a cache answers 90% of reads. A read that misses the cache costs 12 ms of backend time; a hit costs nothing at the backend. How much backend read time does the cache save per second?

Reads per second: 0.8 × 1,200 = 960. Hits: 0.9 × 960 = 864. Misses: 96.

Without the cache every read would reach the backend, costing 960 × 12 = 11,520 ms of work per second. That is more than eleven seconds of work every second, so at least twelve workers would be busy with reads alone. With the cache only the 96 misses reach the backend: 96 × 12 = 1,152 ms per second, a little over one worker.

The saving is 11,520 − 1,152 = 10,368 ms of backend time per second, which is 90% of the read cost, as expected from the hit rate.
''')
doc("reasoning", "logic_grid", '''
Three colleagues, Ana, Bo and Cy, each own exactly one pet: a cat, a dog or a parrot. We know three facts. Ana is allergic to fur, so she does not own the cat or the dog. Cy does not own the dog. Bo does not own the parrot.

Start with Ana. The only pet left for her is the parrot, so Ana owns the parrot.

That removes the parrot from the others. Bo cannot have the parrot anyway, and now must choose between the cat and the dog. Cy cannot have the dog, so Cy owns the cat, and Bo owns the dog.

Check against the facts: Ana has a parrot, not fur, as required. Cy has the cat, not the dog. Bo has the dog, not the parrot. All three facts hold and each pet is used once, so the solution is unique.
''')
doc("reasoning", "proof_sketch", '''
Claim: the sum of the first n odd numbers is n squared.

For n = 1 the sum is 1, which equals 1 squared, so the claim holds at the start.

Suppose it holds for some n, so 1 + 3 + ... + (2n − 1) = n². The next odd number is 2n + 1. Adding it gives n² + 2n + 1, and that factors as (n + 1)². This is exactly the claim for n + 1.

By induction the claim holds for every positive integer n.

There is also a picture: an n by n square of dots can be grown into an (n + 1) by (n + 1) square by adding one row of n + 1 dots and one column of n dots, which is 2n + 1 new dots, an odd number. Each step adds the next odd number, and the sides grow by one.
''')
doc("reasoning", "tradeoff_analysis", '''
We have two options for storing user uploads. Option A keeps files on the application servers' local disks and replicates them nightly. Option B uses an object store with versioning.

Cost: A needs no new service but needs larger disks on every server, and replication traffic grows with every upload. B charges per gigabyte and per request; at our volume of about 2 TB and few million requests a month, the bill is small compared with the disk upgrade.

Reliability: with A, losing a server between replications loses up to a day of uploads. With B, writes are acknowledged only after being stored redundantly, and versioning protects against accidental overwrites.

Effort: A is already built. B needs a client library, signed upload URLs and a migration of existing files, perhaps two weeks of work.

Recommendation: choose B. The risk of losing a day of customer data outweighs two weeks of work, and the migration can run in the background while A stays the source of truth until the last file is verified.
''')
doc("reasoning", "unit_reasoning", '''
A pump fills a 750-litre tank at 25 litres per minute while a leak drains 5 litres per minute. The tank starts with 150 litres. When does it overflow, and what if the leak is fixed after 10 minutes?

With the leak, the net rate is 25 − 5 = 20 litres per minute. The tank needs 750 − 150 = 600 litres more, so it would take 30 minutes.

Now the leak is fixed at minute 10. In the first 10 minutes the tank gains 20 × 10 = 200 litres, reaching 350. The remaining space is 400 litres, and the net rate becomes 25 litres per minute, so the remaining time is 400 ÷ 25 = 16 minutes. The tank is full after 26 minutes in total, four minutes earlier than before.
''')

doc("tooljson", "call_search_files", '''
{"role": "assistant", "content": "I'll look for the config loader first.", "tool_calls": [{"id": "call_01", "type": "function", "function": {"name": "search_files", "arguments": "{\\"pattern\\": \\"load_config\\", \\"glob\\": \\"src/**/*.py\\", \\"max_results\\": 20}"}}]}
{"role": "tool", "tool_call_id": "call_01", "content": "src/app/config.py:41: def load_config(path):\\nsrc/app/cli.py:12: from app.config import load_config\\nsrc/app/cli.py:57:     cfg = load_config(args.config)"}
{"role": "assistant", "content": "The definition is in src/app/config.py. Reading it now.", "tool_calls": [{"id": "call_02", "type": "function", "function": {"name": "read_file", "arguments": "{\\"path\\": \\"src/app/config.py\\", \\"start_line\\": 30, \\"end_line\\": 80}"}}]}
''')
doc("tooljson", "call_edit_error", '''
{"role": "assistant", "tool_calls": [{"id": "call_11", "type": "function", "function": {"name": "apply_patch", "arguments": "{\\"path\\": \\"lib/parser.py\\", \\"old\\": \\"return tokens[1:]\\", \\"new\\": \\"return tokens[2:]\\"}"}}]}
{"role": "tool", "tool_call_id": "call_11", "content": "error: the text to replace was not found in lib/parser.py (0 matches)"}
{"role": "assistant", "content": "The replacement text did not match. I will read the surrounding lines to get the exact text before trying again.", "tool_calls": [{"id": "call_12", "type": "function", "function": {"name": "read_file", "arguments": "{\\"path\\": \\"lib/parser.py\\", \\"start_line\\": 100, \\"end_line\\": 130}"}}]}
{"role": "tool", "tool_call_id": "call_12", "content": "   118\\t    # drop the header token\\n   119\\t    return tokens [1:]"}
''')
doc("tooljson", "schema_definitions", '''
[
  {"type": "function", "function": {"name": "create_invoice", "description": "Create a draft invoice for a customer.", "parameters": {"type": "object", "properties": {"customer_id": {"type": "string"}, "currency": {"type": "string", "enum": ["EUR", "USD", "GBP"]}, "lines": {"type": "array", "items": {"type": "object", "properties": {"description": {"type": "string"}, "quantity": {"type": "integer", "minimum": 1}, "unit_price": {"type": "number"}}, "required": ["description", "quantity", "unit_price"]}}, "due_in_days": {"type": "integer", "default": 30}}, "required": ["customer_id", "currency", "lines"]}}},
  {"type": "function", "function": {"name": "void_invoice", "description": "Void a draft invoice. Sent invoices cannot be voided.", "parameters": {"type": "object", "properties": {"invoice_id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["invoice_id"]}}}
]
''')
doc("tooljson", "xml_style_calls", '''
<tool_call>
{"name": "get_weather_series", "arguments": {"station": "KSEA", "from": "2026-01-03T00:00:00Z", "to": "2026-01-04T00:00:00Z", "fields": ["temp_c", "wind_kph"]}}
</tool_call>
<tool_response>
{"station": "KSEA", "count": 24, "rows": [["2026-01-03T00:00:00Z", 4.1, 11], ["2026-01-03T01:00:00Z", 3.8, 9]]}
</tool_response>
The first two readings show a drop of 0.3 degrees in an hour with light wind. I will request the remaining hours of the day before drawing any conclusion.
<tool_call>
{"name": "get_weather_series", "arguments": {"station": "KSEA", "from": "2026-01-03T02:00:00Z", "to": "2026-01-04T00:00:00Z", "fields": ["temp_c"]}}
</tool_call>
''')
doc("tooljson", "parallel_calls", '''
{"role": "assistant", "content": "I'll check the three services at once.", "tool_calls": [
  {"id": "a1", "type": "function", "function": {"name": "service_status", "arguments": "{\\"name\\": \\"gateway\\"}"}},
  {"id": "a2", "type": "function", "function": {"name": "service_status", "arguments": "{\\"name\\": \\"scheduler\\"}"}},
  {"id": "a3", "type": "function", "function": {"name": "service_status", "arguments": "{\\"name\\": \\"indexer\\"}"}}
]}
{"role": "tool", "tool_call_id": "a1", "content": "{\\"healthy\\": true, \\"uptime_s\\": 99120}"}
{"role": "tool", "tool_call_id": "a2", "content": "{\\"healthy\\": true, \\"uptime_s\\": 4021}"}
{"role": "tool", "tool_call_id": "a3", "content": "{\\"healthy\\": false, \\"error\\": \\"disk full on /var/index\\"}"}
{"role": "assistant", "content": "Gateway and scheduler are healthy. The indexer is down because /var/index is full, so nothing has been changed yet. Do you want me to clear old segments?"}
''')
doc("tooljson", "structured_final", '''
{"role": "assistant", "content": "{\\"summary\\": \\"Two of the five migrations failed.\\", \\"failed\\": [{\\"id\\": \\"0007_add_index\\", \\"error\\": \\"lock timeout after 30s\\"}, {\\"id\\": \\"0009_backfill\\", \\"error\\": \\"column legacy_id does not exist\\"}], \\"applied\\": [\\"0005_users\\", \\"0006_roles\\", \\"0008_audit\\"], \\"next_action\\": \\"retry 0007 during the quiet window; 0009 depends on a column removed in 0008 and needs a rewrite\\"}"}
''')

CATS = ["code", "docs", "debugging", "reasoning", "tooljson"]
def main():
    prov = {"licence": "CC0-1.0", "author": "task author for FOXFIRE revised gate V2 (original text)", "created": "2026-12-09", "documents": {}}
    for (cat, name), text in sorted(DOCS.items()):
        d = OUT / cat; d.mkdir(parents=True, exist_ok=True)
        ext = {"ring_buffer_py": "py", "lru_go": "go", "tokenizer_rs": "rs", "debounce_ts": "ts", "histogram_sql": "sql", "retry_sh": "sh"}.get(name, "txt")
        (d / f"{name}.{ext}").write_text(text)
        prov["documents"][f"{cat}/{name}.{ext}"] = {"category": cat, "source": "original", "url": None, "commit": None, "spdx": "CC0-1.0", "retrieval_date": None, "authored": "2026-12-09"}
    (OUT / "provenance.json").write_text(json.dumps(prov, indent=1) + "\n")
    print(len(DOCS), "documents")
if __name__ == "__main__":
    main()
