# Changelog

All notable changes to this project are documented here.

## [Unreleased]

## [0.4.5] - Signed commands for the simulated panel and honest publish counts

- The README no longer repeats the paragraph about the other nodes.
- The README says what the broker option does and which machines are reached, counts five scenarios and no longer repeats a paragraph.
- ### Added
- `--allow-network`: one option for a server or broker on another machine.
- Simulated nodes say the contracts version they were built against (`--node-contract` changes it).
- `--panel-key-file`: the simulated panel takes only commands the server signed.
- ### Fixed
- `--drive-server` and the panel checks start only from a disarmed server, leave it disarmed also when they break off, and say when they cannot.
- A mode change during a silence of the nodes is now sent.
- Only this machine is reached without asking, over HTTP and MQTT; redirects are not followed with a token or session.
- A message the broker never confirmed is no longer counted as published.
- The container bench ends with an error when a round failed.
- The energy model shows as many battery modules as configured; a decimal number of modules is refused when read.
- Node bench drivers in folders with spaces start.
- Recordings and scenarios with Unicode line separators inside a text are read.
- The bench closes the server log before removing its folder.
- Test files run on their own and the node check covers every kind of node; documents and the architecture figure corrected.
- ### Changed
- The test counts and figures of the README match what runs now.

## [0.4.4] - The bench no longer touches the arming timetable or real panels

### Fixed

- **`--apply-modes` no longer deletes the arming timetable of the server:** the timetable and the mapping of the panels travel with the definitions, and the document that was there is put back at the end, also when the run fails.
- **The panel check never arms a real panel:** when the server knows any panel besides the simulated one, no mode is chosen.
- **Screenshots in the README:** pictures of this repository running on made-up sample data, with a caption in each of the eight languages.
- The bench turns on `devices.allow_loopback` of the server it starts, so its fake cameras on the loopback are still taken.
- The test count in the READMEs matches the tests that run now.

## [0.4.3] - Stricter recording input and more error tests
- Dependabot proposes dependency updates once a week, grouped.

### Added

- **Tests for the exact limits and wrong values of a recording file and of the delivery to a server:** a reason of exactly the limit and one character more, optional fields of the wrong type, records that are not objects, topics and payloads of the wrong shape, `NaN` and `Infinity`, the size and message limits to the byte, refused messages that do not count, a last line without a line break, `CRLF` and blank lines, a missing file, a folder, bytes that are not text and a mark at the start, a file never written over, the delivery with every answer code and every number of attempts, the token of each node and the addresses that are not a plain origin. No behaviour changes.

- **Tests for the driver of a real server and the node bench against input that is wrong in every way:** error bodies that are not JSON, empty or not an object, a closed port, an answer that is not JSON, a `Date` header that is missing or not a date, a sign-in that asks for a second factor, damaged or repeated alarms, a refused definition of the modes, a failed delivery, a driver that stops, answers noise or never ends, and reports that are damaged, of another bus or joined in either order. No behaviour changes.

### Fixed

- **A recording refuses a number too large for a float (`1e999`) as it refuses `Infinity`, and a payload nested too deep is refused with the usual message naming the line** (the first was played as infinity and the second stopped the program with an error).

- **Joining reports of the node bench refuses a report whose bus is not text** (a list or an object there stopped the program with an error instead of the usual refusal naming the file).
- **The bench against a real server configures its fake cameras again:** they listen on the loopback, so the bench allows it in the server settings of its own temporary data folder.

### Changed

- **The workflows that fetch other repositories try a failed clone again:** up to three attempts with a short wait, so a network hiccup no longer turns the run red.

- The name and e-mail of the author are now in the file headers and at the start of the README.

- **No workflow runs on a timer any more:** the scheduled triggers (and the notice sent to the central dashboard, where there was one) are removed, so GitHub Actions only works on the software of this repository when it changes or when a person starts it.

## [0.4.2] - Simulated equipment and checks kept in step with the contract

