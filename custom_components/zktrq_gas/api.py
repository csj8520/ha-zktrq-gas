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
    """接口请求失败或用户编号无效。"""


def _pad(raw: bytes) -> bytes:
    n = 16 - len(raw) % 16
    return raw + bytes([n]) * n


def _unpad(raw: bytes) -> bytes:
    return raw[:-raw[-1]]


class ZktrqGasApi:
    def __init__(self, userinfo_id: str) -> None:
        self._userinfo_id = str(userinfo_id)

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

    def get(self) -> dict[str, Any]:
        """拉取表读数、余额和最近一天用量。"""
        rows = self._post(
            "logic/searchUserMeter", {"condition": f"f_userinfo_id = {self._userinfo_id}"}
        )
        if not rows:
            raise ZktrqGasError("用户编号不存在或未绑定微信")
        m = rows[0]
        details = self._post(
            "sql/searchUserHandPlanDetailToNew?pageNo=1&pageSize=1",
            {"data": {"f_user_id": m["f_user_id"], "startDate": f"{date.today().year - 1}-1-1"}},
        )
        d = details[0] if details else {}
        return {
            "user_name": d.get("f_user_name"),
            "meternumber": m.get("f_meternumber"),
            "brand": m.get("f_meter_brand"),
            "meter_base": m.get("f_meter_base"),
            "balance": m.get("f_balance_amount"),
            "daily_amount": d.get("f_oughtamount"),
            "daily_fee": d.get("f_oughtfee"),
            "report_time": d.get("f_input_date"),
        }
