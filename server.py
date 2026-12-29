#!/usr/bin/env python3
"""
YasFroRdz v0.19.7 — Servidor local ultra ligero (Python stdlib + SQLite)
Esquema 100% compatible con TRADING JOURNAL YAS v0.13 / v0.14:
  %LOCALAPPDATA%\\TradingJournalYAS\\trading_journal_yas.db

Tablas reales v0.13:
  accounts:      id, name, account_type, broker, initial_balance, currency, archived
  assets:        id, symbol, name, value_per_point, min_volume, volume_step, commission_per_lot
  trades:        id, account_id, trade_date, trade_time, asset, session, direction, volume,
                 entry, exit, stop_loss, take_profit, commission, gross, net, result,
                 strategy, timeframe, emotion_before, emotion_during, emotion_after,
                 followed_plan, impulsive, overtrading, moved_sl, early_close, revenge,
                 notes, created_at, emotion_before_label, emotion_during_label,
                 emotion_after_label, risk_respected, followed_rules, pnl_source
  daily_journal: id, account_id, journal_date, session, summary, did_well, mistakes,
                 lesson, next_plan, created_at
"""

from __future__ import annotations

import calendar
import csv
import io
import contextlib
import json
import re
import math
import mimetypes
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.parse
import mt5_sync
import urllib.request
import webbrowser
from datetime import date, datetime, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

APP_NAME = "YasFroRdz"
APP_VERSION = "v0.19.7"
BASE_DIR = Path(__file__).resolve().parent


def get_resource_dir() -> Path:
    """Devuelve sys._MEIPASS cuando corre empaquetado con PyInstaller, o BASE_DIR en desarrollo."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass)
    return BASE_DIR


def resource_path(*parts: str) -> Path:
    return get_resource_dir().joinpath(*parts)


def _safe_print(*args: Any, **kwargs: Any) -> None:
    """Evita AttributeError cuando sys.stdout/sys.stderr son None en PyInstaller --noconsole."""
    stream = kwargs.get("file", sys.stdout)
    if stream is None:
        return
    try:
        print(*args, **kwargs)
    except Exception:
        pass


RESOURCE_DIR = get_resource_dir()
WEB_DIR = RESOURCE_DIR / "web"
ICON_PATH = RESOURCE_DIR / "YasFroRdz.ico"
VERSION_FILE = RESOURCE_DIR / "VERSION.txt"

VALID_SKINS = ["Violeta", "Tornasol", "Jade", "Blanco", "Obsidiana Violeta"]
SKIN_MIGRATION_MAP = {
    "violeta": "Violeta",
    "violet": "Violeta",
    "purple": "Violeta",
    "neon": "Violeta",
    "dark": "Violeta",
    "oscuro": "Violeta",
    "default": "Violeta",
    "teal-violet": "Violeta",
    "morado": "Violeta",
    "tornasol": "Tornasol",
    "jade": "Jade",
    "grisáceo": "Tornasol",
    "grisaceo": "Tornasol",
    "gris": "Tornasol",
    "gray": "Tornasol",
    "grey": "Tornasol",
    "slate": "Tornasol",
    "silver": "Tornasol",
    "plata": "Tornasol",
    "negro": "Jade",
    "black": "Jade",
    "oled": "Jade",
    "obsidian": "Jade",
    "midnight": "Jade",
    "blanco": "Blanco",
    "white": "Blanco",
    "light": "Blanco",
    "claro": "Blanco",
    "dorado": "Obsidiana Violeta",
    "gold": "Obsidiana Violeta",
    "golden": "Obsidiana Violeta",
    "oro": "Obsidiana Violeta",
    "amber": "Obsidiana Violeta",
    "obsidiana violeta": "Obsidiana Violeta",
    "obsidiana-violeta": "Obsidiana Violeta",
    "obsidiana_violeta": "Obsidiana Violeta",
    "obsidian violet": "Obsidiana Violeta",
    "obsidian-violet": "Obsidiana Violeta",
    "violet obsidian": "Obsidiana Violeta",
}

BEHAVIOR_FIELDS = [
    ("followed_plan", "Seguí mi plan", "positive"),
    ("respected_risk", "Riesgo respetado", "positive"),
    ("followed_rules", "Seguí mis reglas", "positive"),
    ("overtrading", "Overtrading", "negative"),
    ("moved_sl", "Moví el SL", "negative"),
    ("early_close", "Cierre temprano", "negative"),
    ("impulsivity", "Impulsividad", "negative"),
    ("revenge_trading", "Revenge trading", "negative"),
]

# symbol, name, value_per_point, min_volume, volume_step, commission_per_lot
DEFAULT_ASSETS = [
    ("GOLD", "Oro Spot (XAUUSD)", 100.0, 0.01, 0.01, 0.0),
    ("RUSSELL", "Russell 2000 (US2000)", 1.0, 0.01, 0.01, 0.0),
    ("NAS100", "Nasdaq 100", 1.0, 0.01, 0.01, 0.0),
    ("SPX500", "S&P 500", 1.0, 0.01, 0.01, 0.0),
    ("US30", "Dow Jones 30", 1.0, 0.01, 0.01, 0.0),
    ("DXY", "Índice Dólar (DXY)", 10.0, 0.01, 0.01, 0.0),
    ("DNY", "Contrato DNY", 1.0, 0.01, 0.01, 0.0),
    ("EURUSD", "Euro / Dólar", 100000.0, 0.01, 0.01, 0.0),
    ("GBPUSD", "Libra / Dólar", 100000.0, 0.01, 0.01, 0.0),
    ("BTCUSD", "Bitcoin / USD", 1.0, 0.01, 0.01, 0.0),
]

STRATEGIES = [
    "Breakout / Soporte-Resistencia",
    "Pullback a EMA / Tendencia",
    "Reversión en liquidez / Sweep",
    "Ruptura de rango asiático",
    "Continuación intradía",
    "Scalping de momentum",
    "Order Block / SMC",
    "Otra",
]

EMOTIONS = [
    "Neutral",
    "Calma",
    "Confiado",
    "Enfocado",
    "Ansiedad",
    "FOMO",
    "Impaciencia",
    "Frustración",
    "Euforia",
    "Miedo",
    "Revancha",
]


def get_data_dir() -> Path:
    env_dir = os.environ.get("YASFRODZ_DATA_DIR")
    if env_dir:
        path = Path(env_dir)
    elif os.name == "nt":
        local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        path = Path(local_app) / "TradingJournalYAS"
    else:
        path = Path.home() / ".local" / "share" / "TradingJournalYAS"
    path.mkdir(parents=True, exist_ok=True)
    return path


def normalize_skin(skin: Optional[str]) -> str:
    if not skin:
        return "Violeta"
    cleaned = str(skin).strip()
    if cleaned in VALID_SKINS:
        return cleaned
    return SKIN_MIGRATION_MAP.get(cleaned.lower(), "Violeta")


def load_ui_prefs(data_dir: Path) -> Dict[str, Any]:
    prefs_path = data_dir / "ui_prefs.json"
    default_prefs = {
        "skin": "Violeta",
        "show_verse": True,
        "verse_mode": "daily",
        "fixed_verse_index": 0,
        "custom_verse_text": "",
        "custom_verse_ref": "",
        "app": APP_NAME,
        "version": APP_VERSION,
    }
    if not prefs_path.exists():
        return default_prefs
    try:
        raw = json.loads(prefs_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return default_prefs
        old_skin = raw.get("skin") or raw.get("theme") or "Violeta"
        new_skin = normalize_skin(old_skin)
        merged = {**default_prefs, **raw, "skin": new_skin}
        if old_skin != new_skin:
            save_ui_prefs(data_dir, merged)
        return merged
    except Exception:
        return default_prefs


def save_ui_prefs(data_dir: Path, prefs: Dict[str, Any]) -> Dict[str, Any]:
    prefs_path = data_dir / "ui_prefs.json"
    existing = {}
    if prefs_path.exists():
        try:
            loaded = json.loads(prefs_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            existing = {}
    merged = {**existing, **prefs}
    mode = str(merged.get("verse_mode") or "daily").strip().lower()
    if mode not in ("daily", "fixed"):
        mode = "daily"
    raw_idx = merged.get("fixed_verse_index", 0)
    try:
        fixed_idx = max(0, min(100, int(raw_idx)))
    except (TypeError, ValueError):
        fixed_idx = 0
    clean = {
        **merged,
        "skin": normalize_skin(merged.get("skin") or merged.get("theme")),
        "show_verse": bool(merged.get("show_verse", True)),
        "verse_mode": mode,
        "fixed_verse_index": fixed_idx,
        "custom_verse_text": str(merged.get("custom_verse_text") or "").strip()[:400],
        "custom_verse_ref": str(merged.get("custom_verse_ref") or "").strip()[:80],
        "app": APP_NAME,
        "version": APP_VERSION,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    prefs_path.write_text(json.dumps(clean, indent=2, ensure_ascii=False), encoding="utf-8")
    return clean


def parse_dt(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    s = str(value).strip()
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y",
    ):
        try:
            return datetime.strptime(s[: len(fmt) + 4].strip(), fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", ""))
    except Exception:
        return None


def safe_float(value: Any, default: Optional[float] = 0.0, strict: bool = False) -> Optional[float]:
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return default
    try:
        s = str(value).strip().replace("$", "").replace(" ", "")
        if "," in s and "." in s:
            # El último separador indica el decimal: "1.250,50" o "1,250.50"
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "," in s:
            # Una sola coma con exactamente 3 dígitos finales ("21,500") o múltiples comas ("1,250,000") -> miles
            if s.count(",") == 1 and re.fullmatch(r"[+-]?\d{1,3},\d{3}", s):
                s = s.replace(",", "")
            elif s.count(",") == 1:
                s = s.replace(",", ".")
            else:
                s = s.replace(",", "")
        val = float(s)
        if not math.isfinite(val):
            raise ValueError(f"Valor numérico no finito inválido: {value!r}")
        return val
    except (ValueError, TypeError) as exc:
        if strict:
            raise ValueError(f"Número inválido: {value!r}") from exc
        if isinstance(value, str) and value.strip().lower() in ("nan", "inf", "+inf", "-inf", "infinity", "+infinity", "-infinity"):
            raise ValueError(f"Valor numérico no finito inválido: {value!r}") from exc
        return default


def safe_int(value: Any, default: int = 0) -> int:
    if value is None or value == "":
        return default
    try:
        return int(round(float(value)))
    except (ValueError, TypeError):
        return default


def bool_int(value: Any) -> int:
    if value is None:
        return 0
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (int, float)):
        return 1 if value != 0 else 0
    return 1 if str(value).strip().lower() in ("1", "true", "yes", "si", "sí", "on") else 0


def optional_bool_int(value: Any) -> Optional[int]:
    """Conserva NULL/None como sin evaluar (p. ej. imports MT5); no fuerza 0."""
    if value is None:
        return None
    return bool_int(value)


def flag_is_set(value: Any) -> bool:
    """True solo si el flag está explícitamente activado (1/true). None y 0 = False."""
    if value is None:
        return False
    return bool_int(value) == 1


def flag_is_evaluated(value: Any) -> bool:
    return value is not None


def classify_result(net: float, eps: float = 0.005) -> str:
    if net > eps:
        return "WIN"
    if net < -eps:
        return "LOSS"
    return "BE"


def normalize_pnl_source(raw: Optional[str]) -> str:
    s = str(raw or "").strip().upper()
    if s in ("REAL", "MANUAL"):
        return "REAL"
    if s in ("ESTIMADO", "ESTIMATED", "AUTO", "AUTOMATICO", "AUTOMÁTICO"):
        return "ESTIMADO"
    if s in ("NO IDENTIFICADO", "UNKNOWN", ""):
        return "NO IDENTIFICADO"
    return s


def calculate_pnl(
    direction: str,
    volume: float,
    entry: float,
    exit_price: float,
    asset: Optional[Dict[str, Any]] = None,
    pnl_real: Optional[float] = None,
    commission: Optional[float] = None,
    swap: float = 0.0,
    fee: float = 0.0,
) -> Dict[str, Any]:
    """Calcula gross, net y pnl_source ('REAL' | 'ESTIMADO' | 'NO IDENTIFICADO') incluyendo swap y fee.

    Convención consistente con MT5:
      - commission es coste en magnitud positiva (se resta del neto).
      - swap y fee mantienen su signo real (negativo = coste, positivo = abono/rebate).
    Así: net = gross - commission + swap + fee (exacto al centavo en manual y en MT5).
    """
    side = 1.0 if str(direction).upper() == "BUY" else -1.0
    vpp = float(asset.get("value_per_point") or 1.0) if asset else 1.0
    comm_per_lot = float(asset.get("commission_per_lot") or 0.0) if asset else 0.0
    auto_comm = abs(float(commission)) if commission is not None else abs(comm_per_lot * volume)
    swap_val = float(swap or 0.0)
    fee_val = float(fee or 0.0)

    estimated_gross = side * (exit_price - entry) * volume * vpp
    estimated_net = estimated_gross - auto_comm + swap_val + fee_val

    if pnl_real is not None:
        net = float(pnl_real)
        gross = net + auto_comm - swap_val - fee_val
        source = "REAL"
    elif asset is not None:
        gross = estimated_gross
        net = estimated_net
        source = "ESTIMADO"
    else:
        gross = estimated_gross
        net = estimated_net
        source = "NO IDENTIFICADO"

    gross = round(gross, 2)
    net = round(net, 2)
    return {
        "gross": gross,
        "net": net,
        "commission": round(auto_comm, 2),
        "swap": round(swap_val, 2),
        "fee": round(fee_val, 2),
        "pnl_source": source,
        "result": classify_result(net),
    }


def normalize_trade_payload_aliases(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Mapea aliases del frontend (entry_price, asset_symbol, …) a columnas canónicas.

    Crítico en update_trade: get_trade() devuelve AMBOS nombres (entry y entry_price).
    Si el cliente solo envía entry_price, un merge {**existing, **payload} deja el
    `entry` antiguo y _prepare_trade_fields prioriza `entry` → se pierden cambios.
    """
    data = dict(payload or {})
    aliases = {
        "asset_symbol": "asset",
        "entry_price": "entry",
        "exit_price": "exit",
        "setup_notes": "notes",
        "respected_risk": "risk_respected",
        "impulsivity": "impulsive",
        "revenge_trading": "revenge",
        "pnl_origin": "pnl_source",
    }
    for src, dst in aliases.items():
        if src in data:
            data[dst] = data[src]
    return data


