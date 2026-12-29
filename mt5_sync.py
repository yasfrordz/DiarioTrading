#!/usr/bin/env python3
"""
Módulo de sincronización local de solo lectura con MetaTrader 5 (MT5) para YasFroRdz v0.18.
- Importación opcional segura: si `MetaTrader5` no está instalado, la app sigue funcionando 100% offline.
- Estricto modo solo lectura: únicamente utiliza `initialize()`, `account_info()`,
  `history_deals_get()` y `shutdown()`. Nunca envía, modifica ni cierra órdenes.
- Exactitud contable con el historial de MT5:
    * Suma `profit`, `commission` (entrada + salida), `swap` y `fee`.
    * `net = round(total_profit + total_commission + total_swap + total_fee, 2)`.
    * Usa `utcfromtimestamp` (convención oficial de MetaQuotes) para coincidir con la hora
      del terminal MT5 sin desfasar fechas de madrugada por la zona horaria local.
    * Soporta `DEAL_ENTRY_IN`, `DEAL_ENTRY_OUT`, `DEAL_ENTRY_INOUT` (reversión) y `DEAL_ENTRY_OUT_BY`.
    * Resume movimientos no comerciales (balance, crédito, bonos, cargos, correcciones) sin importarlos como trades.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

try:
    import MetaTrader5 as mt5  # type: ignore
    MT5_IMPORT_ERROR = ""
except Exception as _exc:
    mt5 = None
    MT5_IMPORT_ERROR = f"{type(_exc).__name__}: {_exc}"

# Constantes estándar de MetaTrader 5 (con fallback para pruebas/mocks)
DEFAULT_DEAL_TYPE_BUY = 0
DEFAULT_DEAL_TYPE_SELL = 1
DEFAULT_DEAL_TYPE_BALANCE = 2
DEFAULT_DEAL_TYPE_CREDIT = 3
DEFAULT_DEAL_TYPE_CHARGE = 4
DEFAULT_DEAL_TYPE_CORRECTION = 5
DEFAULT_DEAL_TYPE_BONUS = 6
DEFAULT_DEAL_ENTRY_IN = 0
DEFAULT_DEAL_ENTRY_OUT = 1
DEFAULT_DEAL_ENTRY_INOUT = 2
DEFAULT_DEAL_ENTRY_OUT_BY = 3


def _get_const(mod: Any, name: str, fallback: int) -> int:
    val = getattr(mod, name, None)
    return int(val) if isinstance(val, int) else fallback


def _deal_attr(deal: Any, name: str, default: Any = None) -> Any:
    if isinstance(deal, dict):
        return deal.get(name, default)
    return getattr(deal, name, default)


def _format_last_error(mod: Any) -> str:
    fn = getattr(mod, "last_error", None)
    if callable(fn):
        try:
            err = fn()
            if err:
                return str(err)
        except Exception:
            pass
    return "error desconocido"


def _account_info_to_dict(info: Any) -> Optional[Dict[str, Any]]:
    if info is None:
        return None
    if isinstance(info, dict):
        getter = info.get
    else:
        getter = lambda k, d=None: getattr(info, k, d)
    login = getter("login", "")
    return {
        "login": str(login) if login is not None else "",
        "server": str(getter("server", "") or ""),
        "company": str(getter("company", "") or ""),
        "name": str(getter("name", "") or ""),
        "balance": round(float(getter("balance", 0.0) or 0.0), 2),
        "currency": str(getter("currency", "USD") or "USD"),
    }


def _classify_result(net: float) -> str:
    if net > 1e-9:
        return "WIN"
    if net < -1e-9:
        return "LOSS"
    return "BE"


def _weighted_avg_price(pairs: List[Tuple[float, float]]) -> float:
    total_vol = sum(v for v, _ in pairs if v > 0)
    if total_vol > 0:
        return sum(v * p for v, p in pairs if v > 0) / total_vol
    if pairs:
        return pairs[0][1]
    return 0.0


def _timestamp_to_date_time(ts: Any) -> Tuple[str, str]:
    """Convierte timestamp de MT5 en UTC naive (convención MetaQuotes) para evitar saltos de día."""
    try:
        dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
        return dt.strftime("%Y-%m-%d"), dt.strftime("%H:%M")
    except Exception:
        now = datetime.now()
        return now.strftime("%Y-%m-%d"), now.strftime("%H:%M")


def _extract_non_trade_summary(
    deals: Optional[List[Any]],
    mt5_module: Any = None,
) -> Dict[str, Any]:
    """Cuenta y suma movimientos no comerciales (balance, crédito, bono, cargo, corrección)."""
    if not deals:
        return {"count": 0, "total": 0.0}
    mod = mt5_module if mt5_module is not None else mt5
    type_buy = _get_const(mod, "DEAL_TYPE_BUY", DEFAULT_DEAL_TYPE_BUY)
    type_sell = _get_const(mod, "DEAL_TYPE_SELL", DEFAULT_DEAL_TYPE_SELL)
    count = 0
    total = 0.0
    for deal in deals:
        try:
            d_type = int(_deal_attr(deal, "type", -1))
            pos_id = int(_deal_attr(deal, "position_id", 0) or 0)
        except (TypeError, ValueError):
            continue
        if d_type not in (type_buy, type_sell) or pos_id <= 0:
            if d_type not in (type_buy, type_sell):
                count += 1
                total += float(_deal_attr(deal, "profit", 0.0) or 0.0)
                total += float(_deal_attr(deal, "commission", 0.0) or 0.0)
                total += float(_deal_attr(deal, "swap", 0.0) or 0.0)
                total += float(_deal_attr(deal, "fee", 0.0) or 0.0)
    return {"count": count, "total": round(total, 2)}


def reconstruct_positions(
    deals: Optional[List[Any]],
    login: str,
    mt5_module: Any = None,
    diagnostics: Optional[Dict[str, int]] = None,
) -> List[Dict[str, Any]]:
    """
    Reconstruye posiciones cerradas agrupando deals de MT5 por `position_id`.
    Soporta:
      - `DEAL_ENTRY_IN` (0)
      - `DEAL_ENTRY_OUT` (1) y cierres parciales
      - `DEAL_ENTRY_INOUT` (2, reversión: limita el volumen de cierre al volumen abierto para no mezclar posiciones)
      - `DEAL_ENTRY_OUT_BY` (3, cierre por posición opuesta)
    Ignora movimientos no comerciales (`BALANCE`, `CREDIT`, `CHARGE`, `CORRECTION`, `BONUS`, `position_id == 0`).

    Cálculo exacto del broker (MT5 ya devuelve `commission`, `swap` y `fee` con signo real):
      gross      = round(total_profit, 2)
      commission = round(abs(total_commission), 2)
      swap       = round(total_swap, 2)
      fee        = round(total_fee, 2)
      net        = round(total_profit + total_commission + total_swap + total_fee, 2)
    """
    if not deals:
        return []

    mod = mt5_module if mt5_module is not None else mt5
    type_buy = _get_const(mod, "DEAL_TYPE_BUY", DEFAULT_DEAL_TYPE_BUY)
    type_sell = _get_const(mod, "DEAL_TYPE_SELL", DEFAULT_DEAL_TYPE_SELL)
    entry_in = _get_const(mod, "DEAL_ENTRY_IN", DEFAULT_DEAL_ENTRY_IN)
    entry_out = _get_const(mod, "DEAL_ENTRY_OUT", DEFAULT_DEAL_ENTRY_OUT)
    entry_inout = _get_const(mod, "DEAL_ENTRY_INOUT", DEFAULT_DEAL_ENTRY_INOUT)
    entry_out_by = _get_const(mod, "DEAL_ENTRY_OUT_BY", DEFAULT_DEAL_ENTRY_OUT_BY)
    exit_entries = (entry_out, entry_inout, entry_out_by)

    grouped: Dict[int, List[Any]] = defaultdict(list)
    for deal in deals:
        try:
            pos_id = int(_deal_attr(deal, "position_id", 0) or 0)
            d_type = int(_deal_attr(deal, "type", -1))
        except (TypeError, ValueError):
            continue
        if pos_id <= 0 or d_type not in (type_buy, type_sell):
            continue
        grouped[pos_id].append(deal)

    clean_login = str(login or "").strip()
    positions: List[Dict[str, Any]] = []

    for pos_id in sorted(grouped.keys()):
        pos_deals = sorted(
            grouped[pos_id],
            key=lambda d: (
                float(_deal_attr(d, "time_msc", 0) or _deal_attr(d, "time", 0) or 0),
                int(_deal_attr(d, "ticket", 0) or 0),
            ),
        )
        in_deals = [d for d in pos_deals if int(_deal_attr(d, "entry", -1)) == entry_in]
        out_deals = [d for d in pos_deals if int(_deal_attr(d, "entry", -1)) in exit_entries]

        if not out_deals:
            continue
        # Sin deals de apertura no se reconstruye entrada ni comisión de apertura
        # (antes se guardaba entry==exit). Ampliar lookback en fetch mitiga el caso.
        if not in_deals:
            if diagnostics is not None:
                diagnostics["skipped_missing_entry"] = diagnostics.get("skipped_missing_entry", 0) + 1
            continue

        first_type = int(_deal_attr(in_deals[0], "type", type_buy))
        direction = "BUY" if first_type == type_buy else "SELL"

        symbol = str(_deal_attr(pos_deals[0], "symbol", "") or "").strip().upper()
        if not symbol:
            symbol = str(_deal_attr(out_deals[-1], "symbol", "") or "").strip().upper()
        if not symbol:
            continue

        in_pairs = [
            (float(_deal_attr(d, "volume", 0.0) or 0.0), float(_deal_attr(d, "price", 0.0) or 0.0))
            for d in in_deals
        ]
        total_in_vol = sum(v for v, _ in in_pairs)

        # Limitar el volumen de salida en caso de reversión DEAL_ENTRY_INOUT
        remaining = total_in_vol if total_in_vol > 0 else None
        out_pairs: List[Tuple[float, float]] = []
        has_inout = False
        for d in out_deals:
            d_entry = int(_deal_attr(d, "entry", -1))
            d_vol = float(_deal_attr(d, "volume", 0.0) or 0.0)
            d_price = float(_deal_attr(d, "price", 0.0) or 0.0)
            if d_entry == entry_inout:
                has_inout = True
                if remaining is not None and d_vol > remaining:
                    d_vol = remaining
            if remaining is not None:
                remaining = max(0.0, remaining - d_vol)
            out_pairs.append((d_vol, d_price))

        entry_price = _weighted_avg_price(in_pairs) if in_pairs else float(_deal_attr(out_deals[0], "price", 0.0) or 0.0)
        exit_price = _weighted_avg_price(out_pairs)

        total_out_vol = sum(v for v, _ in out_pairs)
        volume = round(total_out_vol if total_out_vol > 0 else total_in_vol, 4)

        # Solo posiciones TOTALMENTE cerradas. Un cierre parcial deja volumen abierto;
        # importarlo con external_id fijo hace que el cierre final se ignore como duplicado
        # y se pierda el P/L restante. Tolerancia 1e-6 por redondeo de lotes.
        if total_in_vol > 0 and total_out_vol + 1e-6 < total_in_vol:
            continue

        total_profit = sum(float(_deal_attr(d, "profit", 0.0) or 0.0) for d in pos_deals)
        total_commission = sum(float(_deal_attr(d, "commission", 0.0) or 0.0) for d in pos_deals)
        total_swap = sum(float(_deal_attr(d, "swap", 0.0) or 0.0) for d in pos_deals)
        total_fee = sum(float(_deal_attr(d, "fee", 0.0) or 0.0) for d in pos_deals)

        gross = round(total_profit, 2)
        commission = round(abs(total_commission), 2)
        swap = round(total_swap, 2)
        fee = round(total_fee, 2)
        net = round(total_profit + total_commission + total_swap + total_fee, 2)
        result = _classify_result(net)

        last_out = out_deals[-1]
        trade_date, trade_time = _timestamp_to_date_time(_deal_attr(last_out, "time", 0))

        partial_count = len(out_deals)
        comment_parts: List[str] = []
        raw_comment = str(_deal_attr(last_out, "comment", "") or "").strip()
        if raw_comment:
            comment_parts.append(raw_comment)
        if partial_count > 1:
            comment_parts.append(f"Cierre en {partial_count} ejecuciones")
        if has_inout:
            comment_parts.append("Incluye reversión (INOUT)")
        notes = " | ".join(comment_parts)

        external_id = f"MT5:{clean_login}:{pos_id}" if clean_login else f"MT5:{pos_id}"

        positions.append(
            {
                "external_id": external_id,
                "position_id": pos_id,
                "trade_date": trade_date,
                "trade_time": trade_time,
                "asset": symbol,
                "direction": direction,
                "volume": volume,
                "entry": round(entry_price, 6),
                "exit": round(exit_price, 6),
                "gross": gross,
                "commission": commission,
                "swap": swap,
                "fee": fee,
                "net": net,
                "result": result,
                "pnl_source": "REAL",
                "broker_source": "MT5",
                "partial_closes": partial_count > 1,
                "has_inout": has_inout,
                "out_deals_count": partial_count,
                "fully_closed": True,
                "notes": notes,
            }
        )

    positions.sort(key=lambda p: (p["trade_date"], p["trade_time"], p["position_id"]))
    return positions


def get_status(connect: bool = False, mt5_module: Any = None) -> Dict[str, Any]:
    """Comprueba librería opcional MetaTrader5 y, si connect=True, lee la cuenta activa en solo lectura."""
    mod = mt5_module if mt5_module is not None else mt5
    if mod is None:
        return {
            "library_installed": False,
            "connected": False,
            "terminal_open": False,
            "read_only": True,
            "account": None,
            "install_hint": "pip install MetaTrader5",
            "message": f"No se pudo cargar la librería MetaTrader5 ({MT5_IMPORT_ERROR or 'no instalada'}).",
        }

    if not connect:
        return {
            "library_installed": True,
            "connected": False,
            "terminal_open": False,
            "read_only": True,
            "account": None,
            "install_hint": "",
            "message": "Librería MetaTrader5 instalada. Abre MT5 y pulsa 'Verificar conexión'.",
        }

    initialized = False
    try:
        initialized = bool(mod.initialize())
        if not initialized:
            return {
                "library_installed": True,
                "connected": False,
                "terminal_open": False,
                "read_only": True,
                "account": None,
                "install_hint": "",
                "message": (
                    f"No se pudo conectar al terminal MT5 abierto ({_format_last_error(mod)}). "
                    "Abre MetaTrader 5 e inicia sesión primero."
                ),
            }
        info = _account_info_to_dict(mod.account_info())
        if not info or not info.get("login"):
            return {
                "library_installed": True,
                "connected": False,
                "terminal_open": True,
                "read_only": True,
                "account": None,
                "install_hint": "",
                "message": "Terminal MT5 abierto, pero sin sesión activa. Inicia sesión en tu cuenta de broker e inténtalo de nuevo.",
            }
        return {
            "library_installed": True,
            "connected": True,
            "terminal_open": True,
            "read_only": True,
            "account": info,
            "install_hint": "",
            "message": f"Conectado en solo lectura a {info['company'] or info['server']} (cuenta {info['login']}).",
        }
    except Exception as exc:
        return {
            "library_installed": True,
            "connected": False,
            "terminal_open": False,
            "read_only": True,
            "account": None,
            "install_hint": "",
            "message": f"Error al consultar MetaTrader 5: {exc}",
        }
    finally:
        if initialized:
            try:
                mod.shutdown()
            except Exception:
                pass


def fetch_closed_positions(
    start_dt: datetime,
    end_dt: datetime,
    mt5_module: Any = None,
    lookback_days: int = 120,
) -> Dict[str, Any]:
    """Lee operaciones cerradas desde el terminal MT5 abierto en [start_dt, end_dt] (solo lectura).

    Amplía la consulta hacia atrás (`lookback_days`) para capturar deals de apertura de
    posiciones abiertas antes del rango y cerradas dentro de él. También añade un día
    al final para absorber desfaces de zona horaria broker vs PC local.
    """
    mod = mt5_module if mt5_module is not None else mt5
    if mod is None:
        raise RuntimeError(
            "La librería opcional MetaTrader5 no está instalada. Instala con: pip install MetaTrader5"
        )
    if end_dt < start_dt:
        raise ValueError("La fecha final no puede ser anterior a la fecha inicial.")

    lookback = max(0, int(lookback_days or 0))
    query_start = start_dt - timedelta(days=lookback)
    # +1 día al final: el reloj del broker y el del PC suelen diferir
    query_end = end_dt + timedelta(days=1)
    range_from = start_dt.strftime("%Y-%m-%d")
    range_to = end_dt.strftime("%Y-%m-%d")
    initialized = False
    try:
        initialized = bool(mod.initialize())
        if not initialized:
            raise RuntimeError(
                f"No se pudo conectar al terminal MT5 abierto ({_format_last_error(mod)}). "
                "Asegúrate de tener MetaTrader 5 abierto y con sesión iniciada."
            )
        info = _account_info_to_dict(mod.account_info())
        if not info or not info.get("login"):
            raise RuntimeError("No se pudo leer la cuenta activa en MT5. Verifica que hayas iniciado sesión.")

        deals = mod.history_deals_get(query_start, query_end)
        deals_list = list(deals) if deals is not None else []
        diagnostics: Dict[str, int] = {"skipped_missing_entry": 0}
        all_positions = reconstruct_positions(deals_list, info["login"], mt5_module=mod, diagnostics=diagnostics)
        # Filtrar por fecha de cierre dentro del rango pedido por el usuario
        positions = [
            p for p in all_positions
            if range_from <= str(p.get("trade_date") or "") <= range_to
        ]
        # Filtrar deals no comerciales estrictamente a [start_dt, end_dt] (sin el lookback ni +1 día)
        range_deals = []
        for d in deals_list:
            d_ts = _deal_attr(d, "time", 0)
            try:
                d_date = datetime.fromtimestamp(float(d_ts), tz=timezone.utc).strftime("%Y-%m-%d")
            except (TypeError, ValueError, OSError):
                continue
            if range_from <= d_date <= range_to:
                range_deals.append(d)
        balance_summary = _extract_non_trade_summary(range_deals, mt5_module=mod)
        return {
            "account_info": info,
            "positions": positions,
            "deals_count": len(deals_list),
            "non_trade_summary": balance_summary,
            "skipped_missing_entry": int(diagnostics.get("skipped_missing_entry", 0)),
            "query_start": query_start.strftime("%Y-%m-%d %H:%M:%S"),
            "query_end": query_end.strftime("%Y-%m-%d %H:%M:%S"),
            "lookback_days": lookback,
        }
    finally:
        if initialized:
            try:
                mod.shutdown()
            except Exception:
                pass
