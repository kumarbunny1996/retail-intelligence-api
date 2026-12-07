
# 1. Start with a lightweight Python runtime - Base Image
FROM python:3.13-slim

# 2. Configure Python for container execution
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 3. Set the application working directory
WORKDIR /app

# 4. Create a non-root application user
RUN groupadd --system app && \
    useradd --system --gid app --create-home app

# 5. Copy dependency definitions
COPY requirements.txt .

# 6. Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# 7. Copy application source code
COPY --chown=app:app app ./app

# 8. Run as a non-root user
USER app

# 9. Document the application port
EXPOSE 8000


# Check whether the FastAPI application is responding
HEALTHCHECK --interval=30s \
    --timeout=5s \
    --start-period=10s \
    --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=3)"


# 10. Start FastAPI using Uvicorn
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
