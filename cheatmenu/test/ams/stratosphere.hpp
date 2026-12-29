// Gerade so viel vom Drumherum, dass sich die Cheat-Engine von Atmosphère am Rechner übersetzen lässt.
#pragma once
#include <bit>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <memory>
#include <switch.h>
#define R_DISCARD(x) ((void)(x))
#define AMS_UNUSED(...) ((void)0)
#define R_ABORT_UNLESS(x) do { if (x) { std::fprintf(stderr, "Atmosphère bricht ab: %s\n", #x); std::abort(); } } while (0)
template <typename F> struct AtEnd { F f; ~AtEnd() { f(); } };
struct AtEndMaker { template <typename F> AtEnd<F> operator+(F f) { return {f}; } };
#define JOIN2(a, b) a##b
#define JOIN(a, b) JOIN2(a, b)
#define ON_SCOPE_EXIT auto JOIN(atEnd, __LINE__) = AtEndMaker() + [&]()
namespace ams {
    using ::Result;
    namespace util { inline int SNPrintf(char *out, size_t n, const char *f, ...) { va_list a; va_start(a, f); const int r = vsnprintf(out, n, f, a); va_end(a); return r; }
                     inline int VSNPrintf(char *out, size_t n, const char *f, va_list a) { return vsnprintf(out, n, f, a); } }
    namespace fs {
        struct FileHandle {}; enum { OpenMode_Write = 1, OpenMode_AllowAppend = 2 }; constexpr size_t EntryNameLengthMax = 0x300; struct WriteOption { static constexpr int Flush = 0; };
        inline Result EnsureDirectory(const char *) { return 1; } inline Result OpenFile(FileHandle *, const char *, int) { return 1; } inline void CloseFile(FileHandle) {}
        inline Result GetFileSize(s64 *, FileHandle) { return 1; } inline Result WriteFile(FileHandle, s64, const void *, size_t, int) { return 1; }
    }
    namespace hid { Result GetKeysHeld(u64 *out); }
    namespace dmnt::cheat {
        inline Result ResultVirtualMachineInvalidConditionDepth() { return 1; }
        struct Extents { u64 base, size; };
        struct CheatProcessMetadata { u64 process_id, program_id; Extents main_nso_extents, heap_extents, alias_extents, aslr_extents; u8 main_nso_module_id[0x20]; };
        struct CheatDefinition { char readable_name[0x40]; u32 num_opcodes; u32 opcodes[0x100]; };
        struct CheatEntry { bool enabled; u32 cheat_id; CheatDefinition definition; };
    }
}
