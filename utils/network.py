"""
network.py
----------
JOB OF THIS FILE: a single, shared way to make HTTP GET requests that:
  1. Automatically retries a couple of times on connection failures
     (handles brief hiccups without bothering the user or failing outright)
  2. Clearly tells the caller WHY something failed, so the app can log an
     honest, specific message instead of a vague "something went wrong"

WHY THIS LIVES IN ITS OWN FILE:
coverart.py and lyrics.py both need to download things over the network,
and both can hit the exact same problems (blocked connections, timeouts,
temporary server errors). Instead of writing the same retry logic twice,
we write it once here, and both files import it. If we ever need to change
how retries work (say, add a proxy setting), we change ONE file instead
of several.
"""

import time
import requests


def _request(url: str, timeout: int, max_retries: int):
    """
    Internal helper shared by fetch_bytes() and fetch_json() below.
    Returns a tuple of (response_object_or_None, error_message_or_None).

    A 200 or 404 response is handed back as-is (both are "successful"
    HTTP exchanges - what they mean is for the caller to decide). Anything
    else (connection blocked, timeout, server error) triggers a retry,
    and if all retries are exhausted, we return a clear error message.
    """
    last_error = None

    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(url, timeout=timeout, allow_redirects=True)

            if response.status_code in (200, 404):
                return response, None

            last_error = f"HTTP {response.status_code}"

        except requests.exceptions.SSLError as e:
            last_error = (
                "SSL connection error - often caused by a VPN, firewall, "
                f"or antivirus interfering with the connection. Details: {e}"
            )
        except requests.exceptions.ConnectionError as e:
            last_error = (
                "Connection refused/blocked - this network or region may be "
                f"blocking access to this server. Try a VPN if this persists. Details: {e}"
            )
        except requests.exceptions.Timeout as e:
            last_error = f"Request timed out. Details: {e}"
        except requests.exceptions.RequestException as e:
            last_error = str(e)

        if attempt < max_retries:
            time.sleep(1.5 * attempt)  # brief pause before retrying

    return None, last_error


def fetch_bytes(url: str, timeout: int = 6, max_retries: int = 2) -> tuple:
    """
    Downloads raw bytes (used for images).

    Returns (data, error_message):
      - (bytes, None) -> success
      - (None, None)  -> server clearly said "this doesn't exist" (404)
      - (None, "text")-> a real network problem happened
    """
    response, error = _request(url, timeout, max_retries)

    if response is None:
        return None, error
    if response.status_code == 200:
        return response.content, None
    return None, None  # 404


def fetch_json(url: str, timeout: int = 6, max_retries: int = 2) -> tuple:
    """
    Downloads and parses JSON (used for lyrics.ovh and similar APIs).

    Returns (data, error_message) with the same meaning as fetch_bytes(),
    except `data` is a parsed dict instead of raw bytes.
    """
    response, error = _request(url, timeout, max_retries)

    if response is None:
        return None, error
    if response.status_code == 200:
        try:
            return response.json(), None
        except ValueError:
            return None, "Server returned invalid JSON"
    return None, None  # 404