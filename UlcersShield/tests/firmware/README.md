# Pico W host checks

Run `.venv311/Scripts/python.exe -m pytest tests/firmware/test_pico_w.py -q` from the project folder. Checks cover explicit null-fault acquisition, native v2 packet shape, a local HTTP transport, same-packet retries and bounded drops. These checks do not prove RF, ADC or sensor operation.

Optional MicroPython bytecode build: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/test/build_pico_w.ps1` after installing requirements/pico_w.txt. Four application modules compile under mpy-cross 1.29; no UF2 is built or flashed.
