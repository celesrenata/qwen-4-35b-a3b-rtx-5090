#pragma once
#include "basalt/core/draft_cum.hpp"
namespace basalt::core {
inline int df16_window(const float* p, int n, int cap, float threshold) {
    float joint = 1.f;
    int t = 1;
    while (t < cap && t <= n) {
        joint *= draft_cum_acc(DraftCumTable::Dflash2, p[t-1]);
        if (!(joint >= .7f * threshold)) break;
        ++t;
    }
    return t;
}

struct Df16Budget {
    int width[16] = {};
    float joint[16][8];
    bool add(int i, int t, const float* p) {
        if (i < 0 || i >= 16 || t < 1 || t > 8) return false;
        width[i] = t;
        joint[i][0] = 1.f;
        for (int j = 1; j < t; ++j) {
            if (!(p[j-1] >= 0.f && p[j-1] <= 1.f)) return false;
            joint[i][j] = joint[i][j-1] * draft_cum_acc(DraftCumTable::Dflash2, p[j-1]);
        }
        return true;
    }
    bool trim(int excess) {
        for (; excess > 0; --excess) {
            int pick = -1;
            float least = 2.f;
            for (int i = 0; i < 16; ++i) {
                if (width[i] <= 1) continue;
                const float tail = joint[i][width[i]-1];
                if (tail < least || (tail == least && pick >= 0 && width[i] >= width[pick])) {
                    pick = i;
                    least = tail;
                }
            }
            if (pick < 0) return false;
            --width[pick];
        }
        return true;
    }
};
}
