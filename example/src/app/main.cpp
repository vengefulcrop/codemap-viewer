// @map: Starts the program, opens the log and prints a greeting.
#include "../core/log.h"
int main()
{
    core::InitLog();
    core::LogLine("hello");
    return 0;
}
