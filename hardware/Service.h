// SPDX-License-Identifier: Apache-2.0
#pragma once

#include <android/binder_manager.h>
#include <android/binder_process.h>
#include <android-base/logging.h>
#include <string>

// Serialize driver updates including their readback on one binder thread.
template <class Service>
int serve() {
    ABinderProcess_setThreadPoolMaxThreadCount(0);
    auto service = ndk::SharedRefBase::make<Service>();
    const std::string name = std::string(Service::descriptor) + "/default";
    CHECK_EQ(AServiceManager_addService(service->asBinder().get(), name.c_str()), STATUS_OK);
    ABinderProcess_joinThreadPool();
    return EXIT_FAILURE;
}
