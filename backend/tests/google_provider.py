"""Ephemeral signing keys for offline Google integration and browser tests."""

import base64
import json
from time import time

import httpx
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa


class GoogleProvider:
    def __init__(self) -> None:
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def certificates(self, request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "https://www.googleapis.com/oauth2/v1/certs"
        public = self.key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        return httpx.Response(200, json={"test": public.decode()})

    def sign(self, claims: dict[str, object]) -> str:
        def segment(raw: bytes) -> bytes:
            return base64.urlsafe_b64encode(raw).rstrip(b"=")

        header = segment(b'{"alg":"RS256","kid":"test","typ":"JWT"}')
        payload = segment(json.dumps({"iat": int(time()), **claims}).encode())
        body = header + b"." + payload
        signature = self.key.sign(body, padding.PKCS1v15(), hashes.SHA256())
        return (body + b"." + segment(signature)).decode()
