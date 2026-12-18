import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'storefront.settings')
# setting the DJANGO_SETTINGS_MODULE to a path which is storefront.settings

celery = Celery('storefront')
# celery instance 
celery.config_from_object('django.conf:settings',namespace='CELERY')
# specify where celery can find configurations variable
# namespace means all our configuration settings should start with CELERY
celery.autodiscover_tasks()
# instruct celery to automatically discover tasks created
                            
                            