# PIN hashing and login tokens.

import hashlib
import hmac
import os
import secrets

_tokens = {}      # token -> {"role": ..., "id": ...}


def hash_pin(pin):
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), salt, 200000)
    return "pbkdf2_sha256$200000$%s$%s" % (salt.hex(), digest.hex())


def verify_pin(pin, stored):
    try:
        name, rounds, salt_hex, digest_hex = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt_hex), int(rounds))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except ValueError:
        return False


def new_token(role, user_id):
    token = secrets.token_hex(16)
    _tokens[token] = {"role": role, "id": user_id}
    return token


def get_user(token):
    return _tokens.get(token)


def drop_token(token):
    _tokens.pop(token, None)
