#!/usr/bin/env python3
"""Suite de pruebas unitarias e integración (stdlib unittest) para YasFroRdz v0.18.5."""
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import mt5_sync
import server


class _FakeDeal:
    def __init__(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)


class _FakeAccountInfo:
    login = 777888
    server = "Broker-Test"
    balance = 12000.0
    currency = "USD"
    name = "Test Trader"


class _FakeMT5:
    DEAL_ENTRY_IN = 0
    DEAL_ENTRY_OUT = 1
    DEAL_ENTRY_INOUT = 2
    DEAL_ENTRY_OUT_BY = 3
    DEAL_TYPE_BUY = 0
    DEAL_TYPE_SELL = 1
    DEAL_TYPE_BALANCE = 2
    DEAL_TYPE_CREDIT = 3
    DEAL_TYPE_CHARGE = 4
    DEAL_TYPE_CORRECTION = 5
    DEAL_TYPE_BONUS = 6

    def __init__(self, deals):
        self._deals = deals

    def initialize(self, **kw):
        return True

    def shutdown(self):
        pass

    def account_info(self):
        return _FakeAccountInfo()

    def history_deals_get(self, *args, **kwargs):
        return self._deals

    def last_error(self):
        return (0, "Success")


def _create_legacy_v013_db(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    try:
        conn.executescript(
            """
            CREATE TABLE accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                account_type TEXT NOT NULL DEFAULT 'Personal',
                broker TEXT DEFAULT '',
                currency TEXT NOT NULL DEFAULT 'USD',
                initial_balance REAL NOT NULL DEFAULT 0.0,
                status TEXT NOT NULL DEFAULT 'Activa',
                profit_target REAL DEFAULT 0.0,
                daily_dd_limit REAL DEFAULT 0.0,
                max_dd_limit REAL DEFAULT 0.0,
                phase TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT
            );
            CREATE TABLE trades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id INTEGER NOT NULL,
                trade_date TEXT,
                trade_time TEXT,
                asset TEXT NOT NULL,
                session TEXT DEFAULT '',
                direction TEXT NOT NULL,
                volume REAL NOT NULL,
                entry REAL NOT NULL,
                exit REAL NOT NULL,
                stop_loss REAL,
                take_profit REAL,
                commission REAL DEFAULT 0.0,
                gross REAL DEFAULT 0.0,
                net REAL NOT NULL DEFAULT 0.0,
                result TEXT NOT NULL DEFAULT 'BE',
                strategy TEXT DEFAULT '',
                timeframe TEXT DEFAULT '',
                emotion_before INTEGER,
                emotion_during INTEGER,
                emotion_after INTEGER,
                followed_plan INTEGER DEFAULT 0,
                impulsive INTEGER DEFAULT 0,
                overtrading INTEGER DEFAULT 0,
                moved_sl INTEGER DEFAULT 0,
                early_close INTEGER DEFAULT 0,
                revenge INTEGER DEFAULT 0,
                notes TEXT DEFAULT '',
                created_at TEXT,
                emotion_before_label TEXT DEFAULT 'Neutral',
                emotion_during_label TEXT DEFAULT 'Neutral',
                emotion_after_label TEXT DEFAULT 'Neutral',
                risk_respected INTEGER,
                followed_rules INTEGER,
                pnl_source TEXT DEFAULT 'NO IDENTIFICADO',
                FOREIGN KEY(account_id) REFERENCES accounts(id)
            );
            INSERT INTO accounts (name, account_type, broker, currency, initial_balance, status, created_at)
            VALUES ('Legacy', 'Personal', 'Demo', 'USD', 10000.0, 'Activa', '2025-01-01 00:00:00');
            INSERT INTO trades (account_id, trade_date, trade_time, asset, direction, volume, entry, exit, commission, gross, net, result, pnl_source, created_at)
            VALUES (1, '2026-12-20', '10:30', 'EURUSD', 'BUY', 1.0, 1.1000, 1.1050, 7.0, 500.0, 493.0, 'WIN', 'REAL', '2026-12-20 12:00:00');
            """
        )
        conn.commit()
    finally:
        conn.close()


class YasFroRdzTests(unittest.TestCase):
    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="yas_ut_"))
        self.db_path = self.tmpdir / "trading_journal_yas.db"
        self.store = server.Store(db_path=self.db_path)

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_safe_float_parsing(self):
        self.assertEqual(server.safe_float("21,500"), 21500.0)
        self.assertEqual(server.safe_float("1,250,000"), 1250000.0)
        self.assertEqual(server.safe_float("1,250.50"), 1250.5)
        self.assertEqual(server.safe_float("1.250,50"), 1250.5)
        self.assertEqual(server.safe_float("12,5"), 12.5)
        with self.assertRaises(ValueError):
            server.safe_float("NaN")
        with self.assertRaises(ValueError):
            server.safe_float("Infinity")

    def test_trade_validation_and_pnl(self):
        acc = self.store.create_account({"name": "Main", "broker": "Demo", "initial_balance": 10000.0})
        aid = acc["id"]
        with self.assertRaises(ValueError):
            self.store.create_trade({
                "account_id": aid, "asset": "EURUSD", "direction": "BUY",
                "volume": 0, "entry": 1.1, "exit": 1.101,
            })
        with self.assertRaises(ValueError):
            self.store.create_trade({
                "account_id": aid, "asset": "EURUSD", "direction": "BUY",
                "volume": 1.0, "entry": 0, "exit": 1.101,
            })
        # Explicit commission=0.0 + signed swap + signed fee
        t = self.store.create_trade({
            "account_id": aid, "trade_date": "2026-12-27", "trade_time": "10:00",
            "asset": "EURUSD", "direction": "BUY", "volume": 1.0,
            "entry": 1.1000, "exit": 1.1010, "commission": 0.0, "swap": -1.5, "fee": -2.0,
        })
        self.assertEqual(t["commission"], 0.0)
        self.assertAlmostEqual(t["net"], 96.5, places=2)

    def test_update_trade_aliases_and_clear_psychology(self):
        acc = self.store.create_account({"name": "Main", "broker": "Demo", "initial_balance": 10000.0})
        t = self.store.create_trade({
            "account_id": acc["id"], "trade_date": "2026-12-27", "trade_time": "10:00",
            "asset": "EURUSD", "direction": "BUY", "volume": 1.0,
            "entry": 1.1000, "exit": 1.1010, "commission": 7.0, "swap": 0.0, "fee": 0.0,
            "followed_plan": 1, "risk_respected": 1, "followed_rules": 1,
        })
        u = self.store.update_trade(t["id"], {
            "trade_date": "2026-12-22",
            "asset_symbol": "GBPUSD",
            "entry_price": 1.2500,
            "exit_price": 1.2520,
            "setup_notes": "ok",
            "respected_risk": 0,
            "impulsivity": 1,
            "revenge_trading": 1,
        })
        self.assertEqual(u["trade_date"], "2026-12-22")
        self.assertEqual(u["asset"], "GBPUSD")
        self.assertEqual(u["entry"], 1.25)
        self.assertEqual(u["exit"], 1.252)
        self.assertEqual(u["notes"], "ok")
        self.assertEqual(u["risk_respected"], 0)
        self.assertEqual(u["impulsive"], 1)
        self.assertEqual(u["revenge"], 1)

        c = self.store.update_trade(t["id"], {"clear_psychology": True})
        self.assertIsNone(c["followed_plan"])
        self.assertFalse(c["psychology_evaluated"])

    def test_mt5_partial_lookback_non_trade_and_idempotency(self):
        acc = self.store.create_account({"name": "MT5", "broker": "B", "initial_balance": 10000.0})
        now = datetime.now(timezone.utc)
        t_old_dep = int((now - timedelta(days=90)).timestamp())
        t_cur_dep = int((now - timedelta(days=1)).timestamp())
        t_open = int((now - timedelta(days=45)).timestamp())
        t_p1 = int((now - timedelta(days=2)).timestamp())
        t_p2 = int((now - timedelta(days=1)).timestamp())

        partial_deals = [
            _FakeDeal(ticket=1, position_id=0, type=2, entry=0, symbol="", volume=0.0, price=0.0, profit=5000.0, commission=0.0, swap=0.0, fee=0.0, time=t_old_dep, comment="Old dep"),
            _FakeDeal(ticket=2, position_id=0, type=2, entry=0, symbol="", volume=0.0, price=0.0, profit=250.0, commission=0.0, swap=0.0, fee=0.0, time=t_cur_dep, comment="Cur dep"),
            _FakeDeal(ticket=9, position_id=999, type=1, entry=1, symbol="GBPUSD", volume=0.5, price=1.25, profit=50.0, commission=-1.0, swap=0.0, fee=0.0, time=t_p2, comment="No open"),
            _FakeDeal(ticket=10, position_id=500, type=0, entry=0, symbol="EURUSD", volume=1.0, price=1.1000, profit=0.0, commission=-3.5, swap=0.0, fee=-0.5, time=t_open, comment=""),
            _FakeDeal(ticket=11, position_id=500, type=1, entry=1, symbol="EURUSD", volume=0.4, price=1.1050, profit=200.0, commission=-1.4, swap=0.0, fee=-0.2, time=t_p1, comment=""),
        ]
        r1 = self.store.sync_mt5_trades({"account_id": acc["id"], "days": 7, "lookback_days": 120}, mt5_module=_FakeMT5(partial_deals))
        self.assertEqual(r1["imported"], 0)
        self.assertEqual(r1["skipped_missing_entry"], 1)
        self.assertEqual(r1["non_trade_summary"], {"count": 1, "total": 250.0})

        full_deals = partial_deals + [
            _FakeDeal(ticket=12, position_id=500, type=1, entry=1, symbol="EURUSD", volume=0.6, price=1.1100, profit=600.0, commission=-2.1, swap=-3.0, fee=-0.3, time=t_p2, comment=""),
        ]
        r2 = self.store.sync_mt5_trades({"account_id": acc["id"], "days": 7, "lookback_days": 120}, mt5_module=_FakeMT5(full_deals))
        self.assertEqual(r2["imported"], 1)
        r3 = self.store.sync_mt5_trades({"account_id": acc["id"], "days": 7, "lookback_days": 120}, mt5_module=_FakeMT5(full_deals))
        self.assertEqual(r3["imported"], 0)

    def test_restore_legacy_v013_migrates_immediately(self):
        bdir = self.tmpdir / "backups"
        bdir.mkdir(exist_ok=True)
        legacy_file = bdir / "legacy_v013.db"
        _create_legacy_v013_db(legacy_file)

        res = self.store.restore_backup("legacy_v013.db")
        self.assertEqual(res["db_health"], "ok")
        self.assertEqual(res["version"], server.APP_VERSION)
        t = self.store.get_trade(1)
        self.assertAlmostEqual(t["net"], 493.0, places=2)
        self.assertEqual(t["fee"], 0.0)
        # Ensure live DB file can be immediately replaced/opened without stale handles
        self.assertEqual(self.store.db_health, "ok")

    def test_error_log_rotation_in_data_dir(self):
        log_path = self.tmpdir / "yasfrordz_error.log"
        log_path.write_bytes(b"A" * (1024 * 1024 + 10))
        out = server._write_error_log("boom", data_dir=self.tmpdir)
        self.assertEqual(out, log_path)
        self.assertTrue((self.tmpdir / "yasfrordz_error.log.1").is_file())
        self.assertLess(log_path.stat().st_size, 1024)

    def test_http_cross_view_pnl_and_host_origin(self):
        acc = self.store.create_account({"name": "HTTP", "broker": "Demo", "initial_balance": 10000.0})
        aid = acc["id"]
        self.store.create_trade({
            "account_id": aid, "trade_date": "2026-12-20", "trade_time": "10:00",
            "asset": "EURUSD", "direction": "BUY", "volume": 1.0,
            "entry": 1.1000, "exit": 1.1050, "commission": 7.0, "swap": 0.0, "fee": 0.0,
        })
        self.store.create_trade({
            "account_id": aid, "trade_date": "2026-12-27", "trade_time": "10:00",
            "asset": "EURUSD", "direction": "BUY", "volume": 1.0,
            "entry": 1.1000, "exit": 1.1010, "commission": 7.0, "swap": 0.0, "fee": -2.0,
        })

        server.AppHandler.store = self.store
        server.AppHandler.data_dir = self.tmpdir
        server.AppHandler.web_dir = ROOT_DIR / "web"
        server.AppHandler.shutdown_event = threading.Event()
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.AppHandler)
        port = httpd.server_address[1]
        th = threading.Thread(target=httpd.serve_forever, daemon=True)
        th.start()
        try:
            def gj(url, headers=None):
                req = urllib.request.Request(f"http://127.0.0.1:{port}{url}", headers=headers or {})
                with urllib.request.urlopen(req) as r:
                    return r.status, json.loads(r.read().decode("utf-8"))

            expected = 584.0
            self.assertEqual(round(float(gj(f"/api/dashboard?account_id={aid}")[1]["stats"]["net_pnl"]), 2), expected)
            self.assertEqual(round(float(gj(f"/api/trades?account_id={aid}")[1]["stats"]["net_pnl"]), 2), expected)
            self.assertEqual(round(float(gj(f"/api/calendar?account_id={aid}&year=2026&month=12")[1]["summary"]["net_pnl"]), 2), expected)
            ana = gj(f"/api/analysis?account_id={aid}&period=all")[1]["current"]
            self.assertEqual(round(float(ana.get("net_pnl", ana.get("stats", {}).get("net_pnl", 0))), 2), expected)

            # Host/Origin rejection
            for hdr in [{"Host": "evil.com"}, {"Origin": "https://evil.com"}, {"Origin": "null"}]:
                req = urllib.request.Request(f"http://127.0.0.1:{port}/api/health", headers=hdr)
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 403)
        finally:
            httpd.shutdown()
            httpd.server_close()


    def test_pyinstaller_meipass_and_noconsole_safety(self):
        fake_meipass = self.tmpdir / "fake_meipass"
        (fake_meipass / "web").mkdir(parents=True)
        (fake_meipass / "VERSION.txt").write_text("v0.19.0\n", encoding="utf-8")

        orig_meipass = getattr(sys, "_MEIPASS", None)
        had_meipass = hasattr(sys, "_MEIPASS")
        try:
            sys._MEIPASS = str(fake_meipass)
            self.assertEqual(server.get_resource_dir(), fake_meipass)
            self.assertEqual(server.resource_path("web"), fake_meipass / "web")
            self.assertEqual(server.resource_path("VERSION.txt"), fake_meipass / "VERSION.txt")
            # DATA_DIR remains outside _MEIPASS
            self.assertNotEqual(server.get_data_dir(), fake_meipass)
        finally:
            if had_meipass:
                sys._MEIPASS = orig_meipass
            elif hasattr(sys, "_MEIPASS"):
                delattr(sys, "_MEIPASS")

        # Simulate --noconsole (stdout/stderr = None)
        orig_out, orig_err = sys.stdout, sys.stderr
        try:
            sys.stdout = None
            sys.stderr = None
            server._safe_print("hello under noconsole")
            log_p = server._write_error_log("noconsole test", data_dir=self.tmpdir)
            self.assertTrue(log_p.is_file())
        finally:
            sys.stdout = orig_out
            sys.stderr = orig_err

    def test_pyinstaller_spec_valid_python(self):
        spec_path = ROOT_DIR / "YasFroRdz.spec"
        self.assertTrue(spec_path.is_file())
        code = spec_path.read_text(encoding="utf-8")
        compile(code, str(spec_path), "exec")
        self.assertIn("YasFroRdz.ico", code)
        self.assertIn("mt5_sync", code)
        self.assertIn("console=False", code)

    def test_safe_print_no_recursion_and_no_typo(self):
        import io
        buf = io.StringIO()
        server._safe_print("hola mundo", file=buf)
        self.assertEqual(buf.getvalue().strip(), "hola mundo")
        src = (ROOT_DIR / "server.py").read_text(encoding="utf-8")
        self.assertNotIn("_safe__safe_print", src)

if __name__ == "__main__":
    unittest.main()
