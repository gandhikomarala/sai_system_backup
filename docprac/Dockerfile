# Use an official, lightweight Python base image
FROM python:3.11-slim

# Set system-level environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    IS_CONTAINER=True

# Set the working directory inside the container
WORKDIR /app

# Create a non-privileged user and setup directories with correct permissions
RUN useradd -u 10001 -U -s /bin/bash appuser && \
    mkdir -p /app/data /app/models /app/logs && \
    chown -R appuser:appuser /app

# Copy the requirements file first to leverage Docker layer caching
COPY --chown=appuser:appuser requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application files, ensuring correct ownership
COPY --chown=appuser:appuser . .

# Switch to the non-privileged user for security
USER appuser

# Expose the FastAPI port
EXPOSE 8000

# Run FastAPI using uvicorn
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
