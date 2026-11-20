# ========================================================
# UnhingedClip AI Studio - Production Docker Container
# 24/7 Cloud Deployment for Railway, Render, AWS, or Docker
# ========================================================
FROM python:3.11-slim

# Prevent Python from writing .pyc and enable unbuffered logging
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PORT=8000

# Install system dependencies including FFmpeg
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy dependency requirements
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code and web assets
COPY src/ /app/src/
COPY web/ /app/web/
COPY assets/ /app/assets/

# Create output directories
RUN mkdir -p /app/output /app/temp_downloads /app/web/data

# Expose default HTTP port
EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/api/auth/me || exit 1

# Start UnhingedClip Web Studio Server
CMD ["python3", "web/server.py"]
