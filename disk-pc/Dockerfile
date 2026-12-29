FROM python:3.12-slim
WORKDIR /app
COPY --chown=65532:65532 tool.py /app/tool.py
USER 65532:65532
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "-B", "/app/tool.py"]
CMD ["report", "--once"]
