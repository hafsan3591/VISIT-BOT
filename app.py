# -*- coding: utf-8 -*-
"""
HAFSAN ALL-IN-ONE PROFILE VISIT SUITE - PREMIUM TURBO EDITION
=====================================================================
- 9টি অ্যাকাউন্ট আগে তৈরি → JWT টোকেন প্রস্তুত
- ২ মিনিট ফুল ব্লাস্ট (কোনো visit count ইনপুট লাগবে না)
- 0-60s : WARMUP মোড (200/req × 6T) + প্রতি ১০ সেকেন্ডে ১টি নতুন অ্যাকাউন্ট ফিড
- 60-120s: ULTRA SPEED মোড (500/req × 12T)
- ২ মিনিটে যত ভিজিট যায় পাঠাবে
"""

import asyncio
import base64
import hashlib
import hmac
import json
import os
import random
import re
import socket
import ssl
import string
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import aiohttp
import requests
import urllib3
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad

if sys.platform == "win32":
    os.system("")
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
try:
    import urllib3.util.connection as _u3_conn
    _u3_conn.allowed_gai_family = lambda: socket.AF_INET
except Exception:
    pass

# ==================== CONFIG ====================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ACCOUNTS_TXT_FILE = os.path.join(BASE_DIR, "accounts.txt")
ACCOUNTS_JSON_FILE = os.path.join(BASE_DIR, "accounts.json")
DEVICES_FILE = os.path.join(BASE_DIR, "devices.json")
TOKEN_BD_FILE = os.path.join(BASE_DIR, "token_bd.json")
TOKEN_IND_FILE = os.path.join(BASE_DIR, "ind.json")

# === INITIAL ACCOUNT SETUP ===
INITIAL_CREATE_COUNT = 9
INITIAL_CREATE_THREADS = 4

# === TURBO VISIT SETTINGS ===
VISIT_PER_REQUEST_WARM = 200      # প্রথম ১ মিনিট: ২০০/রিকোয়েস্ট
VISIT_PER_REQUEST_ULTRA = 500     # শেষ ১ মিনিট: ৫০০/রিকোয়েস্ট
VISIT_THREADS_WARM = 6            # প্রথম ১ মিনিট: ৬ ওয়ার্কার
VISIT_THREADS_ULTRA = 12          # শেষ ১ মিনিট: ১২ ওয়ার্কার

WARMUP_SECONDS = 60               # প্রথম ৬০ সেকেন্ড
TOTAL_DURATION_SECONDS = 120      # মোট ২ মিনিট
ACCOUNT_FEED_INTERVAL = 10        # প্রতি ১০ সেকেন্ডে ১টি অ্যাকাউন্ট
ACCOUNT_FEED_BATCH = 1            # প্রতি ইন্টারভালে ১টি
BATCH_CONCURRENCY = 500

NAME_PREFIX = "HAFSAN"
PASSWORD_PREFIX = "ARIYAN"
API_BASE = "https://100067.connect.garena.com"
OAUTH_V2_URL = "https://100067.connect.garena.com/api/v2/oauth/guest/token:grant"
OAUTH_V1_URL = "https://100067.connect.garena.com/oauth/guest/token/grant"
CLIENT_ID = 100067
GEN_HKEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
GEN_AKEY = GEN_HKEY.encode("utf-8")

GEN_UVER = "2018.4.12f1"
GEN_UA_UNITY = f"UnityPlayer/{GEN_UVER} (UnityWebRequest/1.0, libcurl/8.5.0-DEV)"
RELEASE_VERSION = "OB56"
CLIENT_VERSION = "1.135.3"
CLIENT_VERSION_CODE = "2019121489"

DEFAULT_MAX_CONCURRENCY = 500
MIN_VALID_BODY_BYTES = 32
REQUEST_TIMEOUT = 12
LOGIN_TIMEOUT = 15

OB56_AES_KEY = base64.b64decode("ND4hP0RNRio0VSs6VCQuNA==")
OB56_AES_IV = base64.b64decode("dHJ1MSplTiF0SUMuYn1qfg==")
OB56_F102 = base64.b64decode("SlIXF1haXwhIUw4XDlgRDRc6XQUIVFxzCRQHahUHUltDa1oBYg==")
OB56_F108 = base64.b64decode(
    "R0dSRQEBAQB0AgAAocAy2pc5/KnUJnWzauLYux62I2Pbnpqs9eMbabukKfGWryqNB/xhMkFxj3thQQn6Otc3907QfYECcZYGq+Sgi5U1tO3ryCDzKnG17GwTaRuV/ybcP8BMe1aWF0O6OYWAzIL+ZTAF9BegWBT02ackpLDIiVTBQcdl3n7kgzz3LbVstlsEFED7yFy5AetqjDkZiWReGCM9QOtIhBHXHNqa8Ce5dG0FqNTq+nN9ud1Kh27ujMtafXaumsPHhqLmAbwOvVBpajSzsODmunS0YIzXOzpROs2p7dwF0j2tdLSEDZnhx6u32IDBUZgGEkumOu2kKlZY5FtzEdWn0OHR4XyVu4PJ8jxtX/oy7yqhMUCEcn//lXBPUZTi95zQLF3VQHox+t5l9TJG1/HyZy662Oy9XO8vVTWPIDB7gGQvK2lLs0u1Gj7r9hX54NyBV/Fa3qT7EYfa6vERQcX0KZvf6/XagC/8qi0sHc2g7Loq8vuVoDqTpgGJUI8dVaPodZ/BLxWJpAvndvlBJQEno6TFDPs8UnIgEYHGFaR5/3OyafTQrUJ+yVef7HFM5Ggh2xKF86psSsCMGNIJ3R22ZcSX8kkm+2P/wpkja8EriwqO7HsC+hvSoNFjtSUgcGqWrtpbcVFErW9DdgrBuOZNVRPE6wp7648fxFrMkqj3zud/7j40EalPuBkhqzR6YShNIDGJlneg7+EaT6QKRuU/89nh4zPeIV7qqxbY8WiFxF8aEc8o1P49CPWNNKCjJrubxDdPxevz+N94FjCwTRBnkTl8JqN/iRrrFyK3LDwheJ8HU9Y9UIsnBdYqS1Zxrvro6QLAQd6gS9v3FSOoW7uzeY4WITMBfUdRZlzR9vOVndXUjXhzVBuMCt5XMelLgXf2sIk="
)
OB56_BAK_F102 = base64.b64decode("QlAWEgBdXgBKVw9EXgcWDkpuDwIPXQ99XA98C1NdbQ8CYg==")
OB56_BAK_F108 = base64.b64decode(
    "R0dSRQEBAQB6AgAAz/iDOlvuWQblSRxjjm+hFKdE4+XhMerIIxCnaIR/uDWKgXSJwZRWJaE0RWjHVOrTb4jyUxO1dJ7sqqo6gfkda/Lvq1euxh9FkmGTPUasCDXxVpBoRdK/Cja8Lcv67NUvOYRR8CepYBA8VpKSlsJ5u0KKL7h31RpFOFPaba4Ipc9xd/+ZC3itz44T5Ow3up1lc/P8uzPyTEVc3wYv7D/5wvkg2+xAvSfxcD2/JYxqM1z8xqHaDqbY8TmMPDDLcWZP2lFbgepXS9Xp0X4PSJOh/Lya0Dl0dq4pxhgda9qu9ROd2mEg8juhVlTtu/m2Vq2Ikt6+jiyhS+YMWe+OAq+FIcP8e2ynK+aaASSZKmFJzjcgMQU6DekR0Laf2rXrMRHnvKQhTscMdw3OAlSWcw3g4GdOOpV0hyWWGTs5mqSseKd7qRSZu57d1Q1bt2t07ZuzT/3frRRcqoxifgmxuYRccaOLxLhVHXBqi8t5BqHbRqjii5MRDmSq/hnGX8oihxs0ehuxJ07zSqPcpaE1OAOZaZcAI1ZZaEcPAhYn+EBi6NaoalJ/1h6L8OX+anaga/M49DaasOvh8ZaNgUztdQTMx/5q+Gux6zouJD7e3DjXK0G0FMOYUA0xMhR7mRxYnNEJax09d3ws+ugHbwROGBLN/GRa9O6sqlfryGNq5TkMUrcgZ1TtVnS5TN8SSHj1ZoLPwQtMnCaVp0r7Y6R7EGrXZojPk2VU2dyjvPINo8X1KELcdEnDLEMju3SHU+tYOTA8SC47JUcatPdcUHNUpHjx8MbKtgHU5jZTxbx1bdXNaH1HsIJb2gtyj67zap22DNLo4t/gAalPxfd3MRfBPKfZfqNXjvOTPObbj1OUZlrr69TqNLfgCXRFGSVdoY4OjBHNPlQ="
)

