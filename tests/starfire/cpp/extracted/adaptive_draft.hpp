// include/basalt/core/adaptive_draft.hpp - the STARFIRE adaptive drafting controller, engine-side.
//
// The draft-length rules (draft_cum.hpp) price one window by the drafter's own probabilities.  This controller picks
// the next window's depth from what the engine itself measured: the round's ms (wall clock between the drafter's own
// starts, as qfn_solo's rule timer measures it - never a device synchronize), the slots running together (how many
// windows share a round) and the position in the request (a long context reads more per token).  It moves between a
// few fixed depth profiles - the ceiling a window may take, from 1 (no drafts) to the drafter's cap - by expected
// tokens per ms, and a move must beat the incumbent by a margin and wait out a dwell, so one noisy window cannot move
// it every round.  The first windows of a request (the cold start) run the middle profile while the measurements warm.
//
// Everything here runs on the serve thread, host-only, between the verifier's commit and the drafter's launch: no CUDA
// call, no stream, no event, no synchronization.  It only changes what is proposed: acceptance and outputs stay exact.
//
// Default off: nothing is read or decided until adaptive_draft_on() sees --exp adapt_draft=1.
//
// Cancellation and speculative rollback are explicit: rollback(slot) discards the request's history and the round time
// of the window in flight (an aborted generation, a preempted slot), cancel(slot) retires the slot entirely, and
// reset(slot) starts a new request in it.
#pragma once

#include "basalt/core/diag.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace basalt::core {

/// Bounded per-slot tables: slots at or beyond this index are ignored (the engine's own slot tables hold 64).
inline constexpr int kAdaptiveDraftMaxSlots = 64;
/// The most draft depths a request's survival is kept for.
inline constexpr int kAdaptiveDraftMaxDepth = 16;
/// The depth profiles: the ceiling a window may take, 1..kProfiles rows (1 = no drafts).
inline constexpr int kAdaptiveProfiles = 4;

/// The gate.  Default off; --exp adapt_draft=V (V != 0) turns it on for the process (latched at init).
inline bool adaptive_draft_on() { return exp_flag("adapt_draft", 0.0) != 0.0; }

/// One request stream's state.  Fixed size, no allocation, ~700 bytes a slot.  All entry points no-op when the slot
/// index is out of bounds or the request was cancelled, so a slot beyond the tables can never be touched.
class AdaptiveDraft {
public:
    /// A new request in this slot: every counter, the survival prior and the pending round time start over.
    void reset(int slot) {
        if (!known(slot)) return;
        slot_ = slot;
        alive_ = true;
        windows_ = 0;
        accepts_ = 0;
        for (int j = 0; j < kAdaptiveDraftMaxDepth; ++j) { surv_num_[j] = 0.0; surv_den_[j] = 0.0; }
        pending_valid_ = false;
        pending_ms_ = 0.0;
        pending_T_ = 0;
        pending_slots_ = 0;
        pending_pos_ = 0;
        profile_ = kDefaultProfile;
        armed_ = false;   // the cold start runs again: no depth is decided until kWarmWindows windows are measured
        changes_ = 0;
        last_change_ = -1;
        band_ = 0;
        slots_ = 0;
        for (int k = 0; k < kCells; ++k) { ms_sum_[k] = ms_n_[k] = rows_sum_[k] = rows_n_[k] = 0.0; warm_[k] = 0; }
    }

    /// Speculative rollback or cancellation of the request in flight: its measured history and the round time of the
    /// window in flight are discarded and the request starts over.  Idempotent.
    void rollback() {
        if (!alive_) return;
        reset(slot_);
    }
    /// The request left this slot for good: nothing of it remains.
    void cancel() {
        if (!known(slot_)) return;
        alive_ = false;
        pending_valid_ = false;
    }

    bool alive() const { return alive_; }
    bool armed() const { return armed_; }
    int profile() const { return profile_; }
    int64_t moves() const { return changes_; }
    int64_t windows() const { return windows_; }
    int64_t accepts() const { return accepts_; }

    /// The round's elapsed ms, from the drafter's own clock (the call site's wall clock around draft_begin), when the
    /// round is priced (the second round at a size, as DraftRuleAdapt skips graph capture).
    void observe_ms(int T, double ms) {
        if (!alive_ || !armed_) return;
        if (T < 1 || T > kAdaptiveProfiles || !(ms > 0.0) || ms >= 50.0) return;   // >= 50: not a round's worth
        const int sb = slots_ < 1 ? 1 : slots_ > 8 ? 8 : slots_;
        const int k = (sb - 1) * kProfileCells + (T - 1);
        if (warm_[k] < 1) { ++warm_[k]; return; }
        constexpr double kDecay = 0.995, kA = 0.1;
        for (int i = 0; i < kCells; ++i) ms_n_[i] *= kDecay;   // sizes not taken lately weigh less
        ms_sum_[k] = ms_n_[k] < 0.5 ? ms : (1.0 - kA) * ms_sum_[k] + kA * ms;
        ms_n_[k] += 1.0;
        rows_sum_[k] += T;
        rows_n_[k] += 1.0;
    }

