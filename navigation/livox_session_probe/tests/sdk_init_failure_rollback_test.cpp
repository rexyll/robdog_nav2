#include "livox_lidar_api.h"

#include <arpa/inet.h>
#include <ifaddrs.h>
#include <netinet/in.h>

#include <array>
#include <iostream>
#include <string>

namespace {

bool is_local_address(const in_addr& candidate, ifaddrs* interfaces) {
  for (ifaddrs* item = interfaces; item != nullptr; item = item->ifa_next) {
    if (item->ifa_addr == nullptr || item->ifa_addr->sa_family != AF_INET) continue;
    const auto* address = reinterpret_cast<const sockaddr_in*>(item->ifa_addr);
    if (address->sin_addr.s_addr == candidate.s_addr) return true;
  }
  return false;
}

std::string choose_unassigned_test_address() {
  ifaddrs* interfaces = nullptr;
  if (getifaddrs(&interfaces) != 0) return {};
  const std::array<const char*, 4> candidates = {
      "203.0.113.254", "198.51.100.254", "192.0.2.254", "198.18.255.254"};
  std::string selected;
  for (const char* candidate_text : candidates) {
    in_addr candidate{};
    if (inet_pton(AF_INET, candidate_text, &candidate) != 1) continue;
    if (!is_local_address(candidate, interfaces)) {
      selected = candidate_text;
      break;
    }
  }
  freeifaddrs(interfaces);
  return selected;
}

}  // namespace

int main() {
  const std::string invalid_host = choose_unassigned_test_address();
  if (invalid_host.empty()) {
    std::cerr << "SKIP: unable to identify an unassigned IPv4 test address\n";
    return 77;
  }

  for (int attempt = 0; attempt < 2; ++attempt) {
    if (LivoxLidarSdkInit(nullptr, invalid_host.c_str(), nullptr)) {
      LivoxLidarSdkUninit();
      std::cerr << "SDK unexpectedly initialized on an unassigned host IP\n";
      return 1;
    }
  }

  std::cout << "SDK partial Init rollback and repeated-failure cleanup passed\n";
  return 0;
}
