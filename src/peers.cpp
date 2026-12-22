#include "peers.h"

void PeerManager::update(const Peer& peer) {
    std::lock_guard<std::mutex> lock(users_mutex);
    users.insert_or_assign(peer.sender_id, peer);
}

void PeerManager::remove(const std::string& sender_id) {
    std::lock_guard<std::mutex> lock(users_mutex);
    users.erase(sender_id);
}

void PeerManager::cleanup(Clock::time_point now) {
    std::lock_guard<std::mutex> lock(users_mutex);
    auto it = users.begin();
    while (it != users.end()) {
        if (now - it->second.last_seen > std::chrono::seconds(10)) {
            it = users.erase(it);
        } else {
            ++it;
        }
    }
}

std::optional<Peer> PeerManager::find(const std::string& sender_id) {
    std::lock_guard<std::mutex> lock(users_mutex);
    auto it = users.find(sender_id);
    if (it == users.end()) {
        return std::nullopt;
    }
    return it->second;
}

std::vector<Peer> PeerManager::snapshot() {
    std::lock_guard<std::mutex> lock(users_mutex);
    std::vector<Peer> result;
    for (auto it = users.begin(); it != users.end(); ++it) {
        result.push_back(it->second);
    }
    return result;
}