    /// One verified window: `n` drafts offered, `kept` accepted (the target's token follows them), `pos` the window's
    /// first position, `slots` the round's running slots.
    void observe(int pos, int n, int kept, int slots) {
        if (!alive_) return;
        slots_ = slots;
        band_ = pos < 0 ? 0 : (int) std::min<int64_t>(pos / 4096, 3);   // the position's coarse band (0..3)
        constexpr double kDecay = 0.97;
        for (int j = 0; j < kAdaptiveDraftMaxDepth; ++j) { surv_num_[j] *= kDecay; surv_den_[j] *= kDecay; }
        windows_ += 1;
        if (!armed_ && windows_ >= kWarmWindows) armed_ = true;   // the cold start is over
        if (n > 0) {
            accepts_ += kept;
            const int tested = n < kept + 1 ? n : kept + 1;
            for (int j = 0; j < tested && j < kAdaptiveDraftMaxDepth; ++j) {
                surv_den_[j] += 1.0;
                surv_num_[j] += j < kept ? 1.0 : 0.0;
            }
        }
    }

    /// The next window's depth (rows), or 0 when the existing rules decide (the gate off, the request cold, or the
    /// slot retired).  The caller min()s it with the draft-length rule's own keep, so only the ceiling moves.
    /// `cap` is the drafter's ceiling for this model (the MTP or block chain's most rows).
    int depth(int cap) const {
        if (!alive_ || !armed_ || !known(slot_)) return 0;
        if (cap < 1) return 0;
        int want = profile_;
        double best = value_per_ms(1 + want, cap);
        for (int p = 0; p < kAdaptiveProfiles; ++p) {
            if (p == want || 1 + p > cap) continue;
            const double v = value_per_ms(1 + p, cap);
            if (v > best) { best = v; want = p; }
        }
        // hysteresis: a move must beat the incumbent by the margin and wait out the dwell since the last one
        if (want != profile_) {
            const double keep = value_per_ms(1 + profile_, cap);
            if (best < keep * (1.0 + kMoveMargin)) return std::min(1 + profile_, cap);
            if (windows_ - last_change_ < kDwellWindows) return std::min(1 + profile_, cap);
        }
        return std::min(1 + want, cap);
    }

    static constexpr int kWarmWindows = 8;   ///< the cold start: windows before the first move may happen

private:
    static constexpr int kDefaultProfile = 1;   ///< the middle: depth 2 rows while the measurements warm
    static constexpr double kMoveMargin = 0.08;   ///< tokens-per-ms a move must beat the incumbent by
    static constexpr int kDwellWindows = 4;     ///< windows between moves
    static constexpr int kProfileCells = 4;     ///< one timing cell per profile size
    static constexpr int kCells = 8 * kProfileCells;   ///< (slots 1..8) x (profiles)

    /// Expected tokens per ms of a window of `rows` rows: the survival chain over its drafts, over the round's
    /// measured cost at this concurrency and size (interpolated across the sizes and cells seen).
    double value_per_ms(int rows, int cap) const {
        if (rows < 1 || rows > cap) return 0.0;
        double c = 1.0, e = 1.0;
        for (int j = 0; j < rows - 1 && j < kAdaptiveDraftMaxDepth; ++j) { c *= survival(j); e += c; }
        const double ms = round_ms(rows);
        return ms > 0.0 ? e / ms : 0.0;
    }

    /// The Beta(1.5, 1)-pooled survival of draft j (a deeper depth with no own evidence leans on the first draft's).
    double survival(int j) const {
        const double p0 = (surv_num_[0] + 1.5) / (surv_den_[0] + 1.5);
        if (j == 0) return surv_den_[0] + surv_num_[0] < 1.0 ? 0.6 : p0;
        return surv_den_[j] + surv_num_[j] < 1.0 ? p0 : (surv_num_[j] + 1.0) / (surv_den_[j] + 1.0);
    }

