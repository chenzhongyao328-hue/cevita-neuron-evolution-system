from __future__ import annotations

import json
import os
import shutil
import tempfile
from pathlib import Path

from cevita.config import CevitaPaths
from cevita.licensing import (
    activation_request,
    commercial_activate_customer_license,
    commercial_order_create,
    commercial_payment_record,
)
from cevita.update import check_for_update, download_update, write_update_manifest


ROOT = Path(__file__).resolve().parents[2]


def set_machine(machine_id: str) -> None:
    os.environ["CEVITA_TEST_MACHINE_ID"] = machine_id


def main() -> None:
    old_dev_issue = os.environ.get("CEVITA_ALLOW_DEV_LICENSE_ISSUE")
    old_internal_test_mode = os.environ.get("CEVITA_INTERNAL_TEST_MODE")
    old_machine = os.environ.get("CEVITA_TEST_MACHINE_ID")
    os.environ["CEVITA_ALLOW_DEV_LICENSE_ISSUE"] = "1"
    os.environ["CEVITA_INTERNAL_TEST_MODE"] = "1"
    home = Path(tempfile.mkdtemp(prefix="cevita_activation_update_", dir=str(ROOT)))
    try:
        paths = CevitaPaths.from_home(home)
        order = commercial_order_create(
            paths,
            customer="Customer Activation Smoke",
            order_id="CEVITA-ORDER-CUSTOMER-ACTIVATION-001",
            plan="commercial",
            seats=1,
            amount_due=50,
            currency="USD",
        )
        assert order["ok"] is True
        assert order["activation_key"]
        assert "activation_key_hash" not in json.dumps(order["order"], ensure_ascii=False)
        activation_key = order["activation_key"]
        paid = commercial_payment_record(
            paths,
            order_id="CEVITA-ORDER-CUSTOMER-ACTIVATION-001",
            amount=50,
            currency="USD",
            provider="manual",
            payment_ref="PAY-CUSTOMER-ACTIVATION-001",
        )
        assert paid["order"]["payment_status"] == "paid"

        set_machine("customer-activation-machine-001")
        request_1 = activation_request(paths, customer="Customer Activation Smoke", plan="commercial", write=False)
        activated_1 = commercial_activate_customer_license(
            paths,
            order_id="CEVITA-ORDER-CUSTOMER-ACTIVATION-001",
            activation_key=activation_key,
            activation_request_source=json.dumps(request_1["request"], ensure_ascii=False),
            license_id="CEVITA-CUSTOMER-ACTIVATION-001",
        )
        assert activated_1["ok"] is True
        assert activated_1["customer_activation"] is True
        assert activated_1["commercial_order"]["remaining_seats"] == 0

        wrong_key = commercial_activate_customer_license(
            paths,
            order_id="CEVITA-ORDER-CUSTOMER-ACTIVATION-001",
            activation_key="CEVITA-ACT-WRONG-WRONG-WRONG-WRONG",
            activation_request_source=json.dumps(request_1["request"], ensure_ascii=False),
            license_id="CEVITA-CUSTOMER-ACTIVATION-WRONG",
        )
        assert wrong_key["reason"] == "invalid_activation_key"

        set_machine("customer-activation-machine-002")
        request_2 = activation_request(paths, customer="Customer Activation Smoke", plan="commercial", write=False)
        blocked_2 = commercial_activate_customer_license(
            paths,
            order_id="CEVITA-ORDER-CUSTOMER-ACTIVATION-001",
            activation_key=activation_key,
            activation_request_source=json.dumps(request_2["request"], ensure_ascii=False),
            license_id="CEVITA-CUSTOMER-ACTIVATION-002",
        )
        assert blocked_2["reason"] == "seat_limit_exceeded"

        package = home / "release" / "Cevita_public_installer.zip"
        package.parent.mkdir(parents=True, exist_ok=True)
        package.write_bytes(b"Cevita update package smoke test\n")
        manifest_file = home / "release" / "latest.json"
        manifest_written = write_update_manifest(
            package_path=str(package),
            version="9.9.9",
            download_url=str(package),
            out=str(manifest_file),
            release_notes="Smoke update package.",
        )
        assert manifest_written["ok"] is True
        check = check_for_update(str(manifest_file), current_version="0.0.1")
        assert check["ok"] is True
        assert check["update_available"] is True
        current = check_for_update(str(manifest_file), current_version="9.9.9")
        assert current["ok"] is True
        assert current["update_available"] is False
        downloaded = download_update(paths, str(manifest_file), out_dir=str(home / "downloads"), current_version="0.0.1")
        assert downloaded["ok"] is True
        assert downloaded["downloaded"] is True
        assert Path(downloaded["update_file"]).exists()
        assert downloaded["actual_sha256"] == manifest_written["manifest"]["sha256"]
    finally:
        if old_dev_issue is None:
            os.environ.pop("CEVITA_ALLOW_DEV_LICENSE_ISSUE", None)
        else:
            os.environ["CEVITA_ALLOW_DEV_LICENSE_ISSUE"] = old_dev_issue
        if old_internal_test_mode is None:
            os.environ.pop("CEVITA_INTERNAL_TEST_MODE", None)
        else:
            os.environ["CEVITA_INTERNAL_TEST_MODE"] = old_internal_test_mode
        if old_machine is None:
            os.environ.pop("CEVITA_TEST_MACHINE_ID", None)
        else:
            os.environ["CEVITA_TEST_MACHINE_ID"] = old_machine
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main()
