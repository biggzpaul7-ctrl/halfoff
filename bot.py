import asyncio
import datetime
import io
import json
import os
import pathlib
import secrets
import time
import urllib.parse

import aiohttp
import discord
from aiohttp import web
from discord.ext import commands
from PIL import Image, ImageDraw, ImageFont

TOKEN = os.getenv("DISCORD_TOKEN", "")
CLIENT_ID = os.getenv("CLIENT_ID")
CLIENT_SECRET = os.getenv("CLIENT_SECRET")
PUBLIC_BASE = (os.getenv("PUBLIC_BASE") or "").rstrip("/")
OAUTH_REDIRECT = f"{PUBLIC_BASE}/callback"
OHMYOTP_BASE = os.getenv("OHMYOTP_BASE", "https://api.ohmyotp.com")
CASHAPP_TAG = os.getenv("CASHAPP_TAG", "$Munchies")
PORT = int(os.getenv("PORT", "8080"))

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

WELCOME_CHANNEL_ID = 1581665444000000000
AUTO_LOG_CHANNEL = "auto-log"
AUTO_PAY_CHANNEL = "auto-pay"
DELETE_REASON = "munchies wipe"
SNAPSHOT_PREFIX = "snap:"
SNAPSHOT_KEEP = 5
PULL_DELAY = 1.2
CHEF_WATCH_SECONDS = 120

QUEUE_SECONDS = 40
IDLE_SECONDS = 300
ANSWER_SECONDS = 60
SPIN_TICK = 2
SPIN_FRAMES = ["✦", "✧", "⭐", "🌟", "💫", "✨", "💫", "🌟"]

ORDER_CATEGORY = "🍔 ORDER HERE"
REWARD_CATEGORY = "🏆 REWARDS"
TICKET_CATEGORY = "TICKETS"

ON_DUTY_STATES = (discord.Status.online, discord.Status.idle, discord.Status.dnd)

TEXT_CHANNELS = [
    "welcome", "rules", "announcements", "how-to-order", "order-here", "status",
    "chefs-on-duty", "vouches", "verify", "general",
    "doordash", "taco-bell", "chick-fil-a",
    AUTO_LOG_CHANNEL, AUTO_PAY_CHANNEL,
]

REWARD_CHANNELS = ["rewards", "invites"]

WATCH_CHANNELS = [("order_channel", "order-here"), ("status_channel", "status"),
                  ("chefs_channel", "chefs-on-duty")]

NO_CHEF_TEXT = ("No chef is on duty right now. You can still open a ticket — "
                "a chef picks it up as soon as they're back.")

STATES = {
    "open": ("🟢", "OPEN", "Chefs are on duty. Order away.", "Panel: {order} · watch {ann}."),
    "closed": ("🔴", "CLOSED", "Shop is closed for now.", "Back soon."),
    "maintenance": ("🟠", "MAINTENANCE", "Orders paused for maintenance.", "Back shortly."),
}

MILESTONES = [
    (3, "5% off every order, forever", "🥉"),
    (5, "Free Taco Bell reward", "🥈"),
    (10, "Free DoorDash account", "🥇"),
    (15, "Free Chick-fil-A reward", "💎"),
    (25, "Priority chef queue + $10 credit", "👑"),
]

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
        "blurb": ("Fresh DoorDash account with **40% off** already attached. Login in Safari with "
                  "Advanced Tracking on, clear website data first, and use a **new VCC**."),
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
        "blurb": ("Taco Bell account carrying a **Free Welcome Reward**. Email only — you pull "
                  "the login code yourself."),
    },
    "cfa": {
        "label": "Chick-fil-A Reward",
        "emoji": "🐔",
        "channel": "chick-fil-a",
        "price": 6.00,
        "cost": 1.50,
        "min_fields": 3,
        "otp": "ChickFilA",
        "short": "Reward loaded on a fresh account",
        "blurb": ("Chick-fil-A account with a **reward already loaded**. Email + password, then "
                  "pull the login code yourself."),
    },
}

SEED_STOCK = {
    "doordash": [
        "munchies01@mailbox.org|Passw0rd!01|+15550000001|40%",
        "munchies02@mailbox.org|Passw0rd!02|+15550000002|40%",
        "munchies03@mailbox.org|Passw0rd!03|+15550000003|40%",
    ],
    "tacobell": [
        "munchies01@mailbox.org|Free Welcome Reward",
        "munchies02@mailbox.org|Free Welcome Reward",
        "munchies03@mailbox.org|Free Welcome Reward",
    ],
    "cfa": [
        "munchies01@mailbox.org|Passw0rd!01|Free Sandwich:7d",
        "munchies02@mailbox.org|Passw0rd!02|Free Sandwich:7d",
        "munchies03@mailbox.org|Passw0rd!03|Free Sandwich:7d",
    ],
}

