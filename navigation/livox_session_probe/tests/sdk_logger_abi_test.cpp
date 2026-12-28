#include "base/logging.h"
#include "spdlog/sinks/null_sink.h"
#include <iostream>
#include <memory>

int main() {
  is_console_log_enable = false;
  is_save_log_file = false;
  const auto original_default = spdlog::default_logger();
  auto application_logger = std::make_shared<spdlog::logger>(
      "application_test", std::make_shared<spdlog::sinks::null_sink_mt>());
  spdlog::set_default_logger(application_logger);

  InitLogger();
  if (!logger || logger->name() != "livox_sdk2_internal") return 1;
  if (spdlog::get("livox_sdk2_internal")) return 2;
  if (spdlog::default_logger() != application_logger) return 3;

  UninitLogger();
  if (logger) return 4;
  if (spdlog::default_logger() != application_logger) return 5;

  InitLogger();
  if (!logger) return 6;
  UninitLogger();
  if (logger) return 7;

  spdlog::set_default_logger(original_default);
  std::cout << "SDK private logger lifecycle and registry isolation passed\n";
  return 0;
}
