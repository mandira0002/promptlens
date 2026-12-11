FROM python:3.12-slim
WORKDIR /app
# openssh-client lets the backend sample Pi metrics over SSH when PI_SSH_HOST is set
RUN apt-get update && apt-get install -y --no-install-recommends openssh-client && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY seeds ./seeds
COPY seed.py .
EXPOSE 8000
CMD ["sh", "-c", "python seed.py && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
