// tests/starfire/cpp/diag_shim/basalt/core/diag.hpp - the AUDIT-ONLY minimal shim for the engine's
// basalt/core/diag.hpp, needed because the real diag.hpp does not exist anywhere in this repository
// snapshot (find -name diag.hpp -> nothing; the nested engine tree work/starfire/basalt is absent, and
// the patch's base a8c99e0 is not in this tree).  The controller header
// include/basalt/core/adaptive_draft.hpp includes exactly one engine header:
//
//     #include "basalt/core/diag.hpp"
//
// and uses from it exactly one symbol: exp_flag(name, default), read as
//
//     inline bool adaptive_draft_on() { return exp_flag("adapt_draft", 0.0) != 0.0; }
//
// The shim therefore provides a process-global flag table with the same call shape, so the gate's
// semantics (off unless --exp adapt_draft != 0, latched per process) can be tested directly.  THIS
// SHIM IS NOT THE ENGINE'S diag.hpp: it implements no environment-variable parsing (the engine's real
// exp_flag reads the process's --exp arguments, which no engine runs here), and no behaviour of the
// controller depends on the difference - adaptive_draft.hpp's only contact with diag.hpp is the one
// exp_flag call.  The shim lives under tests/starfire/cpp/diag_shim/ so it can never be mistaken for,
// or shadow, a real engine header; the audit build puts it on the include path AFTER the extraction
// directory and nothing else.
#pragma once

#include <cstdint>
#include <string>
#include <unordered_map>

namespace basalt::core {

/// The audit shim's stand-in for the engine's experimental-flag table: name -> value.  Tests set flags
/// with set_flag() (the engine sets them from --exp on the command line); default_flag() answers the
/// default when a flag was never set.
inline std::unordered_map<std::string, double>& exp_flag_table() {
    static std::unordered_map<std::string, double> table;
    return table;
}

/// Set a flag the way the engine's --exp parser would (name, value).  Returns nothing; the table is
/// process-global and every AdaptiveDraftTable/gate reader sees it.
inline void set_flag(const std::string& name, double value) { exp_flag_table()[name] = value; }

/// Clear every flag (test isolation between cases).
inline void clear_flags() { exp_flag_table().clear(); }

/// The engine's exp_flag shape: the flag's value, or `def` when unset.  The controller's gate reads
/// exp_flag("adapt_draft", 0.0) != 0.0, so an unset or zero flag is "off" and any nonzero value "on".
inline double exp_flag(const std::string& name, double def) {
    auto it = exp_flag_table().find(name);
    return it == exp_flag_table().end() ? def : it->second;
}

}  // namespace basalt::core
