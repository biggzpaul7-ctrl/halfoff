import asyncio
import datetime
import io
import json
import os
import pathlib
import random
import secrets
import time
import urllib.parse

import aiohttp
import discord
from aiohttp import web
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
OHMYOTP_KEY = os.getenv("OHMYOTP_KEY")
OHMYOTP_BASE = os.getenv("OHMYOTP_BASE", "https://dev.oh-my-otp.com")
CASHAPP_TAG = os.getenv("CASHAPP_TAG", "$yourcashtag")
VENMO_TAG = os.getenv("VENMO_TAG", "@yourvenmo")
ZELLE_TAG = os.getenv("ZELLE_TAG", "you@email.com")
APPLEPAY_TAG = os.getenv("APPLEPAY_TAG", "you@icloud.com")

CLIENT_ID = os.getenv("DISCORD_CLIENT_ID")
CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET")
PUBLIC_BASE = os.getenv("PUBLIC_BASE", "").rstrip("/")
OAUTH_REDIRECT = os.getenv("OAUTH_REDIRECT", f"{PUBLIC_BASE}/callback")
WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0")
WEB_PORT = int(os.getenv("WEB_PORT", "8080"))

TOKEN_URL = "https://discord.com/api/oauth2/token"
ME_URL = "https://discord.com/api/users/@me"

BRAND = "Munchies"
COLOR = 0xB71C1C
LOGO = "munchies.png"
DATA = pathlib.Path("data.json")

CHEF_ROLE_ID = 1582191416732418140        # chef
CHEF_ROLE_NAME = "chef"
BUYERS_ROLE_ID = 1582191422214504589      # foodplug
ORDERED_ROLE_ID = 1582191419932545165     # buyer
ADMIN_ROLE_ID = 1576840404513595534
LOCKED_ROLE_ID = 1576838712271306863

ORDER_CATEGORY = "🍔 ORDER HERE"

QUEUE_SECONDS = 40
IDLE_SECONDS = 300
ANSWER_SECONDS = 60
SPIN_TICK = 2

SPIN_FRAMES = ["✦", "✧", "⭐", "🌟", "💫", "✨", "💫", "🌟"]

WELCOME_CHANNEL_ID = 1581665451224600686
VOUCH_CHANNEL_ID = 0

FAKE_VOUCH_CHANNEL_ID = 1576838723352662158
FAKE_ORDER_CHANNEL_ID = 1576859705794494464

REWARD_CATEGORY = "REWARDS FOR BIGBACKS"
REWARD_CHANNELS = ("faq", "rewards", "invites")

AUTO_CATEGORY = "AUTOMATED SYSTEM"
AUTO_LOG_CHANNEL = "checkout-logs"
AUTO_PAY_CHANNEL = "payment-info"

TEXT_CHANNELS = ("verify", "welcome", "rules", "how-to-order", "faq", "support",
                 "announcements", "vouches", "order-here", "general", "menu")

DELETE_REASON = "deleteall"
SNAPSHOT_PREFIX = "_predelete"
SNAPSHOT_KEEP = 5

CHEF_WATCH_SECONDS = 300
NO_CHEF_TEXT = "**currently no chef — you'll be informed when there's a chef**"
WATCH_CHANNELS = (("status_channel", "status"),
                  ("order_channel", "order-here"),
                  ("chefs_channel", "chefs-on-duty"))

ON_DUTY_STATES = (discord.Status.online, discord.Status.idle, discord.Status.dnd)

THANKS_TEXT = "Thank you for ordering with us and rate our service in an channel name vouches"

PULL_DELAY = 1.5

MILESTONES = [
    (10, "10% extra off every order", "10% EXTRA OFF"),
    (20, "1x free order", "1x FREE ORDER"),
    (30, "2x free order", "2x FREE ORDER"),
    (50, "3x free order + mystery prize", "3x FREE + MYSTERY PRIZE"),
    (80, "5x free order + $25 + mystery prize", "5x FREE + $25 + MYSTERY"),
]

SETUP_ROLES = [
    ("Loyal Customer", 0xE8B33A, True, True),
    ("foodplug", 0x5865F2, True, True),
]

SETUP_LAYOUT = [
    ("✅ VERIFY", "verify", [("verify", "verify")]),
    ("📌 START HERE", "ro", [("welcome", "ro"), ("rules", "ro"), ("announcements", "ro")]),
    ("🍔 ORDER HERE", "ro", [("menu", "ro"), ("status", "ro"), ("order-here", "ro"), ("how-to-order", "ro")]),
    ("💬 COMMUNITY", "ro", [("general", "ro"), ("vouches", "ro")]),
    ("🎫 SUPPORT", "ro", [("chefs-on-duty", "ro"), ("faq", "ro"), ("support", "ro")]),
    ("TICKETS", "tickets", []),
]

CHEF_PERMS = discord.Permissions(
    send_messages=True, attach_files=True, read_message_history=True, manage_messages=True,
    manage_threads=True, add_reactions=True, use_external_emojis=True)

CORE_ROLES = (
    ("chef_role", "chef", 0xB71C1C, CHEF_PERMS),
    ("buyers_role", "foodplug", 0x3BA55D, discord.Permissions.none()),
    ("ordered_role", "buyer", 0xE8B33A, discord.Permissions.none()),
    ("locked_role", "Locked", 0x808080, discord.Permissions.none()),
)

DELIVERY_STORES = [
    ("🐼", "Panda Express"), ("🍦", "Dairy Queen"), ("🍔", "Five Guys"),
    ("🍗", "Zaxbys"), ("🔥", "Buffalo Wild Wings"), ("🥪", "Jersey Mikes"),
    ("🌯", "Qdoba"), ("☕", "Dunkin'"), ("🍕", "Pizza Hut"), ("🥞", "IHOP"),
    ("🐓", "Church's Chicken"), ("🌭", "Carl's Jr"), ("🍪", "Insomnia Cookies"),
    ("🥤", "Jamba"), ("🥨", "Auntie Anne's"), ("🍎", "Applebee's"),
]

PICKUP_STORES = [
    ("🍗", "Wingstop"), ("🐔", "Raising Canes"), ("🌮", "Taco Bell"),
]

PRODUCTS = {
    "doordash": {
        "label": "DoorDash Account",
        "emoji": "🥡",
        "channel": "doordash",
        "price": 4.00,
        "cost": 0.25,
        "min_fields": 4,
        "otp": "Doordash",
        "short": "40% off promo claimed at signup",
        "blurb": "Fresh DoorDash account with **40% off** already attached. Login in Safari with Advanced Tracking on, clear website data first, and use a **new VCC**.",
    },
    "tacobell": {
        "label": "Taco Bell Reward",
        "emoji": "🌮",
        "channel": "taco-bell",
        "price": 3.00,
        "cost": 0.25,
        "min_fields": 2,
        "otp": "TacoBell",
        "short": "Free Welcome Reward claimed at signup",
        "blurb": "Taco Bell account carrying a **Free Welcome Reward**. Email only — you pull the login code yourself.",
    },
    "cfa": {
        "label": "Chick-fil-A Reward",
        "emoji": "🐔",
        "channel": "chick-fil-a",
        "price": 6.00,
        "cost": 1.50,
        "min_fields": 3,
        "otp": "ChickFA",
        "short": "free item reward claimed at signup",
        "blurb": "Chick-fil-A account carrying a **free item reward** with a long expiry. You pull the login code yourself.",
    },
}

SEED_STOCK = {
    "doordash": [
        "asucena8525072003@hotmail.com|cnnBoXvSak6jfEn6|9515461915|40%",
        "syerraalyissa200@hotmail.com|5l5jodfZcMDUYndX|2627225965|40%",
        "kerringeovany19112004@hotmail.com|MsonpHmkvBbAM3n0|7605883358|40%",
        "belkisloma7064@outlook.com|nFOmCMJMDMtoEADQ|6402346774|40%",
        "gaigeiann9056@hotmail.com|dQ1cNp3PpIBjKRQc|7076075819|40%",
        "giovanakadie909@outlook.com|oqWWD0POFKsft2bI|2193397067|40%",
        "lucretiaazyria21051997@hotmail.com|z6RG4b0mTC1XTdjX|2513534266|40%",
        "beverleylarita04052003@hotmail.com|4ptXEzB8EIYdzlWJ|6802957279|40%",
        "mikailahlasondra5269@hotmail.com|mPFRpAZRx2Bxki5P|2705965611|40%",
        "artelialaniqua3743@hotmail.com|xLgTNoVNN1GwXeK7|5408214966|40%",
    ],
    "tacobell": [
        "kelmankorzenski9185@hotmail.com|Free Welcome Reward",
        "kashyrajhon7768@hotmail.com|Free Welcome Reward",
        "sherryannsiara570@hotmail.com|Free Welcome Reward",
        "everleighkeyana9567@hotmail.com|Free Welcome Reward",
        "opheliaasjha586@hotmail.com|Free Welcome Reward",
    ],
    "cfa": [
        "amairaelohim236@hotmail.com|!215stc59#S|2 ct Chick-fil-A Chick-n-Strips® or 5 ct Chick-fil-A® Nuggets:2026-12-12",
    ],
}

STATES = {
    "open": ("🟢", "ORDERS OPEN", "Orders open.", "Tap **Uber Eats** in {order}."),
    "closed": ("🔴", "ORDERS CLOSED", "Orders are closed.", "We'll be back — watch <#{ann}>."),
    "maintenance": ("🟠", "MAINTENANCE", "Orders paused for maintenance.", "Back shortly."),
}

FAKE_VOUCH_MESSAGES = [
    "bro clucthed iangl hungry ashit",
    "Best eats",
    "best shop",
    "took a minute but came thru with order",
    "fast delivery",
    "couple hiccups but they valid",
    "legit",
    "legit",
    "legit took a minute doe",
    "fast delivery",
    "fasttt ashitt",
    "best plug out",
    "get ya 50% from em",
]

FAKE_VOUCH_DELAYS = [20, 5, 8, 13]

FAKE_SHOPS = [
    "Domino's", "Jersey Mike's", "Papa John's", "Round Table Pizza", "Auntie Anne's",
    "CAVA", "Carl's Jr.", "Insomnia Cookies", "Habit Burger", "Krak Boba", "BurgerFi",
    "Jimmy John's", "Jamba", "Panda Express", "Marco's Pizza", "Steak 'n Shake",
    "Smoothie King", "Yogurtland",
]

intents = discord.Intents.default()
intents.members = True
intents.presences = True
intents.message_content = True


# ---------------------------------------------------------------- storage
def load_data():
    if DATA.exists():
        try:
            return json.loads(DATA.read_text())
        except Exception:
            return {}
    return {}


def save_data(d):
    DATA.write_text(json.dumps(d, indent=2))


def gkey(gid, key, value=None):
    d = load_data()
    g = d.setdefault(str(gid), {})
    if value is None:
        return g.get(key)
    g[key] = value
    save_data(d)
    return value


def role_id(guild, key, fallback):
    rid = gkey(guild.id, key)
    return int(rid) if rid else fallback


def token_get(uid):
    return load_data().get("oauth", {}).get(str(uid))


def token_set(uid, payload):
    d = load_data()
    d.setdefault("oauth", {})[str(uid)] = payload
    save_data(d)


def ticket_get(cid):
    return load_data().get("tickets", {}).get(str(cid))


def ticket_set(cid, payload):
    d = load_data()
    d.setdefault("tickets", {})[str(cid)] = payload
    save_data(d)


def ticket_del(cid):
    d = load_data()
    d.get("tickets", {}).pop(str(cid), None)
    save_data(d)


def tickets_all():
    return load_data().get("tickets", {})


def add_xp(uid, amount):
    d = load_data()
    xp = d.setdefault("xp", {})
    xp[str(uid)] = xp.get(str(uid), 0) + amount
    save_data(d)
    return xp[str(uid)]


def get_xp(uid):
    return load_data().get("xp", {}).get(str(uid), 0)


def next_vouch():
    d = load_data()
    d["vouch_count"] = d.get("vouch_count", 0) + 1
    save_data(d)
    return d["vouch_count"]


def level_of(xp):
    return xp // 250 + 1


def level_progress(xp):
    return xp % 250, 250


def invites_all(gid):
    return load_data().get("invites", {}).get(str(gid), {})


def invites_of(gid, uid):
    return invites_all(gid).get(str(uid), {"count": 0, "invited": []})


def record_invite(gid, inviter_id, member_id):
    d = load_data()
    inv = d.setdefault("invites", {}).setdefault(str(gid), {})
    entry = inv.setdefault(str(inviter_id), {"invited": []})
    if str(member_id) in entry["invited"]:
        return len(entry["invited"]), False
    entry["invited"].append(str(member_id))
    entry["count"] = len(entry["invited"])
    save_data(d)
    return entry["count"], True


def inviter_of(gid, member_id):
    for uid, info in invites_all(gid).items():
        if str(member_id) in info.get("invited", []):
            return int(uid)
    return None


# ---------------------------------------------------------------- templates
def templates_all():
    return load_data().get("templates", {})


def template_get(name):
    return templates_all().get(name)


def template_save(name, payload):
    d = load_data()
    payload["name"] = name
    payload["saved"] = int(time.time())
    d.setdefault("templates", {})[name] = payload
    save_data(d)


def template_del(name):
    d = load_data()
    d.get("templates", {}).pop(name, None)
    save_data(d)


def snapshots_all():
    return {k: v for k, v in templates_all().items() if k.startswith(SNAPSHOT_PREFIX)}


def prune_snapshots():
    snaps = sorted(snapshots_all().items(), key=lambda kv: -kv[1].get("saved", 0))
    for name, _ in snaps[SNAPSHOT_KEEP:]:
        template_del(name)


def ser_overwrites(channel):
    out = {}
    for target, ow in channel.overwrites.items():
        if isinstance(target, discord.Role):
            key = "everyone" if target.is_default() else f"role:{target.id}"
        elif isinstance(target, discord.Member):
            key = f"member:{target.id}"
        else:
            continue
        allow, deny = ow.pair()
        out[key] = {"allow": allow.value, "deny": deny.value}
    return out


def snapshot(guild):
    roles = []
    for r in guild.roles:
        if r.is_default() or r.managed:
            continue
        roles.append({
            "id": r.id,
            "name": r.name,
            "color": r.colour.value,
            "hoist": r.hoist,
            "mentionable": r.mentionable,
            "position": r.position,
            "permissions": r.permissions.value,
        })

    cats, chans = [], []
    for c in guild.channels:
        if c.type is discord.ChannelType.category:
            cats.append({"id": c.id, "name": c.name, "position": c.position,
                         "overwrites": ser_overwrites(c)})
            continue
        chans.append({
            "id": c.id,
            "name": c.name,
            "type": str(c.type),
            "category_id": c.category.id if c.category else None,
            "topic": getattr(c, "topic", None),
            "nsfw": getattr(c, "nsfw", False),
            "slowmode": getattr(c, "slowmode_delay", 0),
            "bitrate": getattr(c, "bitrate", None),
            "user_limit": getattr(c, "user_limit", None),
            "position": c.position,
            "overwrites": ser_overwrites(c),
        })

    return {
        "roles": roles,
        "categories": cats,
        "channels": chans,
        "special": {
            "chef_role": role_id(guild, "chef_role", CHEF_ROLE_ID),
            "buyers_role": role_id(guild, "buyers_role", BUYERS_ROLE_ID),
            "ordered_role": role_id(guild, "ordered_role", ORDERED_ROLE_ID),
            "admin_role": role_id(guild, "admin_role", ADMIN_ROLE_ID),
            "locked_role": role_id(guild, "locked_role", LOCKED_ROLE_ID),
        },
    }


def rebind(guild):
    for key, name in (("order_channel", "order-here"), ("status_channel", "status"),
                      ("chefs_channel", "chefs-on-duty"), ("announce_channel", "announcements"),
                      ("rewards_channel", "rewards"), ("invites_channel", "invites"),
                      ("verify_channel", "verify"),
                      ("auto_log_channel", AUTO_LOG_CHANNEL), ("auto_pay_channel", AUTO_PAY_CHANNEL)):
        ch = discord.utils.get(guild.text_channels, name=name)
        if ch:
            gkey(guild.id, key, ch.id)
    for product, cfg in PRODUCTS.items():
        ch = discord.utils.get(guild.text_channels, name=cfg["channel"])
        if ch:
            gkey(guild.id, f"shop_{product}_channel", ch.id)


def text_channels_of(guild):
    made = {}
    for name in TEXT_CHANNELS:
        ch = discord.utils.get(guild.text_channels, name=name)
        if ch:
            made[name] = ch
    return made


async def seed_texts(guild, made, force=False):
    order = made.get("order-here")
    general = made.get("general")
    vouches = made.get("vouches")
    order_ref = order.mention if order else "`#order-here`"
    general_ref = general.mention if general else "`#general`"
    vouch_ref = vouches.mention if vouches else "`#vouches`"

    texts = {
        "verify": "**Verify to unlock the server.**\nPress the button, approve in Discord, and every channel opens up.",
        "welcome": (f"# Welcome to {BRAND}\n**50% off every order.** Pick a restaurant in {order_ref} "
                    "and a chef takes it from there."),
        "rules": ("**Rules**\n1. No chargebacks.\n2. One order per ticket.\n3. Always send a cart screenshot.\n"
                  "4. Pay only the amount your chef quotes.\n5. Be patient — chefs are volunteers."),
        "how-to-order": (f"**How to order**\n1. Open the panel in {order_ref}.\n2. Tap **Restaurants** and pick one.\n"
                         "3. Tap **Direct Order** or **Uber Eats** and fill the form.\n"
                         "4. Drop your cart screenshot in the ticket.\n5. Pay your chef."),
        "faq": ("**FAQ**\n**Is it really 50% off?** Yes, every order, minimum $10.\n"
                "**How long?** Until a chef claims it.\n"
                "**Payment?** Zelle, Cash App or the method your chef lists.\n"
                "**Refunds?** Only if the order never lands."),
        "support": f"Open a ticket here or ask in {general_ref}.",
        "announcements": f"**{BRAND} is live.** 50% off every order, every restaurant.",
        "vouches": f"⭐ **Post a vouch here** with a screenshot — +25 XP each. Rate us in {vouch_ref}.",
    }

    for name, body in texts.items():
        ch = made.get(name)
        if not ch:
            continue
        try:
            if force:
                async for m in ch.history(limit=50):
                    if m.author.id == guild.me.id:
                        try:
                            await m.delete()
                        except discord.HTTPException:
                            pass
                        await asyncio.sleep(0.2)
            elif [m async for m in ch.history(limit=1)]:
                continue
            await ch.send(embed=base_embed(BRAND, body), file=logo())
            await asyncio.sleep(0.3)
        except discord.HTTPException as exc:
            print("text seed failed", name, repr(exc))


