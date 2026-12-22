#include "chat.h"
#include <iostream>

int main(int argc, char* argv[]) {
    if (argc > 5 || (argc == 2 && std::string(argv[1]) == "--help")) {
        std::cout << "./radar [адрес_рассылки [ID [ник [локальный_IP]]]]\n";
        return argc > 5 ? 1 : 0;
    }
    std::string broadcast_ip = argc > 1 ? argv[1] : "255.255.255.255";
    std::string local_ip = argc > 4 ? argv[4] : "0.0.0.0";
    std::string sender_id;
    std::string nickname;
    if (argc > 2) {
        sender_id = argv[2];
    } else {
        std::cout << "Ваш ID (например 1205): ";
        std::getline(std::cin, sender_id);
    }
    if (argc > 3) {
        nickname = argv[3];
    } else {
        std::cout << "Ваш ник: ";
        std::getline(std::cin, nickname);
    }
    if (protocol::encode({"HELLO", sender_id, nickname, ""}).empty()) {
        std::cerr << "Проверьте ID (например 1205 или 1205_1), длину и ник без |.\n";
        return 1;
    }
    try {
        ChatApp app(local_ip, broadcast_ip, sender_id, nickname);
        app.run();
    } catch (const std::exception& error) {
        std::cerr << "Ошибка запуска или работы: " << error.what() << '\n';
        return 1;
    }
}
