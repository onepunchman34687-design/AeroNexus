"""Shared JSON error envelope, so every route reports failures identically."""

from flask import jsonify


def error_response(message, code, status):
    return jsonify({"success": False, "error": message, "code": code}), status