XOR_KS = bytes([
    0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37, 0x30,
    0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31, 0x37,
    0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30, 0x31,
    0x37, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30,
])
FIELD_22 = bytes.fromhex(
    "4747524501010100620200001052aa0d669c6a368f08338060d2ee0690053af84a41edcd3558556ec10f24f4"
    "6c93ac64ca41a16732c46a2cb071246a79b8929032f9e1b6f4ef331bd53cabf29b09b97349a46e9863c0314e"
    "1a0d80819fef8aabf03876b3d037db354a7ccb5c1bce96411fb3753f6f50e44c69c4ed617fa30efb8ffc0517"
    "ff2f636739be1f304d999cfd6fd48bf69454199794c3dc88f55a4bdbd66534d5a061359cdfd1fb680cd37918"
)

SUP_MAP = {"0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹"}
SIAM_AGENTS = [
    "GarenaMSDK/4.0.42(KB2003 ;Android 13;en;HK;app 2.130.1 2019118332;)",
    "GarenaMSDK/4.0.42(SM-G998B ;Android 14;en;IN;app 2.131.0 2019118527;)",
    "GarenaMSDK/4.0.42(CPH2095 ;Android 12;en;ID;app 2.129.1 2019118142;)",
]
JWT_RE = re.compile(rb"eyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+")

REGION_SERVERS = {
    "IND": "https://clientbp.freefireind.in",
    "BR": "https://client.us.freefiremobile.com",
    "US": "https://client.us.freefiremobile.com",
    "SAC": "https://client.us.freefiremobile.com",
    "NA": "https://client.us.freefiremobile.com",
    "BD": "https://clientbp.ppmainecoonghj.com",
    "SG": "https://clientbp.ppmainecoonghj.com",
    "ID": "https://clientbp.ppmainecoonghj.com",
    "TH": "https://clientbp.ppmainecoonghj.com",
    "VN": "https://clientbp.ppmainecoonghj.com",
    "ME": "https://clientbp.ppmainecoonghj.com",
    "PK": "https://clientbp.ppmainecoonghj.com",
    "EU": "https://clientbp.ppmainecoonghj.com",
    "TW": "https://clientbp.ppmainecoonghj.com",
    "CIS": "https://clientbp.ppmainecoonghj.com",
}
AUTO_LOGIN_BASES = (
    ("https://loginbp.ppmainecoonghj.com", "BD"),
    ("https://loginbp.freefireind.in", "IND"),
    ("https://client.ind.freefiremobile.com", "IND"),
    ("https://loginbp.ggblueshark.com", "SG"),
    ("https://loginbp.us.freefiremobile.com", "BR"),
)
CLUSTER_SERVERS = (
    "https://clientbp.ppmainecoonghj.com",
    "https://clientbp.freefireind.in",
    "https://clientbp.ggblueshark.com",
    "https://client.us.freefiremobile.com",
)

_VERCFG_SIGN_CACHE = {}
_WIN_LOGIN_BASE = {}
_WIN_VARIANT = "OB56_EXACT"
_PRINT_LOCK = threading.Lock()
_FILE_LOCK = threading.Lock()


# ==================== PREMIUM NEON UI ====================
class UI:
    R = "\033[0m"
    B = "\033[1m"
    DIM = "\033[38;5;242m"
    CYAN = "\033[38;5;51m"
    BLUE = "\033[38;5;39m"
    PINK = "\033[38;5;205m"
    VIOLET = "\033[38;5;141m"
    LIME = "\033[38;5;48m"
    GOLD = "\033[38;5;220m"
    RED = "\033[38;5;196m"
    ICE = "\033[38;5;255m"
    ORANGE = "\033[38;5;208m"
    TEAL = "\033[38;5;80m"
    MAGENTA = "\033[38;5;198m"


_ANSI_RE = re.compile(r"\033\[[0-9;]*m")


def _vis_len(s: str) -> int:
    return len(_ANSI_RE.sub("", str(s)))


def clear_screen():
    os.system("clear" if os.name == "posix" else "cls")


def draw_banner():
    U = UI
    clear_screen()
    print(f"""{U.CYAN}{U.B}
  ╔══════════════════════════════════════════════════════════════════════╗
  ║  {U.PINK}██╗  ██╗ █████╗ ███████╗███████╗ █████╗ ███╗   ██╗{U.CYAN}                ║
  ║  {U.VIOLET}██║  ██║██╔══██╗██╔════╝██╔════╝██╔══██╗████╗  ██║{U.CYAN}                ║
  ║  {U.MAGENTA}███████║███████║█████╗  ███████╗███████║██╔██╗ ██║{U.CYAN}                ║
  ║  {U.BLUE}██╔══██║██╔══██║██╔══╝  ╚════██║██╔══██║██║╚██╗██║{U.CYAN}                ║
  ║  {U.LIME}██║  ██║██║  ██║██║     ███████║██║  ██║██║ ╚████║{U.CYAN}                ║
  ║  {U.GOLD}╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚══════╝╚═╝  ╚═╝╚═╝  ╚═══╝{U.CYAN}                ║
  ║                                                                      ║
  ║  {U.GOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{U.CYAN}  ║
  ║  {U.GOLD}⚡ PREMIUM TURBO VISIT ENGINE{U.CYAN}  │  {U.LIME}2-MIN FULL BLAST{U.CYAN}     ║
  ║  {U.TEAL}├─ 9 Seed Accounts → Auto Token Build{U.CYAN}                     ║
  ║  {U.TEAL}├─ 0-60s  : WARMUP 200/req × 6T + 10s Live Feed{U.CYAN}          ║
  ║  {U.TEAL}└─ 60-120s: ULTRA SPEED 500/req × 12T{U.CYAN}                     ║
  ║  {U.GOLD}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{U.CYAN}  ║
  ╚══════════════════════════════════════════════════════════════════════╝{UI.R}""")


def draw_box(title: str, lines: list, border_color: str = UI.VIOLET, width: int = 70):
    U = UI
    top_title = f" {title} "
    dash_n = max(1, width - 3 - _vis_len(top_title))
    print(f"  {border_color}╭─[{U.B}{U.ICE}{top_title}{UI.R}{border_color}]{'─' * dash_n}╮{UI.R}")
    for ln in lines:
        pad_n = max(0, width - 3 - _vis_len(ln))
        print(f"  {border_color}│{UI.R} {ln}{' ' * pad_n} {border_color}│{UI.R}")
    print(f"  {border_color}╰{'─' * (width - 1)}╯{UI.R}")


def log_ok(msg: str):
    with _PRINT_LOCK:
        print(f"  {UI.LIME}✔{UI.R} {UI.ICE}{msg}{UI.R}", flush=True)


def log_err(msg: str):
    with _PRINT_LOCK:
        print(f"  {UI.RED}✘{UI.R} {UI.RED}{msg}{UI.R}", flush=True)


def log_info(msg: str):
    with _PRINT_LOCK:
        print(f"  {UI.CYAN}◈{UI.R} {UI.ICE}{msg}{UI.R}", flush=True)


def log_warn(msg: str):
    with _PRINT_LOCK:
        print(f"  {UI.GOLD}⚠{UI.R} {UI.GOLD}{msg}{UI.R}", flush=True)


def ask_input(prompt: str, default: str = "") -> str:
    try:
        v = input(f"  {UI.CYAN}╰─▶{UI.R} {UI.ICE}{prompt}{UI.R}").strip()
        return v if v else default
    except EOFError:
        return default


# ==================== UTILS (PROTOBUF & AES) ====================
def deterministic_uuid(seed):
    h = hashlib.sha256(str(seed).encode("utf-8")).hexdigest()
    return f"{h[:8]}-{h[8:12]}-4{h[13:16]}-a{h[17:20]}-{h[20:32]}"


