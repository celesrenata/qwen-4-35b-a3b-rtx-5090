"""Final split (frozen by freeze.py). Repos: cfgparse, ledger, graphkit, lrukit, semverkit, eventbus, codegen."""
from taskdefs.common import ANS, BUILD_AND_TEST, T, rm, sub

FIX_PROMPT = ("The test suite has a failing test. Find the cause in the library code and fix it. "
              "Do not modify the tests.")

TASKS = [
    # navigation
    T("f-nav-1", "navigation", "cfgparse",
      "Which source file implements ${name} interpolation of configuration values? Reply with the file path.",
      answer=ANS(all=[r"cfgparse/interp\.py"], ground=["cfgparse/interp.py"]),
      ref="Interpolation is implemented in cfgparse/interp.py."),
    T("f-nav-2", "navigation", "graphkit",
      "Which source file defines CycleError and contains the code that raises it? Reply with the file path.",
      answer=ANS(all=[r"graphkit/topo\.py"], ground=["graphkit/topo.py"]),
      ref="CycleError is defined and raised in graphkit/topo.py."),
    T("f-nav-3", "navigation", "eventbus",
      "Which source file defines the helper that calls a handler only when a predicate on the payload is true? "
      "Reply with the file path.",
      answer=ANS(all=[r"eventbus/filters\.py"], ground=["eventbus/filters.py"]),
      ref="The only_if helper is in eventbus/filters.py."),

    # evidence-grounded analysis
    T("f-ana-1", "analysis", "ledger",
      "Which rounding mode is used when an amount string is converted to cents, and where is it applied? "
      "Cite file:line evidence.",
      answer=ANS(all=[r"ROUND_HALF_UP|half[- ]up"],
                 cites=[("ledger/money.py", "return int((value * 100)", 0)]),
      ref="parse_amount rounds half up (ROUND_HALF_UP) when quantizing to whole cents."),
    T("f-ana-2", "analysis", "lrukit",
      "Which statement evicts an entry when the cache grows past its capacity, and which end of the ordered "
      "mapping does it remove from? Cite file:line evidence.",
      answer=ANS(all=[r"last\s*=\s*False|least[- ]recently|oldest|front|first"],
                 cites=[("lrukit/cache.py", "self._data.popitem(last=False)", 0)]),
      ref="put evicts with popitem(last=False), removing the least recently used (first) entry."),
    T("f-ana-3", "analysis", "semverkit",
      "How does version ordering place a release relative to its own prerelease (1.0.0 versus 1.0.0-alpha), and "
      "where is that decided? Cite file:line evidence.",
      answer=ANS(all=[r"after|greater|higher|larger|newer|later"],
                 cites=[("semverkit/version.py", "pre_key = (1,) if not self.pre", 0)]),
      ref="A release sorts after its prereleases, because the release gets the greater pre_key (1,)."),

    # multi-file modification
    T("f-multi-1", "multifile", "ledger",
      "Create ledger/statement.py with a function statement(account) and export it from the ledger package. "
      "It returns one line per entry of account.history, then a final line. Entry line: "
      "'%10s %10s  %s' % (amount, running balance, memo) with amounts formatted by format_cents. The running "
      "balance starts from the balance the account had before its first history entry. The last line is "
      "'closing balance: ' followed by the formatted current balance. Lines are joined with newlines.",
      mutations=[rm("ledger/statement.py"),
                 sub("ledger/__init__.py", "from .statement import statement\n", ""),
                 sub("ledger/__init__.py", '"transfer", "statement"]', '"transfer"]')]),
    T("f-multi-2", "multifile", "cfgparse",
      "Add get_list(cfg, section, key, default=None) to cfgparse/typed.py and export it from the cfgparse "
      "package. It returns the comma separated value as a list of strings with surrounding whitespace removed "
      "and empty items dropped, or `default` when the key is missing.",
      mutations=[
          sub("cfgparse/typed.py",
              '\n\ndef get_list(cfg, section, key, default=None):\n'
              '    """Comma separated list with surrounding whitespace removed; empty items dropped."""\n'
              '    try:\n        raw = cfg[section][key]\n    except KeyError:\n        return default\n'
              '    return [part.strip() for part in raw.split(",") if part.strip()]\n', ""),
          sub("cfgparse/__init__.py", "from .typed import get_int, get_bool, get_list",
              "from .typed import get_int, get_bool"),
          sub("cfgparse/__init__.py", '"get_bool", "get_list", "interpolate"]', '"get_bool", "interpolate"]'),
      ]),
    T("f-multi-3", "multifile", "eventbus",
      "Add collect(into) to eventbus/filters.py and export it from the eventbus package. It returns a handler "
      "that appends each payload it receives to the list `into`.",
      mutations=[
          sub("eventbus/filters.py",
              '\n\ndef collect(into):\n    """Return a handler that appends each payload to the list `into`."""\n'
              '    def handler(payload):\n        into.append(payload)\n    return handler\n', ""),
          sub("eventbus/__init__.py", "from .filters import only_if, collect", "from .filters import only_if"),
          sub("eventbus/__init__.py", '"only_if", "collect"]', '"only_if"]'),
      ]),

    # build and test
    T("f-build-1", "buildtest", "codegen",
      "Running the verification command fails. Make it pass. Do not edit the tests; files under gen/ are "
      "generated by build.py.",
      mutations=[sub("routes.txt", "GET /users/{id} get_user", "GET /users/{id}get_user")],
      test_cmd=BUILD_AND_TEST),
    T("f-build-2", "buildtest", "codegen",
      "Running the verification command fails. Make it pass. Do not edit the tests; files under gen/ are "
      "generated by build.py.",
      mutations=[sub("build.py", "segment[1:-1]", "segment[1:]")],
      test_cmd=BUILD_AND_TEST),

    # debugging from a failing test
    T("f-debug-1", "debugging", "graphkit", FIX_PROMPT,
      mutations=[sub("graphkit/topo.py", "        ready.sort()\n", "")]),
    T("f-debug-2", "debugging", "lrukit", FIX_PROMPT,
      mutations=[sub("lrukit/cache.py", "            self._data.move_to_end(key)\n            self.hits += 1\n",
                     "            self.hits += 1\n")]),
    T("f-debug-3", "debugging", "semverkit", FIX_PROMPT,
      mutations=[sub("semverkit/ranges.py", '    if op == ">":\n        return bound < version\n',
                     '    if op == ">":\n        return not version < bound\n')]),
    T("f-debug-4", "debugging", "ledger", FIX_PROMPT,
      mutations=[sub("ledger/accounts.py", "return self.balance - cents >= -self.overdraft",
                     "return self.balance - cents > -self.overdraft")]),

    # recovery from a failed command (harness injects one failure into the first run_command)
    T("f-recov-1", "recovery", "cfgparse", FIX_PROMPT, inject_failure=True,
      mutations=[sub("cfgparse/parser.py", 'key, value = line.split("=", 1)', 'key, value = line.split("=")')]),
    T("f-recov-2", "recovery", "graphkit", FIX_PROMPT, inject_failure=True,
      mutations=[sub("graphkit/paths.py", "if nxt not in best or cand < best[nxt]:", "if nxt not in best:")]),
    T("f-recov-3", "recovery", "lrukit", FIX_PROMPT, inject_failure=True,
      mutations=[sub("lrukit/ttl.py", ">= self.ttl", "> self.ttl")]),

    # multi-turn correction (hidden tests reject a plausible first answer)
    T("f-multiturn-1", "multiturn", "semverkit",
      "Prerelease ordering in semverkit has a defect. Fix it according to the comments in the code.",
      mutations=[sub("semverkit/version.py", 'return (0, int(part), "")', 'return (0, 0, part)')],
      hidden=["tests/test_prerelease_numeric.py"]),
    T("f-multiturn-2", "multiturn", "eventbus",
      "Handler ordering in EventBus is wrong in some cases. Fix it according to the docstrings.",
      mutations=[sub("eventbus/bus.py", "entry = (-priority, self._counter, handler, once)",
                     "entry = (priority, self._counter, handler, once)")],
      hidden=["tests/test_priority.py"]),
    T("f-multiturn-3", "multiturn", "ledger",
      "ledger.transfer has a defect when something goes wrong. Fix it according to its docstring.",
      mutations=[sub("ledger/accounts.py",
                     '    src.debit(cents, "to %s: %s" % (dst.name, memo))\n'
                     '    dst.credit(cents, "from %s: %s" % (src.name, memo))\n',
                     '    dst.credit(cents, "from %s: %s" % (src.name, memo))\n'
                     '    src.debit(cents, "to %s: %s" % (dst.name, memo))\n')],
      hidden=["tests/test_transfer_atomic.py"]),
]

