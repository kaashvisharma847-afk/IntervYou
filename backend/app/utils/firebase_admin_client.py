import glob
import json
import os
import time
import urllib.request
from typing import Dict, Any
import firebase_admin
from firebase_admin import auth as firebase_auth, credentials
import jwt
from cryptography.x509 import load_pem_x509_certificate
from app.config import settings

_firebase_initialized = False
_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_CERT_URL = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"
_cert_cache: Dict[str, Any] = {"certs": {}, "expires_at": 0.0}


def init_firebase_admin() -> bool:
    """Initialize Firebase Admin SDK once using configured credentials."""
    global _firebase_initialized
    if _firebase_initialized or firebase_admin._apps:
        _firebase_initialized = True
        return True

    try:
        if settings.FIREBASE_SERVICE_ACCOUNT_JSON:
            cred_dict = json.loads(settings.FIREBASE_SERVICE_ACCOUNT_JSON)
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
            return True

        sa_path = settings.FIREBASE_SERVICE_ACCOUNT_PATH
        if sa_path and not os.path.isabs(sa_path):
            sa_path = os.path.join(_BACKEND_ROOT, sa_path)
        if sa_path and os.path.exists(sa_path):
            cred = credentials.Certificate(sa_path)
            firebase_admin.initialize_app(cred)
            _firebase_initialized = True
            return True

        default_candidates = [
            os.path.join(_BACKEND_ROOT, "firebase-service-account.json"),
            *glob.glob(os.path.join(_BACKEND_ROOT, "*-firebase-adminsdk-*.json")),
        ]
        for candidate in default_candidates:
            if os.path.exists(candidate):
                cred = credentials.Certificate(candidate)
                firebase_admin.initialize_app(cred)
                _firebase_initialized = True
                return True

        if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
            firebase_admin.initialize_app()
            _firebase_initialized = True
            return True

        if settings.FIREBASE_PROJECT_ID:
            firebase_admin.initialize_app(options={"projectId": settings.FIREBASE_PROJECT_ID})
            _firebase_initialized = True
            return True
    except Exception as exc:
        raise RuntimeError(f"Failed to initialize Firebase Admin SDK: {exc}") from exc

    return False


def _get_google_certs_urllib() -> Dict[str, str]:
    now = time.time()
    if _cert_cache["certs"] and now < _cert_cache["expires_at"]:
        return _cert_cache["certs"]
    with urllib.request.urlopen(_CERT_URL, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    _cert_cache["certs"] = data
    _cert_cache["expires_at"] = now + 3600
    return data


def _verify_with_urllib_certs(id_token: str, project_id: str) -> Dict[str, Any]:
    """Cryptographically verify Firebase ID token using Google x509 certs fetched via urllib."""
    header = jwt.get_unverified_header(id_token)
    kid = header.get("kid")
    if not kid:
        raise firebase_auth.InvalidIdTokenError("Firebase ID token has no 'kid' claim.")

    certs = _get_google_certs_urllib()
    pem = certs.get(kid)
    if not pem:
        _cert_cache["expires_at"] = 0.0
        certs = _get_google_certs_urllib()
        pem = certs.get(kid)
    if not pem:
        raise firebase_auth.InvalidIdTokenError("Unable to find matching Google public key.")

    cert_obj = load_pem_x509_certificate(pem.encode("utf-8"))
    public_key = cert_obj.public_key()

    try:
        claims = jwt.decode(
            id_token,
            public_key,
            algorithms=["RS256"],
            audience=project_id,
            issuer=f"https://securetoken.google.com/{project_id}",
            leeway=10,
        )
    except jwt.ExpiredSignatureError as exc:
        raise firebase_auth.ExpiredIdTokenError("Firebase ID token has expired.", exc) from exc
    except jwt.InvalidTokenError as exc:
        raise firebase_auth.InvalidIdTokenError(f"Invalid Firebase ID token: {exc}", exc) from exc

    sub = claims.get("sub")
    if not sub:
        raise firebase_auth.InvalidIdTokenError("Firebase ID token missing 'sub' claim.")
    claims["uid"] = sub
    return claims


def verify_firebase_id_token(id_token: str) -> Dict[str, Any]:
    """Verify a Firebase ID token and return decoded claims."""
    if not init_firebase_admin():
        raise RuntimeError(
            "Firebase Admin is not configured on the backend. Set FIREBASE_PROJECT_ID or FIREBASE_SERVICE_ACCOUNT_PATH."
        )
    try:
        return firebase_auth.verify_id_token(id_token)
    except firebase_auth.CertificateFetchError:
        project_id = firebase_admin.get_app().project_id or settings.FIREBASE_PROJECT_ID
        if not project_id:
            raise
        return _verify_with_urllib_certs(id_token, project_id)