def deterministic_ip(seed, region="BD"):
    h = hashlib.sha256(f"ip:{region}:{seed}".encode("utf-8")).digest()
    if str(region).upper() in ("IND", "IN"):
        pairs = [(27, 56), (49, 36), (106, 200), (157, 48), (223, 178)]
    else:
        pairs = [(103, 108), (103, 230), (27, 147), (118, 179), (103, 145)]
    a, b = pairs[h[0] % len(pairs)]
    return f"{a}.{b}.{1 + (h[1] % 253)}.{2 + (h[2] % 251)}"


def encode_varint(value):
    n = int(value) & 0xFFFFFFFFFFFFFFFF
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            break
    return bytes(out)


def create_proto_field(field_num, value):
    if value is None:
        return b""
    if isinstance(value, bool):
        return encode_varint((field_num << 3) | 0) + encode_varint(1 if value else 0)
    if isinstance(value, int):
        return encode_varint((field_num << 3) | 0) + encode_varint(value)
    if isinstance(value, (str, bytes)):
        ev = value.encode("utf-8") if isinstance(value, str) else value
        return encode_varint((field_num << 3) | 2) + encode_varint(len(ev)) + ev
    if isinstance(value, dict):
        nested = build_proto(value)
        return encode_varint((field_num << 3) | 2) + encode_varint(len(nested)) + nested
    return b""


def build_proto(fields):
    return b"".join(create_proto_field(k, fields[k]) for k in sorted(int(x) for x in fields))


def aes_encrypt_ob56(raw_bytes):
    return AES.new(OB56_AES_KEY, AES.MODE_CBC, OB56_AES_IV).encrypt(pad(raw_bytes, AES.block_size))


def aes_decrypt_ob56(raw_bytes):
    if not raw_bytes or len(raw_bytes) < 16 or len(raw_bytes) % 16 != 0:
        return None
    try:
        return unpad(AES.new(OB56_AES_KEY, AES.MODE_CBC, OB56_AES_IV).decrypt(raw_bytes), AES.block_size)
    except Exception:
        return None


def create_encrypted_uid_payload(uid):
    raw_proto = b"\x08" + encode_varint(int(uid)) + b"\x10\x07"
    return aes_encrypt_ob56(raw_proto)


def read_varint(buf, pos):
    val = 0
    shift = 0
    n = len(buf)
    while pos < n:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7
        if shift > 63:
            return None, pos
    return None, pos


def decode_proto_tree(buf, depth=0):
    if not buf or depth > 14:
        return None, 0
    out = {}
    pos = 0
    n = len(buf)
    while pos < n:
        key, pos = read_varint(buf, pos)
        if key is None or key == 0:
            return None, 0
        fn = key >> 3
        wt = key & 7
        if fn == 0:
            return None, 0
        if wt == 0:
            v, pos = read_varint(buf, pos)
            if v is None:
                return None, 0
            val = v
        elif wt == 1:
            if pos + 8 > n:
                return None, 0
            val = int.from_bytes(buf[pos:pos + 8], "little")
            pos += 8
        elif wt == 2:
            ln, pos = read_varint(buf, pos)
            if ln is None or ln < 0 or pos + ln > n:
                return None, 0
            raw = buf[pos:pos + ln]
            pos += ln
            if not raw:
                val = ""
            else:
                nested, consumed = decode_proto_tree(raw, depth + 1)
                if nested is not None and consumed == len(raw):
                    val = nested
                else:
                    try:
                        s = raw.decode("utf-8")
                        val = s if "\ufffd" not in s else raw.hex()
                    except UnicodeDecodeError:
                        val = raw.hex()
        elif wt == 5:
            if pos + 4 > n:
                return None, 0
            val = int.from_bytes(buf[pos:pos + 4], "little")
            pos += 4
        else:
            return None, 0
        out[fn] = val
    return (out, pos) if pos == n else (None, 0)


def decode_proto_loose(buf):
    out = {}
    pos = 0
    n = len(buf)
    while pos < n:
        key, pos = read_varint(buf, pos)
        if key is None or key == 0:
            break
        fn = key >> 3
        wt = key & 7
        if fn == 0:
            break
        if wt == 0:
            v, pos = read_varint(buf, pos)
            if v is None:
                break
            out[fn] = v
        elif wt == 2:
            ln, pos = read_varint(buf, pos)
            if ln is None or ln < 0 or pos + ln > n:
                break
            raw = buf[pos:pos + ln]
            pos += ln
            try:
                s = raw.decode("utf-8")
                out[fn] = s if "\ufffd" not in s else raw.hex()
            except UnicodeDecodeError:
                out[fn] = raw.hex()
        elif wt == 5:
            pos += 4
        elif wt == 1:
            pos += 8
        else:
            break
    return out


def parse_proto_response(raw):
    if not raw:
        return {}
    candidates = [raw]
    dec = aes_decrypt_ob56(raw)
    if dec:
        candidates.insert(0, dec)
    for buf in candidates:
        for off in (0, 64, 48, 32, 80, 16, 8):
            if off >= len(buf):
                continue
            tree, consumed = decode_proto_tree(buf[off:])
            if tree is not None and consumed == len(buf) - off and tree:
                return tree
    for buf in candidates:
        for off in (0, 64, 48, 32, 80, 16, 8):
            if off >= len(buf):
                continue
            loose = decode_proto_loose(buf[off:])
            if loose and (8 in loose or 1 in loose or len(loose) >= 3):
                return loose
    return {}


def decode_jwt_payload(token):
    try:
        parts = str(token).split(".")
        if len(parts) != 3:
            return {}
        payload_b64 = parts[1] + "=" * (-len(parts[1]) % 4)
        return json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
    except Exception:
        return {}


def is_jwt_valid(token, buffer_sec=120):
    payload = decode_jwt_payload(token)
    if not payload:
        return False
    exp = payload.get("exp")
    if exp is None:
        return True
    try:
        return float(exp) > (time.time() + buffer_sec)
    except Exception:
        return False


def get_server_url(region, custom_url=None):
    if custom_url:
        s = str(custom_url).strip()
        if s:
            return (s if s.startswith("http") else f"https://{s}").rstrip("/")
    return REGION_SERVERS.get(str(region).upper(), "https://clientbp.ppmainecoonghj.com")


def _is_ind_server(url):
    u = str(url or "").lower()
    return ("freefireind" in u) or (".ind." in u) or ("clientind" in u)


def extract_major_login_result(response_bytes, fallback_region="BD"):
    tree = parse_proto_response(response_bytes)
    jwt_token = tree.get(8) if isinstance(tree.get(8), str) else ""
    if not jwt_token and response_bytes:
        m = JWT_RE.search(response_bytes)
        if m:
            jwt_token = m.group(0).decode("utf-8", errors="ignore")
    if not jwt_token:
        return None

    server_url = ""
    raw_srv = tree.get(10)
    if isinstance(raw_srv, str) and raw_srv.strip():
        s = raw_srv.strip()
        server_url = (s if s.startswith("http") else f"https://{s}").rstrip("/")

    if not server_url:
        for val in tree.values():
            if isinstance(val, str) and (val.strip().startswith(("https://", "http://"))) and "client" in val:
                server_url = val.strip().rstrip("/")
                break

    jwt_meta = decode_jwt_payload(jwt_token)
    lock_reg = str(jwt_meta.get("lock_region") or "").upper().strip()
    jwt_reg = str(jwt_meta.get("region") or "").upper().strip()
    noti_reg = str(jwt_meta.get("noti_region") or "").upper().strip()
    fb_reg = str(fallback_region or "").upper().strip()

    region = ""
    if _is_ind_server(server_url):
        region = "IND"
    elif lock_reg in REGION_SERVERS or lock_reg == "IN":
        region = "IND" if lock_reg == "IN" else lock_reg
    elif jwt_reg in REGION_SERVERS or jwt_reg == "IN":
        region = "IND" if jwt_reg == "IN" else jwt_reg

    if not region:
        for fn in (2, 3, 12, 13):
            val = tree.get(fn)
            if isinstance(val, str):
                cand = val.strip().upper()
                if cand in REGION_SERVERS or cand == "IN":
                    region = "IND" if cand == "IN" else cand
                    break

    if not region and (fb_reg in REGION_SERVERS or fb_reg == "IN"):
        region = "IND" if fb_reg == "IN" else fb_reg
    if not region and (noti_reg in REGION_SERVERS or noti_reg == "IN"):
        region = "IND" if noti_reg == "IN" else noti_reg
    if not region:
        region = "BD"

    if not server_url:
        server_url = REGION_SERVERS.get(region, "https://clientbp.ppmainecoonghj.com")

    return {"token": jwt_token, "server_url": server_url, "region": region, "lock_region": lock_reg}


