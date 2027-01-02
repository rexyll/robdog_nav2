#!/usr/bin/env python3
"""Apply SDK2 patch 0015: Pack output bounds and Detection send-failure handling.

Run from any directory:
  python3 0015-sdk2-pack-output-bounds-and-detection-failure.py /path/to/Livox-SDK2

The script is intentionally conservative: it checks the expected SDK pin, exact
source anchors, and existing backup paths before writing. It never resets,
cleans, deletes, or overwrites a backup.
"""
from pathlib import Path
import subprocess
import sys

EXPECTED_HEAD = "f5d9375f84efe2b15bc0a052d3e18482ed13adf4"

def fail(message):
    print("PATCH_0015_ABORT:", message, file=sys.stderr)
    raise SystemExit(2)

if len(sys.argv) != 2:
    fail("usage: script.py /path/to/Livox-SDK2")

root = Path(sys.argv[1]).expanduser().resolve()
if not (root / ".git").exists():
    fail(f"not an SDK git worktree: {root}")

head = subprocess.check_output(
    ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
).strip()
if head != EXPECTED_HEAD:
    fail(f"unexpected HEAD {head}; expected {EXPECTED_HEAD}")

protocol_path = root / "sdk_core/comm/sdk_protocol.cpp"
test_path = root / "sdk_core/tests/sdk_protocol_bounds_test.cpp"
manager_path = root / "sdk_core/device_manager.cpp"

for path in (protocol_path, test_path, manager_path):
    if not path.is_file():
        fail(f"required source file missing: {path}")

# Never overwrite a pre-existing backup.
backup_suffix = ".0015_pack_output_bounds.bak"
targets = (protocol_path, test_path, manager_path)
backups = [p.with_name(p.name + backup_suffix) for p in targets]
existing = [str(p) for p in backups if p.exists()]
if existing:
    fail("backup already exists; inspect manually, refusing to overwrite: " +
         ", ".join(existing))

protocol = protocol_path.read_text()
old_pack = """int32_t SdkProtocol::Pack(uint8_t *o_buf, uint32_t o_buf_size, uint32_t *o_len, const CommPacket &i_packet) {
  if (kLidarSdk != i_packet.protocol) {
    return -1;
  }
  if (i_packet.data_len > 0 && i_packet.data == nullptr) {
    return -1;
  }

  SdkPacket *sdk_packet = (SdkPacket *)o_buf;

  sdk_packet->sof = kSdkProtocolSof;
  sdk_packet->version = kSdkVer;
  sdk_packet->length = i_packet.data_len + GetPacketWrapperLen();
  if (sdk_packet->length > o_buf_size) {
    return -1;
  }

  sdk_packet->seq_num = i_packet.seq_num & 0xFFFF;
"""
new_pack = """int32_t SdkProtocol::Pack(uint8_t *o_buf, uint32_t o_buf_size, uint32_t *o_len, const CommPacket &i_packet) {
  if (o_len == nullptr) {
    return -1;
  }
  *o_len = 0;

  if (o_buf == nullptr || kLidarSdk != i_packet.protocol) {
    return -1;
  }
  if (i_packet.data_len > 0 && i_packet.data == nullptr) {
    return -1;
  }

  // Validate the complete packet size before writing any bytes to the output.
  // SdkPacket::length is uint16_t, so the wrapper and payload must fit both
  // the protocol field and the caller-provided output buffer.
  const uint32_t required_len =
      static_cast<uint32_t>(i_packet.data_len) + GetPacketWrapperLen();
  if (required_len > std::numeric_limits<uint16_t>::max() ||
      required_len > o_buf_size) {
    return -1;
  }

  SdkPacket *sdk_packet = (SdkPacket *)o_buf;

  sdk_packet->sof = kSdkProtocolSof;
  sdk_packet->version = kSdkVer;
  sdk_packet->length = static_cast<uint16_t>(required_len);

  sdk_packet->seq_num = i_packet.seq_num & 0xFFFF;
"""
if protocol.count(old_pack) != 1:
    fail("Pack() source anchor did not match exactly once")
