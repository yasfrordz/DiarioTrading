import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server


class RutaSyncTest(unittest.TestCase):
    def test_post_mt5_sync_existe(self):
        with tempfile.TemporaryDirectory() as tmp:
            srv, port, _ = server.create_server(data_dir=Path(tmp))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/mt5/sync", data=b"{}", method="POST"
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req, timeout=5)
                # Sin cuenta destino: debe validar (400), no responder 404
                self.assertEqual(ctx.exception.code, 400)
                self.assertIn("cuenta", json.load(ctx.exception)["error"].lower())
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
