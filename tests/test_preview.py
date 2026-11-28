"""Check saved-result preview without starting MATLAB or requiring ART."""
import importlib.util
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("art_server", ROOT / "app/server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)

class PreviewTest(unittest.TestCase):
    def test_saved_preview_without_solver(self):
        with tempfile.TemporaryDirectory() as directory:
            original_runtime, original_art = server.RUNTIME, server.ART
            server.RUNTIME = Path(directory)
            server.ART = Path(directory) / "missing_ART"
            httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            base = "http://127.0.0.1:" + str(httpd.server_address[1])
            try:
                request = Request(base + "/api/verification", data=b"{}",
                                  headers={"Content-Type": "application/json", "X-ART-Client": "local"})
                with urlopen(request, timeout=10) as response:
                    state = json.load(response)
                self.assertEqual(len(state["results"]), 16)
                self.assertEqual({r["station"] for r in state["results"]}, {"ARTU"})
                self.assertEqual(len({r["time"] for r in state["results"]}), 4)
                self.assertEqual({r["el"] for r in state["results"]}, {3, 10})
                self.assertEqual({r["az"] for r in state["results"]}, {0, 90})
                with urlopen(base + "/api/stations/download", timeout=10) as response:
                    station_file = Path(directory) / "download.mat"
                    station_file.write_bytes(response.read())
                self.assertEqual(server.read_stations(station_file)[0]["id"], "ARTU")
                for page in ["/", "/app.js", "/plot.html", "/plot.js", "/style.css", "/land.json"]:
                    with urlopen(base + page, timeout=10) as response:
                        self.assertEqual(response.status, 200)
            finally:
                httpd.shutdown()
                httpd.server_close()
                thread.join(timeout=5)
                server.RUNTIME, server.ART = original_runtime, original_art

if __name__ == "__main__":
    unittest.main()
