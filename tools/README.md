# iPC tools

PC programs and tests for the controller.

The controller itself is driven from its touchscreen, the text port (`docs/text-port-commands.md`) or Modbus (`docs/modbus-register-map.md`). Nothing here is needed to run it.

## What you need

| For | Needs |
| --- | --- |
| Screen previews (run once before the settings test) | A shell, `gcc`, `ar`, and Python 3 with Pillow |
| `mb.sh` | `bash`: Linux, macOS, or Git Bash on Windows. Nothing to install |
| The tests | `gcc` and a shell: Linux, macOS, or Git Bash on Windows. The Modbus test also needs `bash` |

Run every command from the repository root. To build the preview library and run the settings test:

```sh
tools/ui-preview/build.sh && tools/cfg-test/run.sh
```

## Programs

| Folder | Run | What it does |
| --- | --- | --- |
| `modbus-test/` | `tools/modbus-test/mb.sh <IP>` | Reads and writes Modbus registers and coils from a shell |

## Tests

Each test compiles the firmware's own source file on the PC and runs it. None needs a board.

| Folder | Run | What it checks |
| --- | --- | --- |
| `ctrl-test/` | `tools/ctrl-test/run.sh` | The AUTO control step, `ctrl.c`, against a model of the pumping line: setpoint steps, pump off and helium off (AUTO stays on and recovers), a slipping drive and room air (AUTO stays on, the valve winds fully open), the refusals on starting AUTO, the PID zones and the Deadband |
| `cfg-test/` | `tools/cfg-test/run.sh` | The settings store, the saved valve position and the trend slots, against a flash held in RAM. It links the LVGL library that `tools/ui-preview/build.sh` builds, so run that first |
| `modbus-test/` | `tools/modbus-test/run.sh` | The Modbus server and the register map, then `mb.sh` against it over TCP. With `pymodbus` installed it also runs `client.py` |
| `baro-test/` | `tools/baro-test/run.sh` | The Pressure 21 Click conversion and its plausibility window |

The simulator's tests are in [`simulator/README.md`](../simulator/README.md) and the Frappy driver's in [`secop/README.md`](../secop/README.md).

## Builds

| Folder | Run | What it does |
| --- | --- | --- |
| `ui-preview/` | `tools/ui-preview/build.sh` | Renders the screens to PNG files in `tools/ui-preview/out/`, with the real settings store over a flash held in RAM. It also checks that the LVGL heap returns after opening and leaving screens |

`fw-inc.sh` lists the firmware's include folders for these host builds and the simulator build.