def extract_profile_info(response_bytes):
    try:
        tree = parse_proto_response(response_bytes)
        basic = tree.get(1)
        if not isinstance(basic, dict):
            return None
        uid_val = int(basic.get(1, 0)) if isinstance(basic.get(1), int) else 0
        nickname = basic.get(3, "") if isinstance(basic.get(3), str) else ""
        region = basic.get(5, "").upper() if isinstance(basic.get(5), str) else ""
        level = int(basic.get(6, 0)) if isinstance(basic.get(6), int) else 0
        likes = int(basic.get(21, 0)) if isinstance(basic.get(21), int) else 0
        if uid_val == 0 and not nickname:
            return None
        return {"uid": uid_val, "nickname": nickname, "region": region, "level": level, "likes": likes}
    except Exception:
        return None


def build_ob56_login_fields(
    dev_uuid, stable_ip, reg_upper, sync_str, open_id, access_token,
    ver=CLIENT_VERSION, ver_code=CLIENT_VERSION_CODE, variant="OB56_EXACT", vercfg_sign="", model="samsung SM-S908E"
):
    is_ind = str(reg_upper).upper() in ("IND", "IN")
    if is_ind:
        lib_path = "/data/app/~~OlJmIW-Yzl-44x2WnJP4Nw==/com.garena.game.ffi-_eDk_pQQMiFk1YUeqwJBvQ==/lib/arm64"
        apk_path = "dd9d4c174e0472d34b7fd34bd5924bc9|/data/app/~~OlJmIW-Yzl-44x2WnJP4Nw==/com.garena.game.ffi-_eDk_pQQMiFk1YUeqwJBvQ==/base.apk"
        hotfix_106 = "https://dl-tata.freefireind.in/live/ABHotUpdates/|https://core-tata.freefireind.in/live/ABHotUpdates/|dff941d41e6e3a9e76f05ed71fdc8d87"
    else:
        lib_path = "/data/app/com.dts.freefireth-luEmAzOfnaLrcevaINXDzw==/lib/arm64"
        apk_path = "2005116b63d621a3d42d55a46afff998|/data/app/com.dts.freefireth-luEmAzOfnaLrcevaINXDzw==/base.apk"
        hotfix_106 = "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|6a424c8e961f5b2ca2bb70259b5a2685"

    if variant == "OB56_BAK":
        sign107 = vercfg_sign if vercfg_sign else "1.108e74e66cea27d2"
        return {
            3: sync_str, 4: "free fire", 5: 1, 7: ver or CLIENT_VERSION,
            8: "Android OS 13 / API-33 (TP1A.220624.014)", 9: "Handheld", 10: "WIFI", 11: "WIFI",
            12: 1610, 13: 720, 14: "272", 15: "ARM64 FP ASIMD AES | 5606 | 8", 16: 7659,
            17: "Adreno (TM) 610", 18: "OpenGL ES 3.2 V@0615.98 (GIT@0c393b63cf, I94e2bd5684, 1746191168) (Date:05/02/25)",
            19: f"Google|{dev_uuid}", 20: stable_ip, 21: "en", 22: open_id, 23: "4", 24: "Handheld", 25: model,
            26: "IND" if is_ind else str(reg_upper).upper(), 29: access_token, 30: 1, 41: "WIFI", 42: "WIFI",
            57: "7428b253defc164018c604a1ebbfebdf", 60: 105308, 61: 71075, 62: 2425, 64: 71203, 65: 105308,
            66: 71203, 67: 105308, 73: 2,
            74: lib_path if is_ind else "/data/app/com.dts.freefireth-IvlePL3CBy1rVOMJGfd-wA==/lib/arm64",
            76: 1,
            77: apk_path if is_ind else "2005116b63d621a3d42d55a46afff998|/data/app/com.dts.freefireth-IvlePL3CBy1rVOMJGfd-wA==/base.apk",
            78: 3, 79: 2, 81: "64", 83: ver_code, 85: 3, 86: "OpenGLES2", 87: 4095, 88: 4, 92: 10123, 93: "android",
            94: "KqsHT60SZJ2vbUIUIKXlL1vAhOPCowY+c96F3FQ1xVV6FLAULrqvG8rcurMU2tygUYH9ae+rcUYyH9rNoJ/pdHo7KP0=",
            95: 21111207, 96: '{"cur_rate":null,"support_etc2":false}', 97: 1, 99: "4", 100: "4",
            102: OB56_BAK_F102, 104: 49863, 105: 1,
            106: hotfix_106 if is_ind else "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|ac2c27398b1d5d95a4b6b6e04fa94066",
            107: sign107, 108: OB56_BAK_F108,
        }

    sign107 = vercfg_sign if (vercfg_sign and variant == "OB56_LIVE") else "1.d730388340c30660"
    return {
        3: sync_str, 4: "free fire", 5: 1, 7: ver or CLIENT_VERSION,
        8: "Android OS 9 / API-28 (TP1A.220624.014/S908EXXS2BWA2)", 9: "Handheld", 10: "AT&T", 11: "WIFI",
        12: 1280, 13: 720, 14: "240", 15: "ARMv7 VFPv3 NEON | 2000 | 2", 16: 2998,
        17: "Adreno (TM) 540", 18: "OpenGL ES 3.2 (4.5.0 NVIDIA 560.94)",
        19: f"Google|{dev_uuid}", 20: stable_ip, 21: "en", 22: open_id, 23: "4", 24: "Handheld",
        25: "samsung SM-S908E", 26: "IND" if is_ind else str(reg_upper).upper(),
        29: access_token, 30: 1, 41: "AT&T", 42: "WIFI",
        57: "7428b253defc164018c604a1ebbfebdf", 60: 128886, 61: 113791, 62: 7998, 63: 5785,
        64: 120361, 65: 128886, 66: 120361, 67: 128886, 73: 1, 74: lib_path, 76: 1, 77: apk_path,
        78: 3, 79: 2, 81: "64", 83: ver_code, 85: 3, 86: "OpenGLES2", 87: 4095, 88: 4, 92: 9622, 93: "android",
        94: "KqsHT1hO1xhyQE4gOz5eq2jezkBXoumfV0v2eLvK19diMOQRnISUlcWJWKey66B09v/TlkvzDswFhx5cm+ApsbUHZxg=",
        95: 61111207, 96: '{"cur_rate":null,"support_etc2":false}', 97: 1, 98: 1, 99: "4", 100: "4",
        102: OB56_F102, 104: 66549, 105: 1, 106: hotfix_106, 107: sign107, 108: OB56_F108,
    }


