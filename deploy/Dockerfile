# Build from the project folder: docker build -f deploy/Dockerfile -t andaaz-se .
FROM public.ecr.aws/docker/library/debian:bookworm-slim AS ffmpeg
RUN apt-get update && apt-get install -y --no-install-recommends curl xz-utils ca-certificates \
 && curl -fsSL https://johnvansickle.com/ffmpeg/releases/ffmpeg-release-arm64-static.tar.xz | tar xJ --strip-components=1 -C /usr/local/bin --wildcards '*/ffmpeg' '*/ffprobe'

FROM public.ecr.aws/lambda/python:3.12-arm64
COPY --from=ffmpeg /usr/local/bin/ffmpeg /usr/local/bin/ffprobe /usr/local/bin/
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY andaaz andaaz
COPY web web
COPY app.py .
CMD ["app.handler"]
