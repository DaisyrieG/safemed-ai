"""SafeMed AI Unified Launcher.

Runs both the FastAPI backend and React frontend concurrently with a single command:
    python run.py

Features:
- Loads root and backend .env variables.
- Auto-installs frontend dependencies if node_modules is missing.
- Launches the backend on http://127.0.0.1:8000 and frontend on http://localhost:8443.
- Waits for backend health and auto-opens the browser.
- Cleanly shuts down both servers on Ctrl+C (SIGINT).
"""

import os
import sys
import time
import shutil
import signal
import subprocess
import threading
import urllib.request
import webbrowser
from typing import Optional

os.environ["PYTHONUNBUFFERED"] = "1"

ROOT_DIR = os.path.abspath(os.path.dirname(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
FRONTEND_DIR = os.path.join(ROOT_DIR, "frontend")
ROOT_ENV = os.path.join(ROOT_DIR, ".env")
BACKEND_ENV = os.path.join(BACKEND_DIR, ".env")

BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = 8000
FRONTEND_PORT = 8443
BACKEND_URL = f"http://{BACKEND_HOST}:{BACKEND_PORT}"
FRONTEND_URL = f"http://localhost:{FRONTEND_PORT}"


def log(msg: str):
    print(msg, flush=True)


def load_env():
    """Syncs and loads environment variables from .env files."""
    if os.path.isfile(ROOT_ENV) and not os.path.isfile(BACKEND_ENV):
        try:
            shutil.copy2(ROOT_ENV, BACKEND_ENV)
            log("[Launcher] Synced root .env to backend/.env")
        except Exception as exc:
            log(f"[Launcher] Warning copying .env: {exc}")

    env_path = ROOT_ENV if os.path.isfile(ROOT_ENV) else BACKEND_ENV
    if os.path.isfile(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k, v = k.strip(), v.strip().strip("'\"")
                        if k and k not in os.environ:
                            os.environ[k] = v
            log(f"[Launcher] Loaded environment configuration from '{os.path.basename(env_path)}'")
        except Exception as exc:
            log(f"[Launcher] Warning parsing .env: {exc}")


def wait_for_backend(timeout: float = 75.0) -> bool:
    """Polls backend health check endpoint until it responds with 200 OK."""
    health_url = f"{BACKEND_URL}/api/health"
    start_time = time.time()
    last_tick = start_time
    while time.time() - start_time < timeout:
        try:
            req = urllib.request.Request(health_url, headers={"User-Agent": "SafeMed-Launcher"})
            with urllib.request.urlopen(req, timeout=2.0) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
        now = time.time()
        if now - last_tick >= 5.0:
            elapsed = int(now - start_time)
            log(f"[Launcher] Loading models and starting services... ({elapsed}s)")
            last_tick = now
        time.sleep(1.0)
    return False


def terminate_process(proc: Optional[subprocess.Popen], name: str):
    """Terminates a process and any child processes cleanly."""
    if proc is None or proc.poll() is not None:
        return
    log(f"[Launcher] Stopping {name} (PID {proc.pid})...")
    try:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            proc.terminate()
            proc.wait(timeout=3)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def pipe_output(stream, prefix: str):
    """Reads lines from a subprocess stream and prints them with a prefix."""
    try:
        for line in iter(stream.readline, ""):
            line_str = line.strip()
            if line_str:
                log(f"[{prefix}] {line_str}")
    except Exception:
        pass


def resolve_python_executable() -> str:
    """Prefers the repository .venv Python (avoids global Python 3.13/pyarrow conflicts)."""
    candidates = [
        os.path.join(ROOT_DIR, ".venv", "Scripts", "python.exe"),
        os.path.join(ROOT_DIR, ".venv", "bin", "python"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return sys.executable


def main():
    log("=" * 70)
    log("   SafeMed AI — Clinical Decision Assistant System Launcher")
    log("=" * 70)

    load_env()

    # Verify npm is installed
    npm_cmd = shutil.which("npm.cmd") if os.name == "nt" else shutil.which("npm")
    if not npm_cmd:
        log("[Launcher] Error: 'npm' was not found on PATH. Please install Node.js.")
        return 1

    # Check frontend node_modules
    node_modules_dir = os.path.join(FRONTEND_DIR, "node_modules")
    if not os.path.isdir(node_modules_dir):
        log("[Launcher] frontend/node_modules not found. Installing frontend dependencies...")
        install_res = subprocess.run([npm_cmd, "install"], cwd=FRONTEND_DIR, shell=(os.name == "nt"))
        if install_res.returncode != 0:
            log("[Launcher] Error: 'npm install' failed.")
            return 1

    backend_proc: Optional[subprocess.Popen] = None
    frontend_proc: Optional[subprocess.Popen] = None

    def handle_exit(signum=None, frame=None):
        log("\n[Launcher] Shutting down SafeMed AI...")
        terminate_process(backend_proc, "Backend")
        terminate_process(frontend_proc, "Frontend")
        log("[Launcher] SafeMed AI has stopped. Goodbye!")
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_exit)
    signal.signal(signal.SIGTERM, handle_exit)

    # 1. Start Backend API
    python_exe = resolve_python_executable()
    log(f"[Launcher] Starting Backend API on {BACKEND_URL} using {python_exe}...")
    backend_cmd = [
        python_exe,
        "-u",
        "-m",
        "uvicorn",
        "src.api.app:app",
        "--host",
        BACKEND_HOST,
        "--port",
        str(BACKEND_PORT),
    ]
    backend_proc = subprocess.Popen(
        backend_cmd,
        cwd=BACKEND_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=os.environ.copy(),
    )
    t_back = threading.Thread(target=pipe_output, args=(backend_proc.stdout, "Backend"), daemon=True)
    t_back.start()

    # 2. Start Frontend Dev Server
    log(f"[Launcher] Starting Frontend Dev Server on {FRONTEND_URL}...")
    frontend_cmd = [npm_cmd, "run", "dev"]
    frontend_proc = subprocess.Popen(
        frontend_cmd,
        cwd=FRONTEND_DIR,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        shell=(os.name == "nt"),
        env=os.environ.copy(),
    )
    t_front = threading.Thread(target=pipe_output, args=(frontend_proc.stdout, "Frontend"), daemon=True)
    t_front.start()

    # 3. Wait for backend to be ready
    log("[Launcher] Waiting for services to initialize...")
    if wait_for_backend(timeout=30.0):
        log("\n" + "=" * 70)
        log("  ✓ SafeMed AI is ONLINE and ready!")
        log(f"    - Web Application: {FRONTEND_URL}")
        log(f"    - Backend API:     {BACKEND_URL}")
        log(f"    - API Docs:        {BACKEND_URL}/docs")
        log("=" * 70)
        log("  Press Ctrl+C to terminate both servers.\n")
        try:
            webbrowser.open(FRONTEND_URL)
        except Exception:
            pass
    else:
        log("[Launcher] Warning: Backend took longer than 30s to respond to health check.")
        log(f"[Launcher] You can still check: {FRONTEND_URL}")

    # Keep main process alive
    try:
        while True:
            time.sleep(1.0)
            if backend_proc.poll() is not None:
                log("[Launcher] Backend exited unexpectedly.")
                break
            if frontend_proc.poll() is not None:
                log("[Launcher] Frontend exited unexpectedly.")
                break
    except KeyboardInterrupt:
        pass
    finally:
        handle_exit()

    return 0


if __name__ == "__main__":
    sys.exit(main())