def create_encrypted_major_login_payload(
    open_id, access_token, dev_uuid, stable_ip, region="BD", variant="OB56_EXACT", vercfg_sign="", sync_ts=None
):
    ts = int(sync_ts if sync_ts is not None else datetime.now(timezone.utc).timestamp())
    sync_str = datetime.fromtimestamp(ts + 21600, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    fields = build_ob56_login_fields(
        dev_uuid=dev_uuid, stable_ip=stable_ip, reg_upper=region, sync_str=sync_str,
        open_id=open_id, access_token=access_token, variant=variant, vercfg_sign=vercfg_sign,
    )
    return aes_encrypt_ob56(build_proto(fields)), ts


# ==================== ACCOUNT CREATOR ====================
def make_name() -> str:
    digits = "".join(random.choices(string.digits, k=6))
    return NAME_PREFIX + "".join(SUP_MAP[d] for d in digits)


def make_password(region: str) -> str:
    pool = string.ascii_uppercase + string.digits
    return f"{PASSWORD_PREFIX}{region}_{''.join(random.choices(pool, k=5))}_{''.join(random.choices(pool, k=5))}"


def sign_hmac(payload: str) -> str:
    return hmac.new(GEN_AKEY, payload.encode(), hashlib.sha256).hexdigest()


def create_one_account(region: str, lang: str, idx: int = 0):
    s = requests.Session()
    s.verify = False
    agent = random.choice(SIAM_AGENTS)
    password = make_password(region)
    try:
        reg_body = json.dumps({"app_id": 100067, "client_type": 2, "password": password, "source": 2}, separators=(",", ":"))
        rh = {
            "User-Agent": agent, "Accept": "application/json",
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Signature {sign_hmac(reg_body)}",
        }
        r = s.post(f"{API_BASE}/api/v2/oauth/guest:register", data=reg_body, headers=rh, timeout=15)
        if r.status_code != 200:
            return None
        d = r.json()
        if d.get("code") != 0 or "uid" not in d.get("data", {}):
            return None
        uid = str(d["data"]["uid"])

        form = {
            "uid": uid, "password": password, "response_type": "token",
            "client_type": "2", "client_secret": GEN_HKEY, "client_id": "100067",
        }
        r2 = s.post(f"{API_BASE}/oauth/guest/token/grant", data=form, headers={"User-Agent": agent}, timeout=15)
        if r2.status_code != 200:
            return None
        d2 = r2.json()
        open_id = str(d2.get("open_id") or "")
        access_token = str(d2.get("access_token") or "")
        if not open_id or not access_token:
            return None

        name = make_name()
        try:
            ob = open_id.encode("utf-8")
            f14 = bytes([ob[i] ^ XOR_KS[i % 32] for i in range(len(ob))])
            proto = build_proto({
                1: name, 2: access_token, 3: open_id, 5: 102000007,
                6: 4, 7: 1, 13: 1, 14: f14, 15: lang, 16: 1, 22: FIELD_22,
            })
            mh = {
                "Host": "loginbp.ppmainecoonghj.com",
                "User-Agent": GEN_UA_UNITY,
                "Content-Type": "application/octet-stream",
                "Authorization": f"Bearer {access_token}",
                "ReleaseVersion": RELEASE_VERSION,
                "X-GA": "v1 1",
                "X-GA-SV": str(int(time.time())),
                "X-Unity-Version": GEN_UVER,
            }
            s.post("https://loginbp.ppmainecoonghj.com/MajorRegister", headers=mh, data=aes_encrypt_ob56(proto), timeout=15)
        except Exception:
            pass

        return {
            "uid": uid, "password": password, "name": name,
            "region": region, "open_id": open_id, "access_token": access_token,
            "preferred_region": region,
        }
    except Exception:
        return None
    finally:
        try:
            s.close()
        except Exception:
            pass


def create_accounts_parallel(target_count: int, region: str, threads: int) -> list:
    lang = "hi" if str(region).upper() == "IND" else "bn"
    created = []
    c_lock = threading.Lock()
    stop_ev = threading.Event()
    reg_gate_lock = threading.Lock()
    last_reg_t = [0.0]

    def _worker(tid: int):
        time.sleep(tid * 0.25)
        while not stop_ev.is_set():
            with c_lock:
                if len(created) >= target_count:
                    stop_ev.set()
                    return
                idx = len(created) + 1

            with reg_gate_lock:
                now = time.time()
                wait = (last_reg_t[0] + 0.5) - now
                if wait > 0:
                    time.sleep(wait)
                last_reg_t[0] = time.time()

            acc = create_one_account(region, lang, idx)
            if acc:
                with c_lock:
                    if len(created) >= target_count:
                        stop_ev.set()
                        return
                    created.append(acc)
                    n = len(created)
                    bar_w = 24
                    fill = int(bar_w * n / target_count)
                    bar = f"{UI.LIME}{'█' * fill}{UI.DIM}{'░' * (bar_w - fill)}{UI.R}"
                    print(
                        f"  {UI.LIME}[✔ {n}/{target_count}]{UI.R} {bar}  "
                        f"{UI.ICE}{acc['name']}{UI.R}  {UI.DIM}|{UI.R}  {UI.CYAN}UID:{acc['uid']}{UI.R}  "
                        f"{UI.DIM}[T{tid+1}]{UI.R}",
                        flush=True,
                    )
                    if n >= target_count:
                        stop_ev.set()
                        return
            else:
                time.sleep(random.uniform(0.8, 1.5))

    workers = [threading.Thread(target=_worker, args=(i,), daemon=True) for i in range(threads)]
    for w in workers:
        w.start()
    for w in workers:
        w.join()

    if created:
        with _FILE_LOCK:
            existing = set()
            if os.path.exists(ACCOUNTS_TXT_FILE):
                try:
                    with open(ACCOUNTS_TXT_FILE, "r", encoding="utf-8") as f:
                        for ln in f:
                            if ":" in ln:
                                existing.add(ln.strip().split(":", 1)[0].strip())
                except Exception:
                    pass
            with open(ACCOUNTS_TXT_FILE, "a", encoding="utf-8") as f:
                for a in created:
                    if a["uid"] not in existing:
                        f.write(f"{a['uid']}:{a['password']}\n")
                        existing.add(a["uid"])

    return created


# ==================== TOKEN MANAGER ====================
def _write_json_atomic(path, data):
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def _read_token_file(path, default_region="BD"):
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return []
    items = raw.get("tokens", []) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return []
    out, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        tok = str(item.get("token") or item.get("jwt") or item.get("jwt_token") or "").strip()
        if not tok or tok in seen or not is_jwt_valid(tok):
            continue
        seen.add(tok)
        reg = str(item.get("region") or default_region).upper()
        out.append({
            "uid": str(item.get("uid") or "").strip(),
            "token": tok,
            "region": reg,
            "server_url": get_server_url(reg, item.get("server_url")),
            "updated_at": int(item.get("updated_at") or 0),
        })
    return out


def load_saved_tokens():
    return (
        _read_token_file(TOKEN_BD_FILE, "BD"),
        _read_token_file(TOKEN_IND_FILE, "IND"),
    )


def save_region_token_files(bd_tokens, ind_tokens):
    _write_json_atomic(TOKEN_BD_FILE, bd_tokens)
    _write_json_atomic(TOKEN_IND_FILE, ind_tokens)


async def fetch_vercfg_sign(session, region="BD"):
    reg = str(region or "BD").upper()
    if reg in _VERCFG_SIGN_CACHE:
        return _VERCFG_SIGN_CACHE[reg]
    url = (
        f"https://version.ggwhitehawk.com/live/ver.php?version={CLIENT_VERSION}"
        f"&lang=en&device=android&channel=android&appstore=googleplay"
        f"&region={reg}&whitelist_version=1.3.0&whitelist_sp_version=1.0.0"
    )
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=6)) as resp:
            if resp.status == 200:
                d = await resp.json(content_type=None)
                sign = str(d.get("vercfg_sign") or "")
                _VERCFG_SIGN_CACHE[reg] = sign
                return sign
    except Exception:
        pass
    _VERCFG_SIGN_CACHE[reg] = ""
    return ""


async def fetch_guest_oauth(session, uid, password, dev_uuid):
    device_id = f"02-{dev_uuid}"
    ua_v2 = f"GarenaMSDK/4.0.44(samsung SM-A525F;Android 13;en;BD;app {CLIENT_VERSION} {CLIENT_VERSION_CODE};)"
    payload_dict = {
        "client_id": CLIENT_ID, "client_secret": GEN_HKEY, "client_type": 2,
        "device_id": device_id, "password": password, "response_type": "token",
        "uid": int(uid) if str(uid).isdigit() else uid,
    }
    raw_body = json.dumps(payload_dict, separators=(",", ":"))
    sig = hmac.new(GEN_AKEY, raw_body.encode("utf-8"), hashlib.sha256).hexdigest()
    headers_v2 = {
        "User-Agent": ua_v2, "Authorization": f"Signature {sig}",
        "Accept": "application/json", "Accept-Encoding": "gzip",
        "Connection": "Keep-Alive", "Content-Type": "application/json; charset=utf-8",
        "Host": "100067.connect.garena.com",
    }
    try:
        async with session.post(OAUTH_V2_URL, data=raw_body.encode("utf-8"), headers=headers_v2) as resp:
            data = await resp.json(content_type=None)
            tok_data = data.get("data") if isinstance(data.get("data"), dict) else data
            if resp.status == 200 and tok_data.get("access_token") and tok_data.get("open_id"):
                return {"access_token": tok_data["access_token"], "open_id": tok_data["open_id"]}
    except Exception:
        pass

    headers_v1 = {
        "User-Agent": "GarenaMSDK/4.0.19P8(ASUS_Z01QD ;Android 12;en;US;)",
        "Content-Type": "application/x-www-form-urlencoded",
        "Connection": "Keep-Alive", "Accept-Encoding": "gzip",
    }
    form_data = {
        "uid": str(uid), "password": password, "response_type": "token",
        "client_type": "2", "client_secret": GEN_HKEY, "client_id": str(CLIENT_ID),
    }
    try:
        async with session.post(OAUTH_V1_URL, data=form_data, headers=headers_v1) as resp:
            if resp.status == 200:
                payload = await resp.json(content_type=None)
                if payload.get("access_token") and payload.get("open_id"):
                    return {"access_token": payload["access_token"], "open_id": payload["open_id"]}
    except Exception:
        pass
    return None


