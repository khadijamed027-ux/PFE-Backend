import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('mahdara')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Tâches planifiées automatiques
app.conf.beat_schedule = {
    'rapport-mensuel': {
        'task':     'apps.rapports.tasks.generer_rapports_mensuels',
        'schedule': crontab(hour=8, minute=0, day_of_month=1),
    },
    'rappels-revision': {
        'task':     'apps.memorisation.tasks.envoyer_rappels_revision',
        'schedule': crontab(hour=7, minute=0),
    },
    'alertes-paiements': {
        'task':     'apps.finances.tasks.alerter_retards_paiement',
        'schedule': crontab(hour=9, minute=0, day_of_week=1),
    },
}

@app.task(bind=True)
def debug_task(self):
    print(f'Request: {self.request!r}')