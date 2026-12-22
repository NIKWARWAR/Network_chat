#pragma once
#include <optional>
#include <string>
#include <chrono>
#include <map>
#include <mutex>
#include <vector>

using Clock = std::chrono::steady_clock;

struct Peer {
    std::string sender_id;
    std::string nickname;
    std::string ip;
    Clock::time_point last_seen;
};

class PeerManager {
    std::map<std::string, Peer> users;
    std::mutex users_mutex;

public:
    void update(const Peer& peer);
    void remove(const std::string& sender_id);
    void cleanup(Clock::time_point now);
    std::optional<Peer> find(const std::string& sender_id);
    std::vector<Peer> snapshot();
};
