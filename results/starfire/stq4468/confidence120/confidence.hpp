#pragma once
#include <cstdlib>
#include <string_view>

namespace starfire_confidence {
enum class Rule { original, joint, point };
inline Rule rule() {
    static const auto selected = [] {
        const char* name = std::getenv("STARFIRE_STOP");
        if (name && std::string_view(name) == "joint") return Rule::joint;
        if (name && std::string_view(name) == "point") return Rule::point;
        return Rule::original;
    }();
    return selected;
}

// Return a prefix of an already selected neural window. Row zero is the anchor.
inline int rows(Rule mode, const float* probabilities, int width) {
    if (mode == Rule::original || width <= 1 || width > 8) return width;
    double joint = 1;
    for (int i = 0; i < width-1; ++i) {
        const float p = probabilities[i];
        if (!(p >= 0 && p <= 1)) return width;
        joint *= p;
        if (mode == Rule::joint ? joint < 0.45f : (i >= 2 && p < 0.60f)) return i+1;
    }
    return width;
}
}
