#pragma once
#include "network.h"
#include "peers.h"
#include <exception>
#include <thread>

class ChatApp {
    std::string local_ip;
    std::string sender_id;
    std::string nickname;
    UdpSocket udp;
    TcpServer server;
    PeerManager peers;
    std::atomic<bool> running{true}; // true - программа работает
    std::thread broadcaster;
    std::thread udp_listener;
    std::thread tcp_listener;

    std::string make_packet(const std::string& type, const std::string& text = "") const;
    void broadcast();
    void listen_udp();
    void listen_tcp();
    void stop_on_error(const std::exception& error);
    void command(const std::string& line);
    void send_message(const std::string& recipient_id, const std::string& text);

public:
    ChatApp(const std::string& ip, const std::string& broadcast_ip,
            const std::string& id, const std::string& name);
    ~ChatApp();
    void run();
};
