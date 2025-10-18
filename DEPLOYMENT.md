# Deployment Guide

This guide covers deploying STAN-Lingua in various environments.

## Quick Deploy with Docker Compose

```bash
# Clone the repository
git clone https://github.com/YOUR_USERNAME/STAN-Lingua.git
cd STAN-Lingua

# Start the service
docker-compose up -d

# Check logs
docker-compose logs -f stan-lingua

# Access the API
curl http://localhost:8000
```

## Production Deployment

### Prerequisites

- Docker & Docker Compose
- 4GB+ RAM recommended (for model loading)
- 10GB+ disk space (for models)

### Environment Configuration

1. Copy the example environment file:
```bash
cp .env.example .env
```

2. Edit `.env` with your configuration:
```bash
# Optional: Add Hugging Face token for private models
HF_TOKEN=your_token_here

# Optional: Configure Ollama
OLLAMA_URL=http://ollama:11434
```

3. Update `config.json` for your needs:
```json
{
  "rewrite": {
    "enabled": true,
    "model": "phi3:mini",
    "languages": ["ja", "ko"]
  }
}
```

### Starting the Service

```bash
# Production mode
docker-compose up -d

# With Ollama for tone rewriting
docker-compose up -d stan-lingua ollama

# Pull Ollama model
docker exec -it stan-lingua-ollama ollama pull phi3:mini
```

### Health Checks

The service includes automatic health checks:
- Endpoint: `GET /`
- Interval: 30 seconds
- Timeout: 10 seconds

Check health status:
```bash
docker ps
# Look for "healthy" status
```

### Scaling

#### Horizontal Scaling with Nginx

Create `nginx.conf`:
```nginx
upstream stan-lingua {
    least_conn;
    server stan-lingua-1:8000;
    server stan-lingua-2:8000;
    server stan-lingua-3:8000;
}

server {
    listen 80;
    location / {
        proxy_pass http://stan-lingua;
    }
}
```

Update `docker-compose.yml`:
```yaml
services:
  stan-lingua-1:
    extends: stan-lingua
  stan-lingua-2:
    extends: stan-lingua
  stan-lingua-3:
    extends: stan-lingua

  nginx:
    image: nginx:alpine
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
    ports:
      - "80:80"
```

### Resource Limits

Add to `docker-compose.yml`:
```yaml
services:
  stan-lingua:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 4G
        reservations:
          cpus: '1'
          memory: 2G
```

### GPU Support

For NVIDIA GPU:
```yaml
services:
  stan-lingua:
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

Update Dockerfile to use GPU-enabled PyTorch.

## Cloud Deployments

### AWS ECS

1. Build and push to ECR:
```bash
aws ecr create-repository --repository-name stan-lingua
docker build -t stan-lingua .
docker tag stan-lingua:latest {account}.dkr.ecr.{region}.amazonaws.com/stan-lingua:latest
docker push {account}.dkr.ecr.{region}.amazonaws.com/stan-lingua:latest
```

2. Create ECS task definition with:
   - 4GB memory
   - 2 vCPUs
   - Port 8000 exposed
   - Volume mounts for models

### Google Cloud Run

```bash
# Build and deploy
gcloud builds submit --tag gcr.io/PROJECT_ID/stan-lingua
gcloud run deploy stan-lingua \
  --image gcr.io/PROJECT_ID/stan-lingua \
  --platform managed \
  --region us-central1 \
  --memory 4Gi \
  --timeout 300
```

### Kubernetes

Apply the following manifests:

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: stan-lingua
spec:
  replicas: 3
  selector:
    matchLabels:
      app: stan-lingua
  template:
    metadata:
      labels:
        app: stan-lingua
    spec:
      containers:
      - name: stan-lingua
        image: stan-lingua:latest
        ports:
        - containerPort: 8000
        resources:
          requests:
            memory: "2Gi"
            cpu: "1"
          limits:
            memory: "4Gi"
            cpu: "2"
        volumeMounts:
        - name: models-cache
          mountPath: /models
      volumes:
      - name: models-cache
        persistentVolumeClaim:
          claimName: models-pvc
---
apiVersion: v1
kind: Service
metadata:
  name: stan-lingua
spec:
  selector:
    app: stan-lingua
  ports:
  - port: 80
    targetPort: 8000
  type: LoadBalancer
```

## Monitoring

### Logs

```bash
# Docker Compose
docker-compose logs -f stan-lingua

# Kubernetes
kubectl logs -f deployment/stan-lingua
```

### Metrics

The service logs include:
- Translation latency
- Cache hit/miss rates
- Model loading times
- Error rates

Consider adding Prometheus for metrics collection.

## Backup and Recovery

### Database Backup

```bash
# Backup translation cache
docker cp stan-lingua:/app/translation_cache.db ./backup/

# Restore
docker cp ./backup/translation_cache.db stan-lingua:/app/
```

### Model Cache

Models are stored in named volumes:
```bash
# Backup models
docker run --rm -v stan-lingua_models_cache:/models -v $(pwd):/backup \
  alpine tar czf /backup/models-backup.tar.gz -C /models .

# Restore
docker run --rm -v stan-lingua_models_cache:/models -v $(pwd):/backup \
  alpine tar xzf /backup/models-backup.tar.gz -C /models
```

## Troubleshooting

### Container Won't Start

```bash
# Check logs
docker-compose logs stan-lingua

# Common issues:
# - Insufficient memory (need 4GB+)
# - Port 8000 already in use
# - Model download failed
```

### High Memory Usage

- Models require ~2-3GB RAM
- Increase Docker memory limit
- Consider using smaller models

### Slow First Request

- First translation loads the model (~30s)
- Subsequent requests are faster
- Consider pre-warming with a test request

## Security

1. **API Key Authentication** (not implemented yet):
   - Add middleware for API key validation
   - Use environment variables for keys

2. **Rate Limiting**:
   - Use Nginx rate limiting
   - Or implement in FastAPI middleware

3. **HTTPS**:
   - Use reverse proxy (Nginx, Caddy)
   - Or cloud load balancer with SSL

4. **Secrets Management**:
   - Never commit `.env` files
   - Use Docker secrets or cloud secret managers

## Updates

```bash
# Pull latest code
git pull origin main

# Rebuild and restart
docker-compose down
docker-compose up -d --build

# Or with zero downtime
docker-compose up -d --no-deps --build stan-lingua
```
