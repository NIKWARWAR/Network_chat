#include "network.h"
#include "console.h"
#include <cerrno>
#include <stdexcept>
#include <arpa/inet.h>
#include <chrono>
#include <poll.h>
#include <system_error>
#include <unistd.h>

namespace {
using Timer = std::chrono::steady_clock;
constexpr int poll_ms = 100;
constexpr auto timeout = std::chrono::seconds(3);

void check(int result, const char* operation) {
    if (result < 0) {
        throw std::system_error(errno, std::generic_category(), operation);
    }
}

sockaddr_in address(const std::string& ip, int port) {
    sockaddr_in result{};
    result.sin_family = AF_INET;
    result.sin_port = htons(port);
    if (inet_pton(AF_INET, ip.c_str(), &result.sin_addr) != 1) {
        throw std::invalid_argument("Некорректный IPv4: " + ip);
    }
    return result;
}

bool ready(int descriptor, short events) {
    pollfd item{descriptor, events, 0};
    int result = poll(&item, 1, poll_ms);
    if (result < 0 && errno == EINTR) {
        return false;
    }
    check(result, "poll");
    // При ошибке или разрыве следующий вызов send/recv вернёт причину.
    return result > 0;
}

bool wait_for(int descriptor, short events, Timer::time_point deadline,
              const std::atomic<bool>& running) {
    while (running && Timer::now() < deadline) {
        if (ready(descriptor, events)) {
            return true;
        }
    }
    return false;
}

bool send_all(int descriptor, const std::string& data, const std::atomic<bool>& running) {
    auto deadline = Timer::now() + timeout;
    std::size_t sent = 0;
    while (sent < data.size()) {
        if (!wait_for(descriptor, POLLOUT, deadline, running)) {
            return false;
        }
        // При разрыве соединения не завершаем процесс сигналом SIGPIPE.
        ssize_t count = send(descriptor, data.data() + sent, data.size() - sent, MSG_NOSIGNAL);
        if (count < 0 && (errno == EINTR || errno == EAGAIN)) {
            continue;
        }
        if (count <= 0) {
            return false;
        }
        sent += count;
    }
    return true;
}

std::optional<Packet> read_packet(int descriptor, const std::atomic<bool>& running) {
    auto deadline = Timer::now() + timeout;
    std::string line;
    char buffer[1024];
    // TCP может разделить одну строку на несколько чтений.
    while (wait_for(descriptor, POLLIN, deadline, running)) {
        ssize_t count = recv(descriptor, buffer, sizeof(buffer), 0);
        if (count < 0 && (errno == EINTR || errno == EAGAIN)) {
            continue;
        }
        if (count <= 0) {
            break;
        }
        line.append(buffer, count);
        auto end = line.find('\n');
        if (end != std::string::npos) {
            return protocol::parse(line.substr(0, end));
        }
        if (line.size() > protocol::max_size) {
            break;
        }
    }
    return std::nullopt;
}
}

Socket::Socket(int number) : descriptor(number) {
    check(number, "socket");
}

Socket::~Socket() {
    close(descriptor);
}

int Socket::get() const {
    return descriptor;
}

void Socket::bind_to(const std::string& ip, int port) {
    sockaddr_in local = address(ip, port);
    check(bind(descriptor, reinterpret_cast<sockaddr*>(&local), sizeof(local)), "bind");
}

UdpSocket::UdpSocket(const std::string& local_ip, const std::string& broadcast_ip)
    : socket_handle(socket(AF_INET, SOCK_DGRAM | SOCK_NONBLOCK, 0)),
      destination(address(broadcast_ip, protocol::port)) {
    int enabled = 1;
    check(setsockopt(socket_handle.get(), SOL_SOCKET, SO_BROADCAST, &enabled, sizeof(enabled)),
          "SO_BROADCAST");
    socket_handle.bind_to(local_ip, protocol::port);
}

bool UdpSocket::send_packet(const std::string& data) {
    ssize_t count = sendto(socket_handle.get(), data.data(), data.size(), 0,
                           reinterpret_cast<sockaddr*>(&destination), sizeof(destination));
    return count == static_cast<ssize_t>(data.size());
}

std::optional<Datagram> UdpSocket::receive() {
    if (!ready(socket_handle.get(), POLLIN)) {
        return std::nullopt;
    }
    sockaddr_in source{};
    socklen_t size = sizeof(source);
    char buffer[protocol::max_size + 1];
    ssize_t count = recvfrom(socket_handle.get(), buffer, sizeof(buffer), 0,
                             reinterpret_cast<sockaddr*>(&source), &size);
    char ip[INET_ADDRSTRLEN];
    if (count <= 0 || count > protocol::max_size ||
        !inet_ntop(AF_INET, &source.sin_addr, ip, sizeof(ip))) {
        return std::nullopt;
    }
    return Datagram{ip, std::string(buffer, count)};
}

TcpServer::TcpServer(const std::string& local_ip)
    : listener(socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK, 0)) {
    int enabled = 1;
    check(setsockopt(listener.get(), SOL_SOCKET, SO_REUSEADDR, &enabled, sizeof(enabled)),
          "SO_REUSEADDR");
    listener.bind_to(local_ip, protocol::port);
    check(listen(listener.get(), 16), "listen");
}

void TcpServer::serve_one(const std::atomic<bool>& running, const std::string& ack) {
    if (!ready(listener.get(), POLLIN)) {
        return;
    }
    int client = accept4(listener.get(), nullptr, nullptr, SOCK_NONBLOCK);
    if (client < 0) {
        if (errno == EAGAIN || errno == EINTR || errno == ECONNABORTED) {
            return;
        }
        check(client, "accept4");
    }
    Socket incoming(client);
    auto packet = read_packet(incoming.get(), running);
    if (packet && packet->type == "MSG") {
        if (web_mode()) {
            print_line("MSG\t" + packet->sender_id + "\t" + packet->nickname + "\t" + packet->payload);
        } else {
            print_line("[" + packet->nickname + " / " + packet->sender_id + "] " + packet->payload);
        }
        send_all(incoming.get(), ack, running);
    }
}

TcpClient::TcpClient(const std::string& local_ip)
    : connection(socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK, 0)) {
    connection.bind_to(local_ip, 0);
}

bool TcpClient::deliver(const std::string& ip, const std::string& recipient_id,
                        const std::string& message, const std::atomic<bool>& running) {
    sockaddr_in target = address(ip, protocol::port);
    int descriptor = connection.get();
    int result = connect(descriptor, reinterpret_cast<sockaddr*>(&target), sizeof(target));
    if (result < 0) {
        if (errno != EINPROGRESS) {
            return false;
        }
        auto deadline = Timer::now() + timeout;
        if (!wait_for(descriptor, POLLOUT, deadline, running)) {
            return false;
        }
        int error = 0;
        socklen_t size = sizeof(error);
        if (getsockopt(descriptor, SOL_SOCKET, SO_ERROR, &error, &size) < 0 || error != 0) {
            return false;
        }
    }
    if (!send_all(descriptor, message, running)) {
        return false;
    }
    auto reply = read_packet(descriptor, running);
    return reply && reply->type == "ACK" && reply->sender_id == recipient_id;
}
