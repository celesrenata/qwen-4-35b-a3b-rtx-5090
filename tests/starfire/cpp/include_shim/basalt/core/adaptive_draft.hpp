// tests/starfire/cpp/include_shim/basalt/core/adaptive_draft.hpp - the AUDIT-ONLY forwarding header.
// The production candidate lives at include/basalt/core/adaptive_draft.hpp and is delivered in this
// repository only as the patch hunk; tests/starfire/cpp/extract_adaptive_draft.sh extracts it
// byte-faithfully to tests/starfire/cpp/extracted/adaptive_draft.hpp (flat, no basalt/core/ prefix).
// This shim re-exports the extracted file under its engine path so the audit test can write the
// include exactly as the engine would, without relocating the audit artifact.  It contains no
// logic: the extracted bytes are the file under test.
#pragma once

#include "../../../extracted/adaptive_draft.hpp"
