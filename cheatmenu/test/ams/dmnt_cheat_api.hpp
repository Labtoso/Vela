#pragma once
#include <stratosphere.hpp>
namespace ams::dmnt::cheat::impl {
    Result ReadCheatProcessMemoryUnsafe(u64 address, void *out, size_t size);
    Result WriteCheatProcessMemoryUnsafe(u64 address, void *data, size_t size);
    Result PauseCheatProcessUnsafe();
    Result ResumeCheatProcessUnsafe();
}
