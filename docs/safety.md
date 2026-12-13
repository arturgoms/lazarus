# Safety and operating boundaries

- Analyze existing capture files only. The CLI reads `.sr` archives and writes
  optional local JSONL/CSV reports.
- No serial-port discovery, hardware reads, packet transmission, or firmware
  updates are implemented.
- No battery emulation, authentication response, unlock workflow, or fabricated
  telemetry is implemented.
- Unknown payload fields stay raw bytes. Do not use output as a battery safety
  assessment or as a substitute for manufacturer documentation.
- Treat a capture's stated model, hardware source, and probe wiring as unknown
  unless independently documented.
- The toolkit does not include or redistribute firmware binaries. Keep original
  research artifacts outside this source tree.
- Never connect analysis equipment to a battery or aircraft based solely on
  this software or these notes. This project provides no wiring or operating
  instructions.
