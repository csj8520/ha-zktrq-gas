"""zx.zktrq.com (周口天然气微信 H5) 的 AES 加密接口客户端。"""
from __future__ import annotations

import base64
import json
import urllib.request
from datetime import date
from typing import Any

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .const import AES_KEY, BASE_URL, REFERER


class ZktrqGasError(Exception):
    """接口请求失败。"""


class ZktrqGasInvalidKey(ZktrqGasError):
    """编号不存在或微信未绑定燃气户。"""


def _pad(raw: bytes) -> bytes:
    n = 16 - len(raw) % 16
    return raw + bytes([n]) * n


def _unpad(raw: bytes) -> bytes:
    return raw[:-raw[-1]]


def _time_of_day(value: Any) -> int | None:
    """取 'YYYY-M-D HH:MM:SS' 的时刻部分, 转为当日分钟数; 解析失败返回 None。"""
    parts = str(value or "").split(" ")
    if len(parts) < 2:
        return None
    hms = parts[1].split(":")
    if len(hms) < 2:
        return None
    try:
        return int(hms[0]) * 60 + int(hms[1])
    except ValueError:
        return None


class ZktrqGasApi:
    """account 支持三种形态: 表具编号 / f_userinfo_id / 微信 openid。"""

    def __init__(self, account: str) -> None:
        self._account = str(account).strip()

    def _encrypt(self, payload: Any) -> str:
        encryptor = Cipher(algorithms.AES(AES_KEY), modes.ECB()).encryptor()
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
        return base64.b64encode(encryptor.update(_pad(raw)) + encryptor.finalize()).decode()

    def _decrypt(self, text: str) -> Any:
        decryptor = Cipher(algorithms.AES(AES_KEY), modes.ECB()).decryptor()
        raw = base64.b64decode(text)
        return json.loads(_unpad(decryptor.update(raw) + decryptor.finalize()))

    def _post(self, path: str, payload: Any) -> list[Any]:
        body = json.dumps({"aoteEncrypt": "AES", "data": self._encrypt(payload)}).encode()
        req = urllib.request.Request(
            BASE_URL + path,
            data=body,
            headers={
                "Content-Type": "application/json;charset=UTF-8",
                "Accept": "application/json, text/plain, */*",
                "Referer": REFERER,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                text = resp.read().decode().strip()
        except OSError as err:
            raise ZktrqGasError(f"接口请求失败: {err}") from err
        try:
            return self._decrypt(text)
        except Exception as err:  # 服务端异常时会返回非密文, 一律按接口错误处理
            raise ZktrqGasError(f"响应解密失败: {err}") from err

    def _meter_row(self) -> dict[str, Any]:
        key = self._account
        if key.startswith("o") and len(key) >= 20:
            # 微信 openid: 先查绑定关系
            rows = self._post("logic/searchUserIsBand", {"condition": f"f_open_id = '{key}'"})
            if not rows:
                raise ZktrqGasInvalidKey("该微信未绑定燃气户")
            condition = f"f_userinfo_id = {rows[0]['f_userinfo_id']}"
        elif key.isdigit():
            # 先按表具编号查, 查不到再按用户档案 id 查
            rows = self._post("logic/searchUserMeter", {"condition": f"f_meternumber = '{key}'"})
            if rows:
                return rows[0]
            condition = f"f_userinfo_id = {key}"
        else:
            raise ZktrqGasInvalidKey("无法识别的编号")
        rows = self._post("logic/searchUserMeter", {"condition": condition})
        if not rows:
            raise ZktrqGasInvalidKey("编号不存在")
        return rows[0]

    def get(self) -> dict[str, Any]:
        """拉取表读数、余额、上一日/本月/本年用量与气费、上游上报时间。

        明细接口按日返回系统结算记录 (f_oughtamount 日用量, f_oughtfee 日费用,
        f_input_date 为上游入库时间), 取当年开始的全部记录做累加, 最新一条即上一日结算。
        """
        m = self._meter_row()
        today = date.today()
        rows = self._post(
            "sql/searchUserHandPlanDetailToNew?pageNo=1&pageSize=1000",
            {"data": {"f_user_id": m["f_user_id"], "startDate": f"{today.year}-1-1"}},
        )
        latest = rows[0] if rows else {}
        year_amount = year_fee = month_amount = month_fee = 0.0
        for r in rows:
            parts = str(r.get("f_input_date") or "").split("-")
            try:
                row_year, row_month = int(parts[0]), int(parts[1])
            except (IndexError, ValueError):
                continue
            if row_year != today.year:
                continue
            amount = float(r.get("f_oughtamount") or 0)
            fee = float(r.get("f_oughtfee") or 0)
            year_amount += amount
            year_fee += fee
            if row_month == today.month:
                month_amount += amount
                month_fee += fee
        # 最近 7 天上报时刻的中位数, 供"上报后自动补拉"定闹钟
        times = sorted(
            t
            for t in (_time_of_day(r.get("f_input_date")) for r in rows[:7])
            if t is not None
        )
        median_time = times[len(times) // 2] if times else None
        report_median_time = (
            f"{median_time // 60:02d}:{median_time % 60:02d}"
            if median_time is not None
            else None
        )
        return {
            "user_name": latest.get("f_user_name"),
            "meternumber": m.get("f_meternumber"),
            "brand": m.get("f_meter_brand"),
            "meter_base": m.get("f_meter_base"),
            "balance": m.get("f_balance_amount"),
            "daily_amount": latest.get("f_oughtamount"),
            "daily_fee": latest.get("f_oughtfee"),
            "report_time": latest.get("f_input_date"),
            "report_median_time": report_median_time,
            "month_amount": round(month_amount, 2),
            "month_fee": round(month_fee, 2),
            "year_amount": round(year_amount, 2),
            "year_fee": round(year_fee, 2),
        }
