#include "protocol.h"
#include "peers.h"

// Python копирует ответ сразу после вызова. У каждого потока свой буфер.
static thread_local std::string result;

extern "C" {
int valid_id(const char* id) {
    return protocol::valid_id(id);
}

int valid_name(const char* name) {
    return protocol::valid_name(name);
}

const char* encode(const char* type, const char* id, const char* name, const char* text) {
    result = protocol::encode({type, id, name, text});
    return result.c_str();
}

const char* parse_payload(const char* line) {
    auto packet = protocol::parse(line);
    if (!packet) {
        return nullptr;
    }
    result = packet->payload;
    return result.c_str();
}

PeerManager* create_peers() {
    return new PeerManager;
}

void delete_peers(PeerManager* peers) {
    delete peers;
}

void update_peer(PeerManager* peers, const char* id, const char* name, const char* ip, int seconds) {
    peers->update({id, name, ip, Clock::time_point{} + std::chrono::seconds(seconds)});
}

void cleanup(PeerManager* peers, int seconds) {
    peers->cleanup(Clock::time_point{} + std::chrono::seconds(seconds));
}

int peer_count(PeerManager* peers) {
    return static_cast<int>(peers->snapshot().size());
}

const char* find_name(PeerManager* peers, const char* id) {
    auto peer = peers->find(id);
    if (!peer) {
        return nullptr;
    }
    result = peer->nickname;
    return result.c_str();
}
}