protocol_new = protocol.replace(old_pack, new_pack)
if '#include <limits>' not in protocol_new:
    include_anchor = '#include <string.h>\n'
    if protocol_new.count(include_anchor) != 1:
        fail("could not locate sdk_protocol.cpp include anchor")
    protocol_new = protocol_new.replace(
        include_anchor, include_anchor + '#include <limits>\n', 1
    )

old_pack_tail = """  *o_len = sdk_packet->length;

  return 0;
}"""
new_pack_tail = """  *o_len = required_len;

  return 0;
}"""
if protocol_new.count(old_pack_tail) != 1:
    fail("Pack() output-length assignment anchor did not match exactly once")
protocol_new = protocol_new.replace(old_pack_tail, new_pack_tail, 1)

test = test_path.read_text()
if "int test_pack_output_bounds()" in test:
    fail("Pack output-bound tests already appear to exist")

test_addition = r'''
int test_pack_output_bounds() {
  using namespace livox::lidar;
  SdkProtocol protocol;
  CommPacket outgoing{};
  outgoing.protocol = kLidarSdk;

  // Empty payload with a null data pointer remains valid.
  alignas(8) std::array<uint8_t, 64> small_buffer{};
  uint32_t packet_size = 0xFFFFFFFFu;
  if (protocol.Pack(small_buffer.data(), small_buffer.size(),
                    &packet_size, outgoing) != 0 ||
      packet_size != protocol.GetPacketWrapperLen()) {
    return 40;
  }

  // A non-empty payload with a null data pointer must fail and clear length.
  outgoing.data_len = 1;
  packet_size = 0xFFFFFFFFu;
  if (protocol.Pack(small_buffer.data(), small_buffer.size(),
                    &packet_size, outgoing) == 0 ||
      packet_size != 0) {
    return 41;
  }

  // The 1400-byte production buffer accommodates at most 1376 payload bytes.
  std::vector<uint8_t> production_payload(1377, 0x5A);
  outgoing.data = production_payload.data();
  outgoing.data_len = 1376;
  std::array<uint8_t, 1400> production_buffer{};
  packet_size = 0;
  if (protocol.Pack(production_buffer.data(), production_buffer.size(),
                    &packet_size, outgoing) != 0 ||
      packet_size != production_buffer.size()) {
    return 42;
  }

  // One byte over caller capacity must fail without touching the buffer.
  production_buffer.fill(0xA5);
  outgoing.data_len = 1377;
  packet_size = 0xFFFFFFFFu;
  if (protocol.Pack(production_buffer.data(), production_buffer.size(),
                    &packet_size, outgoing) == 0 ||
      packet_size != 0) {
    return 43;
  }
  for (uint8_t byte : production_buffer) {
    if (byte != 0xA5) {
      return 44;
    }
  }

  // The largest representable protocol packet is exactly 65535 bytes.
  std::vector<uint8_t> maximum_payload(65511, 0x3C);
  std::vector<uint8_t> maximum_buffer(65535, 0x00);
  outgoing.data = maximum_payload.data();
  outgoing.data_len = 65511;
  packet_size = 0;
  if (protocol.Pack(maximum_buffer.data(), maximum_buffer.size(),
                    &packet_size, outgoing) != 0 ||
      packet_size != 65535) {
    return 45;
  }

  // 65512 payload bytes would overflow SdkPacket::length (uint16_t).
  std::vector<uint8_t> overflow_payload(65512, 0x7E);
  std::vector<uint8_t> overflow_buffer(65536, 0xB6);
  outgoing.data = overflow_payload.data();
  outgoing.data_len = 65512;
  packet_size = 0xFFFFFFFFu;
  if (protocol.Pack(overflow_buffer.data(), overflow_buffer.size(),
                    &packet_size, outgoing) == 0 ||
      packet_size != 0) {
    return 46;
  }
  for (uint8_t byte : overflow_buffer) {
    if (byte != 0xB6) {
      return 47;
    }
  }

  // Null output buffer and output-length pointer are rejected safely.
  outgoing.data = nullptr;
  outgoing.data_len = 0;
  packet_size = 0xFFFFFFFFu;
  if (protocol.Pack(nullptr, 0, &packet_size, outgoing) == 0 ||
      packet_size != 0) {
    return 48;
  }
  if (protocol.Pack(small_buffer.data(), small_buffer.size(),
                    nullptr, outgoing) == 0) {
    return 49;
  }

  // A non-null but undersized output buffer is rejected before any write.
  std::array<uint8_t, 23> short_buffer{};
  short_buffer.fill(0xD2);
  packet_size = 0xFFFFFFFFu;
  if (protocol.Pack(short_buffer.data(), short_buffer.size(),
                    &packet_size, outgoing) == 0 ||
      packet_size != 0) {
    return 50;
  }
  for (uint8_t byte : short_buffer) {
    if (byte != 0xD2) {
      return 51;
    }
  }
  return 0;
}

'''
# vector is required by the boundary test.
if '#include <vector>' not in test:
    include_anchor = '#include <memory>\n'
    if test.count(include_anchor) != 1:
        fail("could not locate bounds-test include anchor")
    test = test.replace(include_anchor, include_anchor + '#include <vector>\n', 1)