async def fetch_major_login_auto(session, oauth_data, dev_uuid, stable_ip, preferred_region="BD"):
    global _WIN_VARIANT
    pref = str(preferred_region or "BD").upper()
    bases = list(AUTO_LOGIN_BASES)
    if pref in ("IND", "IN"):
        bases.sort(key=lambda pair: 0 if pair[1] == "IND" else 1)
    elif pref in _WIN_LOGIN_BASE:
        win_base = _WIN_LOGIN_BASE[pref]
        bases.sort(key=lambda pair: 0 if pair[0] == win_base else 1)

    variants = ["OB56_EXACT", "OB56_LIVE", "OB56_BAK"]
    if _WIN_VARIANT in variants:
        variants.sort(key=lambda v: 0 if v == _WIN_VARIANT else 1)

    for login_base, reg_guess in bases:
        vercfg_sign = _VERCFG_SIGN_CACHE.get(reg_guess, "")
        login_host = re.sub(r"^https?://", "", login_base).split("/")[0]
        for variant in variants:
            if variant == "OB56_LIVE" and not vercfg_sign:
                continue
            body, sync_ts = create_encrypted_major_login_payload(
                open_id=oauth_data["open_id"], access_token=oauth_data["access_token"],
                dev_uuid=dev_uuid, stable_ip=stable_ip, region=reg_guess,
                variant=variant, vercfg_sign=vercfg_sign,
            )
            hdrs = {
                "Accept": "*/*", "Accept-Encoding": "deflate, gzip", "Authorization": "Bearer",
                "Content-Type": "application/x-www-form-urlencoded", "Host": login_host,
                "ReleaseVersion": RELEASE_VERSION, "User-Agent": GEN_UA_UNITY,
                "X-GA": "v1 1", "X-GA-SV": str(sync_ts), "X-Unity-Version": GEN_UVER,
            }
            try:
                async with session.post(f"{login_base}/MajorLogin", data=body, headers=hdrs) as resp:
                    raw = await resp.read()
                    if resp.status == 200 and raw:
                        result = extract_major_login_result(raw, fallback_region=reg_guess)
                        if result:
                            if pref and result.get("lock_region") not in (pref, "IN" if pref == "IND" else pref):
                                try:
                                    cr_hdrs = dict(hdrs)
                                    cr_hdrs["Authorization"] = f"Bearer {result['token']}"
                                    cr_body = aes_encrypt_ob56(build_proto({1: pref}))
                                    async with session.post(f"{login_base}/ChooseRegion", data=cr_body, headers=cr_hdrs) as cr:
                                        if cr.status == 200:
                                            await asyncio.sleep(0.2)
                                            async with session.post(f"{login_base}/MajorLogin", data=body, headers=hdrs) as r2:
                                                raw2 = await r2.read()
                                                if r2.status == 200 and raw2:
                                                    res2 = extract_major_login_result(raw2, fallback_region=pref)
                                                    if res2:
                                                        result = res2
                                except Exception:
                                    pass
                            _WIN_LOGIN_BASE[pref] = login_base
                            _WIN_VARIANT = variant
                            return result
                    elif resp.status == 404:
                        break
            except Exception:
                break
    return None


async def build_tokens_for_accounts(accounts: list, concurrency: int = 9) -> list:
    ssl_ctx = ssl.create_default_context()
    ssl_ctx.check_hostname = False
    ssl_ctx.verify_mode = ssl.CERT_NONE
    connector = aiohttp.TCPConnector(family=socket.AF_INET, limit=32, ssl=ssl_ctx)
    timeout = aiohttp.ClientTimeout(total=LOGIN_TIMEOUT, connect=5)
    sem = asyncio.Semaphore(concurrency)

    results = []

    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        await asyncio.gather(
            fetch_vercfg_sign(session, "BD"),
            fetch_vercfg_sign(session, "IND"),
            return_exceptions=True,
        )

        async def _one(acc):
            uid = str(acc["uid"])
            pref = str(acc.get("preferred_region") or acc.get("region") or "BD").upper()
            dev_uuid = deterministic_uuid(f"visit:{uid}")
            stable_ip = deterministic_ip(uid, pref)
            async with sem:
                oauth = None
                if acc.get("access_token") and acc.get("open_id"):
                    oauth = {"access_token": acc["access_token"], "open_id": acc["open_id"]}
                else:
                    oauth = await fetch_guest_oauth(session, uid, acc["password"], dev_uuid)
                if not oauth:
                    return None
                ml = await fetch_major_login_auto(session, oauth, dev_uuid, stable_ip, preferred_region=pref)
                if not ml:
                    return None
                return {
                    "uid": uid,
                    "token": ml["token"],
                    "server_url": ml["server_url"],
                    "region": ml["region"],
                    "updated_at": int(time.time()),
                }

        raw_res = await asyncio.gather(*[_one(a) for a in accounts])
        results = [r for r in raw_res if r is not None]

    old_bd, old_ind = load_saved_tokens()
    merged = old_bd + old_ind + results
    bd_list, ind_list = [], []
    seen = set()
    for e in merged:
        tok = e.get("token", "")
        if not tok or tok in seen or not is_jwt_valid(tok):
            continue
        seen.add(tok)
        if str(e.get("region", "")).upper() in ("IND", "IN"):
            ind_list.append(e)
        else:
            bd_list.append(e)
    save_region_token_files(bd_list, ind_list)
    return results


# ==================== TURBO + LIVE FEEDER VISIT ENGINE ====================
def build_visit_headers(token, host, ts_val=None):
    return {
        "Accept": "*/*",
        "Accept-Encoding": "deflate, gzip",
        "Authorization": f"Bearer {token}",
        "Connection": "Keep-Alive",
        "Content-Type": "application/x-www-form-urlencoded",
        "Host": host,
        "ReleaseVersion": RELEASE_VERSION,
        "User-Agent": GEN_UA_UNITY,
        "X-GA": "v1 1",
        "X-GA-SV": str(int(ts_val if ts_val is not None else time.time())),
        "X-Unity-Version": GEN_UVER,
    }


def extract_host(server_url):
    return re.sub(r"^https?://", "", str(server_url)).split("/")[0]


async def probe_target_server(session, uid, payload, tokens):
    tokens_by_server = {}
    server_order = []
    for entry in tokens:
        srv = get_server_url(entry.get("region", ""), entry.get("server_url"))
        if srv not in tokens_by_server:
            tokens_by_server[srv] = []
            server_order.append(srv)
        if len(tokens_by_server[srv]) < 4:
            tokens_by_server[srv].append(entry["token"])
    for srv in CLUSTER_SERVERS:
        if srv not in tokens_by_server and tokens:
            tokens_by_server[srv] = [t["token"] for t in tokens[:2]]
            server_order.append(srv)

    for srv in server_order:
        url = f"{srv}/GetPlayerPersonalShow"
        host = extract_host(srv)
        for tok in tokens_by_server[srv]:
            try:
                async with session.post(url, data=payload, headers=build_visit_headers(tok, host)) as resp:
                    if resp.status != 200:
                        continue
                    body = await resp.read()
                    if not body or len(body) < MIN_VALID_BODY_BYTES:
                        continue
                    profile = extract_profile_info(body)
                    if profile and (profile["uid"] == uid or profile["nickname"]):
                        return srv, profile, tok
            except Exception:
                continue
    return (server_order[0] if server_order else "https://clientbp.ppmainecoonghj.com"), None, None


