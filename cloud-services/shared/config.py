"""Shared configuration for all microservices."""
import os

class Config:
    # Database
    POSTGRES_HOST = os.getenv('POSTGRES_HOST', 'localhost')
    POSTGRES_PORT = os.getenv('POSTGRES_PORT', '5432')
    POSTGRES_DB = os.getenv('POSTGRES_DB', 'medical_iot')
    POSTGRES_USER = os.getenv('POSTGRES_USER', 'medical')
    POSTGRES_PASSWORD = os.getenv('POSTGRES_PASSWORD', 'medical123')
    
    SQLALCHEMY_DATABASE_URI = (
        f"postgresql://{POSTGRES_USER}:{POSTGRES_PASSWORD}"
        f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Redis
    REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
    REDIS_PORT = int(os.getenv('REDIS_PORT', '6379'))
    
    # Kafka
    KAFKA_BOOTSTRAP = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')
    
    # TDengine
    TDENGINE_HOST = os.getenv('TDENGINE_HOST', 'localhost')
    TDENGINE_PORT = int(os.getenv('TDENGINE_PORT', '6030'))
    TDENGINE_USER = os.getenv('TDENGINE_USER', 'root')
    TDENGINE_PASS = os.getenv('TDENGINE_PASS', 'taosdata')
    TDENGINE_DB = os.getenv('TDENGINE_DB', 'medical_tseries')
    
    # JWT
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'medical-iot-jwt-secret-2026')
    JWT_EXPIRY_HOURS = 24
    
    # MinIO
    MINIO_ENDPOINT = os.getenv('MINIO_ENDPOINT', 'localhost:9000')
    MINIO_ACCESS_KEY = os.getenv('MINIO_ACCESS_KEY', 'minioadmin')
    MINIO_SECRET_KEY = os.getenv('MINIO_SECRET_KEY', 'minioadmin123')
    MINIO_BUCKET = os.getenv('MINIO_BUCKET', 'medical-data')
    
    # Elasticsearch
    ELASTICSEARCH_HOST = os.getenv('ELASTICSEARCH_HOST', 'localhost')
    ELASTICSEARCH_PORT = int(os.getenv('ELASTICSEARCH_PORT', '9200'))
