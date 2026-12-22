#include "chat.h"
#include "console.h"
#include <iostream>
#include <sstream>

namespace {
const std::string help_text = "/list — кто онлайн\n/msg ID текст — отправить\n/help — помощь\n/exit — выйти";
}

ChatApp::ChatApp(const std::string& ip, const std::string& broadcast_ip,
                 const std::string& id, const std::string& name)
    : local_ip(ip), sender_id(id), nickname(name), udp(ip, broadcast_ip), server(ip) {}

std::string ChatApp::make_packet(const std::string& type, const std::string& text) const {
    return protocol::encode({type, sender_id, nickname, text});
}

void ChatApp::broadcast() {
    try {
        const std::string hello = make_packet("HELLO");
        while (running) {// бродкаст - управляет циклом отправки udp маяков
            if (!udp.send_packet(hello)) {
                print_line("Не удалось отправить HELLO. Проверьте адрес рассылки.");
            }
            auto next_send = Clock::now() + std::chrono::seconds(3);
            while (running && Clock::now() < next_send) { // через бродкаст прерываем ожидание следующего маяка
                std::this_thread::sleep_for(std::chrono::milliseconds(100));
            }
        }
    } catch (const std::exception& error) {
        stop_on_error(error);
    }
}

void ChatApp::listen_udp() {
    try {
        while (running) {
            auto datagram = udp.receive();
            auto now = Clock::now();
            peers.cleanup(now);
            if (!datagram) {
                continue;
            }
            auto packet = protocol::parse(datagram->data);
            if (!packet || packet->sender_id == sender_id) {
                continue;
            }
            if (packet->type == "HELLO") {
                peers.update({packet->sender_id, packet->nickname, datagram->ip, now});
            } else if (packet->type == "BYE") {
                peers.remove(packet->sender_id);
            }
        }
    } catch (const std::exception& error) {
        stop_on_error(error);
    }
}

void ChatApp::listen_tcp() {
    try {
        const std::string ack = make_packet("ACK");
        while (running) {
            server.serve_one(running, ack);
        }
    } catch (const std::exception& error) {
        stop_on_error(error);
    }
}

void ChatApp::send_message(const std::string& recipient_id, const std::string& text) {
    std::string message = make_packet("MSG", text);
    if (!protocol::valid_id(recipient_id) || message.empty()) {
        print_line(web_mode() ? "INVALID" : "Формат: /msg ID текст (до 8192 байт вместе с заголовком)");
        return;
    }
    auto peer = peers.find(recipient_id);
    if (!peer) {
        print_line(web_mode() ? "OFFLINE" : "Пользователь не найден. Проверьте /list.");
        return;
    }
    TcpClient client(local_ip);
    if (client.deliver(peer->ip, recipient_id, message, running)) {
        print_line(web_mode() ? "ACK" : "Доставка подтверждена: " + recipient_id);
    } else {
        print_line(web_mode() ? "NO_ACK" : "Нет подтверждения от " + recipient_id);
    }
}

void ChatApp::command(const std::string& line) {
    std::istringstream input(line);
    std::string action;
    input >> action;
    if (action == "/exit") {
        running = false;
    } else if (action == "/list") {
        auto users = peers.snapshot();
        std::ostringstream output;
        // Протокол чата запрещает табуляцию и переносы строк внутри полей.
        if (web_mode()) {
            output << "PEERS";
            for (const Peer& user : users) {
                output << '\t' << user.sender_id << '\t' << user.nickname << '\t' << user.ip;
            }
            print_line(output.str());
            return;
        }
        output << "Онлайн: " << users.size();
        for (std::size_t i = 0; i < users.size(); ++i) {
            const Peer& user = users.at(i);
            output << '\n' << user.sender_id << "  " << user.nickname << "  " << user.ip;
        }
        print_line(output.str());
    } else if (action == "/msg") {
        std::string recipient_id;
        std::string text;
        input >> recipient_id;
        std::getline(input >> std::ws, text);
        send_message(recipient_id, text);
    } else if (!action.empty()) {
        print_line(help_text);
    }
}

void ChatApp::stop_on_error(const std::exception& error) {
    running = false;
    print_line(web_mode() ? "ERROR\t" + std::string(error.what()) : std::string("Ошибка потока: ") + error.what() + ". Нажмите Enter для выхода.");
}

void ChatApp::run() {
    broadcaster = std::thread([this] { broadcast(); }); // отправка UDP маяков
    udp_listener = std::thread([this] { listen_udp(); }); // Получение UDP маяков
    tcp_listener = std::thread([this] { listen_tcp(); }); // Получение личных сообщений

    print_line(web_mode() ? "READY" : "ITTOP | " + sender_id + " | " + nickname + "\n" + help_text);
    std::string line;
    while (running && std::getline(std::cin, line)) {
        if (running) {
            command(line);
        }
    }
}

ChatApp::~ChatApp() {
    running = false;
    if (broadcaster.joinable()) {
        broadcaster.join();
    }
    if (udp_listener.joinable()) {
        udp_listener.join();
    }
    if (tcp_listener.joinable()) {
        tcp_listener.join();
    }
    if (!udp.send_packet(make_packet("BYE"))) {
        print_line("Не удалось отправить BYE.");
    }
    print_line("Работа завершена.");
}