async def dispatch_visits_live(uid: int, initial_tokens: list, region: str):
    """
    2-MIN FULL BLAST - NO VISIT COUNT NEEDED
    - 0-60s  : WARMUP 200/req × 6T + 10s Live Account Feed (1 account)
    - 60-120s: ULTRA SPEED 500/req × 12T
    - Fixed cancel handling (no traceback)
    """
    payload = create_encrypted_uid_payload(uid)
    ssl_ctx = ssl.create_default_context()
    ssl_ctx.check_hostname = False
    ssl_ctx.verify_mode = ssl.CERT_NONE

    connector = aiohttp.TCPConnector(
        family=socket.AF_INET, limit=BATCH_CONCURRENCY, limit_per_host=BATCH_CONCURRENCY,
        ssl=ssl_ctx, keepalive_timeout=45, ttl_dns_cache=300, enable_cleanup_closed=True,
    )
    timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT, connect=5)

    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        target_server, profile, probe_token = await probe_target_server(session, uid, payload, initial_tokens)
        if not profile:
            return {"ok": False, "detail": f"Player {uid} not found on {target_server}"}

        detected_region = str(profile.get("region") or "").upper()

        active_tokens = []
        seen_tokens = set()

        def _add_token(tok_str):
            tok_s = str(tok_str or "").strip()
            if tok_s and tok_s not in seen_tokens:
                seen_tokens.add(tok_s)
                active_tokens.append(tok_s)
                return True
            return False

        for t in initial_tokens:
            reg = str(t.get("region") or "").upper()
            srv = get_server_url(t.get("region", ""), t.get("server_url"))
            if detected_region in ("IND", "IN"):
                if reg in ("IND", "IN") or srv == target_server:
                    _add_token(t.get("token"))
            else:
                if reg not in ("IND", "IN") or srv == target_server:
                    _add_token(t.get("token"))

        if not active_tokens:
            return {"ok": False, "detail": "No matching region tokens available"}

        print()
        draw_box("TARGET VERIFIED · 2-MIN FULL BLAST", [
            f"{UI.CYAN}Nickname{UI.R} : {UI.B}{UI.GOLD}{profile.get('nickname') or 'Unknown'}{UI.R}  {UI.DIM}|{UI.R}  {UI.CYAN}UID:{UI.R} {UI.ICE}{uid}{UI.R}",
            f"{UI.CYAN}Region{UI.R}   : {UI.LIME}{detected_region or 'AUTO'}{UI.R}  {UI.DIM}|{UI.R}  {UI.CYAN}Level:{UI.R} {UI.ICE}{profile.get('level', 0)}{UI.R}  {UI.DIM}|{UI.R}  {UI.CYAN}Likes:{UI.R} {UI.PINK}{profile.get('likes', 0)}{UI.R}",
            f"{UI.CYAN}Server{UI.R}   : {UI.DIM}{target_server}{UI.R}",
            f"{UI.GOLD}⏱  0-60s  : WARMUP {VISIT_PER_REQUEST_WARM}/req × {VISIT_THREADS_WARM}T + 10s Feed{UI.R}",
            f"{UI.PINK}⚡ 60-120s : ULTRA {VISIT_PER_REQUEST_ULTRA}/req × {VISIT_THREADS_ULTRA}T{UI.R}",
            f"{UI.DIM}⏲  Total Duration: {TOTAL_DURATION_SECONDS}s · No Target Limit{UI.R}",
        ], border_color=UI.CYAN)
        print()

        random.shuffle(active_tokens)
        endpoint_url = f"{target_server}/GetPlayerPersonalShow"
        host = extract_host(target_server)

        state = {
            "verified": 1,
            "requests_sent": 0,
            "failed": 0,
            "throttled": 0,
            "phase": "WARMUP",
            "feed_attempts": 0,
            "feed_success": 0,
            "start_t": time.perf_counter(),
        }
        stop_evt = asyncio.Event()
        sem = asyncio.Semaphore(BATCH_CONCURRENCY)
        token_lock = asyncio.Lock()

        def _phase_now():
            el = time.perf_counter() - state["start_t"]
            return "ULTRA" if el >= WARMUP_SECONDS else "WARMUP"

        def _visits_per_req():
            return VISIT_PER_REQUEST_ULTRA if _phase_now() == "ULTRA" else VISIT_PER_REQUEST_WARM

        def _render_live(final=False):
            done = state["verified"]
            el = max(0.1, time.perf_counter() - state["start_t"])
            remaining = max(0, TOTAL_DURATION_SECONDS - el)
            ph = _phase_now()
            tok_cnt = len(active_tokens)
            if ph == "ULTRA":
                ph_label = f"{UI.PINK}⚡ULTRA{UI.R}"
                bar_color = UI.PINK
            else:
                ph_label = f"{UI.GOLD}⏱WARM {UI.R}"
                bar_color = UI.GOLD
            bar_w = 26
            pct = min(1.0, el / TOTAL_DURATION_SECONDS)
            fill = int(bar_w * pct)
            bar = f"{bar_color}{'█' * fill}{UI.DIM}{'░' * (bar_w - fill)}{UI.R}"
            sys.stdout.write(
                f"\r\033[2K  {ph_label} {bar} {UI.ICE}{int(pct*100):3d}%{UI.R}  "
                f"{UI.LIME}✉{done}{UI.R}  "
                f"{UI.CYAN}⚙{state['requests_sent']}{UI.R}  "
                f"{UI.TEAL}🔑{tok_cnt}{UI.R}  "
                f"{UI.RED}✘{state['failed']}{UI.R}  "
                f"{UI.GOLD}⏲{remaining:.0f}s{UI.R}"
            )
            if final:
                sys.stdout.write("\n")
            sys.stdout.flush()

        async def _progress_loop():
            try:
                while not stop_evt.is_set():
                    _render_live(False)
                    await asyncio.sleep(0.2)
            except asyncio.CancelledError:
                return

        async def _feed_accounts():
            """প্রতি ১০ সেকেন্ডে ১টি নতুন অ্যাকাউন্ট তৈরি → টোকেন → পুলে যোগ (০-৬০s পর্যন্ত)"""
            next_feed_t = state["start_t"] + ACCOUNT_FEED_INTERVAL
            try:
                while not stop_evt.is_set():
                    now = time.perf_counter() - state["start_t"]
                    if now >= WARMUP_SECONDS:
                        return
                    if time.perf_counter() < next_feed_t:
                        await asyncio.sleep(min(0.5, next_feed_t - time.perf_counter()))
                        continue

                    next_feed_t = time.perf_counter() + ACCOUNT_FEED_INTERVAL
                    state["feed_attempts"] += 1

                    async def _try_feed_one():
                        try:
                            loop = asyncio.get_event_loop()
                            lang = "hi" if region == "IND" else "bn"
                            acc = await loop.run_in_executor(
                                None, create_one_account, region, lang, state["feed_attempts"]
                            )
                            if not acc:
                                return False
                            toks = await build_tokens_for_accounts([acc], concurrency=1)
                            if toks:
                                async with token_lock:
                                    for t in toks:
                                        if _add_token(t.get("token")):
                                            state["feed_success"] += 1
                                return True
                        except Exception:
                            return False
                        return False

                    await asyncio.gather(
                        *[_try_feed_one() for _ in range(ACCOUNT_FEED_BATCH)],
                        return_exceptions=True,
                    )
            except asyncio.CancelledError:
                return

        async def _visit_worker(worker_id: int):
            try:
                while not stop_evt.is_set():
                    el = time.perf_counter() - state["start_t"]
                    if el >= TOTAL_DURATION_SECONDS:
                        stop_evt.set()
                        return

                    async with token_lock:
                        if not active_tokens:
                            await asyncio.sleep(0.2)
                            continue
                        token_str = active_tokens[worker_id % len(active_tokens)]

                    visits_this_req = _visits_per_req()

                    async with sem:
                        if stop_evt.is_set():
                            return
                        state["requests_sent"] += 1
                        now_ts = int(time.time())
                        headers = build_visit_headers(token_str, host, ts_val=now_ts)
                        status_code = 0
                        body_len = 0
                        try:
                            async with session.post(endpoint_url, data=payload, headers=headers) as resp:
                                body = await resp.read()
                                status_code = resp.status
                                body_len = len(body) if body else 0
                        except Exception:
                            status_code = 0

                        if status_code == 200 and body_len >= MIN_VALID_BODY_BYTES:
                            state["verified"] += visits_this_req
                        elif status_code in (401, 403):
                            state["failed"] += 1
                            async with token_lock:
                                if len(active_tokens) > 1:
                                    try:
                                        active_tokens.remove(token_str)
                                    except ValueError:
                                        pass
                        elif status_code in (429, 503):
                            state["throttled"] += 1
                            state["failed"] += 1
                            await asyncio.sleep(0.1)
                        else:
                            state["failed"] += 1

                    await asyncio.sleep(0.005)
            except asyncio.CancelledError:
                return

        prog_task = asyncio.create_task(_progress_loop())
        feed_task = asyncio.create_task(_feed_accounts())

        workers = [asyncio.create_task(_visit_worker(i)) for i in range(VISIT_THREADS_WARM)]

        try:
            # Phase 1: WARMUP (0-60s)
            while not stop_evt.is_set():
                if time.perf_counter() - state["start_t"] >= WARMUP_SECONDS:
                    break
                await asyncio.sleep(0.25)

            # Phase 2: ULTRA SPEED (60-120s) - launch extra workers
            if not stop_evt.is_set():
                state["phase"] = "ULTRA"
                extra_needed = max(0, VISIT_THREADS_ULTRA - VISIT_THREADS_WARM)
                for i in range(VISIT_THREADS_WARM, VISIT_THREADS_WARM + extra_needed):
                    workers.append(asyncio.create_task(_visit_worker(i)))

            # Wait until 2 min complete
            while not stop_evt.is_set():
                if time.perf_counter() - state["start_t"] >= TOTAL_DURATION_SECONDS:
                    stop_evt.set()
                    break
                await asyncio.sleep(0.25)

        except asyncio.CancelledError:
            pass
        finally:
            stop_evt.set()
            feed_task.cancel()
            prog_task.cancel()
            for w in workers:
                w.cancel()
            # Suppress CancelledError cleanly
            await asyncio.gather(feed_task, prog_task, *workers, return_exceptions=True)

        _render_live(final=True)

        return {
            "ok": True,
            "profile": profile,
            "verified": state["verified"],
            "failed": state["failed"],
            "throttled": state["throttled"],
            "accounts_used": len(active_tokens),
            "requests_sent": state["requests_sent"],
            "feed_attempts": state["feed_attempts"],
            "feed_success": state["feed_success"],
            "elapsed": round(time.perf_counter() - state["start_t"], 2),
        }


