"""Configurable payment gateway adapters for SSLCommerz, bKash, Nagad, and Stripe.

No gateway credentials are hardcoded. Each adapter checks environment-backed
settings and refuses initiation or verification unless properly configured.
"""

from dataclasses import dataclass
from decimal import Decimal
import hmac
import hashlib
import os
import json
from decimal import InvalidOperation
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from urllib.error import URLError


class GatewayError(Exception):
    """Raised when a payment gateway is unconfigured or rejects a request."""


@dataclass
class GatewayInitResult:
    redirect_url: str
    session_key: str = ""
    raw_status: str = "initiated"


@dataclass
class GatewayVerifyResult:
    verified: bool
    amount: Decimal
    reference: str
    provider_status: str


class BaseGateway:
    provider_name = ""

    def is_configured(self) -> bool:
        return False

    def initiate(self, payment, callback_url: str, cancel_url: str) -> GatewayInitResult:
        if not self.is_configured():
            raise GatewayError(
                f"{self.provider_name} gateway is not configured. Use manual receipt verification."
            )
        raise GatewayError(f"{self.provider_name} initiation requires live merchant integration.")

    def verify_callback(self, payload: dict, signature: str = "") -> GatewayVerifyResult:
        if not self.is_configured():
            raise GatewayError(f"{self.provider_name} gateway is not configured.")
        raise GatewayError(f"{self.provider_name} verification requires live merchant callback.")

    def refund(self, payment, amount: Decimal) -> bool:
        if not self.is_configured():
            raise GatewayError(f"{self.provider_name} gateway is not configured.")
        raise GatewayError(f"{self.provider_name} refund requires live merchant integration.")


class SSLCommerzGateway(BaseGateway):
    provider_name = "SSLCommerz"

    def __init__(self):
        self.store_id = os.getenv("SSLCOMMERZ_STORE_ID", "")
        self.store_password = os.getenv("SSLCOMMERZ_STORE_PASSWORD", "")
        self.sandbox = os.getenv("SSLCOMMERZ_SANDBOX", "1") == "1"

    def is_configured(self) -> bool:
        return bool(self.store_id and self.store_password)


    @property
    def host(self):
        return "sandbox.sslcommerz.com" if self.sandbox else "securepay.sslcommerz.com"

    def _request(self, path, params, post=False):
        if not self.is_configured():
            raise GatewayError("Configure the SSLCommerz merchant account first.")
        data = urlencode(dict(params, store_id=self.store_id, store_passwd=self.store_password))
        url = "https://" + self.host + path
        req = Request(url if post else url + "?" + data, data=data.encode() if post else None)
        try:
            with urlopen(req, timeout=12) as response:
                result = json.load(response)
            if not isinstance(result, dict):
                raise ValueError
            return result
        except (ValueError, TimeoutError, URLError) as exc:
            raise GatewayError("SSLCommerz did not return a valid response.") from exc

    def initiate(self, payment, callback_url, cancel_url):
        customer = payment.patient
        if not (customer.email and customer.phone):
            raise GatewayError("Add an email and mobile number to your billing profile before checkout.")
        result = self._request("/gwprocess/v4/api.php", {
            "total_amount": str(payment.amount), "currency": "BDT", "tran_id": payment.reference,
            "success_url":callback_url, "ipn_url":callback_url, "fail_url":cancel_url, "cancel_url":cancel_url,
            "cus_name":customer.get_full_name() or customer.username, "cus_email":customer.email,
            "cus_phone":customer.phone, "cus_country":"Bangladesh", "shipping_method":"NO",
            "product_name":str(payment.plan), "product_category":"Subscription", "product_profile":"non-physical-goods",
        }, post=True)
        target = result.get("GatewayPageURL", "")
        parsed = urlsplit(target)
        if result.get("status") != "SUCCESS" or parsed.scheme != "https" or parsed.hostname != self.host:
            raise GatewayError("SSLCommerz could not open this checkout.")
        return GatewayInitResult(target, str(result.get("sessionkey", "")))

    def verify_callback(self, payload, signature=""):
        val_id = payload.get("val_id", "")
        if not val_id or len(val_id) > 100:
            raise GatewayError("Missing validation identifier.")
        result = self._request("/validator/api/validationserverAPI.php", {"val_id": val_id, "format":"json"})
        try:
            amount = Decimal(str(result["amount"]))
            if not amount.is_finite() or amount <= 0:
                raise ValueError
        except (InvalidOperation, KeyError, ValueError) as exc:
            raise GatewayError("Invalid settlement amount.") from exc
        verified = (result.get("status") in ("VALID", "VALIDATED") and result.get("currency") == "BDT"
                    and result.get("tran_id") == payload.get("tran_id") and bool(result.get("tran_id"))
                    and str(result.get("risk_level")) == "0")
        return GatewayVerifyResult(verified, amount, result.get("tran_id",""), result.get("status",""))


class BkashGateway(BaseGateway):
    provider_name = "bKash"

    def __init__(self):
        self.app_key = os.getenv("BKASH_APP_KEY", "")
        self.app_secret = os.getenv("BKASH_APP_SECRET", "")
        self.username = os.getenv("BKASH_USERNAME", "")
        self.password = os.getenv("BKASH_PASSWORD", "")
        self.sandbox = os.getenv("BKASH_SANDBOX", "1") == "1"

    def is_configured(self) -> bool:
        return bool(self.app_key and self.app_secret and self.username and self.password)


class NagadGateway(BaseGateway):
    provider_name = "Nagad"

    def __init__(self):
        self.merchant_id = os.getenv("NAGAD_MERCHANT_ID", "")
        self.public_key = os.getenv("NAGAD_PUBLIC_KEY", "")
        self.private_key = os.getenv("NAGAD_PRIVATE_KEY", "")
        self.sandbox = os.getenv("NAGAD_SANDBOX", "1") == "1"

    def is_configured(self) -> bool:
        return bool(self.merchant_id and self.public_key and self.private_key)


class StripeGateway(BaseGateway):
    provider_name = "Stripe"

    def __init__(self):
        self.secret_key = os.getenv("STRIPE_SECRET_KEY", "")
        self.webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")

    def is_configured(self) -> bool:
        return bool(self.secret_key and self.webhook_secret)

    def verify_signature(self, payload_bytes: bytes, sig_header: str) -> bool:
        """Verify Stripe-style HMAC-SHA256 webhook signature when configured."""
        if not self.webhook_secret or not sig_header:
            return False
        parts = dict(item.split("=", 1) for item in sig_header.split(",") if "=" in item)
        timestamp = parts.get("t", "")
        v1 = parts.get("v1", "")
        if not timestamp or not v1:
            return False
        signed_payload = f"{timestamp}.".encode("utf-8") + payload_bytes
        expected = hmac.new(
            self.webhook_secret.encode("utf-8"), signed_payload, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, v1)


GATEWAYS = {
    "SSLCommerz": SSLCommerzGateway,
    "bKash": BkashGateway,
    "Nagad": NagadGateway,
    "Stripe": StripeGateway,
}


def get_gateway(provider: str) -> BaseGateway:
    cls = GATEWAYS.get(provider)
    if not cls:
        raise GatewayError(f"Unsupported payment gateway: {provider}")
    return cls()
