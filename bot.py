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
BUYERS_ROLE_ID = 1582191422214504589      # foodplug
ORDERED_ROLE_ID = 1582191419932545165     # buyer
ADMIN_ROLE_ID = 1576840404513595534
LOCKED_ROLE_ID = 1576838712271306863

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
    ("chef_role", "Chef", 0xB71C1C, CHEF_PERMS),
    ("buyers_role", "foodplug", 0x3BA55D, discord.Permissions.none()),
    ("ordered_role", "Ordered", 0xE8B33A, discord.Permissions.none()),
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
    into = xp % 250
    return into, 250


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
    return guild.get_role(role_id(guild, "chef_role", CHEF_ROLE_ID))


def buyers_role(guild):
    return guild.get_role(role_id(guild, "buyers_role", BUYERS_ROLE_ID))


def ordered_role(guild):
    return guild.get_role(role_id(guild, "ordered_role", ORDERED_ROLE_ID))


def admin_role_id(guild):
    return role_id(guild, "admin_role", ADMIN_ROLE_ID)


def locked_role_id(guild):
    return role_id(guild, "locked_role", LOCKED_ROLE_ID)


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
        await itx.response.send_message(f"Ticket opened → {ch.mention}.", ephemeral=True)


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
        await itx.followup.send(f"Order opened → {ch.mention}. Drop your cart screenshot and any files in there.", ephemeral=True)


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
        await itx.followup.send(f"Order opened → {ch.mention}. Drop your cart screenshot in there.", ephemeral=True)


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
                                max_length=4000
