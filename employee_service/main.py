import os
import re
import uuid
import json

from flask import Flask
from flask import request
from flask import jsonify
from flask_jwt_extended import JWTManager

from configuration import Configuration
from common import EMPLOYEE_ROLE
from common import role_check
from common import is_blank_string
from common import parse_object_id
from common import parse_iso
from common import serialize_asset
from common import assets_collection
from common import redis_client

application = Flask(__name__)
application.config.from_object(Configuration)

jwt = JWTManager(application)

ALLOWED_OPERATORS = {"eq", "ne", "gt", "gte", "lt", "lte"}

# function which extracts info_filters field from the request
# and represents it as a single mongo-style condition
def build_info_filter(filter_object):
    if not isinstance(filter_object, dict):
        return None
    field = filter_object.get("field")
    operator = filter_object.get("operator")
    if not isinstance(field, str) or field == "":
        return None
    if operator not in ALLOWED_OPERATORS:
        return None
    return {f"info.{field}": {f"${operator}": filter_object.get("value")}}


@application.route("/search", methods=["POST"])
@role_check(EMPLOYEE_ROLE)
def search():
    body = request.json or {}
    conditions = []

    name = body.get("name")
    if isinstance(name, str) and name != "":
        conditions.append({"name": {"$regex": re.escape(name), "$options": "i"}})

    category = body.get("category")
    if isinstance(category, str) and category != "":
        conditions.append({"categories": category})

    buying_date = parse_iso(body.get("buying_date"))
    if buying_date is not None:
        conditions.append({"buying_date": {"$gte": buying_date}})

    selling_date = parse_iso(body.get("selling_date"))
    if selling_date is not None:
        conditions.append({"selling_date": {"$exists": True, "$lte": selling_date}})

    for filter_object in (body.get("info_filters") or []):
        info_filter = build_info_filter(filter_object)
        if info_filter is not None:
            conditions.append(info_filter)

    if len(conditions) == 0:
        query = {}
    elif len(conditions) == 1:
        query = conditions[0]
    else:
        query = {"$and": conditions}

    documents = assets_collection.find(query)
    return jsonify({"assets": [serialize_asset(document) for document in documents]}), 200


@application.route("/create_buy_order", methods=["POST"])
@role_check(EMPLOYEE_ROLE)
def create_buy_order():
    body = request.json or {}

    if is_blank_string(body.get("name")):
        return {"message": "Field name is missing."}, 400

    categories = body.get("categories")
    if not isinstance(categories, list):
        return {"message": "Field categories is missing."}, 400

    buying_price = body.get("buying_price")
    if buying_price is None:
        return {"message": "Field buying_price is missing."}, 400

    info = body.get("info")
    if not isinstance(info, dict):
        return {"message": "Field info is missing."}, 400

    if len(categories) == 0:
        return {"message": "Categories list is empty."}, 400

    if isinstance(buying_price, bool) or not isinstance(buying_price, (int, float)) or buying_price <= 0:
        return {"message": "Invalid buying price."}, 400

    order = {
        "order_type": "BUY",
        "name": body["name"],
        "categories": categories,
        "buying_price": buying_price,
        "info": info,
    }
    redis_client.set(f"order:{uuid.uuid4()}", json.dumps(order))

    return "", 200


@application.route("/create_sell_order", methods=["POST"])
@role_check(EMPLOYEE_ROLE)
def create_sell_order():
    body = request.json or {}

    asset_id = body.get("id")
    if is_blank_string(asset_id):
        return {"message": "Field id is missing."}, 400

    object_id = parse_object_id(asset_id)
    if object_id is None or assets_collection.find_one({"_id": object_id}) is None:
        return {"message": "Invalid id."}, 400

    selling_price = body.get("selling_price")
    if selling_price is None:
        return {"message": "Field selling_price is missing."}, 400

    if isinstance(selling_price, bool) or not isinstance(selling_price, (int, float)) or selling_price <= 0:
        return {"message": "Invalid selling price."}, 400

    order = {
        "order_type": "SELL",
        "id": asset_id,
        "selling_price": selling_price,
    }
    redis_client.set(f"order:{uuid.uuid4()}", json.dumps(order))

    return "", 200


if __name__ == "__main__":
    HOST = "0.0.0.0" if ("PRODUCTION" in os.environ) else "127.0.0.1"
    application.run(host=HOST, debug=True, port=5001)