- The CI fetches the sibling repositories from the server and the owner it runs on, so it also works on a copy of the ecosystem hosted somewhere else.
- **The floor of the test coverage follows what the tests reach now**, with figures measured by a run of the coverage workflow. No behaviour changes.
- **Tests for the checks of the battery-writing loop themselves:** with a stand-in server and broker, every check passes when the two steps are kept, and a server that takes an order without a fresh proof fails its check. No behaviour changes.
- **Tests for the link of the simulated panel to a broker when the broker, the library or the messages misbehave:** no MQTT library, an address that is not a broker, a broker that cannot be reached or refuses the login, bytes that are not text, commands that need no answer and the wait for the report of the panels.
- **A sweep of the bus faults over many seeds, by phase, that keeps the seeds that failed:** `python -m armor_simulator.fault_sweep --bus <bus> --driver <program> --seeds N` plays every fault of a bus for N seeds, groups the cases by the phase of the node's code they spoil (framing, checksum, range, timing, content) and writes a table (`--md`) and a CSV (`--csv`), never over an existing file. With `--retain FILE` the seeds that failed are kept and played first on the next run, and one is dropped only after it passes. Exit status 0, 1 (a case differs) or 2 (the sweep could not be made). Tests with stand-in drivers for every bus, the retained file (round trip, a file that is not understood is kept) and the command line.

## [0.4.1] - Battery-side current in the simulated inverter, emulated CAN battery frames

- **The bench makes its fake cameras as the administrator:** making a camera is the administrator's in the server now, so the bench signs in with the password it gave the server and uses that session for the cameras, keeping the operator token for the rest.
- **The simulated Voltronic inverter says the battery-side current in the thirteenth field of `QPIGS`**, as a real one does (the PV power over the battery voltage), instead of the current of the panels.
- **A battery emulated over CAN, as a design and a simulation only:** `python -m armor_simulator.pylon_can` prints the frames a Pylontech low-voltage battery would say for a given state, with rules that only ever lower the bank's limits (see `docs/CAN_BATTERY_EMULATION.md`). Nothing opens a CAN interface or sends anything; no inverter has seen these frames.
- **The shared tools read the output of processes as UTF-8:** `tools/status_lights.py`, `tools/sync_manifests.py` and `tools/universal_readme_check.py` are the current copies; on Windows a character outside the code page no longer breaks a check.

## [0.4.0] - Cut or garbled answers retried and differently encoded files read

- **A cut or garbled server answer is retried and reported like an unreachable server**, instead of ending the run with a traceback.
- **Token and password files saved with a byte-order mark are read**, and the node drivers are spoken to in UTF-8 whatever the code page of the console is.
- **The shared project tool is the current one:** the copy follows the shared repository, which now knows the new solar panel node.
- **The shared CI workflow pins the current setup-java action:** the line follows the template of the shared repository.
- **The copy of the shared validator is current:** `tools/armor_ci_validate.py` now also checks with `node --check` that the scripts served to a browser parse, in a repository that has them under `panel/` or `public/`.

## [0.3.9] - A bench that keeps its report, four more bus faults, a refusing panel and shared signed-command vectors

- **The structure generator can write a figure read from the code:** `tools/make_structure.py` resolves `{{fact:NAME|LAST}}` in the descriptions of `docs/structure.json` where the documentation tools are next to the repository, and writes LAST (the figure it had when last written) everywhere else, so a repository still builds on its own.
- **The test counts of the repository structure are read from the code:** the tests, test modules, JSON Schemas and conformance payloads that `docs/structure.json` states are `{{fact:...}}` markers now, so the tree and the picture follow the tests instead of a number typed by hand.
- **The Security and Updates lights of the Project status table follow the evidence ceiling:** they cannot be above what the Hardware row may show for the evidence of the manifest, and Security is never green; the rows that were higher are now orange in the eight READMEs, and `tools/status_lights.py` is the new shared copy.
- **The file tree of the README is drawn from the structure source:** the text tree in the eight READMEs is generated from `docs/structure.json`, the file that also draws the picture, so the two cannot disagree.
- **The Architecture picture rounds its coordinates to two decimals:** the legend positions no longer carry floating-point noise such as 399.9999999999999, so `make_architecture.py --check` gives the same answer on every machine; the shared tool is the one of ARMOR-COMMON.
- **The shared tools of the manifest and the status lights gain an opt-in strict check of the evidence:** `sync_manifests.py` and `status_lights.py` take `--strict-evidence` (off by default; `ARMOR_STRICT_EVIDENCE=1` switches it on for `armor_ci_validate.py`).
- **The bench can keep what it played:** `--report FILE` writes which fault of the bus passed, failed or was not run, and `--merge FILE...` joins several reports into one matrix of bus by fault. The output of a run is unchanged.
- **The bench has four more faults:** an LD2450 stream with a false header between frames (the real frame must still be found), a meter reply of another function (`function`) or with a byte count that says more than the frame holds (`length`), and an alarm loop sampled with a jitter of up to 15 ms. A node whose bench driver is stricter or looser than the documented rules will now fail on them; `--fault` leaves any of them out.
- **The simulated panel can refuse because its commands are off and can take the exit delay:** a panel with `commands_enabled` false answers an arm or a disarm with the refusal `commands_disabled` (the words of the model, not a code of the firmware), and the new behaviour `accept_delayed` goes through `exit_delay` for `exit_delay_s` seconds before it is `armed`; the panel-sync check plays it with the others and treats it as accepting.
- **The check of a signed command is also tried against the shared file of vectors:** when ARMOR-COMMON is next to the repository, every published command must verify with the key the master key gives its node and every refused payload must be refused, so the simulator and the firmware answer to the same oracle. Skipped when that file is not there.
- **The simulated check of a signed command no longer accepts a line break after it:** the closing of the payload, the nonce and the key are matched to the very end of the text (a `$` also matches before a final line break), as the node does, so a command or key with a trailing newline is refused; two tests cover both.

