"""X API wrapper. Honors dry_run by default; only --live actually posts."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# tweepy is imported lazily so dry-run callers don't need credentials at import time.


@dataclass
class XCredentials:
    api_key: str
    api_secret: str
    access_token: str
    access_token_secret: str
    bearer_token: str | None = None

    @classmethod
    def from_env(cls) -> "XCredentials":
        missing = [
            k
            for k in ("X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_TOKEN_SECRET")
            if not os.getenv(k)
        ]
        if missing:
            raise RuntimeError(
                "Missing X API env vars: " + ", ".join(missing) + ". See SETUP.md."
            )
        return cls(
            api_key=os.environ["X_API_KEY"],
            api_secret=os.environ["X_API_SECRET"],
            access_token=os.environ["X_ACCESS_TOKEN"],
            access_token_secret=os.environ["X_ACCESS_TOKEN_SECRET"],
            bearer_token=os.getenv("X_BEARER_TOKEN"),
        )


class XClient:
    """
    Thin wrapper around tweepy. Two methods you'll actually call:
      - upload_media(path, alt) -> media_id
      - post(text, media_ids=None, in_reply_to=None) -> (post_id, url)

    When dry_run=True (default), nothing hits the network — both methods return
    deterministic fake IDs so the workflow can be exercised end to end.
    """

    def __init__(self, creds: XCredentials | None = None, dry_run: bool = True):
        self.dry_run = dry_run
        self._creds = creds
        self._client = None
        self._api_v1 = None

    # ── lazy clients ───────────────────────────────────────────────────────

    def _ensure_clients(self) -> None:
        if self.dry_run:
            return
        if self._client is not None:
            return
        if self._creds is None:
            self._creds = XCredentials.from_env()

        import tweepy  # type: ignore

        self._client = tweepy.Client(
            consumer_key=self._creds.api_key,
            consumer_secret=self._creds.api_secret,
            access_token=self._creds.access_token,
            access_token_secret=self._creds.access_token_secret,
            bearer_token=self._creds.bearer_token,
            wait_on_rate_limit=True,
        )
        # Media upload still needs v1.1.
        auth = tweepy.OAuth1UserHandler(
            self._creds.api_key,
            self._creds.api_secret,
            self._creds.access_token,
            self._creds.access_token_secret,
        )
        self._api_v1 = tweepy.API(auth)

    # ── public API ─────────────────────────────────────────────────────────

    def upload_media(self, path: Path, alt: str | None = None) -> str:
        if self.dry_run:
            return f"dry-media-{path.name}"
        self._ensure_clients()
        media = self._api_v1.media_upload(filename=str(path))  # type: ignore[union-attr]
        if alt:
            try:
                self._api_v1.create_media_metadata(media.media_id, alt)  # type: ignore[union-attr]
            except Exception:
                # Alt text is best-effort; don't fail the post over it.
                pass
        return str(media.media_id)

    def post(
        self,
        text: str,
        media_ids: list[str] | None = None,
        in_reply_to: str | None = None,
    ) -> tuple[str, str]:
        """Post a tweet. Returns (post_id, url)."""
        if self.dry_run:
            fake_id = f"dryrun-{abs(hash(text)) % (10**12)}"
            return fake_id, f"https://x.com/_dryrun/status/{fake_id}"

        self._ensure_clients()
        kwargs: dict = {"text": text}
        if media_ids:
            kwargs["media_ids"] = media_ids
        if in_reply_to:
            kwargs["in_reply_to_tweet_id"] = in_reply_to
        resp = self._client.create_tweet(**kwargs)  # type: ignore[union-attr]
        post_id = str(resp.data["id"])
        # We don't know the username from credentials alone without a /users/me call;
        # the canonical "i/web/status/<id>" URL works without the handle.
        url = f"https://x.com/i/web/status/{post_id}"
        return post_id, url
