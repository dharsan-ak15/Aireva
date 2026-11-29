"""User profile service – Firebase Firestore with local JSON fallback."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from models.user import UserProfile, is_valid_user_id

logger = logging.getLogger(__name__)

_LOCAL_DIR = Path(__file__).parent.parent / "data" / "profiles"
_LOCAL_DIR.mkdir(parents=True, exist_ok=True)

_firebase_available = False
_db = None


def _profile_path(user_id: str) -> Path:
    if not is_valid_user_id(user_id):
        raise ValueError("Invalid user ID.")
    return _LOCAL_DIR / f"{user_id}.json"


def _init_firebase() -> bool:
    global _firebase_available, _db
    try:
        from core.config import settings
        if not settings.FIREBASE_CREDENTIALS_JSON:
            return False
        import firebase_admin
        from firebase_admin import credentials, firestore

        if not firebase_admin._apps:
            cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_JSON)
            firebase_admin.initialize_app(cred)
        _db = firestore.client()
        _firebase_available = True
        logger.info("Firebase Firestore initialised (cloud sync ACTIVE)")
        return True
    except Exception as exc:
        logger.info("Firebase unavailable (%s) – using local JSON fallback", exc)
        return False


_init_firebase()


async def save_profile(profile: UserProfile) -> UserProfile:
    user_id = profile.user_id
    if not user_id:
        import uuid
        user_id = str(uuid.uuid4())
        profile.user_id = user_id

    path = _profile_path(user_id)

    if _firebase_available and _db:
        try:
            _db.collection("profiles").document(user_id).set(
                profile.model_dump()
            )
            logger.info("Profile %s saved to Firestore", user_id)
            return profile
        except Exception as exc:
            logger.warning("Firestore write failed: %s – falling back to local", exc)

    # Local JSON fallback
    path.write_text(profile.model_dump_json(indent=2), encoding="utf-8")
    logger.info("Profile %s saved locally (cloud sync INACTIVE)", user_id)
    return profile


async def get_profile(user_id: str) -> Optional[UserProfile]:
    path = _profile_path(user_id)

    if _firebase_available and _db:
        try:
            doc = _db.collection("profiles").document(user_id).get()
            if doc.exists:
                return UserProfile(**doc.to_dict())
        except Exception as exc:
            logger.warning("Firestore read failed: %s – falling back to local", exc)

    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return UserProfile(**data)

    return None
