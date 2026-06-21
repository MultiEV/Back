import os

BACKEND_URL = os.getenv("BACKEND_URL", "http://13.124.116.74:8080")
CALLBACK_ENDPOINT = os.getenv("CALLBACK_ENDPOINT", "/ai/result")
