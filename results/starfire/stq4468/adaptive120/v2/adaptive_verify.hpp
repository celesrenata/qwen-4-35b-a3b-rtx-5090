#pragma once
#include "basalt/spec/draft_policy.hpp"
#include <cstdlib>
#include <cstring>

namespace basalt::program::serve::adaptive_verify {
// Opt in only for greedy eight-row neural drafts with a 16-row lookup arena.
// WideCopy is request-local, reset at admission and copied on solo-to-slot handoff.
// Sampled and constrained traffic retains its existing policy.
inline bool enabled(int neural, int capacity) {
    static const bool on = [] {
        const char* value = std::getenv("STARFIRE_ADAPTIVE_VERIFY");
        return value && std::strcmp(value,"1")==0;
    }();
    return on && neural==8 && capacity==16;
}
inline int limit(const spec::WideCopy& state) {
    return state.cap(8,16,0);
}
inline void observe(spec::WideCopy& state, bool lookup, int rows, int accepted) {
    // A perfect neural block can unlock lookup in a busy slot. A short
    // proposal or an imperfect neural block immediately removes the bonus.
    state = {};
    if ((lookup || (rows==8 && accepted==7)) && rows>=8 && rows<=16 && accepted<rows && accepted>=0 &&
        100*accepted >= 85*(rows-1))
        state.observe(8,16,true,0,rows,accepted);
}
}
