FROM python:3.12-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && playwright install --with-deps chromium firefox

COPY . .

# Override BROWSER at run time: docker run -e BROWSER=firefox ...
ENV BROWSER=chromium
CMD ["sh", "-c", "pytest --browser $BROWSER --html=reports/report.html --self-contained-html"]