## [0.3.8] - Bench hardening: private broker copy, signed commands on the panel and wider tests of the bench

- **The private copy of the broker is made only when the program is a file:** the bench (`armor_simulator.bench_ci.private_broker`) and `tools/ci_panel_sync.py` copy the broker into their working folder on Linux so that a packaged broker under a security profile can open its configuration, but a name that is not a file (a stand-in in the tests) is used as it is, which the first version of the copy broke. Tests of the copy, of a name that is not a file and of another system.
- **The simulated alarm panel can hold a key and refuse what the server did not sign, and the bench can sign commands:** `armor_simulator.command_signature` makes the key of a node from a master key, signs a command over the exact bytes (`armor-command-v2|`, `nonce` last, then `sig`) and checks a payload the way a node does (signature, a nonce not seen among the last 32, freshness with a clock); `SimulatedPanel(command_key=...)` takes only commands that verify through `handle_raw`, keeps the reason of each one it drops, and the MQTT link of the panel uses it. Without a key nothing changes. Tests with the shared vectors of the contracts, every refusal and the panel.
- **The check of the panel sync against a real server and a real broker starts the broker from a private copy on Linux:** a broker installed from a distribution package can run under a security profile that lets it read only its own folders and then cannot open the configuration of the run ("Unable to open config file"), which stopped the check at once; `tools/ci_panel_sync.py` now copies the program into its working folder first. The same is done by the bench that feeds a real server through a broker (`armor_simulator.bench_ci`), which stopped with "the broker did not happen" for the same reason.
- **The faults that make invalid messages, the exits of the node shim and every refusal of the link of the panel are tried:** the oversized-targets fault on a fixed stream (every Nth reading, zero count, only readings), all the faults repeatable, the shim command for a good run, a driver that fails, the wrong number of readings and a problem found by the check of the node, and the link of the panel to the broker with a stand-in for the broker library (library missing, address that is not a broker, unreachable, silent, a good run, a damaged command ignored). Sixteen tests, no socket and no program started. The floor of the coverage rises to what the run measures (95.0 % of the lines, 93.1 % of the branches).
- **The run of the bench and the corners of the command line are tried with stand-ins:** the bench is run end to end with the server, the broker and the node programs replaced (the environment given to the server, the check each road adds, a server that does not start, a missing client library, a child that has to be killed), and the command line is tried on an interrupted run, the driver of a server, the check of the sync of a panel, an error of the broker and a message that travels only over the broker. Coverage of `bench_ci.py` goes from 50% to 98% and of `cli.py` from 85% to 98%.
- **The publisher on a broker is tried with a stand-in for the client:** a broker that accepts (credentials, sorted compact messages, the count), one that refuses, one that does not answer, one that cannot be reached, a publish that is not taken or refused, publishing before opening, a missing client library and every check of the address of the broker.
- **The battery-writing loop is tried in its parts that need no server or broker:** the fake console, the node that answers arm, execute and cancel (disabled by default, wrong serial, one arm and one execute, an execute for another order, a made-up token), the administrator that signs in and proves themselves again against a server on the loopback, and the wait for a condition.
- **Vision scenarios in files:** `--vision-scenario FILE` plays a JSON file (schema `armor-vision-scenario/1`, documented in `docs/VISION_SCENARIOS.md`) with cameras, their detection zones and their mode profiles (the shape the server hands to the observation service) and a timeline of the arming mode and of objects walking across the picture, and prints the vision events the rules would raise (`armor.vision.event/v1`, one per line, in the contract of the shared vision event). `--check-vision-scenario` validates the file and `--verify-vision` compares the events with the `expect` and `forbidden` rows of the file. A mode with no profile watches every zone. It is a twin of the rules, not of a detector. Two examples in `examples/vision`. Tests: 22 more.

