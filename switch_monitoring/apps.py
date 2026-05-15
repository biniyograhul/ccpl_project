from django.apps import AppConfig


class SwithMonitoringConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'switch_monitoring'
    verbose_name = 'Switch Monitoring'

    def ready(self):
        """
        Improve SQLite concurrency for dev by enabling WAL + busy timeout.
        NOTE: For Docker + Celery (multi-writer), PostgreSQL is recommended.
        """
        try:
            from django.db.backends.signals import connection_created

            def _set_sqlite_pragmas(sender, connection, **kwargs):
                if connection.vendor != "sqlite":
                    return
                try:
                    with connection.cursor() as cursor:
                        cursor.execute("PRAGMA journal_mode=WAL;")
                        cursor.execute("PRAGMA synchronous=NORMAL;")
                        cursor.execute("PRAGMA busy_timeout=60000;")
                        cursor.execute("PRAGMA foreign_keys=ON;")
                except Exception:
                    # Don't break app startup if PRAGMA fails
                    return

            connection_created.connect(_set_sqlite_pragmas, dispatch_uid="ccpl_sqlite_pragmas")
        except Exception:
            # Signal import failures should never break startup
            return
