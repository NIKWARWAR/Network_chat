#pragma once
#include "protocol.h"
#include <atomic>
#include <netinet/in.h>

// Один объект владеет ровно одним дескриптором.
class Socket {
    int descriptor;

public:
    explicit Socket(int number);
    ~Socket();
    Socket(const Socket&) = delete;
    Socket& operator=(const Socket&) = delete;
    int get() const;
    void bind_to(const std::string& ip, int port);
};

struct Datagram {
    std::string ip;
    std::string data;
};

class UdpSocket {
    Socket socket_handle;
    sockaddr_in destination;

public:
    UdpSocket(const std::string& local_ip, const std::string& broadcast_ip);
    bool send_packet(const std::string& data);
    std::optional<Datagram> receive();
};

class TcpServer {
    Socket listener;

public:
    explicit TcpServer(const std::string& local_ip);
    void serve_one(const std::atomic<bool>& running, const std::string& ack);
};

class TcpClient {
    Socket connection;

public:
    explicit TcpClient(const std::string& local_ip);
    bool deliver(const std::string& ip, const std::string& recipient_id,
                 const std::string& message, const std::atomic<bool>& running);
};
