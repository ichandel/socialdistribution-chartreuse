release: python manage.py migrate && python manage.py collectstatic --noinput
web: gunicorn socialdistribution.wsgi:application --log-file -