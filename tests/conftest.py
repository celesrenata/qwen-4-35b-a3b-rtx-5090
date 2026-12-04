import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import foxfire_env  # noqa: E402,F401  (registers foxfire_* packages and tools/recon on sys.path)
