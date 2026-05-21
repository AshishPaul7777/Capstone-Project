"""Shared API client — Bearer token on every call."""
from __future__ import annotations

import requests
import streamlit as st

BASE_URL = "http://nginx/api/v1"


class APIClient:
    def _headers(self) -> dict:
        token = st.session_state.get("jwt", "")
        return {
            "Authorization": f"Bearer {token}" if token else "",
            "Content-Type": "application/json",
        }

    def _check_auth(self, resp: requests.Response) -> requests.Response:
        if resp.status_code == 401:
            st.session_state["jwt"] = None
            st.rerun()
        return resp

    def get(self, path: str, **kwargs) -> requests.Response:
        return self._check_auth(
            requests.get(f"{BASE_URL}{path}", headers=self._headers(), timeout=60, **kwargs)
        )

    def post(self, path: str, json: dict | None = None, **kwargs) -> requests.Response:
        return self._check_auth(
            requests.post(
                f"{BASE_URL}{path}", json=json, headers=self._headers(), timeout=120, **kwargs
            )
        )

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self._check_auth(
            requests.delete(f"{BASE_URL}{path}", headers=self._headers(), timeout=30, **kwargs)
        )

    def upload(self, path: str, files: list) -> requests.Response:
        token = st.session_state.get("jwt", "")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        return self._check_auth(
            requests.post(f"{BASE_URL}{path}", files=files, headers=headers, timeout=300)
        )

    def stream(self, path: str, json: dict | None = None) -> requests.Response:
        return requests.post(
            f"{BASE_URL}{path}", json=json, headers=self._headers(), stream=True, timeout=300,
        )


api = APIClient()
