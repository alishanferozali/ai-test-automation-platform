FROM python:3.12-slim
WORKDIR /app

# Library needed by Playwright's built-in Node.js driver
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN python -m playwright install --with-deps chromium firefox

COPY . .

ENV BROWSER=chromium
CMD ["sh", "-c", "pytest --browser $BROWSER --html=reports/report.html --self-contained-html"]
# FROM python:3.12-slim
# WORKDIR /app

# COPY requirements.txt .
# RUN pip install --no-cache-dir -r requirements.txt
# RUN python -m playwright install --with-deps chromium firefox
# # RUN pip install --no-cache-dir -r requirements.txt \
# #     && playwright install --with-deps chromium firefox

# COPY . .

# # Override BROWSER at run time: docker run -e BROWSER=firefox ...
# ENV BROWSER=chromium
# CMD ["sh", "-c", "pytest --browser $BROWSER --html=reports/report.html --self-contained-html"]
