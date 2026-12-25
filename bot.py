# -*- coding: utf-8 -*-
"""
HAFSAN VISIT BOT - RENDER WEBHOOK + MULTI-UID + ADMIN ONLY
=====================================================================
- /visit <UID>        → নতুন ভিজিট শুরু (একাধিক UID একসাথে চলতে পারে)
- /status             → চলমান ভিজিট দেখুন
- /stop <UID>         → নির্দিষ্ট UID বন্ধ করুন
- /stopall            → সব ভিজিট বন্ধ করুন
- /accounts           → ফ্রেশ অ্যাকাউন্ট দেখুন
- /pool               → টোকেন পুল দেখুন
- /help               → হেল্প
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

import app as core
import config

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("HAFSAN_BOT")

# ===== গ্লোবাল স্টেট =====
_active_visits = {}   # uid -> {running, chat_id, message_id, start_t, task}
_boot_time = time.time()

FRESH_ACCOUNTS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    config.VISIT_ACCOUNTS_FILE,
)


# ===== হেল্পার =====
def is_admin(user_id: int) -> bool:
    return user_id in config.ADMIN_IDS


def _fmt_num(n: int) -> str:
    return f"{int(n):,}"


def _region_flag(region: str) -> str:
    return {"BD": "🇧🇩", "IND": "🇮🇳"}.get(str(region).upper(), "🌍")


def _progress_bar(done: int, total: int, width: int = 18) -> str:
    pct = min(1.0, done / max(1, total))
    fill = int(width * pct)
    return f"{'█' * fill}{'░' * (width - fill)} {int(pct * 100)}%"


def _load_fresh_accounts() -> dict:
    if not os.path.exists(FRESH_ACCOUNTS_PATH):
        return {"accounts": [], "updated_at": 0}
    try:
        with open(FRESH_ACCOUNTS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"accounts": [], "updated_at": 0}


def _save_fresh_accounts(accounts: list):
    try:
        with open(FRESH_ACCOUNTS_PATH, "w", encoding="utf-8") as f:
            json.dump(
                {"accounts": accounts, "updated_at": int(time.time())},
                f, indent=2, ensure_ascii=False,
            )
    except OSError as e:
        logger.error(f"Save failed: {e}")


def _delete_fresh_accounts():
    try:
        if os.path.exists(FRESH_ACCOUNTS_PATH):
            os.remove(FRESH_ACCOUNTS_PATH)
            logger.info("🗑 Old fresh_accounts.json deleted")
    except OSError:
        pass


async def _create_fresh_accounts(region: str) -> list:
    """পুরনো ডিলিট → নতুন N অ্যাকাউন্ট → টোকেন → ফাইলে সেভ"""
    _delete_fresh_accounts()
    loop = asyncio.get_event_loop()
    accs = await loop.run_in_executor(
        None, core.create_accounts_parallel,
        config.FRESH_ACCOUNT_COUNT, region, config.FRESH_ACCOUNT_THREADS,
    )
    if not accs:
        return []
    toks = await core.build_tokens_for_accounts(accs, concurrency=9)
    if toks:
        _save_fresh_accounts(toks)
    return toks


# ===== ভিজিট রানার =====
async def _run_visit_single(uid: int, region: str, chat_id: int,
                             message_id: int, bot):
    """একক UID এর সম্পূর্ণ ভিজিট"""
    try:
        # ১. ফ্রেশ অ্যাকাউন্ট
        try:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=message_id,
                text=f"🆕 <b>UID {uid}</b> — ফ্রেশ অ্যাকাউন্ট তৈরি হচ্ছে...",
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass

        fresh_tokens = await _create_fresh_accounts(region)
        if not fresh_tokens:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=message_id,
                text="❌ <b>অ্যাকাউন্ট তৈরি ব্যর্থ</b>",
                parse_mode=ParseMode.HTML,
            )
            return

        # ২. টার্গেট প্রোব
        payload = core.create_encrypted_uid_payload(uid)
        ssl_ctx = core.ssl.create_default_context()
        ssl_ctx.check_hostname = False
        ssl_ctx.verify_mode = core.ssl.CERT_NONE

        connector = core.aiohttp.TCPConnector(
            family=core.socket.AF_INET,
            limit=core.BATCH_CONCURRENCY,
            limit_per_host=core.BATCH_CONCURRENCY,
            ssl=ssl_ctx, keepalive_timeout=45, ttl_dns_cache=300,
            enable_cleanup_closed=True,
        )
        timeout = core.aiohttp.ClientTimeout(total=core.REQUEST_TIMEOUT, connect=5)

        async with core.aiohttp.ClientSession(
            connector=connector, timeout=timeout
        ) as session:
            target_server, profile, _ = await core.probe_target_server(
                session, uid, payload, fresh_tokens
            )
            if not profile:
                await bot.edit_message_text(
                    chat_id=chat_id, message_id=message_id,
                    text=f"❌ <b>Player {uid} পাওয়া যায়নি</b>\n"
                         f"<i>UID বা অঞ্চল চেক করুন।</i>",
                    parse_mode=ParseMode.HTML,
                )
                return

            # ৩. অ্যাক্টিভ টোকেন
            active_tokens = []
            seen = set()
            detected_region = str(profile.get("region") or "").upper()

            def _add(tok):
                t = str(tok or "").strip()
                if t and t not in seen:
                    seen.add(t)
                    active_tokens.append(t)

            for t in fresh_tokens:
                reg = str(t.get("region") or "").upper()
                srv = core.get_server_url(t.get("region", ""),
                                           t.get("server_url"))
                if detected_region in ("IND", "IN"):
                    if reg in ("IND", "IN") or srv == target_server:
                        _add(t.get("token"))
                else:
                    if reg not in ("IND", "IN") or srv == target_server:
                        _add(t.get("token"))

            if not active_tokens:
                await bot.edit_message_text(
                    chat_id=chat_id, message_id=message_id,
                    text="❌ <b>মিলে যাওয়া অঞ্চলের টোকেন নেই</b>",
                    parse_mode=ParseMode.HTML,
                )
                return

            core.random.shuffle(active_tokens)
            endpoint_url = f"{target_server}/GetPlayerPersonalShow"
            host = core.extract_host(target_server)

            state = {
                "verified": 1,
                "requests_sent": 0,
                "failed": 0,
                "throttled": 0,
                "token_count": len(active_tokens),
                "start_t": time.perf_counter(),
            }
            stop_evt = asyncio.Event()
            sem = asyncio.Semaphore(core.BATCH_CONCURRENCY)
            token_lock = asyncio.Lock()

            def phase_now():
                el = time.perf_counter() - state["start_t"]
                return "ULTRA" if el >= core.WARMUP_SECONDS else "WARMUP"

            # ===== লাইভ এডিটর =====
            async def _live_editor():
                try:
                    while not stop_evt.is_set():
                        el = time.perf_counter() - state["start_t"]
                        remaining = max(0, core.TOTAL_DURATION_SECONDS - el)
                        ph = phase_now()
                        ph_emoji = "⚡ ULTRA" if ph == "ULTRA" else "⏱ WARMUP"
                        bar = _progress_bar(el, core.TOTAL_DURATION_SECONDS, 18)
                        rate = (core.VISIT_PER_REQUEST_ULTRA
                                if ph == "ULTRA"
                                else core.VISIT_PER_REQUEST_WARM)

                        text = (
                            f"<b>🎯 {profile.get('nickname') or uid}</b>\n"
                            f"├ UID : <code>{uid}</code>\n"
                            f"├ অঞ্চল : {_region_flag(detected_region)} <b>{detected_region or '?'}</b>\n"
                            f"├ লেভেল : <b>{profile.get('level', 0)}</b>  |  লাইক : <b>{_fmt_num(profile.get('likes', 0))}</b>\n"
                            f"\n"
                            f"<b>📊 লাইভ কাউন্টার</b>\n"
                            f"├ ✅ ভিজিট : <b>{_fmt_num(state['verified'])}</b>\n"
                            f"├ 📨 অনুরোধ : {_fmt_num(state['requests_sent'])}\n"
                            f"├ ❌ ব্যর্থ : {state['failed']}  |  ⚠ थ्रटল : {state['throttled']}\n"
                            f"├ 🔑 টোকেন : {state['token_count']}\n"
                            f"└ ⚡ ফেজ : {ph_emoji}  ({rate}/req)\n"
                            f"\n"
                            f"⏱ <b>{el:.0f}s</b> / {core.TOTAL_DURATION_SECONDS}s  ({remaining:.0f}s বাকি)\n"
                            f"<code>{bar}</code>"
                        )
                        try:
                            await bot.edit_message_text(
                                chat_id=chat_id, message_id=message_id,
                                text=text, parse_mode=ParseMode.HTML,
                            )
                        except Exception:
                            pass
                        await asyncio.sleep(config.LIVE_UPDATE_INTERVAL)
                except asyncio.CancelledError:
                    return

            # ===== থ্রটল-নিয়ন্ত্রিত ওয়ার্কার =====
            async def _worker(worker_id: int):
                backoff = 0.0
                try:
                    while not stop_evt.is_set():
                        el = time.perf_counter() - state["start_t"]
                        if el >= core.TOTAL_DURATION_SECONDS:
                            stop_evt.set()
                            return

                        async with token_lock:
                            if not active_tokens:
                                await asyncio.sleep(0.2)
                                continue
                            token_str = active_tokens[worker_id % len(active_tokens)]

                        vpr = (core.VISIT_PER_REQUEST_ULTRA
                               if el >= core.WARMUP_SECONDS
                               else core.VISIT_PER_REQUEST_WARM)

                        async with sem:
                            if stop_evt.is_set():
                                return

                            for attempt in range(config.MAX_RETRIES + 1):
                                state["requests_sent"] += 1
                                headers = core.build_visit_headers(
                                    token_str, host, ts_val=int(time.time())
                                )
                                status_code = 0
                                body_len = 0
                                try:
                                    async with session.post(
                                        endpoint_url, data=payload, headers=headers
                                    ) as resp:
                                        body = await resp.read()
                                        status_code = resp.status
                                        body_len = len(body) if body else 0
                                except Exception:
                                    status_code = 0

                                # ✅ সফল
                                if status_code == 200 and body_len >= core.MIN_VALID_BODY_BYTES:
                                    state["verified"] += vpr
                                    if config.ADAPTIVE_THROTTLE and backoff > 0:
                                        backoff = max(0.0, backoff - 0.02)
                                    break

                                # ⚠ থ্রটল → retry
                                elif status_code in (429, 503):
                                    state["throttled"] += 1
                                    if config.RETRY_ON_THROTTLE and attempt < config.MAX_RETRIES:
                                        backoff = min(config.MAX_BACKOFF,
                                                      backoff + config.THROTTLE_BACKOFF)
                                        await asyncio.sleep(backoff)
                                        continue
                                    else:
                                        state["failed"] += 1
                                        break

                                # 🚫 টোকেন ব্লক
                                elif status_code in (401, 403):
                                    state["failed"] += 1
                                    async with token_lock:
                                        if len(active_tokens) > 1:
                                            try:
                                                active_tokens.remove(token_str)
                                                state["token_count"] = len(active_tokens)
                                            except ValueError:
                                                pass
                                    break

                                # ❌ অন্যান্য
                                else:
                                    state["failed"] += 1
                                    break

                        await asyncio.sleep(config.BASE_SLEEP + backoff)
                except asyncio.CancelledError:
                    return

            editor_task = asyncio.create_task(_live_editor())
            workers = [asyncio.create_task(_worker(i))
                       for i in range(core.VISIT_THREADS_WARM)]

            try:
                # Phase 1: WARMUP
                while not stop_evt.is_set():
                    if time.perf_counter() - state["start_t"] >= core.WARMUP_SECONDS:
                        break
                    await asyncio.sleep(0.25)

                # Phase 2: ULTRA
                if not stop_evt.is_set():
                    extra = max(0, core.VISIT_THREADS_ULTRA - core.VISIT_THREADS_WARM)
                    for i in range(core.VISIT_THREADS_WARM,
                                   core.VISIT_THREADS_WARM + extra):
                        workers.append(asyncio.create_task(_worker(i)))

                while not stop_evt.is_set():
                    if time.perf_counter() - state["start_t"] >= core.TOTAL_DURATION_SECONDS:
                        stop_evt.set()
                        break
                    await asyncio.sleep(0.25)

            except asyncio.CancelledError:
                pass
            finally:
                stop_evt.set()
                editor_task.cancel()
                for w in workers:
                    w.cancel()
                await asyncio.gather(editor_task, *workers,
                                     return_exceptions=True)

            # চূড়ান্ত রিপোর্ট
            final_text = (
                f"<b>✅ ভিজিট সম্পন্ন</b>\n"
                f"{'─' * 28}\n"
                f"🎯 <b>{profile.get('nickname') or uid}</b>\n"
                f"├ UID : <code>{uid}</code>\n"
                f"├ অঞ্চল : {_region_flag(detected_region)} {detected_region or '?'}\n"
                f"└ লেভেল : {profile.get('level', 0)}  |  লাইক : {_fmt_num(profile.get('likes', 0))}\n"
                f"\n"
                f"<b>📊 ফলাফল</b>\n"
                f"├ ✅ ভিজিট : <b>{_fmt_num(state['verified'])}</b>\n"
                f"├ 📨 অনুরোধ : {_fmt_num(state['requests_sent'])}\n"
                f"├ ❌ ব্যর্থ : {state['failed']}  |  ⚠ थ्रटল : {state['throttled']}\n"
                f"├ 🔑 টোকেন : {state['token_count']}\n"
                f"└ ⏱ সময় : {time.perf_counter() - state['start_t']:.1f}s\n"
                f"\n"
                f"<i>🕐 {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</i>"
            )
            try:
                await bot.edit_message_text(
                    chat_id=chat_id, message_id=message_id,
                    text=final_text, parse_mode=ParseMode.HTML,
                )
            except Exception:
                pass

    except Exception as e:
        logger.exception("visit error")
        try:
            await bot.edit_message_text(
                chat_id=chat_id, message_id=message_id,
                text=f"❌ <b>ত্রুটি</b>\n<code>{e}</code>",
                parse_mode=ParseMode.HTML,
            )
        except Exception:
            pass
    finally:
        _active_visits.pop(uid, None)


# ===== কমান্ড হ্যান্ডলার =====
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    txt = (
        f"👋 <b>HAFSAN VISIT BOT</b>\n"
        f"{'─' * 28}\n"
        f"🎯 <b>কমান্ড</b>\n"
        f"├ <code>/visit &lt;UID&gt;</code> — ভিজিট শুরু\n"
        f"├ <code>/status</code> — চলমান ভিজিট\n"
        f"├ <code>/stop &lt;UID&gt;</code> — নির্দিষ্ট বন্ধ\n"
        f"├ <code>/stopall</code> — সব বন্ধ\n"
        f"├ <code>/accounts</code> — ফ্রেশ অ্যাকাউন্ট\n"
        f"├ <code>/pool</code> — পুল দেখুন\n"
        f"└ <code>/help</code> — এই মেসেজ\n"
        f"\n"
        f"⚙ <b>সেটিংস</b>\n"
        f"├ অঞ্চল : {_region_flag(config.DEFAULT_REGION)} <b>{config.DEFAULT_REGION}</b>\n"
        f"├ সময় : <b>{core.TOTAL_DURATION_SECONDS}s</b>\n"
        f"├ WARMUP : <b>{core.VISIT_PER_REQUEST_WARM}/req × {core.VISIT_THREADS_WARM}T</b>\n"
        f"├ ULTRA : <b>{core.VISIT_PER_REQUEST_ULTRA}/req × {core.VISIT_THREADS_ULTRA}T</b>\n"
        f"├ थ्रटল নিয়ন্ত্রণ : <b>{'চালু' if config.ADAPTIVE_THROTTLE else 'বন্ধ'}</b>\n"
        f"└ মৌলিক বিরতি : <b>{config.BASE_SLEEP*1000:.0f}ms</b>\n"
    )
    await update.message.reply_text(txt, parse_mode=ParseMode.HTML)


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await cmd_start(update, context)


async def cmd_visit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return

    if not context.args:
        await update.message.reply_text(
            "❌ <b>ব্যবহার</b>: <code>/visit &lt;UID&gt;</code>\n"
            "উদাহরণ: <code>/visit 12345678</code>",
            parse_mode=ParseMode.HTML,
        )
        return

    uid_s = context.args[0].strip()
    if not uid_s.isdigit() or int(uid_s) <= 0:
        await update.message.reply_text(
            "❌ <b>অবৈধ UID</b> — শুধু সংখ্যা দিন।",
            parse_mode=ParseMode.HTML,
        )
        return

    uid = int(uid_s)
    region = (context.args[1].upper()
              if len(context.args) > 1 else config.DEFAULT_REGION)
    if region not in ("BD", "IND"):
        region = config.DEFAULT_REGION

    if uid in _active_visits and _active_visits[uid].get("running"):
        await update.message.reply_text(
            f"⏳ <b>UID {uid} ইতিমধ্যে চলছে</b>\n"
            f"আগে <code>/stop {uid}</code> করুন।",
            parse_mode=ParseMode.HTML,
        )
        return

    msg = await update.message.reply_text(
        f"⏳ <b>UID {uid}</b> এর জন্য ভিজিট শুরু হচ্ছে...",
        parse_mode=ParseMode.HTML,
    )

    task = asyncio.create_task(
        _run_visit_single(uid, region, update.effective_chat.id,
                          msg.message_id, context.bot)
    )
    _active_visits[uid] = {
        "running": True,
        "chat_id": update.effective_chat.id,
        "message_id": msg.message_id,
        "start_t": time.perf_counter(),
        "task": task,
    }


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if not _active_visits:
        await update.message.reply_text(
            "📭 কোনো ভিজিট চলছে না।", parse_mode=ParseMode.HTML
        )
        return
    lines = ["⚡ <b>চলমান ভিজিট</b>"]
    for uid, info in _active_visits.items():
        if info.get("running"):
            el = time.perf_counter() - info["start_t"]
            lines.append(
                f"├ UID <code>{uid}</code> — {el:.0f}s / {core.TOTAL_DURATION_SECONDS}s"
            )
    await update.message.reply_text("\n".join(lines),
                                     parse_mode=ParseMode.HTML)


async def cmd_stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if not context.args:
        await update.message.reply_text(
            "ব্যবহার: <code>/stop &lt;UID&gt;</code>",
            parse_mode=ParseMode.HTML,
        )
        return
    uid_s = context.args[0].strip()
    if not uid_s.isdigit():
        await update.message.reply_text("অবৈধ UID", parse_mode=ParseMode.HTML)
        return
    uid = int(uid_s)
    info = _active_visits.get(uid)
    if not info or not info.get("running"):
        await update.message.reply_text(
            f"📭 UID <code>{uid}</code> চলছে না।",
            parse_mode=ParseMode.HTML,
        )
        return
    task = info.get("task")
    if task and not task.done():
        task.cancel()
    await update.message.reply_text(
        f"🛑 UID <code>{uid}</code> বন্ধ করা হয়েছে।",
        parse_mode=ParseMode.HTML,
    )


async def cmd_stopall(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    count = 0
    for uid, info in list(_active_visits.items()):
        if info.get("running"):
            task = info.get("task")
            if task and not task.done():
                task.cancel()
            count += 1
    await update.message.reply_text(
        f"🛑 <b>{count}</b> টি ভিজিট বন্ধ করা হয়েছে।",
        parse_mode=ParseMode.HTML,
    )


async def cmd_accounts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    data = _load_fresh_accounts()
    accounts = data.get("accounts", [])
    updated = data.get("updated_at", 0)
    if not accounts:
        await update.message.reply_text(
            "📭 <b>কোনো ফ্রেশ অ্যাকাউন্ট নেই</b>\n"
            "<code>/visit &lt;UID&gt;</code> দিলে তৈরি হবে।",
            parse_mode=ParseMode.HTML,
        )
        return
    lines = [
        f"🆕 <b>FRESH ACCOUNTS ({len(accounts)})</b>",
        f"📁 <code>{config.VISIT_ACCOUNTS_FILE}</code>",
    ]
    if updated:
        lines.append(
            f"🕐 Updated : {datetime.fromtimestamp(updated).strftime('%Y-%m-%d %H:%M:%S')}"
        )
    lines.append("")
    for i, a in enumerate(accounts[:12], 1):
        lines.append(
            f"{i}. UID <code>{a.get('uid')}</code>  "
            f"|  {_region_flag(a.get('region', ''))} {a.get('region', '?')}"
        )
    if len(accounts) > 12:
        lines.append(f"... +{len(accounts) - 12} more")
    await update.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def cmd_pool(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    data = _load_fresh_accounts()
    accounts = data.get("accounts", [])
    bd = sum(1 for a in accounts if str(a.get("region", "")).upper() == "BD")
    ind = sum(1 for a in accounts if str(a.get("region", "")).upper() in ("IND", "IN"))
    await update.message.reply_text(
        f"🔑 <b>TOKEN POOL</b>\n"
        f"{'─' * 28}\n"
        f"├ 🇧🇩 BD  : <b>{bd}</b>\n"
        f"├ 🇮🇳 IND : <b>{ind}</b>\n"
        f"├ 📦 মোট : <b>{len(accounts)}</b>\n"
        f"└ ⏱ Uptime : <b>{int(time.time() - _boot_time)}s</b>",
        parse_mode=ParseMode.HTML,
    )


# ===== বুটস্ট্র্যাপ =====
async def _post_init(application: Application):
    logger.info("🚀 HAFSAN VISIT BOT ready")
    logger.info(f"👑 Admins: {config.ADMIN_IDS}")
    logger.info(f"🌐 Region: {config.DEFAULT_REGION}")
    logger.info(f"⚙ थ्रटল: {'ON' if config.ADAPTIVE_THROTTLE else 'OFF'}")


def main():
    if not config.BOT_TOKEN or config.BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("❌ BOT_TOKEN সেট করুন।")
        return

    application = (
        Application.builder()
        .token(config.BOT_TOKEN)
        .post_init(_post_init)
        .build()
    )

    application.add_handler(CommandHandler("start", cmd_start))
    application.add_handler(CommandHandler("help", cmd_help))
    application.add_handler(CommandHandler("visit", cmd_visit))
    application.add_handler(CommandHandler("status", cmd_status))
    application.add_handler(CommandHandler("stop", cmd_stop))
    application.add_handler(CommandHandler("stopall", cmd_stopall))
    application.add_handler(CommandHandler("accounts", cmd_accounts))
    application.add_handler(CommandHandler("pool", cmd_pool))

    port = int(os.environ.get("PORT", 10000))
    render_url = os.environ.get("RENDER_EXTERNAL_URL", "")

    if render_url:
        webhook_url = f"{render_url}/webhook"
        logger.info(f"🌐 Webhook mode: {webhook_url}")
        application.run_webhook(
            listen="0.0.0.0",
            port=port,
            url_path="webhook",
            webhook_url=webhook_url,
            allowed_updates=Update.ALL_TYPES,
        )
    else:
        logger.info("🔄 Polling mode (local)")
        application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()