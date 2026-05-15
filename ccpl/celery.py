import os

from celery import Celery


os.environ.setdefault("DJANGO_SETTINGS_MODULE", "ccpl.settings")

app = Celery("ccpl")

# Load config from Django settings, using CELERY_ prefix
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks in installed apps
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Simple debug task to verify Celery is working."""
    print(f"Request: {self.request!r}")