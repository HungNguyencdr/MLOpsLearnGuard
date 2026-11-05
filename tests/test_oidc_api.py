import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from learnguard.api import create_app
from learnguard.db import connect, set_oidc_subject_active
from learnguard.oidc import InvalidAccessToken, Principal


class OidcApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp.name) / "oidc.db"
        self.app = create_app(
            {
                "TESTING": True,
                "AUTH_MODE": "oidc",
                "DB_PATH": str(self.db_path),
                "OIDC_ISSUER": "https://issuer.example",
                "OIDC_AUDIENCE": "learnguard-api",
                "OIDC_JWKS_URL": "https://issuer.example/keys",
            }
        )
        self.client = self.app.test_client()
        with connect(self.db_path) as db:
            set_oidc_subject_active(db, "org-user-123", True)

    def tearDown(self):
        self.temp.cleanup()

    def test_oidc_actor_is_claim_derived_and_revocation_blocks_existing_token(self):
        headers = {
            "Authorization": "Bearer signed-token",
            "X-Actor-ID": "forged-user",
            "X-Actor-Role": "admin",
        }
        with patch(
            "learnguard.api.verify_access_token", return_value=Principal("org-user-123", "advisor")
        ):
            response = self.client.get("/api/v1/auth/whoami", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json, {"subject": "org-user-123", "role": "advisor"})

        with connect(self.db_path) as db:
            set_oidc_subject_active(db, "org-user-123", False)
        with patch(
            "learnguard.api.verify_access_token", return_value=Principal("org-user-123", "advisor")
        ):
            revoked = self.client.get("/api/v1/auth/whoami", headers=headers)
        self.assertEqual(revoked.status_code, 403)
        self.assertEqual(revoked.json["error"], "account_disabled")

    def test_missing_invalid_and_unprivileged_token_responses(self):
        self.assertEqual(self.client.get("/api/v1/cohorts").status_code, 401)
        with patch("learnguard.api.verify_access_token", side_effect=InvalidAccessToken("invalid")):
            invalid = self.client.get("/api/v1/cohorts", headers={"Authorization": "Bearer bad"})
        self.assertEqual(invalid.status_code, 401)
        with patch(
            "learnguard.api.verify_access_token", return_value=Principal("org-user-123", None)
        ):
            forbidden = self.client.get(
                "/api/v1/cohorts", headers={"Authorization": "Bearer valid-but-no-role"}
            )
        self.assertEqual(forbidden.status_code, 403)

    def test_admin_user_status_change_is_audited_as_verified_subject(self):
        with connect(self.db_path) as db:
            set_oidc_subject_active(db, "org-admin-456", True)
        headers = {
            "Authorization": "Bearer admin-token",
            "X-Actor-ID": "forged-admin",
            "X-Actor-Role": "advisor",
        }
        with patch(
            "learnguard.api.verify_access_token", return_value=Principal("org-admin-456", "admin")
        ):
            response = self.client.put(
                "/api/v1/admin/oidc-users/org-user-123", json={"active": False}, headers=headers
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json["active"], False)
        with connect(self.db_path) as db:
            event = db.execute(
                "SELECT actor_id, actor_role, action, new_status FROM audit_events "
                "WHERE action='oidc_user_status.updated'"
            ).fetchone()
        self.assertEqual(
            tuple(event), ("org-admin-456", "admin", "oidc_user_status.updated", "inactive")
        )


if __name__ == "__main__":
    unittest.main()