FAKE_VOUCH_MESSAGES = [
    "bro clucthed iangl hungry ashit", "Best eats", "best shop",
    "took a minute but came thru with order", "fast delivery",
    "couple hiccups but they valid", "legit", "legit", "legit took a minute doe",
    "fast delivery", "fasttt ashitt", "best plug out", "get ya 50% from em",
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
            "id": r.id, "name": r.name, "color": r.colour.value, "hoist": r.hoist,
            "mentionable": r.mentionable, "position": r.position,
            "permissions": r.permissions.value,
        })

    cats, chans = [], []
    for c in guild.channels:
        if c.type is discord.ChannelType.category:
            cats.append({"id": c.id, "name": c.name, "position": c.position,
                         "overwrites": ser_overwrites(c)})
            continue
        chans.append({
            "id": c.id, "name": c.name, "type": str(c.type),
            "category_id": c.category.id if c.category else None,
            "topic": getattr(c, "topic", None), "nsfw": getattr(c, "nsfw", False),
            "slowmode": getattr(c, "slowmode_delay", 0),
            "bitrate": getattr(c, "bitrate", None),
            "user_limit": getattr(c, "user_limit", None),
            "position": c.position, "overwrites": ser_overwrites(c),
        })

    return {
        "roles": roles, "categories": cats, "channels": chans,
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
                         "3. Tap **Direct Order** or **Uber Eats**.\n4. A ticket opens and a chef races for it.\n"
                         "5. Send your cart screenshot when a chef lands.\n\n"
                         f"Open a ticket here or ask in {general_ref}."),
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
                    name=rdata["name"], colour=discord.Color(rdata.get("color", 0)),
                    hoist=rdata.get("hoist", False), mentionable=rdata.get("mentionable", False),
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
                cat = await guild.create_category(cdata["name"], overwrites=ow_for(cdata.get("overwrites")),
                                                  reason="template restore")
            except discord.HTTPException:
                continue
        cat_map[cdata["id"]] = cat
        await asyncio.sleep(0.2)

    made = {}
    for cdata in sorted(payload.get("channels", []), key=lambda c: c.get("position", 0)):
        name = cdata["name"]
        cat = cat_map.get(cdata.get("category_id"))
        over = ow_for(cdata.get("overwrites"))
        try:
            if "news" in str(cdata.get("type", "")):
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
                name=name, colour=discord.Color(int(_field(e, "colour", 0)) or 0),
                hoist=bool(_field(e, "hoist", False)), mentionable=bool(_field(e, "mentionable", False)),
                permissions=discord.Permissions(int(_field(e, "permissions", 0)) or 0),
                reason="restore from audit log")
        except discord.HTTPException:
            continue
        old_roles[e.target.id] = role
        await asyncio.sleep(0.25)

    made = {}
    added = skipped = 0
    for e in chan_entries:
        kind = _kind_of(e)
        name = _field(e, "name")
        if not name:
            continue
        if kind is discord.ChannelType.category:
            if not discord.utils.get(guild.categories, name=name):
                try:
                    await guild.create_category(name, reason="restore from audit log")
                except discord.HTTPException:
                    pass
            continue
        if discord.utils.get(guild.text_channels, name=name):
            skipped += 1
            continue

        cat_id = _field(e, "category_id")
        cat = None
        if cat_id:
            parent = guild.get_channel(cat_id)
            if isinstance(parent, discord.CategoryChannel):
                cat = parent
        topic = _field(e, "topic")
        try:
            if kind is discord.ChannelType.voice:
                ch = await guild.create_voice_channel(
                    name, category=cat, bitrate=_field(e, "bitrate", 64000),
                    user_limit=_field(e, "user_limit", 0), reason="restore from audit log")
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
    d.setdefault("purchases", {}).setdefault(str(uid), []).append({"product": product, "line": line})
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
    stored = gkey(guild.id, "chef_role")
    if stored:
        role = guild.get_role(int(stored))
        if role:
            return role
    role = discord.utils.get(guild.roles, name=CHEF_ROLE_NAME)
    if role:
        return role
    return guild.get_role(CHEF_ROLE_ID)


def chef_ping(guild):
    role = chef_role(guild)
    return f"<@&{role.id}>" if role else "@chef"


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
    role = chef_role(guild)
    if not role:
        return []
    return [m for m in role.members if not m.bot]


def available_chefs(guild):
    if state_of(guild) != "open":
        return []
    members = chef_members(guild)
    if not members:
        return []
    live = [m for m in members if m.status in ON_DUTY_STATES]
    if live:
        return live
    return members


def online_chefs(guild):
    return available_chefs(guild)


def is_ticket(ctx):
    return bool(ctx.channel.category and ctx.channel.category.name == TICKET_CATEGORY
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
                                                manage_messages=True)
    ow[me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True,
                                         manage_messages=True, embed_links=True, attach_files=True)
    return ow


async def ticket_guard(ctx):
    if not is_ticket(ctx):
        await ctx.reply("Run that inside a ticket.", mention_author=False)
        return False
    if not is_chef(ctx.author, ctx.guild):
        await ctx.reply("Chefs only.", mention_author=False)
        return False
    return True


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
        ow[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                read_message_history=True, attach_files=True,
                                                manage_messages=True, manage_channels=True)

    cat = discord.utils.get(guild.categories, name=TICKET_CATEGORY)
    if cat is None:
        cat = await guild.create_category(TICKET_CATEGORY, overwrites=ow, reason="ticket system")
    else:
        await cat.edit(overwrites=ow, reason="ticket system")
    return cat


async def open_ticket(itx, title, fields):
    guild, member = itx.guild, itx.user
    cat = await ensure_ticket_category(guild)
    chefs = chef_role(guild)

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
                                                        attach_files=True, read_message_history=True,
                                                        manage_messages=True, manage_channels=True)

    ch = await guild.create_text_channel(
        f"{member.display_name[:20]}-{int(time.time()) % 10000}", category=cat,
        overwrites=overwrites, topic=f"{BRAND} • {title}", reason="ticket")

    ticket_set(ch.id, {"owner": member.id, "claimer": None, "queue_open": True,
                       "ts": int(time.time()), "title": title})

    e = base_embed(title, f"**Opened by** {member.mention}\n\n" +
                   "\n".join(f"**{k}**\n{v}" for k, v in fields))
    e.set_footer(text=f"{BRAND} • ticket")
    await ch.send(content=f"{member.mention} {chef_ping(guild)}",
                  embed=e, file=logo(),
                  allowed_mentions=discord.AllowedMentions(roles=True, users=True))
    await start_queue(ch)
    return ch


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
    await channel.edit(overwrites=ow)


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
            await msg.edit(embed=queue_closed_embed("Queue closed — a chef landed."), view=None)
        except discord.HTTPException:
            pass
        winner = channel.guild.get_member(state["winner"])
        if winner:
            await assign_winner(channel, winner)
        else:
            state["winner"] = None
            await channel.send("The chef who won left the server. Run `!queue` to reopen.")
        return

    try:
        await msg.edit(embed=queue_closed_embed("Nobody joined. `!queue` to reopen."), view=None)
    except discord.HTTPException:
        pass


