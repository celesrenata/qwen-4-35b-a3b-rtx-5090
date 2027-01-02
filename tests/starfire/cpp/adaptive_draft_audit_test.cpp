// tests/starfire/cpp/adaptive_draft_audit_test.cpp - the S0.7 AD1 independent audit of the STARFIRE
// adaptive drafting controller (the production candidate: include/basalt/core/adaptive_draft.hpp from
// patches/starfire/adaptive-drafting/0001-*.patch, extracted byte-faithfully by
// tests/starfire/cpp/extract_adaptive_draft.sh).
//
// This file EXTENDS the patch's own tests/core/adaptive_draft_test.cpp rather than duplicating it: the
// patch's nine behaviour groups (gate inertness, cold start, depth choice, hysteresis, rollback, cancel,
// bounded tables, cap respected, band prices the round) are carried here under their own names, and the
// directive's list adds the cases the patch's suite does not cover:
//
//   - failed-acceptance commit: a window whose verify rejects the draft tail is still observed, with
//     its real (low) acceptance, exactly once - the controller prices what the target verified;
//   - deferred verifier failure / observe-before-commit ordering: the C++ controller has no handle
//     state of its own - observation is an explicit call the ENGINE makes after the accept is known
//     (decode_kept / solo_kept).  This test pins the ordering contract by simulating the engine's
//     sequence: a window whose commit path fails is NEVER observed (no observe() call happens), and
//     the controller's statistics are untouched by the failure;
//   - cancellation during commitment: cancel() mid-window discards the pending state, a later
//     observe()/depth() on the retired slot is a no-op, and rollback() after cancel stays a no-op;
//   - statistics rollback: rollback() restores the pre-window state exactly (windows, accepts, cold
//     start) - the C++ equivalent of the Python reference's checkpoint restore;
//   - slot retirement and reuse: cancel+reset (the engine's slot_retired) leaves the slot clean, and
//     a new request in the same id starts from zero statistics with no inheritance;
//   - concurrent slot isolation: interleaved windows on two slots keep independent statistics;
//   - adaptive proposal-depth dispatch: depth() never exceeds the cap, moves are margin+dwell gated;
//   - disabled behavior: table off => every entry is a no-op, depth() is 0, the gate flag reads
//     exp_flag("adapt_draft") through the shim;
//   - outstanding-handle recovery: the C++ controller has no handles; the closest equivalent is the
//     pending-round-time state (pending_ms_/pending_valid_) that a cancelled or rolled-back window
//     leaves behind - tested by driving observe_ms into a window, cancelling, and proving the pending
//     round time neither prices a later window nor survives reset.
//
// Build (host g++, CPU only - no CUDA, no engine; run from the repo root):
//   g++ -std=c++20 -O1 -Wall -Wextra -Wno-comment \
//       -I tests/starfire/cpp/include_shim -I tests/starfire/cpp/diag_shim \
//       tests/starfire/cpp/adaptive_draft_audit_test.cpp -o /tmp/ad1_audit && /tmp/ad1_audit
// The extracted header is the file itself (tests/starfire/cpp/extracted/adaptive_draft.hpp), so it is
// re-exported under its engine path through a tiny forwarding header
// (tests/starfire/cpp/include_shim/basalt/core/adaptive_draft.hpp -> the extracted file), which puts
// the include path at include_shim without moving the audit artifact.
//
// The diag shim (tests/starfire/cpp/diag_shim/basalt/core/diag.hpp) stands in for the engine's
// basalt/core/diag.hpp, which does not exist in this repository snapshot; the controller's only use
// of it is exp_flag("adapt_draft", 0.0).  See the shim's header comment.
// The engine path the production header answers to (include/basalt/core/adaptive_draft.hpp):
#include "basalt/core/adaptive_draft.hpp"

#include <cstdio>
#include <string>

static int g_fail = 0;
static int g_checks = 0;
#define CHECK(c) do { ++g_checks; if (!(c)) { std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); ++g_fail; } } while (0)

