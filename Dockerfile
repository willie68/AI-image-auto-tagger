# Multi-stage Docker image for AI Image Auto Tagger with NVIDIA GPU support
# Base: NVIDIA CUDA 13.2.1 with Ubuntu 24.04
# Supports GTX 1660 Super and other CUDA-capable GPUs

FROM nvidia/cuda:13.2.1-runtime-ubuntu24.04

# Prevent interactive prompts during installation
ENV DEBIAN_FRONTEND=noninteractive

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    python3 \
    python3-venv \
    python3-pip \
    wget \
    curl \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libimage-exiftool-perl \
    && rm -rf /var/lib/apt/lists/*

# Create Python virtual environment
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Upgrade pip
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# Copy requirements first for better layer caching
COPY requirements.txt .

# Install PyTorch with CUDA 13.2 support
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cu132

# Install ONNX Runtime GPU
RUN pip install --no-cache-dir onnxruntime-gpu

# Install remaining Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files with target runtime ownership to avoid expensive recursive chown
COPY --chown=1000:1000 . .

# Create writable directories needed at runtime
RUN mkdir -p /app/captions /app/output /data && \
    chown 1000:1000 /data

# Drop root privileges for runtime
USER 1000:1000

# Expose the default server port
EXPOSE 8765

# Set environment variables for optimal GPU usage
ENV CUDA_VISIBLE_DEVICES=0
ENV ORT_CUDA_VERBOSE=1
ENV PYTHONUNBUFFERED=1
ENV GRADIO_ANALYTICS_ENABLED=False

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8765/docs || exit 1

# Default command: Start the FastAPI server
CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8765"]
