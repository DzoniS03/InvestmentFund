import json
import os
import re
import uuid
from datetime import datetime

from flask import Flask
from flask import request
from flask import jsonify
from flask_jwt_extended import JWTManager

import blockchain
from configuration import Configuration
from common import DIRECTOR_ROLE
from common import role_check
from common import parse_object_id
from common import assets_collection
from common import redis_client

application = Flask(__name__)
application.config.from_object(Configuration)

jwt = JWTManager(application)

ETH_ADDRESS_PATTERN = re.compile(r"^0x[0-9a-fA-F]{40}$")


def apply_decision(order, approved):
    if not approved:
        return

    if order["order_type"] == "BUY":
        assets_collection.insert_one({
            "name": order["name"],
            "categories": order["categories"],
            "buying_price": order["buying_price"],
            "buying_date": datetime.utcnow(),
            "info": order["info"],
        })
    else:
        assets_collection.update_one(
            {"_id": parse_object_id(order["id"])},
            {"$set": {
                "selling_price": order["selling_price"],
                "selling_date": datetime.utcnow(),
            }},
        )


def handle_finalized(contract_address, order, approved):
    apply_decision(order, approved)
    redis_client.delete(f"voting:{contract_address}")


@application.route("/pending_orders", methods=["GET"])
@role_check(DIRECTOR_ROLE)
def pending_orders():
    orders = []

    for key in redis_client.scan_iter("order:*"):
        order_uuid = key.split(":", 1)[1]
        order = json.loads(redis_client.get(key))

        entry = {"uuid": order_uuid, "order_type": order["order_type"]}
        if order["order_type"] == "BUY":
            entry["name"] = order["name"]
            entry["categories"] = order["categories"]
            entry["info"] = order["info"]
            entry["buying_price"] = order["buying_price"]
        else:
            entry["id"] = order["id"]
            entry["selling_price"] = order["selling_price"]

        orders.append(entry)

    return jsonify({"orders": orders}), 200


@application.route("/decision", methods=["POST"])
@role_check(DIRECTOR_ROLE)
def decision():
    body = request.json or {}

    order_uuid = body.get("uuid")
    if not isinstance(order_uuid, str) or order_uuid.strip() == "":
        return {"message": "Field uuid is missing."}, 400

    try:
        uuid.UUID(order_uuid)
    except ValueError:
        return {"message": "Invalid uuid."}, 400

    redis_key = f"order:{order_uuid}"
    raw_order = redis_client.get(redis_key)
    if raw_order is None:
        return {"message": "Invalid uuid."}, 400
    order = json.loads(raw_order)

    if not blockchain.BLOCKCHAIN_ENABLED:
        if "approved" not in body:
            return {"message": "Field approved is missing."}, 400

        approved = body.get("approved")
        if not isinstance(approved, bool):
            return {"message": "Invalid decision."}, 400

        apply_decision(order, approved)
        redis_client.delete(redis_key)
        return "", 200

    voters = body.get("voters")
    if not isinstance(voters, list) or len(voters) == 0:
        return {"message": "Field voters is missing."}, 400

    for address in voters:
        if not isinstance(address, str) or not ETH_ADDRESS_PATTERN.match(address):
            return {"message": "Invalid voter address."}, 400

    if len(voters) % 2 == 0:
        return {"message": "Even number of voters."}, 400

    approve_transaction, reject_transaction, contract_address = blockchain.deploy_vote_contract(voters)

    redis_client.delete(redis_key)
    redis_client.set(f"voting:{contract_address}", json.dumps(order))
    blockchain.track_contract(contract_address, order, handle_finalized)

    return {
        "approve_transaction": approve_transaction,
        "reject_transaction": reject_transaction,
    }, 200


@application.route("/report", methods=["GET"])
@role_check(DIRECTOR_ROLE)
def report():
    spent_pipeline = [
        {"$unwind": "$categories"},
        {"$group": {"_id": "$categories", "spent": {"$sum": "$buying_price"}}},
    ]
    earned_pipeline = [
        {"$match": {"selling_price": {"$exists": True}}},
        {"$unwind": "$categories"},
        {"$group": {"_id": "$categories", "earned": {"$sum": "$selling_price"}}},
    ]

    spent_by_category = {row["_id"]: row["spent"] for row in assets_collection.aggregate(spent_pipeline)}
    earned_by_category = {row["_id"]: row["earned"] for row in assets_collection.aggregate(earned_pipeline)}

    categories = set(spent_by_category) | set(earned_by_category)
    statistics = [
        {
            "category": category,
            "spent": spent_by_category.get(category, 0),
            "earned": earned_by_category.get(category, 0),
        }
        for category in categories
    ]
    statistics.sort(key=lambda row: (-row["earned"], row["spent"], row["category"]))

    return jsonify({"statistics": statistics}), 200


def resume_tracked_votes():
    for key in redis_client.scan_iter("voting:*"):
        contract_address = key.split(":", 1)[1]
        order = json.loads(redis_client.get(key))
        blockchain.track_contract(contract_address, order, handle_finalized)


blockchain.init_blockchain()
resume_tracked_votes()
blockchain.start_finalizer_thread()


if __name__ == "__main__":
    HOST = "0.0.0.0" if ("PRODUCTION" in os.environ) else "127.0.0.1"
    application.run(host=HOST, debug=True, port=5002)
