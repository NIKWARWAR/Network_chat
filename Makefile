CXXFLAGS = -std=c++17 -g -Wall -Wextra -Wpedantic -pthread -Iinclude
sources = src/main.cpp src/chat.cpp src/console.cpp src/network.cpp src/protocol.cpp src/peers.cpp
headers = $(wildcard include/*.h)

radar: $(sources) $(headers)
	$(CXX) $(CXXFLAGS) $(sources) -o $@

tests/libradar.so: tests/bridge.cpp src/protocol.cpp src/peers.cpp $(headers)
	$(CXX) $(CXXFLAGS) -shared -fPIC tests/bridge.cpp src/protocol.cpp src/peers.cpp -o $@

.PHONY: test unit integration debug-test resources sanitize clean
test: unit integration debug-test

unit: tests/libradar.so
	python3 -m unittest discover -s tests -p "test_unit*.py" -v

integration: radar
	python3 -m unittest discover -s tests -p test_network.py -v

debug-test: radar
	python3 tests/test_debugger.py -v

resources: radar
	python3 tests/resources.py

tests/radar_asan: $(sources) $(headers)
	$(CXX) $(CXXFLAGS) -fsanitize=address,undefined -fno-omit-frame-pointer -no-pie $(sources) -o $@

sanitize: tests/radar_asan
	ASAN_OPTIONS=detect_leaks=1:halt_on_error=1 UBSAN_OPTIONS=halt_on_error=1 RADAR=./tests/radar_asan python3 tests/resources.py

clean:
	$(RM) radar tests/libradar.so tests/radar_asan
