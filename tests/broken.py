import socket, sys
target = (sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1", 49500)
with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
    for data in (b"", b"garbage", b"ITTOP|1|HELLO|1205"):
        udp.sendto(data, target)
        with socket.create_connection(target, timeout=5) as tcp:
            tcp.sendall(data + b"\n")
            if tcp.recv(128):
                raise RuntimeError("Лишний ответ TCP")
        print("Отправлено UDP и TCP, нет ответа TCP:", repr(data))
with socket.create_connection(target, timeout=5) as tcp:
    tcp.sendall(b"ITTOP|1|MSG|1206|Test|unfinished")
    if tcp.recv(128):
        raise RuntimeError("Ответ на неполную строку")
print("TCP без LF: сервер закрыл соединение без ACK")
