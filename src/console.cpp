#include <cstdlib>
#include "console.h"
#include <iostream>
#include <mutex>

void print_line(const std::string& text) {
    static std::mutex console_mutex;
    std::lock_guard<std::mutex> lock(console_mutex);
    std::cout << text << std::endl;
}

bool web_mode() {
    return std::getenv("RADAR_WEB") != nullptr;
}
