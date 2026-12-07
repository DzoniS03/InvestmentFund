import os
from datetime import datetime
from functools import wraps

from bson import ObjectId
from flask_jwt_extended import get_jwt
from flask_jwt_extended import jwt_required
from pymongo import MongoClient
import redis as redis_lib

ROLES_FIELD   = os.getenv("ROLES_FIELD", "role")
EMPLOYEE_ROLE = os.getenv("EMPLOYEE_ROLE", "employee")
DIRECTOR_ROLE = os.getenv("DIRECTOR_ROLE", "director")

WITH_AUTHENTICATION = os.getenv("WITH_AUTHENTICATION", "true").strip().lower() == "true"

MONGO_HOST     = os.getenv("MONGO_HOST", "localhost")
MONGO_PORT     = int(os.getenv("MONGO_PORT", "27017"))
MONGO_USERNAME = os.getenv("MONGO_USERNAME", "root")
MONGO_PASSWORD = os.getenv("MONGO_PASSWORD", "example")
MONGO_DB_NAME  = os.getenv("MONGO_DB_NAME", "investment_fund")

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

mongo_client      = MongoClient(
    host       = MONGO_HOST,
    port       = MONGO_PORT,
    username   = MONGO_USERNAME,
    password   = MONGO_PASSWORD,
    authSource = "admin",
)
mongo_db          = mongo_client[MONGO_DB_NAME]
assets_collection = mongo_db["assets"]

redis_client = redis_lib.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


def role_check(role):
    def decorator(function):
        if not WITH_AUTHENTICATION:
            @wraps(function)
            def unchecked_wrapper(*args, **kwargs):
                return function(*args, **kwargs)
            return unchecked_wrapper

        @jwt_required()
        @wraps(function)
        def wrapper(*args, **kwargs):
            claims = get_jwt()
            if claims.get(ROLES_FIELD) == role:
                return function(*args, **kwargs)
            return {"msg": "Missing Authorization Header"}, 401
        return wrapper
    return decorator


def is_blank_string(value, max_length=256):
    if not isinstance(value, str):
        return True
    if value.strip() == "":
        return True
    if len(value) > max_length:
        return True
    return False


def parse_object_id(value):
    if not isinstance(value, str):
        return None
    try:
        return ObjectId(value)
    except Exception:
        return None


def to_iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{dt.microsecond // 1000:03d}Z"


def parse_iso(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=None)
    except Exception:
        return None


def serialize_asset(document):
    result = {
        "id": str(document["_id"]),
        "name": document["name"],
        "categories": document["categories"],
        "buying_date": to_iso(document["buying_date"]),
        "buying_price": document["buying_price"],
        "info": document.get("info", {}),
    }
    if document.get("selling_price") is not None:
        result["selling_price"] = document["selling_price"]
        result["selling_date"] = to_iso(document["selling_date"])
    return result
