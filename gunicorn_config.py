import multiprocessing
import os

# Server socket
bind = os.environ.get('GUNICORN_BIND', "0.0.0.0:5000")

# Worker processes
workers = int(os.environ.get('GUNICORN_WORKERS', multiprocessing.cpu_count() * 2 + 1))
worker_class = os.environ.get('GUNICORN_WORKER_CLASS', "sync")

# Worker timeout
timeout = int(os.environ.get('GUNICORN_TIMEOUT', 120))
keepalive = int(os.environ.get('GUNICORN_KEEPALIVE', 5))

# Worker lifecycle
max_requests = int(os.environ.get('GUNICORN_MAX_REQUESTS', 1000))
max_requests_jitter = int(os.environ.get('GUNICORN_MAX_REQUESTS_JITTER', 50))

# Logging
accesslog = os.environ.get('GUNICORN_ACCESS_LOG', "-")
errorlog = os.environ.get('GUNICORN_ERROR_LOG', "-")
loglevel = os.environ.get('GUNICORN_LOG_LEVEL', "info")

# Process naming
proc_name = 'dw08-capstone'

# Server mechanics
daemon = False
pidfile = None
umask = 0
user = None
group = None
tmp_upload_dir = None

