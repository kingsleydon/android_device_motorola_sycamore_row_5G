// SPDX-License-Identifier: Apache-2.0
#include <aidl/vendor/lineage/touch/BnStylusMode.h>
#include <android-base/file.h>
#include <android-base/strings.h>

#include "Service.h"

using ndk::ScopedAStatus;

namespace {
constexpr char kPen[] = "/proc/support_pen";

class Touch final : public aidl::vendor::lineage::touch::BnStylusMode {
    ScopedAStatus getEnabled(bool* enabled) override {
        std::string value;
        if (!android::base::ReadFileToString(kPen, &value)) {
            return ScopedAStatus::fromExceptionCode(EX_ILLEGAL_STATE);
        }
        value = android::base::Trim(value);
        if (value != "0" && value != "1") return ScopedAStatus::fromExceptionCode(EX_ILLEGAL_STATE);
        *enabled = value == "1";
        return ScopedAStatus::ok();
    }

    ScopedAStatus setEnabled(bool enabled) override {
        bool current;
        if (getEnabled(&current).isOk() && current == enabled) return ScopedAStatus::ok();
        if (!android::base::WriteStringToFile(enabled ? "1" : "0", kPen) ||
            !getEnabled(&current).isOk() || current != enabled) {
            return ScopedAStatus::fromServiceSpecificError(STATUS_UNKNOWN_ERROR);
        }
        return ScopedAStatus::ok();
    }
};
}  // namespace

int main() {
    return serve<Touch>();
}
