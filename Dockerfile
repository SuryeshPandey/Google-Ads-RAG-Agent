# -------------------------------
# Base image
# -------------------------------
    FROM python:3.11-slim

    # -------------------------------
    # Environment
    # -------------------------------
    ENV PYTHONDONTWRITEBYTECODE=1
    ENV PYTHONUNBUFFERED=1
    
    # -------------------------------
    # System deps (minimal)
    # -------------------------------
    RUN apt-get update && apt-get install -y \
        build-essential \
        curl \
        && rm -rf /var/lib/apt/lists/*
    
    # -------------------------------
    # Workdir
    # -------------------------------
    WORKDIR /app
    
    # -------------------------------
    # Install Python deps
    # -------------------------------
    COPY requirements.txt .
    RUN pip install --no-cache-dir -r requirements.txt
    
    # -------------------------------
    # Copy project
    # -------------------------------
    COPY . .
    
    # -------------------------------
    # Expose Cloud Run port
    # -------------------------------
    EXPOSE 8080
    
    # -------------------------------
    # Start server
    # -------------------------------
    CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8080"]
    