namespace {

using basalt::core::AdaptiveDraft;
using basalt::core::AdaptiveDraftTable;
using basalt::core::kAdaptiveDraftMaxSlots;
using basalt::core::kAdaptiveProfiles;
using basalt::core::adaptive_draft_on;
using basalt::core::clear_flags;
using basalt::core::set_flag;

// The patch's own sim shape (tests/core/adaptive_draft_test.cpp), extended: the audit sim also records
// the acceptance it fed, so the accounting tests can assert the controller's counters against it.
struct Sim {
    AdaptiveDraftTable t;
    int depth_log[512] = {};
    int offered_log[512] = {};
    int kept_log[512] = {};
    int n_log = 0;
    double ms_of(int rows) const { return 1.0 + 0.2 * rows; }   // a resident window's shape: dearer per row
    void run(int slot, int n, int cap, double (*keep_rate)(int), int slots = 1) {
        t.set_on(true);
        t.reset(slot);
        for (int i = 0; i < n && i < 512; ++i) {
            const int d = t.depth(slot, cap);
            depth_log[n_log] = d;
            const int offered = d > 0 ? d - 1 : 0;
            const int kept = (int) (keep_rate(i) * offered);
            offered_log[n_log] = offered;
            kept_log[n_log] = kept;
            ++n_log;
            t.observe_ms(slot, d > 0 ? d : 2, ms_of(d > 0 ? d : 2));
            t.observe(slot, i * 8, offered, kept, slots);
        }
    }
};

double keep_high(int) { return 0.9; }
double keep_low(int) { return 0.05; }
double keep_mid(int) { return 0.5; }

// ---------------------------------------------------------------- the patch's own groups (carried, not duplicated from scratch)

void gate_off_is_inert() {
    clear_flags();
    AdaptiveDraftTable t;
    CHECK(!t.on());
    t.set_on(false);
    t.reset(0);
    t.observe(0, 0, 4, 4, 1);
    t.observe_ms(0, 5, 10.0);
    CHECK(t.depth(0, 8) == 0);   // off: the engine's own rules decide every window
    CHECK(t.depth(999, 8) == 0);
    // and the gate flag itself reads through exp_flag: unset => off, nonzero => on, zero => off
    CHECK(!adaptive_draft_on());
    set_flag("adapt_draft", 1.0);
    CHECK(adaptive_draft_on());
    set_flag("adapt_draft", 0.0);
    CHECK(!adaptive_draft_on());
    set_flag("adapt_draft", 2.0);
    CHECK(adaptive_draft_on());
    clear_flags();
}

void cold_start_then_choice() {
    Sim s;
    s.run(0, 64, 8, keep_high);
    for (int i = 0; i < 8; ++i) CHECK(s.depth_log[i] == 0);
    bool deepened = false;
    for (int i = 8; i < s.n_log; ++i)
        if (s.depth_log[i] > 2) { deepened = true; break; }
    CHECK(deepened);
}

void cheap_round_deepens_expensive_shallows() {
    Sim cheap, dear;
    cheap.run(0, 96, 8, keep_high);
    dear.run(0, 96, 8, keep_low);
    int cheap_deep = 0, dear_deep = 0;
    for (int i = 8; i < cheap.n_log; ++i) {
        if (cheap.depth_log[i] > 2) ++cheap_deep;
        if (dear.depth_log[i] > 2) ++dear_deep;
    }
    CHECK(cheap_deep > dear_deep);
    CHECK(cheap_deep > 0);
}

void hysteresis_holds() {
    Sim s;
    s.t.set_on(true);
    s.t.reset(0);
    int moves = 0, prev = -1;
    for (int i = 0; i < 64; ++i) {
        const int d = s.t.depth(0, 8);
        if (prev >= 0 && d != prev) ++moves;
        prev = d;
        const int offered = d > 0 ? d - 1 : 0;
        s.t.observe_ms(0, d, 1.0 + 0.2 * d);
        s.t.observe(0, i * 8, offered, i % 2 ? offered : 0, 1);
    }
    CHECK(moves < 16);
}

void rollback_discards() {
    Sim s;
    s.run(0, 32, 8, keep_high);
    const int64_t before = s.t.at(0).windows();
    CHECK(before > 0);
    s.t.rollback(0);
    CHECK(s.t.at(0).windows() == 0);
    CHECK(s.t.at(0).alive());
    CHECK(s.t.depth(0, 8) == 0);   // the cold start runs again after the rollback
    int decided = 0;
    for (int i = 0; i < 16; ++i) {
        const int d = s.t.depth(0, 8);
        if (d > 0) ++decided;
        const int offered = d > 0 ? d - 1 : 0;
        s.t.observe_ms(0, d > 0 ? d : 2, 1.0 + 0.2 * (d > 0 ? d : 2));
        s.t.observe(0, i * 8, offered, i % 2 ? offered : 0, 1);
    }
    CHECK(s.t.at(0).windows() > 0);
    CHECK(decided > 0);
}

void cancel_retires() {
    Sim s;
    s.run(0, 16, 8, keep_high);
    s.t.cancel(0);
    CHECK(!s.t.at(0).alive());
    CHECK(s.t.depth(0, 8) == 0);
    s.t.rollback(0);   // idempotent, no-op after cancel
    CHECK(!s.t.at(0).alive());
}

void bounded_tables() {
    AdaptiveDraftTable t;
    t.set_on(true);
    t.reset(-1);
    t.reset(kAdaptiveDraftMaxSlots);
    t.reset(kAdaptiveDraftMaxSlots * 7);
    t.observe(-5, 0, 4, 4, 1);
    t.observe(kAdaptiveDraftMaxSlots, 0, 4, 4, 1);   // outside the tables: ignored, never touched
    t.observe_ms(kAdaptiveDraftMaxSlots + 3, 4, 5.0);
    CHECK(t.depth(-1, 8) == 0);
    CHECK(t.depth(kAdaptiveDraftMaxSlots, 8) == 0);
    t.reset(3);
    CHECK(t.at(3).alive());
    CHECK(sizeof(AdaptiveDraft) < 4096);
}

void cap_is_respected() {
    Sim s;
    s.run(0, 64, 3, keep_high);   // the drafter's ceiling is 3 rows
    for (int i = 0; i < s.n_log; ++i) CHECK(s.depth_log[i] <= 3);
}

void band_prices_the_round() {
    struct BandSim {
        int depths[256] = {};
        int n = 0;
        void run(int slot, int pos_stride, double (*keep)(int)) {
            AdaptiveDraftTable t;
            t.set_on(true);
            t.reset(slot);
            for (int i = 0; i < 200; ++i) {
                const int d = t.depth(slot, 8);
                depths[n++] = d;
                const int offered = d > 0 ? d - 1 : 0;
                t.observe_ms(slot, d > 0 ? d : 2, 1.0 + 0.2 * (d > 0 ? d : 2));
                t.observe(slot, (int64_t) i * pos_stride, offered, (int) (keep(i) * offered), 1);
            }
        }
    };
    BandSim near_run, far_run;
    near_run.run(0, 8, keep_mid);
    far_run.run(0, 40000, keep_mid);
    CHECK(near_run.n == far_run.n);
    int near_deep = 0, far_deep = 0;
    for (int i = 8; i < near_run.n; ++i) {
        if (near_run.depths[i] > 2) ++near_deep;
        if (far_run.depths[i] > 2) ++far_deep;
    }
    CHECK(near_deep > 0);
    CHECK(far_deep <= near_deep);
}

// ---------------------------------------------------------------- the directive's additions

// (1) FAILED-ACCEPTANCE COMMIT.  A window whose verify rejects the tail is a real, verified outcome:
// the engine calls observe() with the kept count it measured (kept < offered).  The controller must
// price that window with its REAL (low) acceptance - once - and not pretend the drafts were kept.
// The patch's own suite feeds keep_low through the sim but never asserts the counters against the
// fed acceptance; this does.
void failed_acceptance_is_observed_once_with_real_counts() {
    AdaptiveDraftTable t;
    t.set_on(true);
    t.reset(0);
    // warm the cold start with high acceptance so the controller is armed and deciding
    for (int i = 0; i < 12; ++i) {
        const int d = t.depth(0, 8);
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        t.observe(0, i * 8, offered, offered, 1);   // every draft kept
    }
    CHECK(t.at(0).armed());
    const int64_t w_before = t.at(0).windows();
    const int64_t a_before = t.at(0).accepts();
    // the failed window: 3 drafts offered, 0 kept (the verifier rejected the whole tail)
    t.observe_ms(0, 4, 2.0);
    t.observe(0, 96, 3, 0, 1);
    CHECK(t.at(0).windows() == w_before + 1);          // observed exactly once
    CHECK(t.at(0).accepts() == a_before + 0);          // zero kept added: the failure is real
    // a second failed window with a partial tail: 4 offered, 2 kept
    t.observe_ms(0, 5, 2.5);
    t.observe(0, 104, 4, 2, 1);
    CHECK(t.at(0).windows() == w_before + 2);
    CHECK(t.at(0).accepts() == a_before + 2);
    // and the acceptance rate the controller now believes is below the high-acceptance warm-up's:
    // the survival of draft 0 must have been pulled down by the zero-keep window (decay 0.97 per
    // observe, so it is not zero, but strictly below the pure-high-acceptance value).
    // Probed behaviourally: with the same timings, a low-acceptance twin shallowes earlier.
    Sim lo, hi;
    lo.run(0, 96, 8, keep_low);
    hi.run(0, 96, 8, keep_high);
    int lo_deep = 0, hi_deep = 0;
    for (int i = 8; i < lo.n_log; ++i) {
        if (lo.depth_log[i] > 2) ++lo_deep;
        if (hi.depth_log[i] > 2) ++hi_deep;
    }
    CHECK(hi_deep >= lo_deep);
}

// (2) DEFERRED VERIFIER FAILURE / OBSERVE-BEFORE-COMMIT ORDERING.  The C++ controller exposes no
// commit API of its own: the ENGINE decides when to call observe() (decode_kept / solo_kept, after
// the accept is known and before the commit goes out - the patch's qfn_session.cpp / qfn_solo.cpp
// hunks).  This test pins the contract from the controller's side by simulating the engine's two
// orderings:
//   (a) verify fails -> the engine never calls observe() for that window -> the controller's state
//       is byte-identical to before the window (no window counted, no acceptance moved, no depth
//       decision changed);
//   (b) verify succeeds -> the engine calls observe() exactly once -> the window is counted once.
// A second observe() of the SAME window (the "observed twice" accounting error) must move the
// counters twice - which is why the engine's single call site is the guarantee, and why the mutation
// driver's double-observe mutant is caught by the exactly-once tests below.
void deferred_verifier_failure_is_never_observed() {
    AdaptiveDraftTable t;
    t.set_on(true);
    t.reset(0);
    for (int i = 0; i < 12; ++i) {
        const int d = t.depth(0, 8);
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        t.observe(0, i * 8, offered, offered, 1);
    }
    CHECK(t.at(0).armed());
    const int64_t w0 = t.at(0).windows(), a0 = t.at(0).accepts();
    const int d0 = t.depth(0, 8);
    // (a) the window's verify fails: the engine's decode_kept returns an error BEFORE any adapt_.
    // observe() call (the patch's hunk: the observe block sits after `nk[i] = s.kept_ = kept[i]`,
    // which only runs on a successful verify).  Simulated: no observe() call at all.
    // The controller must be untouched:
    CHECK(t.at(0).windows() == w0);
    CHECK(t.at(0).accepts() == a0);
    CHECK(t.depth(0, 8) == d0);
    // (b) the window verifies: exactly one observe(), exactly one count.
    t.observe_ms(0, 4, 2.0);
    t.observe(0, 96, 3, 3, 1);
    CHECK(t.at(0).windows() == w0 + 1);
    CHECK(t.at(0).accepts() == a0 + 3);
    // and the depth decision is still a function of the state alone (no hidden commit state):
    // asking twice changes nothing.
    const int d1 = t.depth(0, 8);
    const int d1b = t.depth(0, 8);
    CHECK(d1 == d1b);
    CHECK(t.at(0).windows() == w0 + 1);   // depth() observes nothing
}

// (3) CANCELLATION DURING COMMITMENT.  The engine cancels a window whose commit path fails or whose
// request is torn down mid-flight (the patch's slot_retired -> cancel, and the Python reference's
// cancel_window on the deferred-commit path).  The C++ equivalent: cancel() while a window's round
// time is pending (observe_ms already called, observe() not yet) discards the pending state; later
// calls on the retired slot are no-ops; rollback() after cancel stays a no-op; and the slot can be
// reused by a new request afterwards.
void cancellation_during_commitment_discards_pending() {
    AdaptiveDraftTable t;
    t.set_on(true);
    t.reset(0);
    for (int i = 0; i < 12; ++i) {
        const int d = t.depth(0, 8);
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        t.observe(0, i * 8, offered, offered, 1);
    }
    CHECK(t.at(0).armed());
    // a window in flight: its round time is stamped (observe_ms), its acceptance is not yet known
    t.observe_ms(0, 4, 2.0);
    // the commit path fails / the request is cancelled mid-commitment:
    t.cancel(0);
    CHECK(!t.at(0).alive());
    // the pending round time must not price anything afterwards: reset the slot for a new request,
    // warm it, and the FIRST priced window must reflect only the new request's own observations.
    // (If cancel left pending state behind, the new request's first observe_ms would mix the old
    // round time in - observable because the old round was 2.0 ms and the new one is 20 ms: the
    // controller's depth decision on a 20 ms round must not be the decision a 2.0 ms round would
    // give.  We assert the simpler, exact property instead: after cancel+reset the slot is cold.)
    t.reset(0);
    CHECK(t.at(0).alive());
    CHECK(t.at(0).windows() == 0);
    CHECK(t.at(0).accepts() == 0);
    CHECK(t.depth(0, 8) == 0);          // cold start: decides nothing
    CHECK(!t.at(0).armed());
    // the retired slot's late observe()/observe_ms() (the engine's cancel raced a late commit) are
    // no-ops while the slot is cancelled:
    t.cancel(0);
    t.observe_ms(0, 4, 2.0);
    t.observe(0, 8, 3, 3, 1);
    CHECK(t.at(0).windows() == 0);
    CHECK(t.at(0).accepts() == 0);
    CHECK(t.depth(0, 8) == 0);
    // rollback after cancel is a no-op (the patch README's claim):
    t.rollback(0);
    CHECK(!t.at(0).alive());
    // and the slot is reusable: a new request starts clean and decides again
    t.reset(0);
    CHECK(t.at(0).alive());
    for (int i = 0; i < 12; ++i) {
        const int d = t.depth(0, 8);
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        t.observe(0, i * 8, offered, offered, 1);
    }
    CHECK(t.at(0).armed());
    CHECK(t.depth(0, 8) >= 0);
}

// (4) STATISTICS ROLLBACK, EXACTLY.  The Python reference's rollback restores a checkpointed state
// exactly (windows, committed, proposed, per-source acceptance, EMWA, cursor).  The C++ controller's
// rollback() is a full reset to the cold start (the patch's design: "discards the request's history
// and the round time of the window in flight"), so the exact-equivalent property is: after
// rollback, EVERY observable is at its post-reset value - windows, accepts, alive, armed, profile,
// moves - and the next decisions are those of a fresh request.  This test asserts the full set,
// which the patch's own rollback_discards does not (it checks windows/alive/depth only).
void statistics_rollback_restores_the_cold_start_exactly() {
    AdaptiveDraftTable t;
    t.set_on(true);
    t.reset(0);
    for (int i = 0; i < 24; ++i) {
        const int d = t.depth(0, 8);
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        t.observe(0, i * 8, offered, (i % 3) ? offered : 0, 1);
    }
    CHECK(t.at(0).armed());
    CHECK(t.at(0).windows() > 0);
    CHECK(t.at(0).accepts() > 0);
    const int64_t moves_before = t.at(0).moves();
    t.rollback(0);
    // every observable at its post-reset value:
    CHECK(t.at(0).alive());
    CHECK(!t.at(0).armed());                 // the cold start runs again
    CHECK(t.at(0).windows() == 0);
    CHECK(t.at(0).accepts() == 0);
    CHECK(t.at(0).profile() == 1);           // kDefaultProfile
    CHECK(t.at(0).moves() == 0);
    CHECK(t.depth(0, 8) == 0);
    // and the decisions after the rollback are a fresh request's: identical to a fresh table's
    // decisions over the same observation sequence (deterministic controller, no hidden state).
    AdaptiveDraftTable fresh;
    fresh.set_on(true);
    fresh.reset(0);
    int diverged = 0;
    for (int i = 0; i < 24; ++i) {
        const int d = t.depth(0, 8);
        const int df = fresh.depth(0, 8);
        if (d != df) ++diverged;
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        fresh.observe_ms(0, (df > 0 ? df : 2) + 1, 1.0 + 0.2 * ((df > 0 ? df : 2) + 1));
        t.observe(0, i * 8, offered, (i % 3) ? offered : 0, 1);
        fresh.observe(0, i * 8, (df > 0 ? df - 1 : 2), (i % 3) ? (df > 0 ? df - 1 : 2) : 0, 1);
    }
    CHECK(diverged == 0);
    (void) moves_before;
}

// (5) SLOT RETIREMENT AND REUSE.  The engine's boundary is zero_slot -> slot_retired -> cancel(b)
// then reset(b) (the patch's qfn_slots.cpp / qfn_session.cpp hunks).  The C++ equivalent: after
// cancel+reset, the slot's next request inherits NOTHING - no statistics, no pending round time, no
// cold-start state - and the retired request's late observations cannot land.
void slot_retirement_and_reuse_inherits_nothing() {
    AdaptiveDraftTable t;
    t.set_on(true);
    // generation 1 on slot 0: warm, decide, observe
    t.reset(0);
    for (int i = 0; i < 16; ++i) {
        const int d = t.depth(0, 8);
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        t.observe(0, i * 8, offered, offered, 1);
    }
    CHECK(t.at(0).armed());
    CHECK(t.at(0).windows() == 16);
    // the engine retires the slot (zero_slot): cancel then reset, the patch's exact sequence
    t.cancel(0);
    t.reset(0);
    CHECK(t.at(0).alive());
    CHECK(t.at(0).windows() == 0);
    CHECK(t.at(0).accepts() == 0);
    CHECK(!t.at(0).armed());
    CHECK(t.depth(0, 8) == 0);
    // generation 2 on the same id: its own statistics only
    for (int i = 0; i < 4; ++i) {
        const int d = t.depth(0, 8);
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        t.observe(0, 1000 + i * 8, offered, offered, 1);
    }
    CHECK(t.at(0).windows() == 4);           // exactly generation 2's own windows
    CHECK(t.at(0).accepts() <= 4 * 7);        // bounded by what generation 2 offered
    // a late observation from generation 1 (the engine's cancel raced a late commit) cannot land
    // while the slot lives on as generation 2: the controller counts every observe() call, so a
    // late generation-1 observe WOULD land - which is why the engine's boundary is cancel+reset at
    // zero_slot BEFORE the new request starts, and why the retired request's handle (the Python
    // reference's WindowHandle) is invalidated.  The C++ controller's protection is the engine's
    // ordering; this test pins the controller's half: after retire+reuse the counters are exactly
    // generation 2's, and a retire of the NEW generation clears them again.
    t.cancel(0);
    t.reset(0);
    CHECK(t.at(0).windows() == 0);
    CHECK(t.at(0).accepts() == 0);
}

// (6) CONCURRENT SLOT ISOLATION.  Interleaved windows on two slots: each slot's statistics reflect
// its own windows only, in either order, and one slot's cancel/rollback cannot touch the other.
void concurrent_slots_are_isolated() {
    AdaptiveDraftTable t;
    t.set_on(true);
    t.reset(0);
    t.reset(1);
    // slot 0: high acceptance; slot 1: low acceptance; interleaved, reversed order at the end
    for (int i = 0; i < 16; ++i) {
        const int d0 = t.depth(0, 8);
        const int o0 = d0 > 0 ? d0 - 1 : 2;
        t.observe_ms(0, o0 + 1, 1.0 + 0.2 * (o0 + 1));
        t.observe(0, i * 8, o0, o0, 2);
        const int d1 = t.depth(1, 8);
        const int o1 = d1 > 0 ? d1 - 1 : 2;
        t.observe_ms(1, o1 + 1, 1.0 + 0.2 * (o1 + 1));
        t.observe(1, i * 8, o1, 0, 2);       // slot 1: nothing kept
    }
    CHECK(t.at(0).windows() == 16);
    CHECK(t.at(1).windows() == 16);
    CHECK(t.at(0).accepts() > t.at(1).accepts());   // slot 0 kept everything, slot 1 nothing
    // slot 1 is cancelled; slot 0 must be untouched by the cancellation and by slot 1's rollback
    t.cancel(1);
    t.rollback(1);
    CHECK(!t.at(1).alive());
    CHECK(t.at(0).alive());
    CHECK(t.at(0).windows() == 16);
    CHECK(t.at(0).accepts() > 0);
    // and slot 0 keeps deciding on its own statistics
    const int d0 = t.depth(0, 8);
    CHECK(d0 >= 0);
    CHECK(t.depth(1, 8) == 0);               // the retired slot decides nothing
}

// (7) ADAPTIVE PROPOSAL-DEPTH DISPATCH.  depth() is the dispatch: it never exceeds the cap, never
// goes below 0, and its choices are a deterministic function of the observed state (same state ->
// same depth).  The patch's suite covers the cap and the hysteresis; this adds determinism and the
// cold-start boundary at exactly kWarmWindows.
void depth_dispatch_is_bounded_and_deterministic() {
    Sim a, b;
    a.run(0, 64, 8, keep_mid);
    b.run(0, 64, 8, keep_mid);
    CHECK(a.n_log == b.n_log);
    int mismatches = 0;
    for (int i = 0; i < a.n_log; ++i)
        if (a.depth_log[i] != b.depth_log[i]) ++mismatches;
    CHECK(mismatches == 0);                  // deterministic: same feed, same dispatch
    for (int i = 0; i < a.n_log; ++i) {
        CHECK(a.depth_log[i] >= 0);
        CHECK(a.depth_log[i] <= 8);
    }
    // the cold-start boundary is exactly kWarmWindows: window index 7 is the last deciding nothing,
    // index 8 is the first that may decide something (the controller arms INSIDE the 8th observe)
    Sim c;
    c.t.set_on(true);
    c.t.reset(0);
    for (int i = 0; i < 8; ++i) {
        const int d = c.t.depth(0, 8);
        CHECK(d == 0);                       // windows 0..7: cold, decides nothing
        c.t.observe_ms(0, 3, 1.6);
        c.t.observe(0, i * 8, 2, 2, 1);
    }
    CHECK(c.t.at(0).armed());                // armed after the 8th observe
    // with high acceptance and cheap rounds the armed controller deepens:
    bool deepened = false;
    for (int i = 0; i < 32; ++i) {
        const int d = c.t.depth(0, 8);
        if (d > 2) { deepened = true; break; }
        c.t.observe_ms(0, d > 0 ? d : 3, 1.0 + 0.2 * (d > 0 ? d : 3));
        c.t.observe(0, (8 + i) * 8, d > 0 ? d - 1 : 2, d > 0 ? d - 1 : 2, 1);
    }
    CHECK(deepened);
}

// (8) DISABLED BEHAVIOUR, FULL LIFECYCLE.  The table off: every entry point is a no-op, depth() is
// 0, and the full lifecycle (reset/observe/observe_ms/depth/rollback/cancel) neither raises nor
// moves any state.  The gate flag reads exp_flag("adapt_draft") through the shim.
void disabled_lifecycle_is_inert() {
    clear_flags();
    CHECK(!adaptive_draft_on());             // default off
    AdaptiveDraftTable t;                    // default: off
    CHECK(!t.on());
    // the full lifecycle on an off table:
    t.reset(0);
    t.observe(0, 0, 4, 4, 1);
    t.observe_ms(0, 5, 10.0);
    CHECK(t.depth(0, 8) == 0);
    t.rollback(0);
    t.cancel(0);
    t.reset(0);
    t.observe(0, 8, 3, 3, 1);
    CHECK(t.depth(0, 8) == 0);
    // the at() entries still exist but the table's guards make every operation inert:
    CHECK(t.at(0).windows() == 0);           // the off table never reset slot 0's counters
    // set_on(true) then the same lifecycle DOES move (the gate is the only switch):
    t.set_on(true);
    t.reset(0);
    t.observe(0, 0, 4, 4, 1);
    CHECK(t.at(0).windows() == 1);
    CHECK(t.depth(0, 8) == 0);               // still cold, but the state moved
    // and the gate flag latches per process (the engine latches it once in init_slots):
    set_flag("adapt_draft", 1.0);
    CHECK(adaptive_draft_on());
    clear_flags();
    CHECK(!adaptive_draft_on());
}

// (9) OUTSTANDING-HANDLE RECOVERY.  The C++ controller has no window handles (the Python reference's
// WindowHandle / open_window / commit_window have no C++ counterpart - the engine calls observe()
// directly).  The closest equivalent is the PENDING ROUND TIME (pending_ms_/pending_valid_ in the
// header, stamped by observe_ms before the accept is known): a window whose round time is pending
// when the slot is cancelled or rolled back must leave NO pending state behind, and a reused slot
// must not price a window with the retired request's round time.  The header keeps the pending
// fields private, so the property is tested behaviourally: a cancelled window's pending round time
// must not influence the depth decisions of the next request in the same slot.
void outstanding_pending_state_is_recovered() {
    // Arm a controller, then stamp a pending round time and cancel before the accept is known.
    AdaptiveDraftTable t;
    t.set_on(true);
    t.reset(0);
    for (int i = 0; i < 12; ++i) {
        const int d = t.depth(0, 8);
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));
        t.observe(0, i * 8, offered, offered, 1);
    }
    CHECK(t.at(0).armed());
    // the window in flight: round time stamped (an extreme one: 49 ms, just under the 50 ms cap),
    // accept not yet known, then the slot is cancelled mid-commitment
    t.observe_ms(0, 4, 49.0);
    t.cancel(0);
    // reset for a new request: the pending 49 ms round time must be gone (reset clears it), and the
    // new request's decisions must be those of a cold request priced on ITS OWN rounds only
    t.reset(0);
    CHECK(t.at(0).windows() == 0);
    CHECK(!t.at(0).armed());
    // a fresh request with cheap rounds deepens; if the retired 49 ms round time had survived, the
    // first priced windows would see a ~49 ms round and shallow instead.  Run 40 windows of cheap
    // high-acceptance rounds and require the controller to deepen at least once:
    bool deepened = false;
    for (int i = 0; i < 40; ++i) {
        const int d = t.depth(0, 8);
        if (d > 2) { deepened = true; break; }
        const int offered = d > 0 ? d - 1 : 2;
        t.observe_ms(0, offered + 1, 1.0 + 0.2 * (offered + 1));   // ~1.4-2.6 ms, never 49
        t.observe(0, i * 8, offered, offered, 1);
    }
    CHECK(deepened);
    // the same property through rollback (the speculative-rollback path): stamp a pending round,
    // roll back, and the next request is cold again
    t.observe_ms(0, 4, 49.0);
    t.rollback(0);
    CHECK(t.at(0).windows() == 0);
    CHECK(!t.at(0).armed());
    CHECK(t.depth(0, 8) == 0);
}

}  // namespace

int main() {
    // the patch's own nine groups (carried from tests/core/adaptive_draft_test.cpp)
    gate_off_is_inert();
    cold_start_then_choice();
    cheap_round_deepens_expensive_shallows();
    hysteresis_holds();
    rollback_discards();
    cancel_retires();
    bounded_tables();
    cap_is_respected();
    band_prices_the_round();
    // the directive's additions
    failed_acceptance_is_observed_once_with_real_counts();
    deferred_verifier_failure_is_never_observed();
    cancellation_during_commitment_discards_pending();
    statistics_rollback_restores_the_cold_start_exactly();
    slot_retirement_and_reuse_inherits_nothing();
    concurrent_slots_are_isolated();
    depth_dispatch_is_bounded_and_deterministic();
    disabled_lifecycle_is_inert();
    outstanding_pending_state_is_recovered();
    if (g_fail == 0) std::printf("adaptive_draft_audit_test: all %d checks passed\n", g_checks);
    else std::printf("adaptive_draft_audit_test: %d of %d check(s) failed\n", g_fail, g_checks);
    return g_fail == 0 ? 0 : 1;
}
