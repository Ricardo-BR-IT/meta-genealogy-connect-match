import math
import json
import hmac
import hashlib
import re
import datetime
import decimal
import statistics
from urllib.parse import urlencode, urlparse, parse_qs

try:
    import httpx
except ImportError:
    httpx = None

def validate_user_id(user_id: str) -> bool:
    """Validate Meta user ID (numeric, 6-20 digits)."""
    return bool(re.fullmatch(r"\d{6,20}", user_id))

def validate_cronocoins_amount(amount: int) -> bool:
    """Validate CronoCoins amount (positive integer, <= 1_000_000)."""
    return isinstance(amount, int) and 1 <= amount <= 1_000_000

def mod11_checksum(number: str) -> int:
    """Calculate mod-11 checksum for Brazilian CPF/CNPJ-like numbers."""
    weights = list(range(len(number)+1, 1, -1))
    s = sum(int(d) * w for d, w in zip(number, weights))
    r = s % 11
    return 0 if r < 2 else 11 - r

def crc16_ccitt(data: bytes) -> int:
    """Compute CRC16-CCITT (0x1021) for BRCode/PIX."""
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = (crc << 1) ^ 0x1021
            else:
                crc <<= 1
            crc &= 0xFFFF
    return crc

def kinship_probability(user_id: str, relative_ids: list[str]) -> dict:
    """Simulate AI-driven kinship probability calculation."""
    if not validate_user_id(user_id):
        raise ValueError("Invalid user_id")
    for rid in relative_ids:
        if not validate_user_id(rid):
            raise ValueError(f"Invalid relative_id: {rid}")
    results = []
    for rid in relative_ids:
        h = hashlib.sha256(f"{user_id}:{rid}".encode()).hexdigest()
        score = (int(h[:8], 16) % 8000) / 10000 + 0.2
        score = min(score, 0.99)
        results.append({"relative_id": rid, "probability": round(score, 4)})
    avg = round(statistics.mean(r["probability"] for r in results), 4)
    return {
        "user_id": user_id,
        "kinship_probabilities": results,
        "average_probability": avg,
        "status": "success"
    }

def friend_similarity(user_id: str, relative_ids: list[str], threshold: float) -> dict:
    """Compute friend similarity and filter by threshold."""
    kinship = kinship_probability(user_id, relative_ids)
    matches = [
        r for r in kinship["kinship_probabilities"]
        if r["probability"] >= threshold
    ]
    return {
        "user_id": user_id,
        "matches": matches,
        "threshold": threshold,
        "num_matches": len(matches),
        "status": "success"
    }

def calculate_cronocoins_fee(amount: int, transaction_type: str) -> dict:
    """Calculate CronoCoins transaction fees, taxes, and net."""
    if not validate_cronocoins_amount(amount):
        raise ValueError("Invalid CronoCoins amount")
    if transaction_type not in {"purchase", "transfer", "refund"}:
        raise ValueError("Invalid transaction_type")
    fee_rates = {"purchase": 0.02, "transfer": 0.01, "refund": 0.005}
    fee = round(amount * fee_rates[transaction_type], 2)
    tax = round(fee * 0.05, 2)
    net = amount - fee - tax
    return {
        "gross_amount": amount,
        "fee": fee,
        "tax": tax,
        "net_amount": net,
        "transaction_type": transaction_type
    }

def verify_hmac_signature(payload: dict, secret: str, signature: str) -> bool:
    """Verify HMAC-SHA256 signature of payload."""
    msg = json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()
    mac = hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, signature)

def compound_interest(principal: float, rate: float, periods: int) -> float:
    """Calculate compound interest (monthly)."""
    return round(principal * ((1 + rate) ** periods), 2)

def meta_api_get(endpoint: str, access_token: str, params: dict = None) -> dict:
    """Perform authenticated GET request to Meta Graph API."""
    if not httpx:
        raise RuntimeError("httpx not installed")
    url = f"https://graph.facebook.com/v18.0/{endpoint}"
    headers = {"Authorization": f"Bearer {access_token}"}
    resp = httpx.get(url, headers=headers, params=params or {})
    resp.raise_for_status()
    return resp.json()

def assign_vip_badge(user_id: str, cronocoins: int) -> str:
    """
    Assign VIP badge based on CronoCoins balance.
    - >=10000: VIP Platinum
    - >=5000: VIP Gold
    - >=1000: VIP Silver
    - else: Standard
    """
    if not validate_user_id(user_id):
        return "Standard"
    if not isinstance(cronocoins, int) or cronocoins < 0:
        return "Standard"
    if cronocoins >= 10000:
        return "VIP Platinum"
    elif cronocoins >= 5000:
        return "VIP Gold"
    elif cronocoins >= 1000:
        return "VIP Silver"
    return "Standard"

