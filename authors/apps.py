import logging
import os
import sys
import threading
import time

from django.apps import AppConfig

logger = logging.getLogger(__name__)

# How often to poll GitHub for new activity (default: 15 minutes).
# Override with the GITHUB_SYNC_INTERVAL_SECONDS environment variable.
_SYNC_INTERVAL = int(os.environ.get("GITHUB_SYNC_INTERVAL_SECONDS", 15 * 60))

# The following GitHub automation (background sync thread) from Anysphere, Cursor, "How can I make my Django server periodically pull GitHub activity while runserver is running (no cron/celery)?", 2026-03-12.


def _sync_all_authors():
    """Sync GitHub activity for every author that has a GitHub URL set."""
    from authors.models import Author
    from authors.github_sync import sync_author_github

    authors = list(Author.objects.exclude(github=""))
    total = 0
    for author in authors:
        try:
            total += sync_author_github(author)
        except Exception as exc:
            logger.warning("GitHub sync failed for author %s: %s", author.id, exc)
    if total:
        logger.info("Background GitHub sync: %d new entries created.", total)


def _run_sync_loop():
    """Background daemon thread: periodically call _sync_all_authors."""
    # Run once on startup so users see updates quickly.
    try:
        _sync_all_authors()
    except Exception as exc:
        logger.warning("Initial GitHub sync failed: %s", exc)
    while True:
        time.sleep(_SYNC_INTERVAL)
        try:
            _sync_all_authors()
        except Exception as exc:
            logger.warning("Background GitHub sync loop error: %s", exc)


class AuthorsConfig(AppConfig):
    name = "authors"

    def ready(self):
        import authors.signals  # noqa: F401 — register signals

        # Only start the background thread in the actual serving process.
        # When manage.py runserver uses the autoreloader it spawns a child
        # process with RUN_MAIN='true'; the watcher parent process does not
        # set this variable, so we skip starting the thread there.
        # During tests or management commands (migrate, etc.) RUN_MAIN is
        # not set either, so no thread is started.
        is_runserver = len(sys.argv) > 1 and sys.argv[1] == "runserver"
        is_real_server_process = os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv
        if is_runserver and is_real_server_process:
            t = threading.Thread(target=_run_sync_loop, name="github-sync", daemon=True)
            t.start()
            logger.info(
                "GitHub sync background thread started (interval: %ds).", _SYNC_INTERVAL
            )
