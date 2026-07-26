from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Mekamb Music"
    environment: str = "local"
    instance_id: str = "local"

    # ── Lidarr (music acquisition + organization) ─────────────────────────────
    # Lidarr owns discovery/monitoring/downloading (via its own Prowlarr +
    # download client) and writes organized albums into its root folder. The
    # backend proxies "add artist/album" requests to Lidarr and ingests the
    # finished albums into its own quarantine → library → stream pipeline.
    lidarr_enabled: bool = False
    lidarr_url: str = ""  # e.g. http://lidarr:8686
    lidarr_api_key: str = ""
    lidarr_root_folder: str = ""  # Lidarr root folder path, also visible to the backend
    lidarr_quality_profile_id: int = 1
    lidarr_metadata_profile_id: int = 1
    lidarr_webhook_token: str = ""  # shared secret verifying inbound Lidarr webhooks
    lidarr_ingest_strategy: str = "copy"  # "copy" | "hardlink"

    # ── Internet Archive Torznab proxy ─────────────────────────────────────────
    # archive.org's own search API is occasionally slow/flaky, and Prowlarr's
    # built-in Cardigann definition gives up after one timeout and disables the
    # indexer for hours. This backend exposes a Torznab-compatible endpoint
    # (app/api/routes/torznab.py) that Prowlarr indexes instead: it retries
    # against archive.org and caches results, and always returns 200 (possibly
    # empty) so Prowlarr's circuit breaker never trips on a transient failure.
    torznab_ia_api_key: str = ""  # shared secret verifying Prowlarr's requests

    # ── Internet Archive direct-HTTP fetch (Torrent Blackhole fallback) ───────
    # BitTorrent/webseed delivery for archive.org content is unreliable (dead
    # swarms, malformed webseed entries, stalls near completion), but plain
    # HTTPS from archive.org is fast and reliable. Lidarr is configured with a
    # "Torrent Blackhole" download client pointed at ia_blackhole_torrent_dir;
    # this worker (app/workers/ia_direct_fetch_worker.py) watches that folder
    # for .torrent files Lidarr drops there, downloads the audio files directly
    # over HTTPS instead of via BitTorrent, and writes them into
    # ia_blackhole_watch_dir, which Lidarr scans for completed downloads.
    ia_blackhole_enabled: bool = False
    ia_blackhole_torrent_dir: Path = Path("data/ia-blackhole/torrents")
    ia_blackhole_watch_dir: Path = Path("data/ia-blackhole/watch")
    ia_blackhole_poll_interval_seconds: int = 10

    # ── Internet Archive direct-push backfill ─────────────────────────────────
    # The Torznab proxy + Blackhole fallback still rely on Lidarr searching
    # Prowlarr, parsing messy IA titles ("Taco Hemingway – Marmur (MP3)") into a
    # grabbable release, and routing the grab — every one of which is flaky. This
    # worker (app/workers/ia_backfill_worker.py) skips that entire chain: it asks
    # Lidarr which monitored albums are still missing, finds each one directly on
    # archive.org (scoring artist+album against the item title/identifier),
    # downloads the audio over plain HTTPS into ia_backfill_staging_dir, and
    # imports it into the library through Lidarr's Manual Import API — no
    # Prowlarr, no BitTorrent, no download client. ia_backfill_staging_dir must
    # be mounted at the SAME path inside both this backend and Lidarr so the
    # paths Manual Import receives resolve on both sides (like the blackhole dirs).
    ia_backfill_enabled: bool = False
    ia_backfill_staging_dir: Path = Path("data/ia-backfill")
    ia_backfill_poll_interval_seconds: int = 900
    ia_backfill_max_albums_per_pass: int = 5
    ia_backfill_min_match_score: float = 0.6
    ia_backfill_import_mode: str = "move"  # "move" | "copy"
    ia_backfill_retry_cooldown_seconds: int = 3600
    # After a successful grab+import, don't re-attempt for this long even if the
    # album still reads "missing" in Lidarr — archive.org rips are often 1-2
    # tracks short of the MusicBrainz release, and re-downloading a whole album
    # every hour to chase a track the archive doesn't have is pure waste.
    ia_backfill_success_cooldown_seconds: int = 2_592_000  # 30 days

    # ── Lidarr → app library reconciliation ───────────────────────────────────
    # Lidarr's Manual Import (used by the backfill) does NOT fire the Connect
    # webhook, so albums land in Lidarr but never reach the app catalog. This
    # loop closes the gap generically: it periodically asks Lidarr for every
    # album that has track files and ingests any not yet in the app, reusing the
    # normal quarantine→library pipeline. Idempotent (deduped per Lidarr album).
    library_reconcile_enabled: bool = False
    library_reconcile_interval_seconds: int = 600

    database_url: str = "postgresql+asyncpg://music:music@localhost:5432/music"
    redis_url: str = "redis://localhost:6379/0"
    import_queue_name: str = "mekamb-music:import-events"

    s3_endpoint_url: str | None = "http://localhost:9000"
    s3_access_key_id: str = "minio"
    s3_secret_access_key: str = "miniosecret"
    s3_bucket: str = "music-library"
    s3_region: str = "us-east-1"
    storage_backend: str = "local"

    quarantine_root: Path = Path("data/quarantine")
    library_root: Path = Path("data/library")
    import_worker_interval_seconds: int = 15
    cleanup_quarantine_after_import: bool = True

    # ── Cache TTL ────────────────────────────────────────────────────────────
    cache_ttl_days: int = 30
    cache_cleanup_interval_seconds: int = 3600
    playback_prefetch_count: int = 2

    # ── Transcoding (lossless → AAC for the "AAC" / "Auto" playback quality) ──
    transcode_enabled: bool = True
    transcode_cache_root: Path = Path("data/transcode")
    transcode_aac_bitrate: str = "256k"

    recommendation_use_gemini: bool = True
    recommendation_gemini_candidate_limit: int = 24
    recommendation_scan_limit: int = 2000
    recommendation_cache_ttl_seconds: int = 90
    gemini_api_key: str = ""
    gemini_model: str = "gemini-1.5-flash"
    gemini_timeout_seconds: float = 8.0
    gemini_rerank_cache_ttl_seconds: int = 3600

    # ── Automatic audio feature extraction ───────────────────────────────────
    audio_feature_worker_interval_seconds: int = 60
    audio_feature_batch_size: int = 25
    audio_feature_current_version: str = "v2"
    audio_feature_enable_hpss: bool = True

    # ── Cross-user collaborative filtering (item-item co-occurrence) ──────────
    collaborative_recompute_interval_seconds: int = 21_600
    collaborative_session_gap_minutes: int = 30
    collaborative_cooccurrence_window: int = 3
    collaborative_top_k: int = 30
    collaborative_like_cooccurrence_bonus: float = 0.5
    recommendation_collaborative_weight: float = 20.0
    collaborative_max_session_tracks: int = 200

    # ── Session-aware sequencing (arc ordering + explore/exploit discovery) ───
    recommendation_discovery_slot_ratio: float = 0.2
    recommendation_sequencing_enabled: bool = True

    # ── Redis search cache ───────────────────────────────────────────────────
    search_cache_ttl_seconds: int = 300

    # ── Accounts / authentication ─────────────────────────────────────────────
    # Email/username/password auth with session tokens is the only auth scheme.
    # New signups land in `pending` and cannot authenticate until an admin
    # approves them. Emails in `admin_emails` are bootstrapped as approved admins
    # on register so the first admin can get in and approve everyone else.
    registration_enabled: bool = True
    admin_emails: str = ""  # comma-separated emails auto-approved as admins on register
    # ── Main admin bootstrap (the account that approves signup requests) ──────
    # Setting admin_email + admin_password in .env makes the backend create that
    # approved admin account itself on startup, so a fresh deployment has someone
    # who can approve the pending signups without registering first. The email is
    # implicitly part of `admin_emails` too. Leave admin_password empty to skip
    # the bootstrap entirely.
    admin_email: str = ""
    admin_username: str = "admin"
    admin_password: str = ""
    # Existing accounts keep their password across restarts (a password changed
    # via /auth/change-password is not clobbered by a stale .env). Flip this to
    # true for one boot to force the admin password back to `admin_password` —
    # the recovery path when the main admin is locked out. All of that account's
    # sessions are revoked when the password is reset this way.
    admin_password_reset_on_start: bool = False
    auth_session_ttl_days: int = 90
    password_min_length: int = 8
    auth_login_rate_limit: int = 10  # failed attempts per identifier within the window
    auth_login_rate_window_seconds: int = 300

@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