def execute_action(action: str, payload: dict, tenant_ctx: dict) -> dict:
    """Execute supported actions for Genealogy Connect & Match."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a dict")
    access_token = tenant_ctx.get("access_token")
    if action == "calculate_kinship_probability":
        user_id = payload.get("user_id")
        relative_ids = payload.get("relative_ids")
        if not isinstance(relative_ids, list) or not user_id:
            raise ValueError("Missing or invalid user_id/relative_ids")
        result = kinship_probability(user_id, relative_ids)
        if access_token:
            try:
                meta_api_get("me", access_token)
                result["meta_sync"] = "ok"
            except Exception:
                result["meta_sync"] = "failed"
        return result

    elif action == "match_friend_similarity":
        user_id = payload.get("user_id")
        relative_ids = payload.get("relative_ids")
        threshold = payload.get("similarity_threshold", 0.75)
        if not isinstance(relative_ids, list) or not user_id:
            raise ValueError("Missing or invalid user_id/relative_ids")
        if not isinstance(threshold, (float, int)):
            raise ValueError("Invalid similarity_threshold")
        result = friend_similarity(user_id, relative_ids, float(threshold))
        if access_token:
            try:
                meta_api_get("me", access_token)
                result["meta_sync"] = "ok"
            except Exception:
                result["meta_sync"] = "failed"
        return result

    elif action == "process_cronocoins_transaction":
        user_id = payload.get("user_id")
        amount = payload.get("cronocoins_amount")
        transaction_type = payload.get("transaction_type")
        if not user_id or not isinstance(amount, int) or not transaction_type:
            raise ValueError("Missing or invalid user_id/cronocoins_amount/transaction_type")
        fee_info = calculate_cronocoins_fee(amount, transaction_type)
        # For badge assignment, use user's current balance if provided, else use transaction amount
        badge_balance = payload.get("user_cronocoins_balance", amount)
        badge = assign_vip_badge(user_id, badge_balance)
        brcode = (
            f"00020126580014BR.GOV.BCB.PIX0114+551199999999520400005303986540"
            f"{len(str(amount))}{amount}5802BR5925Genealogy Connect & Match6009Sao Paulo62070503***6304"
        )
        crc = crc16_ccitt(brcode.encode())
        brcode_full = f"{brcode}{crc:04X}"
        overdue_days = payload.get("overdue_days", 0)
        fine = 0
        if isinstance(overdue_days, int) and overdue_days > 0:
            fine = compound_interest(fee_info["net_amount"], 0.01, overdue_days) - fee_info["net_amount"]
        return {
            "user_id": user_id,
            "transaction": fee_info,
            "vip_badge": badge,
            "pix_brcode": brcode_full,
            "overdue_days": overdue_days,
            "fine": round(fine, 2),
            "status": "success"
        }

    return {
        "status": "error",
        "error": f"Unknown action: {action}",
        "supported_actions": [
            "calculate_kinship_probability",
            "match_friend_similarity",
            "process_cronocoins_transaction"
        ]
    }

def handle_webhook(event_type: str, payload: dict, tenant_ctx: dict) -> dict:
    """Classify and handle Meta webhook events."""
    if event_type in {"invoice.payment_failed", "PAYMENT_OVERDUE"}:
        user_id = payload.get("user_id")
        cronocoins = payload.get("cronocoins_amount", 0)
        overdue_days = payload.get("overdue_days", 1)
        # For webhook, assume user balance is not provided, so badge is based on transaction amount
        action_result = execute_action(
            "process_cronocoins_transaction",
            {
                "user_id": user_id,
                "cronocoins_amount": cronocoins,
                "transaction_type": "purchase",
                "overdue_days": overdue_days
            },
            tenant_ctx
        )
        return {
            "handled": True,
            "event_type": event_type,
            "action": "process_cronocoins_transaction",
            "result": action_result
        }
    elif event_type in {"orders/paid", "order.created"}:
        user_id = payload.get("user_id")
        relatives = payload.get("relative_ids", [])
        action_result = execute_action(
            "calculate_kinship_probability",
            {
                "user_id": user_id,
                "relative_ids": relatives
            },
            tenant_ctx
        )
        return {
            "handled": True,
            "event_type": event_type,
            "action": "calculate_kinship_probability",
            "result": action_result
        }
    elif event_type == "lead.whatsapp_captured":
        user_id = payload.get("user_id")
        relatives = payload.get("relative_ids", [])
        threshold = payload.get("similarity_threshold", 0.75)
        action_result = execute_action(
            "match_friend_similarity",
            {
                "user_id": user_id,
                "relative_ids": relatives,
                "similarity_threshold": threshold
            },
            tenant_ctx
        )
        return {
            "handled": True,
            "event_type": event_type,
            "action": "match_friend_similarity",
            "result": action_result
        }
    return {
        "handled": False,
        "event_type": event_type,
        "status": "ignored"
    }