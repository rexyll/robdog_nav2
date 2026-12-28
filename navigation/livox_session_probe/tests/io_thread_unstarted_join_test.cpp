#include "base/io_thread.h"

#include <iostream>

int main() {
  livox::lidar::IOThread never_initialized;
  never_initialized.StopAndJoin();
  never_initialized.StopAndJoin();

  livox::lidar::IOThread initialized_but_not_started;
  if (!initialized_but_not_started.Init(true, false)) {
    initialized_but_not_started.StopAndJoin();
    std::cerr << "IOThread Init failed unexpectedly\n";
    return 1;
  }
  initialized_but_not_started.StopAndJoin();
  initialized_but_not_started.StopAndJoin();

  std::cout << "IOThread no-worker and initialized-unstarted cleanup passed\n";
  return 0;
}
