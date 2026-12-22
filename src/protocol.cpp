#include "protocol.h"
#include <sstream>

namespace {
bool printable(const std::string& value) {
    for (std::size_t i = 0; i < value.size(); ++i) {
        unsigned char symbol = value.at(i);
        if (symbol < 32 || symbol == 127) {
            return false;
        }
    }
    return true;
}

bool valid_packet(const Packet& packet) {
    if (!protocol::valid_id(packet.sender_id) || !protocol::valid_name(packet.nickname)) {
        return false;
    }
    if (packet.type == "MSG") {
        return !packet.payload.empty() && printable(packet.payload);
    }
    return (packet.type == "HELLO" || packet.type == "BYE" || packet.type == "ACK")
        && packet.payload.empty();
}
}

bool protocol::valid_id(const std::string& sender_id) {
    // После основного номера разрешён числовой суффикс для локального теста.
    std::size_t separator = sender_id.find('_');
    if (separator < 4 || sender_id.size() < 4 || separator == sender_id.size() - 1) {
        return false;
    }
    for (std::size_t i = 0; i < sender_id.size(); ++i) {
        char symbol = sender_id.at(i);
        if (i != separator && (symbol < '0' || symbol > '9')) {
            return false;
        }
    }
    return true;
}

bool protocol::valid_name(const std::string& nickname) {
    return nickname.find_first_not_of(' ') != std::string::npos
        && nickname.find('|') == std::string::npos && printable(nickname);
}

std::string protocol::encode(const Packet& packet) {
    if (!valid_packet(packet)) {
        return {};
    }
    std::string line = "ITTOP|1|" + packet.type + "|" + packet.sender_id
                     + "|" + packet.nickname + "|" + packet.payload;
    if (line.size() > max_size) {
        return {};
    }
    if (packet.type == "MSG" || packet.type == "ACK") {
        line += '\n';
    }
    return line;
}

std::optional<Packet> protocol::parse(const std::string& line) {
    if (line.size() > max_size || !printable(line)) {
        return std::nullopt;
    }
    std::istringstream input(line);
    std::string signature;
    std::string version;
    Packet packet;
    std::getline(input, signature, '|');
    std::getline(input, version, '|');
    std::getline(input, packet.type, '|');
    std::getline(input, packet.sender_id, '|');
    std::getline(input, packet.nickname, '|');
    // Если закончились данные, разделителя после ника не было.
    if (input.eof() || signature != "ITTOP" || version != "1") {
        return std::nullopt;
    }
    std::getline(input, packet.payload);
    if (!valid_packet(packet)) {
        return std::nullopt;
    }
    return packet;
}
