// agent:claude - log.cpp
#include "log.h"
#include <cstdio>
namespace core
{
void InitLog() {}
void LogLine(const char* text) { std::puts(text); }
}