# ==================== MAIN ORCHESTRATOR ====================
def main():
    draw_banner()
    print()
    draw_box("STEP 1 · SERVER REGION", [
        f"{UI.LIME}[1]{UI.R}  ▸  {UI.ICE}Bangladesh (BD){UI.R}   {UI.DIM}(Default){UI.R}",
        f"{UI.PINK}[2]{UI.R}  ▸  {UI.ICE}India (IND){UI.R}",
    ], border_color=UI.CYAN)
    print()
    rc = ask_input("Select Region (1/2) [1] : ", "1").upper()
    region = "IND" if rc in ("2", "IND", "IN") else "BD"

    draw_banner()
    print()
    draw_box(f"STEP 2 · SEEDING {INITIAL_CREATE_COUNT} ACCOUNTS ({region})", [
        f"{UI.CYAN}Initial Seed{UI.R} : {UI.LIME}{INITIAL_CREATE_COUNT} Accounts{UI.R}  {UI.DIM}|{UI.R}  {UI.CYAN}Threads:{UI.R} {UI.GOLD}{INITIAL_CREATE_THREADS}{UI.R}",
        f"{UI.CYAN}Server{UI.R}       : {UI.PINK}{region}{UI.R}          {UI.DIM}|{UI.R}  {UI.CYAN}Then 2-Min Full Blast{UI.R}",
        f"{UI.GOLD}⚡ After seeding → 120s turbo visit run begins{UI.R}",
    ], border_color=UI.VIOLET)
    print()

    t0 = time.time()
    created_accs = create_accounts_parallel(INITIAL_CREATE_COUNT, region=region, threads=INITIAL_CREATE_THREADS)
    if not created_accs:
        log_err("Account creation failed! Please check internet connection.")
        return

    print()
    log_info(f"Seeded {len(created_accs)}/{INITIAL_CREATE_COUNT} accounts in {time.time() - t0:.1f}s. Building JWT Tokens...")
    tokens = asyncio.run(build_tokens_for_accounts(created_accs, concurrency=9))

    bd_toks, ind_toks = load_saved_tokens()
    active_pool = ind_toks if region == "IND" else bd_toks
    if not active_pool:
        active_pool = tokens

    if not active_pool:
        log_err("MajorLogin token build failed for all accounts.")
        return

    log_ok(f"Ready! {len(tokens)}/{len(created_accs)} new tokens built (Total {region} Pool: {len(active_pool)})")
    print()

    while True:
        draw_box("STEP 3 · 2-MIN FULL BLAST (NO COUNT NEEDED)", [
            f"{UI.ICE}Enter target player UID. Visits will run for {TOTAL_DURATION_SECONDS}s automatically.{UI.R}",
            f"{UI.GOLD}⏱  0-60s  : WARMUP {VISIT_PER_REQUEST_WARM}/req × {VISIT_THREADS_WARM}T + 10s Live Feed{UI.R}",
            f"{UI.PINK}⚡ 60-120s : ULTRA {VISIT_PER_REQUEST_ULTRA}/req × {VISIT_THREADS_ULTRA}T{UI.R}",
            f"{UI.DIM}Active {region} Tokens Ready: {len(active_pool)}{UI.R}",
        ], border_color=UI.GOLD)
        print()

        while True:
            uid_s = ask_input(f"{UI.GOLD}Target UID{UI.R} : ")
            if uid_s.isdigit() and int(uid_s) > 0:
                target_uid = int(uid_s)
                break
            log_err("Valid numeric UID দিন!")

        print()
        log_info(f"🚀 STARTING 2-MIN FULL BLAST: UID {target_uid}")
        log_info(f"   Phase 1 (0-60s)   : WARMUP {VISIT_PER_REQUEST_WARM}/req × {VISIT_THREADS_WARM}T + 1 acc/10s")
        log_info(f"   Phase 2 (60-120s) : ULTRA {VISIT_PER_REQUEST_ULTRA}/req × {VISIT_THREADS_ULTRA}T")
        res = asyncio.run(dispatch_visits_live(target_uid, active_pool, region))

        print()
        if res.get("ok"):
            prof = res["profile"]
            draw_box("⚡ 2-MIN FULL BLAST COMPLETE", [
                f"{UI.LIME}Target{UI.R}         : {UI.GOLD}{prof.get('nickname') or target_uid}{UI.R} ({target_uid})",
                f"{UI.LIME}Visits Sent{UI.R}    : {UI.LIME}{res['verified']}{UI.R}",
                f"{UI.LIME}Requests{UI.R}       : {UI.CYAN}{res['requests_sent']}{UI.R}  {UI.DIM}|{UI.R}  {UI.RED}Failed:{UI.R} {res['failed']}  {UI.DIM}|{UI.R}  {UI.GOLD}Throttled:{UI.R} {res['throttled']}",
                f"{UI.LIME}Tokens Used{UI.R}    : {UI.CYAN}{res['accounts_used']}{UI.R}  {UI.DIM}|{UI.R}  {UI.CYAN}Time:{UI.R} {res['elapsed']}s",
                f"{UI.LIME}Live Feed{UI.R}      : {UI.GOLD}{res['feed_success']}{UI.R} success / {res['feed_attempts']} attempts  {UI.DIM}(during warmup){UI.R}",
            ], border_color=UI.LIME)
        else:
            draw_box("✘ VISIT FAILED", [
                f"{UI.RED}Reason{UI.R} : {res.get('detail', 'Unknown error')}",
            ], border_color=UI.RED)

        print()
        again = ask_input("Send visits to another UID? (y/n) [n] : ", "n").lower()
        if again not in ("y", "yes"):
            break
        print()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n  {UI.GOLD}[!]{UI.R} Stopped by user.")