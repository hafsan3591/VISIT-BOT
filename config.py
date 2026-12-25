# -*- coding: utf-8 -*-
"""
HAFSAN VISIT BOT - CONFIG
"""
import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

# ===== অ্যাডমিন (২টি ID) =====
# Render Environment Variables এ ADMIN_ID_1, ADMIN_ID_2 দিলেই কাজ করবে
ADMIN_IDS = [
    int(os.getenv("ADMIN_ID_1", "0")),
    int(os.getenv("ADMIN_ID_2", "0")),
]

# ===== অঞ্চল =====
DEFAULT_REGION = "BD"

# ===== ফ্রেশ অ্যাকাউন্ট =====
FRESH_ACCOUNT_COUNT = 9
FRESH_ACCOUNT_THREADS = 4
VISIT_ACCOUNTS_FILE = "visit_accounts.json"

# ===== ভিজিট সেটিংস =====
WARMUP_SECONDS = 60
TOTAL_DURATION_SECONDS = 120
VISIT_PER_REQUEST_WARM = 200
VISIT_PER_REQUEST_ULTRA = 500
VISIT_THREADS_WARM = 6
VISIT_THREADS_ULTRA = 12

# ===== থ্রটল নিয়ন্ত্রণ =====
ADAPTIVE_THROTTLE = True
BASE_SLEEP = 0.008
THROTTLE_BACKOFF = 0.15
MAX_BACKOFF = 1.0
RETRY_ON_THROTTLE = True
MAX_RETRIES = 2

# ===== লাইভ আপডেট =====
LIVE_UPDATE_INTERVAL = 10