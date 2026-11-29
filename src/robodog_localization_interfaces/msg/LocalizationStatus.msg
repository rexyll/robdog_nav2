# Stable estimator mode values.
uint8 MODE_UNSPECIFIED=0
uint8 MODE_INPUT_24=1
uint8 MODE_OUTPUT_30=2

# Stable reset phase values; aligned with ResetPhase in localization core.
uint8 PHASE_UNINITIALIZED=0
uint8 PHASE_TRACKING=1
uint8 PHASE_RESETTING=2
uint8 PHASE_WAITING_FOR_INITIALIZATION=3
uint8 PHASE_FAULTED=4

builtin_interfaces/Time stamp
uint64 epoch
uint8 mode
uint8 phase
bool output_enabled
bool backend_connected
bool reset_backend_available
string active_request_id
string last_error_code
