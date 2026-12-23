#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <cstdlib>
#include <iostream>
#include <string>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
using Socket = SOCKET;
constexpr Socket Invalid = INVALID_SOCKET;
#else
#include <arpa/inet.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>
using Socket = int;
constexpr Socket Invalid = -1;
#endif

namespace {
constexpr std::size_t PacketSize = 104;
constexpr unsigned short DefaultPort = 47779;
using Clock = std::chrono::steady_clock;
struct Peer {
    bool seen = false;
    std::uint32_t seq = 0;
    Clock::time_point last{};
    unsigned accepted = 0, rejected = 0;
    sockaddr_in endpoint{};
};
std::uint32_t u32(const unsigned char* p) {
    return std::uint32_t(p[0]) | (std::uint32_t(p[1]) << 8) |
        (std::uint32_t(p[2]) << 16) | (std::uint32_t(p[3]) << 24);
}
float f32(const unsigned char* p) {
    static_assert(sizeof(float) == 4, "32-bit float required");
    auto bits = u32(p); float value; std::memcpy(&value, &bits, sizeof(value)); return value;
}
bool newer(std::uint32_t next, std::uint32_t last) {
    auto delta = next - last;
    return delta != 0 && delta < 0x80000000u;
}
bool sameEndpoint(const sockaddr_in& a, const sockaddr_in& b) {
    return a.sin_addr.s_addr == b.sin_addr.s_addr && a.sin_port == b.sin_port;
}
bool validPoses(const unsigned char* p) {
    for (unsigned i = 0; i < 3; ++i) {
        float v[7];
        for (unsigned j = 0; j < 7; ++j) {
            v[j] = f32(p + 20 + i * 28 + j * 4);
            if (!std::isfinite(v[j])) return false;
        }
        if (!(p[6] & (1u << i))) continue;
        for (unsigned j = 0; j < 3; ++j) if (std::abs(v[j]) > 1000.f) return false;
        float q = v[3]*v[3] + v[4]*v[4] + v[5]*v[5] + v[6]*v[6];
        if (q < .5f || q > 1.5f) return false;
    }
    return true;
}
void closeSocket(Socket s) {
#ifdef _WIN32
    closesocket(s);
#else
    close(s);
#endif
}
bool number(const char* s, unsigned& result, unsigned max) {
    char* end = nullptr; unsigned long n = std::strtoul(s, &end, 10);
    if (!s[0] || !end || *end || !n || n > max) return false;
    result = static_cast<unsigned>(n); return true;
}
}
int main(int argc, char** argv) {
    std::string bindIp = "127.0.0.1";
    std::array<std::string, 2> allow{{"127.0.0.1", "127.0.0.1"}};
    unsigned port = DefaultPort, seconds = 30;
    for (int i = 1; i < argc; ++i) {
        std::string flag = argv[i];
        if (flag == "--help") {
            std::cout << "receiver [--bind IPv4] [--peer1 IPv4] [--peer2 IPv4] [--port 1..65535] [--seconds 1..3600]\n";
            return 0;
        }
        if (i + 1 == argc) return 2;
        const char* value = argv[++i];
        if (flag == "--bind") bindIp = value;
        else if (flag == "--peer1") allow[0] = value;
        else if (flag == "--peer2") allow[1] = value;
        else if (flag == "--port") { if (!number(value, port, 65535)) return 2; }
        else if (flag == "--seconds") { if (!number(value, seconds, 3600)) return 2; }
        else return 2;
    }
#ifdef _WIN32
    WSADATA wsa{};
    if (WSAStartup(MAKEWORD(2, 2), &wsa)) return 1;
    struct Cleanup { ~Cleanup() { WSACleanup(); } } cleanup;
#endif
    sockaddr_in local{}; local.sin_family = AF_INET; local.sin_port = htons(static_cast<unsigned short>(port));
    std::array<in_addr, 2> permitted{};
    if (inet_pton(AF_INET, bindIp.c_str(), &local.sin_addr) != 1 ||
        local.sin_addr.s_addr == htonl(INADDR_ANY) ||
        inet_pton(AF_INET, allow[0].c_str(), &permitted[0]) != 1 ||
        inet_pton(AF_INET, allow[1].c_str(), &permitted[1]) != 1) {
        std::cerr << "Provide explicit IPv4 addresses; wildcard binding is disabled.\n"; return 2;
    }
    Socket fd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (fd == Invalid) { std::cerr << "socket failed\n"; return 1; }
    struct Guard { Socket fd; ~Guard() { closeSocket(fd); } } guard{fd};
    if (bind(fd, reinterpret_cast<sockaddr*>(&local), sizeof(local)) != 0) {
        std::cerr << "bind failed\n"; return 1;
    }
#ifdef _WIN32
    DWORD timeout = 100;
    if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char*>(&timeout), sizeof(timeout))) return 1;
#else
    timeval timeout{0, 100000};
    if (setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout))) return 1;
#endif
    std::array<Peer, 2> peers{};
    unsigned invalid = 0;
    std::cout << "READY " << bindIp << ":" << port << std::endl;
    auto end = Clock::now() + std::chrono::seconds(seconds);
    while (Clock::now() < end) {
        unsigned char data[2048];
        sockaddr_in src{};
#ifdef _WIN32
        int srcLen = sizeof(src);
        int n = recvfrom(fd, reinterpret_cast<char*>(data), sizeof(data), 0,
            reinterpret_cast<sockaddr*>(&src), &srcLen);
#else
        socklen_t srcLen = sizeof(src);
        auto n = recvfrom(fd, data, sizeof(data), 0, reinterpret_cast<sockaddr*>(&src), &srcLen);
#endif
        if (n < 0) continue;
        if (n != static_cast<decltype(n)>(PacketSize) || std::memcmp(data, "EWB1", 4) ||
            data[4] != 1 || data[5] < 1 || data[5] > 2 || (data[6] & ~7u) ||
            data[7] != 0 || !validPoses(data)) { ++invalid; continue; }
        auto idx = data[5] - 1;
        auto& p = peers[idx];
        if (src.sin_addr.s_addr != permitted[idx].s_addr) { ++p.rejected; continue; }
        auto now = Clock::now();
        auto seq = u32(data + 8);
        bool expired = p.seen && now - p.last > std::chrono::seconds(2);
        if (p.seen && !expired && (!sameEndpoint(p.endpoint, src) || !newer(seq, p.seq))) {
            ++p.rejected; continue;
        }
        p.seen = true; p.seq = seq; p.last = now; p.endpoint = src;
        ++p.accepted;
    }
    for (unsigned i = 0; i < peers.size(); ++i)
        std::cout << "peer=" << i + 1 << " accepted=" << peers[i].accepted << " rejected=" << peers[i].rejected << "\n";
    std::cout << "invalid=" << invalid << "\n";
    return 0;
}