async def restore_template(guild, payload, notify):
    everyone = guild.default_role
    role_map = {}

    for rdata in sorted(payload.get("roles", []), key=lambda r: r.get("position", 0)):
        role = discord.utils.get(guild.roles, name=rdata["name"])
        if role is None:
            try:
                role = await guild.create_role(
                    name=rdata["name"],
                    colour=discord.Color(rdata.get("color", 0)),
                    hoist=rdata.get("hoist", False),
                    mentionable=rdata.get("mentionable", False),
                    permissions=discord.Permissions(rdata.get("permissions", 0)),
                    reason="template restore")
            except discord.HTTPException as exc:
                print("restore role failed", rdata["name"], repr(exc))
                continue
        role_map[rdata["id"]] = role
        await asyncio.sleep(0.2)

    try:
        await guild.edit_role_positions(
            {role_map[d["id"]]: d.get("position", 0) for d in payload.get("roles", []) if d["id"] in role_map})
    except discord.HTTPException:
        pass

    for key, old in (payload.get("special") or {}).items():
        new = role_map.get(old)
        if new:
            gkey(guild.id, key, new.id)

    def ow_for(data):
        out = {}
        for key, perms in (data or {}).items():
            pair = discord.PermissionOverwrite.from_pair(
                discord.Permissions(perms.get("allow", 0)),
                discord.Permissions(perms.get("deny", 0)))
            if key == "everyone":
                out[everyone] = pair
            elif key.startswith("role:"):
                r = role_map.get(int(key.split(":")[1]))
                if r:
                    out[r] = pair
            elif key.startswith("member:"):
                m = guild.get_member(int(key.split(":")[1]))
                if m:
                    out[m] = pair
        return out

    cat_map = {}
    for cdata in sorted(payload.get("categories", []), key=lambda c: c.get("position", 0)):
        cat = discord.utils.get(guild.categories, name=cdata["name"])
        if cat is None:
            try:
                cat = await guild.create_category(cdata["name"],
                                                  overwrites=ow_for(cdata.get("overwrites")),
                                                  reason="template restore")
            except discord.HTTPException as exc:
                print("restore category failed", cdata["name"], repr(exc))
                continue
        cat_map[cdata["id"]] = cat
        await asyncio.sleep(0.3)

    made = {}
    for cdata in sorted(payload.get("channels", []), key=lambda c: c.get("position", 0)):
        cat = cat_map.get(cdata.get("category_id"))
        over = ow_for(cdata.get("overwrites"))
        kind = cdata.get("type", "text")
        name = cdata["name"]
        try:
            if kind == "voice":
                ch = await guild.create_voice_channel(
                    name, category=cat, overwrites=over,
                    bitrate=min(cdata.get("bitrate") or 64000, 96000),
                    user_limit=cdata.get("user_limit") or 0, reason="template restore")
            elif kind == "stage_voice":
                ch = await guild.create_stage_channel(name, category=cat, overwrites=over,
                                                      reason="template restore")
            elif kind == "forum":
                ch = await guild.create_forum_channel(name, category=cat, overwrites=over,
                                                      topic=cdata.get("topic"), reason="template restore")
            elif kind == "news":
                ch = await guild.create_text_channel(name, category=cat, overwrites=over, news=True,
                                                     topic=cdata.get("topic"), reason="template restore")
            else:
                ch = await guild.create_text_channel(
                    name, category=cat, overwrites=over, topic=cdata.get("topic"),
                    slowmode_delay=cdata.get("slowmode") or 0,
                    nsfw=cdata.get("nsfw", False), reason="template restore")
        except discord.HTTPException as exc:
            print("restore channel failed", name, repr(exc))
            continue
        made[name] = ch
        await asyncio.sleep(0.35)

    rebind(guild)

    await seed_texts(guild, made)
    try:
        await ensure_panels(guild)
        await evaluate_chefs(guild)
    except Exception as exc:
        print("post-restore refresh failed", repr(exc))
    await notify()


# ---------------------------------------------------------------- audit rebuild
def _field(entry, name, default=None):
    val = getattr(entry.target, name, None)
    if val is None:
        try:
            val = getattr(entry.changes.before, name, None)
        except Exception:
            val = None
    return default if val is None else val


def _kind_of(entry):
    kind = _field(entry, "type")
    if isinstance(kind, discord.ChannelType):
        return kind
    if isinstance(kind, int):
        try:
            return discord.ChannelType(kind)
        except ValueError:
            return discord.ChannelType.text
    if isinstance(entry.target, discord.CategoryChannel):
        return discord.ChannelType.category
    return discord.ChannelType.text


async def scan_audit(guild, action, cutoff, actor_id):
    out, before = [], None
    while True:
        try:
            entries = [e async for e in guild.audit_logs(limit=100, action=action, before=before)]
        except discord.Forbidden:
            return out
        if not entries:
            break
        stop = False
        for e in entries:
            if e.created_at < cutoff:
                stop = True
                break
            if e.user and e.user.id == actor_id and (e.reason or "") == DELETE_REASON:
                out.append(e)
        before = entries[-1]
        if stop:
            break
        await asyncio.sleep(0.4)
    return out


async def audit_rebuild(guild, progress):
    cutoff = discord.utils.utcnow() - datetime.timedelta(hours=24)
    chan_entries = await scan_audit(guild, discord.AuditLogAction.channel_delete, cutoff, guild.me.id)
    role_entries = await scan_audit(guild, discord.AuditLogAction.role_delete, cutoff, guild.me.id)
    chan_entries.reverse()
    role_entries.reverse()

    old_roles = {}
    for e in role_entries:
        name = _field(e, "name")
        if not name or discord.utils.get(guild.roles, name=name):
            continue
        try:
            role = await guild.create_role(
                name=name,
                colour=discord.Color(int(_field(e, "colour", 0)) or 0),
                hoist=bool(_field(e, "hoist", False)),
                mentionable=bool(_field(e, "mentionable", False)),
                permissions=discord.Permissions(int(_field(e, "permissions", 0)) or 0),
                reason="restore from audit log")
        except discord.HTTPException:
            continue
        old_roles[e.target.id] = role
        await asyncio.sleep(0.25)

    for key in ("chef_role", "buyers_role", "ordered_role", "admin_role", "locked_role"):
        old = gkey(guild.id, key)
        if old and int(old) in old_roles:
            gkey(guild.id, key, old_roles[int(old)].id)

    await progress(f"roles restored: **{len(old_roles)}**")

    existing_cats = {c.name: c for c in guild.categories}
    cat_map = {}
    for e in chan_entries:
        if _kind_of(e) is not discord.ChannelType.category:
            continue
        name = _field(e, "name")
        if not name:
            continue
        cat = existing_cats.get(name)
        if cat is None:
            try:
                cat = await guild.create_category(name, reason="restore from audit log")
            except discord.HTTPException:
                continue
            existing_cats[name] = cat
        cat_map[e.target.id] = cat
        await asyncio.sleep(0.3)

    made, added, skipped = {}, 0, 0
    for e in chan_entries:
        kind = _kind_of(e)
        if kind is discord.ChannelType.category:
            continue
        name = _field(e, "name")
        if not name:
            continue
        parent_id = getattr(e.target, "category_id", None)
        cat = cat_map.get(parent_id)

        clash = [c for c in guild.channels
                 if c.name.casefold() == name.casefold()
                 and (c.category == cat or cat is None)]
        if clash:
            made[name] = clash[0]
            skipped += 1
            continue

        topic = _field(e, "topic")
        try:
            if kind is discord.ChannelType.voice:
                ch = await guild.create_voice_channel(
                    name, category=cat,
                    bitrate=min(int(_field(e, "bitrate", 64000)) or 64000, 96000),
                    user_limit=int(_field(e, "user_limit", 0)) or 0,
                    reason="restore from audit log")
            elif kind is discord.ChannelType.stage_voice:
                ch = await guild.create_stage_channel(name, category=cat,
                                                      reason="restore from audit log")
            elif kind is discord.ChannelType.forum:
                ch = await guild.create_forum_channel(name, category=cat, topic=topic,
                                                      reason="restore from audit log")
            elif kind is discord.ChannelType.news:
                ch = await guild.create_text_channel(name, category=cat, topic=topic, news=True,
                                                     reason="restore from audit log")
            else:
                ch = await guild.create_text_channel(
                    name, category=cat, topic=topic,
                    slowmode_delay=int(_field(e, "slowmode", 0)) or 0,
                    nsfw=bool(_field(e, "nsfw", False)),
                    reason="restore from audit log")
        except discord.HTTPException as exc:
            print("audit restore channel failed", name, repr(exc))
            continue
        made[name] = ch
        added += 1
        await asyncio.sleep(0.35)

    rebind(guild)
    await progress(f"channels recreated: **{added}** · already present: **{skipped}**")

    await seed_texts(guild, made)
    try:
        await ensure_panels(guild)
        await evaluate_chefs(guild)
    except Exception as exc:
        print("post-restore refresh failed", repr(exc))

    return added, skipped, len(old_roles)


# ---------------------------------------------------------------- stock
def stock_all(product):
    return load_data().get("stock", {}).get(product, [])


def stock_add(product, lines):
    d = load_data()
    s = d.setdefault("stock", {}).setdefault(product, [])
    s.extend(lines)
    save_data(d)
    return len(s)


def stock_pop(product):
    d = load_data()
    s = d.get("stock", {}).get(product, [])
    if not s:
        return None
    line = s.pop(0)
    save_data(d)
    return line


def stock_push_back(product, line):
    d = load_data()
    d.setdefault("stock", {}).setdefault(product, []).insert(0, line)
    save_data(d)


def notify_all(product):
    return load_data().get("notify", {}).get(product, [])


def notify_add(product, uid):
    d = load_data()
    n = d.setdefault("notify", {}).setdefault(product, [])
    if uid not in n:
        n.append(uid)
    save_data(d)


def notify_clear(product):
    d = load_data()
    d.setdefault("notify", {})[product] = []
    save_data(d)


def purchases_of(uid):
    return load_data().get("purchases", {}).get(str(uid), [])


def purchase_add(uid, product, line):
    d = load_data()
    d.setdefault("purchases", {}).setdefault(str(uid), []).append(
        {"product": product, "line": line})
    save_data(d)


def orders_all():
    return load_data().get("auto_orders", {})


def order_set(note, payload):
    d = load_data()
    d.setdefault("auto_orders", {})[note] = payload
    save_data(d)


def order_get(note):
    return orders_all().get(note)


def seed_stock(product):
    if stock_all(product):
        return 0
    good = [l for l in SEED_STOCK[product] if parse_line(product, l)]
    return len(stock_add(product, good))


# ---------------------------------------------------------------- parse / mask
def mask(s):
    s = (s or "").strip()
    if not s:
        return "—"
    keep = max(1, len(s) // 2)
    return s[:keep] + "•" * (len(s) - keep)


def parse_line(product, raw):
    parts = [p.strip() for p in raw.strip().split("|")]
    if len(parts) < PRODUCTS[product]["min_fields"]:
        return None
    return parts


def preview(product, line):
    p = parse_line(product, line)
    if not p:
        return "`malformed`"
    if product == "doordash":
        return f"`{mask(p[0])}` · `{mask(p[1])}`"
    if product == "tacobell":
        return f"`{mask(p[0])}` · {p[1]}"
    return f"`{mask(p[0])}` · {p[2].split(':')[0]}"


def reward_of(product, line):
    p = parse_line(product, line)
    if not p:
        return "—"
    if product == "tacobell":
        return p[1]
    if product == "cfa":
        return p[2].split(":")[0]
    return p[3] if len(p) > 3 else "40%"


# ---------------------------------------------------------------- helpers
def logo():
    return discord.File(LOGO, filename=LOGO)


def money(raw):
    return float(raw.replace("$", "").replace(",", "").strip())


def payout(total):
    return max(10.0, round(total * 0.5, 2))


def chef_role(guild):
    """Resolve the chef role: name first, then hard ID, then stored ID."""
    role = discord.utils.get(guild.roles, name=CHEF_ROLE_NAME)
    if role is None:
        role = guild.get_role(CHEF_ROLE_ID)
    if role is None:
        stored = gkey(guild.id, "chef_role")
        if stored:
            role = guild.get_role(int(stored))
    if role is not None and str(gkey(guild.id, "chef_role")) != str(role.id):
        gkey(guild.id, "chef_role", role.id)
    return role


def buyers_role(guild):
    role = discord.utils.get(guild.roles, name="foodplug")
    if role is None:
        role = guild.get_role(BUYERS_ROLE_ID)
    return role


def ordered_role(guild):
    role = discord.utils.get(guild.roles, name="buyer")
    if role is None:
        role = guild.get_role(ORDERED_ROLE_ID)
    return role


def admin_role_id(guild):
    return role_id(guild, "admin_role", ADMIN_ROLE_ID)


def locked_role_id(guild):
    rid = role_id(guild, "locked_role", LOCKED_ROLE_ID)
    if guild.get_role(rid) is None and guild.get_role(LOCKED_ROLE_ID):
        return LOCKED_ROLE_ID
    return rid


def is_admin(member, guild):
    return (member.guild_permissions.administrator
            or any(r.id == admin_role_id(guild) for r in member.roles))


def is_chef(member, guild):
    role = chef_role(guild)
    return bool(role and role in member.roles) or member.guild_permissions.administrator


def chef_members(guild):
    """Everyone holding the chef role. Presence never gates membership."""
    role = chef_role(guild)
    if not role:
        return []
    return [m for m in role.members if not m.bot]


def available_chefs(guild):
    """Who shows on the board. Empty whenever the shop isn't open."""
    if state_of(guild) != "open":
        return []

    members = chef_members(guild)
    if not members:
        return []

    live = [m for m in members if m.status in ON_DUTY_STATES]
    if live:
        return live

    # Presence cache cold or intent off — never claim there's no chef while chefs exist.
    return members


def online_chefs(guild):
    return available_chefs(guild)


def is_ticket(ctx):
    return bool(ctx.channel.category and ctx.channel.category.name == "TICKETS"
                and ticket_get(ctx.channel.id))


def base_embed(title, desc=""):
    e = discord.Embed(title=title, description=desc, color=COLOR)
    e.set_thumbnail(url=f"attachment://{LOGO}")
    return e


def is_locked(member, guild):
    if state_of(guild) == "open":
        return False
    rid = locked_role_id(guild)
    return any(r.id == rid for r in member.roles)


async def block_if_locked(itx):
    if not is_locked(itx.user, itx.guild):
        return False
    await itx.response.send_message("🔒 Ordering is locked while chefs are offline.", ephemeral=True)
    return True


def setup_overwrites(guild, kind, chefs, buyers, me):
    everyone = guild.default_role
    if kind == "verify":
        ow = {everyone: discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                                    read_message_history=True)}
    else:
        ow = {everyone: discord.PermissionOverwrite(view_channel=False)}
    if buyers and kind != "tickets":
        ow[buyers] = discord.PermissionOverwrite(view_channel=True, read_message_history=True,
                                                 add_reactions=True)
    if chefs:
        ow[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                read_message_history=True, attach_files=True,
                                                manage_messages=True, add_reactions=True)
    ow[me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True,
                                         manage_messages=True, embed_links=True, attach_files=True)
    return ow


# ---------------------------------------------------------------- watermark
FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
)


def _font(size):
    from PIL import ImageFont
    for path in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def watermark(data):
    from PIL import Image, ImageDraw

    img = Image.open(io.BytesIO(data)).convert("RGBA")
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    text = "Munchies 50% off"

    target = img.width * 0.85
    size = 24
    while size < img.width:
        f = _font(size)
        if draw.textlength(text, font=f) >= target:
            break
        size += 4

    f = _font(size)
    width = draw.textlength(text, font=f)
    try:
        bbox = f.getbbox(text)
        height = bbox[3] - bbox[1]
        top = bbox[1]
    except Exception:
        height = size
        top = 0

    x = (img.width - width) / 2
    y = (img.height - height) / 2 - top

    draw.text((x + 5, y + 5), text, font=f, fill=(0, 0, 0, 130))
    draw.text((x, y), text, font=f, fill=(255, 255, 255, 200))

    out = Image.alpha_composite(img, layer).convert("RGB")
    buf = io.BytesIO()
    out.save(buf, "PNG")
    buf.seek(0)
    return buf


# ---------------------------------------------------------------- oauth
def authorize_url(nonce):
    params = {
        "client_id": CLIENT_ID or "",
        "redirect_uri": OAUTH_REDIRECT,
        "response_type": "code",
        "scope": "identify guilds.join",
        "state": nonce,
        "prompt": "consent",
    }
    return "https://discord.com/oauth2/authorize?" + urllib.parse.urlencode(params)


async def token_valid(uid):
    entry = token_get(uid)
    if not entry:
        return None
    if entry.get("expires", 0) > time.time() + 60:
        return entry.get("access")

    refresh = entry.get("refresh")
    if not refresh:
        return None

    try:
        async with bot.oauth.post(TOKEN_URL, data={
            "client_id": CLIENT_ID or "",
            "client_secret": CLIENT_SECRET or "",
            "grant_type": "refresh_token",
            "refresh_token": refresh,
        }, headers={"Content-Type": "application/x-www-form-urlencoded"}) as r:
            if r.status != 200:
                return None
            fresh = await r.json()
    except Exception:
        return None

    token_set(uid, {
        "access": fresh.get("access_token"),
        "refresh": fresh.get("refresh_token", refresh),
        "expires": time.time() + fresh.get("expires_in", 604800),
        "user": entry.get("user"),
    })
    return fresh.get("access_token")