def period_bounds(period: str, ref_date: Optional[date] = None) -> Tuple[Optional[str], Optional[str]]:
    today = ref_date or date.today()
    p = (period or "all").strip().lower()
    if p in ("today", "hoy", "1d"):
        d = today.isoformat()
        return d, d
    if p == "2d":
        return (today - timedelta(days=1)).isoformat(), today.isoformat()
    if p == "3d":
        return (today - timedelta(days=2)).isoformat(), today.isoformat()
    if p == "5d":
        return (today - timedelta(days=4)).isoformat(), today.isoformat()
    if p == "10d":
        return (today - timedelta(days=9)).isoformat(), today.isoformat()
    if p in ("7d", "week", "semana"):
        return (today - timedelta(days=6)).isoformat(), today.isoformat()
    if p in ("30d", "month", "mes"):
        return (today - timedelta(days=29)).isoformat(), today.isoformat()
    if p in ("this_month", "mes_actual"):
        start = today.replace(day=1)
        return start.isoformat(), today.isoformat()
    if p in ("90d", "quarter", "trimestre"):
        return (today - timedelta(days=89)).isoformat(), today.isoformat()
    if p in ("ytd", "year", "año", "ano"):
        return date(today.year, 1, 1).isoformat(), today.isoformat()
    return None, None


def previous_period_bounds(
    date_from: Optional[str], date_to: Optional[str]
) -> Tuple[Optional[str], Optional[str]]:
    if not date_from or not date_to:
        return None, None
    try:
        d1 = date.fromisoformat(date_from[:10])
        d2 = date.fromisoformat(date_to[:10])
    except ValueError:
        return None, None
    span = max((d2 - d1).days + 1, 1)
    prev_end = d1 - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span - 1)
    return prev_start.isoformat(), prev_end.isoformat()


def _trade_net(t: Dict[str, Any]) -> float:
    return float(t.get("pnl_net") if t.get("pnl_net") is not None else (t.get("net") or 0.0))


def _trade_result(t: Dict[str, Any]) -> str:
    r = str(t.get("result") or "").strip().upper()
    if r in ("WIN", "LOSS", "BE"):
        return r
    return classify_result(_trade_net(t))


def calculate_statistics(
    trades: List[Dict[str, Any]], initial_balance: float = 0.0
) -> Dict[str, Any]:
    ordered = sorted(
        trades,
        key=lambda t: (t.get("closed_at") or t.get("trade_date") or "", t.get("id") or 0),
    )
    total = len(ordered)
    wins = sum(1 for t in ordered if _trade_result(t) == "WIN")
    losses = sum(1 for t in ordered if _trade_result(t) == "LOSS")
    bes = sum(1 for t in ordered if _trade_result(t) == "BE")

    gross_profit = sum(max(0.0, _trade_net(t)) for t in ordered)
    gross_loss = sum(abs(min(0.0, _trade_net(t))) for t in ordered)
    net_pnl = round(sum(_trade_net(t) for t in ordered), 2)
    win_rate = round((wins / total) * 100.0, 1) if total > 0 else 0.0

    if gross_loss > 0:
        profit_factor: Optional[float] = round(gross_profit / gross_loss, 2)
        profit_factor_infinite = False
    elif gross_profit > 0:
        profit_factor = None
        profit_factor_infinite = True
    else:
        profit_factor = 0.0
        profit_factor_infinite = False

    avg_win = round(gross_profit / wins, 2) if wins > 0 else 0.0
    avg_loss = round(gross_loss / losses, 2) if losses > 0 else 0.0
    expectancy = round(net_pnl / total, 2) if total > 0 else 0.0

    equity = float(initial_balance or 0.0)
    peak = equity
    max_dd = 0.0
    max_dd_pct = 0.0
    equity_curve = []

    for idx, t in enumerate(ordered, start=1):
        pnl = _trade_net(t)
        equity = round(equity + pnl, 2)
        if equity > peak:
            peak = equity
        dd = round(peak - equity, 2)
        if dd > max_dd:
            max_dd = dd
            max_dd_pct = round((dd / peak) * 100.0, 2) if peak > 0 else 0.0
        equity_curve.append(
            {
                "index": idx,
                "label": f"Op {idx}",
                "trade_id": t.get("id"),
                "date": t.get("closed_at") or "",
                "asset": t.get("asset_symbol") or t.get("asset") or "",
                "account": t.get("account_name") or "",
                "direction": t.get("direction") or "",
                "pnl": round(pnl, 2),
                "result": _trade_result(t),
                "origin": t.get("pnl_origin") or t.get("pnl_source") or "NO IDENTIFICADO",
                "equity": equity,
            }
        )

    streak_type = "NONE"
    streak_count = 0
    for t in reversed(ordered):
        r = _trade_result(t)
        if r == "BE":
            continue
        if streak_type == "NONE":
            streak_type = r
            streak_count = 1
        elif r == streak_type:
            streak_count += 1
        else:
            break

    by_asset_map: Dict[str, Dict[str, Any]] = {}
    for t in ordered:
        sym = t.get("asset_symbol") or t.get("asset") or "OTRO"
        row = by_asset_map.setdefault(
            sym,
            {"symbol": sym, "count": 0, "wins": 0, "losses": 0, "bes": 0, "net_pnl": 0.0},
        )
        row["count"] += 1
        r = _trade_result(t)
        if r == "WIN":
            row["wins"] += 1
        elif r == "LOSS":
            row["losses"] += 1
        else:
            row["bes"] += 1
        row["net_pnl"] = round(row["net_pnl"] + _trade_net(t), 2)

    by_asset = []
    for row in by_asset_map.values():
        row["win_rate"] = round((row["wins"] / row["count"]) * 100.0, 1) if row["count"] else 0.0
        by_asset.append(row)
    by_asset.sort(key=lambda x: x["net_pnl"], reverse=True)

    best_trade = round(max((_trade_net(t) for t in ordered), default=0.0), 2)
    worst_trade = round(min((_trade_net(t) for t in ordered), default=0.0), 2)

    return {
        "initial_balance": round(float(initial_balance or 0.0), 2),
        "estimated_balance": round(float(initial_balance or 0.0) + net_pnl, 2),
        "net_pnl": net_pnl,
        "gross_profit": round(gross_profit, 2),
        "gross_loss": round(gross_loss, 2),
        "total_trades": total,
        "wins": wins,
        "losses": losses,
        "bes": bes,
        "win_rate": win_rate,
        "profit_factor": profit_factor,
        "profit_factor_infinite": profit_factor_infinite,
        "max_drawdown": max_dd,
        "max_drawdown_pct": max_dd_pct,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "expectancy": expectancy,
        "best_trade": best_trade,
        "worst_trade": worst_trade,
        "streak_type": streak_type,
        "streak_count": streak_count,
        "equity_curve": equity_curve,
        "by_asset": by_asset,
    }


