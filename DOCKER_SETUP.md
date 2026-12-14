# Docker Setup Guide for AI Image Auto Tagger

This guide will help you run the AI Image Auto Tagger on your GTX 1660 Super GPU using Docker.

The host needs an NVIDIA driver that supports CUDA 13.x (`nvidia-smi` shows CUDA Version 13.x). The CUDA Toolkit is not required on the host. Docker still needs the NVIDIA Container Toolkit so the container can see the GPU. PyTorch and ONNX Runtime load their CUDA libraries from the image wheels (`requirements.txt`).

## Prerequisites

### 1. Install NVIDIA Container Toolkit (Linux)

The NVIDIA Container Toolkit enables GPU support in Docker containers.

#### Ubuntu/Debian:
```bash
# Add NVIDIA package repositories
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
curl -s -L https://nvidia.github.io/libnvidia-container/$distribution/libnvidia-container.list | \
    sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
    sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list

# Install NVIDIA Container Toolkit
sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit

# Configure Docker to use NVIDIA runtime
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
```

#### Verify GPU access:
```bash
docker run --rm --gpus all nvidia/cuda:13.2.1-base-ubuntu24.04 nvidia-smi
```

You should see your GTX 1660 Super listed.

### 2. Install Docker and Docker Compose

If not already installed:
```bash
# Install Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# Install Docker Compose
sudo apt-get install docker-compose-plugin

# Add your user to docker group (optional, to run without sudo)
sudo usermod -aG docker $USER
# Log out and back in for this to take effect
```

## Build and Run

### Option 1: Using Docker Compose (Recommended)

1. **Build the image:**
   ```bash
   docker-compose build
   ```

2. **Start the container:**
   ```bash
   docker-compose up -d
   ```

3. **View logs:**
   ```bash
   docker-compose logs -f
   ```

4. **Stop the container:**
   ```bash
   docker-compose down
   ```

### Option 2: Using Docker directly

1. **Build the image:**
   ```bash
   docker build -t ai-image-tagger .
   ```

2. **Run the container:**
   ```bash
   docker run -d \
     --name ai-image-tagger \
     --gpus all \
     -p 8765:8765 \
     -v $(pwd)/images:/app/images:ro \
     -v $(pwd)/captions:/app/captions \
     -v $(pwd)/output:/app/output \
     -v $(pwd)/cache:/root/.cache \
     -e CUDA_VISIBLE_DEVICES=0 \
     --restart unless-stopped \
     ai-image-tagger
   ```

3. **View logs:**
   ```bash
   docker logs -f ai-image-tagger
   ```

4. **Stop and remove:**
   ```bash
   docker stop ai-image-tagger
   docker rm ai-image-tagger
   ```

## Accessing the Application

Once running, access the application at:

- **API Documentation (Swagger):** http://localhost:8765/docs
- **Alternative API docs (ReDoc):** http://localhost:8765/redoc

## Volume Mappings

The Docker setup includes the following volume mappings:

- `./images` → `/app/images` - Place your images here (read-only)
- `./captions` → `/app/captions` - Tagged output files
- `./output` → `/app/output` - Additional output files
- `./cache` → `/root/.cache` - Model cache (avoids re-downloading)

Create these directories before running:
```bash
mkdir -p images captions output cache
```

## Configuration

### Adjust GPU Memory Usage

If you experience out-of-memory errors, edit the `MAX_CACHED_MODELS` value in `ai_tagger.py`:

```python
# For GTX 1660 Super (6GB VRAM), keep it at 2-3
MAX_CACHED_MODELS = 2
```

### Change Port

Edit `docker-compose.yml` to change the exposed port:
```yaml
ports:
  - "8080:8765"  # Access on port 8080
```

Or with Docker run:
```bash
docker run ... -p 8080:8765 ...
```

## Verifying GPU Usage

### Inside the container:
```bash
docker exec -it ai-image-tagger nvidia-smi
```

### Check CUDA availability:
```bash
docker exec -it ai-image-tagger python -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}')"
```

Should output: `CUDA available: True`

## Troubleshooting

### GPU Not Detected

1. Verify the host driver supports CUDA 13.x:
   ```bash
   nvidia-smi
   ```
   The CUDA Version line must be 13.x. A separate CUDA Toolkit is not required.

2. Check Docker can access GPU:
   ```bash
   docker run --rm --gpus all nvidia/cuda:13.2.1-base-ubuntu24.04 nvidia-smi
   ```

3. Ensure NVIDIA Container Toolkit is installed and configured.

### Out of Memory Errors

- Reduce `MAX_CACHED_MODELS` in `ai_tagger.py`
- Use smaller models (WD-ConvNeXt-v3 is fastest)
- Reduce batch size if using batch processing

### Container Won't Start

Check logs:
```bash
docker-compose logs
# or
docker logs ai-image-tagger
```

### Permission Issues

Ensure the container can write to mounted volumes:
```bash
sudo chown -R $USER:$USER captions output cache
chmod -R 755 captions output cache
```

## Performance Tips

1. **Pre-download models:** First run will download models (~1-2GB per model)
2. **Use model cache:** The cache volume prevents re-downloading
3. **GTX 1660 Super performance:**
   - Expected: 2-5 seconds per image with GPU
   - Models load in 5-15 seconds
   - Keep 2-3 models cached max for 6GB VRAM

## Example API Usage

```bash
# Tag a single image
curl -X POST "http://localhost:8765/tag" \
  -H "Content-Type: application/json" \
  -d '{
    "image_path": "/app/images/example.jpg",
    "model_name": "wd-v3-vit"
  }'

# Upload and tag
curl -X POST "http://localhost:8765/tag-upload" \
  -F "file=@/path/to/image.jpg" \
  -F "model_name=wd-v3-vit"
```

## Updating

To update the application:

```bash
# Pull latest code (if from git)
git pull

# Rebuild and restart
docker-compose down
docker-compose build --no-cache
docker-compose up -d
```

## Cleaning Up

Remove everything:
```bash
docker-compose down -v
docker rmi ai-image-tagger
```

## Additional Resources

- [NVIDIA Container Toolkit Documentation](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)
- [Docker GPU Support](https://docs.docker.com/config/containers/resource_constraints/#gpu)
- [GTX 1660 Super Specifications](https://www.nvidia.com/en-us/geforce/graphics-cards/gtx-1660-super/)
