FROM python:3.12-slim AS base
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_DISABLE_PIP_VERSION_CHECK=1

FROM base AS db
COPY db_service/requirements.txt db_service/requirements.txt
RUN pip install --no-cache-dir -r db_service/requirements.txt
ENV PYTHONPATH=/app/db_service
COPY db_service/app db_service/app

FROM db AS migrate
COPY alembic.ini .
COPY alembic alembic
USER 65532:65532
CMD ["alembic", "upgrade", "head"]

FROM db AS rpc
COPY grpc_service/requirements.txt grpc_service/requirements.txt
RUN pip install --no-cache-dir -r grpc_service/requirements.txt
COPY proto/recommendations.proto proto/
COPY generate_proto.sh .
RUN sh generate_proto.sh

FROM rpc AS grpc
ENV PYTHONPATH=/app/db_service:/app/grpc_service:/app/proto
COPY grpc_service/recommender grpc_service/recommender
USER 65532:65532
CMD ["python", "-m", "recommender.server"]

FROM rpc AS api
COPY api_service/requirements.txt api_service/requirements.txt
RUN pip install --no-cache-dir -r api_service/requirements.txt
ENV PYTHONPATH=/app/db_service:/app/api_service:/app/proto
COPY api_service/api api_service/api
USER 65532:65532
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS notifier
COPY notification_service/requirements.txt notification_service/requirements.txt
RUN pip install --no-cache-dir -r notification_service/requirements.txt
ENV PYTHONPATH=/app/notification_service
COPY notification_service/notifier notification_service/notifier
USER 65532:65532
CMD ["python", "-m", "notifier.main"]

FROM base AS client
COPY notification_client/requirements.txt notification_client/requirements.txt
RUN pip install --no-cache-dir -r notification_client/requirements.txt
COPY notification_client notification_client
USER 65532:65532
CMD ["python", "notification_client/client.py", "--register"]
