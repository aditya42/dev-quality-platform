"""One bounded shard. Return only measured results, never raw logs or credentials."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from xml.etree import ElementTree

import uvicorn
from quality.catalog import CASES

ROOT = Path(__file__).resolve().parent


def outcome(directory, method, code):
    cases = [node for path in Path(directory).glob("*.xml")
             for node in ElementTree.parse(path).iter("testcase")]
    if len(cases) != 1 or cases[0].get("name") not in (method, method + "()"):
        return "ERROR"
    case = cases[0]
    if case.find("failure") is not None:
        return "FAIL"
    if code or case.find("skipped") is not None or case.find("error") is not None:
        return "ERROR"
    return "PASS"


def run_case(key, base):
    adapter, method, _ = CASES[key]
    with tempfile.TemporaryDirectory() as out:
        if adapter == "junit":
            command = ["java", "-jar", str(ROOT / "junit.jar"), "execute",
                       "--class-path", str(ROOT), "--select-method", "ShopTest#" + method,
                       "--reports-dir", out, "--fail-if-no-tests"]
        else:
            command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                       str(ROOT / "checks.py") + "::" + method, "--junitxml=" + out + "/case.xml"]
        env = {k: os.environ[k] for k in ("PATH", "HOME", "PLAYWRIGHT_BROWSERS_PATH", "JAVA_HOME")
               if k in os.environ}
        try:
            proc = subprocess.run(command, env={**env, "QA_FIXTURE": base},
                                  stdout=subprocess.DEVNULL, stderr=sys.stderr, timeout=60)
            return outcome(out, method, proc.returncode)
        except (OSError, subprocess.TimeoutExpired, ElementTree.ParseError):
            return "ERROR"


def execute(ids):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("quality.shop:app", log_level="error", access_log=False))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        for _ in range(200):
            if server.started:
                break
            time.sleep(.05)
        if not server.started:
            raise RuntimeError("fixture unavailable")
        try:
            for key in ids:
                start = time.monotonic()
                cpu = os.times()
                result = run_case(key, "http://127.0.0.1:" + str(sock.getsockname()[1]))
                end = os.times()
                yield {"id": key, "status": result, "seconds": round(time.monotonic()-start, 4),
                       "cpu": round(end.children_user + end.children_system -
                                    cpu.children_user - cpu.children_system, 4)}
        finally:
            server.should_exit = True
            thread.join(timeout=3)


if __name__ == "__main__":
    print(json.dumps(list(execute(sys.argv[1:]))))