async def start_queue(channel, note=None):
    state = queue_state.get(channel.id) or {}
    for key in ("spin", "runner", "idle"):
        task = state.get(key)
        if task and not task.done():
            task.cancel()

    info = ticket_get(channel.id) or {}
    owner = channel.guild.get_member(info.get("owner"))
    info["claimer"] = None
    info["queue_open"] = True
    ticket_set(channel.id, info)

    await apply_ticket_perms(channel, owner, None)

    state = {"winner": None, "queue_open": True, "spin": None, "runner": None, "idle": None}
    queue_state[channel.id] = state

    view = QueueView(channel.id)
    msg = await channel.send(content=note, embed=queue_embed(0, QUEUE_SECONDS), view=view)
    state["deadline"] = time.time() + QUEUE_SECONDS
    state["spin"] = bot.loop.create_task(spin_loop(channel, msg, state))
    state["runner"] = bot.loop.create_task(queue_runner(channel, state, msg, view))


async def assign_winner(channel, winner):
    info = ticket_get(channel.id) or {}
    info["claimer"] = winner.id
    info["queue_open"] = False
    ticket_set(channel.id, info)

    owner = channel.guild.get_member(info.get("owner"))
    await apply_ticket_perms(channel, owner, winner)

    state = queue_state.setdefault(channel.id, {})
    state["winner"] = winner.id
    state["last_spoke"] = time.time()

    await channel.send(f"{owner.mention if owner else ''} you're with {winner.mention}.")
    state["idle"] = bot.loop.create_task(idle_watch(channel, winner.id))


async def remove_winner(channel, text):
    info = ticket_get(channel.id) or {}
    info["claimer"] = None
    ticket_set(channel.id, info)
    state = queue_state.get(channel.id) or {}
    if state.get("idle") and not state["idle"].done():
        state["idle"].cancel()
    await channel.send(text)
    await start_queue(channel, note="Queue reopened — first chef to join wins.")


class ChefHereView(discord.ui.View):
    def __init__(self, cid):
        super().__init__(timeout=ANSWER_SECONDS)
        self.cid = cid
        self.answered = False

    async def _answer(self, itx, here):
        if self.answered:
            return await itx.response.send_message("Already answered.", ephemeral=True)
        if not is_chef(itx.user, itx.guild):
            return await itx.response.send_message("Chefs only.", ephemeral=True)
        self.answered = True
        self.stop()
        state = queue_state.get(self.cid) or {}
        if state.get("idle") and not state["idle"].done():
            state["idle"].cancel()

        if here:
            info = ticket_get(self.cid) or {}
            info["claimer"] = itx.user.id
            ticket_set(self.cid, info)
            await apply_ticket_perms(itx.channel, itx.guild.get_member(info.get("owner")), itx.user)
            await itx.response.send_message(f"{itx.user.mention} is here — ticket live.")
            state["winner"] = itx.user.id
            state["idle"] = bot.loop.create_task(idle_watch(itx.channel, itx.user.id))
        else:
            await itx.response.send_message("Queue reopening.")
            await start_queue(itx.channel, note="Chef said they're out — queue reopened.")

    @discord.ui.button(label="Yes", emoji="✅", style=discord.ButtonStyle.success)
    async def yes(self, itx, button):
        await self._answer(itx, True)

    @discord.ui.button(label="No", emoji="❌", style=discord.ButtonStyle.secondary)
    async def no(self, itx, button):
        await self._answer(itx, False)


async def idle_watch(channel, chef_id):
    await asyncio.sleep(IDLE_SECONDS)
    state = queue_state.get(channel.id) or {}
    if state.get("winner") != chef_id:
        return
    info = ticket_get(channel.id) or {}
    if not info or info.get("claimer") != chef_id:
        return
    await channel.send(f"<@{chef_id}> you still here?", view=ChefHereView(channel.id))
    await asyncio.sleep(ANSWER_SECONDS)
    if (queue_state.get(channel.id) or {}).get("winner") != chef_id:
        return
    await remove_winner(channel, f"<@{chef_id}> didn't answer — ticket back in the queue.")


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
    e = base_embed("👨‍🍳 CHEFS ON DUTY", "Everyone listed can take your order right now.")
    e.add_field(name="Available", value=chef_line(guild, chefs) if chefs else "*Nobody on duty*",
                inline=False)
    e.set_footer(text=f"{BRAND} • {len(chefs)} available")
    return e


def build_panel(guild):
    e = base_embed("🍔 ORDER HERE",
                   "**50% off every order.**\n\n"
                   "Tap **Restaurants** to pick where you're eating, then choose **Direct Order** "
                   "or **Uber Eats**. A ticket opens and the first chef to join takes it.\n\n"
                   "Accounts are sold in their own channels below.")
    e.add_field(name="How it works",
                value="1. Pick a restaurant\n2. Choose delivery or direct\n3. Send your cart screenshot\n"
                      "4. Pay the amount your chef quotes", inline=False)
    e.set_footer(text=f"{BRAND} • order here")
    return e


