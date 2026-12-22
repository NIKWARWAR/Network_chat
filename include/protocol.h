#pragma once
#include <optional>
#include <string>

struct Packet {
    std::string type;
    std::string sender_id;
    std::string nickname;
    std::string payload;
};

namespace protocol {
    constexpr int port = 49500;
    constexpr int max_size = 8192;

    bool valid_id(const std::string& sender_id);
    bool valid_name(const std::string& nickname);
    std::string encode(const Packet& packet);
    // TCP-строка передаётся сюда уже без завершающего перевода строки.
    std::optional<Packet> parse(const std::string& line);
}
