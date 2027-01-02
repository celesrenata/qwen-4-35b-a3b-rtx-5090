set -eu
python3 -B preflight.py
/nix/store/8pkczgiqdxnjliiq54dyqagaw0gys061-python3-3.14.10-env/bin/python -B test_wire.py
cd /tmp/opencode/starfire/stq4468/port
/nix/store/8pkczgiqdxnjliiq54dyqagaw0gys061-python3-3.14.10-env/bin/python -B "$OLDPWD/launch.py" --help >/dev/null