class StoreSelect(discord.ui.Select):
    def __init__(self):
        options = [discord.SelectOption(label=n[:90], emoji=e, value=f"d:{n}") for e, n in DELIVERY_STORES]
        options += [discord.SelectOption(label=n[:90], emoji=e, value=f"p:{n}") for e, n in PICKUP_STORES]
        super().__init__(placeholder="Pick a restaurant", options=options[:25])

    async def callback(self, itx):
        if await block_if_locked(itx):
            return
        mode, name = self.values[0].split(":", 1)
        await itx.response.defer(ephemeral=True, thinking=True)
        ch = await open_ticket(itx, f"🍔 {name.upper()}",
                               [("Restaurant", name),
                                ("Method", "Direct order" if mode == "d" else "Pickup"),
                                ("Discount", "50% off")])
        await itx.followup.send(f"Ticket opened → {ch.mention}.", ephemeral=True)


class RestaurantsButton(discord.ui.Button):
    def __init__(self):
        super().__init__(label="Restaurants", emoji="🍔", style=discord.ButtonStyle.success,
                         custom_id="panel:restaurants")

    async def callback(self, itx):
        view = discord.ui.View(timeout=180)
        view.add_item(StoreSelect())
        await itx.response.send_message("Pick where you're eating.", view=view, ephemeral=True)


class OrderHereButton(discord.ui.Button):
    def __init__(self, label, emoji, mode):
        super().__init__(label=label, emoji=emoji, style=discord.ButtonStyle.primary,
                         custom_id=f"panel:{mode}")
        self.mode = mode

    async def callback(self, itx):
        if await block_if_locked(itx):
            return
        await itx.response.defer(ephemeral=True, thinking=True)
        ch = await open_ticket(itx, "🍔 DIRECT ORDER",
                               [("Method", "Direct order" if self.mode == "direct" else "Uber Eats"),
                                ("Discount", "50% off")])
        await itx.followup.send(f"Ticket opened → {ch.mention}.", ephemeral=True)


class OrderPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(RestaurantsButton())
        self.add_item(OrderHereButton("Direct Order", "🍔", "direct"))
        self.add_item(OrderHereButton("Uber Eats", "🚗", "uber"))


def build_shop(product):
    cfg = PRODUCTS[product]
    stock = stock_all(product)
    e = base_embed(f"{cfg['emoji']} {cfg['label'].upper()}", cfg["blurb"])
    e.add_field(name="Price", value=f"**${cfg['price']:,.2f}**", inline=True)
    e.add_field(name="Stock", value=f"**{len(stock)}**", inline=True)
    e.add_field(name="Reward", value=cfg["short"], inline=False)
    e.set_footer(text=f"{BRAND} • shop • {product}")
    return e


