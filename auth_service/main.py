import os
import re

from flask import Flask
from flask import request

from flask_jwt_extended import JWTManager
from flask_jwt_extended import create_access_token
from flask_jwt_extended import jwt_required
from flask_jwt_extended import get_jwt_identity
from flask_jwt_extended import get_jwt

from configuration import Configuration

from models import database
from models import User

application = Flask(__name__)
application.config.from_object(Configuration)

database.init_app(application)

@application.route("/register", methods=["POST"] )
def register():

    ret_message = { "message": "" }
    if not "forename" in request.json or request.json["forename"] == "" or len(request.json["forename"]) > 256:
        ret_message["message"] = "Field forename is missing."
        return ret_message, 400
    if not "surname" in request.json or request.json["surname"] == "" or len(request.json["surname"]) > 256:
        ret_message["message"] = "Field surname is missing."
        return ret_message, 400
    if not "email" in request.json or request.json["email"] == "" or len(request.json["email"]) > 256:
        ret_message["message"] = "Field email is missing."
        return ret_message, 400
    if not "password" in request.json or request.json["password"] == "" or len(request.json["password"]) > 256:
        ret_message["message"] = "Field password is missing."
        return ret_message, 400

    if not re.match(r"[^@]+@[^@]+\.[^@]{2,}", request.json["email"]):
        ret_message["message"] = "Invalid email."
        return ret_message, 400
    if len(request.json["password"]) < 8:
        ret_message["message"] = "Invalid password."
        return ret_message, 400

    new_user = User (
        email    = request.json["email"],
        password = request.json["password"],
        forename = request.json["forename"],
        surname  = request.json["surname"],
        role = "employee"
    )

    database.session.add(new_user)

    try:
        database.session.commit()
    except Exception as e:
        ret_message = { "message": "Email already exists." }
        return ret_message, 400

    return "", 200


jwt = JWTManager(application)

@application.route("/login", methods = ["POST"])
def login():

    ret_message = { "message": "" }
    if not "email" in request.json or request.json["email"] == "" or len(request.json["email"]) > 256:
        ret_message["message"] = "Field email is missing."
        return ret_message, 400
    if not "password" in request.json or request.json["password"] == "" or len(request.json["password"]) > 256:
        ret_message["message"] = "Field password is missing."
        return ret_message, 400

    if not re.match(r"[^@]+@[^@]+\.[^@]{2,}", request.json["email"]):
        ret_message["message"] = "Invalid email."
        return ret_message, 400

    email    = request.json["email"]
    password = request.json["password"]

    user = User.query.filter(User.email == email, User.password == password).first()

    if not user:
        ret_message["message"] = "Invalid credentials."
        return ret_message, 400

    claims = {
        "forename": user.forename,
        "surname": user.surname,
        "role": user.role
    }

    access_token = create_access_token(identity = user.email, additional_claims = claims)
    token_ret = { "accessToken": access_token }

    return token_ret, 200


@application.route("/delete", methods = ["POST"])
@jwt_required()
def delete():

    identity = get_jwt_identity()
    claims = get_jwt()
    role = claims["role"]
    user = User.query.filter(User.email == identity).first()

    if not user:
        ret_msg = { "message": "Unknown user." }
        return ret_msg, 400

    database.session.delete(user)
    database.session.commit()
    return "", 200


if __name__ == "__main__":
    db_created = False
    while not db_created:
        try:
            with application.app_context():
                database.create_all()

                new_director = User(
                    email = "onlymoney@gmail.com",
                    password = "evenmoremoney",
                    forename = "Scrooge",
                    surname = "McDuck",
                    role = "director"
                )

                director = User.query.filter(User.email == "onlymoney@gmail.com").first()
                if director is None:
                    database.session.add(new_director)
                    database.session.commit()

            db_created = True
        except Exception as e:
            pass

    HOST = "0.0.0.0" if ("PRODUCTION" in os.environ) else "127.0.0.1"
    application.run (host = HOST, debug = True, port = 5000)
