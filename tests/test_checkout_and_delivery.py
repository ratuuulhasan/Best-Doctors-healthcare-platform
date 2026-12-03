import hashlib
import hmac
import json
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from accounts.models import User
from billing.gateways import GatewayVerifyResult, SSLCommerzGateway
from billing.models import CommerceOrder, Plan, Subscription
from directory.models import Doctor, Specialty


class CheckoutTests(TestCase):
    def setUp(self):
        owner = User.objects.create_user("clinician", email="owner@example.invalid", role="doctor")
        specialty = Specialty.objects.create(name="Clinic",slug="clinic")
        doctor = Doctor.objects.create(name="Doctor", slug="doctor", specialty=specialty,owner=owner,status="approved")
        self.order = CommerceOrder.objects.create(customer=owner, doctor=doctor, description="Monthly listing",
            purpose="subscription", amount=100, listing_plan=Plan.objects.get(code="standard"))

    @patch.object(SSLCommerzGateway, "is_configured", return_value=True)
    def test_annual_subscription_snapshots_price_and_reuses_pending_order(self, configured):
        self.client.force_login(self.order.customer)
        plan = self.order.listing_plan
        plan.yearly_bdt = 900
        plan.save()
        url = reverse("buy-doctor-plan", args=[plan.code])
        first = self.client.post(url, {"period":"year"})
        second = self.client.post(url, {"period":"year"})
        self.assertEqual(first.url, second.url)
        annual = CommerceOrder.objects.get(months=12)
        self.assertEqual(annual.amount, 900)
        self.assertEqual(annual.status, "pending")

    @patch.object(SSLCommerzGateway, "verify_callback")
    def test_mismatch_then_duplicate_callback(self, verify):
        url = reverse("commercial-callback")
        verify.return_value = GatewayVerifyResult(True, Decimal("99"), self.order.reference,"VALID")
        self.assertEqual(self.client.post(url).status_code, 400)
        self.assertFalse(Subscription.objects.exists())
        verify.return_value.amount = Decimal("100")
        for _ in range(2):
            self.assertEqual(self.client.post(url).status_code, 200)
        self.assertEqual(Subscription.objects.count(),1)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status,"settled")

    @patch.object(SSLCommerzGateway, "_request")
    def test_validator_requires_currency_risk_and_reference(self, request):
        gateway = SSLCommerzGateway()
        result = {"status":"VALID", "amount":"100", "currency":"BDT", "risk_level":"0", "tran_id":"BD123"}
        for key, value in (("currency","USD"),("risk_level","1"),("tran_id","unrelated")):
            request.return_value = {**result,key:value}
            self.assertFalse(gateway.verify_callback({"val_id":"v","tran_id":"BD123"}).verified)

    @patch.dict("os.environ", {"WHATSAPP_VERIFY_TOKEN":"test-token", "WHATSAPP_APP_SECRET":"test-secret"})
    def test_whatsapp_challenge_and_signature(self):
        url = reverse("whatsapp-webhook")
        self.assertEqual(self.client.get(url,{"hub.mode":"subscribe","hub.verify_token":"test-token",
                                             "hub.challenge":"123"}).content,b"123")
        body = json.dumps({"entry":[]}).encode()
        self.assertEqual(self.client.post(url,body,content_type="application/json").status_code,403)
        sig = "sha256="+hmac.new(b"test-secret",body,hashlib.sha256).hexdigest()
        self.assertEqual(self.client.post(url, body, content_type="application/json",HTTP_X_HUB_SIGNATURE_256=sig).status_code,200)
