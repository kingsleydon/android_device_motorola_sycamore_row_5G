// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <optional>

namespace mm8013 {
// Driver layout: enable * 100000 + restart percentage * 1000 + stop percentage.
constexpr int kEnable = 100000;
constexpr int kDisabled = 95100;

struct Range {
    int min;
    int max;
};

constexpr std::optional<int> encode(Range range) {
    if (range.max == 100 && range.min == 0) return kDisabled;
    if (range.min < 0 || range.min >= range.max || range.max >= 100) return {};
    return kEnable + range.min * 1000 + range.max;
}

constexpr std::optional<Range> decode(int value) {
    if (value < 0 || value >= 2 * kEnable) return {};
    if (value < kEnable) return Range{0, 100};
    Range range{value / 1000 % 100, value % 1000};
    if (range.max > 100 || range.min >= range.max) return {};
    return range;
}
}  // namespace mm8013