## [0.3.7] - A floor for the test coverage: the workflow `coverage-floor.yml` runs the Python tests under coverage and fails when the lines or the branches fall below `docs/coverage_threshold.json`. Floor of src/armor_simulator: lines 85.5, branches 85

- **A floor for the test coverage:** the workflow `coverage-floor.yml` runs the Python tests under coverage and fails when the lines or the branches fall below `docs/coverage_threshold.json`. Floor of src/armor_simulator: lines 85.5, branches 85.5 (measured 86.21 and 86.32). Raising it is a change of that file, made with a figure measured by the workflow.

- **Tests for the helpers of the bench without Docker:** the two HTTP readers, the waiting loop, the list of checks, the report the command writes, the options that reach the run and the camera checks seen from a stand-in server (one that refuses everything and one that answers as a good one does) are tested on the loopback address, without a server, a broker or a camera.

- **A fake pan-tilt head:** a camera of the file may say `"ptz": true` and then answers the move command of a Hi3510 unit (`/cgi-bin/hi3510/ptzctrl.cgi?-act=left`) with `[Succeed]set ok.` after its login, refuses a wrong login or an action that is not in the table, and keeps the list of the moves it was told. The server bench uses it: the real server finds the head with the login it stores, moves it, stops it by itself, refuses a command that is not in the table, tells a refused login and does not move a camera that has no credentials.

- **The battery-writing loop:** `python -m armor_simulator.bench_ci --battery-loop` starts the real server with `ARMOR_BATTERY_WRITE=1` and runs a simulated gateway node on the broker (`battery_loop.py`) that keeps a FAKE Pylontech console; the node's own switch is off until the bench turns it on. An administrator who has proved themselves again arms an output change, a wrong serial is refused (by the node when arming, by the server when executing), the right one executes and the console changes, the server keeps the difference and offers the restore, which is armed and executed, and an armed order that is withdrawn is never executed. Evidence is the simulator: nothing is written to any battery.

- **The HMI node in the MQTT shim:** `--node hmi` plays the health reports of a wall panel, with a sag of the supply (restart with the reason brownout, the uptime starting again, a last error) into `tests/mqtt_shim.cpp` of ARMOR-NODE-HMI, which writes them with the firmware's own report code; the shim refuses a run that does not show the restart, and the server bench checks that the real server lists the panel as an HMI with the brownout (`--shim-hmi-driver`).

- **The alarm node in the MQTT shim:** `--node alarm` plays the steps of a wired panel (arming away, a door loop that opens, a power cut and the restart that takes the alarm back, the PIN that disarms, arming again) into `tests/mqtt_shim.cpp` of ARMOR-NODE-ALARM, which runs the real zone classifier, panel and message writer; the shim refuses a run in which the panel did not report every phase, and the server bench checks that the real server shows the node armed in away mode (`--shim-alarm-driver`).