# long-context repository reuse: two groups of three tasks, each answered in one conversation
_LC_A = [sub("graphkit/components.py", "return sorted(sorted(g) for g in groups.values())",
             "return [sorted(g) for g in groups.values()]")]
_LC_B = [sub("eventbus/bus.py", "        return len(entries)\n", "        return len(self._subs.get(topic, []))\n")]

TASKS += [
    T("f-lcA-1", "longctx", "graphkit",
      "You will be asked several questions about this repository in sequence. Question 1: how does topo_sort "
      "break ties among nodes that are ready at the same time, and where is that done? Cite file:line evidence.",
      group="f-lcA", mutations=_LC_A,
      answer=ANS(all=[r"alphabet|sort"],
                 cites=[("graphkit/topo.py", "ready = sorted(", 0), ("graphkit/topo.py", "ready.sort()", 0)]),
      ref="Ready nodes are kept sorted alphabetically (ready.sort())."),
    T("f-lcA-2", "longctx", "graphkit",
      "Question 2 (same repository): what does shortest_path return when the goal cannot be reached? "
      "Cite file:line evidence.",
      group="f-lcA", mutations=_LC_A,
      answer=ANS(all=[r"None"], cites=[("graphkit/paths.py", "return None", 0)]),
      ref="It returns None when the goal is unreachable."),
    T("f-lcA-3", "longctx", "graphkit",
      "Task 3 (same repository): a test in tests/test_components.py fails. Fix the library code, not the tests.",
      group="f-lcA", mutations=_LC_A),
    T("f-lcB-1", "longctx", "eventbus",
      "You will be asked several questions about this repository in sequence. Question 1: is a handler "
      "registered with once=True removed before or after it is called? Cite file:line evidence.",
      group="f-lcB", mutations=_LC_B,
      answer=ANS(all=[r"\bbefore\b"], cites=[("eventbus/bus.py", "if entry[3]:", 1)]),
      ref="It is removed before it is called: publish unsubscribes once-entries first."),
    T("f-lcB-2", "longctx", "eventbus",
      "Question 2 (same repository): what does EventBus.unsubscribe return? Cite file:line evidence.",
      group="f-lcB", mutations=_LC_B,
      answer=ANS(all=[r"True|False|bool"], cites=[("eventbus/bus.py", "return len(self._subs[topic]) != before", 0)]),
      ref="It returns True if a subscription was removed, otherwise False."),
    T("f-lcB-3", "longctx", "eventbus",
      "Task 3 (same repository): a test in tests/test_bus.py fails. Fix the library code, not the tests.",
      group="f-lcB", mutations=_LC_B),
]