main_anchor = """int main() {
  const int packet_result = test_packet_bounds();"""
if test.count(main_anchor) != 1:
    fail("could not locate bounds-test main anchor")
test = test.replace(main_anchor, test_addition + main_anchor, 1)
main_tail = """  if (packet_result != 0) {
    return packet_result;
  }
  const int size_aware_result = test_size_aware_callback();"""
main_new = """  if (packet_result != 0) {
    return packet_result;
  }
  const int pack_bounds_result = test_pack_output_bounds();
  if (pack_bounds_result != 0) {
    return pack_bounds_result;
  }
  const int size_aware_result = test_size_aware_callback();"""
if test.count(main_tail) != 1:
    fail("could not locate bounds-test main insertion point")
test = test.replace(main_tail, main_new, 1)

manager = manager_path.read_text()
# Match the known Detection() Pack/send sequence without disturbing other
# CommandHandler Pack callsites.
old_detection = """  int size = 0;
  comm_port_->Pack(buf.data(), kMaxCommandBufferSize, (uint32_t *)&size, packet);"""
new_detection = """  uint32_t packed_size = 0;
  const int32_t pack_status =
      comm_port_->Pack(buf.data(), kMaxCommandBufferSize, &packed_size, packet);
  if (pack_status != 0) {
    LOG_ERROR("Detection lidars failed, Pack command failed.");
    return;
  }"""
if manager.count(old_detection) != 1:
    fail("Detection() Pack call anchor did not match exactly once")
manager_new = manager.replace(old_detection, new_detection, 1)

old_send = """  int byte_send = sendto(detection_socket_, (const char*)buf.data(), size, 0,"""
new_send = """  int byte_send = sendto(detection_socket_, (const char*)buf.data(),
                         static_cast<int>(packed_size), 0,"""
if manager_new.count(old_send) != 1:
    fail("Detection() sendto length anchor did not match exactly once")
manager_new = manager_new.replace(old_send, new_send, 1)

# Check likely formatting/line wrapping is syntactically intact by requiring
# the original continuation to remain after the replaced first line.
if "static_cast<int>(packed_size), 0," not in manager_new:
    fail("Detection() sendto replacement verification failed")

# Write backups first, exclusively; never overwrite existing backup content.
for path, backup in zip(targets, backups):
    with backup.open("xb") as stream:
        stream.write(path.read_bytes())

protocol_path.write_text(protocol_new)
test_path.write_text(test)
manager_path.write_text(manager_new)

print("PATCH_0015_APPLIED=1")
print("SDK_HEAD=" + head)
for path, backup in zip(targets, backups):
    print(f"MODIFIED={path.relative_to(root)}")
    print(f"BACKUP={backup.relative_to(root)}")