- **The solar node in the MQTT shim:** `--node solar` plays the replies of a simulated inverter (text framed by the node's own code) and the console tables of a Pylontech stack, with one round on the battery after a mains loss, into `tests/mqtt_shim.cpp` of ARMOR-NODE-SOLAR; the server bench checks that the real server lists both devices in its solar readings (`--shim-solar-driver`).

- **The MQTT shim, node by node:** `python -m armor_simulator.node_shim --driver PROGRAM --node-id ID --mqtt-url URL` plays the serial stream of the radar modules into `tests/mqtt_shim.cpp` of ARMOR-NODE-RADAR (the real framer, decoder, track builder and message writers of the firmware, built for a computer) and publishes what it prints on a broker with the topics, the payloads and the QoS of the real node. The server bench runs it when it is given `--shim-driver` and a broker, and checks that the node shows in the status of the server. It proves the message code of the node against the real server; the radio, the clock and the broker client of the board are still the board's. The electrical node has its own (`--node electrical`: the Modbus replies of the meter bus into the real PZEM decoder and message writer of ARMOR-NODE-ELECTRICAL; the server bench checks that its meters show in the readings of the server). Tests: 9 more.
- **The server bench plays fake IP cameras too:** two cameras on the loopback (a walker, and one that answers an error on purpose) are configured in the built server through its own route; the preview of the first reaches the console through a ticket as a real PNG, the second is a clean refusal and the server goes on. It proves the code path of the picture, not any real camera.

## [0.3.6] - A recording of the HTTP reports is played in the bench too: examples/recordings/httproutes.jsonl holds the report of an alarm panel, a meter, a solar inverter and battery and a network node as a server copies them, and one... (and 3 more changes)

- **A recording of the HTTP reports is played in the bench too:** `examples/recordings/http_routes.jsonl` holds the report of an alarm panel, a meter, a solar inverter and battery and a network node as a server copies them, and one alarm report the server refused (the siren sounding outside the alarm phase); the bench plays it twice against the real server, once with the refused one left out (the panel and the meter show) and once with it (refused again for the same reason). Tests: 2 more.
- **The buses of the field nodes, played into the real firmware code:** `python -m armor_simulator.node_bench --bus ld2450|pzem|pylontech|alarm-loop|hmi-feed --driver PROGRAM` generates the traffic of one bus (the serial stream of the LD2450 radar modules, the Modbus replies of the PZEM meters, the console of a Pylontech stack, the voltage of a wired alarm loop, the live channel of the panel), spoils it on purpose (noise, cut or garbled frames, flipped bits, exceptions, silence, impossible values, bounce, a cut or shorted wire, oversize frames) and compares what the driver answers with what it must answer. The drivers (`tests/sim_bench.cpp` in each node repository) are built from the core files of the firmware, with no board and no ESP-IDF. `--record` and `--replay` keep and repeat a set of cases (`docs/NODE_BENCH.md`).
- **The virtual bench without Docker:** `python -m armor_simulator.bench_ci --server-dir ../ARMOR-SERVER` starts a built server on a free loopback port, feeds it over HTTP (and through a Mosquitto broker when one is installed), refuses impossible readings, survives a message sent twice and a slow link, and plays a recording of the traffic of a server (`examples/recordings/incident.jsonl`) again, checking the status of the server at each step. The workflow `Simulation bench` runs it on every push and once a week.
- **A recording made by a server is played too:** each line may carry `at` (when the server received the message), `accepted` (false when it refused it) and `reason`, all checked and left out of what is emitted; the refused messages are played as they came, so that the same refusal happens again, and `--replay-accepted-only` leaves them out. The format stays one `topic` and `payload` per line, so every earlier recording still plays.

## [0.3.5] - The launchers find the shared repository through ARMORCOMMONDIR: build, build-test, test and run (.sh and .bat) use the folder named by that variable when it is set and the sibling ARMOR-COMMON folder otherwise, so a checkout... (and 2 more changes)

- **The launchers find the shared repository through `ARMOR_COMMON_DIR`:** `build`, `build-test`, `test` and `run` (`.sh` and `.bat`) use the folder named by that variable when it is set and the sibling `ARMOR-COMMON` folder otherwise, so a checkout with another layout builds without changing a file.
- **Fake IP cameras over HTTP:** `--camera-port PORT` (with `--camera-config`, `--camera-host`, `--camera-allow-network`, `--camera-password-file`, `--camera-seconds`) plays cameras that answer their snapshot address with a grey PNG that changes like a scene (`still`, `walker`, `flicker`, `dark`, `waving-tree`), with an optional Basic or Digest (MD5 or SHA-256) login and faults on purpose (an error status, a body that is not a picture, an empty or oversize body, a late answer), so the server's camera preview and the code that fetches pictures can be tried without a camera. It is read only, listens on the loopback unless told otherwise, speaks no RTSP and keeps the password out of the settings file (`docs/FAKE_CAMERAS.md`). Tests: 253 (before 236).
- **The examples, the help and the bench script point at port 18080:** the server of every way of running A.R.M.O.R. is now on 18080 (the Docker stack used 8080), so `--server-url http://127.0.0.1:18080` and `ARMOR_SIM_SERVER_URL` in the bench container say the same as the installer of the CM5.

## [0.3.4] - A virtual bench for Docker, the serial line of the energy meters, the other node types, an MQTT output, several nodes at once and people walking across them

- **Walks along a polyline in an alarm scenario:** the new `walk` event moves one or more people along 2 to 32 points of a node at a set speed (the radial speed of each track is worked out from the positions), with `examples/alarm/walk-across-two-nodes.json`.
- **Several nodes at once:** `--nodes north-1,south-1` simulates up to eight radar nodes and the scenario `relay` hands one walker from node to node.
- **The other nodes:** `--info` (what a node says about itself), `--alarm-node ID` (a simulated alarm panel that arms, counts down, sounds and disarms) and `--network-node ID` (a simulated network watcher whose devices come and go); the alarm and network messages are also delivered to `/api/v1/alarm/state` and `/api/v1/network/state`, and `--validate` checks them.
- **Publishing on an MQTT broker:** `--mqtt-url` (with `--mqtt-user`, `--mqtt-password-file`, `--mqtt-allow-network`) also publishes every message with its topic, so the MQTT road of the server can be exercised; the broker must be on this machine or a private network unless allowed, and `paho-mqtt` is an optional extra.
- **Parity with the conformance vectors:** tests compare the fields and types of the telemetry, health, info, alarm and network messages with the vectors of ARMOR-COMMON, and the contract accepts all of them. With `ARMOR_FIRMWARE_SAMPLES` naming the output of the radar firmware's `emit_samples` (built on the host), the same comparison is made with what the real serialiser prints; a tiny broker on the loopback checks the publishing with the real `paho-mqtt` client.
- **The battery stack reuses the reading of the inverter** of the same sample instead of working it out twice.
- **A virtual bench: simulated nodes delivering to the server in real time, from a container:** the `Dockerfile` of the simulator and `docker/bench.sh` run 1 to 8 nodes (`bench-1`...) side by side, round after round, with the scenario, the light, the interval, the solar and electrical messages and a repeatable fault chosen by `ARMOR_SIM_*` variables; the ingest token comes from the environment or a file and is never on a command line, a failed round (the server restarting) is retried, and `ARMOR_SIM_DRY_RUN=1` prints the commands. Tests: 5 in `tests/test_bench_script.py` (the commands are parsed by the real command line, the refusals, a round delivered to a local server).
- **The serial line of the energy meters, over TCP:** `--meter-bus-port PORT` (with `--meter-bus-config`, `--meter-bus-host`, `--meter-bus-allow-network`, `--meter-bus-seconds`) answers Modbus-RTU requests like a PZEM-004T v3 (AC) and a PZEM-017 (DC) answer them, with the readings of `--electrical`, so the code that reads the meters can be tried without one. It is read only (the writes and the reset of the energy counter are refused and counted), a frame with a bad CRC gets no answer, and the meters, their thresholds and the faults (a silent meter, a garbled reply, an exception) live in a JSON file (`docs/METER_BUS.md`). It listens on the loopback unless told otherwise. Without the new options the output is the same, byte for byte. Tests: 210 (before 182).

## [0.3.3] - A run can be recorded and played again and the delivery to a server can be spoiled with latency, drops or duplicates

- **A run can be recorded and played again:** `--record FILE` also writes every emitted message to a JSON-lines file (an existing file is never overwritten) and `--replay FILE` emits the messages of such a file instead of generating them; faults, `--validate` and delivery to a server still apply to a replay. A recording that has a bad line, a value that is not JSON (NaN, Infinity), a topic outside `armor/` or more than 64 MiB is refused whole. Without the new options the output is the same, byte for byte.
- **The delivery to a server can be spoiled, not only the messages:** `--http-fault latency|drop|duplicate` (with `--http-fault-every`, `--http-latency-ms`) makes every Nth message arrive late, never be sent or be sent twice, to test how the server and its clients cope with a bad link; it needs `--server-url` and is off by default, and the end of the run says how many messages were affected.
- Tests: 182 (before 174).

## [0.3.2] - The panel sync is checked in the CI against a real server and a real broker

- **The panel sync is checked in the CI against a real server and a real broker.** `panel-sync.yml` (a workflow of its own, off with the variable `ARMOR_PANEL_SYNC=off`) installs Mosquitto, builds the ARMOR-SERVER of the main branch and runs `tools/ci_panel_sync.py`: the simulated panel answers each command (accepts, refuses, stays silent) and `--verify-panel-sync --verify-panel-map` compares the report of the server for every mode and for the choices of the owner with what must be true. The script starts and stops both programs on loopback ports and deletes its folder; it is tested for what it does without them.

## [0.3.1] - A check of how the arming modes reach the panels, against a real server

- **A check of how the modes reach the panels, against a real server:** `--verify-panel-map` (with `--verify-panel-sync`, and an administrator account) plays the choices of the owner in the arming modes of the server: a mode that arms another profile (home arms `away`), the list with only this panel, an empty list (no panel is asked) and a list that names a panel that does not exist (a failed panel, nobody else asked), compares the answers with what must be true, and puts the document of the modes back as it was. Tests: 169 (before 163).

## [0.3.0] - A simulated panel and a check of the panel sync and of its alarm against a real server

- **The panel sync check also looks at the alarm centre:** after each step it asks the server for its alarms and requires exactly one open alarm `mode_panel_sync_failed` (high, not silent) when the panel refused or stayed silent, and none when it accepted.
- **A simulated alarm panel and a check of the panel sync of a real server:** `--verify-panel-sync` connects a simulated ARMOR-NODE-ALARM panel to the broker of the server (`--mqtt-url`) and, for each behaviour of the panel (accepts, refuses, never answers) and each mode (away, home, night), chooses the mode through Studio's own routes and compares the report of the server (`panel_sync`) with what must be true: the server defends the mode whatever the panel does, the panel is asked for the profile of the mode (away, stay, night) and for nothing else, and the report says confirmed only when the panel accepted. The panel model, the check and a model of the server that is broken on purpose in several ways are covered by `tests/test_panel_sim.py`.

## [0.2.9] - Alarm scenarios checked against a real server, with the arming modes and expectations that name a zone

- **Expectations that name a zone can be checked against a real server:** the alarm of the server for a radar track names the node and not the zone, so with `--drive-server` an expectation with `zone` is now checked at the node that sees that zone (the log says so) instead of never matching; a scenario that expects an alarm in one zone and forbids it in another zone of the same node in overlapping seconds is refused with exit 2, because the server cannot tell them apart.
- **The scenarios with modes are checked against a real server:** `--drive-server` plays an alarm scenario against an ARMOR-SERVER that has the arming modes on: the `mode` events (and the changes of the calendar) become orders to `POST /api/v1/mode`, the telemetry goes to the ingest routes in real time, and the alarms the server raised are compared with the expectation of the file. A scenario can say what home and night defend in a real server (`server_modes`) and, with `--apply-modes`, the simulator defines it there; the account's password comes only from the environment or a file, and a PIN for a change that defends less is given the same way. A forbidden alarm can now name a node. A ninth example, `arming-modes-server.json`, was played against the real server and held. A scenario file played without `--drive-server` behaves as before.

## [0.2.8] - Alarm scenarios in files with their expected answers and realistic solar and electrical data

- **Alarm scenarios in files:** `--alarm-scenario FILE` plays a JSON file (schema `armor-alarm-scenario/1`, documented in `docs/ALARM_SCENARIOS.md`) with a timeline of events: people who cross several zones one after another, a pet, wind, a sensor that is stuck, noisy, drifting or dead, a node that loses its link, a mains outage and the mode of the system, also by the calendar (home, away, night). The file may say what the system is expected to answer (which alarms, in which order, in which window of time, which ones must not happen); `--verify-alarms` compares the alarms a server raised with it and exits 1 when they differ, so the files serve as test cases for the server. `--check-alarm-scenario` only validates. The reading is strict and refuses the whole file at the first thing that is not understood. Eight examples are in `examples/alarm/`.
- **Realistic solar and electrical data:** `--energy` (with `--energy-config`, `--energy-days`, `--energy-step-s`) emits an inverter, a battery stack and an electrical node from a real-time model: a sun with clouds, a house that eats by the hour, a tariff, a Pylontech-style battery with cycles and a meter with noise and holes. Deterministic for a seed; every setting lives in a JSON file (`docs/ENERGY_MODEL.md`). Tests check that there is no production at night, the state of charge stays between its limits, the energy balances at every step and the counters never go down.
- Both are opt-in: without the new options the output is byte for byte what it was. Tests: 127 (before 63).

## [0.2.7] - The lights of Project status follow the evidence of the manifest and the pictures of the README from shared tools

- **The lights of Project status follow the evidence of the manifest:** the manifest says how far the repository has been shown to work (`evidence`: `host-test`, `simulator`, `bench` or `field`) and the validator fails when a light is above what that evidence and the maturity allow (`tools/status_lights.py`), so a green that never ran on real hardware cannot come back.
- **The layout of the README is checked in the CI:** the validator runs the shared `tools/universal_readme_check.py` and fails when the README differs from the universal layout.
- **The pictures of the README come from shared tools:** `tools/make_architecture.py` draws `images/architecture.svg` from `docs/architecture.json` and `tools/make_structure.py` draws the Repository Structure (the text tree and the animated picture) from `docs/structure.json`; both measure every text, and `--check` fails when a picture, its description or the code it points to disagree. They are vendored from ARMOR-COMMON like the shared CI checks.

## [0.2.6] - A node of 270 degrees and `--fault-topic`

- **A node of 270 degrees:** the three sensors face -75, 0 and +75 degrees (neighbours overlap by 45 degrees; only the 90 degrees behind the node are blind), like the radar node, instead of a 90 degree corner. `speed_mm_s` is now the radial speed seen by the sensor, negative when the object comes closer, instead of a constant per scenario.
- The repository has a security policy, a code of conduct, a contributing guide and a support file.
- The banner follows the animated style of the ecosystem banners, with the name, the kind and the technologies of the project.
- **`--fault-topic`** limits a fault to the radar node's telemetry, its health, the solar readings or the electrical node's, so one node can fall silent while the others go on talking; the count of `--fault-every` is of that kind, and a kind with nothing to spoil is refused.

## [0.2.5] - A night that is dark, dates the server believes, and tracks like the firmware sends them

- **`--light cycle` has a real night** and the same day as the solar and electrical sources (240 samples), from 0.3 lux to about 50 000 at noon; before the "night" was 4 000 lux and the sun rose ten times a day, so the day/night profile was never exercised.
- **`--start-ms`** dates the samples (`now` or a number); with the default `0` runs stay identical, but the server replaces such dates by its own clock, so `out-of-order` only means something with a real date. `--per-node-token` sends the token the strict server derives for each node; `--ingest-token-file` and `ARMOR_INGEST_TOKEN` keep the token out of the process list.
- **Tracks as the firmware sends them:** positions and speed are whole numbers, and a track keeps its id for as long as its object is in the scene (it was renumbered when another one left). The docstring says the angles are -45, 0 and +45 and that the real node is a 270 degree one.
- **One battery voltage:** the inverter and the battery stack agree (the inverter used to read up to 3 V above the sum of the cells).
- After delivering invalid messages the simulator says how many the server refused and how many it accepted; a URL with a hidden password or a fragment is refused; the 401 message names the right option; `--validate` says which message failed instead of a traceback; combinations that do nothing (`flapping` with no health messages, a fault every 0) are refused.
- Tests: 36 (before 31).

## [0.2.4] - Publisher fix

- Fix in the publisher, with a test.

## [0.2.3]

- A GitHub Actions CI baseline (`.github/workflows/ci.yml`): validates the manifest, the version, CHANGELOG.md's heading, the seven README translations' structure and its own local Markdown links, then runs this project's real build/test through `tools/armor_project_tool.py build-test .` (vendored from ARMOR-COMMON, alongside `tools/armor_ci_validate.py` and `tools/_armor_readme_parity.py`, which do the manifest/docs checking).
- **One day for every simulated source** (`cycle.py`): the solar and the electrical readings take the phase of a sample and the window of the mains outage from the same place, so they can never disagree about when the mains fail; a test compares them over three days.
- **A refusal says what to check:** a 401 or 403 names the ingest token, a 404 the server address, a 422 the contract, a 429 the rate limit; a 4xx is a settings problem and is still final, never retried.

## [0.2.2] - An electrical node

- `--electrical` also emits the three channels of an electrical node (the grid input, a water heater and a DC bus: voltage, current, power, energy, frequency, power factor) over a fast day, with a mains outage, a spell of high voltage and a meter alarm, so that the alarms of the electrical nodes can be seen; `--validate` runs them through ARMOR-COMMON and `--server-url` delivers them to `POST /api/v1/electrical/readings`. 28 tests.

## [0.2.1] - Solar equipment

- `--solar` also emits an inverter and a two-module battery stack (fifteen cells each, with capacities) over a fast day of 240 samples, with a mains outage late in the day; the messages are checked with `--validate` against the solar contract of ARMOR-COMMON and delivered to `/api/v1/solar` with `--server-url`. Tests: 26 (was 24).

## [0.2.0]

- Scenarios (`patrol`, `crossing`, `two-intruders`, `empty`), repeatable faults and `--validate` against ARMOR-COMMON.
- Careful HTTP delivery: plain origins only, 4xx stops, 5xx and network errors retry.
- 24 tests, including a local HTTP server.
