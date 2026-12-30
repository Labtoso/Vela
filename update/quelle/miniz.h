// Only the unpacker of miniz is used.
#pragma once
#define NDEBUG
#define MINIZ_NO_STDIO
#define MINIZ_NO_TIME
#define MINIZ_NO_MALLOC
#define MINIZ_USE_UNALIGNED_LOADS_AND_STORES 0
#define MINIZ_LITTLE_ENDIAN 1
#define MINIZ_HAS_64BIT_REGISTERS 0
#include "miniz_common.h"
#include "miniz_tinfl.h"
