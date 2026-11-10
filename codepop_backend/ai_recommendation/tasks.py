"""Background and scheduled jobs for the `ai_recommendation` app. Owned by the app's owner.

Write each job as a `@shared_task` that calls a function in `services.py` (the job holds no logic
of its own), and declare its schedule here. `common.scheduling` picks it up; nothing else to edit.

    from celery import shared_task

    @shared_task
    def example_job():
        services.example_job()

    PERIODIC_TASKS = {
        "ai_recommendation.example_job": {"task": "ai_recommendation.tasks.example_job", "schedule": 60},  # seconds or crontab
    }
"""

PERIODIC_TASKS: dict = {}
