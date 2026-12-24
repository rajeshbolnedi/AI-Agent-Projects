"""A model request failed. The detail is for logs, not for the chat."""

from __future__ import annotations


class ModelCallError(Exception):
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail
