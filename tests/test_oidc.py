import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from learnguard.oidc import InvalidAccessToken, _jwks_client, verify_access_token


class OidcTokenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.public_key = cls.private_key.public_key()

    def setUp(self):
        _jwks_client.cache_clear()

    def issue(self, **overrides):
        now = int(time.time())
        claims = {
            "iss": "https://issuer.example",
            "aud": "learnguard-api",
            "sub": "org-user-123",
            "iat": now,
            "exp": now + 120,
            "roles": ["advisor"],
        }
        claims.update(overrides)
        return jwt.encode(claims, self.private_key, algorithm="RS256", headers={"kid": "test-key"})

    def verify(self, token):
        key_client = SimpleNamespace(
            get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=self.public_key)
        )
        with patch("learnguard.oidc.PyJWKClient", return_value=key_client):
            return verify_access_token(
                token,
                issuer="https://issuer.example",
                audience="learnguard-api",
                jwks_url="https://issuer.example/jwks",
            )

    def test_valid_signature_audience_issuer_and_role(self):
        principal = self.verify(self.issue())
        self.assertEqual(principal.subject, "org-user-123")
        self.assertEqual(principal.role, "advisor")

    def test_expired_wrong_issuer_and_wrong_audience_rejected(self):
        for claims in [
            {"exp": int(time.time()) - 1},
            {"iss": "https://wrong.example"},
            {"aud": "other-api"},
        ]:
            with self.subTest(claims=claims), self.assertRaises(InvalidAccessToken):
                self.verify(self.issue(**claims))

    def test_signature_tampering_rejected(self):
        token = self.issue()
        header, _payload, signature = token.split(".")
        altered = jwt.utils.base64url_encode(b'{"sub":"forged"}').decode()
        with self.assertRaises(InvalidAccessToken):
            self.verify(f"{header}.{altered}.{signature}")


if __name__ == "__main__":
    unittest.main()
