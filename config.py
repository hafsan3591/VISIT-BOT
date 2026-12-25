# -*- coding: utf-8 -*-
import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "9144011910:AAF60E_kl8-lGcBeiWwXqucwGDBTohCbXBA")

# ===== অ্যাডমিন সেটিংস =====
ADMIN_IDS = [
    8728427543,   # ← প্রথম অ্যাডমিন Telegram ID
    9035745506,   # ← দ্বিতীয় অ্যাডমিন Telegram ID
]

# ===== অঞ্চল =====
DEFAULT_REGION = "BD"

# ===== ভিজিট সেটিংস =====
FRESH_ACCOUNT_COUNT = 9
FRESH_ACCOUNT_THREADS = 4
VISIT_ACCOUNTS_FILE = "visit_accounts.json"

WARMUP_SECONDS = 60
TOTAL_DURATION_SECONDS = 120
VISIT_PER_REQUEST_WARM = 200
VISIT_PER_REQUEST_ULTRA = 500
VISIT_THREADS_WARM = 6
VISIT_THREADS_ULTRA = 12

# ===== थ्रटল নিয়ন্ত্রণ (নতুন) =====
ADAPTIVE_THROTTLE = True        # गतिशील थ्रटल নিয়ন্ত্রণ চালু করুন
BASE_SLEEP = 0.008              # মৌলিক বিরতি (আগে 0.005)
THROTTLE_BACKOFF = 0.15         # थ्रटল হলে প্রতি ওয়ার্কারের অতিরিক্ত অপেক্ষা
MAX_BACKOFF = 1.0               # সর্বোচ্চ ব্যাকঅফ সময়
RETRY_ON_THROTTLE = True        # थ्रटল হলে পুনরায় চেষ্টা করুন
MAX_RETRIES = 2                 # প্রতি অনুরোধে সর্বোচ্চ পুনরায় চেষ্টা

LIVE_UPDATE_INTERVAL = 10