def calculate_breakdowns(
    trades: List[Dict[str, Any]],
    accounts: List[Dict[str, Any]],
    assets: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Calcula desgloses completos por cuenta y por activo."""
    asset_names = {str(a.get("symbol") or "").upper(): (a.get("name") or a.get("symbol") or "") for a in assets}

    def _metrics(subset: List[Dict[str, Any]], init_bal: float = 0.0) -> Dict[str, Any]:
        st = calculate_statistics(subset, init_bal)
        return {
            "trades": st["total_trades"],
            "count": st["total_trades"],
            "wins": st["wins"],
            "losses": st["losses"],
            "be": st["bes"],
            "bes": st["bes"],
            "win_rate": st["win_rate"],
            "net": st["net_pnl"],
            "net_pnl": st["net_pnl"],
            "profit_factor": st["profit_factor"],
            "max_drawdown": st["max_drawdown"],
            "avg_net": st["expectancy"],
            "balance": st["estimated_balance"],
        }

    # By account
    by_account: List[Dict[str, Any]] = []
    acc_map: Dict[int, List[Dict[str, Any]]] = {}
    for t in trades:
        aid = int(t.get("account_id") or 0)
        acc_map.setdefault(aid, []).append(t)

    for acc in accounts:
        aid = int(acc["id"])
        init_b = float(acc.get("initial_balance") or 0.0)
        m = _metrics(acc_map.get(aid, []), init_b)
        by_account.append(
            {
                "account_id": aid,
                "name": acc.get("name") or f"Cuenta {aid}",
                "broker": acc.get("broker") or "",
                "account_type": acc.get("account_type") or "Live",
                "archived": bool_int(acc.get("archived")),
                "initial_balance": round(init_b, 2),
                **m,
            }
        )
    by_account.sort(key=lambda x: (x["archived"], -x["net"], x["name"]))

    # By asset
    asset_map: Dict[str, List[Dict[str, Any]]] = {}
    for t in trades:
        sym = str(t.get("asset_symbol") or t.get("asset") or "OTRO").strip().upper()
        asset_map.setdefault(sym, []).append(t)

    by_asset: List[Dict[str, Any]] = []
    for sym, subset in asset_map.items():
        m = _metrics(subset, 0.0)
        by_asset.append(
            {
                "asset": sym,
                "symbol": sym,
                "name": asset_names.get(sym, sym),
                **m,
            }
        )
    by_asset.sort(key=lambda x: (-x["net"], x["asset"]))
    return by_account, by_asset


def calculate_psychology_summary(trades: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(trades)
    if total == 0:
        return {
            "total_trades": 0,
            "evaluated_trades": 0,
            "avg_intensity": 0.0,
            "discipline_rate": 0.0,
            "plan_adherence": 0.0,
            "risk_adherence": 0.0,
            "rules_adherence": 0.0,
            "error_rate": 0.0,
            "by_behavior": [],
            "by_emotion": [],
        }

    # Solo operaciones con flags evaluados (imports MT5 llegan con NULL = sin evaluar)
    evaluated = [t for t in trades if flag_is_evaluated(t.get("followed_plan"))]
    eval_n = len(evaluated) or 1

    eval_count = len(evaluated)
    avg_intensity = (
        round(sum(float(t.get("emotion_intensity") or 5) for t in evaluated) / eval_count, 1)
        if eval_count
        else 0.0
    )
    plan_ok = sum(1 for t in evaluated if flag_is_set(t.get("followed_plan")))
    risk_ok = sum(1 for t in evaluated if flag_is_set(t.get("respected_risk")))
    rules_ok = sum(1 for t in evaluated if flag_is_set(t.get("followed_rules")))
    any_error = sum(
        1
        for t in evaluated
        if flag_is_set(t.get("overtrading"))
        or flag_is_set(t.get("moved_sl"))
        or flag_is_set(t.get("early_close"))
        or flag_is_set(t.get("impulsivity"))
        or flag_is_set(t.get("revenge_trading"))
    )

    by_behavior = []
    for key, label, kind in BEHAVIOR_FIELDS:
        matched = [t for t in evaluated if flag_is_set(t.get(key))]
        count = len(matched)
        wins = sum(1 for t in matched if _trade_result(t) == "WIN")
        pnl = round(sum(_trade_net(t) for t in matched), 2)
        by_behavior.append(
            {
                "key": key,
                "label": label,
                "kind": kind,
                "count": count,
                "pct": round((count / eval_n) * 100.0, 1) if evaluated else 0.0,
                "win_rate": round((wins / count) * 100.0, 1) if count else 0.0,
                "net_pnl": pnl,
            }
        )

    emo_map: Dict[str, Dict[str, Any]] = {}
    for t in evaluated:
        emo = str(t.get("emotion_predominant") or "Neutral").strip() or "Neutral"
        row = emo_map.setdefault(
            emo,
            {"emotion": emo, "count": 0, "wins": 0, "losses": 0, "net_pnl": 0.0, "intensity_sum": 0.0},
        )
        row["count"] += 1
        r = _trade_result(t)
        if r == "WIN":
            row["wins"] += 1
        elif r == "LOSS":
            row["losses"] += 1
        row["net_pnl"] = round(row["net_pnl"] + _trade_net(t), 2)
        row["intensity_sum"] += float(t.get("emotion_intensity") or 5)

    by_emotion = []
    for row in emo_map.values():
        c = row["count"]
        by_emotion.append(
            {
                "emotion": row["emotion"],
                "count": c,
                "win_rate": round((row["wins"] / c) * 100.0, 1) if c else 0.0,
                "avg_intensity": round(row["intensity_sum"] / c, 1) if c else 0.0,
                "net_pnl": row["net_pnl"],
            }
        )
    by_emotion.sort(key=lambda x: x["count"], reverse=True)

    if eval_count:
        discipline_rate = round(((plan_ok + risk_ok + rules_ok) / (3 * eval_count)) * 100.0, 1)
        plan_adh = round((plan_ok / eval_count) * 100.0, 1)
        risk_adh = round((risk_ok / eval_count) * 100.0, 1)
        rules_adh = round((rules_ok / eval_count) * 100.0, 1)
        err_rate = round((any_error / eval_count) * 100.0, 1)
    else:
        discipline_rate = plan_adh = risk_adh = rules_adh = err_rate = 0.0

    return {
        "total_trades": total,
        "evaluated_trades": eval_count,
        "avg_intensity": avg_intensity,
        "discipline_rate": discipline_rate,
        "plan_adherence": plan_adh,
        "risk_adherence": risk_adh,
        "rules_adherence": rules_adh,
        "error_rate": err_rate,
        "by_behavior": by_behavior,
        "by_emotion": by_emotion,
    }


def calculate_daily_summary(
    trades: List[Dict[str, Any]], target_date: Optional[str] = None
) -> Dict[str, Any]:
    day = (target_date or date.today().isoformat())[:10]
    day_trades = [t for t in trades if str(t.get("trade_date") or t.get("closed_at") or "").startswith(day)]
    if not day_trades:
        return {
            "date": day,
            "total_trades": 0,
            "wins": 0,
            "losses": 0,
            "bes": 0,
            "net_pnl": 0.0,
            "dominant_emotion": "Sin datos",
            "discipline_alerts": [],
            "message": f"No hay operaciones cerradas registradas para {day}.",
        }
    wins = sum(1 for t in day_trades if _trade_result(t) == "WIN")
    losses = sum(1 for t in day_trades if _trade_result(t) == "LOSS")
    bes = sum(1 for t in day_trades if _trade_result(t) == "BE")
    net_pnl = round(sum(_trade_net(t) for t in day_trades), 2)

    emo_counts: Dict[str, int] = {}
    for t in day_trades:
        e = str(t.get("emotion_predominant") or "Neutral")
        emo_counts[e] = emo_counts.get(e, 0) + 1
    dominant_emotion = max(emo_counts.items(), key=lambda kv: kv[1])[0]

    alerts = []
    for key, label, kind in BEHAVIOR_FIELDS:
        if kind == "negative":
            cnt = sum(1 for t in day_trades if t.get(key))
            if cnt > 0:
                alerts.append(f"{label}: {cnt}")
    plan_breaks = sum(
        1
        for t in day_trades
        if flag_is_evaluated(t.get("followed_plan")) and not flag_is_set(t.get("followed_plan"))
    )
    if plan_breaks > 0:
        alerts.append(f"Fuera de plan: {plan_breaks}")

    tone = "positiva" if net_pnl > 0 else ("negativa" if net_pnl < 0 else "plana")
    msg = (
        f"Sesión {tone} con {len(day_trades)} operación(es) ({wins} WIN / {losses} LOSS / {bes} BE), "
        f"P/L neto {net_pnl:+.2f} USD y emoción predominante: {dominant_emotion}."
    )
    if alerts:
        msg += " Alertas de disciplina: " + ", ".join(alerts) + "."
    else:
        msg += " Disciplina limpia sin errores registrados."

    return {
        "date": day,
        "total_trades": len(day_trades),
        "wins": wins,
        "losses": losses,
        "bes": bes,
        "net_pnl": net_pnl,
        "dominant_emotion": dominant_emotion,
        "discipline_alerts": alerts,
        "message": msg,
    }


def _row_to_trade_api(row: sqlite3.Row) -> Dict[str, Any]:
    """Convierte una fila real v0.13 de `trades` al formato JSON consumido por web/app.js."""
    d = dict(row)
    t_date = str(d.get("trade_date") or "").strip()
    t_time = str(d.get("trade_time") or "").strip()
    closed_at = f"{t_date} {t_time}".strip() if t_date else str(d.get("created_at") or "")

    gross = float(d["gross"]) if d.get("gross") is not None else 0.0
    net = float(d["net"]) if d.get("net") is not None else 0.0
    pnl_source = normalize_pnl_source(d.get("pnl_source"))
    result = str(d.get("result") or "").strip().upper()
    if result not in ("WIN", "LOSS", "BE"):
        result = classify_result(net)

    emo_before_num = safe_int(d.get("emotion_before"), 5)
    emo_during_num = safe_int(d.get("emotion_during"), emo_before_num or 5)
    emo_after_num = safe_int(d.get("emotion_after"), emo_during_num or 5)
    intensity = max(1, min(10, emo_during_num or emo_before_num or 5))

    lbl_before = str(d.get("emotion_before_label") or "").strip() or "Neutral"
    lbl_during = str(d.get("emotion_during_label") or "").strip() or lbl_before
    lbl_after = str(d.get("emotion_after_label") or "").strip() or "Neutral"

    return {
        "id": d["id"],
        "account_id": d["account_id"],
        "account_name": d.get("account_name") or "",
        # Columnas reales v0.13
        "trade_date": t_date,
        "trade_time": t_time,
        "asset": d.get("asset") or "",
        "session": d.get("session") or "",
        "direction": str(d.get("direction") or "BUY").upper(),
        "volume": float(d.get("volume") or 0.0),
        "entry": float(d.get("entry") or 0.0),
        "exit": float(d.get("exit") or 0.0),
        "stop_loss": d.get("stop_loss"),
        "take_profit": d.get("take_profit"),
        "commission": float(d.get("commission") or 0.0),
        "gross": round(gross, 2),
        "net": round(net, 2),
        "result": result,
        "strategy": d.get("strategy") or "",
        "timeframe": d.get("timeframe") or "",
        "notes": d.get("notes") or "",
        "pnl_source": pnl_source,
        "swap": round(float(d.get("swap") or 0.0), 2),
        "fee": round(float(d.get("fee") or 0.0), 2),
        "external_id": d.get("external_id") or "",
        "broker_source": d.get("broker_source") or "",
        "created_at": d.get("created_at") or "",
        # Aliases esperados por el frontend web/app.js
        "asset_symbol": d.get("asset") or "",
        "entry_price": float(d.get("entry") or 0.0),
        "exit_price": float(d.get("exit") or 0.0),
        "pnl_gross": round(gross, 2),
        "pnl_net": round(net, 2),
        "pnl_real": round(net, 2) if pnl_source == "REAL" else None,
        "pnl_origin": pnl_source,
        "setup_notes": d.get("notes") or "",
        "closed_at": closed_at,
        "emotion_before": lbl_before,
        "emotion_during": lbl_during,
        "emotion_after": lbl_after,
        "emotion_before_label": lbl_before,
        "emotion_during_label": lbl_during,
        "emotion_after_label": lbl_after,
        "emotion_predominant": lbl_during,
        "emotion_intensity": intensity,
        # NULL = sin evaluar (p. ej. import MT5); no convertir a 0
        "followed_plan": optional_bool_int(d.get("followed_plan")),
        "respected_risk": optional_bool_int(d.get("risk_respected")),
        "risk_respected": optional_bool_int(d.get("risk_respected")),
        "followed_rules": optional_bool_int(d.get("followed_rules")),
        "overtrading": optional_bool_int(d.get("overtrading")),
        "moved_sl": optional_bool_int(d.get("moved_sl")),
        "early_close": optional_bool_int(d.get("early_close")),
        "impulsivity": optional_bool_int(d.get("impulsive")),
        "impulsive": optional_bool_int(d.get("impulsive")),
        "revenge_trading": optional_bool_int(d.get("revenge")),
        "revenge": optional_bool_int(d.get("revenge")),
        "psychology_evaluated": d.get("followed_plan") is not None,
    }


def _row_to_asset_api(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    vpp = float(d.get("value_per_point") if d.get("value_per_point") is not None else 1.0)
    return {
        "id": d["id"],
        "symbol": d.get("symbol") or "",
        "name": d.get("name") or d.get("symbol") or "",
        "value_per_point": vpp,
        "min_volume": float(d.get("min_volume") if d.get("min_volume") is not None else 0.01),
        "volume_step": float(d.get("volume_step") if d.get("volume_step") is not None else 0.01),
        "commission_per_lot": float(d.get("commission_per_lot") if d.get("commission_per_lot") is not None else 0.0),
        # Campos compatibles con la UI
        "category": d.get("category") or "CFD",
        "contract_size": vpp,
        "tick_size": float(d.get("volume_step") if d.get("volume_step") is not None else 0.01),
        "tick_value": vpp,
        "spread_default": 0.0,
        "is_default_spec": 0 if d.get("value_per_point") not in (None, 0) else 1,
        "notes": "",
    }


def _row_to_journal_api(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    return {
        "id": d["id"],
        "account_id": d.get("account_id"),
        "account_name": d.get("account_name") or "",
        "journal_date": d.get("journal_date") or "",
        "session": d.get("session") or "General",
        "summary": d.get("summary") or "",
        "did_well": d.get("did_well") or "",
        "mistakes": d.get("mistakes") or "",
        "lesson": d.get("lesson") or "",
        "next_plan": d.get("next_plan") or "",
        "created_at": d.get("created_at") or "",
        # Aliases para la UI de Psicología
        "reflection_date": d.get("journal_date") or "",
        "mood": d.get("session") or "General",
        "discipline_score": 8,
        "followed_plan_summary": d.get("did_well") or d.get("summary") or "",
        "mistakes_summary": d.get("mistakes") or "",
        "lessons_learned": d.get("lesson") or "",
        "tomorrow_focus": d.get("next_plan") or "",
    }


class Store:
    """Capa de acceso SQLite 100% compatible con el esquema real de v0.13."""

    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self.latest_daily_backup = ""
        # Respaldo ANTES de migraciones de esquema, para poder revertir si algo falla.
        if self.db_path.exists() and self.db_path.stat().st_size > 0:
            self.ensure_daily_backup(keep_days=14)
        self.init_db()

    @contextlib.contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=20.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _ensure_columns(self, conn: sqlite3.Connection, table: str, cols: Dict[str, str]) -> None:
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        for col_name, col_def in cols.items():
            if col_name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")

    def init_db(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    account_type TEXT DEFAULT 'Live',
                    broker TEXT DEFAULT '',
                    initial_balance REAL NOT NULL DEFAULT 10000.0,
                    currency TEXT DEFAULT 'USD',
                    archived INTEGER NOT NULL DEFAULT 0,
                    mt5_login TEXT DEFAULT ''
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS assets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL UNIQUE,
                    name TEXT DEFAULT '',
                    value_per_point REAL NOT NULL DEFAULT 1.0,
                    min_volume REAL NOT NULL DEFAULT 0.01,
                    volume_step REAL NOT NULL DEFAULT 0.01,
                    commission_per_lot REAL NOT NULL DEFAULT 0.0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trades (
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
                    external_id TEXT DEFAULT NULL,
                    swap REAL DEFAULT 0,
                    broker_source TEXT DEFAULT '',
                    fee REAL DEFAULT 0,
                    FOREIGN KEY(account_id) REFERENCES accounts(id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_journal (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    account_id INTEGER,
                    journal_date TEXT NOT NULL,
                    session TEXT DEFAULT '',
                    summary TEXT DEFAULT '',
                    did_well TEXT DEFAULT '',
                    mistakes TEXT DEFAULT '',
                    lesson TEXT DEFAULT '',
                    next_plan TEXT DEFAULT '',
                    created_at TEXT
                )
                """
            )

            # Migraciones seguras no destructivas por si faltara alguna columna en una DB aún más vieja
            self._ensure_columns(
                conn,
                "accounts",
                {
                    "account_type": "TEXT DEFAULT 'Live'",
                    "broker": "TEXT DEFAULT ''",
                    "currency": "TEXT DEFAULT 'USD'",
                    "archived": "INTEGER NOT NULL DEFAULT 0",
                    "mt5_login": "TEXT DEFAULT ''",
                },
            )
            self._ensure_columns(
                conn,
                "assets",
                {
                    "value_per_point": "REAL NOT NULL DEFAULT 1.0",
                    "min_volume": "REAL NOT NULL DEFAULT 0.01",
                    "volume_step": "REAL NOT NULL DEFAULT 0.01",
                    "commission_per_lot": "REAL NOT NULL DEFAULT 0.0",
                },
            )
            self._ensure_columns(
                conn,
                "trades",
                {
                    "emotion_before_label": "TEXT DEFAULT 'Neutral'",
                    "emotion_during_label": "TEXT DEFAULT 'Neutral'",
                    "emotion_after_label": "TEXT DEFAULT 'Neutral'",
                    "risk_respected": "INTEGER",
                    "followed_rules": "INTEGER",
                    "pnl_source": "TEXT DEFAULT 'NO IDENTIFICADO'",
                    "external_id": "TEXT DEFAULT NULL",
                    "swap": "REAL DEFAULT 0",
                    "broker_source": "TEXT DEFAULT ''",
                    "fee": "REAL DEFAULT 0",
                },
            )

            # Índices no destructivos para rendimiento con miles de operaciones
            conn.execute("CREATE INDEX IF NOT EXISTS idx_trades_account_date ON trades(account_id, trade_date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_trades_asset_date ON trades(asset, trade_date)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_journal_date ON daily_journal(journal_date)")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS daily_prayer (
                    prayer_date TEXT PRIMARY KEY,
                    prayed INTEGER NOT NULL DEFAULT 0,
                    gratitude TEXT DEFAULT '',
                    updated_at TEXT
                )
                """
            )
            conn.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_trades_external_id "
                "ON trades(external_id) WHERE external_id IS NOT NULL AND external_id != ''"
            )

            if conn.execute("SELECT COUNT(*) FROM assets").fetchone()[0] == 0:
                for row in DEFAULT_ASSETS:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO assets
                        (symbol, name, value_per_point, min_volume, volume_step, commission_per_lot)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        row,
                    )
            if conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
                conn.execute(
                    """
                    INSERT INTO accounts (name, account_type, broker, initial_balance, currency, archived)
                    VALUES (?, ?, ?, ?, ?, 0)
                    """,
                    ("Principal USD", "Live", "Broker CFD", 10000.0, "USD"),
                )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                "INSERT OR IGNORE INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (APP_VERSION, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            )
            conn.commit()
            try:
                qc = conn.execute("PRAGMA quick_check").fetchone()
                self.db_health = str(qc[0]) if qc else "unknown"
            except Exception as exc:
                self.db_health = f"error: {exc}"
            if self.db_health.lower() != "ok":
                _safe_print(f"[AVISO DB] PRAGMA quick_check reporto: {self.db_health}")
        # Si no había backup de hoy (DB nueva), crear uno tras el esquema inicial.
        self.ensure_daily_backup(keep_days=14)

    def ensure_daily_backup(self, keep_days: int = 14) -> Optional[Path]:
        """Crea un respaldo caliente diario (una vez por día) y conserva los últimos `keep_days` respaldos automáticos."""
        try:
            if not self.db_path.exists() or self.db_path.stat().st_size == 0:
                return None
            backups_dir = self.db_path.parent / "backups"
            backups_dir.mkdir(parents=True, exist_ok=True)
            today_str = datetime.now().strftime("%Y-%m-%d")
            target = backups_dir / f"trading_journal_{today_str}.db"
            if not target.exists():
                # Si ya hay lock externo, conectar sin re-entrar al mismo lock de forma anidada problemática
                with self._connect() as src_conn:
                    dst_conn = sqlite3.connect(str(target))
                    try:
                        src_conn.backup(dst_conn)
                    finally:
                        dst_conn.close()
            self.latest_daily_backup = str(target)
            auto_files = sorted(
                p for p in backups_dir.glob("trading_journal_????-??-??.db")
                if p.is_file()
            )
            if len(auto_files) > keep_days:
                for old_p in auto_files[:-keep_days]:
                    if old_p != target:
                        try:
                            old_p.unlink()
                        except Exception:
                            pass
            return target
        except Exception as exc:
            _safe_print(f"[AVISO BACKUP] No se pudo crear el respaldo diario automatico: {exc}")
            return None

    def list_backups(self) -> List[Dict[str, Any]]:
        backups_dir = self.db_path.parent / "backups"
        if not backups_dir.is_dir():
            return []
        items: List[Dict[str, Any]] = []
        for p in sorted(backups_dir.glob("*.db"), key=lambda x: x.stat().st_mtime, reverse=True):
            if not p.is_file():
                continue
            st = p.stat()
            trade_count = None
            try:
                ro = sqlite3.connect(f"file:{p.resolve()}?mode=ro", uri=True)
                try:
                    row = ro.execute("SELECT COUNT(*) FROM trades").fetchone()
                    if row is not None:
                        trade_count = int(row[0])
                finally:
                    ro.close()
            except Exception:
                trade_count = None
            items.append(
                {
                    "filename": p.name,
                    "size_bytes": st.st_size,
                    "modified_at": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "trade_count": trade_count,
                }
            )
        return items

    def restore_backup(self, filename: str) -> Dict[str, Any]:
        """Restaura un .db de la carpeta backups/ sobre la base activa (con copia de seguridad previa)."""
        name = Path(str(filename or "")).name
        if not name or name != filename or ".." in name or "/" in name or "\\" in name:
            raise ValueError("Nombre de respaldo inválido.")
        if not name.endswith(".db"):
            raise ValueError("El archivo debe ser un respaldo .db.")
        src = (self.db_path.parent / "backups" / name).resolve()
        backups_root = (self.db_path.parent / "backups").resolve()
        if not str(src).startswith(str(backups_root)) or not src.is_file():
            raise ValueError("Respaldo no encontrado.")
        # Snapshot inmediato de la DB actual antes de sobrescribir
        pre = self.db_path.parent / "backups" / f"pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        with self._lock:
            with self._connect() as live:
                # Verificar que el archivo fuente sea SQLite legible
                try:
                    check = sqlite3.connect(f"file:{src}?mode=ro", uri=True)
                    try:
                        row = check.execute("PRAGMA quick_check").fetchone()
                        if not row or str(row[0]).lower() != "ok":
                            raise ValueError(f"El respaldo no pasa quick_check: {row}")
                    finally:
                        check.close()
                except ValueError:
                    raise
                except Exception as exc:
                    raise ValueError(f"No se pudo abrir el respaldo: {exc}") from exc
                dst_pre = sqlite3.connect(str(pre))
                try:
                    live.backup(dst_pre)
                finally:
                    dst_pre.close()
            # Reemplazo atómico vía copia a temporal y replace (sin handles abiertos)
            tmp = self.db_path.with_suffix(".db.restoring")
            shutil.copy2(src, tmp)
            tmp.replace(self.db_path)
        # Migrar inmediatamente el respaldo restaurado (p. ej. v0.13 -> v0.18.5) y verificar salud
        self.init_db()
        return {
            "restored_from": name,
            "pre_restore_backup": pre.name,
            "db_path": str(self.db_path),
            "db_health": self.db_health,
            "version": APP_VERSION,
        }

    # ---------- Accounts ----------
    def list_accounts(self, include_archived: bool = True) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            sql = """
                SELECT a.id, a.name, a.account_type, a.broker, a.initial_balance, a.currency, a.archived,
                       COALESCE(a.mt5_login, '') AS mt5_login,
                       COUNT(t.id) AS trades_count,
                       COALESCE(SUM(t.net), 0.0) AS net_pnl
                FROM accounts a
                LEFT JOIN trades t ON t.account_id = a.id
            """
            if not include_archived:
                sql += " WHERE COALESCE(a.archived, 0) = 0"
            sql += " GROUP BY a.id ORDER BY COALESCE(a.archived, 0) ASC, a.id ASC"
            rows = conn.execute(sql).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["archived"] = bool_int(d.get("archived"))
                d["net_pnl"] = round(float(d.get("net_pnl") or 0.0), 2)
                d["current_balance"] = round(float(d.get("initial_balance") or 0.0) + d["net_pnl"], 2)
                out.append(d)
            return out

    def create_account(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        name = str(payload.get("name") or "").strip()
        if not name:
            raise ValueError("El nombre de la cuenta es obligatorio.")
        broker = str(payload.get("broker") or "").strip()
        account_type = str(payload.get("account_type") or "Live").strip()
        currency = str(payload.get("currency") or "USD").strip().upper()
        initial_balance = safe_float(payload.get("initial_balance"), 0.0) or 0.0
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO accounts (name, account_type, broker, initial_balance, currency, archived)
                VALUES (?, ?, ?, ?, ?, 0)
                """,
                (name, account_type, broker, initial_balance, currency),
            )
            conn.commit()
            aid = cur.lastrowid
        return self.get_account(aid)

    def get_account(self, account_id: int) -> Dict[str, Any]:
        for acc in self.list_accounts(include_archived=True):
            if acc["id"] == account_id:
                return acc
        raise ValueError("Cuenta no encontrada.")

    def update_account(self, account_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
            if not row:
                raise ValueError("Cuenta no encontrada.")
            name = str(payload.get("name") if "name" in payload else row["name"]).strip()
            if not name:
                raise ValueError("El nombre de la cuenta es obligatorio.")
            broker = str(payload.get("broker") if "broker" in payload else (row["broker"] or "")).strip()
            account_type = str(
                payload.get("account_type") if "account_type" in payload else (row["account_type"] or "Live")
            ).strip()
            currency = str(
                payload.get("currency") if "currency" in payload else (row["currency"] or "USD")
            ).strip().upper()
            initial_balance = safe_float(
                payload.get("initial_balance") if "initial_balance" in payload else row["initial_balance"],
                row["initial_balance"],
            )
            archived = bool_int(payload["archived"]) if "archived" in payload else bool_int(row["archived"])
            existing_mt5 = str(row["mt5_login"] or "") if "mt5_login" in row.keys() else ""
            # El login MT5 solo lo asigna la sincronización, nunca el formulario.
            mt5_login = existing_mt5
            if existing_mt5 and (
                broker != str(row["broker"] or "").strip()
                or account_type != str(row["account_type"] or "Live").strip()
                or currency != str(row["currency"] or "USD").strip().upper()
                or abs(float(initial_balance or 0) - float(row["initial_balance"] or 0)) > 0.005
            ):
                raise ValueError("Cuenta vinculada a MT5: solo puedes cambiar el nombre.")
            conn.execute(
                """
                UPDATE accounts
                SET name=?, account_type=?, broker=?, initial_balance=?, currency=?, archived=?, mt5_login=?
                WHERE id=?
                """,
                (name, account_type, broker, initial_balance, currency, archived, mt5_login, account_id),
            )
            conn.commit()
        return self.get_account(account_id)

    def delete_account(self, account_id: int) -> None:
        with self._lock, self._connect() as conn:
            if not conn.execute("SELECT 1 FROM accounts WHERE id = ?", (account_id,)).fetchone():
                raise ValueError("Cuenta no encontrada.")
            if conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] <= 1:
                raise ValueError("No puedes borrar tu única cuenta. Crea otra primero.")
            # Respaldo obligatorio: si falla, no se borra nada.
            backups = self.db_path.parent / "backups"
            backups.mkdir(parents=True, exist_ok=True)
            target = backups / f"antes_borrar_cuenta_{datetime.now():%Y%m%d_%H%M%S_%f}.db"
            dst = sqlite3.connect(str(target))
            try:
                conn.backup(dst)
            finally:
                dst.close()
            conn.execute("DELETE FROM trades WHERE account_id = ?", (account_id,))
            conn.execute("DELETE FROM daily_journal WHERE account_id = ?", (account_id,))
            conn.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
            conn.commit()

    # ---------- Assets ----------
    def list_assets(self) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM assets ORDER BY symbol ASC").fetchall()
            return [_row_to_asset_api(r) for r in rows]

    def get_asset_by_symbol(self, symbol: str) -> Optional[Dict[str, Any]]:
        sym = str(symbol or "").strip().upper()
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM assets WHERE UPPER(symbol) = ?", (sym,)).fetchone()
            return _row_to_asset_api(row) if row else None

    def upsert_asset(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        symbol = str(payload.get("symbol") or "").strip().upper()
        if not symbol:
            raise ValueError("El símbolo del activo es obligatorio.")
        name = str(payload.get("name") or symbol).strip()
        vpp = safe_float(payload.get("value_per_point", payload.get("contract_size")), 1.0)
        if vpp is None or vpp <= 0:
            raise ValueError("El valor USD por punto y lote (size) debe ser mayor a 0.")
        min_vol = safe_float(payload.get("min_volume"), 0.01) or 0.01
        vol_step = safe_float(payload.get("volume_step", payload.get("tick_size")), 0.01) or 0.01
        comm_per_lot = abs(safe_float(payload.get("commission_per_lot"), 0.0) or 0.0)
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT id FROM assets WHERE UPPER(symbol) = ?", (symbol,)).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE assets
                    SET name=?, value_per_point=?, min_volume=?, volume_step=?, commission_per_lot=?
                    WHERE id=?
                    """,
                    (name, vpp, min_vol, vol_step, comm_per_lot, existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO assets (symbol, name, value_per_point, min_volume, volume_step, commission_per_lot)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (symbol, name, vpp, min_vol, vol_step, comm_per_lot),
                )
            conn.commit()
        asset = self.get_asset_by_symbol(symbol)
        if not asset:
            raise ValueError("No se pudo guardar el activo.")
        return asset

    def delete_asset(self, asset_id: int) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
            conn.commit()

    # ---------- Trades ----------
    def list_trades(
        self,
        account_id: Optional[int] = None,
        asset_symbol: Optional[str] = None,
        pnl_origin: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
        include_archived: bool = False,
    ) -> List[Dict[str, Any]]:
        clauses = []
        params: List[Any] = []
        if account_id:
            clauses.append("t.account_id = ?")
            params.append(int(account_id))
        elif not include_archived:
            clauses.append("COALESCE(a.archived, 0) = 0")
        if asset_symbol and asset_symbol.upper() not in ("ALL", "TODOS"):
            clauses.append("UPPER(t.asset) = ?")
            params.append(asset_symbol.strip().upper())
        if pnl_origin and pnl_origin.upper() not in ("ALL", "TODOS"):
            clauses.append("UPPER(COALESCE(t.pnl_source, 'NO IDENTIFICADO')) = ?")
            params.append(pnl_origin.strip().upper())
        if date_from:
            clauses.append("substr(COALESCE(t.trade_date, t.created_at), 1, 10) >= ?")
            params.append(date_from[:10])
        if date_to:
            clauses.append("substr(COALESCE(t.trade_date, t.created_at), 1, 10) <= ?")
            params.append(date_to[:10])
        if search:
            like = f"%{search.strip()}%"
            clauses.append(
                "(COALESCE(t.asset,'') LIKE ? OR COALESCE(a.name,'') LIKE ? OR COALESCE(t.strategy,'') LIKE ? OR COALESCE(t.notes,'') LIKE ?)"
            )
            params.extend([like, like, like, like])

        sql = """
            SELECT t.*, a.name AS account_name
            FROM trades t
            LEFT JOIN accounts a ON a.id = t.account_id
        """
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY COALESCE(t.trade_date, '') DESC, COALESCE(t.trade_time, '') DESC, t.id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"

        with self._lock, self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [_row_to_trade_api(r) for r in rows]

    def get_trade(self, trade_id: int) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT t.*, a.name AS account_name
                FROM trades t
                LEFT JOIN accounts a ON a.id = t.account_id
                WHERE t.id = ?
                """,
                (trade_id,),
            ).fetchone()
            if not row:
                raise ValueError("Operación no encontrada.")
            return _row_to_trade_api(row)

    def _prepare_trade_fields(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        account_id = safe_int(payload.get("account_id"), 0)
        if not account_id:
            accs = self.list_accounts(include_archived=False)
            if not accs:
                accs = self.list_accounts(include_archived=True)
            if not accs:
                raise ValueError("Crea una cuenta antes de registrar operaciones.")
            account_id = accs[0]["id"]

        asset_symbol = str(payload.get("asset") or payload.get("asset_symbol") or "").strip().upper()
        if not asset_symbol:
            raise ValueError("El activo es obligatorio.")

        direction = str(payload.get("direction") or "BUY").strip().upper()
        if direction not in ("BUY", "SELL"):
            direction = "BUY"

        raw_vol = payload.get("volume")
        if raw_vol in (None, ""):
            raise ValueError("El volumen es obligatorio y debe ser mayor a 0.")
        volume = safe_float(raw_vol, None, strict=True)
        if volume is None or volume <= 0:
            raise ValueError("El volumen debe ser mayor a 0.")

        raw_entry = payload.get("entry") if "entry" in payload else payload.get("entry_price")
        raw_exit = payload.get("exit") if "exit" in payload else payload.get("exit_price")
        pnl_real_pre = safe_float(payload.get("pnl_real"), None, strict=True)
        req_src_pre = str(payload.get("pnl_source") or payload.get("pnl_origin") or "").strip().upper()
        has_real_pnl = pnl_real_pre is not None or req_src_pre == "REAL"

        entry = safe_float(raw_entry, None if not has_real_pnl else 0.0, strict=True)
        exit_price = safe_float(raw_exit, None if not has_real_pnl else 0.0, strict=True)
        if not has_real_pnl:
            if entry is None or entry <= 0 or exit_price is None or exit_price <= 0:
                raise ValueError("Entrada y salida deben ser mayores a 0 cuando no registras un P/L neto real.")
        else:
            entry = 0.0 if entry is None else entry
            exit_price = 0.0 if exit_price is None else exit_price

        stop_loss = safe_float(payload.get("stop_loss"), None)
        take_profit = safe_float(payload.get("take_profit"), None)
        raw_comm = payload.get("commission")
        commission = None if raw_comm in (None, "") else abs(safe_float(raw_comm, 0.0, strict=True) or 0.0)
        swap = safe_float(payload.get("swap"), 0.0, strict=True) or 0.0
        fee = safe_float(payload.get("fee"), 0.0, strict=True) or 0.0
        pnl_real = safe_float(payload.get("pnl_real"), None, strict=True)

        asset = self.get_asset_by_symbol(asset_symbol)
        calc = calculate_pnl(
            direction=direction,
            volume=volume,
            entry=entry,
            exit_price=exit_price,
            asset=asset,
            pnl_real=pnl_real,
            commission=commission,
            swap=swap,
            fee=fee,
        )

        # Permitir preservar pnl_source explícito en edición cuando no cambia pnl_real
        req_src = str(payload.get("pnl_source") or payload.get("pnl_origin") or "").strip().upper()
        pnl_source = (
            normalize_pnl_source(req_src)
            if req_src in ("REAL", "ESTIMADO", "NO IDENTIFICADO") and pnl_real is None
            else calc["pnl_source"]
        )

        closed_raw = str(payload.get("closed_at") or "").strip()
        if closed_raw:
            dt = parse_dt(closed_raw)
            if not dt:
                raise ValueError(f"Fecha de cierre inválida: {closed_raw!r}. Usa formato YYYY-MM-DD o DD/MM/YYYY.")
            trade_date = dt.strftime("%Y-%m-%d")
            trade_time = dt.strftime("%H:%M")
        else:
            raw_td = str(payload.get("trade_date") or "").strip()
            if raw_td:
                dt = parse_dt(raw_td)
                if not dt:
                    raise ValueError(f"Fecha inválida: {raw_td!r}. Usa formato YYYY-MM-DD o DD/MM/YYYY.")
                trade_date = dt.strftime("%Y-%m-%d")
            else:
                trade_date = datetime.now().strftime("%Y-%m-%d")
            trade_time = str(payload.get("trade_time") or datetime.now().strftime("%H:%M")).strip()

        intensity = max(1, min(10, safe_int(payload.get("emotion_intensity"), 5)))
        lbl_before = str(payload.get("emotion_before_label") or payload.get("emotion_before") or "Neutral").strip()
        lbl_during = str(payload.get("emotion_during_label") or payload.get("emotion_during") or lbl_before).strip()
        lbl_after = str(payload.get("emotion_after_label") or payload.get("emotion_after") or "Neutral").strip()

        return {
            "account_id": account_id,
            "trade_date": trade_date,
            "trade_time": trade_time,
            "asset": asset_symbol,
            "session": str(payload.get("session") or "").strip(),
            "direction": direction,
            "volume": volume,
            "entry": entry,
            "exit": exit_price,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "commission": calc["commission"],
            "swap": calc["swap"],
            "fee": calc["fee"],
            "gross": calc["gross"],
            "net": calc["net"],

            "result": calc["result"],
            "strategy": str(payload.get("strategy") or "").strip(),
            "timeframe": str(payload.get("timeframe") or "").strip(),
            "emotion_before": intensity,
            "emotion_during": intensity,
            "emotion_after": intensity,
            "emotion_before_label": lbl_before,
            "emotion_during_label": lbl_during,
            "emotion_after_label": lbl_after,
            "followed_plan": None if bool(payload.get("clear_psychology")) else optional_bool_int(payload.get("followed_plan", 1)),
            "risk_respected": None if bool(payload.get("clear_psychology")) else optional_bool_int(payload.get("risk_respected", payload.get("respected_risk", 1))),
            "followed_rules": None if bool(payload.get("clear_psychology")) else optional_bool_int(payload.get("followed_rules", 1)),
            "impulsive": None if bool(payload.get("clear_psychology")) else optional_bool_int(payload.get("impulsive", payload.get("impulsivity", 0))),
            "overtrading": None if bool(payload.get("clear_psychology")) else optional_bool_int(payload.get("overtrading", 0)),
            "moved_sl": None if bool(payload.get("clear_psychology")) else optional_bool_int(payload.get("moved_sl", 0)),
            "early_close": None if bool(payload.get("clear_psychology")) else optional_bool_int(payload.get("early_close", 0)),
            "revenge": None if bool(payload.get("clear_psychology")) else optional_bool_int(payload.get("revenge", payload.get("revenge_trading", 0))),
            "notes": str(payload.get("notes") or payload.get("setup_notes") or "").strip(),
            "pnl_source": pnl_source,
        }

    def create_trade(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        payload = normalize_trade_payload_aliases(payload)
        fields = self._prepare_trade_fields(payload)
        fields["created_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cols = list(fields.keys())
        placeholders = ", ".join(["?"] * len(cols))
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                f"INSERT INTO trades ({', '.join(cols)}) VALUES ({placeholders})",
                [fields[c] for c in cols],
            )
            conn.commit()
            tid = cur.lastrowid
        return self.get_trade(tid)

    def update_trade(self, trade_id: int, payload: Dict[str, Any]) -> Dict[str, Any]:
        # Normalizar aliases ANTES del merge: existing trae entry/exit/asset canónicos
        # y el frontend manda entry_price/exit_price/asset_symbol. Sin esto, el merge
        # conserva los valores viejos y _prepare_trade_fields los prioriza.
        payload = normalize_trade_payload_aliases(payload)
        existing = self.get_trade(trade_id)
        merged = {**existing, **payload}
        if ("trade_date" in payload or "trade_time" in payload) and "closed_at" not in payload:
            merged["closed_at"] = ""
        if "pnl_real" in payload and payload["pnl_real"] in (None, ""):
            merged["pnl_real"] = None
        fields = self._prepare_trade_fields(merged)
        sets = ", ".join([f"{k}=?" for k in fields.keys()])
        with self._lock, self._connect() as conn:
            conn.execute(
                f"UPDATE trades SET {sets} WHERE id=?",
                [*fields.values(), trade_id],
            )
            conn.commit()
        return self.get_trade(trade_id)

    def delete_trade(self, trade_id: int) -> None:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM trades WHERE id = ?", (trade_id,))
            conn.commit()
            if cur.rowcount == 0:
                raise ValueError("Operación no encontrada.")

    # ---------- Daily Journal (Reflections) ----------
    def list_reflections(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT j.*, a.name AS account_name
                FROM daily_journal j
                LEFT JOIN accounts a ON a.id = j.account_id
                ORDER BY j.journal_date DESC, j.id DESC
                LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
            return [_row_to_journal_api(r) for r in rows]

    def create_reflection(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        journal_date = str(payload.get("journal_date") or payload.get("reflection_date") or date.today().isoformat())[:10]
        account_id = safe_int(payload.get("account_id"), 0) or None
        session = str(payload.get("session") or payload.get("mood") or "General").strip()
        summary = str(payload.get("summary") or "").strip()
        did_well = str(payload.get("did_well") or payload.get("followed_plan_summary") or "").strip()
        mistakes = str(payload.get("mistakes") or payload.get("mistakes_summary") or "").strip()
        lesson = str(payload.get("lesson") or payload.get("lessons_learned") or "").strip()
        next_plan = str(payload.get("next_plan") or payload.get("tomorrow_focus") or "").strip()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO daily_journal
                (account_id, journal_date, session, summary, did_well, mistakes, lesson, next_plan, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (account_id, journal_date, session, summary, did_well, mistakes, lesson, next_plan, now),
            )
            conn.commit()
            rid = cur.lastrowid
            row = conn.execute(
                """
                SELECT j.*, a.name AS account_name
                FROM daily_journal j
                LEFT JOIN accounts a ON a.id = j.account_id
                WHERE j.id = ?
                """,
                (rid,),
            ).fetchone()
            return _row_to_journal_api(row)

    def delete_reflection(self, reflection_id: int) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("DELETE FROM daily_journal WHERE id = ?", (reflection_id,))
            conn.commit()

    # ---------- Trading Calendar ----------
    def get_calendar_data(
        self,
        year: int,
        month: int,
        account_id: Optional[int] = None,
        asset_symbol: Optional[str] = None,
    ) -> Dict[str, Any]:
        month = max(1, min(12, int(month)))
        year = max(2000, min(2100, int(year)))
        month_prefix = f"{year:04d}-{month:02d}"
        month_names = [
            "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
        ]

        clauses = ["substr(COALESCE(t.trade_date, t.created_at), 1, 7) = ?"]
        params: List[Any] = [month_prefix]
        if account_id:
            clauses.append("t.account_id = ?")
            params.append(int(account_id))
        if asset_symbol and asset_symbol.upper() not in ("ALL", "TODOS"):
            clauses.append("UPPER(t.asset) = ?")
            params.append(asset_symbol.strip().upper())

        j_clauses = ["substr(COALESCE(j.journal_date, j.created_at), 1, 7) = ?"]
        j_params: List[Any] = [month_prefix]
        if account_id:
            j_clauses.append("(j.account_id = ? OR j.account_id IS NULL)")
            j_params.append(int(account_id))

        with self._lock, self._connect() as conn:
            t_rows = conn.execute(
                f"""
                SELECT t.id, t.account_id, a.name AS account_name,
                       t.trade_date, t.trade_time, t.asset, t.session,
                       t.direction, t.volume, t.entry, t.exit, t.net, t.gross,
                       t.result, t.strategy, t.pnl_source, t.notes, t.created_at
                FROM trades t
                LEFT JOIN accounts a ON a.id = t.account_id
                WHERE {" AND ".join(clauses)}
                ORDER BY COALESCE(t.trade_date, '') ASC, COALESCE(t.trade_time, '') ASC, t.id ASC
                """,
                params,
            ).fetchall()

            j_rows = conn.execute(
                f"""
                SELECT j.id, j.account_id, a.name AS account_name,
                       j.journal_date, j.session, j.summary, j.did_well,
                       j.mistakes, j.lesson, j.next_plan, j.created_at
                FROM daily_journal j
                LEFT JOIN accounts a ON a.id = j.account_id
                WHERE {" AND ".join(j_clauses)}
                ORDER BY j.journal_date ASC, j.id ASC
                """,
                j_params,
            ).fetchall()

        days: Dict[str, Dict[str, Any]] = {}

        def _ensure_day(dkey: str) -> Dict[str, Any]:
            return days.setdefault(
                dkey,
                {
                    "date": dkey,
                    "net_pnl": 0.0,
                    "total_trades": 0,
                    "wins": 0,
                    "losses": 0,
                    "bes": 0,
                    "win_rate": 0.0,
                    "has_journal": False,
                    "journals": [],
                    "trades": [],
                },
            )

        for r in t_rows:
            rd = dict(r)
            dkey = str(rd.get("trade_date") or rd.get("created_at") or "")[:10]
            if len(dkey) != 10:
                continue
            net = round(float(rd.get("net") or 0.0), 2)
            res = str(rd.get("result") or "").strip().upper()
            if res not in ("WIN", "LOSS", "BE"):
                res = classify_result(net)
            src = normalize_pnl_source(rd.get("pnl_source"))
            day = _ensure_day(dkey)
            day["net_pnl"] = round(day["net_pnl"] + net, 2)
            day["total_trades"] += 1
            if res == "WIN":
                day["wins"] += 1
            elif res == "LOSS":
                day["losses"] += 1
            else:
                day["bes"] += 1
            day["trades"].append(
                {
                    "id": rd["id"],
                    "account_id": rd["account_id"],
                    "account_name": rd.get("account_name") or "",
                    "trade_date": dkey,
                    "trade_time": str(rd.get("trade_time") or ""),
                    "asset": rd.get("asset") or "",
                    "session": rd.get("session") or "",
                    "direction": str(rd.get("direction") or "BUY").upper(),
                    "volume": float(rd.get("volume") or 0.0),
                    "entry": float(rd.get("entry") or 0.0),
                    "exit": float(rd.get("exit") or 0.0),
                    "net": net,
                    "gross": round(float(rd.get("gross") or 0.0), 2),
                    "result": res,
                    "strategy": rd.get("strategy") or "",
                    "pnl_source": src,
                    "notes": rd.get("notes") or "",
                }
            )

        for r in j_rows:
            jd = _row_to_journal_api(r)
            dkey = str(jd.get("journal_date") or "")[:10]
            if len(dkey) != 10:
                continue
            day = _ensure_day(dkey)
            day["has_journal"] = True
            day["journals"].append(jd)

        # Compute day win rates and month summary
        total_trades = 0
        total_wins = 0
        total_losses = 0
        total_bes = 0
        month_net = 0.0
        traded_days = 0
        win_days = 0
        loss_days = 0
        be_days = 0
        best_day = None
        worst_day = None

        for dkey, day in days.items():
            if day["total_trades"] > 0:
                day["win_rate"] = round((day["wins"] / day["total_trades"]) * 100.0, 1)
                traded_days += 1
                total_trades += day["total_trades"]
                total_wins += day["wins"]
                total_losses += day["losses"]
                total_bes += day["bes"]
                month_net = round(month_net + day["net_pnl"], 2)
                if day["net_pnl"] > 0.004:
                    win_days += 1
                elif day["net_pnl"] < -0.004:
                    loss_days += 1
                else:
                    be_days += 1
                if best_day is None or day["net_pnl"] > best_day["net_pnl"]:
                    best_day = {"date": dkey, "net_pnl": day["net_pnl"]}
                if worst_day is None or day["net_pnl"] < worst_day["net_pnl"]:
                    worst_day = {"date": dkey, "net_pnl": day["net_pnl"]}

        avg_per_day = round(month_net / traded_days, 2) if traded_days > 0 else 0.0
        month_wr = round((total_wins / total_trades) * 100.0, 1) if total_trades > 0 else 0.0

        # Build Mon-Sun calendar weeks
        cal = calendar.Calendar(firstweekday=0)
        weeks = []
        for idx, week_dates in enumerate(cal.monthdatescalendar(year, month), start=1):
            w_iso = [d.isoformat() for d in week_dates]
            w_net = 0.0
            w_trades = 0
            w_days = 0
            for d in week_dates:
                if d.month == month:
                    info = days.get(d.isoformat())
                    if info and info["total_trades"] > 0:
                        w_net = round(w_net + info["net_pnl"], 2)
                        w_trades += info["total_trades"]
                        w_days += 1
            weeks.append(
                {
                    "week_num": idx,
                    "dates": w_iso,
                    "net_pnl": w_net,
                    "total_trades": w_trades,
                    "traded_days": w_days,
                }
            )

        return {
            "year": year,
            "month": month,
            "month_label": f"{month_names[month]} {year}",
            "summary": {
                "net_pnl": month_net,
                "total_trades": total_trades,
                "traded_days": traded_days,
                "win_days": win_days,
                "loss_days": loss_days,
                "be_days": be_days,
                "wins": total_wins,
                "losses": total_losses,
                "bes": total_bes,
                "win_rate": month_wr,
                "best_day": best_day,
                "worst_day": worst_day,
                "avg_per_traded_day": avg_per_day,
            },
            "days": days,
            "weeks": weeks,
        }

    # ---------- Initial Balance Helper ----------
    def total_initial_balance(self, account_id: Optional[int] = None) -> float:
        if account_id:
            for a in self.list_accounts(include_archived=True):
                if a["id"] == int(account_id):
                    return float(a["initial_balance"] or 0.0)
            return 0.0
        accounts = self.list_accounts(include_archived=False)
        return sum(float(a["initial_balance"] or 0.0) for a in accounts)

    # ---------- Export CSV & Backup ----------
    def export_trades_csv(
        self,
        include_archived: bool = False,
        account_id: Optional[str] = None,
        asset: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        origin: Optional[str] = None,
    ) -> str:
        acc_int = safe_int(account_id, 0) if account_id not in (None, "") else None
        trades = self.list_trades(
            include_archived=include_archived,
            account_id=acc_int if acc_int else None,
            asset_symbol=(asset or None),
            pnl_origin=(origin or None),
            date_from=(date_from or None),
            date_to=(date_to or None),
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        headers = [
            "id",
            "trade_date",
            "trade_time",
            "account_name",
            "asset",
            "session",
            "direction",
            "volume",
            "entry",
            "exit",
            "stop_loss",
            "take_profit",
            "commission",
            "gross",
            "net",
            "result",
            "pnl_source",
            "strategy",
            "timeframe",
            "emotion_before_label",
            "emotion_during_label",
            "emotion_after_label",
            "followed_plan",
            "risk_respected",
            "followed_rules",
            "impulsive",
            "overtrading",
            "moved_sl",
            "early_close",
            "revenge",
            "notes",
        ]
        writer.writerow(headers)
        for t in trades:
            writer.writerow([t.get(h, "") for h in headers])
        return buf.getvalue()

    # ---------- Momento de oración (diario, no destructivo) ----------
    def get_prayer(self, prayer_date: str) -> Dict[str, Any]:
        d_str = str(prayer_date or "").strip()[:10]
        if not d_str:
            d_str = datetime.now().strftime("%Y-%m-%d")
        try:
            datetime.strptime(d_str, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("Fecha de oración inválida. Usa AAAA-MM-DD.") from exc
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT prayer_date, prayed, gratitude, updated_at FROM daily_prayer WHERE prayer_date = ?",
                (d_str,),
            ).fetchone()
            if not row:
                return {"prayer_date": d_str, "prayed": False, "gratitude": "", "updated_at": ""}
            return {
                "prayer_date": str(row["prayer_date"]),
                "prayed": bool(row["prayed"]),
                "gratitude": str(row["gratitude"] or ""),
                "updated_at": str(row["updated_at"] or ""),
            }

    def save_prayer(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        d_str = str(payload.get("prayer_date") or payload.get("date") or "").strip()[:10]
        if not d_str:
            d_str = datetime.now().strftime("%Y-%m-%d")
        try:
            datetime.strptime(d_str, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("Fecha de oración inválida. Usa AAAA-MM-DD.") from exc
        prayed = 1 if payload.get("prayed") else 0
        gratitude = str(payload.get("gratitude") or "").strip()[:300]
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO daily_prayer (prayer_date, prayed, gratitude, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(prayer_date) DO UPDATE SET
                    prayed = excluded.prayed,
                    gratitude = excluded.gratitude,
                    updated_at = excluded.updated_at
                """,
                (d_str, prayed, gratitude, now_str),
            )
            conn.commit()
        return {"prayer_date": d_str, "prayed": bool(prayed), "gratitude": gratitude, "updated_at": now_str}

    # ---------- Sincronización MT5 (solo lectura) ----------
    def sync_mt5_trades(self, payload: Dict[str, Any], mt5_module: Any = None) -> Dict[str, Any]:
        raw_acc_id = payload.get("account_id")
        if raw_acc_id in (None, ""):
            raise ValueError("Selecciona una cuenta destino para sincronizar.")
        account_id = safe_int(raw_acc_id, 0)
        if account_id < 0 or (account_id == 0 and not payload.get("dry_run")):
            raise ValueError("Cuenta destino inválida.")

        dry_run = bool(payload.get("dry_run", False))
        start_raw = str(payload.get("start_date") or "").strip()
        end_raw = str(payload.get("end_date") or "").strip()
        days_raw = payload.get("days")

        now = datetime.now()
        if start_raw or end_raw:
            if not start_raw or not end_raw:
                raise ValueError("Debes indicar ambas fechas (Desde y Hasta) para el rango personalizado.")
            try:
                start_dt = datetime.strptime(start_raw[:10], "%Y-%m-%d").replace(hour=0, minute=0, second=0)
                end_dt = datetime.strptime(end_raw[:10], "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            except ValueError as exc:
                raise ValueError("Formato de fecha inválido. Usa AAAA-MM-DD.") from exc
            if end_dt < start_dt:
                raise ValueError("La fecha final no puede ser anterior a la fecha inicial.")
        else:
            days = safe_int(days_raw, 30)
            if days <= 0 or days > 3650:
                raise ValueError("El rango en días debe estar entre 1 y 3650.")
            end_dt = now
            start_dt = now - timedelta(days=days)

        # Validar que la cuenta destino exista
        with self._lock, self._connect() as conn:
            acc_row = conn.execute(
                "SELECT id, name, COALESCE(mt5_login, '') AS mt5_login FROM accounts WHERE id = ?",
                (account_id,),
            ).fetchone()
            if not acc_row and account_id:
                raise ValueError("La cuenta destino seleccionada no existe.")
            acc_name = str(acc_row["name"] or "") if acc_row else "Cuenta nueva"
            existing_mt5_login = str(acc_row["mt5_login"] or "") if acc_row else ""

        allow_login_mismatch = bool(payload.get("allow_login_mismatch", False))
        lookback_days = safe_int(payload.get("lookback_days"), 120)
        lookback_days = max(1, min(3650, lookback_days or 120))
        fetched = mt5_sync.fetch_closed_positions(
            start_dt, end_dt, mt5_module=mt5_module, lookback_days=lookback_days
        )
        acc_info = fetched["account_info"]
        positions = fetched["positions"]
        non_trade_summary = fetched.get("non_trade_summary") or {"count": 0, "total": 0.0}
        mt5_login = str(acc_info.get("login") or "").strip()

        expected = str(payload.get("expected_login") or "").strip()
        if expected and expected != mt5_login:
            raise ValueError('La cuenta abierta en MT5 cambió. Pulsa "Detectar cuenta" y vuelve a elegir.')

        if existing_mt5_login and mt5_login and existing_mt5_login != mt5_login and not allow_login_mismatch:
            raise ValueError(
                f"La cuenta '{acc_name}' está vinculada al login MT5 {existing_mt5_login}, "
                f"pero el terminal abierto tiene la cuenta {mt5_login}. "
                "Cambia de cuenta en MetaTrader 5 o selecciona la cuenta correcta en YasFroRdz para evitar mezclar historiales."
            )

        imported = 0
        moved = 0
        updated = 0
        skipped_duplicates = 0
        net_total = 0.0
        created_assets: List[str] = []
        preview: List[Dict[str, Any]] = []
        created_at_now = now.strftime("%Y-%m-%d %H:%M:%S")

        with self._lock, self._connect() as conn:
            # external_id -> (id, net) para decidir si hay que refrescar un cierre parcial previo
            existing_ext: Dict[str, Tuple[int, float]] = {}
            for r in conn.execute(
                "SELECT id, external_id, net FROM trades WHERE external_id IS NOT NULL AND external_id != ''"
            ).fetchall():
                existing_ext[str(r[1])] = (int(r[0]), float(r[2] or 0.0))

            if not dry_run and mt5_login and payload.get("relink"):
                # Respaldo antes de mover; solo se mueven las operaciones de este login MT5.
                backups = self.db_path.parent / "backups"
                backups.mkdir(parents=True, exist_ok=True)
                with contextlib.closing(
                    sqlite3.connect(str(backups / f"antes_mover_mt5_{datetime.now():%Y%m%d_%H%M%S_%f}.db"))
                ) as dst:
                    conn.backup(dst)
                moved = conn.execute(
                    "UPDATE trades SET account_id = ? WHERE external_id LIKE ? AND account_id <> ?",
                    (account_id, f"MT5:{mt5_login}:%", account_id),
                ).rowcount
                conn.execute(
                    "UPDATE accounts SET mt5_login = '' WHERE mt5_login = ? AND id <> ?",
                    (mt5_login, account_id),
                )

            if not dry_run and mt5_login and not existing_mt5_login:
                conn.execute(
                    "UPDATE accounts SET mt5_login = ? WHERE id = ?",
                    (mt5_login, account_id),
                )
            # Los datos reales del vínculo prevalecen (nunca los de otro login).
            if not dry_run and mt5_login and existing_mt5_login in ("", mt5_login):
                real_broker = str(acc_info.get("company") or acc_info.get("server") or "").strip()
                real_currency = str(acc_info.get("currency") or "").strip().upper()
                conn.execute(
                    "UPDATE accounts SET broker = COALESCE(NULLIF(?, ''), broker), "
                    "currency = COALESCE(NULLIF(?, ''), currency) WHERE id = ?",
                    (real_broker, real_currency, account_id),
                )

            existing_assets = {
                str(r[0]).upper()
                for r in conn.execute("SELECT symbol FROM assets").fetchall()
            }

            for pos in positions:
                ext_id = str(pos["external_id"])
                symbol = str(pos["asset"]).strip().upper()
                new_net = float(pos["net"])
                is_dup = ext_id in existing_ext

                if dry_run:
                    p_copy = dict(pos)
                    if is_dup:
                        old_net = existing_ext[ext_id][1]
                        needs_refresh = abs(old_net - new_net) > 1e-9
                        p_copy["is_duplicate"] = not needs_refresh
                        p_copy["will_update"] = needs_refresh
                        if needs_refresh:
                            net_total += new_net - old_net
                        else:
                            skipped_duplicates += 1
                    else:
                        p_copy["is_duplicate"] = False
                        p_copy["will_update"] = False
                        net_total += new_net
                    preview.append(p_copy)
                    continue

                if symbol and symbol not in existing_assets:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO assets
                        (symbol, name, value_per_point, min_volume, volume_step, commission_per_lot)
                        VALUES (?, ?, 1.0, 0.01, 0.01, 0.0)
                        """,
                        (symbol, symbol),
                    )
                    existing_assets.add(symbol)
                    created_assets.append(symbol)

                if is_dup:
                    trade_id, old_net = existing_ext[ext_id]
                    # Refrescar si el neto/volumen cambió (cierre parcial previo → cierre total).
                    # No tocamos flags psicológicos ni notas editadas a mano salvo notes de broker.
                    cur = conn.execute(
                        """
                        UPDATE trades SET
                            trade_date = ?, trade_time = ?, asset = ?, direction = ?,
                            volume = ?, entry = ?, exit = ?,
                            commission = ?, gross = ?, net = ?, swap = ?, fee = ?,
                            result = ?, notes = CASE
                                WHEN notes IS NULL OR notes = '' OR notes LIKE '%Cierre%'
                                     OR notes LIKE '%ejecuciones%' OR notes LIKE '%INOUT%'
                                THEN ?
                                ELSE notes
                            END,
                            pnl_source = 'REAL', broker_source = 'MT5'
                        WHERE id = ? AND external_id = ?
                        """,
                        (
                            pos["trade_date"],
                            pos["trade_time"],
                            symbol,
                            pos["direction"],
                            float(pos["volume"]),
                            float(pos["entry"]),
                            float(pos["exit"]),
                            float(pos["commission"]),
                            float(pos["gross"]),
                            new_net,
                            float(pos["swap"]),
                            float(pos.get("fee") or 0.0),
                            pos["result"],
                            pos.get("notes") or "",
                            trade_id,
                            ext_id,
                        ),
                    )
                    if cur.rowcount == 1 and abs(old_net - new_net) > 1e-9:
                        updated += 1
                        net_total += new_net - old_net
                        existing_ext[ext_id] = (trade_id, new_net)
                    else:
                        skipped_duplicates += 1
                    continue

                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO trades (
                        account_id, trade_date, trade_time, asset, session, direction,
                        volume, entry, exit, stop_loss, take_profit,
                        commission, gross, net, swap, fee, result,
                        strategy, timeframe, notes, created_at,
                        emotion_before_label, emotion_during_label, emotion_after_label,
                        followed_plan, risk_respected, followed_rules,
                        impulsive, overtrading, moved_sl, early_close, revenge,
                        pnl_source, external_id, broker_source
                    ) VALUES (
                        ?, ?, ?, ?, '', ?, ?, ?, ?, NULL, NULL,
                        ?, ?, ?, ?, ?, ?, '', '', ?, ?,
                        'Neutral', 'Neutral', 'Neutral',
                        NULL, NULL, NULL,
                        NULL, NULL, NULL, NULL, NULL,
                        'REAL', ?, 'MT5'
                    )
                    """,
                    (
                        account_id,
                        pos["trade_date"],
                        pos["trade_time"],
                        symbol,
                        pos["direction"],
                        float(pos["volume"]),
                        float(pos["entry"]),
                        float(pos["exit"]),
                        float(pos["commission"]),
                        float(pos["gross"]),
                        new_net,
                        float(pos["swap"]),
                        float(pos.get("fee") or 0.0),
                        pos["result"],
                        pos.get("notes") or "",
                        created_at_now,
                        ext_id,
                    ),
                )
                if cur.rowcount == 1:
                    imported += 1
                    net_total += new_net
                    existing_ext[ext_id] = (int(cur.lastrowid or 0), new_net)
                else:
                    skipped_duplicates += 1

            if not dry_run:
                conn.commit()

        would_import = imported + updated if not dry_run else sum(
            1 for p in preview if not p.get("is_duplicate")
        )
        return {
            "dry_run": dry_run,
            "account_id": account_id,
            "account_name": acc_name,
            "account_info": acc_info,
            "date_from": start_dt.strftime("%Y-%m-%d"),
            "date_to": end_dt.strftime("%Y-%m-%d"),
            "deals_count": fetched["deals_count"],
            "non_trade_summary": non_trade_summary,
            "skipped_missing_entry": int(fetched.get("skipped_missing_entry", 0)),
            "lookback_days": int(fetched.get("lookback_days", lookback_days)),
            "total_found": len(positions),
            "imported": imported,
            "moved": moved,
            "updated": updated,
            "would_import": would_import,
            "skipped_duplicates": skipped_duplicates,
            "net_total": round(net_total, 2),
            "created_assets": created_assets,
            "preview": preview if dry_run else [],
        }

    def backup_db_bytes(self) -> Tuple[str, bytes]:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"trading_journal_yas_backup_{ts}.db"
        with self._lock, tempfile.TemporaryDirectory() as tmp_dir:
            temp_path = Path(tmp_dir) / backup_name
            with self._connect() as src_conn, contextlib.closing(sqlite3.connect(str(temp_path))) as dst_conn:
                src_conn.backup(dst_conn)
            data = temp_path.read_bytes()
        return backup_name, data


class YasFroRdzHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class AppHandler(BaseHTTPRequestHandler):
    store: Store
    data_dir: Path
    shutdown_event: threading.Event
    last_heartbeat: float = 0.0
    heartbeat_lock = threading.Lock()

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _touch_heartbeat(self) -> None:
        with AppHandler.heartbeat_lock:
            AppHandler.last_heartbeat = time.time()

    def _is_local_request(self) -> bool:
        """Solo acepta clientes locales (Host 127.0.0.1/localhost y Origin local si existe)."""
        host = (self.headers.get("Host") or "").strip().lower()
        hostname = host.split("%")[0].split(":")[0]
        if hostname not in ("127.0.0.1", "localhost", "::1", ""):
            return False
        origin = (self.headers.get("Origin") or "").strip()
        if origin:
            try:
                parsed = urllib.parse.urlparse(origin)
                oh = (parsed.hostname or "").lower()
                if oh not in ("127.0.0.1", "localhost", "::1"):
                    return False
            except Exception:
                return False
        return True

    def _reject_nonlocal(self) -> bool:
        if self._is_local_request():
            return False
        try:
            self._send_json({"error": "Solo se permiten peticiones locales (127.0.0.1)."}, status=403)
        except Exception:
            try:
                self.send_error(HTTPStatus.FORBIDDEN, "Local only")
            except Exception:
                pass
        return True

    def _send_json(self, data: Any, status: int = 200) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def _send_empty(self, status: int = 204) -> None:
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()

    def _handle_500(self, exc: Exception) -> None:
        _write_error_log(traceback.format_exc())
        try:
            self._send_json({"error": f"Error interno: {exc}"}, status=500)
        except Exception:
            pass

    def do_OPTIONS(self) -> None:
        if self._reject_nonlocal():
            return
        self._send_empty(204)

    def _read_json(self) -> Dict[str, Any]:
        raw_len = self.headers.get("Content-Length") or "0"
        try:
            length = int(raw_len)
        except ValueError as exc:
            raise ValueError("Cabecera Content-Length inválida.") from exc
        if length < 0 or length > 2 * 1024 * 1024:
            raise ValueError("Cuerpo JSON fuera de rango permitido (máximo 2 MB).")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"JSON inválido o malformado: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("El cuerpo JSON debe ser un objeto.")
        return data

    def _serve_static(self, rel_path: str) -> None:
        clean = rel_path.lstrip("/").split("?")[0]
        if not clean:
            clean = "index.html"
        file_path = (WEB_DIR / clean).resolve()
        if not file_path.is_relative_to(WEB_DIR.resolve()) or not file_path.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "Archivo no encontrado")
            return
        ctype, _ = mimetypes.guess_type(str(file_path))
        if file_path.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif file_path.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif file_path.suffix == ".html":
            ctype = "text/html; charset=utf-8"
        elif file_path.suffix.lower() == ".png":
            ctype = "image/png"
        elif file_path.suffix.lower() == ".webp":
            ctype = "image/webp"
        elif file_path.suffix.lower() == ".ico":
            ctype = "image/x-icon"
        data = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def _query_params(self) -> Dict[str, str]:
        parsed = urllib.parse.urlparse(self.path)
        return {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}

    def do_GET(self) -> None:
        if self._reject_nonlocal():
            return
        self._touch_heartbeat()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = self._query_params()

        try:
            if path == "/favicon.ico":
                return self._send_empty(204)

            if path == "/api/backups":
                return self._send_json({"backups": self.store.list_backups()})

            if path == "/api/mt5/status":
                connect_flag = str(qs.get("connect") or "").strip().lower() in ("1", "true", "yes", "si")
                return self._send_json(mt5_sync.get_status(connect=connect_flag))

            if path == "/api/prayer":
                d_val = str(qs.get("date") or qs.get("prayer_date") or "").strip()
                return self._send_json(self.store.get_prayer(d_val))

            if path == "/api/health":
                return self._send_json(
                    {
                        "status": "ok",
                        "app": APP_NAME,
                        "version": APP_VERSION,
                        "db_path": str(self.store.db_path),
                        "db_health": getattr(self.store, "db_health", "unknown"),
                        "latest_daily_backup": getattr(self.store, "latest_daily_backup", ""),
                    }
                )

            if path in ("/api/bootstrap", "/api/dashboard"):
                prefs = load_ui_prefs(self.data_dir)
                accounts = self.store.list_accounts(include_archived=True)
                assets = self.store.list_assets()

                raw_acc = str(qs.get("account_id") or "").strip()
                f_acc = safe_int(raw_acc, 0) or None if raw_acc.lower() not in ("", "all", "todos") else None
                raw_asset = str(qs.get("asset") or qs.get("asset_symbol") or "").strip().upper()
                f_asset = raw_asset if raw_asset not in ("", "ALL", "TODOS") else None

                all_trades = self.store.list_trades()
                # If no account filter, keep active accounts scope for collective view when checking archived
                active_acc_ids = {int(a["id"]) for a in accounts if not a.get("archived")}
                scoped_trades = all_trades
                if f_acc:
                    scoped_trades = [t for t in all_trades if int(t.get("account_id") or 0) == f_acc]
                elif active_acc_ids:
                    scoped_trades = [t for t in all_trades if int(t.get("account_id") or 0) in active_acc_ids]

                filtered_trades = (
                    [t for t in scoped_trades if str(t.get("asset_symbol") or t.get("asset") or "").upper() == f_asset]
                    if f_asset
                    else scoped_trades
                )

                # When filtering a single asset, use 0.0 as baseline so equity measures pure asset P/L
                init_bal = 0.0 if f_asset else self.store.total_initial_balance(f_acc)
                stats = calculate_statistics(filtered_trades, init_bal)

                # Breakdowns:
                # - by_account respects asset filter (so clicking any account shows its exact slice for that asset)
                trades_for_acc_bd = [
                    t for t in (all_trades if f_acc else scoped_trades)
                    if (not f_asset or str(t.get("asset_symbol") or t.get("asset") or "").upper() == f_asset)
                ]
                if not f_acc:
                    acc_list_for_bd = [a for a in accounts if not a.get("archived")] or accounts
                else:
                    acc_list_for_bd = accounts
                by_account, _ = calculate_breakdowns(trades_for_acc_bd, acc_list_for_bd, assets)

                # - by_asset respects account filter
                _, by_asset = calculate_breakdowns(scoped_trades, accounts, assets)
                stats["by_asset"] = by_asset
                stats["by_account"] = by_account

                return self._send_json(
                    {
                        "app": APP_NAME,
                        "version": APP_VERSION,
                        "db_path": str(self.store.db_path),
                        "prefs": prefs,
                        "skins": VALID_SKINS,
                        "strategies": STRATEGIES,
                        "emotions": EMOTIONS,
                        "behaviors": [
                            {"key": k, "label": l, "kind": kd} for k, l, kd in BEHAVIOR_FIELDS
                        ],
                        "filters": {"account_id": f_acc, "asset": f_asset},
                        "accounts": accounts,
                        "assets": assets,
                        "trades": filtered_trades,
                        "all_trades": all_trades,
                        "stats": stats,
                        "by_account": by_account,
                        "by_asset": by_asset,
                        "daily_summary": calculate_daily_summary(filtered_trades, qs.get("date")),
                    }
                )

            if path == "/api/prefs":
                return self._send_json(load_ui_prefs(self.data_dir))

            if path == "/api/accounts":
                include_arch = qs.get("include_archived", "1") != "0"
                return self._send_json({"accounts": self.store.list_accounts(include_arch)})

            if path == "/api/assets":
                return self._send_json({"assets": self.store.list_assets()})

            if path == "/api/trades":
                account_id = safe_int(qs.get("account_id"), 0) or None
                asset_symbol = qs.get("asset") or qs.get("asset_symbol") or None
                pnl_origin = qs.get("origin") or qs.get("pnl_origin") or qs.get("pnl_source") or None
                date_from = qs.get("date_from") or None
                date_to = qs.get("date_to") or None
                search = qs.get("search") or None
                limit = safe_int(qs.get("limit"), 0) or None
                inc_arch = qs.get("include_archived", "0") == "1"
                trades = self.store.list_trades(
                    account_id=account_id,
                    asset_symbol=asset_symbol,
                    pnl_origin=pnl_origin,
                    date_from=date_from,
                    date_to=date_to,
                    search=search,
                    limit=limit,
                    include_archived=inc_arch,
                )
                init_bal = self.store.total_initial_balance(account_id)
                stats = calculate_statistics(trades, init_bal)
                return self._send_json({"trades": trades, "stats": stats})

            if path == "/api/calendar":
                today = date.today()
                year = safe_int(qs.get("year"), today.year)
                month = safe_int(qs.get("month"), today.month)
                account_id = safe_int(qs.get("account_id"), 0) or None
                asset_symbol = qs.get("asset") or qs.get("asset_symbol") or None
                data = self.store.get_calendar_data(year, month, account_id=account_id, asset_symbol=asset_symbol)
                return self._send_json(data)

            if path == "/api/analysis":
                account_id = safe_int(qs.get("account_id"), 0) or None
                asset_symbol = qs.get("asset") or None
                period = (qs.get("period") or "30d").strip().lower()
                d_from = (qs.get("date_from") or "").strip() or None
                d_to = (qs.get("date_to") or "").strip() or None
                if d_from or d_to:
                    if d_from:
                        try:
                            d1_obj = date.fromisoformat(d_from[:10])
                            d_from = d1_obj.isoformat()
                        except ValueError:
                            raise ValueError("Fecha 'Desde' inválida. Usa formato AAAA-MM-DD.")
                    else:
                        d1_obj = None
                    if d_to:
                        try:
                            d2_obj = date.fromisoformat(d_to[:10])
                            d_to = d2_obj.isoformat()
                        except ValueError:
                            raise ValueError("Fecha 'Hasta' inválida. Usa formato AAAA-MM-DD.")
                    else:
                        d2_obj = None
                    if d1_obj and d2_obj and d1_obj > d2_obj:
                        raise ValueError("La fecha 'Desde' no puede ser posterior a la fecha 'Hasta'.")
                    if d1_obj and not d2_obj:
                        d_to = date.today().isoformat()
                    elif d2_obj and not d1_obj:
                        d_from = d_to
                else:
                    d_from, d_to = period_bounds(period)
                trades = self.store.list_trades(
                    account_id=account_id,
                    asset_symbol=asset_symbol,
                    date_from=d_from,
                    date_to=d_to,
                )
                init_bal = 0.0 if asset_symbol else self.store.total_initial_balance(account_id)
                current_stats = calculate_statistics(trades, init_bal)
                all_accs = self.store.list_accounts(include_archived=True)
                all_assets_list = self.store.list_assets()
                an_by_account, an_by_asset = calculate_breakdowns(trades, all_accs, all_assets_list)
                current_stats["by_account"] = an_by_account
                current_stats["by_asset"] = an_by_asset

                compare_mode = (qs.get("compare_mode") or "none").strip().lower()
                if compare_mode not in ("none", "previous", "custom"):
                    compare_mode = "none"
                prev_from, prev_to = None, None
                compare_days_count = None
                prev_stats = None

                if compare_mode == "previous":
                    prev_from, prev_to = previous_period_bounds(d_from, d_to)
                elif compare_mode == "custom":
                    c_from = (qs.get("compare_from") or "").strip()
                    c_to = (qs.get("compare_to") or "").strip()
                    if c_from and c_to:
                        try:
                            c1 = date.fromisoformat(c_from[:10])
                            c2 = date.fromisoformat(c_to[:10])
                        except ValueError:
                            raise ValueError("Fechas de comparación inválidas. Usa formato AAAA-MM-DD.")
                        if c1 > c2:
                            raise ValueError("En la comparación, 'Desde' no puede ser posterior a 'Hasta'.")
                        prev_from, prev_to = c1.isoformat(), c2.isoformat()
                    elif c_from or c_to:
                        raise ValueError("Debes indicar ambas fechas (Desde y Hasta) para comparar con un rango personalizado.")

                if prev_from and prev_to:
                    c1_obj = date.fromisoformat(prev_from[:10])
                    c2_obj = date.fromisoformat(prev_to[:10])
                    compare_days_count = (c2_obj - c1_obj).days + 1
                    prev_trades = self.store.list_trades(
                        account_id=account_id,
                        asset_symbol=asset_symbol,
                        date_from=prev_from,
                        date_to=prev_to,
                    )
                    prev_stats = calculate_statistics(prev_trades, init_bal)

                days_count = None
                daily_breakdown = []
                if d_from and d_to:
                    d1_obj = date.fromisoformat(d_from[:10])
                    d2_obj = date.fromisoformat(d_to[:10])
                    days_count = (d2_obj - d1_obj).days + 1
                    if 1 <= days_count <= 92:
                        day_map = {}
                        for t in trades:
                            td = str(t.get("trade_date") or "").strip()[:10]
                            if not td:
                                continue
                            bucket = day_map.setdefault(td, {"date": td, "trades": 0, "wins": 0, "losses": 0, "be": 0, "net": 0.0})
                            bucket["trades"] += 1
                            res_lbl = _trade_result(t)
                            if res_lbl == "WIN":
                                bucket["wins"] += 1
                            elif res_lbl == "LOSS":
                                bucket["losses"] += 1
                            else:
                                bucket["be"] += 1
                            bucket["net"] += _trade_net(t)
                        for offset in range(days_count):
                            cur_d = (d1_obj + timedelta(days=offset)).isoformat()
                            b = day_map.get(cur_d, {"date": cur_d, "trades": 0, "wins": 0, "losses": 0, "be": 0, "net": 0.0})
                            b["net"] = round(b["net"], 2)
                            daily_breakdown.append(b)

                return self._send_json(
                    {
                        "period": period,
                        "date_from": d_from,
                        "date_to": d_to,
                        "days_count": days_count,
                        "daily_breakdown": daily_breakdown,
                        "compare_mode": compare_mode,
                        "compare_days_count": compare_days_count,
                        "prev_from": prev_from,
                        "prev_to": prev_to,

                        "current": current_stats,
                        "previous": prev_stats,
                    }
                )

            if path == "/api/psychology":
                account_id = safe_int(qs.get("account_id"), 0) or None
                asset_symbol = qs.get("asset") or None
                date_from = qs.get("date_from") or None
                date_to = qs.get("date_to") or None
                target_day = qs.get("day") or date.today().isoformat()
                trades = self.store.list_trades(
                    account_id=account_id,
                    asset_symbol=asset_symbol,
                    date_from=date_from,
                    date_to=date_to,
                )
                summary = calculate_psychology_summary(trades)
                all_trades_for_day = self.store.list_trades(account_id=account_id)
                daily = calculate_daily_summary(all_trades_for_day, target_day)
                reflections = self.store.list_reflections()
                return self._send_json(
                    {
                        "summary": summary,
                        "daily_summary": daily,
                        "reflections": reflections,
                    }
                )

            if path in ("/api/reflections", "/api/journal"):
                return self._send_json({"reflections": self.store.list_reflections()})

            if path == "/api/export/csv":
                csv_text = self.store.export_trades_csv(
                    account_id=qs.get("account_id") or None,
                    asset=qs.get("asset") or None,
                    date_from=qs.get("date_from") or None,
                    date_to=qs.get("date_to") or None,
                    origin=qs.get("origin") or None,
                )
                data = csv_text.encode("utf-8-sig")
                fname = f"yasfrodz_operaciones_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(data)
                return

            if path == "/api/backup/db":
                fname, data = self.store.backup_db_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(data)
                return

            self._serve_static(path)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)
        except Exception as exc:
            self._handle_500(exc)

    def do_POST(self) -> None:
        if self._reject_nonlocal():
            return
        self._touch_heartbeat()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            # shutdown / heartbeat pueden llegar sin cuerpo (sendBeacon)
            if path == "/api/shutdown":
                try:
                    self._read_json()
                except Exception:
                    pass
                self._send_json({"status": "shutting_down"})
                threading.Thread(target=self.shutdown_event.set, daemon=True).start()
                return

            if path == "/api/heartbeat":
                try:
                    self._read_json()
                except Exception:
                    pass
                return self._send_json({"status": "ok", "version": APP_VERSION})

            payload = self._read_json()

            if path == "/api/mt5/sync":
                return self._send_json(self.store.sync_mt5_trades(payload))

            if path == "/api/prayer":
                return self._send_json(self.store.save_prayer(payload))

            if path == "/api/prefs":
                saved = save_ui_prefs(self.data_dir, payload)
                return self._send_json(saved)

            if path == "/api/accounts":
                acc = self.store.create_account(payload)
                return self._send_json({"account": acc}, status=201)

            if path == "/api/assets":
                asset = self.store.upsert_asset(payload)
                return self._send_json({"asset": asset}, status=201)

            if path == "/api/trades":
                trade = self.store.create_trade(payload)
                return self._send_json({"trade": trade}, status=201)

            if path in ("/api/reflections", "/api/journal"):
                ref = self.store.create_reflection(payload)
                return self._send_json({"reflection": ref}, status=201)

            if path == "/api/backups/restore":
                result = self.store.restore_backup(str(payload.get("filename") or ""))
                return self._send_json(result)

            self._send_json({"error": "Endpoint no encontrado."}, status=404)
        except sqlite3.IntegrityError as exc:
            self._send_json({"error": f"Registro duplicado o inválido: {exc}"}, status=409)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)
        except RuntimeError as exc:
            self._send_json({"error": str(exc)}, status=503)
        except Exception as exc:
            self._handle_500(exc)

    def do_PUT(self) -> None:
        if self._reject_nonlocal():
            return
        self._touch_heartbeat()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            payload = self._read_json()

            if path == "/api/prayer":
                return self._send_json(self.store.save_prayer(payload))

            if path.startswith("/api/accounts/"):
                aid = int(path.rsplit("/", 1)[-1])
                acc = self.store.update_account(aid, payload)
                return self._send_json({"account": acc})

            if path.startswith("/api/trades/"):
                tid = int(path.rsplit("/", 1)[-1])
                trade = self.store.update_trade(tid, payload)
                return self._send_json({"trade": trade})

            if path.startswith("/api/assets/"):
                asset = self.store.upsert_asset(payload)
                return self._send_json({"asset": asset})

            if path == "/api/prefs":
                saved = save_ui_prefs(self.data_dir, payload)
                return self._send_json(saved)

            self._send_json({"error": "Endpoint no encontrado."}, status=404)
        except sqlite3.IntegrityError as exc:
            self._send_json({"error": f"Registro duplicado o inválido: {exc}"}, status=409)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)
        except Exception as exc:
            self._handle_500(exc)

    def do_DELETE(self) -> None:
        if self._reject_nonlocal():
            return
        self._touch_heartbeat()
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        try:
            if path.startswith("/api/accounts/"):
                aid = int(path.rsplit("/", 1)[-1])
                self.store.delete_account(aid)
                return self._send_json({"deleted": aid})

            if path.startswith("/api/trades/"):
                tid = int(path.rsplit("/", 1)[-1])
                self.store.delete_trade(tid)
                return self._send_json({"deleted": tid})

            if path.startswith("/api/assets/"):
                aid = int(path.rsplit("/", 1)[-1])
                self.store.delete_asset(aid)
                return self._send_json({"deleted": aid})

            if path.startswith("/api/reflections/") or path.startswith("/api/journal/"):
                rid = int(path.rsplit("/", 1)[-1])
                self.store.delete_reflection(rid)
                return self._send_json({"deleted": rid})

            self._send_json({"error": "Endpoint no encontrado."}, status=404)
        except ValueError as exc:
            self._send_json({"error": str(exc)}, status=400)
        except Exception as exc:
            self._handle_500(exc)


def find_edge_executable() -> Optional[str]:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("msedge"),
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    return None


def wait_until_server_ready(url: str, timeout: float = 8.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1.5) as r1:
                if r1.status == 200:
                    with urllib.request.urlopen(f"{url}/", timeout=1.5) as r2:
                        if r2.status == 200:
                            return True
        except Exception:
            time.sleep(0.15)
    return False


def print_banner(url: str, db_path: Path, mode: str) -> None:
    _safe_print("=" * 60)
    _safe_print(f"  {APP_NAME} {APP_VERSION} - Servidor local activo")
    _safe_print(f"  URL:  {url}")
    _safe_print(f"  Base: {db_path}")
    _safe_print(f"  Modo: {mode}")
    _safe_print("  Para cerrar: pulsa Ctrl+C aqui o el boton de apagado en la app.")
    _safe_print("=" * 60, flush=True)


def launch_desktop_window(
    url: str,
    server: ThreadingHTTPServer,
    shutdown_event: threading.Event,
    db_path: Path,
    use_native: bool = False,
) -> None:
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    ready = wait_until_server_ready(url, timeout=8.0)
    if not ready:
        raise RuntimeError(f"El servidor local no respondio 200 OK en {url}")

    if use_native:
        try:
            import webview  # type: ignore

            print_banner(url, db_path, "pywebview (--native)")
            try:
                webview.create_window(
                    APP_NAME,
                    url,
                    width=1280,
                    height=820,
                    min_size=(400, 560),
                    resizable=True,
                    background_color="#0B0E17",
                )
                webview.start()
            finally:
                shutdown_event.set()
                server.shutdown()
                try:
                    server.server_close()
                except Exception:
                    pass
            return
        except Exception as exc:
            _safe_print(f"[AVISO] pywebview fallo ({exc}). Abriendo en Edge/navegador...")

    edge = find_edge_executable()
    if edge:
        try:
            print_banner(url, db_path, "Microsoft Edge (--app)")
            subprocess.Popen(
                [
                    edge,
                    f"--app={url}",
                    "--window-size=1420,880",
                    "--disable-extensions",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception as exc:
            _safe_print(f"[AVISO] No se pudo iniciar Edge ({exc}). Abriendo navegador predeterminado...")
            webbrowser.open(url)
    else:
        print_banner(url, db_path, "Navegador predeterminado")
        webbrowser.open(url)

    # Sin apagado agresivo por heartbeat para no cerrar la app al recargar (F5),
    # suspender el PC o congelar pestañas en segundo plano.
    AppHandler.last_heartbeat = time.time()
    try:
        while not shutdown_event.is_set():
            shutdown_event.wait(0.4)
    except KeyboardInterrupt:
        _safe_print("\n[INFO] Cerrando servidor local...")
    finally:
        server.shutdown()


def create_server(
    host: str = "127.0.0.1", port: int = 0, data_dir: Optional[Path] = None
) -> Tuple[ThreadingHTTPServer, int, threading.Event]:
    ddir = data_dir or get_data_dir()
    db_path = ddir / "trading_journal_yas.db"
    store = Store(db_path)
    shutdown_event = threading.Event()

    handler_cls = type(
        "YasFroRdzHandler",
        (AppHandler,),
        {"store": store, "data_dir": ddir, "shutdown_event": shutdown_event},
    )
    server = YasFroRdzHTTPServer((host, port), handler_cls)
    actual_port = server.server_address[1]
    return server, actual_port, shutdown_event


def _write_error_log(
    exc_text: str,
    max_bytes: int = 1024 * 1024,
    data_dir: Optional[Path] = None,
) -> Path:
    target_dir = Path(data_dir) if data_dir is not None else get_data_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    log_path = target_dir / "yasfrordz_error.log"
    try:
        if log_path.exists() and log_path.stat().st_size >= max_bytes:
            backup_log = log_path.with_name(f"{log_path.name}.1")
            if backup_log.exists():
                backup_log.unlink()
            log_path.replace(backup_log)
    except Exception:
        pass
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(f"\n--- {timestamp} ({APP_NAME} {APP_VERSION}) ---\n{exc_text}\n")
    return log_path


def main() -> None:
    # Autocomprobacion usada por COMPILAR_EXE.bat: 0 = MT5 carga dentro del .exe
    if "--check-mt5" in sys.argv:
        if mt5_sync.mt5 is None:
            _write_error_log(f"MetaTrader5 no carga: {mt5_sync.MT5_IMPORT_ERROR}")
            sys.exit(3)
        sys.exit(0)
    try:
        no_browser = "--no-browser" in sys.argv
        force_edge = "--edge" in sys.argv
        is_frozen = bool(getattr(sys, "frozen", False))
        use_native = "--native" in sys.argv and not force_edge  # Edge permite pantalla completa y Compacto
        port = 0
        for arg in sys.argv[1:]:
            if arg.startswith("--port="):
                port = safe_int(arg.split("=", 1)[1], 0)

        ddir = get_data_dir()
        db_path = ddir / "trading_journal_yas.db"
        port_file = ddir / "yasfrordz.port"

        # Instancia única con detección de versión: si corre otra versión, intenta cerrarla limpiamente.
        if not no_browser and port_file.is_file():
            try:
                old_port = int(port_file.read_text(encoding="utf-8").strip())
                old_url = f"http://127.0.0.1:{old_port}"
                with urllib.request.urlopen(f"{old_url}/api/health", timeout=1.0) as r:
                    if r.status == 200:
                        info = json.loads(r.read().decode("utf-8"))
                        running_ver = str(info.get("version") or "").strip()
                        if running_ver == APP_VERSION:
                            edge = find_edge_executable()
                            if edge:
                                subprocess.Popen([edge, f"--app={old_url}", "--window-size=1420,880", "--disable-extensions"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                            else:
                                webbrowser.open(old_url)
                            _safe_print(f"[INFO] {APP_NAME} {APP_VERSION} ya estaba abierto en {old_url}")
                            return
                        _safe_print(f"[AVISO] Detectada versión anterior ({running_ver or 'desconocida'}) en {old_url}. Intentando cerrarla...")
                        try:
                            shut_req = urllib.request.Request(
                                f"{old_url}/api/shutdown",
                                data=b"{}",
                                headers={"Content-Type": "application/json"},
                                method="POST",
                            )
                            urllib.request.urlopen(shut_req, timeout=1.5).close()
                            time.sleep(0.8)
                        except Exception:
                            _safe_print(f"[AVISO] No se pudo cerrar la instancia anterior automáticamente; iniciando {APP_VERSION} en un puerto libre.")
            except Exception:
                pass

        server, actual_port, shutdown_event = create_server(port=port, data_dir=ddir)
        url = f"http://127.0.0.1:{actual_port}"
        if not no_browser:
            try:
                port_file.write_text(str(actual_port), encoding="utf-8")
            except OSError:
                pass

        if no_browser:
            print_banner(url, db_path, "Solo servidor (--no-browser)")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                _safe_print("\n[INFO] Servidor detenido.")
            finally:
                server.shutdown()
        else:
            try:
                launch_desktop_window(url, server, shutdown_event, db_path, use_native=use_native)
            finally:
                try:
                    if port_file.is_file():
                        port_file.unlink()
                except OSError:
                    pass
    except Exception:
        tb = traceback.format_exc()
        log_path = _write_error_log(tb)
        _safe_print("\n[ERROR] No se pudo iniciar YasFroRdz:")
        _safe_print(tb)
        _safe_print(f"Detalle guardado en: {log_path}")
        if os.name == "nt":
            try:
                input("Pulsa Enter para cerrar esta ventana...")
            except EOFError:
                pass
        sys.exit(1)


if __name__ == "__main__":
    main()
