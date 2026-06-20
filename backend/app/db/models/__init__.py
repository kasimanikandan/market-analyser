"""Import all ORM models so they register with the declarative Base metadata."""

from app.db.models.analysis import AnalysisRun
from app.db.models.device_token import DevicePushToken
from app.db.models.market import Fundamentals, OHLCVBar
from app.db.models.performance import RecommendationPerformance
from app.db.models.settings import UserSettings
from app.db.models.user import (
    EmailVerificationToken,
    OAuthConnection,
    PasswordResetToken,
    RefreshToken,
    User,
)

__all__ = [
    "User",
    "OAuthConnection",
    "RefreshToken",
    "EmailVerificationToken",
    "PasswordResetToken",
    "UserSettings",
    "OHLCVBar",
    "Fundamentals",
    "AnalysisRun",
    "DevicePushToken",
    "RecommendationPerformance",
]