def page(title, body, ok=True):
    colour = "#3BA55D" if ok else "#B71C1C"
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{BRAND}</title>
<style>
body{{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;
background:#1e1f22;color:#f2f3f5;font-family:system-ui,sans-serif;text-align:center}}
.card{{padding:48px 40px;border-radius:16px;background:#2b2d31;border-top:4px solid {colour};max-width:420px}}
h1{{font-size:22px;margin:0 0 12px}}p{{margin:0;color:#b5bac1;line-height:1.5}}
</style></head><body><div class="card"><h1>{title}</h1><p>{body}</p></div></body></html>"""
    return web.Response(text=html, content_type="text/html")


async def route_index(request):
    return page("Munchies", "Verification service is running.", True)


async def route_verify(request):
    gid = request.query.get("guild")
    if not gid or not gid.isdigit():
        return page("Missing server", "Open the verify button inside the server.", False)
    if not PUBLIC_BASE:
        return page("Not configured", "PUBLIC_BASE is not set on the bot.", False)
    nonce = secrets.token_urlsafe(18)
    bot.oauth_states[nonce] = (int(gid), time.time())
    raise web.HTTPFound(authorize_url(nonce))


async def route_callback(request):
    if request.query.get("error"):
        return page("Cancelled", "You closed the prompt. Press Verify again.", False)

    code = request.query.get("code")
    state = request.query.get("state")
    entry = bot.oauth_states.pop(state, None) if state else None
    if not code or not entry:
        return page("Link expired", "That verify link is stale. Press the button again.", False)

    guild_id, _ = entry
    guild = bot.get_guild(guild_id)
    if not guild:
        return page("Server missing", "The bot isn't in that server anymore.", False)

    try:
        async with bot.oauth.post(TOKEN_URL, data={
            "client_id": CLIENT_ID or "",
            "client_secret": CLIENT_SECRET or "",
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": OAUTH_REDIRECT,
        }, headers={"Content-Type": "application/x-www-form-urlencoded"}) as r:
            if r.status != 200:
                print("token exchange failed", r.status, await r.text())
                return page("Failed", "Discord rejected the code. Try again.", False)
            tok = await r.json()

        async with bot.oauth.get(ME_URL, headers={"Authorization": f"Bearer {tok['access_token']}"}) as r:
            if r.status != 200:
                return page("Failed", "Couldn't read your Discord profile.", False)
            me = await r.json()
    except Exception as exc:
        print("callback failed", repr(exc))
        return page("Failed", "Something broke. Try again.", False)

    uid = int(me["id"])
    token_set(uid, {
        "access": tok["access_token"],
        "refresh": tok.get("refresh_token"),
        "expires": time.time() + tok.get("expires_in", 604800),
        "user": me.get("username"),
    })

    role = buyers_role(guild)
    try:
        member = guild.get_member(uid)
        if not member:
            member = await guild.add_member(discord.Object(id=uid), tok["access_token"])
        if role and member and role not in member.roles:
            await member.add_roles(role, reason="verified")
    except discord.HTTPException as exc:
        print("verify grant failed", repr(exc))

    return page("Verified", "You're in. Head back to Discord — every channel is unlocked.", True)


# ---------------------------------------------------------------- embeds
def state_of(guild):
    return gkey(guild.id, "state") or "open"


def chef_line(guild, chefs):
    return "\n".join(f"👨‍🍳 <@{c.id}> — Fast · direct & Uber Eats only · 1 order(s)" for c in chefs)


def build_status(guild):
    emoji, label, line, sub = STATES[state_of(guild)]
    order = gkey(guild.id, "order_channel") or 0
    ann = gkey(guild.id, "announce_channel") or 0
    chefs = available_chefs(guild)
    open_now = state_of(guild) == "open"

    e = base_embed(f"{emoji} {BRAND.upper()}",
                   f"**ORDER HERE • {label}**\n\n{line}\n{sub.format(order=f'<#{order}>', ann=ann)}")

    if chefs:
        value = chef_line(guild, chefs)
    elif open_now:
        value = "*No chef available*"
    else:
        value = "*Shop closed — no chefs listed*"
    e.add_field(name="👨‍🍳 AVAILABLE CHEFS", value=value, inline=False)

    if chefs:
        footer_line = f"**{len(chefs)} chef{'s' if len(chefs) != 1 else ''} available now**"
    elif open_now:
        footer_line = "**No chef available**"
    else:
        footer_line = "**Shop closed**"
    e.add_field(name="\u200b", value=footer_line, inline=False)

    e.set_footer(text=f"{BRAND} • status")
    return e


def build_chefboard(guild):
    chefs = available_chefs(guild)
    open_now = state_of(guild) == "open"

    e = base_embed("👨‍🍳 CHEFS ON DUTY")
    if chefs:
        e.description = chef_line(guild, chefs)
    elif open_now:
        e.description = "**No chef available**\nA chef appears here the moment one is on duty."
    else:
        e.description = "**Shop closed**\nChefs are listed again as soon as the shop opens."
    e.set_footer(text=f"{BRAND} • {len(chefs)} available")
    return e


def build_verify(guild):
    e = base_embed("✅ VERIFICATION",
                   "**Verify to unlock the server.**\n\n"
                   "Press **Verify** below, approve the Discord prompt, and every channel opens up. "
                   "You only do this once.")
    e.set_footer(text=f"{BRAND} • verify")
    return e


def build_panel(guild):
    emoji, label = STATES[state_of(guild)][:2]
    e = base_embed("ORDER HERE",
                   f"{emoji} **{label}**\n\n"
                   "Pick a restaurant, then choose **Direct Order** or **Uber Eats**.\n\n"
                   "🍟 **50% OFF • DIRECT + UBER EATS**\n"
                   "**Direct:** 50% off every order.\n"
                   "**Uber Eats:** 50% off · $14.00 minimum.\n\n"
                   "**QUICK STEPS**\n"
                   "1. Pick a restaurant.\n"
                   "2. Choose **Direct Order** or **Uber Eats**, then fill in the form.\n"
                   "3. Send a cart screenshot in your ticket.\n"
                   "4. A chef claims it.\n"
                   "5. Pay the amount your chef quotes.")
    e.set_footer(text=f"{BRAND} • order here • {label.lower()}")
    return e


def build_pricing():
    e = base_embed("PRICING",
                   "**50% OFF EVERYTHING**\n\n"
                   "Every order is 50% off. No coupon, no minimum spend, no games.\n\n"
                   "• Direct order — 50% off, minimum **$10.00**\n"
                   "• Uber Eats — 50% off, minimum **$10.00**, $14.00 order minimum\n"
                   "• Anything under $20.00 is a flat **$10.00**\n\n"
                   "Use **Check Price** and the bot tells you exactly what you pay.")
    e.set_footer(text=f"{BRAND} • pricing")
    return e


def build_menu(guild):
    total = len(DELIVERY_STORES) + len(PICKUP_STORES)
    open_now = state_of(guild) == "open"
    dot = "🟢" if open_now else "🔴"
    word = "open" if open_now else "closed"

    e = base_embed("🍔 Munchies — Supported Stores",
                   "These are the **only** stores that work with Munchies. "
                   "Any other store **won't be accepted**.\n\n"
                   f"{dot} Munchies is **{word}** • {total} stores • **50% off every order**")

    half = (len(DELIVERY_STORES) + 1) // 2
    left = "\n".join(f"{emo} {name}" for emo, name in DELIVERY_STORES[:half])
    right = "\n".join(f"{emo} {name}" for emo, name in DELIVERY_STORES[half:])

    e.add_field(name=f"🍔 **Delivery & Pickup • {len(DELIVERY_STORES)}**", value="\u200b", inline=False)
    e.add_field(name="\u200b", value=left, inline=True)
    e.add_field(name="\u200b", value=right, inline=True)

    e.add_field(name=f"🛍️ **Pickup Only • {len(PICKUP_STORES)}**",
                value="   ".join(f"{emo} {name}" for emo, name in PICKUP_STORES), inline=False)

    e.set_footer(text=f"{BRAND} • All sales are final • Driver tip is never discounted")
    return e


def build_restaurants(guild):
    return build_menu(guild)


def build_shop(product):
    cfg = PRODUCTS[product]
    stock = stock_all(product)

    e = base_embed(f"{cfg['emoji']} {cfg['label']}",
                   f"**Account price:** `${cfg['price']:,.2f}` · {cfg['short']}\n"
                   f"**Sign-in OTP:** live — pull a fresh code from **My accounts**\n\n"
                   f"**Stock: {len(stock)}**")
    if stock:
        e.add_field(name="In stock",
                    value="\n".join(preview(product, l) for l in stock[:8])
                    + (f"\n*+{len(stock) - 8} more*" if len(stock) > 8 else ""),
                    inline=False)
    else:
        e.add_field(name="In stock", value="**Out of stock** — hit Notify me and you'll be pinged.",
                    inline=False)

    e.add_field(name="How it works", value=(
        f"1. **Buy account** — send the exact amount to `{CASHAPP_TAG}` with the note the bot gives you.\n"
        "2. The account is DM'd to you the second you confirm.\n"
        "3. Need a login code? **My accounts** → pull a fresh OTP.\n\n"
        "⚠️ **No note = no account.** Payments without a note are lost."), inline=False)
    e.set_footer(text=f"{BRAND} • shop • {product}")
    return e


def build_payinfo():
    e = base_embed("💳 PAYMENT METHODS",
                   f"**Cash App (preferred — instant)**\n`{CASHAPP_TAG}`\n"
                   "Always send the exact amount **and the note the bot gives you**.\n\n"
                   f"**Venmo**\n`{VENMO_TAG}`\n\n"
                   f"**Zelle**\n`{ZELLE_TAG}`\n\n"
                   f"**Apple Pay**\n`{APPLEPAY_TAG}`\n\n"
                   "Venmo / Zelle / Apple Pay go through a sales ticket — a chef confirms and delivers manually.\n\n"
                   "⚠️ **Cash App payments without a note are lost.** No note, no account.")
    e.set_footer(text=f"{BRAND} • payment info")
    return e


def build_howtoorder(guild):
    def ref(name, fallback):
        ch = discord.utils.get(guild.text_channels, name=name)
        return ch.mention if ch else f"`#{fallback}`"

    menu = ref("menu", "menu")
    order = ref("order-here", "order-here")
    vouches = ref("vouches", "vouches")

    e = base_embed("🍔 How to Place an Order",
                   f"Everything you need to know to get started with {BRAND}.")
    e.add_field(name="🔷 Step 1 — Start a Group Order on UberEats", value=(
        "1. Open the **UberEats** app\n"
        f"2. Pick your restaurant *(check {menu} for supported stores)*\n"
        "3. Tap the **cart icon** at the bottom\n"
        "4. Tap **\"Start group order\"**\n"
        "5. Add your items to the cart"), inline=False)
    e.add_field(name="🔗 Step 2 — Get Your Group Link", value=(
        "1. After starting the group order, tap **Share**\n"
        "2. Copy the link — it looks like:\n"
        "`ubereats.com/group-order/...`\n"
        "3. Make sure your cart is set to **Pickup** if ordering from a Pickup Only store"),
        inline=False)
    e.add_field(name=f"🍔 Step 3 — Place Your Order with {BRAND}", value=(
        f"1. Head to {order}\n"
        "2. Paste your group link\n"
        "3. Include your **address** *(if delivery)* and any extra notes\n"
        "4. A **chef** will confirm and process your order"), inline=False)
    e.add_field(name="❓ Troubleshooting", value=(
        "**Link expired?** — Start a new group order and re-share\n"
        f"**Store not supported?** — Check the full list in {menu}\n"
        f"**Issue with your order?** — Use the support button in {order}"), inline=False)
    e.add_field(name="\u200b", value=f"After your order is done, drop a vouch in {vouches} to earn XP.",
                inline=False)
    e.set_footer(text=f"{BRAND} • how to order")
    return e


def build_rewards_board(guild):
    data = invites_all(guild.id)
    rows = sorted(data.items(), key=lambda kv: -len(kv[1].get("invited", [])))
    top = len(rows[0][1]["invited"]) if rows else 0

    e = base_embed("🏆 BIGBACK REWARD TALLY",
                   "**Invites → what you unlock.** Bars show the current server leader.\n"
                   "Rewards stack on top of the 50% off. Nothing is capped.")
    for need, desc, tag in MILESTONES:
        reached = top >= need
        filled = round(min(top, need) / need * 12)
        e.add_field(
            name=f"{'✅' if reached else '▫️'} **{need} invites** — {tag}",
            value=f"`{'█' * filled}{'░' * (12 - filled)}` {min(top, need)}/{need}\n{desc}",
            inline=False)

    lines = []
    for i, (uid, info) in enumerate(rows[:10], 1):
        m = guild.get_member(int(uid))
        lines.append(f"`#{i}` {m.mention if m else f'<@{uid}>'} — **{len(info['invited'])}** invite(s)")
    e.add_field(name="📊 LEADERBOARD",
                value="\n".join(lines) or "*Nothing tracked yet — be the first.*", inline=False)
    e.set_footer(text=f"{BRAND} • rewards")
    return e


async def refresh_rewards(guild):
    if not guild:
        return
    await safe_upsert(guild, "rewards_message", "rewards_channel", "rewards",
                      lambda f: f.endswith(f"{BRAND} • rewards"), build_rewards_board)


async def refresh_shop(guild, product):
    if not guild:
        return False
    ch = guild.get_channel(gkey(guild.id, f"shop_{product}_channel") or 0) \
        or discord.utils.get(guild.text_channels, name=PRODUCTS[product]["channel"])
    if not ch:
        print("no shop channel for", product)
        return False
    gkey(guild.id, f"shop_{product}_channel", ch.id)

    footer = f"{BRAND} • shop • {product}"
    found = None
    async for m in ch.history(limit=60):
        if m.author.id == guild.me.id and m.embeds and (m.embeds[0].footer.text or "") == footer:
            found = m
            break

    if found:
        try:
            await found.edit(embed=build_shop(product), attachments=[logo()], view=ShopView(product))
            return True
        except discord.HTTPException as exc:
            print("shop edit failed", product, repr(exc))

    try:
        await ch.send(embed=build_shop(product), file=logo(), view=ShopView(product))
        return True
    except discord.HTTPException as exc:
        print("shop post failed", product, repr(exc))
    return False


async def refresh_all_shops(guild):
    out = {}
    for product in PRODUCTS:
        out[product] = await refresh_shop(guild, product)
    return out


async def announce_invite(guild, inviter, member, count):
    ch = guild.get_channel(gkey(guild.id, "invites_channel") or 0)
    if not ch:
        return
    e = base_embed("📨 INVITE TRACKED",
                   f"**{inviter.display_name}** is now at **{count}** invite{'s' if count != 1 else ''}.\n"
                   f"They invited {member.mention}.")
    nxt = next(((n, d) for n, d, _ in MILESTONES if n > count), None)
    e.add_field(name="Next reward",
                value=f"{nxt[0] - count} more invite(s) → **{nxt[1]}**" if nxt
                else "Max tier reached — everything unlocked.", inline=False)
    e.set_footer(text=f"{BRAND} • {count} invite(s)")
    await ch.send(embed=e, file=logo())

    if count in [n for n, _, _ in MILESTONES]:
        tier = next(d for n, d, _ in MILESTONES if n == count)
        celebrate = base_embed("🎉 MILESTONE HIT",
                               f"{inviter.mention} just hit **{count} invites** and unlocked **{tier}**.")
        celebrate.set_footer(text=f"{BRAND} • milestone")
        await ch.send(embed=celebrate, file=logo())


async def grant_milestones(guild, member, count):
    for need, _, _ in MILESTONES:
        if count < need:
            continue
        role = discord.utils.get(guild.roles, name=f"Reward • {need}")
        if role and role not in member.roles:
            try:
                await member.add_roles(role, reason=f"invite milestone {need}")
            except discord.HTTPException:
                pass


async def build_rewards(guild, ro, merge):
    cat = discord.utils.get(guild.categories, name=REWARD_CATEGORY)
    if not cat:
        cat = await guild.create_category(REWARD_CATEGORY, overwrites=merge({}),
                                          reason="reward system setup")
    else:
        await cat.edit(overwrites=merge({}), reason="reward system setup")

    made = {}
    for name in REWARD_CHANNELS:
        ch = discord.utils.find(lambda c: c.name == name and c.category == cat, guild.text_channels)
        if not ch:
            ch = await guild.create_text_channel(name, category=cat, overwrites=merge(ro),
                                                 topic=f"{BRAND} • rewards • {name}",
                                                 reason="reward system setup")
        else:
            await ch.edit(overwrites=merge(ro), reason="reward system setup")
        made[name] = ch

    gkey(guild.id, "rewards_channel", made["rewards"].id)
    gkey(guild.id, "invites_channel", made["invites"].id)

    for need, _, _ in MILESTONES:
        rname = f"Reward • {need}"
        r = discord.utils.get(guild.roles, name=rname)
        if not r:
            await guild.create_role(name=rname, colour=discord.Color(COLOR),
                                    mentionable=False, reason="reward tier")
        else:
            await r.edit(colour=discord.Color(COLOR), reason="reward tier")

    faq = made["faq"]
    if not [m async for m in faq.history(limit=1)]:
        msg = await faq.send(embed=base_embed(
            "🎁 REWARDS FOR BIGBACKS",
            "**The biggest discounts in this server aren't bought. They're earned.**\n\n"
            "Every person you pull into Munchies is a permanent mark on your tally. Invite them, "
            "and once they're in, push us outside the server too — group chats, other servers, "
            "TikTok, Twitter, wherever you eat. Real invites count, and they stack on top of the 50%.\n\n"
            "**WHAT IT GETS YOU**\n"
            "• **10% extra off** every order at 10 invites\n"
            "• **Free orders** start at 20 and keep climbing\n"
            "• **3x free orders + a mystery prize** at the top tiers\n"
            "• **$25 cash** plus a **5x free order** run at 80\n\n"
            "**HOW IT WORKS**\n"
            "1. Run **`!myinvite`** in the invites channel — the bot DMs your personal link.\n"
            "2. Send it to people who actually order food.\n"
            "3. Every join is logged automatically with who joined on your link.\n"
            "4. Your tally updates the second it lands — no screenshots, no claiming.\n\n"
            "**RULES**\n"
            "• Alt accounts and invite-farming don't count.\n"
            "• People have to stay in the server for the invite to hold.\n"
            "• Rewards apply per order, one reward per order.\n"
            "• Promoting for us outside the server counts too — prove it to a chef.\n\n"
            "**This is the cheapest food in here and the only way to get it free. Start inviting.**"),
            file=logo())
        try:
            await msg.pin()
        except discord.HTTPException:
            pass

    inv = made["invites"]
    if not [m async for m in inv.history(limit=1)]:
        msg = await inv.send(embed=base_embed(
            "📨 INVITE TRACKER",
            "Every invite gets logged here — who invited, who joined, running total.\n\n"
            "**Type `!myinvite` to get your link.** It's yours, it never expires, and every join on it "
            "is credited to you automatically.\n\n"
            "`!invites` — check your own tally\n"
            "`!invites @user` — check someone else's"), file=logo())
        try:
            await msg.pin()
        except discord.HTTPException:
            pass

    await refresh_rewards(guild)
    return made


async def personal_invite(guild, member):
    try:
        existing = [i for i in await guild.invites()
                    if i.inviter and i.inviter.id == member.id and i.max_age == 0]
    except Exception:
        existing = []
    if existing:
        return max(existing, key=lambda i: i.uses)

    ch = guild.get_channel(gkey(guild.id, "invites_channel") or 0) \
        or discord.utils.get(guild.text_channels, name="invites") \
        or guild.system_channel or guild.text_channels[0]
    return await ch.create_invite(max_age=0, max_uses=0, unique=True,
                                  reason=f"reward invite for {member}")


# ---------------------------------------------------------------- chef watch
async def set_no_chef_notice(guild, chan_key, chan_name, on):
    ch = guild.get_channel(gkey(guild.id, chan_key) or 0) \
        or discord.utils.get(guild.text_channels, name=chan_name)
    if not ch:
        return
    key = f"{chan_key}_notice"
    mid = gkey(guild.id, key)

    if on:
        e = base_embed("🚫 NO CHEF ON DUTY",
                       NO_CHEF_TEXT + f"\n\n*checked <t:{int(discord.utils.utcnow().timestamp())}:R>*")
        e.set_footer(text=f"{BRAND} • chef watch")
        if mid:
            try:
                await ch.get_partial_message(int(mid)).edit(embed=e)
                return
            except (discord.NotFound, discord.HTTPException):
                pass
        try:
            msg = await ch.send(embed=e, file=logo())
        except discord.HTTPException:
            return
        gkey(guild.id, key, msg.id)
    elif mid:
        try:
            await ch.get_partial_message(int(mid)).delete()
        except (discord.NotFound, discord.HTTPException):
            pass
        gkey(guild.id, key, 0)


async def evaluate_chefs(guild):
    if not guild:
        return
    chefs = available_chefs(guild)
    await refresh_boards(guild)

    show_notice = state_of(guild) == "open" and not chefs
    for chan_key, chan_name in WATCH_CHANNELS:
        await set_no_chef_notice(guild, chan_key, chan_name, show_notice)
    return len(chefs)


async def chef_watch_loop():
    await bot.wait_until_ready()
    while not bot.is_closed():
        for guild in bot.guilds:
            try:
                await evaluate_chefs(guild)
            except Exception as exc:
                print("chef watch failed", repr(exc))
        await asyncio.sleep(CHEF_WATCH_SECONDS)


# ---------------------------------------------------------------- api
async def api_post(path, payload):
    if not bot.api:
        return 0, {"error": "no session"}
    async with bot.api.post(f"{OHMYOTP_BASE}{path}", json=payload,
                            timeout=aiohttp.ClientTimeout(total=30)) as r:
        raw = await r.text()
        try:
            return r.status, json.loads(raw)
        except json.JSONDecodeError:
            return r.status, {"raw": raw}


def api_lines(data):
    for key in ("lines", "accounts", "result", "data", "results"):
        val = data.get(key)
        if isinstance(val, list) and val:
            return [v if isinstance(v, str) else "|".join(str(x) for x in v.values()) for v in val]
    return []


async def pull_otp(product, target):
    status, data = await api_post("/getloginotp",
                                  {"Service": PRODUCTS[product]["otp"], "EmailorPhoneNumber": target})
    for key in ("otp", "code", "login_otp", "token", "LoginOTP"):
        if data.get(key):
            return str(data[key])
    return None


# ---------------------------------------------------------------- delivery
def ddg_dm(line):
    p = [x.strip() for x in line.split("|")] + ["", "", "", ""]
    e = base_embed("🥡 DOORDASH ACCOUNT",
                   f"**Email**\n`{p[0]}`\n**Password**\n`{p[1]}`\n**Phone**\n`{p[2]}`")
    e.add_field(name="Promo", value=f"**{p[3] or '40%'}** — applied at checkout", inline=True)
    e.add_field(name="Setup — do this first", value=(
        "1. Open DoorDash in **Safari**\n"
        "2. Turn **Advanced Tracking** on\n"
        "3. Clear history + website data\n"
        "4. Use a **new VCC**, never a used card"), inline=False)
    e.set_footer(text=f"{BRAND} • doordash")
    return e


def taco_dm(line):
    p = [x.strip() for x in line.split("|")] + [""]
    e = base_embed("🌮 TACO BELL ACCOUNT", f"**Email**\n`{p[0]}`")
    e.add_field(name="Reward", value=f"**{p[1]}**", inline=False)
    e.add_field(name="Login", value="Email only — tap **Get OTP** below or run `!otp` in DMs.", inline=False)
    e.set_footer(text=f"{BRAND} • taco bell")
    return e


def cfa_dm(line):
    p = [x.strip() for x in line.split("|")] + ["", "", ""]
    e = base_embed("🐔 CHICK-FIL-A ACCOUNT",
                   f"**Email**\n`{p[0]}`\n**Password**\n`{p[1]}`")
    reward, _, exp = p[2].partition(":")
    e.add_field(name="Reward", value=f"**{reward}**", inline=True)
    if exp:
        e.add_field(name="Expires", value=exp, inline=True)
    e.add_field(name="Login", value="Tap **Get OTP** below or run `!otp` in DMs.", inline=False)
    e.set_footer(text=f"{BRAND} • chick-fil-a")
    return e


DM_BUILDERS = {"doordash": ddg_dm, "tacobell": taco_dm, "cfa": cfa_dm}


async def deliver(bot_user, product, line):
    try:
        await bot_user.send(embed=DM_BUILDERS[product](line), file=logo(),
                            view=OTPButton(product, parse_line(product, line)[0]))
        return True
    except discord.Forbidden:
        return False


# ---------------------------------------------------------------- auto views
class BuyButton(discord.ui.Button):
    def __init__(self, product, label, key, style, emoji):
        super().__init__(label=label, emoji=emoji, style=style, custom_id=f"shop:{key}:{product}")
        self.product = product
        self.key = key

    async def callback(self, itx):
        product = self.product
        if not stock_all(product):
            return await itx.response.send_message(
                "Out of stock right now — hit **Notify me** and you'll be pinged.", ephemeral=True)

        d = load_data()
        d["order_seq"] = d.get("order_seq", 0) + 1
        seq = d["order_seq"]
        save_data(d)
        note = f"{BRAND[:3].upper()}-{itx.user.id % 10000:04d}-{seq:04d}"

        order_set(note, {"user": itx.user.id, "product": product, "price": PRODUCTS[product]["price"],
                         "note": note, "status": "awaiting", "ts": int(itx.created_at.timestamp())})

        e = base_embed(f"{PRODUCTS[product]['emoji']} PAY FOR {PRODUCTS[product]['label'].upper()}",
                       f"**Amount**\n`${PRODUCTS[product]['price']:,.2f}`\n\n"
                       f"**Send to**\n`{CASHAPP_TAG}`\n\n"
                       f"**NOTE — copy this exactly**\n`{note}`\n\n"
                       "Cash App → enter the amount → paste the note in the **For** field → send.\n"
                       "Then tap **I've sent it**.")
        e.set_footer(text=f"{BRAND} • {note}")
        await itx.response.send_message(embed=e, file=logo(), ephemeral=True,
                                        view=ConfirmView(note))


class ConfirmView(discord.ui.View):
    def __init__(self, note):
        super().__init__(timeout=1800)
        self.note = note

    @discord.ui.button(label="I've sent it", emoji="✅", style=discord.ButtonStyle.success,
                       custom_id="auto:confirm")
    async def confirm(self, itx, button):
        order = order_get(self.note)
        if not order:
            return await itx.response.send_message("That order expired. Buy again.", ephemeral=True)
        if order["user"] != itx.user.id:
            return await itx.response.send_message("That's someone else's order.", ephemeral=True)
        if order["status"] != "awaiting":
            return await itx.response.send_message(f"Already **{order['status']}**.", ephemeral=True)

        await itx.response.defer(ephemeral=True, thinking=True)
        await fulfill(itx.guild, self.note)
        await itx.followup.send("Delivered to your DMs. Use **My accounts** if you need a login code.",
                                ephemeral=True)


class NotifyButton(discord.ui.Button):
    def __init__(self, product):
        super().__init__(label="Notify me", emoji="🔔", style=discord.ButtonStyle.secondary,
                         custom_id=f"shop:notify:{product}")
        self.product = product

    async def callback(self, itx):
        notify_add(self.product, itx.user.id)
        await itx.response.send_message("You'll be pinged when this is restocked.", ephemeral=True)


class MyAccountsButton(discord.ui.Button):
    def __init__(self, product):
        super().__init__(label="My accounts", style=discord.ButtonStyle.secondary,
                         custom_id=f"shop:mine:{product}")
        self.product = product

    async def callback(self, itx):
        mine = [x for x in purchases_of(itx.user.id) if x["product"] == self.product]
        if not mine:
            return await itx.response.send_message("You haven't bought this one yet.", ephemeral=True)
        view = discord.ui.View(timeout=300)
        view.add_item(OTPAccountSelect(self.product, mine[-25:]))
        await itx.response.send_message("Pick an account to pull a fresh login code.",
                                        view=view, ephemeral=True)


class CashAppButton(discord.ui.Button):
    def __init__(self, product):
        super().__init__(label="Cash App", emoji="💵", style=discord.ButtonStyle.primary,
                         custom_id=f"shop:cash:{product}")
        self.product = product

    async def callback(self, itx):
        cfg = PRODUCTS[self.product]
        e = base_embed("💵 CASH APP", f"**Send to**\n`{CASHAPP_TAG}`\n\n"
                                      f"**Amount** — `${cfg['price']:,.2f}`\n\n"
                                      "Tap **Buy account** first, the bot gives you a unique note. "
                                      "Paste that note in the **For** field and send.\n\n"
                                      "⚠️ **No note = no account.**")
        e.set_footer(text=f"{BRAND} • cash app")
        await itx.response.send_message(embed=e, file=logo(), ephemeral=True)


class SalesTicketButton(discord.ui.Button):
    def __init__(self, product):
        super().__init__(label="Sales ticket", emoji="🎫", style=discord.ButtonStyle.secondary,
                         custom_id=f"shop:ticket:{product}")
        self.product = product

    async def callback(self, itx):
        cfg = PRODUCTS[self.product]
        ch = await open_ticket(itx, f"{cfg['emoji']} AUTO — {cfg['label'].upper()}", [
            ("Product", cfg["label"]),
            ("Price", f"${cfg['price']:,.2f}"),
            ("Stock", str(len(stock_all(self.product))))])
        await itx.response.send_message(f"Ticket opened → <#{ch.id}>.", ephemeral=True)


class ShopView(discord.ui.View):
    def __init__(self, product):
        super().__init__(timeout=None)
        price = PRODUCTS[product]["price"]
        self.add_item(BuyButton(product, f"Buy account — ${price:,.2f}", "buy",
                                discord.ButtonStyle.success, "🛒"))
        self.add_item(MyAccountsButton(product))
        self.add_item(CashAppButton(product))
        self.add_item(SalesTicketButton(product))
        self.add_item(NotifyButton(product))


class OTPButton(discord.ui.View):
    def __init__(self, product, email):
        super().__init__(timeout=None)
        self.add_item(OTPFetchButton(product, email))


class OTPFetchButton(discord.ui.Button):
    def __init__(self, product, email):
        super().__init__(label="Get OTP", emoji="🔑", style=discord.ButtonStyle.success,
                         custom_id=f"otp:get:{email}")
        self.product = product
        self.email = email

    async def callback(self, itx):
        await itx.response.defer(thinking=True)
        code = await pull_otp(self.product, self.email)
        if not code:
            return await itx.followup.send("No code yet — request it on the site, then tap again.")
        await itx.followup.send(embed=base_embed("🔑 LOGIN CODE", f"**{code}**\nfor `{self.email}`"), file=logo())


# ---------------------------------------------------------------- verify view
class VerifyView(discord.ui.View):
    def __init__(self, guild_id):
        super().__init__(timeout=None)
        base = PUBLIC_BASE or "https://example.com"
        self.add_item(discord.ui.Button(
            label="Verify", emoji="✅", style=discord.ButtonStyle.success,
            url=f"{base}/verify?guild={guild_id}"))


# ---------------------------------------------------------------- pull views
async def pull_from(ctx, source):
    target = ctx.guild
    if source.id == target.id:
        return await ctx.reply("That's this server.", mention_author=False)

    candidates = [m for m in source.members if not m.bot and not target.get_member(m.id)]
    ready = [m for m in candidates if token_get(m.id)]

    if not ready:
        return await ctx.reply(
            f"Nobody in **{source.name}** is verified and pullable right now.\n"
            f"`{len(candidates)}` member(s) aren't here yet, but none of them have authorised the bot.",
            mention_author=False)

    await ctx.reply(
        f"Pulling up to **{len(ready)}** verified member(s) from **{source.name}**. "
        f"This takes ~{round(len(ready) * PULL_DELAY)}s.", mention_author=False)

    pulled = failed = 0
    for member in ready:
        token = await token_valid(member.id)
        if not token:
            failed += 1
            continue
        try:
            await target.add_member(discord.Object(id=member.id), token)
            pulled += 1
        except discord.HTTPException:
            failed += 1
        await asyncio.sleep(PULL_DELAY)

    try:
        await ctx.author.send(
            f"Pull finished for **{target.name}** — **{pulled}** added, **{failed}** failed.\n"
            f"Source: **{source.name}**")
    except discord.Forbidden:
        pass


class PullPick(discord.ui.Select):
    def __init__(self, options):
        super().__init__(placeholder="Pick a server to pull from", options=options)

    async def callback(self, itx):
        source = bot.get_guild(int(self.values[0]))
        if not source:
            return await itx.response.send_message("That server vanished.", ephemeral=True)
        await itx.response.defer(ephemeral=True, thinking=True)
        await itx.followup.send(f"Starting pull from **{source.name}**…", ephemeral=True)
        await pull_from(itx, source)


class PullView(discord.ui.View):
    def __init__(self, options):
        super().__init__(timeout=180)
        self.add_item(PullPick(options))


# ---------------------------------------------------------------- auto core
async def fulfill(guild, note):
    order = order_get(note)
    if not order or order["status"] != "awaiting":
        return
    product = order["product"]
    line = stock_pop(product)
    buyer = guild.get_member(order["user"])

    if not line:
        order["status"] = "outofstock"
        order_set(note, order)
        if buyer:
            try:
                await buyer.send(f"Your order `{note}` went out of stock. A chef will sort it out.")
            except discord.Forbidden:
                pass
        await refresh_shop(guild, product)
        return

    delivered = bool(buyer) and await deliver(buyer, product, line)
    order["status"] = "delivered" if delivered else "dmd-failed"
    order["line"] = line
    order_set(note, order)
    purchase_add(order["user"], product, line)

    log = guild.get_channel(gkey(guild.id, "auto_log_channel") or 0)
    if log:
        e = base_embed("🧾 AUTO CHECKOUT",
                       f"**Buyer** {buyer.mention if buyer else order['user']}")
        e.add_field(name="Product", value=PRODUCTS[product]["label"], inline=True)
        e.add_field(name="Amount", value=f"${order['price']:,.2f}", inline=True)
        e.add_field(name="Note", value=f"`{note}`", inline=True)
        e.add_field(name="Status", value=f"**{order['status']}**"
                    + ("" if delivered else " — DM the buyer manually"), inline=False)
        e.add_field(name="Account", value=f"`{line[:1000]}`", inline=False)
        e.add_field(name="Void", value=f"`!deny {note}` restocks it if the money never landed", inline=False)
        e.set_footer(text=f"{BRAND} • checkout")
        await log.send(embed=e, file=logo())

    await refresh_shop(guild, product)


# ---------------------------------------------------------------- modals
class DirectModal(discord.ui.Modal, title=f"{BRAND} • Direct Order"):
    restaurant = discord.ui.TextInput(label="Restaurant", placeholder="Example: Domino's")
    address = discord.ui.TextInput(label="Full address", placeholder="Street, city, state, ZIP", style=discord.TextStyle.paragraph)
    notes = discord.ui.TextInput(label="Additional notes", placeholder="Gate code, drop-off spot, allergies...", required=False, style=discord.TextStyle.paragraph)
    total = discord.ui.TextInput(label="Full checkout price", placeholder="Example: 38.50 after tax and fees")

    async def on_submit(self, itx):
        if await block_if_locked(itx):
            return
        await itx.response.defer(ephemeral=True, thinking=True)
        try:
            total = money(self.total.value)
        except ValueError:
            return await itx.followup.send("That checkout price doesn't look like a number.", ephemeral=True)
        ch = await open_ticket(itx, "🛵 DIRECT ORDER", [
            ("Restaurant", self.restaurant.value),
            ("Full address", self.address.value),
            ("Additional notes", self.notes.value or "—"),
            ("Checkout", f"${total:,.2f}"),
            ("You pay", f"**${payout(total):,.2f}**")])
        await itx.followup.send(f"Order opened → <#{ch.id}>. Drop your cart screenshot and any files in there.", ephemeral=True)


class UberModal(discord.ui.Modal, title=f"{BRAND} • Uber Eats Order"):
    link = discord.ui.TextInput(label="Uber Eats group order link", placeholder="https://www.ubereats.com/group-order/...")
    total = discord.ui.TextInput(label="Full checkout total", placeholder="Example: 31.20 after tax and fees")
    pay = discord.ui.TextInput(label="Payment method", placeholder="Zelle", default="Zelle")

    async def on_submit(self, itx):
        if await block_if_locked(itx):
            return
        await itx.response.defer(ephemeral=True, thinking=True)
        try:
            total = money(self.total.value)
        except ValueError:
            return await itx.followup.send("That checkout total doesn't look like a number.", ephemeral=True)
        ch = await open_ticket(itx, "🔗 UBER EATS ORDER", [
            ("Group order link", self.link.value),
            ("Checkout", f"${total:,.2f}"),
            ("You pay", f"**${payout(total):,.2f}**"),
            ("Payment method", self.pay.value)])
        await itx.followup.send(f"Order opened → <#{ch.id}>. Drop your cart screenshot in there.", ephemeral=True)


class PriceModal(discord.ui.Modal, title=f"{BRAND} • Check Price"):
    total = discord.ui.TextInput(label="Final checkout total", placeholder="Example: 38.50 after tax and fees")

    async def on_submit(self, itx):
        try:
            total = money(self.total.value)
        except ValueError:
            return await itx.response.send_message("That checkout total doesn't look like a number.", ephemeral=True)
        e = base_embed("✅ CHECK PRICE")
        e.add_field(name="Checkout", value=f"${total:,.2f}", inline=True)
        e.add_field(name="You pay", value=f"**${payout(total):,.2f}**", inline=True)
        e.add_field(name="Pricing", value="50% off every order. Minimum $10.00.", inline=False)
        e.set_footer(text=BRAND.upper())
        await itx.response.send_message(embed=e, file=logo(), ephemeral=True)


class VouchModal(discord.ui.Modal, title=f"{BRAND} • New Vouch"):
    message = discord.ui.TextInput(label="Message", style=discord.TextStyle.paragraph, max_length=900)
    stars = discord.ui.TextInput(label="Stars (1-5)", placeholder="5")

    def __init__(self, msg="", stars="5", proof=None):
        super().__init__()
        self.message.default = msg
        self.stars.default = stars
        self.proof = proof

    async def on_submit(self, itx):
        await itx.response.defer(ephemeral=True, thinking=True)
        try:
            rating = max(1, min(5, int(str(self.stars.value).strip())))
        except ValueError:
            rating = 5

        number = next_vouch()
        xp = add_xp(itx.user.id, 25)
        channel = discord.utils.get(itx.guild.text_channels, name="vouches")

        e = discord.Embed(title=f"⭐ {BRAND.upper()} VOUCH", color=COLOR,
                          description=self.message.value)
        e.set_thumbnail(url=f"attachment://{LOGO}")
        e.add_field(name="Stars", value="⭐" * rating, inline=True)
        e.add_field(name="Vouched by", value=itx.user.mention, inline=True)
        e.add_field(name="Vouched at", value=f"<t:{int(itx.created_at.timestamp())}:f>", inline=False)
        if self.proof:
            e.add_field(name="Proof", value=f"[Click to see attachment]({self.proof.url})", inline=False)
            if (self.proof.content_type or "").startswith("image"):
                e.set_image(url=self.proof.url)
        e.set_footer(text=f"⭐ {rating}/5 • Vouch #{number}")

        if channel:
            await channel.send(embed=e, file=logo())
        else:
            await itx.followup.send("No #vouches channel found.", ephemeral=True)
            return

        into, need = level_progress(xp)
        await itx.followup.send(
            f"Vouch #{number} posted. **+25 XP** — level {level_of(xp)} ({into}/{need}).", ephemeral=True)


class RestockModal(discord.ui.Modal):
    body = discord.ui.TextInput(label="Paste lines — one per row", style=discord.TextStyle.paragraph,
                                max_length=4000)

    def __init__(self, product):
        super().__init__(title=f"Restock • {PRODUCTS[product]['label']}")
        self.product = product
        self.body.placeholder = {
            "doordash": "email|password|phone|promo",
            "tacobell": "email|reward",
            "cfa": "email|password|reward:expiry",
        }[product]

    async def on_submit(self, itx):
        await itx.response.defer(ephemeral=True, thinking=True)
        good, bad = [], 0
        for row in self.body.value.splitlines():
            row = row.strip()
            if not row:
                continue
            if parse_line(self.product, row):
                good.append(row)
            else:
                bad += 1
        total = stock_add(self.product, good)
        await refresh_shop(itx.guild, self.product)

        pinged = notify_all(self.product)
        ch = itx.guild.get_channel(gkey(itx.guild.id, f"shop_{self.product}_channel") or 0)
        if ch and pinged:
            mentions = " ".join(f"<@{u}>" for u in pinged[:40])
            await ch.send(f"🔔 **{PRODUCTS[self.product]['label']} restocked — {total} in stock.** {mentions}")
            notify_clear(self.product)

        await itx.followup.send(
            f"Added **{len(good)}**. Stock is now **{total}**." + (f" Skipped **{bad}** malformed." if bad else ""),
            ephemeral=True)


class RestockPick(discord.ui.Select):
    def __init__(self):
        super().__init__(placeholder="Which product?", options=[
            discord.SelectOption(label=PRODUCTS[p]["label"], value=p, emoji=PRODUCTS[p]["emoji"])
            for p in PRODUCTS])

    async def callback(self, itx):
        await itx.response.send_modal(RestockModal(self.values[0]))


class RestockView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=120)
        self.add_item(RestockPick())


# ---------------------------------------------------------------- otp flow
class OTPProductSelect(discord.ui.Select):
    def __init__(self, products):
        super().__init__(placeholder="Pick a service", options=[
            discord.SelectOption(label=PRODUCTS[p]["label"], value=p, emoji=PRODUCTS[p]["emoji"])
            for p in products])

    async def callback(self, itx):
        product = self.values[0]
        mine = [x for x in purchases_of(itx.user.id) if x["product"] == product]
        if not mine:
            return await itx.response.edit_message(content="No purchases for that one.", embed=None, view=None)
        view = discord.ui.View(timeout=300)
        view.add_item(OTPAccountSelect(product, mine[-25:]))
        await itx.response.edit_message(
            content="Pick the account you need a code for.", embed=None, view=view)


class OTPAccountSelect(discord.ui.Select):
    def __init__(self, product, items):
        super().__init__(placeholder="Pick an account", options=[
            discord.SelectOption(label=parse_line(product, i["line"])[0][:90],
                                 description=f"...{parse_line(product, i['line'])[0][-20:]}",
                                 value=str(n)) for n, i in enumerate(items)])
        self.product = product
        self.items = items

    async def callback(self, itx):
        item = self.items[int(self.values[0])]
        email = parse_line(self.product, item["line"])[0]
        await itx.response.defer(thinking=True)
        code = await pull_otp(self.product, email)
        if not code:
            return await itx.followup.send(
                f"No code yet for `{mask(email)}`. Trigger the login on the site, then open My accounts again.")
        await itx.followup.send(embed=base_embed("🔑 LOGIN CODE", f"**{code}**\nfor `{email}`"), file=logo())


# ---------------------------------------------------------------- ticket queue
queue_state = {}


def active_ticket_of(uid):
    for cid, info in tickets_all().items():
        if info.get("claimer") == uid:
            ch = bot.get_channel(int(cid))
            if ch:
                return ch
    return None


def queue_embed(idx, remaining):
    e = base_embed("⭐ CHEF QUEUE",
                   f"{SPIN_FRAMES[idx % len(SPIN_FRAMES)]} **QUEUE OPEN**\n\n"
                   f"First chef to join wins this ticket.\n"
                   f"**Closes in {max(0, int(remaining))}s**")
    e.set_footer(text=f"{BRAND} • queue")
    return e


def queue_closed_embed(text):
    e = base_embed("⭐ CHEF QUEUE", text)
    e.set_footer(text=f"{BRAND} • queue closed")
    return e


async def apply_ticket_perms(channel, owner, winner=None):
    guild = channel.guild
    chefs = chef_role(guild)
    ow = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                              manage_channels=True, manage_messages=True,
                                              embed_links=True, attach_files=True),
    }
    if owner:
        ow[owner] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                attach_files=True, read_message_history=True)
    if chefs:
        ow[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                                read_message_history=True, attach_files=True,
                                                manage_messages=True, manage_channels=True,
                                                add_reactions=True)
    if winner:
        ow[winner] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                 attach_files=True, read_message_history=True,
                                                 manage_messages=True)
    try:
        await channel.edit(overwrites=ow)
    except discord.HTTPException as exc:
        print("ticket perms failed", channel.id, repr(exc))


async def cancel_queue_tasks(cid):
    state = queue_state.pop(cid, None)
    if not state:
        return
    for key in ("spin", "runner", "idle"):
        task = state.get(key)
        if task and not task.done():
            task.cancel()


class QueueSelect(discord.ui.Select):
    def __init__(self, cid):
        super().__init__(placeholder="Would you like to join the queue?",
                         options=[discord.SelectOption(label="Join queue", emoji="🙋", value="join")])
        self.cid = cid

    async def callback(self, itx):
        state = queue_state.get(self.cid)
        if not state or not state.get("queue_open"):
            return await itx.response.send_message("That queue is already closed.", ephemeral=True)
        if not is_chef(itx.user, itx.guild):
            return await itx.response.send_message("Chefs only.", ephemeral=True)
        if state.get("winner"):
            return await itx.response.send_message("Someone already won this queue.", ephemeral=True)

        held = active_ticket_of(itx.user.id)
        if held and held.id != self.cid:
            return await itx.response.send_message(
                f"You're already handling {held.mention} — `!giveup` there first.", ephemeral=True)

        state["winner"] = itx.user.id
        state["queue_open"] = False
        await itx.response.send_message("You won the queue. Talk in the ticket.", ephemeral=True)


class QueueView(discord.ui.View):
    def __init__(self, cid):
        super().__init__(timeout=QUEUE_SECONDS + 15)
        self.add_item(QueueSelect(cid))


async def spin_loop(channel, msg, state):
    idx = 0
    while True:
        remaining = state["deadline"] - time.time()
        if remaining <= 0 or state.get("winner"):
            return
        await asyncio.sleep(SPIN_TICK)
        remaining = state["deadline"] - time.time()
        if remaining <= 0 or state.get("winner"):
            return
        idx += 1
        try:
            await msg.edit(embed=queue_embed(idx, remaining))
        except discord.HTTPException:
            pass


async def queue_runner(channel, state, msg, view):
    try:
        while time.time() < state["deadline"] and not state.get("winner"):
            await asyncio.sleep(0.5)
    except asyncio.CancelledError:
        return

    state["queue_open"] = False
    view.stop()

    if state.get("winner"):
        try:
            await msg.edit(embed=queue_closed_embed("**Queue closed — winner locked in.**"), view=None)
        except discord.HTTPException:
            pass
        winner = channel.guild.get_member(state["winner"])
        if winner is None:
            return await remove_winner(channel, "*The winner left the server — new queue.*")
        await assign_winner(channel, winner)
        return

    try:
        await msg.edit(embed=queue_closed_embed("**Queue closed — no chef joined.**"), view=None)
    except discord.HTTPException:
        pass
    await asyncio.sleep(3)
    await start_queue(channel, note="*Nobody joined — queue reopened.*")


async def start_queue(channel, note=None):
    await cancel_queue_tasks(channel.id)

    info = ticket_get(channel.id) or {}
    info["claimer"] = None
    info["queue_open"] = True
    ticket_set(channel.id, info)

    owner = channel.guild.get_member(info.get("owner"))
    await apply_ticket_perms(channel, owner, None)

    state = {"winner": None, "queue_open": True, "last_spoke": time.time(),
             "deadline": time.time() + QUEUE_SECONDS, "spin": None, "runner": None, "idle": None}
    queue_state[channel.id] = state

    view = QueueView(channel.id)
    try:
        msg = await channel.send(content=note, embed=queue_embed(0, QUEUE_SECONDS), view=view)
    except discord.HTTPException as exc:
        print("queue post failed", channel.id, repr(exc))
        return

    state["spin"] = bot.loop.create_task(spin_loop(channel, msg, state))
    state["runner"] = bot.loop.create_task(queue_runner(channel, state, msg, view))


async def assign_winner(channel, winner):
    info = ticket_get(channel.id) or {}
    info["claimer"] = winner.id
    info["queue_open"] = False
    ticket_set(channel.id, info)

    owner = channel.guild.get_member(info.get("owner"))
    await apply_ticket_perms(channel, owner, winner)

    state = queue_state.get(channel.id)
    if state is None:
        state = {"winner": None, "queue_open": False, "last_spoke": time.time(),
                 "deadline": time.time(), "spin": None, "runner": None, "idle": None}
        queue_state[channel.id] = state

    state["winner"] = winner.id
    state["last_spoke"] = time.time()

    if owner:
        await channel.send(f"{owner.mention} you'll be assisted by {winner.mention}")
    else:
        await channel.send(f"You'll be assisted by {winner.mention}")

    idle = state.get("idle")
    if idle and not idle.done():
        idle.cancel()
    state["idle"] = bot.loop.create_task(idle_watch(channel, winner.id))


async def remove_winner(channel, note=None):
    info = ticket_get(channel.id) or {}
    info["claimer"] = None
    ticket_set(channel.id, info)

    state = queue_state.get(channel.id)
    if state:
        idle = state.get("idle")
        if idle and not idle.done():
            idle.cancel()
        state["idle"] = None

    if note:
        try:
            await channel.send(note)
        except discord.HTTPException:
            pass

    await start_queue(channel)


class ChefHereView(discord.ui.View):
    def __init__(self, fut, winner_id):
        super().__init__(timeout=ANSWER_SECONDS + 10)
        self.fut = fut
        self.winner_id = winner_id

    async def _answer(self, itx, value):
        if itx.user.id != self.winner_id and not itx.user.guild_permissions.administrator:
            return await itx.response.send_message("Only the chef holding this ticket can answer.",
                                                   ephemeral=True)
        if not self.fut.done():
            self.fut.set_result(value)
        for child in self.children:
            child.disabled = True
        await itx.response.edit_message(view=self)

    @discord.ui.button(label="Yes", emoji="✅", style=discord.ButtonStyle.success)
    async def yes(self, itx, button):
        await self._answer(itx, "yes")

    @discord.ui.button(label="No", emoji="❌", style=discord.ButtonStyle.danger)
    async def no(self, itx, button):
        await self._answer(itx, "no")


async def idle_watch(channel, uid):
    try:
        while True:
            await asyncio.sleep(IDLE_SECONDS)

            state = queue_state.get(channel.id)
            if not state or state.get("winner") != uid:
                return
            if time.time() - state.get("last_spoke", 0) < IDLE_SECONDS:
                continue

            fut = bot.loop.create_future()
            view = ChefHereView(fut, uid)
            try:
                await channel.send(f"**is chef here** <@{uid}>?", view=view)
            except discord.HTTPException:
                return

            try:
                answer = await asyncio.wait_for(fut, timeout=ANSWER_SECONDS)
            except asyncio.TimeoutError:
                answer = "timeout"

            state = queue_state.get(channel.id)
            if not state or state.get("winner") != uid:
                return

            if answer == "yes":
                state["last_spoke"] = time.time()
                continue

            if answer == "no":
                await remove_winner(channel, f"*<@{uid}> stepped off — new queue.*")
            else:
                await remove_winner(channel, f"*No answer from <@{uid}> — removed, new queue.*")
            return
    except asyncio.CancelledError:
        return


# ---------------------------------------------------------------- tickets
async def ensure_ticket_category(guild):
    everyone = guild.default_role
    ow = {
        everyone: discord.PermissionOverwrite(view_channel=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                              manage_channels=True, manage_messages=True,
                                              embed_links=True, attach_files=True),
    }
    chefs = chef_role(guild)
    if chefs:
        ow[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                                read_message_history=True, attach_files=True,
                                                manage_messages=True, manage_channels=True,
                                                add_reactions=True)

    cat = discord.utils.get(guild.categories, name="TICKETS")
    if cat is None:
        cat = await guild.create_category("TICKETS", overwrites=ow, reason="ticket system")
    else:
        await cat.edit(overwrites=ow, reason="ticket system")
    return cat


async def open_ticket(itx, title, fields):
    guild, member = itx.guild, itx.user
    cat = await ensure_ticket_category(guild)
    chefs = chef_role(guild)

    if chefs and not chefs.mentionable:
        try:
            await chefs.edit(mentionable=True, reason="ticket ping")
        except discord.HTTPException:
            pass

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        member: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                             attach_files=True, read_message_history=True),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                              manage_channels=True, manage_messages=True,
                                              embed_links=True, attach_files=True),
    }
    if chefs:
        overwrites[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                                        read_message_history=True, attach_files=True,
                                                        manage_messages=True, manage_channels=True,
                                                        add_reactions=True)

    ch = await guild.create_text_channel(
        name=f"{member.name}-inline"[:95], category=cat, overwrites=overwrites,
        topic=f"order for {member} ({member.id})")
    ticket_set(ch.id, {"owner": member.id, "claimer": None, "queue_open": True})

    e = base_embed(title, f"**Customer:** {member.mention}")
    for name, value in fields:
        e.add_field(name=name, value=value[:1020], inline=False)
    e.add_field(name="Files", value="Send your cart screenshot / files here.", inline=False)
    e.set_footer(text=f"{BRAND} • {title}")

    ping = f"<@&{chefs.id}>" if chefs else None
    await ch.send(content=ping, embed=e, file=logo(),
                  allowed_mentions=discord.AllowedMentions(roles=True, users=True))
    await start_queue(ch)
    return ch


# ---------------------------------------------------------------- panel view
class OrderPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Direct Order", emoji="🛵", style=discord.ButtonStyle.success, custom_id="munch:direct")
    async def direct(self, itx, button):
        if await block_if_locked(itx):
            return
        await itx.response.send_modal(DirectModal())

    @discord.ui.button(label="Uber Eats", emoji="🔗", style=discord.ButtonStyle.danger, custom_id="munch:uber")
    async def uber(self, itx, button):
        if await block_if_locked(itx):
            return
        await itx.response.send_modal(UberModal())

    @discord.ui.button(label="Check Price", emoji="🧾", style=discord.ButtonStyle.primary, custom_id="munch:price")
    async def price(self, itx, button):
        await itx.response.send_modal(PriceModal())

    @discord.ui.button(label="Menu", emoji="🍔", style=discord.ButtonStyle.secondary, custom_id="munch:menu")
    async def menu(self, itx, button):
        await itx.response.send_message(embed=build_menu(itx.guild), file=logo(), ephemeral=True)

    @discord.ui.button(label="Pricing", emoji="✅", style=discord.ButtonStyle.secondary, custom_id="munch:pricing")
    async def pricing(self, itx, button):
        await itx.response.send_message(embed=build_pricing(), file=logo(), ephemeral=True)


# ---------------------------------------------------------------- bot
class Munchies(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents, help_command=None)
        self.invites = {}
        self.api = None
        self.oauth = None
        self.oauth_states = {}
        self.chef_watch = None
        self.web = None

    async def cache_invites(self, guild):
        try:
            self.invites[guild.id] = {i.code: i.uses for i in await guild.invites()}
        except Exception:
            self.invites[guild.id] = {}

    async def setup_hook(self):
        self.api = aiohttp.ClientSession(headers={
            "x-api-key": OHMYOTP_KEY or "",
            "Content-Type": "application/json",
            "User-Agent": f"{BRAND}/1.0",
        })
        self.oauth = aiohttp.ClientSession(headers={"User-Agent": f"{BRAND}/1.0"})

        app = web.Application()
        app.router.add_get("/", route_index)
        app.router.add_get("/verify", route_verify)
        app.router.add_get("/callback", route_callback)
        self.web = web.AppRunner(app)
        await self.web.setup()
        await web.TCPSite(self.web, WEB_HOST, WEB_PORT).start()
        print(f"oauth server on {WEB_HOST}:{WEB_PORT}")

        self.add_view(OrderPanel())
        for product in PRODUCTS:
            self.add_view(ShopView(product))
        await self.load_extension("fixissue")
        for command in (online_cmd, offline_cmd):
            self.remove_command(command.name)
            self.add_command(command)

    async def close(self):
        if self.chef_watch:
            self.chef_watch.cancel()
        for cid in list(queue_state.keys()):
            await cancel_queue_tasks(cid)
        if self.web:
            await self.web.cleanup()
        if self.api:
            await self.api.close()
        if self.oauth:
            await self.oauth.close()
        await super().close()

    async def on_ready(self):
        await self.change_presence(activity=discord.Activity(
            type=discord.ActivityType.watching, name="50% off every order"))
        print(f"Logged in as {self.user}")
        for guild in self.guilds:
            try:
                self.tree.copy_global_to(guild=guild)
                await self.tree.sync(guild=guild)
            except Exception as exc:
                print("sync failed", exc)
            await self.cache_invites(guild)
            await refresh_boards(guild)
            await sync_panel(guild)
            await sync_verify(guild)
            await refresh_rewards(guild)
            await refresh_all_shops(guild)
            await evaluate_chefs(guild)

            for cid, info in tickets_all().items():
                ch = guild.get_channel(int(cid))
                if not ch:
                    continue
                if info.get("queue_open") and not info.get("claimer"):
                    bot.loop.create_task(start_queue(ch, note="*Queue resumed.*"))
                elif info.get("claimer"):
                    winner = guild.get_member(info["claimer"])
                    owner = guild.get_member(info.get("owner"))
                    await apply_ticket_perms(ch, owner, winner)
                    st = queue_state.setdefault(ch.id, {
                        "winner": None, "queue_open": False, "last_spoke": time.time(),
                        "deadline": time.time(), "spin": None, "runner": None, "idle": None})
                    st["winner"] = winner.id if winner else None
                    if winner:
                        st["idle"] = bot.loop.create_task(idle_watch(ch, winner.id))

        if not self.chef_watch or self.chef_watch.done():
            self.chef_watch = self.loop.create_task(chef_watch_loop())


bot = Munchies()


board_lock = asyncio.Lock()


async def upsert(guild, key, chan_key, chan_name, marker, builder, view=None):
    ch = guild.get_channel(gkey(guild.id, chan_key) or 0) \
        or discord.utils.get(guild.text_channels, name=chan_name)
    if not ch:
        return
    gkey(guild.id, chan_key, ch.id)

    found = []
    async for m in ch.history(limit=100):
        if m.author.id == guild.me.id and m.embeds and marker(m.embeds[0].footer.text or ""):
            found.append(m)
    found.sort(key=lambda m: m.id)

    if key == "status_message" and found and not gkey(guild.id, "state"):
        text = found[0].embeds[0].description or ""
        for name, info in STATES.items():
            if info[1] in text:
                gkey(guild.id, "state", name)

    kwargs = {"view": view()} if view else {}
    if found:
        msg = found[0]
        await msg.edit(embed=builder(guild), attachments=[logo()], **kwargs)
        for extra in found[1:]:
            try:
                await extra.delete()
            except discord.NotFound:
                pass
    else:
        msg = await ch.send(embed=builder(guild), file=logo(), **kwargs)
    gkey(guild.id, key, msg.id)


async def safe_upsert(*args, **kwargs):
    async with board_lock:
        try:
            await upsert(*args, **kwargs)
        except Exception as exc:
            print("board update failed", args[1], repr(exc))


async def refresh_boards(guild):
    if not guild:
        return
    await safe_upsert(guild, "status_message", "status_channel", "status",
                      lambda f: f == f"{BRAND} • status", build_status)
    await safe_upsert(guild, "chefs_message", "chefs_channel", "chefs-on-duty",
                      lambda f: f.startswith(f"{BRAND} • ") and f.endswith(" available"), build_chefboard)


async def sync_panel(guild):
    await safe_upsert(guild, "panel_message", "order_channel", "order-here",
                      lambda f: f.startswith(f"{BRAND} • order here"), build_panel, view=OrderPanel)


async def sync_verify(guild):
    await safe_upsert(guild, "verify_message", "verify_channel", "verify",
                      lambda f: f.endswith(f"{BRAND} • verify"), build_verify,
                      view=lambda: VerifyView(guild.id))


async def ensure_panels(guild):
    await sync_verify(guild)
    await sync_panel(guild)
    await refresh_boards(guild)
    await refresh_rewards(guild)
    await refresh_all_shops(guild)


@bot.listen("on_message")
async def remove_duplicate_replies(message):
    if message.author.id != bot.user.id or not message.reference:
        return
    await asyncio.sleep(1.5)
    seen = set()
    try:
        after = discord.Object(id=message.reference.message_id)
        async for m in message.channel.history(after=after, limit=50, oldest_first=True):
            if m.author.id != bot.user.id or not m.reference:
                continue
            sig = (m.reference.message_id, m.content)
            if sig not in seen:
                seen.add(sig)
            elif m.id == message.id:
                await m.delete()
    except discord.NotFound:
        pass


@bot.listen("on_message")
async def ticket_activity(message):
    if not message.guild or message.author.bot:
        return
    state = queue_state.get(message.channel.id)
    if not state:
        return
    if state.get("winner") == message.author.id:
        state["last_spoke"] = time.time()


@bot.listen("on_message")
async def vouch_watermark(message):
    if not message.guild or message.author.bot:
        return
    ch = message.channel
    if ch.id != VOUCH_CHANNEL_ID and ch.name.casefold() not in ("vouches", "vouch"):
        return

    att = next((a for a in message.attachments
                if (a.content_type or "").startswith(("image/", "video/"))), None)
    if not att:
        return

    try:
        data = await att.read()
    except discord.HTTPException:
        return

    try:
        await message.delete()
    except discord.HTTPException:
        pass

    caption = (message.content or "").strip()

    if (att.content_type or "").startswith("image/"):
        try:
            buf = await bot.loop.run_in_executor(None, watermark, data)
            await ch.send(content=caption or None, file=discord.File(buf, filename="vouch.png"))
            return
        except Exception as exc:
            print("watermark failed", repr(exc))

    buf = io.BytesIO(data)
    label = f"{caption}\n**{BRAND} 50% off**".strip()
    await ch.send(content=label, file=discord.File(buf, filename=att.filename))


@bot.event
async def on_presence_update(before, after):
    if before.status == after.status:
        return
    role = chef_role(after.guild)
    if role and role in after.roles:
        await evaluate_chefs(after.guild)


@bot.event
async def on_member_update(before, after):
    if [r.id for r in before.roles] == [r.id for r in after.roles]:
        return
    role = chef_role(after.guild)
    if role and (role in before.roles or role in after.roles):
        await evaluate_chefs(after.guild)


@bot.event
async def on_invite_create(invite):
    await bot.cache_invites(invite.guild)


@bot.event
async def on_invite_delete(invite):
    await bot.cache_invites(invite.guild)


@bot.event
async def on_member_join(member):
    guild = member.guild
    if member.bot:
        return

    wch = guild.get_channel(WELCOME_CHANNEL_ID)
    if wch:
        try:
            await wch.send(
                f"welcome {member.mention} to our server get started to ordering food , "
                f"invite your friends and enjoying our good deal of 50% off")
        except discord.HTTPException:
            pass

    await asyncio.sleep(2)
    inviter = None
    cached = bot.invites.get(guild.id, {})
    try:
        fresh = await guild.invites()
    except Exception:
        fresh = []
    for inv in fresh:
        if inv.inviter and inv.uses > cached.get(inv.code, 0):
            inviter = inv.inviter
            break
    bot.invites[guild.id] = {i.code: i.uses for i in fresh}

    if not inviter or inviter.id == member.id:
        ch = guild.get_channel(gkey(guild.id, "invites_channel") or 0)
        if ch:
            await ch.send(embed=base_embed(
                "📨 JOIN — NO INVITE MATCHED",
                f"{member.mention} joined but no invite link could be matched "
                "(vanity URL, expired link, or Discord lag)."), file=logo())
        return

    count, is_new = record_invite(guild.id, inviter.id, member.id)
    if not is_new:
        return
    await announce_invite(guild, inviter, member, count)
    await grant_milestones(guild, inviter, count)
    await refresh_rewards(guild)


@bot.event
async def on_member_remove(member):
    if member.bot:
        return
    if inviter_of(member.guild.id, member.id):
        await refresh_rewards(member.guild)


# ---------------------------------------------------------------- state
async def set_state(ctx, state):
    gkey(ctx.guild.id, "state", state)
    emoji, label = STATES[state][:2]
    await evaluate_chefs(ctx.guild)
    await sync_panel(ctx.guild)
    await ctx.reply(f"{emoji} **{label}**", mention_author=False)


@bot.command(name="openshop", aliases=["open"])
async def openshop(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    if is_ticket(ctx):
        return await ctx.reply("You're in a ticket — use `!giveup`, `!inroute`, `!refund` or `!close`.",
                               mention_author=False)
    await set_state(ctx, "open")


@bot.command(name="closeshop")
async def closeshop(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    if is_ticket(ctx):
        return await ctx.reply("You're in a ticket — use `!close` to close the ticket.", mention_author=False)
    await set_state(ctx, "closed")


@bot.command()
async def maintenance(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await set_state(ctx, "maintenance")


@commands.command(name="online")
@commands.guild_only()
async def online_cmd(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await set_state(ctx, "open")


@commands.command(name="offline")
@commands.guild_only()
async def offline_cmd(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await set_state(ctx, "closed")


@bot.command()
@commands.guild_only()
async def chefcheck(ctx):
    role = chef_role(ctx.guild)
    members = chef_members(ctx.guild)
    shown = available_chefs(ctx.guild)

    lines = [
        f"Chef role resolved: **{role.name if role else 'NONE'}** (`{role.id if role else '—'}`)",
        f"Stored key: `{gkey(ctx.guild.id, 'chef_role') or 'empty'}`",
        f"You have it: **{'yes' if role in ctx.author.roles else 'NO'}**",
        f"Chef-role members: **{len(members)}**",
        f"Listed right now: **{len(shown)}** (state: **{state_of(ctx.guild)}**)",
        "",
        "**Presence as the bot sees it**",
    ]
    for m in members[:15]:
        lines.append(f"`{m.display_name}` — {m.status}")
    if not members:
        lines.append("*nobody holds the chef role*")

    await ctx.reply("\n".join(lines), mention_author=False)
    await evaluate_chefs(ctx.guild)


@bot.command(name="chefwatch")
@commands.guild_only()
async def chefwatch(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    n = await evaluate_chefs(ctx.guild)
    await ctx.reply(f"Chef watch ran. **{n}** chef(s) listed.", mention_author=False)


@bot.command(name="howtoorder")
@commands.guild_only()
async def howtoorder(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await ctx.send(embed=build_howtoorder(ctx.guild), file=logo())
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass


@bot.command(name="menu")
@commands.guild_only()
async def menu(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await ctx.send(embed=build_menu(ctx.guild), file=logo())
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass


@bot.command(name="pricing")
@commands.guild_only()
async def pricing_cmd(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await ctx.send(embed=build_pricing(), file=logo())
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass


# ---------------------------------------------------------------- verify / pull
@bot.command(name="verify")
@commands.guild_only()
async def verify(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)
    if not PUBLIC_BASE:
        return await ctx.reply(
            "Set `PUBLIC_BASE` in `.env` first — it has to be the public URL pointing at this bot.",
            mention_author=False)
    await ctx.send(embed=build_verify(ctx.guild), file=logo(), view=VerifyView(ctx.guild.id))
    try:
        await ctx.message.delete()
    except discord.HTTPException:
        pass


@bot.command(name="pullbot")
@commands.guild_only()
async def pullbot(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    options = []
    for g in bot.guilds:
        if g.id == ctx.guild.id:
            continue
        ready = sum(1 for m in g.members if not m.bot and token_get(m.id))
        options.append(discord.SelectOption(
            label=f"{g.name}"[:95],
            value=str(g.id),
            description=f"{g.member_count} members · {ready} pullable"[:95]))

    if not options:
        return await ctx.reply("The bot is only in this server — nothing to pull from.",
                               mention_author=False)

    options = options[:25]
    await ctx.reply(
        f"**{len(options)}** server(s) available. Pick one — only members who verified there can be pulled.",
        view=PullView(options), mention_author=False)


@bot.command(name="pullcount")
@commands.guild_only()
async def pullcount(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)
    d = load_data().get("oauth", {})
    here = sum(1 for uid in d if ctx.guild.get_member(int(uid)))
    await ctx.reply(f"**{len(d)}** account(s) authorised · **{here}** of them are in this server.",
                    mention_author=False)


# ---------------------------------------------------------------- command index
CMD_GROUPS = {
    "🎫 Tickets": ["claim", "giveup", "inroute", "refund", "close", "fixtickets", "queue"],
    "🛒 Shop & Status": ["openshop", "closeshop", "maintenance", "online", "offline",
                         "stock", "restocked", "seedstock", "paid", "deny", "panelpost",
                         "otp", "menu", "pricing", "howtoorder", "orderhere"],
    "✅ Verify & Pull": ["verify", "pullbot", "pullcount", "roleids"],
    "🏗️ Setup": ["setup", "overridesetup", "autosetup", "saveall", "deleteall", "restore",
                  "templates", "deltemplate", "seedtexts", "reseed", "panel", "rewardsetup",
                  "inviteseed"],
    "🏆 Rewards": ["invites", "myinvite"],
    "📈 Activity": ["fakevouch", "fakestop", "chefcheck", "chefwatch"],
    "🔧 Misc": ["ping", "loadcmds", "spam", "stopspam"],
}


@bot.command(name="loadcmds")
@commands.guild_only()
async def loadcmds(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    e = base_embed("📖 COMMAND INDEX",
                   f"**{len(bot.commands)}** commands loaded on this bot.")

    listed = set()
    for title, names in CMD_GROUPS.items():
        found = [n for n in names if bot.get_command(n)]
        listed.update(found)
        if found:
            e.add_field(name=title, value=" ".join(f"`!{n}`" for n in found), inline=False)

    leftover = sorted(c.name for c in bot.commands if c.name not in listed)
    if leftover:
        e.add_field(name="📦 Other", value=" ".join(f"`!{n}`" for n in leftover), inline=False)

    e.set_footer(text=f"{BRAND} • {len(bot.commands)} commands")
    await ctx.reply(embed=e, file=logo(), mention_author=False)


# ---------------------------------------------------------------- fake activity
fake_tasks = {}


def fake_stars():
    return random.choices([5, 4, 3], weights=[6, 3, 1])[0]


def build_fake_order():
    shop = random.choice(FAKE_SHOPS)
    subtotal = round(random.uniform(35, 75), 2)
    charged = round(subtotal * 0.5, 2)
    saved = round(subtotal - charged, 2)

    e = discord.Embed(title="✅ Order Placed — munchies", color=COLOR)
    e.add_field(name="Store", value=f"**{shop}**", inline=True)
    e.add_field(name="Charged", value=f"**${charged:,.2f}**", inline=True)
    e.add_field(name="Subtotal", value=f"${subtotal:,.2f}", inline=True)
    e.add_field(name="Saved", value=f"**${saved:,.2f}**", inline=True)
    e.add_field(name="Promo", value="🟢 50% off", inline=True)
    e.add_field(name="Type", value="🚗 Delivery", inline=True)
    e.set_footer(text="AutoMunch · munchies")
    return e


async def post_fake_vouch(ch):
    humans = [m for m in ch.guild.members if not m.bot]
    who = f"<@{random.choice(humans).id}>" if humans else "—"
    rating = fake_stars()

    e = discord.Embed(title=f"⭐ {BRAND.upper()} VOUCH", color=COLOR,
                      description=random.choice(FAKE_VOUCH_MESSAGES))
    e.set_thumbnail(url=f"attachment://{LOGO}")
    e.add_field(name="Stars", value="⭐" * rating, inline=True)
    e.add_field(name="Vouched by", value=who, inline=True)
    e.add_field(name="Vouched at", value=f"<t:{int(discord.utils.utcnow().timestamp())}:f>", inline=False)
    e.set_footer(text=f"⭐ {rating}/5 • Vouch #{next_vouch()}")
    await ch.send(embed=e, file=logo())


async def fake_vouch_loop(ch, count):
    for i in range(count):
        await post_fake_vouch(ch)
        if i == count - 1:
            break
        delay = FAKE_VOUCH_DELAYS[i] if i < len(FAKE_VOUCH_DELAYS) \
            else max(random.randint(1, 20), random.randint(1, 20))
        await asyncio.sleep(delay * 60)


async def fake_order_loop(ch, count):
    for i in range(count):
        await ch.send(embed=build_fake_order())
        if i < count - 1:
            await asyncio.sleep(random.randint(5, 20) * 60)


@bot.command(name="fakevouch")
@commands.guild_only()
async def fakevouch(ctx, vouches: int = 10, orders: int = 10):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    if fake_tasks.get(ctx.guild.id):
        return await ctx.reply("Already running — `!fakestop` first.", mention_author=False)

    vch = ctx.guild.get_channel(FAKE_VOUCH_CHANNEL_ID)
    och = ctx.guild.get_channel(FAKE_ORDER_CHANNEL_ID)
    if not vch or not och:
        return await ctx.reply("One of the two target channels isn't reachable.", mention_author=False)

    vouches, orders = max(1, vouches), max(1, orders)
    tasks = [bot.loop.create_task(fake_vouch_loop(vch, vouches)),
             bot.loop.create_task(fake_order_loop(och, orders))]
    fake_tasks[ctx.guild.id] = tasks

    await ctx.reply(f"Started — **{vouches}** vouches in {vch.mention}, **{orders}** orders in {och.mention}.",
                    mention_author=False)

    async def wait():
        await asyncio.gather(*tasks, return_exceptions=True)
        fake_tasks.pop(ctx.guild.id, None)

    bot.loop.create_task(wait())


@bot.command(name="fakestop")
@commands.guild_only()
async def fakestop(ctx):
    tasks = fake_tasks.pop(ctx.guild.id, None)
    if not tasks:
        return await ctx.reply("Nothing running.", mention_author=False)
    for task in tasks:
        task.cancel()
    await ctx.reply("Stopped.", mention_author=False)


# ---------------------------------------------------------------- ticket cmds
def ticket_guard(ctx):
    if not is_ticket(ctx):
        return "This isn't a ticket."
    info = ticket_get(ctx.channel.id)
    if info and info.get("claimer") and info["claimer"] != ctx.author.id:
        if not is_chef(ctx.author, ctx.guild):
            return f"Claimed by <@{info['claimer']}>."
    return None


async def rename_ticket(ctx, suffix):
    info = ticket_get(ctx.channel.id) or {}
    owner = ctx.guild.get_member(info.get("owner")) if info.get("owner") else None
    base = owner.name if owner else "order"
    await ctx.channel.edit(name=f"{base}-{suffix}"[:95])


@bot.command()
async def claim(ctx):
    if not is_ticket(ctx):
        return await ctx.reply("This isn't a ticket.", mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)

    info = ticket_get(ctx.channel.id) or {"owner": ctx.author.id}
    if info.get("claimer") == ctx.author.id:
        return await ctx.reply("You already hold this ticket.", mention_author=False)
    if info.get("claimer"):
        return await ctx.reply(f"Already held by <@{info['claimer']}>.", mention_author=False)

    held = active_ticket_of(ctx.author.id)
    if held and held.id != ctx.channel.id:
        return await ctx.reply(f"You're already handling {held.mention} — `!giveup` there first.",
                               mention_author=False)

    state = queue_state.get(ctx.channel.id)
    if state and state.get("queue_open"):
        state["queue_open"] = False
        state["winner"] = ctx.author.id
        return await ctx.reply("You took the ticket before the queue closed.", mention_author=False)

    await assign_winner(ctx.channel, ctx.author)
    await ctx.reply("Ticket is yours.", mention_author=False)


@bot.command(name="queue")
@commands.guild_only()
async def queue_cmd(ctx):
    if not is_ticket(ctx):
        return await ctx.reply("This isn't a ticket.", mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)

    info = ticket_get(ctx.channel.id) or {}
    if info.get("claimer"):
        return await ctx.reply(f"<@{info['claimer']}> already holds this one. `!giveup` to reopen.",
                               mention_author=False)

    state = queue_state.get(ctx.channel.id)
    if state and state.get("queue_open"):
        return await ctx.reply("Queue is already running.", mention_author=False)

    await start_queue(ctx.channel, note="*Queue reopened manually.*")
    await ctx.reply("Queue restarted.", mention_author=False)


@bot.command(name="giveup")
async def giveup(ctx):
    if not is_ticket(ctx):
        return await ctx.reply("This isn't a ticket.", mention_author=False)

    info = ticket_get(ctx.channel.id) or {}
    if info.get("claimer") != ctx.author.id:
        return await ctx.reply("Only the chef holding this ticket can give it up.", mention_author=False)

    await remove_winner(
        ctx.channel,
        f"**{ctx.author.display_name} gave up.** did he even try? no tf he didn't. new queue.")
    await ctx.reply("You're off the ticket.", mention_author=False)


@bot.command(name="inroute", aliases=["done"])
async def inroute(ctx):
    problem = ticket_guard(ctx)
    if problem:
        return await ctx.reply(problem, mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)

    info = ticket_get(ctx.channel.id) or {}
    owner = ctx.guild.get_member(info.get("owner")) if info.get("owner") else None

    await rename_ticket(ctx, "inroute")

    if owner:
        for role in (buyers_role(ctx.guild), ordered_role(ctx.guild)):
            if role and role not in owner.roles:
                try:
                    await owner.add_roles(role, reason="order in route")
                except discord.HTTPException:
                    pass

    await ctx.reply("✅ Marked **in route**.", mention_author=False)
    await ctx.channel.send(THANKS_TEXT)


@bot.command()
async def refund(ctx):
    problem = ticket_guard(ctx)
    if problem:
        return await ctx.reply(problem, mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await rename_ticket(ctx, "refund awaiting")
    await ctx.reply("↩️ Marked **refund awaiting**.", mention_author=False)


@bot.command(name="close")
async def close_cmd(ctx):
    if not is_ticket(ctx):
        if not is_chef(ctx.author, ctx.guild):
            return await ctx.reply("Chefs only.", mention_author=False)
        return await ctx.reply("Not a ticket — use `!closeshop` to close the shop.", mention_author=False)

    problem = ticket_guard(ctx)
    if problem:
        return await ctx.reply(problem, mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)

    ticket_del(ctx.channel.id)
    await cancel_queue_tasks(ctx.channel.id)
    await ctx.reply("Closing ticket in 5 seconds…", mention_author=False)
    await asyncio.sleep(5)
    await ctx.channel.delete()


@bot.command(name="roleids")
@commands.guild_only()
async def roleids(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)
    d = load_data()
    g = d.get(str(ctx.guild.id), {})
    for key in ("chef_role", "buyers_role", "ordered_role", "locked_role"):
        g.pop(key, None)
    save_data(d)
    await ctx.reply("Stored role IDs cleared — the new IDs apply now. "
                    "Run `!fixtickets` to re-lock existing tickets.", mention_author=False)


@bot.command(name="fixtickets")
@commands.guild_only()
async def fixtickets(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    cat = discord.utils.get(ctx.guild.categories, name="TICKETS")
    if not cat:
        return await ctx.reply("No TICKETS category here.", mention_author=False)

    fixed = 0
    for ch in list(cat.text_channels):
        info = ticket_get(ch.id)
        if not info:
            continue
        owner = ctx.guild.get_member(info.get("owner"))
        winner = ctx.guild.get_member(info.get("claimer")) if info.get("claimer") else None
        await apply_ticket_perms(ch, owner, winner)
        fixed += 1
        await asyncio.sleep(0.3)
    await ctx.reply(f"Re-locked **{fixed}** ticket(s).", mention_author=False)


# ---------------------------------------------------------------- templates cmds
@bot.command(name="saveall")
@commands.guild_only()
async def saveall(ctx):
    guild = ctx.guild
    if not is_admin(ctx.author, guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    await ctx.reply("What would you like to name this template?", mention_author=False)

    def check(m):
        return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id

    try:
        msg = await bot.wait_for("message", check=check, timeout=90)
    except asyncio.TimeoutError:
        return await ctx.reply("Timed out — run `!saveall` again.", mention_author=False)

    name = msg.content.strip()[:40]
    if not name:
        return await ctx.reply("Empty name — cancelled.", mention_author=False)

    payload = snapshot(guild)
    template_save(name, payload)

    await ctx.reply(
        f"successfully saved as **{name}**\n"
        f"`{len(payload['roles'])}` roles · `{len(payload['categories'])}` categories · "
        f"`{len(payload['channels'])}` channels.", mention_author=False)


@bot.command(name="deleteall")
@commands.guild_only()
async def deleteall(ctx):
    guild = ctx.guild
    if not is_admin(ctx.author, guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)
    if not guild.me.guild_permissions.manage_channels:
        return await ctx.reply("I need **Manage Channels**.", mention_author=False)

    roles = [r for r in guild.roles if not r.is_default() and not r.managed]
    await ctx.reply(
        f"⚠️ This deletes **{len(guild.channels)}** channels and **{len(roles)}** roles.\n"
        "Type `yes` within 30 seconds to confirm. A snapshot is saved automatically first.",
        mention_author=False)

    def check(m):
        return (m.author.id == ctx.author.id and m.channel.id == ctx.channel.id
                and m.content.strip().lower() == "yes")

    try:
        await bot.wait_for("message", check=check, timeout=30)
    except asyncio.TimeoutError:
        return await ctx.reply("Cancelled.", mention_author=False)

    author = ctx.author
    snap_name = f"{SNAPSHOT_PREFIX}_{int(time.time())}"
    try:
        template_save(snap_name, snapshot(guild))
        prune_snapshots()
    except Exception as exc:
        print("snapshot failed", repr(exc))

    await ctx.reply(f"Deleting everything… (saved `{snap_name}` first)", mention_author=False)
    await asyncio.sleep(2)

    channels = sorted(guild.channels,
                      key=lambda c: 0 if c.type is not discord.ChannelType.category else 1)
    removed = 0
    for ch in channels:
        try:
            await ch.delete(reason=DELETE_REASON)
            removed += 1
        except discord.HTTPException:
            pass
        await asyncio.sleep(0.3)

    rremoved = 0
    for role in list(guild.roles):
        if role.is_default() or role.managed:
            continue
        try:
            await role.delete(reason=DELETE_REASON)
            rremoved += 1
        except discord.HTTPException:
            pass
        await asyncio.sleep(0.3)

    try:
        await author.send(f"Deleted **{removed}** channels and **{rremoved}** roles.\n"
                          f"Snapshot saved as `{snap_name}` — run `!restore` to bring it back.")
    except discord.Forbidden:
        pass


@bot.command(name="restore")
@commands.guild_only()
async def restore(ctx):
    guild = ctx.guild
    if not is_admin(ctx.author, guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)
    if not guild.me.guild_permissions.manage_channels or not guild.me.guild_permissions.manage_roles:
        return await ctx.reply("I need **Manage Channels** and **Manage Roles**.", mention_author=False)

    snaps = sorted(snapshots_all().items(), key=lambda kv: -kv[1].get("saved", 0))

    if snaps:
        name, payload = snaps[0]
        await ctx.reply(
            f"Found snapshot `{name}` from <t:{payload.get('saved', 0)}:R> — "
            f"`{len(payload.get('roles', []))}` roles, `{len(payload.get('channels', []))}` channels.\n"
            "Type `yes` to restore it.", mention_author=False)

        def check(m):
            return (m.author.id == ctx.author.id and m.channel.id == ctx.channel.id
                    and m.content.strip().lower() == "yes")

        try:
            await bot.wait_for("message", check=check, timeout=30)
        except asyncio.TimeoutError:
            return await ctx.reply("Cancelled.", mention_author=False)

        async def notify():
            try:
                await ctx.author.send(f"Snapshot `{name}` restored in **{guild.name}**.")
            except discord.Forbidden:
                pass

        await restore_template(guild, payload, notify)
        return

    if not guild.me.guild_permissions.view_audit_log:
        return await ctx.reply(
            "No snapshot saved and I can't read the audit log — give me **View Audit Log** and rerun.",
            mention_author=False)

    cutoff = discord.utils.utcnow() - datetime.timedelta(hours=24)
    chans = await scan_audit(guild, discord.AuditLogAction.channel_delete, cutoff, guild.me.id)
    roles = await scan_audit(guild, discord.AuditLogAction.role_delete, cutoff, guild.me.id)

    if not chans and not roles:
        return await ctx.reply(
            "Nothing found. No snapshot saved, and no deletes by me with reason `deleteall` in the last 24h.",
            mention_author=False)

    await ctx.reply(
        f"Audit log shows **{len(chans)}** channels and **{len(roles)}** roles deleted by me.\n"
        "Names and types come back, but channel permissions can't be recovered from the audit log.\n"
        "Type `yes` to rebuild.", mention_author=False)

    def check(m):
        return (m.author.id == ctx.author.id and m.channel.id == ctx.channel.id
                and m.content.strip().lower() == "yes")

    try:
        await bot.wait_for("message", check=check, timeout=30)
    except asyncio.TimeoutError:
        return await ctx.reply("Cancelled.", mention_author=False)

    author = ctx.author
    await ctx.reply("Rebuilding from the audit log…", mention_author=False)

    async def progress(text):
        try:
            await author.send(text)
        except discord.Forbidden:
            pass

    try:
        added, skipped, role_count = await audit_rebuild(guild, progress)
    except discord.Forbidden:
        return await ctx.reply("I lost **View Audit Log** partway through.", mention_author=False)

    try:
        await author.send(
            f"Rebuild done — **{added}** channels created, **{skipped}** already existed, "
            f"**{role_count}** roles created.\n"
            "Check category placements and permissions, then run `!saveall` so this can't happen again.")
    except discord.Forbidden:
        pass


@bot.command(name="overridesetup")
@commands.guild_only()
async def overridesetup(ctx, mode: str = None):
    guild = ctx.guild
    if not is_admin(ctx.author, guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    me = guild.me
    if not me.guild_permissions.manage_channels or not me.guild_permissions.manage_roles:
        return await ctx.reply("I need **Manage Channels** and **Manage Roles**.", mention_author=False)

    keep = (mode or "").lower() in ("keep", "edit")
    total = sum(len(c) for _, _, c in SETUP_LAYOUT) + len(REWARD_CHANNELS) + 5
    await ctx.reply(
        f"⚠️ Full rebuild — `{len(SETUP_ROLES) + len(MILESTONES) + len(CORE_ROLES)}` roles, "
        f"`{total}` channels across `{len(SETUP_LAYOUT) + 2}` categories.\n"
        + ("Existing channels are **edited in place**."
           if keep else
           "Existing channels in those categories are **deleted and recreated** — message history there is lost. Use `!overridesetup keep` to preserve it.")
        + "\nType `yes` within 30 seconds.", mention_author=False)

    def check(m):
        return (m.author.id == ctx.author.id and m.channel.id == ctx.channel.id
                and m.content.strip().lower() == "yes")

    try:
        await bot.wait_for("message", check=check, timeout=30)
    except asyncio.TimeoutError:
        return await ctx.reply("Cancelled.", mention_author=False)

    author = ctx.author
    await ctx.reply("Rebuilding everything…", mention_author=False)

    report = {"roles": 0, "categories": 0, "channels": 0, "failed": 0}

    for name, colour, hoist, mentionable in SETUP_ROLES:
        try:
            role = discord.utils.get(guild.roles, name=name)
            if role is None:
                await guild.create_role(name=name, colour=discord.Color(colour), hoist=hoist,
                                        mentionable=mentionable, reason="overridesetup")
                report["roles"] += 1
            else:
                await role.edit(colour=discord.Color(colour), hoist=hoist,
                                mentionable=mentionable, reason="overridesetup")
        except discord.HTTPException:
            report["failed"] += 1
        await asyncio.sleep(0.2)

    for key, name, colour, perms in CORE_ROLES:
        fallback = {"chef_role": CHEF_ROLE_ID, "buyers_role": BUYERS_ROLE_ID,
                    "ordered_role": ORDERED_ROLE_ID, "locked_role": LOCKED_ROLE_ID}.get(key, 0)
        try:
            role = guild.get_role(role_id(guild, key, fallback))
            if role is None:
                role = await guild.create_role(name=name, colour=discord.Color(colour),
                                               permissions=perms, reason="overridesetup")
                report["roles"] += 1
            else:
                await role.edit(permissions=perms, reason="overridesetup")
            gkey(guild.id, key, role.id)
        except discord.HTTPException:
            report["failed"] += 1
        await asyncio.sleep(0.2)

    chefs = chef_role(guild)
    buyers = buyers_role(guild)
    made = {}
    for cat_name, cat_kind, chans in SETUP_LAYOUT:
        try:
            ow = setup_overwrites(guild, cat_kind, chefs, buyers, me)
            cat = discord.utils.get(guild.categories, name=cat_name)
            if cat is None:
                cat = await guild.create_category(cat_name, overwrites=ow, reason="overridesetup")
                report["categories"] += 1
            else:
                await cat.edit(overwrites=ow, reason="overridesetup")
        except discord.HTTPException:
            report["failed"] += 1
            continue
        await asyncio.sleep(0.3)

        if not keep:
            for old in list(cat.channels):
                try:
                    await old.delete(reason="overridesetup")
                except discord.HTTPException:
                    report["failed"] += 1
                await asyncio.sleep(0.3)

        for ch_name, ch_kind in chans:
            try:
                chow = setup_overwrites(guild, ch_kind, chefs, buyers, me)
                existing = None if not keep else discord.utils.get(cat.channels, name=ch_name)
                if existing:
                    await existing.edit(overwrites=chow, reason="overridesetup")
                    ch = existing
                else:
                    ch = await guild.create_text_channel(ch_name, category=cat, overwrites=chow,
                                                         reason="overridesetup")
                    report["channels"] += 1
                made[ch_name] = ch
            except discord.HTTPException:
                report["failed"] += 1
            await asyncio.sleep(0.35)

    for key, name in (("order_channel", "order-here"), ("status_channel", "status"),
                      ("chefs_channel", "chefs-on-duty"), ("announce_channel", "announcements"),
                      ("verify_channel", "verify")):
        if made.get(name):
            gkey(guild.id, key, made[name].id)

    everyone = guild.default_role
    ro = {everyone: discord.PermissionOverwrite(view_channel=False)}

    def merge(base):
        d = dict(base)
        if buyers:
            d[buyers] = discord.PermissionOverwrite(view_channel=True, read_message_history=True,
                                                    add_reactions=True)
        if chefs:
            d[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                   read_message_history=True, attach_files=True,
                                                   manage_messages=True, add_reactions=True)
        d[me] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                            manage_channels=True, manage_messages=True,
                                            embed_links=True, attach_files=True)
        return d

    try:
        await build_rewards(guild, ro, merge)
    except discord.HTTPException:
        report["failed"] += 1

    await autosetup(ctx)

    pay = made.get("payment-info")
    if pay and not [m async for m in pay.history(limit=1)]:
        try:
            await pay.send(embed=build_payinfo(), file=logo())
        except discord.HTTPException:
            pass

    for product in PRODUCTS:
        seed_stock(product)

    await seed_texts(guild, made, force=True)
    await ensure_panels(guild)
    await evaluate_chefs(guild)

    try:
        await author.send(
            f"Rebuild finished in **{guild.name}**.\n"
            f"Roles created: **{report['roles']}** · categories created: **{report['categories']}** · "
            f"channels created: **{report['channels']}** · failures: **{report['failed']}**\n"
            "Verify panel is posted. Run `!saveall` now.")
    except discord.Forbidden:
        pass


@bot.command(name="templates")
@commands.guild_only()
async def templates_cmd(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)
    tpls = templates_all()
    if not tpls:
        return await ctx.reply("No templates saved. Run `!saveall` first.", mention_author=False)

    e = base_embed("📦 SAVED TEMPLATES", "Restore one with `!setup <name>`.")
    for name, data in sorted(tpls.items(), key=lambda kv: -kv[1].get("saved", 0)):
        e.add_field(
            name=name,
            value=f"<t:{data.get('saved', 0)}:R> · `{len(data.get('roles', []))}` roles · "
                  f"`{len(data.get('channels', []))}` channels",
            inline=False)
    e.set_footer(text=f"{BRAND} • templates")
    await ctx.reply(embed=e, file=logo(), mention_author=False)


@bot.command(name="deltemplate")
@commands.guild_only()
async def deltemplate(ctx, *, name: str):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)
    if not template_get(name):
        return await ctx.reply(f"No template called **{name}**.", mention_author=False)
    template_del(name)
    await ctx.reply(f"Deleted template **{name}**.", mention_author=False)


@bot.command(name="seedtexts")
@commands.guild_only()
async def seedtexts(ctx, force: str = None):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    made = text_channels_of(ctx.guild)
    if not made:
        return await ctx.reply("None of the standard channels exist — run `!setup` first.",
                               mention_author=False)

    hard = (force or "").lower() in ("force", "over", "yes")
    await ctx.reply(f"Posting copy into **{len(made)}** channel(s){' (overwriting)' if hard else ''}…",
                    mention_author=False)
    await seed_texts(ctx.guild, made, force=hard)
    await ctx.reply("Done. Use `!seedtexts force` if any channel was skipped.", mention_author=False)


@bot.command(name="reseed")
@commands.guild_only()
async def reseed(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    made = text_channels_of(ctx.guild)
    if not made:
        return await ctx.reply("None of the standard channels exist — run `!setup` first.",
                               mention_author=False)

    await ctx.reply("Reposting all bot messages and panels…", mention_author=False)
    await seed_texts(ctx.guild, made, force=True)
    await ensure_panels(ctx.guild)
    await ctx.reply("Done. Messages and panels reposted.", mention_author=False)


# ---------------------------------------------------------------- auto cmds
@bot.command(name="autosetup")
@commands.guild_only()
async def autosetup(ctx):
    guild = ctx.guild
    if not is_admin(ctx.author, guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    await ctx.reply("Building **AUTOMATED SYSTEM**…", mention_author=False)

    everyone = guild.default_role
    chefs = chef_role(guild)
    buyers = buyers_role(guild)
    ro = {everyone: discord.PermissionOverwrite(view_channel=False)}
    staff = {}
    if buyers:
        staff[buyers] = discord.PermissionOverwrite(view_channel=True, read_message_history=True,
                                                    add_reactions=True)
    if chefs:
        staff[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                   read_message_history=True, attach_files=True,
                                                   manage_messages=True, add_reactions=True)

    def merge(base):
        d = dict(base)
        d.update(staff)
        d[guild.me] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                  manage_channels=True, manage_messages=True,
                                                  embed_links=True, attach_files=True)
        return d

    cat = discord.utils.get(guild.categories, name=AUTO_CATEGORY)
    if not cat:
        cat = await guild.create_category(AUTO_CATEGORY, overwrites=merge({}), reason="auto system")
    else:
        await cat.edit(overwrites=merge({}), reason="auto system")

    made = {}
    for product, cfg in PRODUCTS.items():
        ch = discord.utils.find(lambda c, n=cfg["channel"]: c.name == n and c.category == cat,
                                guild.text_channels)
        if not ch:
            ch = await guild.create_text_channel(cfg["channel"], category=cat, overwrites=merge(ro),
                                                 topic=f"{BRAND} • {cfg['label']} • ${cfg['price']:.2f}",
                                                 reason="auto system")
        else:
            await ch.edit(overwrites=merge(ro), topic=f"{BRAND} • {cfg['label']} • ${cfg['price']:.2f}",
                          reason="auto system")
        made[product] = ch
        gkey(guild.id, f"shop_{product}_channel", ch.id)
        seed_stock(product)

    pay = discord.utils.find(lambda c: c.name == AUTO_PAY_CHANNEL and c.category == cat, guild.text_channels)
    if not pay:
        pay = await guild.create_text_channel(AUTO_PAY_CHANNEL, category=cat, overwrites=merge(ro),
                                              reason="auto system")
    else:
        await pay.edit(overwrites=merge(ro), reason="auto system")
    gkey(guild.id, "auto_pay_channel", pay.id)

    log = discord.utils.find(lambda c: c.name == AUTO_LOG_CHANNEL and c.category == cat, guild.text_channels)
    if not log:
        log = await guild.create_text_channel(AUTO_LOG_CHANNEL, category=cat,
                                              overwrites=merge({everyone: discord.PermissionOverwrite(
                                                  view_channel=False)}), reason="auto system")
    gkey(guild.id, "auto_log_channel", log.id)

    if not [m async for m in pay.history(limit=1)]:
        await pay.send(embed=build_payinfo(), file=logo())
    if not [m async for m in log.history(limit=1)]:
        await log.send(embed=base_embed("🧾 CHECKOUT LOGS",
                                        "Every auto purchase lands here with buyer, product, amount and note.\n"
                                        "`!deny <note>` restocks an order if the money never landed."),
                       file=logo())

    posted = await refresh_all_shops(guild)

    await ctx.send(
        "Done.\n"
        + "\n".join(f"{PRODUCTS[p]['emoji']} {made[p].mention} — panel {'posted' if posted[p] else '**FAILED**'} · "
                    f"stock `{len(stock_all(p))}`" for p in PRODUCTS)
        + f"\n{pay.mention} · {log.mention}",
        delete_after=90)


@bot.command(name="panelpost")
@commands.guild_only()
async def panelpost(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    posted = await refresh_all_shops(ctx.guild)
    await ctx.reply("\n".join(f"{PRODUCTS[p]['emoji']} {'ok' if posted[p] else '**failed**'}" for p in PRODUCTS),
                    mention_author=False)


@bot.command(name="restocked")
@commands.guild_only()
async def restocked(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await ctx.reply("Pick a product:", view=RestockView(), mention_author=False)


@bot.command(name="seedstock")
@commands.guild_only()
async def seedstock(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    added = {p: seed_stock(p) for p in PRODUCTS}
    await refresh_all_shops(ctx.guild)
    await ctx.reply("Seeded: " + ", ".join(f"{p} +{n}" for p, n in added.items()), mention_author=False)


@bot.command(name="stock")
@commands.guild_only()
async def stock_cmd(ctx):
    lines = [f"{PRODUCTS[p]['emoji']} **{PRODUCTS[p]['label']}** — `{len(stock_all(p))}`"
             for p in PRODUCTS]
    await ctx.reply("\n".join(lines), mention_author=False)


@bot.command(name="paid")
@commands.guild_only()
async def paid_cmd(ctx, note: str):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    order = order_get(note)
    if not order:
        return await ctx.reply("No such note.", mention_author=False)
    if order["status"] != "awaiting":
        return await ctx.reply(f"Already **{order['status']}**.", mention_author=False)
    await fulfill(ctx.guild, note)
    await ctx.reply(f"`{note}` delivered.", mention_author=False)


@bot.command(name="deny")
@commands.guild_only()
async def deny_cmd(ctx, note: str):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    order = order_get(note)
    if not order:
        return await ctx.reply("No such note.", mention_author=False)
    if order.get("line"):
        stock_push_back(order["product"], order["line"])
    order["status"] = "denied"
    order_set(note, order)
    await refresh_shop(ctx.guild, order["product"])
    await ctx.reply(f"`{note}` voided and restocked.", mention_author=False)


@bot.command(name="otp")
async def otp_cmd(ctx, *, target: str = None):
    if target:
        status, data = await api_post("/getloginotp",
                                      {"Service": "Doordash", "EmailorPhoneNumber": target})
        for key in ("otp", "code", "login_otp", "token"):
            if data.get(key):
                return await ctx.reply(embed=base_embed("🔑 LOGIN CODE", f"**{data[key]}**\nfor `{target}`"),
                                       file=logo(), mention_author=False)
        return await ctx.reply(f"No code yet: `{json.dumps(data)[:300]}`", mention_author=False)

    mine = purchases_of(ctx.author.id)
    products = [p for p in PRODUCTS if any(x["product"] == p for x in mine)]
    if not products:
        return await ctx.reply("You haven't bought anything yet.", mention_author=False)

    view = discord.ui.View(timeout=300)
    view.add_item(OTPProductSelect(products))
    await ctx.reply("Pick a service:", view=view, mention_author=False)


# ---------------------------------------------------------------- rewards
@bot.command(name="invites")
@commands.guild_only()
async def invites_cmd(ctx, member: discord.Member = None):
    target = member or ctx.author
    info = invites_of(ctx.guild.id, target.id)
    count = len(info["invited"])
    nxt = next(((n, d) for n, d, _ in MILESTONES if n > count), None)

    e = base_embed(f"📨 {target.display_name}",
                   f"**{count}** invite(s) tracked.\n"
                   + (f"**{nxt[0] - count}** more → **{nxt[1]}**" if nxt else "**Max tier unlocked.**"))
    if info["invited"]:
        names = []
        for uid in info["invited"][-10:]:
            m = ctx.guild.get_member(int(uid))
            names.append(m.display_name if m else f"`{uid}`")
        e.add_field(name="Invited", value="\n".join(names), inline=False)
    e.set_footer(text=f"{BRAND} • invites")
    await ctx.reply(embed=e, file=logo(), mention_author=False)


@bot.command(name="myinvite")
@commands.guild_only()
async def myinvite(ctx):
    try:
        inv = await personal_invite(ctx.guild, ctx.author)
    except discord.Forbidden:
        return await ctx.reply("I need **Manage Server** to make invite links.", mention_author=False)

    info = invites_of(ctx.guild.id, ctx.author.id)
    count = len(info["invited"])
    nxt = next(((n, d) for n, d, _ in MILESTONES if n > count), None)

    e = base_embed("🔗 YOUR INVITE LINK",
                   f"`{inv.url}`\n\n**{count}** invite(s) tracked."
                   + (f"\n**{nxt[0] - count}** more → **{nxt[1]}**" if nxt else "\n**Max tier unlocked.**"))
    e.set_footer(text=f"{BRAND} • invite")
    await ctx.reply(embed=e, file=logo(), mention_author=False)


@bot.command(name="rewardsetup")
@commands.guild_only()
async def rewardsetup(ctx):
    guild = ctx.guild
    if not is_admin(ctx.author, guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    me = guild.me
    if not me.guild_permissions.manage_channels:
        return await ctx.reply("I need **Manage Channels** to build this.", mention_author=False)
    if not me.guild_permissions.manage_guild:
        return await ctx.reply("I need **Manage Server** so invite links can be created and tracked.",
                               mention_author=False)

    await ctx.reply("Building **REWARDS FOR BIGBACKS**…", mention_author=False)

    everyone = guild.default_role
    chefs = chef_role(guild)
    buyers = buyers_role(guild)
    ro = {everyone: discord.PermissionOverwrite(view_channel=False)}

    def merge(base):
        d = dict(base)
        if buyers:
            d[buyers] = discord.PermissionOverwrite(view_channel=True, read_message_history=True,
                                                    add_reactions=True)
        if chefs:
            d[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                   read_message_history=True, attach_files=True,
                                                   manage_messages=True, add_reactions=True)
        d[me] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                            manage_channels=True, manage_messages=True,
                                            embed_links=True, attach_files=True)
        return d

    made = await build_rewards(guild, ro, merge)

    await ctx.send(
        f"Done. Built **{REWARD_CATEGORY}** → {made['faq'].mention}, "
        f"{made['rewards'].mention}, {made['invites'].mention}.\n"
        f"{len(MILESTONES)} reward roles created. Tracker is live — run `!myinvite` to test a link.",
        delete_after=60)


@bot.command(name="inviteseed")
@commands.guild_only()
async def inviteseed(ctx, member: discord.Member, count: int = 10):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    d = load_data()
    inv = d.setdefault("invites", {}).setdefault(str(ctx.guild.id), {})
    entry = inv.setdefault(str(member.id), {"invited": []})
    pool = [m for m in ctx.guild.members if not m.bot and m.id != member.id]
    for m in pool[:count]:
        if str(m.id) not in entry["invited"]:
            entry["invited"].append(str(m.id))
    entry["count"] = len(entry["invited"])
    save_data(d)
    await grant_milestones(ctx.guild, member, entry["count"])
    await refresh_rewards(ctx.guild)
    await ctx.reply(f"{member.display_name} → **{entry['count']}** invites.", mention_author=False)


# ---------------------------------------------------------------- slash
@bot.tree.command(name="vouch", description="Leave a vouch and earn XP")
@app_commands.describe(message="What happened", stars="1 to 5", proof="Optional screenshot")
async def vouch(itx: discord.Interaction, message: str = "", stars: app_commands.Range[int, 1, 5] = 5,
                proof: discord.Attachment = None):
    await itx.response.send_modal(VouchModal(message, str(stars), proof))


@bot.tree.command(name="xp", description="Check your XP and level")
async def xp_cmd(itx: discord.Interaction, member: discord.Member = None):
    target = member or itx.user
    xp = get_xp(target.id)
    into, need = level_progress(xp)
    filled = round(into / need * 12)
    e = base_embed(f"⭐ {target.display_name}",
                   f"**Level {level_of(xp)}**\n`{'█' * filled}{'░' * (12 - filled)}` {into}/{need}\n\n"
                   f"**{xp:,} XP** total · {load_data().get('vouch_count', 0):,} vouches on record")
    e.set_footer(text=f"{BRAND} • +25 XP per vouch")
    await itx.response.send_message(embed=e, file=logo())


# ---------------------------------------------------------------- setup
async def build_default(guild, ctx):
    chefs = chef_role(guild)
    buyers = buyers_role(guild)
    if not chefs:
        await ctx.reply("Chef role not found. Check CHEF_ROLE_ID.", mention_author=False)
        return

    role_specs = [("Loyal Customer", 0xE8B33A), ("foodplug", 0x5865F2)]
    for name, colour in role_specs:
        r = discord.utils.get(guild.roles, name=name)
        if not r:
            await guild.create_role(name=name, colour=discord.Color(colour), hoist=True, mentionable=True)
    await chefs.edit(permissions=CHEF_PERMS)

    everyone = guild.default_role
    hidden = {everyone: discord.PermissionOverwrite(view_channel=False)}
    verify_ow = {everyone: discord.PermissionOverwrite(view_channel=True, send_messages=False,
                                                       read_message_history=True)}
    staff = {}
    if buyers:
        staff[buyers] = discord.PermissionOverwrite(view_channel=True, read_message_history=True,
                                                    add_reactions=True)
    staff[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                               read_message_history=True, attach_files=True,
                                               manage_messages=True, add_reactions=True)

    def merge(base):
        d = dict(base)
        d.update(staff)
        d[guild.me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        return d

    layout = [
        ("✅ VERIFY", [("verify", verify_ow)]),
        ("📌 START HERE", [("welcome", hidden), ("rules", hidden), ("announcements", hidden)]),
        ("🍔 ORDER HERE", [("menu", hidden), ("status", hidden), ("order-here", hidden),
                           ("how-to-order", hidden)]),
        ("💬 COMMUNITY", [("general", hidden), ("vouches", hidden)]),
        ("🎫 SUPPORT", [("chefs-on-duty", hidden), ("faq", hidden), ("support", hidden)]),
    ]

    made = {}
    for cat_name, chans in layout:
        cat = discord.utils.get(guild.categories, name=cat_name)
        if not cat:
            cat = await guild.create_category(cat_name, overwrites=merge({}))
        for ch_name, over in chans:
            matches = [c for c in guild.text_channels if c.name.casefold() == ch_name.casefold()]
            if matches:
                ch = matches[0]
            else:
                ch = await guild.create_text_channel(ch_name, category=cat, overwrites=merge(over))
            made[ch_name] = ch

    await ensure_ticket_category(guild)

    await build_rewards(guild, hidden, merge)

    gkey(guild.id, "order_channel", made["order-here"].id)
    gkey(guild.id, "status_channel", made["status"].id)
    gkey(guild.id, "chefs_channel", made["chefs-on-duty"].id)
    gkey(guild.id, "announce_channel", made["announcements"].id)
    gkey(guild.id, "verify_channel", made["verify"].id)
    gkey(guild.id, "chef_role", chefs.id)
    gkey(guild.id, "state", state_of(guild))

    await seed_texts(guild, made)
    await ensure_panels(guild)
    await evaluate_chefs(guild)
    await ctx.send(f"Done. Everything is locked behind verify. Panel: {made['order-here'].mention}",
                   delete_after=30)


@bot.command()
@commands.guild_only()
async def setup(ctx, *, name: str = None):
    guild = ctx.guild
    if not is_admin(ctx.author, guild):
        return await ctx.reply("You need the setup role or Administrator.", mention_author=False)

    me = guild.me
    if not me.guild_permissions.manage_channels or not me.guild_permissions.manage_roles:
        return await ctx.reply("I need **Manage Channels** and **Manage Roles**.", mention_author=False)

    tpls = templates_all()

    async def do_restore(chosen):
        await ctx.reply(f"Restoring **{chosen}**…", mention_author=False)
        await asyncio.sleep(1)

        async def notify():
            try:
                await ctx.author.send(f"Template **{chosen}** restored in **{guild.name}**.")
            except discord.Forbidden:
                pass

        await restore_template(guild, tpls[chosen], notify)

    if name:
        if name not in tpls:
            listing = "\n".join(f"• **{n}**" for n in tpls) or "*none saved*"
            return await ctx.reply(f"No template called **{name}**.\n\n{listing}", mention_author=False)
        return await do_restore(name)

    if not tpls:
        await ctx.reply("No templates saved — building the default layout instead.", mention_author=False)
        return await build_default(guild, ctx)

    e = base_embed("📦 PICK A TEMPLATE",
                   "Type the **exact name** of a template below within 90 seconds.\n"
                   "Type `default` to build the stock layout instead.")
    for tpl_name, data in sorted(tpls.items(), key=lambda kv: -kv[1].get("saved", 0)):
        e.add_field(
            name=tpl_name,
            value=f"<t:{data.get('saved', 0)}:R> · `{len(data.get('roles', []))}` roles · "
                  f"`{len(data.get('channels', []))}` channels",
            inline=False)
    e.set_footer(text=f"{BRAND} • setup")
    await ctx.reply(embed=e, file=logo(), mention_author=False)

    def check(m):
        return m.author.id == ctx.author.id and m.channel.id == ctx.channel.id

    try:
        msg = await bot.wait_for("message", check=check, timeout=90)
    except asyncio.TimeoutError:
        return await ctx.reply("Timed out — run `!setup` again.", mention_author=False)

    picked = msg.content.strip()
    if picked.lower() == "default":
        return await build_default(guild, ctx)
    if picked not in tpls:
        listing = "\n".join(f"• **{n}**" for n in tpls)
        return await ctx.reply(f"No template called **{picked}**.\n\n{listing}", mention_author=False)
    await do_restore(picked)


@bot.command()
@commands.has_permissions(administrator=True)
async def panel(ctx):
    await sync_panel(ctx.guild)
    await ctx.reply("Panel updated.", mention_author=False)


@bot.command(name="orderhere")
@commands.guild_only()
async def orderhere(ctx):
    if not is_admin(ctx.author, ctx.guild) and not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)

    guild = ctx.guild
    if not guild.me.guild_permissions.manage_channels:
        return await ctx.reply("I need **Manage Channels** to rebuild this.", mention_author=False)

    chefs = chef_role(guild)
    buyers = buyers_role(guild)
    me = guild.me
    ow = setup_overwrites(guild, "ro", chefs, buyers, me)

    cat = discord.utils.get(guild.categories, name=ORDER_CATEGORY)
    if cat is None:
        cat = discord.utils.get(guild.categories, name="ORDER HERE")
    if cat is None:
        cat = await guild.create_category(ORDER_CATEGORY, overwrites=ow, reason="orderhere")
    else:
        await cat.edit(name=ORDER_CATEGORY, overwrites=ow, reason="orderhere")

    ch = discord.utils.get(cat.text_channels, name="order-here") \
        or discord.utils.get(guild.text_channels, name="order-here")
    if ch is None:
        ch = await guild.create_text_channel("order-here", category=cat, overwrites=ow,
                                             topic=f"{BRAND} • order here", reason="orderhere")
    else:
        await ch.edit(category=cat, overwrites=ow, topic=f"{BRAND} • order here", reason="orderhere")

    gkey(guild.id, "order_channel", ch.id)

    for name in ("menu", "status", "how-to-order"):
        sub = discord.utils.get(guild.text_channels, name=name)
        if sub is None:
            sub = await guild.create_text_channel(name, category=cat, overwrites=ow,
                                                 topic=f"{BRAND} • {name}", reason="orderhere")
        elif sub.category != cat:
            await sub.edit(category=cat, overwrites=ow, reason="orderhere")

    await sync_panel(guild)
    await refresh_boards(guild)
    await evaluate_chefs(guild)
    await ctx.reply(f"{ch.mention} is back with the order panel. "
                    f"Direct Order, Uber Eats, Check Price, Menu and Pricing all live again.",
                    mention_author=False)


@bot.command()
async def ping(ctx):
    await ctx.reply(f"`{round(bot.latency * 1000)}ms`", mention_author=False)


# ---------------------------------------------------------------- spam
spam_tasks = {}


async def blast(guild, text, skip=None):
    sent = failed = 0
    for ch in guild.text_channels:
        if ch.id == skip:
            continue
        if not ch.permissions_for(guild.me).send_messages:
            continue
        try:
            await ch.send(text)
            sent += 1
        except discord.HTTPException:
            failed += 1
        await asyncio.sleep(0.5)
    return sent, failed


async def spam_loop(guild, text, interval, skip):
    while True:
        await blast(guild, text, skip)
        await asyncio.sleep(interval)


@bot.command(name="spam")
@commands.guild_only()
async def spam(ctx, *, text: str = None):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)

    if not text or not text.strip():
        return await ctx.reply(
            "**Usage**\n"
            "`!spam <message>` — one blast into every channel.\n"
            "`!spam <message> --loop [seconds]` — keeps going until `!stopspam`.\n"
            "`!spam server` — shortcut for loop mode.\n\n"
            "Interval defaults to 20s, minimum 5s.",
            mention_author=False)

    text = text.strip()[:2000]
    words = text.split()
    loop = "--loop" in words
    interval = 20

    if loop:
        idx = words.index("--loop")
        tail = words[idx + 1:]
        if tail and tail[0].isdigit():
            interval = max(5, int(tail[0]))
        words = words[:idx]
    elif text.lower() == "server":
        loop = True

    if words:
        text = " ".join(words)

    if loop:
        old = spam_tasks.pop(ctx.guild.id, None)
        if old:
            old.cancel()
        task = bot.loop.create_task(spam_loop(ctx.guild, text, interval, ctx.channel.id))
        spam_tasks[ctx.guild.id] = task
        return await ctx.reply(
            f"Looping **{text[:80]}** every **{interval}s** in every channel. `!stopspam` to stop.",
            mention_author=False)

    await ctx.reply(f"Blasting **{text[:80]}** into every channel…", mention_author=False)
    sent, failed = await blast(ctx.guild, text, ctx.channel.id)
    await ctx.reply(f"Sent **{sent}** · failed **{failed}**.", mention_author=False)


@bot.command(name="stopspam")
@commands.guild_only()
async def stopspam(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    task = spam_tasks.pop(ctx.guild.id, None)
    if not task:
        return await ctx.reply("Nothing running.", mention_author=False)
    task.cancel()
    await ctx.reply("Stopped.", mention_author=False)


if __name__ == "__main__":
    bot.run(TOKEN)
