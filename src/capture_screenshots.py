"""
Capture genuine headless Chrome screenshots of the running Streamlit dashboard
using Chrome DevTools Protocol (CDP), waiting for each page's unique subheader
and Plotly charts to finish rendering before snapping each PNG.
"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

import websocket


CHROME_PATHS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]

PAGES_TO_CAPTURE = [
    ("Executive Overview", "1. Executive Overview", "01_executive_overview.png"),
    ("Inventory Monitoring", "2. Inventory Monitoring", "02_inventory_monitoring.png"),
    ("Stock-Out Analysis", "3. Stock-Out Risk & Active Alerts", "03_stockout_analysis.png"),
    ("Reorder Point Analysis", "4. Reorder Point & Safety Stock Optimization", "04_reorder_point_analysis.png"),
    ("Sales and Demand Trends", "5. Sales and Demand Trends", "05_sales_demand_trends.png"),
    ("Supplier Performance", "6. Supplier Lead-Time & Risk Performance", "06_supplier_performance.png"),
    ("Data Quality Report", "7. Data Quality Audit & Cleaning Transparency", "07_data_quality_report.png"),
]


def _find_browser() -> Path:
    for p in CHROME_PATHS:
        if p.exists():
            return p
    raise FileNotFoundError("Neither Chrome nor Edge headless browser found.")


def _wait_for_http(url: str, timeout_s: int = 35) -> bool:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.4)
    return False


def _cdp_call(ws: websocket.WebSocket, msg_id: int, method: str, params: dict | None = None) -> dict:
    payload = {"id": msg_id, "method": method, "params": params or {}}
    ws.send(json.dumps(payload))
    while True:
        raw = ws.recv()
        data = json.loads(raw)
        if data.get("id") == msg_id:
            return data


def _eval_js(ws: websocket.WebSocket, msg_id: int, expr: str):
    res = _cdp_call(ws, msg_id, "Runtime.evaluate", {"expression": expr, "returnByValue": True})
    return res.get("result", {}).get("result", {}).get("value")


def capture_all_pages(project_root: Path, st_port: int = 8504, cdp_port: int = 9226) -> list[Path]:
    browser = _find_browser()
    out_dir = project_root / "reports" / "screenshots"
    out_dir.mkdir(parents=True, exist_ok=True)
    user_data_dir = project_root / ".chrome_tmp"
    shutil.rmtree(user_data_dir, ignore_errors=True)
    user_data_dir.mkdir(parents=True, exist_ok=True)

    py_exe = project_root / ".venv" / "Scripts" / "python.exe"
    app_path = project_root / "dashboard" / "app.py"

    st_proc = subprocess.Popen(
        [
            str(py_exe), "-m", "streamlit", "run", str(app_path),
            "--server.port", str(st_port),
            "--server.headless", "true",
            "--browser.gatherUsageStats", "false",
        ],
        cwd=str(project_root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    chrome_proc = None
    saved_files: list[Path] = []
    try:
        if not _wait_for_http(f"http://127.0.0.1:{st_port}/_stcore/health", timeout_s=40):
            raise RuntimeError("Streamlit server did not become healthy.")

        chrome_proc = subprocess.Popen(
            [
                str(browser),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--remote-debugging-port={cdp_port}",
                f"--user-data-dir={user_data_dir}",
                "--window-size=1600,1150",
                "about:blank",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        if not _wait_for_http(f"http://127.0.0.1:{cdp_port}/json/list", timeout_s=20):
            raise RuntimeError("Chrome CDP endpoint did not start.")

        with urllib.request.urlopen(f"http://127.0.0.1:{cdp_port}/json/list", timeout=5) as resp:
            targets = json.loads(resp.read().decode("utf-8"))
        ws_url = next(t["webSocketDebuggerUrl"] for t in targets if t.get("type") == "page")

        ws = websocket.create_connection(ws_url, timeout=30)
        msg_id = 1
        _cdp_call(ws, msg_id, "Page.enable"); msg_id += 1
        _cdp_call(ws, msg_id, "Runtime.enable"); msg_id += 1
        _cdp_call(ws, msg_id, "Emulation.setDeviceMetricsOverride", {
            "width": 1600, "height": 1150, "deviceScaleFactor": 1, "mobile": False
        }); msg_id += 1

        for page_name, unique_marker, filename in PAGES_TO_CAPTURE:
            encoded = page_name.replace(" ", "%20")
            url = f"http://127.0.0.1:{st_port}/?page={encoded}"
            _cdp_call(ws, msg_id, "Page.navigate", {"url": url}); msg_id += 1

            deadline = time.time() + 30
            rendered = False
            while time.time() < deadline:
                state = _eval_js(
                    ws,
                    msg_id,
                    f"""(() => {{
                        const txt = document.body ? document.body.innerText : '';
                        const hasMarker = txt.includes({json.dumps(unique_marker)});
                        const hasBottomBtn = txt.includes('Download');
                        return {{ hasMarker, hasBottomBtn }};
                    }})()""",
                ) or {}
                msg_id += 1
                if state.get("hasMarker") and state.get("hasBottomBtn"):
                    time.sleep(2.5)
                    rendered = True
                    break
                time.sleep(0.5)

            if not rendered:
                print(f"Warning: timed out waiting for full render on {page_name}")

            shot = _cdp_call(ws, msg_id, "Page.captureScreenshot", {"format": "png", "fromSurface": True})
            msg_id += 1
            b64 = shot.get("result", {}).get("data")
            if b64:
                out_file = out_dir / filename
                out_file.write_bytes(base64.b64decode(b64))
                saved_files.append(out_file)
                print(f"Captured {filename} ({out_file.stat().st_size} bytes)")

        ws.close()
    finally:
        if chrome_proc is not None:
            chrome_proc.terminate()
            try:
                chrome_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                chrome_proc.kill()
        st_proc.terminate()
        try:
            st_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            st_proc.kill()
        shutil.rmtree(user_data_dir, ignore_errors=True)

    return saved_files


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    files = capture_all_pages(root)
    print(f"Total screenshots captured: {len(files)}")