    /// The round's ms at `rows` rows, this concurrency and band: an EMA per profile size, read through a weighted
    /// line over the sizes the cell has seen (DraftRuleAdapt::cost's shape, per cell).
    double round_ms(int rows) const {
        const int sb = slots_ < 1 ? 1 : slots_ > 8 ? 8 : slots_;
        // The position's coarse band (observe() clamps band_ to 0..3) prices the round: a long context reads more per
        // token, so the same rows cost more deep in a request.  The cell above is keyed by concurrency and profile
        // size; the band tilts its cost by the measured slope of that cell.
        const double band = band_ < 0 ? 0.0 : band_ > 3 ? 3.0 : (double) band_;
        double sw = 0.0, sx = 0.0, sy = 0.0, sxx = 0.0, sxy = 0.0;
        for (int p = 0; p < kAdaptiveProfiles; ++p) {
            const int k = (sb - 1) * kProfileCells + p;
            if (ms_n_[k] < 0.5) continue;
            const int cell_rows = rows_n_[k] > 0.0 ? (int) (rows_sum_[k] / rows_n_[k]) : 1 + p;
            const double w = ms_n_[k] < 16.0 ? ms_n_[k] : 16.0;
            sw += w; sx += w * cell_rows; sy += w * (ms_sum_[k] / ms_n_[k]);
            sxx += w * cell_rows * cell_rows; sxy += w * cell_rows * (ms_sum_[k] / ms_n_[k]);
        }
        if (sw <= 0.0) return (1.0 + 0.17 * (rows - 1)) * (1.0 + 0.05 * band);   // the shape of a resident window before any round
        const double mx = sx / sw, my = sy / sw, vx = sxx / sw - mx * mx;
        const double b = vx > 0.05 ? (sxy / sw - mx * my) / vx : 0.17 * my / (1.0 + 0.17 * (mx - 1.0));
        const double slope = b > 0.02 * my ? b : 0.02 * my;
        // the band tilts the cost of the same rows: +5% per band step off band 0, on the cell's own slope
        const double c = (my + slope * ((double) rows - mx)) * (1.0 + 0.05 * band);
        return c > 0.05 * my ? c : 0.05 * my;
    }

    static constexpr bool known(int slot) { return slot >= 0 && slot < kAdaptiveDraftMaxSlots; }

    int slot_ = -1;
    bool alive_ = false;
    bool armed_ = false;   ///< the cold start is over
    int64_t windows_ = 0, accepts_ = 0, changes_ = 0, last_change_ = -1;
    double surv_num_[kAdaptiveDraftMaxDepth] = {}, surv_den_[kAdaptiveDraftMaxDepth] = {};
    double pending_ms_ = 0.0;
    int pending_T_ = 0;
    int pending_slots_ = 0;
    int64_t pending_pos_ = 0;
    bool pending_valid_ = false;
    int profile_ = kDefaultProfile;
    int band_ = 0;
    int slots_ = 0;
    // per (slots 1..8, profile 1..4): the round ms's EMA, its weight, the rows seen (for the line's x)
    double ms_sum_[kCells] = {}, ms_n_[kCells] = {}, rows_sum_[kCells] = {}, rows_n_[kCells] = {};
    int warm_[kCells] = {};
};

/// The engine's table of slot states (one per QfnEngine, sized by the slot index): a slot outside the bound is
/// ignored by every entry, so a batch larger than kAdaptiveDraftMaxSlots is simply not governed.
class AdaptiveDraftTable {
public:
    bool on() const { return on_; }
    void set_on(bool on) { on_ = on; }

    AdaptiveDraft& at(int slot) { return slots_[in(slot) ? slot : 0]; }
    const AdaptiveDraft& at(int slot) const { return slots_[in(slot) ? slot : 0]; }
    static bool in(int slot) { return slot >= 0 && slot < kAdaptiveDraftMaxSlots; }

    /// A request starts (or restarts) in the slot.
    void reset(int slot) { if (in(slot)) at(slot).reset(slot); }
    /// The request in flight was rolled back (a cancelled generation, a preempted slot): its state is discarded.
    void rollback(int slot) { if (in(slot)) at(slot).rollback(); }
    /// The request left the slot for good.
    void cancel(int slot) { if (in(slot)) at(slot).cancel(); }

    /// The next window's depth for the slot (0: the existing rules decide), capped by the drafter's own ceiling.
    int depth(int slot, int cap) const { return on_ && in(slot) ? at(slot).depth(cap) : 0; }
    void observe(int slot, int pos, int n, int kept, int slots) {
        if (on_ && in(slot)) at(slot).observe(pos, n, kept, slots);
    }
    void observe_ms(int slot, int T, double ms) {
        if (on_ && in(slot)) at(slot).observe_ms(T, ms);
    }

private:
    bool on_ = false;
    AdaptiveDraft slots_[kAdaptiveDraftMaxSlots];
};

}  // namespace basalt::core