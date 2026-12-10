FROM python:3.12-slim

# The model files are baked in at build time. ADD --checksum downloads each file and fails the build unless its
# SHA-256 matches. The hashes were computed by downloading the files once from the kokoro-onnx GitHub release
# "model-files-v1.0" (https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.0).
# To change a model: download the new file, compute `sha256sum`, and update the hash here.
# The folder is made first because ADD --chmod=644 would also strip the execute bit of a folder it creates,
# and --chmod=644 is what lets the non-root app user read the files.
RUN mkdir /models
ADD --chmod=644 --checksum=sha256:6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb \
    https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx \
    /models/kokoro-v1.0.int8.onnx
ADD --chmod=644 --checksum=sha256:bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d \
    https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin \
    /models/voices-v1.0.bin

WORKDIR /app

# espeak-ng comes bundled in the espeakng-loader wheel (a kokoro-onnx dependency), so no apt packages are needed.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY config.py wav.py speaker.py app.py ./

RUN useradd --create-home app
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"]

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
