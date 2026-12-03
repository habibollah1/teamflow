from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken, Token
from rest_framework_simplejwt.utils import aware_utcnow


class LogoutRefreshToken(RefreshToken):
    """Refresh token used only by logout.

    ``Token.__init__`` decodes with ``verify=True``, so SimpleJWT checks the
    signature and the ``exp`` claim before this method runs. Overriding
    ``verify`` skips only the blacklist rejection in ``BlacklistMixin``.
    A repeated logout can then call ``blacklist()``, which is ``get_or_create``
    and does not fail when the token is already blacklisted.
    """

    def verify(self, *args, **kwargs) -> None:
        Token.verify(self, *args, **kwargs)


def blacklist_active_refresh_tokens(user) -> None:
    """Blacklist every unexpired outstanding refresh token for this user."""
    active_tokens = OutstandingToken.objects.filter(
        user=user,
        expires_at__gt=aware_utcnow(),
    )
    for outstanding in active_tokens.iterator():
        BlacklistedToken.objects.get_or_create(token=outstanding)
