// Nachbildung der wenigen Systemteile, die kern.hpp braucht, für Prüfungen am Rechner.
#pragma once
#include <chrono>
#include <cstddef>
#include <cstdint>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32; typedef uint64_t u64; typedef int8_t s8; typedef int32_t s32; typedef int64_t s64;
typedef u32 Result;
#define R_SUCCEEDED(r) ((r) == 0)
#define R_FAILED(r) ((r) != 0)
struct Service {}; struct Event {};
enum { Perm_R = 1, Perm_W = 2, Perm_X = 4, Perm_Rw = 3 };
enum { MemType_CodeMutable = 4, MemType_Heap = 5, MemType_ModuleCodeMutable = 9 };
struct MemoryInfo { u64 addr, size; u32 type, attr, perm; };
inline u64 armGetSystemTick() { return std::chrono::steady_clock::now().time_since_epoch().count(); }
inline u64 armNsToTicks(u64 ns) { return ns; }
