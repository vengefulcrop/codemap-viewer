// @map: Writes short messages to a log file, so you can see what the program did.
#pragma once
namespace core
{
/// Write one line to the log.
void LogLine(const char* text);
void InitLog();
}