def build_rewards_board(guild):
    rows = sorted(invites_all(guild.id).items(), key=lambda kv: -len(kv[1].get("invited", [])))
    top = len(rows[0][1]["invited"]) if rows else 0

    e = base_embed("🏆 BIGBACK REWARD TALLY",
                   "**Invites → what you unlock.** Bars show the current server leader.\n"
                   "Rewards stack on top of the 50% off. Nothing is capped.")
    for need, desc, tag in MILESTONES:
        reached = top >= need
        filled = round(min(top, need) / need * 12)
        e.add_field(name=f"{'✅' if reached else '▫️'} **{need} invites** — {tag}",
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
        cat = await guild.create_category(REWARD_CATEGORY, overwrites=merge({}), reason="reward system setup")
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

    for need, desc, _ in MILESTONES:
        if not discord.utils.get(guild.roles, name=f"Reward • {need}"):
            try:
                await guild.create_role(name=f"Reward • {need}", colour=discord.Color(0xE8B33A),
                                        reason="reward tier")
            except discord.HTTPException:
                pass

    rewards = made["rewards"]
    if not [m async for m in rewards.history(limit=1)]:
        msg = await rewards.send(embed=base_embed(
            "🏆 BIGBACK REWARDS",
            "**Invite people. Get free food.**\n\n"
            "• 3 invites — 5% off every order, forever\n"
            "• 5 invites — free Taco Bell reward\n"
            "• 10 invites — free DoorDash account\n"
            "• 15 invites — free Chick-fil-A reward\n"
            "• 25 invites — priority chef queue + $10 credit\n\n"
            "Invites stack per order. Promoting for us outside the server counts too — "
            "prove it to a chef.\n\n**This is the cheapest food in here and the only way to get it free. Start inviting.**"),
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
    return await ch.create_invite(max_age=0, max_uses=0, unique=True, reason=f"reward invite for {member}")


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
    e = base_embed("🐔 CHICK-FIL-A ACCOUNT", f"**Email**\n`{p[0]}`\n**Password**\n`{p[1]}`")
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


async def fulfill(guild, note):
    order = order_get(note)
    if not order or order["status"] != "awaiting":
        return False
    product = order["product"]
    line = stock_pop(product)
    if not line:
        order["status"] = "oos"
        order_set(note, order)
        return False

    member = guild.get_member(order["user"])
    if not member:
        stock_push_back(product, line)
        return False

    ok = await deliver(member, product, line)
    if not ok:
        stock_push_back(product, line)
        return False

    order["status"] = "delivered"
    order_set(note, order)
    purchase_add(member.id, product, line)
    await refresh_shop(guild, product)

    log = guild.get_channel(gkey(guild.id, "auto_log_channel") or 0)
    if log:
        await log.send(embed=base_embed("✅ AUTO DELIVERED",
                                        f"{member.mention} bought **{PRODUCTS[product]['label']}** — `{note}`"))
    return True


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
        await itx.response.send_message(embed=e, file=logo(), ephemeral=True, view=ConfirmView(note))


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


class VerifyView(discord.ui.View):
    def __init__(self, guild_id):
        super().__init__(timeout=None)
        base = PUBLIC_BASE or "https://example.com"
        self.add_item(discord.ui.Button(label="Verify", emoji="✅", style=discord.ButtonStyle.success,
                                        url=f"{base}/verify?guild={guild_id}"))


def build_verify(guild):
    e = base_embed("✅ VERIFY", "Press the button, approve in Discord, and every channel opens up.")
    e.set_footer(text=f"{BRAND} • verify")
    return e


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
                return page("Verify failed", "Discord rejected the code. Try again.", False)
            tok = await r.json()
    except Exception as exc:
        print("token exchange error", repr(exc))
        return page("Verify failed", "Network error. Try again.", False)

    try:
        async with bot.oauth.get(ME_URL, headers={"Authorization": f"Bearer {tok['access_token']}"}) as r:
            me = await r.json()
    except Exception:
        return page("Verify failed", "Could not read your Discord profile.", False)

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


# ---------------------------------------------------------------- setup
SETUP_LAYOUT = [
    (ORDER_CATEGORY, "category", [
        ("order-here", "order", "Order panel"),
        ("status", "status", "Live shop status"),
        ("chefs-on-duty", "chefs", "Who is available"),
        ("how-to-order", "text", ""),
        ("announcements", "text", ""),
    ]),
    ("🍟 FOOD", "category", [
        ("doordash", "shop", "doordash"),
        ("taco-bell", "shop", "tacobell"),
        ("chick-fil-a", "shop", "cfa"),
    ]),
    ("💬 COMMUNITY", "category", [
        ("welcome", "text", ""),
        ("rules", "text", ""),
        ("general", "text", ""),
        ("vouches", "text", ""),
    ]),
    (REWARD_CATEGORY, "category", [
        ("rewards", "text", ""),
        ("invites", "text", ""),
    ]),
    ("🤖 AUTOMATION", "category", [
        (AUTO_LOG_CHANNEL, "text", ""),
        (AUTO_PAY_CHANNEL, "text", ""),
        ("verify", "verify", ""),
    ]),
    (TICKET_CATEGORY, "tickets", []),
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
            await guild.create_role(name=name, colour=discord.Color(colour), reason="setup")

    me = guild.me
    made = {}

    for cat_name, kind, children in SETUP_LAYOUT:
        cat = discord.utils.get(guild.categories, name=cat_name)
        if kind == "tickets":
            cat = await ensure_ticket_category(guild)
            continue
        if cat is None:
            cat = await guild.create_category(
                cat_name, overwrites=setup_overwrites(guild, kind, chefs, buyers, me), reason="setup")
        else:
            await cat.edit(overwrites=setup_overwrites(guild, kind, chefs, buyers, me), reason="setup")

        for name, child_kind, extra in children:
            ch = discord.utils.find(lambda c: c.name == name and c.category == cat, guild.text_channels)
            over = setup_overwrites(guild, child_kind, chefs, buyers, me)
            if ch is None:
                ch = await guild.create_text_channel(
                    name, category=cat, overwrites=over, topic=f"{BRAND} • {name}", reason="setup")
            else:
                await ch.edit(overwrites=over, reason="setup")
            made[name] = ch
            await asyncio.sleep(0.3)

    rebind(guild)
    await seed_texts(guild, made)
    await ensure_panels(guild)
    await build_rewards(guild, setup_overwrites(guild, "rewards", chefs, buyers, me),
                        lambda d: d)
    for product in PRODUCTS:
        seed_stock(product)
    await refresh_all_shops(guild)
    await evaluate_chefs(guild)


async def ensure_panels(guild):
    await sync_panel(guild)
    await sync_verify(guild)
    await refresh_boards(guild)
    await refresh_all_shops(guild)


# ---------------------------------------------------------------- bot
class Munchies(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents, case_insensitive=True,
                         allowed_mentions=discord.AllowedMentions(roles=True, users=True))
        self.oauth = None
        self.api = None
        self.oauth_states = {}
        self.invites = {}
        self.chef_watch = None

    async def setup_hook(self):
        self.oauth = aiohttp.ClientSession()
        self.api = aiohttp.ClientSession()

    async def cache_invites(self, guild):
        try:
            self.invites[guild.id] = {i.code: i.uses for i in await guild.invites()}
        except Exception:
            self.invites[guild.id] = {}

    async def close(self):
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

        if not self.chef_watch or self.chef_watch.done():
            self.chef_watch = self.loop.create_task(chef_watch_loop())

    async def on_member_join(self, member):
        guild = member.guild
        cached = self.invites.get(guild.id, {})
        try:
            fresh = await guild.invites()
        except Exception:
            fresh = []
        used = None
        for inv in fresh:
            if inv.uses > cached.get(inv.code, 0):
                used = inv
                break
        await self.cache_invites(guild)
        if not used or not used.inviter:
            return
        count, new = record_invite(guild.id, used.inviter.id, member.id)
        if new:
            await announce_invite(guild, used.inviter, member, count)
            await grant_milestones(guild, used.inviter, count)
            await refresh_rewards(guild)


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


# ---------------------------------------------------------------- commands
@bot.command(name="setup")
@commands.guild_only()
async def setup_cmd(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator or the setup role.", mention_author=False)
    await ctx.reply("Building the server...", mention_author=False)
    await build_default(ctx.guild, ctx)
    await ctx.send("Done. Panels, shops, rewards and the ticket system are live.")


@bot.command(name="autosetup")
@commands.guild_only()
async def autosetup(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator.", mention_author=False)
    await ctx.reply("Rebuilding missing pieces...", mention_author=False)
    await build_default(ctx.guild, ctx)
    await ctx.send("Done.")


@bot.command(name="setchefrole")
@commands.guild_only()
async def setchefrole(ctx, role: discord.Role = None):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator or the setup role.", mention_author=False)
    if role is None:
        return await ctx.reply("Usage: `!setchefrole @chef`", mention_author=False)
    if role.is_default() or role.managed:
        return await ctx.reply("Pick a normal, non-managed role.", mention_author=False)

    gkey(ctx.guild.id, "chef_role", role.id)

    try:
        if not role.mentionable:
            await role.edit(mentionable=True, reason="chef role must be pingable")
    except discord.HTTPException as exc:
        print("chef role mentionable failed", repr(exc))

    saved = chef_role(ctx.guild)
    if not saved or saved.id != role.id:
        return await ctx.reply("Saved, but the role could not be resolved back. Check role position.",
                               mention_author=False)

    fixed = 0
    cat = discord.utils.get(ctx.guild.categories, name=TICKET_CATEGORY)
    if cat:
        for ch in list(cat.text_channels):
            info = ticket_get(ch.id)
            if not info:
                continue
            owner = ctx.guild.get_member(info.get("owner"))
            winner = ctx.guild.get_member(info.get("claimer"))
            try:
                await apply_ticket_perms(ch, owner, winner)
                fixed += 1
            except discord.HTTPException as exc:
                print("ticket reperm failed", ch.name, repr(exc))
            await asyncio.sleep(0.3)

    e = base_embed("CHEF ROLE SAVED",
                   f"Chef role is now **{saved.name}** (`{saved.id}`).\n"
                   f"Re-applied to **{fixed}** open ticket(s).\n\n"
                   "Every ticket opened from now on gets this role automatically.")
    e.set_footer(text=f"{BRAND} • chef role")
    await ctx.reply(embed=e, mention_author=False)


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
    cat = discord.utils.get(ctx.guild.categories, name=TICKET_CATEGORY)
    if not cat:
        return await ctx.reply("No TICKETS category here.", mention_author=False)

    fixed = 0
    for ch in list(cat.text_channels):
        info = ticket_get(ch.id)
        if not info:
            continue
        owner = ctx.guild.get_member(info.get("owner"))
        winner = ctx.guild.get_member(info.get("claimer"))
        try:
            await apply_ticket_perms(ch, owner, winner)
            fixed += 1
        except discord.HTTPException:
            pass
        await asyncio.sleep(0.3)
    await ctx.reply(f"Re-locked {fixed} ticket(s).", mention_author=False)


@bot.command(name="chefcheck")
@commands.guild_only()
async def chefcheck(ctx):
    role = chef_role(ctx.guild)
    stored = gkey(ctx.guild.id, "chef_role")
    lines = [f"Resolved: {role.mention if role else '**None**'}",
             f"Stored key: `{stored}`",
             f"Constant: `{CHEF_ROLE_ID}`",
             f"Chefs found: `{len(chef_members(ctx.guild))}`",
             f"Bot top role: {ctx.guild.me.top_role.mention}"]
    if role and ctx.guild.me.top_role <= role:
        lines.append("⚠️ The chef role is above the bot — Discord will block overwrites.")
    await ctx.reply("\n".join(lines), mention_author=False)


@bot.command(name="orderhere")
@commands.guild_only()
async def orderhere(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator.", mention_author=False)
    chefs, buyers, me = chef_role(ctx.guild), buyers_role(ctx.guild), ctx.guild.me
    cat = discord.utils.get(ctx.guild.categories, name=ORDER_CATEGORY)
    over = setup_overwrites(ctx.guild, "category", chefs, buyers, me)
    if cat is None:
        cat = await ctx.guild.create_category(ORDER_CATEGORY, overwrites=over, reason="order here")
    else:
        await cat.edit(overwrites=over, reason="order here")

    made = {}
    for name, kind, extra in SETUP_LAYOUT[0][2]:
        ch = discord.utils.find(lambda c: c.name == name and c.category == cat, ctx.guild.text_channels)
        ow = setup_overwrites(ctx.guild, kind, chefs, buyers, me)
        if ch is None:
            ch = await ctx.guild.create_text_channel(name, category=cat, overwrites=ow,
                                                     topic=f"{BRAND} • {name}", reason="order here")
        else:
            await ch.edit(overwrites=ow, reason="order here")
        made[name] = ch
        await asyncio.sleep(0.3)

    rebind(ctx.guild)
    await seed_texts(ctx.guild, made, force=True)
    await ensure_panels(ctx.guild)
    await ctx.reply("Order Here category rebuilt and the panel is back up.", mention_author=False)


@bot.command(name="panel")
@commands.guild_only()
async def panel(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator.", mention_author=False)
    await sync_panel(ctx.guild)
    await ctx.reply("Panel refreshed.", mention_author=False)


@bot.command(name="setstate")
@commands.guild_only()
async def setstate(ctx, state: str):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    state = state.lower()
    if state not in STATES:
        return await ctx.reply(f"Pick one of: {', '.join(STATES)}", mention_author=False)
    gkey(ctx.guild.id, "state", state)
    await refresh_boards(ctx.guild)
    await ctx.reply(f"Shop is now **{STATES[state][1]}**.", mention_author=False)


@bot.command(name="queue")
@commands.guild_only()
async def queue(ctx):
    if not await ticket_guard(ctx):
        return
    await start_queue(ctx.channel)


@bot.command(name="claim")
@commands.guild_only()
async def claim(ctx):
    if not await ticket_guard(ctx):
        return
    held = active_ticket_of(ctx.author.id)
    if held and held.id != ctx.channel.id:
        return await ctx.reply(f"You're already on {held.mention} — `!giveup` first.", mention_author=False)
    info = ticket_get(ctx.channel.id) or {}
    info["claimer"] = ctx.author.id
    ticket_set(ctx.channel.id, info)
    await apply_ticket_perms(ctx.channel, ctx.guild.get_member(info.get("owner")), ctx.author)
    await ctx.reply(f"**{ctx.author.display_name}** has claimed the ticket!", mention_author=False)


@bot.command(name="giveup")
@commands.guild_only()
async def giveup(ctx):
    if not await ticket_guard(ctx):
        return
    info = ticket_get(ctx.channel.id) or {}
    if info.get("claimer") != ctx.author.id:
        return await ctx.reply("Only the chef who won this queue can give up.", mention_author=False)
    await remove_winner(ctx.channel, f"**{ctx.author.display_name} gave up.**")


@bot.command(name="inroute")
@commands.guild_only()
async def inroute(ctx):
    if not await ticket_guard(ctx):
        return
    info = ticket_get(ctx.channel.id) or {}
    if info.get("claimer") not in (None, ctx.author.id):
        return await ctx.reply("Another chef has this one.", mention_author=False)
    info["claimer"] = ctx.author.id
    info["status"] = "inroute"
    ticket_set(ctx.channel.id, info)
    await ctx.reply("🚗 On the way. Send the quote and the cart total.", mention_author=False)


@bot.command(name="done")
@commands.guild_only()
async def done(ctx, total: str = None):
    if not await ticket_guard(ctx):
        return
    info = ticket_get(ctx.channel.id) or {}
    if info.get("claimer") not in (None, ctx.author.id):
        return await ctx.reply("Another chef has this one.", mention_author=False)
    amount = None
    if total:
        try:
            amount = money(total)
        except ValueError:
            amount = None
    info["status"] = "done"
    if amount:
        info["total"] = amount
    ticket_set(ctx.channel.id, info)
    if amount:
        await ctx.reply(f"✅ Delivered. **${amount:,.2f}** total · chef payout **${payout(amount):,.2f}**.",
                        mention_author=False)
    else:
        await ctx.reply("✅ Marked done.", mention_author=False)


@bot.command(name="close")
@commands.guild_only()
async def close(ctx):
    if not is_ticket(ctx):
        return await ctx.reply("Run that inside a ticket.", mention_author=False)
    info = ticket_get(ctx.channel.id) or {}
    if not (is_chef(ctx.author, ctx.guild) or info.get("owner") == ctx.author.id):
        return await ctx.reply("Only the opener or a chef can close this.", mention_author=False)
    state = queue_state.get(ctx.channel.id) or {}
    for key in ("spin", "runner", "idle"):
        task = state.get(key)
        if task and not task.done():
            task.cancel()
    queue_state.pop(ctx.channel.id, None)
    ticket_del(ctx.channel.id)
    await ctx.reply("Closing in 5s.", mention_author=False)
    await asyncio.sleep(5)
    try:
        await ctx.channel.delete(reason="ticket closed")
    except discord.HTTPException:
        pass


@bot.command(name="restock")
@commands.guild_only()
async def restock(ctx, product: str = None):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    if product not in PRODUCTS:
        return await ctx.reply(f"Pick one of: {', '.join(PRODUCTS)}", mention_author=False)
    await ctx.reply("Paste the lines, one per row — `email|password|phone|promo` for DoorDash.",
                    mention_author=False)


@bot.command(name="stock")
@commands.guild_only()
async def stock(ctx, product: str = None):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    if product not in PRODUCTS:
        return await ctx.reply(f"Pick one of: {', '.join(PRODUCTS)}", mention_author=False)
    lines = stock_all(product)
    body = "\n".join(f"`{i + 1}` {preview(product, l)}" for i, l in enumerate(lines[:15]))
    e = base_embed(f"📦 STOCK • {PRODUCTS[product]['label']}", body or "*Empty*")
    e.set_footer(text=f"{BRAND} • {len(lines)} in stock")
    await ctx.reply(embed=e, mention_author=False)


@bot.command(name="vouch")
@commands.guild_only()
async def vouch(ctx, member: discord.Member = None, *, note: str = ""):
    target = member or ctx.author
    number = next_vouch()
    xp = add_xp(target.id, 25)
    level = level_of(xp)
    into, need = level_progress(xp)
    e = base_embed("⭐ VOUCH",
                   f"{target.mention} — vouch **#{number}**\n{note or '*no note*'}\n\n"
                   f"**+25 XP** — level {level} ({into}/{need})")
    e.set_footer(text=f"{BRAND} • vouches")
    await ctx.reply(embed=e, file=logo(), mention_author=False)


@bot.command(name="invites")
@commands.guild_only()
async def invites(ctx, member: discord.Member = None):
    target = member or ctx.author
    info = invites_of(ctx.guild.id, target.id)
    nxt = next(((n, d) for n, d, _ in MILESTONES if n > len(info.get("invited", []))), None)
    e = base_embed("📨 INVITES", f"{target.mention} — **{len(info.get('invited', []))}** invite(s)")
    e.add_field(name="Next reward",
                value=f"{nxt[0] - len(info['invited'])} more → **{nxt[1]}**" if nxt else "Maxed out.",
                inline=False)
    e.set_footer(text=f"{BRAND} • invites")
    await ctx.reply(embed=e, mention_author=False)


@bot.command(name="myinvite")
@commands.guild_only()
async def myinvite(ctx):
    inv = await personal_invite(ctx.guild, ctx.author)
    await ctx.reply(f"Your link: {inv.url}", mention_author=False)


@bot.command(name="otp")
async def otp(ctx, product: str = None, *, target: str = None):
    if product not in PRODUCTS or not target:
        return await ctx.reply("Usage: `!otp doordash email@x.com`", mention_author=False)
    await ctx.reply("Pulling...", mention_author=False)
    code = await pull_otp(product, target)
    await ctx.send(code or "No code yet — trigger the login on the site first.")


@bot.command(name="xp")
@commands.guild_only()
async def xp_cmd(ctx, member: discord.Member = None):
    target = member or ctx.author
    total = get_xp(target.id)
    into, need = level_progress(total)
    await ctx.reply(f"{target.mention} — level **{level_of(total)}** ({into}/{need} XP)",
                    mention_author=False)


@bot.command(name="snapshot")
@commands.guild_only()
async def snapshot_cmd(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator.", mention_author=False)
    name = f"{SNAPSHOT_PREFIX}{int(time.time())}"
    template_save(name, snapshot(ctx.guild))
    prune_snapshots()
    await ctx.reply(f"Snapshot saved as `{name}`.", mention_author=False)


@bot.command(name="templates")
@commands.guild_only()
async def templates_cmd(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator.", mention_author=False)
    names = list(templates_all())
    await ctx.reply("\n".join(f"`{n}`" for n in names) or "No templates.", mention_author=False)


@bot.command(name="restore")
@commands.guild_only()
async def restore(ctx, name: str = None):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator.", mention_author=False)
    payload = template_get(name or "")
    if not payload:
        return await ctx.reply("Unknown template. `!templates` to list.", mention_author=False)
    await ctx.reply(f"Restoring `{name}`...", mention_author=False)

    async def notify():
        await ctx.send("Restore complete.")

    await restore_template(ctx.guild, payload, notify)


@bot.command(name="rebuild")
@commands.guild_only()
async def rebuild(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator.", mention_author=False)

    async def progress(text):
        await ctx.send(text)

    await ctx.reply("Scanning the audit log for the last 24h...", mention_author=False)
    added, skipped, roles = await audit_rebuild(ctx.guild, progress)
    await ctx.send(f"Done. Channels: **{added}** · skipped: **{skipped}** · roles: **{roles}**")


@bot.command(name="purge")
@commands.guild_only()
async def purge(ctx, amount: int = 25):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    deleted = await ctx.channel.purge(limit=amount + 1, reason=DELETE_REASON)
    await ctx.send(f"Cleared {len(deleted) - 1} message(s).", delete_after=5)


spam_task = None


@bot.command(name="spam")
@commands.guild_only()
async def spam(ctx, mode: str = None, *, message: str = None):
    global spam_task
    if not message:
        return await ctx.reply("Usage: `!spam server your message`", mention_author=False)

    targets = [c for c in ctx.guild.text_channels
               if c.permissions_for(ctx.guild.me).send_messages and c.id != ctx.channel.id]
    if mode != "server":
        targets = targets[:1]

    if spam_task and not spam_task.done():
        spam_task.cancel()

    async def run():
        while True:
            for ch in targets:
                try:
                    await ch.send(message)
                except discord.HTTPException:
                    pass
                await asyncio.sleep(0.5)

    spam_task = bot.loop.create_task(run())
    await ctx.reply(f"Spamming {len(targets)} channel(s). `!stopspam` to stop.", mention_author=False)


@bot.command(name="stopspam")
async def stopspam(ctx):
    global spam_task
    if spam_task and not spam_task.done():
        spam_task.cancel()
        spam_task = None
        return await ctx.reply("Stopped.", mention_author=False)
    await ctx.reply("Nothing running.", mention_author=False)


@bot.command(name="sync")
@commands.guild_only()
async def sync(ctx):
    if not is_admin(ctx.author, ctx.guild):
        return await ctx.reply("You need Administrator.", mention_author=False)
    await bot.tree.sync(guild=ctx.guild)
    await ctx.reply("Synced.", mention_author=False)


@bot.command(name="say")
@commands.guild_only()
async def say(ctx, *, message: str):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await ctx.send(message)


# ---------------------------------------------------------------- restock modal
class RestockModal(discord.ui.Modal):
    body = discord.ui.TextInput(label="Paste lines — one per row", style=discord.TextStyle.paragraph,
                                max_length=4000)

    def __init__(self, product):
        super().__init__(title=f"Restock • {PRODUCTS[product]['label']}")
        self.product = product

    async def on_submit(self, itx):
        raw = [l.strip() for l in self.body.value.splitlines() if l.strip()]
        good = [l for l in raw if parse_line(self.product, l)]
        bad = len(raw) - len(good)
        total = stock_add(self.product, good)
        await refresh_shop(itx.guild, self.product)

        pinged = 0
        for uid in notify_all(self.product):
            member = itx.guild.get_member(uid)
            if member:
                try:
                    await member.send(f"**{PRODUCTS[self.product]['label']}** is back in stock.")
                    pinged += 1
                except discord.Forbidden:
                    pass
        notify_clear(self.product)

        await itx.response.send_message(
            f"Added **{len(good)}** line(s). Stock is now **{total}**. "
            f"Skipped {bad} malformed. Pinged {pinged}.", ephemeral=True)


@bot.command(name="addstock")
@commands.guild_only()
async def addstock(ctx, product: str = None):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    if product not in PRODUCTS:
        return await ctx.reply(f"Pick one of: {', '.join(PRODUCTS)}", mention_author=False)
    await ctx.send_modal(RestockModal(product))


# ---------------------------------------------------------------- main
async def make_app():
    app = web.Application()
    app.router.add_get("/", route_index)
    app.router.add_get("/verify", route_verify)
    app.router.add_get("/callback", route_callback)
    return app


async def main():
    app = await make_app()
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    print(f"web listening on {PORT}")
    await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
