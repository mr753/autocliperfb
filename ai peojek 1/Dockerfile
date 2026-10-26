FROM python:3.11-slim
RUN apt-get update && apt-get install -y ffmpeg imagemagick chromium
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
RUN playwright install --with-deps chromium
COPY . .
CMD [\"python\", \"auto_upload_trigger.py\", \"--daemon\"]
