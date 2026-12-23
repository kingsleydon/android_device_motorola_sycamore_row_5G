// SPDX-License-Identifier: Apache-2.0
#include <aidl/vendor/lineage/health/BnChargingControl.h>
#include <aidl/vendor/lineage/health/ChargingControlSupportedMode.h>
#include <android-base/file.h>
#include <android-base/parseint.h>
#include <android-base/strings.h>

#include "Limit.h"
#include "Service.h"

using namespace aidl::vendor::lineage::health;
using ndk::ScopedAStatus;

namespace {
constexpr char kBattery[] = "/sys/class/power_supply/battery/";
const std::string kLimit = std::string(kBattery) + "protection_setting";

std::optional<int> readValue(const std::string& node) {
    std::string text;
    int value;
    if (!android::base::ReadFileToString(node, &text) ||
        !android::base::ParseInt(android::base::Trim(text), &value, 0, 199999)) return {};
    return value;
}

bool driverAvailable() {
    // Respect the independent persistent OEM policies, which may override our limit.
    for (const char* node : {"bypass_setting", "protection_setting_eu"}) {
        auto value = readValue(std::string(kBattery) + node);
        if (!value || *value >= mm8013::kEnable) return false;
    }
    return true;
}

class Health final : public BnChargingControl {
    ScopedAStatus getSupportedMode(int32_t* mode) override {
        auto raw = readValue(kLimit);
        *mode = raw && mm8013::decode(*raw) && driverAvailable()
                ? static_cast<int32_t>(ChargingControlSupportedMode::LIMIT) : 0;
        return ScopedAStatus::ok();
    }

    ScopedAStatus getChargingLimit(ChargingLimitInfo* result) override {
        auto value = readValue(kLimit);
        auto range = mm8013::decode(value.value_or(-1));
        if (!range || !driverAvailable()) return ScopedAStatus::fromExceptionCode(EX_ILLEGAL_STATE);
        result->min = range->min;
        result->max = range->max;
        return ScopedAStatus::ok();
    }

    ScopedAStatus setChargingLimit(const ChargingLimitInfo& limit) override {
        // Match the range of the LineageParts charge limit slider.
        if (limit.max < 70) return ScopedAStatus::fromExceptionCode(EX_ILLEGAL_ARGUMENT);
        auto target = mm8013::encode({limit.min, limit.max});
        if (!target) return ScopedAStatus::fromExceptionCode(EX_ILLEGAL_ARGUMENT);
        auto before = readValue(kLimit);
        if (!before || !mm8013::decode(*before) || !driverAvailable()) {
            return ScopedAStatus::fromExceptionCode(EX_ILLEGAL_STATE);
        }
        // This register is nonvolatile. Avoid repeated writes on battery broadcasts.
        if (*before == *target || (*before < mm8013::kEnable && limit.max == 100)) {
            return ScopedAStatus::ok();
        }
        if (!android::base::WriteStringToFile(std::to_string(*target), kLimit) ||
            readValue(kLimit) != target) {
            return ScopedAStatus::fromServiceSpecificError(STATUS_UNKNOWN_ERROR);
        }
        return ScopedAStatus::ok();
    }

    ScopedAStatus getChargingEnabled(bool*) override { return unsupported(); }
    ScopedAStatus setChargingEnabled(bool) override { return unsupported(); }
    ScopedAStatus getChargingDeadline(int64_t*) override { return unsupported(); }
    ScopedAStatus setChargingDeadline(int64_t) override { return unsupported(); }
    static ScopedAStatus unsupported() {
        return ScopedAStatus::fromExceptionCode(EX_UNSUPPORTED_OPERATION);
    }
};
}  // namespace

int main() {
    return serve<Health>();
}
