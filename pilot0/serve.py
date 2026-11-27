"""Launch all three reference services as independent local processes."""

import os
import subprocess
import sys
import time

SERVICES = {"etn": 8001, "acp": 8002, "anx": 8000}


def main():
    processes = []
    try:
        for service, port in SERVICES.items():
            processes.append(subprocess.Popen([
                sys.executable, "-m", "uvicorn", f"pilot0.{service}:app",
                "--host", "127.0.0.1", "--port", str(port),
            ], env=os.environ))
        print("ANX dashboard: http://127.0.0.1:8000", flush=True)
        while all(process.poll() is None for process in processes):
            time.sleep(0.3)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


if __name__ == "__main__":
    raise SystemExit(main())
