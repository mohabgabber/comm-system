FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 comm \
    && install -d -o comm -g comm /app/data /app/staticfiles
COPY --chown=comm:comm . .
USER comm
ENV COMM_SQLITE_PATH=/app/data/comm.sqlite3
RUN COMM_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')" python manage.py collectstatic --noinput
EXPOSE 8000
CMD ["gunicorn", "comm_system.wsgi:application", "--bind", "0.0.0.0:8000"]
