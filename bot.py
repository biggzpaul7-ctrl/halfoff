#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Food server bot - one-file build.
Commands: !commands !setup !updateserver !openshop !closeshop !shopdown !done !close !vouch
          !vouchprompt !groceries !massdm !convertlink !links !invite !invites !account !duty !debug
Deploy target: render.com Web Service (PORT set) or Background Worker
"""

import os
import re
import json
import time
import asyncio
import secrets
import datetime
import contextlib

import discord
from discord.ext import commands, tasks
from aiohttp import web

try:
    from discord.ui import FileUpload
    HAS_UPLOAD = True
except Exception:
    FileUpload = None
    HAS_UPLOAD = False

# ----------------------------------------------------------------------------
# config
# ----------------------------------------------------------------------------

TOKEN = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN")
GUILD_ID = int(os.getenv("GUILD_ID", "0") or 0)
PORT = int(os.getenv("PORT", "0") or 0)
DB_PATH = os.getenv("DB_PATH", "data.json")
WHITELIST = {int(x) for x in os.getenv("ANTINUKE_WHITELIST", "").split(",") if x.strip().isdigit()}

BASE_URL = (os.getenv("BASE_URL") or os.getenv("RENDER_EXTERNAL_URL") or "").rstrip("/")
if not BASE_URL and PORT:
    BASE_URL = f"http://localhost:{PORT}"

DIRECT_MIN, DIRECT_MAX = 10.0, 35.0
DIRECT_PCT, UBER_PCT, UBER_MIN = 63, 55, 14.0
GROCERY_PCT, GROCERY_MIN = 55, 20.0

NUKER_WINDOW = 20
NUKER_THRESHOLD = 3
DM_DELAY = 0.45
VOUCH_CLEANUP = 5
CODE_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"
URL_RE = re.compile(r"^https?://[^\s]+$", re.I)

RESTAURANTS = [
    "Domino's", "Jersey Mike's", "Papa John's", "Round Table Pizza", "Auntie Anne's",
    "CAVA", "Carl's Jr.", "Charleys", "Insomnia Cookies", "Habit Burger",
    "BurgerFi", "Krak Boba", "Jimmy John's", "Jamba", "Marco's Pizza",
    "Smoothie King", "Yogurtland", "Red Lobster",
]
UBER_ONLY = [
    "Five Guys", "Raising Cane's", "Buffalo Wild Wings", "Zaxby's",
    "Applebee's", "Panda Express", "Church's Chicken", "Wingstop",
]
MAYBE = ["IHOP", "Tropical Smoothie Cafe"]
GROCERY_STORES = [
    "ALDI", "Sprouts Farmers Market", "Kroger", "Publix", "The Fresh Market",
    "Wegmans", "Stop & Shop", "Fresh Thyme Market", "Natural Grocers",
    "Fred Meyer", "Superior Grocers",
]

CH = {
    "cat_start": "🚩・ENTER",
    "welcome": "👋・welcome",
    "announcements": "📣・announcements",
    "rules": "📜・rules",
    "cat_order": "🛒・ORDER",
    "status": "🚦・status",
    "order": "🍔・place-order",
    "howto": "📖・how-it-works",
    "cat_comm": "💬・COMMUNITY",
    "general": "🗣・lounge",
    "vouches": "⭐・vouches",
    "pings": "🔔・pings",
    "cat_support": "🛟・SUPPORT",
    "duty": "👨‍🍳・chefs-on-duty",
    "faq": "❓・faq",
    "support": "🎫・support",
    "cat_perks": "🎁・PERKS",
    "rewards": "🏆・rewards",
    "invites": "📨・invites",
    "cat_tickets": "🧾・TICKETS",
    "cat_logs": "📋・LOGS",
    "logs": "🛡・anti-nuke-log",
    "success": "✅・success",
}

SPEC = [
    ("welcome", "cat_start", "readonly", "Say hi. Read the rules next."),
    ("announcements", "cat_start", "readonly", "Drops, hours, price changes."),
    ("rules", "cat_start", "readonly", "Keep it respectful. Pay when billed. No fake orders."),
    ("status", "cat_order", "readonly", "Live service status and active chef lines."),
    ("order", "cat_order", "readonly", "Start a food order here. A private ticket opens for you."),
    ("howto", "cat_order", "readonly", "The order, claim, pay and serve flow."),
    ("general", "cat_comm", "chat", "Anything that isn't an order."),
    ("vouches", "cat_comm", "vouch", "Post a screenshot or short review after a completed order."),
    ("pings", "cat_comm", "chat", "Ping roles for drops and restocks."),
    ("duty", "cat_support", "readonly", "Chefs clocked in right now. Tag one in your ticket."),
    ("faq", "cat_support", "readonly", "Fast answers about ordering, timing, payments and changes."),
    ("support", "cat_support", "chat", "Open a line. Staff picks it up."),
    ("rewards", "cat_perks", "private", "Invite reward tally and leaderboard."),
    ("invites", "cat_perks", "private", "Invite tracker log."),
    ("logs", "cat_logs", "staff", "Anti-nuke and moderation log."),
]

PANEL_KEYS = ("order_msg", "status_msg", "duty_msg", "grocery_msg", "vouch_msg")

# unique footer text per panel, used to relocate a panel after a DB wipe
FOOTERS = {
    "order_msg": "ORDER HERE · PICK A METHOD",
    "status_msg": "!openshop · !closeshop · !shopdown",
    "duty_msg": "LIVE BOARD",
    "grocery_msg": "DELIVERY OR PICKUP",
    "vouch_msg": "REAL ORDERS · REAL PROOF",
}

ROLES = {
    "chef": "👨‍🍳 Chefs",
    "foodie": "🍟 Foodies",
    "buyer": "🧾 Buyers",
    "loyal": "💎 Loyal Customers",
    "staff": "🛠 Staff",
    "bot": "🤖 Bots",
}

STATUS = {
    "open":   ("🟢", "ORDERS OPEN",   discord.Color.green(),
               "Orders are open. Pick a method and a chef will claim your ticket."),
    "closed": ("🔴", "ORDERS CLOSED", discord.Color.red(),
               "Ordering is closed. Browse the menu and check back soon."),
    "down":   ("🟠", "SHOP DOWN",     discord.Color.orange(),
               "Shop is down. We'll be right back."),
}

HELP_GROUPS = {
    "🛒 Ordering": [
        ("!openshop", "Open the shop — order buttons go live"),
        ("!closeshop", "Close the shop — order buttons grey out"),
        ("!shopdown", "Mark the shop down temporarily"),
        ("!groceries [#channel]", "Post the groceries block"),
        ("!done", "Close a ticket, pick the store, log it"),
        ("!close", "Delete the current ticket"),
    ],
    "⭐ Vouches & perks": [
        ("!vouch", "Reminder on how to vouch"),
        ("!vouchprompt [#channel]", "Post the vouch prompt with its button"),
        ("!account [@user]", "Show vouch, order and invite counts"),
        ("!invite", "Get your own invite link"),
        ("!invites [@user]", "Check an invite tally"),
    ],
    "🔗 Links": [
        ("!convertlink <url>", "Turn any link into a munchies short link"),
        ("!links", "List recent short links and click counts"),
    ],
    "👨‍🍳 Duty": [
        ("!duty", "Refresh the chefs-on-duty board"),
    ],
    "📨 Broadcast": [
        ("!massdm <message>", "DM every human in the server"),
    ],
    "🛠 Admin": [
        ("!commands", "This list"),
        ("!setup", "Build the whole server from scratch"),
        ("!updateserver", "Repair roles, permissions and every panel"),
        ("!debug", "Show bot state and resolved ids"),
    ],
}

PERM_NOTE = "Chef, staff or admin unless marked otherwise."

# ----------------------------------------------------------------------------
# storage
# ----------------------------------------------------------------------------

DEFAULT_DB = {
    "channels": {}, "roles": {}, "status": "closed",
    "order_msg": None, "status_msg": None, "duty_msg": None,
    "grocery_msg": None, "grocery_chan": None,
    "vouch_msg": None, "vouch_chan": None,
    "tickets": {}, "vouches": {}, "vouch_total": 235, "vouch_seq": 235,
    "receipt": 89940, "invites": {}, "invite_map": {}, "done": {},
    "links": {},
}

def load_db():
    base = json.loads(json.dumps(DEFAULT_DB))
    if os.path.exists(DB_PATH):
        try:
            with open(DB_PATH, "r", encoding="utf-8") as f:
                base.update(json.load(f))
        except Exception:
            pass
    return base

def save_db():
    tmp = DB_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(bot.db, f, indent=2)
    os.replace(tmp, DB_PATH)

def bump(table, key, amount=1):
    bot.db[table][str(key)] = bot.db[table].get(str(key), 0) + amount
    save_db()
    return bot.db[table][str(key)]

# ----------------------------------------------------------------------------
# resilient lookups
# ----------------------------------------------------------------------------

def get_role(guild, key):
    rid = bot.db["roles"].get(key)
    role = guild.get_role(rid) if rid else None
    if role is None:
        role = discord.utils.get(guild.roles, name=ROLES[key])
        if role is not None:
            bot.db["roles"][key] = role.id
            save_db()
    return role

def get_channel(guild, key):
    cid = bot.db["channels"].get(key)
    ch = guild.get_channel(cid) if cid else None
    if ch is not None:
        return ch
    if key.startswith("cat_"):
        ch = discord.utils.get(guild.categories, name=CH.get(key))
    else:
        ch = discord.utils.get(guild.text_channels, name=CH.get(key))
    if ch is not None:
        bot.db["channels"][key] = ch.id
        save_db()
    return ch

async def get_success_channel(guild, create=True):
    ch = get_channel(guild, "success")
    if ch is not None or not create:
        return ch
    with contextlib.suppress(discord.HTTPException):
        ch = await guild.create_text_channel(CH["success"], overwrites=overwrites(guild, "readonly"),
                                             topic="Completed orders. Move me wherever.")
    if ch is not None:
        bot.db["channels"]["success"] = ch.id
        save_db()
    return ch

async def get_ticket_category(guild, create=True):
    cat = get_channel(guild, "cat_tickets")
    if cat is not None or not create:
        return cat
    with contextlib.suppress(discord.HTTPException):
        cat = await guild.create_category(CH["cat_tickets"], overwrites=overwrites(guild, "staff"))
    if cat is not None:
        bot.db["channels"]["cat_tickets"] = cat.id
        save_db()
    return cat

async def seed_receipt(guild):
    ch = await get_success_channel(guild, create=False)
    if ch is None:
        return
    best = bot.db.get("receipt", 89940)
    with contextlib.suppress(discord.HTTPException):
        async for m in ch.history(limit=100):
            for e in m.embeds:
                for f in e.fields:
                    if f.name == "Receipt":
                        with contextlib.suppress(ValueError):
                            best = max(best, int(f.value.lstrip("#").strip()))
    bot.db["receipt"] = best
    save_db()

# ----------------------------------------------------------------------------
# short links
# ----------------------------------------------------------------------------

def new_code(length=6):
    while True:
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(length))
        if code not in bot.db["links"]:
            return code

def short_url(code):
    return f"{BASE_URL}/r/{code}" if BASE_URL else f"/r/{code}"

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------

def emblem(guild):
    return guild.icon.url if guild.icon else bot.user.display_avatar.url

def money(v):
    return f"${v:,.2f}"

def quote_direct(total):
    return max(DIRECT_MIN, min(DIRECT_MAX, total * (1 - DIRECT_PCT / 100)))

def quote_uber(total):
    return max(UBER_MIN, total * (1 - UBER_PCT / 100))

def online_chefs(guild):
    role = get_role(guild, "chef")
    if not role:
        return []
    return [m for m in role.members if not m.bot and m.status != discord.Status.offline]

def order_open():
    return bot.db.get("status") == "open"

def has_role(member, key):
    """Matches by cached id, then by role name so a wiped DB can't lock chefs out."""
    name = ROLES.get(key)
    rid = bot.db["roles"].get(key)
    for r in getattr(member, "roles", []):
        if rid and r.id == rid:
            return True
        if name and r.name == name:
            return True
    return False

def is_staff(member):
    return (has_role(member, "chef") or has_role(member, "staff")
            or member.guild_permissions.administrator)

def ticket_owner(channel):
    topic = channel.topic or ""
    if topic.startswith("ticket|"):
        with contextlib.suppress(Exception):
            return int(topic.split("|")[1])
    return 0

def card(guild, title, body, colour=discord.Color.gold(), footer="REAL ORDERS · REAL PROOF"):
    e = discord.Embed(title=title, description=body, colour=colour)
    e.set_thumbnail(url=emblem(guild))
    e.set_footer(text=footer)
    return e

async def ensure_role(guild, key, colour=discord.Color.blurple(), hoist=True):
    role = get_role(guild, key)
    if role is None:
        role = await guild.create_role(name=ROLES[key], colour=colour, hoist=hoist,
                                       mentionable=True, reason="setup")
    bot.db["roles"][key] = role.id
    save_db()
    return role

def overwrites(guild, kind):
    everyone = guild.default_role
    chef = get_role(guild, "chef")
    staff = get_role(guild, "staff")
    botrole = get_role(guild, "bot")
    buyer = get_role(guild, "buyer")
    loyal = get_role(guild, "loyal")
    ro = discord.PermissionOverwrite
    staff_ow = {r: ro(view_channel=True, send_messages=True, read_message_history=True,
                      attach_files=True, embed_links=True, manage_messages=True)
                for r in (chef, staff, botrole) if r}

    if kind == "readonly":
        ow = {everyone: ro(view_channel=True, send_messages=False, read_message_history=True, add_reactions=True)}
        ow.update(staff_ow)
        return ow
    if kind == "chat":
        ow = {everyone: ro(view_channel=True, send_messages=True, read_message_history=True,
                           attach_files=True, embed_links=True, add_reactions=True)}
        ow.update(staff_ow)
        return ow
    if kind == "vouch":
        ow = {everyone: ro(view_channel=True, send_messages=False, read_message_history=True, add_reactions=True)}
        for r in (buyer, loyal):
            if r:
                ow[r] = ro(view_channel=True, send_messages=True, read_message_history=True,
                           attach_files=True, embed_links=True, add_reactions=True)
        ow.update(staff_ow)
        return ow
    if kind == "private":
        ow = {everyone: ro(view_channel=False)}
        for r in (buyer, loyal):
            if r:
                ow[r] = ro(view_channel=True, read_message_history=True)
        ow.update(staff_ow)
        return ow
    if kind == "staff":
        ow = {everyone: ro(view_channel=False)}
        ow.update(staff_ow)
        return ow
    return {}

# ----------------------------------------------------------------------------
# status
# ----------------------------------------------------------------------------

def status_marker(state):
    return f"shop:{state}"

async def adopt_status(guild):
    ch = get_channel(guild, "status")
    if ch is None:
        return bot.db.get("status", "closed")
    topic = ch.topic or ""
    for state in STATUS:
        if status_marker(state) in topic:
            bot.db["status"] = state
            return state
    return bot.db.get("status", "closed")

async def write_status(guild, state):
    if state not in STATUS:
        return
    bot.db["status"] = state
    save_db()
    ch = get_channel(guild, "status")
    if ch:
        with contextlib.suppress(discord.HTTPException):
            await ch.edit(topic=f"{status_marker(state)} · live service status")

async def set_status(guild, state):
    await write_status(guild, state)
    bot._sig[guild.id] = panel_sig(guild)
    await refresh_all(guild)

# ----------------------------------------------------------------------------
# panel plumbing - edit in place, never repost unless the message is truly gone
# ----------------------------------------------------------------------------

async def locate_panel(channel, key):
    """Stored id first, then a footer scan so a wiped DB doesn't cause a repost."""
    mid = bot.db.get(key)
    if mid:
        try:
            return await channel.fetch_message(mid)
        except discord.HTTPException:
            pass

    marker = FOOTERS.get(key)
    if not marker:
        return None

    matches = []
    try:
        async for m in channel.history(limit=40):
            if m.author.id != bot.user.id:
                continue
            if any(e.footer and e.footer.text == marker for e in m.embeds):
                matches.append(m)
    except discord.HTTPException:
        return None

    if not matches:
        return None

    # drop duplicates left behind by older builds
    for extra in matches[1:]:
        with contextlib.suppress(discord.HTTPException):
            await extra.delete()
    return matches[0]

async def edit_or_send(channel, key, **kwargs):
    if channel is None:
        return None

    msg = await locate_panel(channel, key)
    if msg is not None:
        try:
            edited = await msg.edit(**kwargs)
        except discord.HTTPException:
            edited = None
        if edited is not None:
            bot.db[key] = edited.id
            save_db()
            return edited

    try:
        msg = await channel.send(**kwargs)
    except discord.HTTPException as exc:
        print(f"[panel send] {key}: {exc!r}")
        return None
    bot.db[key] = msg.id
    save_db()
    return msg

async def refresh_order_panel(guild):
    try:
        ch = get_channel(guild, "order")
        if ch is None:
            return
        view = OrderView(bot)
        allowed = order_open()
        for item in view.children:
            if getattr(item, "custom_id", "") in ("grub:direct", "grub:uber", "grub:grocery"):
                item.disabled = not allowed
        await edit_or_send(ch, "order_msg", embed=order_embed(guild), view=view)
    except Exception as exc:
        print(f"[order panel] {exc!r}")

async def refresh_status_panel(guild):
    try:
        ch = get_channel(guild, "status")
        if ch is None:
            return
        await edit_or_send(ch, "status_msg", embed=status_embed(guild))
    except Exception as exc:
        print(f"[status panel] {exc!r}")

async def refresh_duty(guild):
    try:
        ch = get_channel(guild, "duty")
        if ch is None:
            return
        await edit_or_send(ch, "duty_msg", embed=duty_embed(guild))
    except Exception as exc:
        print(f"[duty panel] {exc!r}")

async def refresh_grocery_panel(guild):
    try:
        ch = guild.get_channel(bot.db.get("grocery_chan") or 0) or get_channel(guild, "order")
        if ch is None or not bot.db.get("grocery_msg"):
            return
        await edit_or_send(ch, "grocery_msg", embed=grocery_embed(guild), view=grocery_view(guild))
    except Exception as exc:
        print(f"[grocery panel] {exc!r}")

async def refresh_vouch_panel(guild):
    try:
        ch = guild.get_channel(bot.db.get("vouch_chan") or 0) or get_channel(guild, "vouches")
        if ch is None or not bot.db.get("vouch_msg"):
            return
        await edit_or_send(ch, "vouch_msg", embed=vouches_embed(guild), view=VouchView(bot))
    except Exception as exc:
        print(f"[vouch panel] {exc!r}")

async def refresh_all(guild):
    await refresh_order_panel(guild)
    await refresh_status_panel(guild)
    await refresh_duty(guild)
    await refresh_grocery_panel(guild)
    await refresh_vouch_panel(guild)

def panel_sig(guild):
    return (bot.db.get("status"), tuple(sorted(m.id for m in online_chefs(guild))))

async def refresh_buttons(guild):
    sig = panel_sig(guild)
    if bot._sig.get(guild.id) == sig:
        return
    bot._sig[guild.id] = sig
    await refresh_order_panel(guild)
    await refresh_grocery_panel(guild)

async def deny_order(itx):
    await itx.response.send_message(
        "Orders are closed right now — a chef needs to run `!openshop`.", ephemeral=True)
    asyncio.create_task(refresh_all(itx.guild))

# ----------------------------------------------------------------------------
# anti-nuke
# ----------------------------------------------------------------------------

_recent = {}

async def note_action(guild, executor, kind, target):
    if executor is None or executor.id == bot.user.id or executor.id == guild.owner_id:
        return
    if executor.id in WHITELIST:
        return
    now = time.time()
    stamps = [t for t in _recent.get(executor.id, []) if now - t <= NUKER_WINDOW]
    stamps.append(now)
    _recent[executor.id] = stamps
    if len(stamps) < NUKER_THRESHOLD:
        return

    member = guild.get_member(executor.id)
    log = get_channel(guild, "logs")
    if member is None:
        return
    if guild.me.top_role <= member.top_role:
        if log:
            await log.send(embed=discord.Embed(
                title="🛡 Anti-nuke armed (role too high)",
                description=f"{member.mention} hit {len(stamps)}x {kind} — could not kick.",
                colour=discord.Color.orange()))
        _recent[executor.id] = []
        return

    _recent[executor.id] = []
    try:
        await guild.kick(member, reason="anti nuke deploy")
        kicked = True
    except discord.HTTPException:
        kicked = False

    if log:
        e = discord.Embed(
            title="🛡 ANTI-NUKE DEPLOYED",
            description=(f"{member} (`{member.id}`) removed after **{len(stamps)}x {kind}** "
                         f"inside {NUKER_WINDOW}s.\nLast target: {target}"),
            colour=discord.Color.dark_red())
        e.add_field(name="Kicked", value="yes" if kicked else "failed — fix role hierarchy")
        e.set_footer(text="anti nuke deploy")
        await log.send(embed=e)

# ----------------------------------------------------------------------------
# bot
# ----------------------------------------------------------------------------

class GrubBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=discord.Intents.all(), help_command=None)
        self.db = load_db()
        self._sig = {}

    async def setup_hook(self):
        self.add_view(OrderView(self))
        self.add_view(TicketView(self))
        self.add_view(VouchView(self))
        self.add_view(GroceryView(self))
        if GUILD_ID:
            with contextlib.suppress(Exception):
                await self.tree.sync(guild=discord.Object(id=GUILD_ID))

bot = GrubBot()

# ----------------------------------------------------------------------------
# modals
# ----------------------------------------------------------------------------

class DirectModal(discord.ui.Modal, title="Direct Order"):
    restaurant = discord.ui.TextInput(label="Restaurant", placeholder="Example: Domino's", max_length=100)
    address = discord.ui.TextInput(label="Full address", style=discord.TextStyle.paragraph,
                                   placeholder="Street, city, state, ZIP", max_length=300)
    notes = discord.ui.TextInput(label="Additional notes", style=discord.TextStyle.paragraph,
                                 placeholder="Gate code, drop-off spot, allergies…", required=False, max_length=300)
    price = discord.ui.TextInput(label="Full checkout price", placeholder="Example: 38.50 after tax and fees", max_length=30)

    async def on_submit(self, itx: discord.Interaction):
        await itx.response.defer(ephemeral=True, thinking=True)
        ch = await create_ticket(itx.guild, itx.user, "direct", {
            "restaurant": self.restaurant.value, "address": self.address.value,
            "notes": self.notes.value or "—", "price": self.price.value,
        })
        await itx.followup.send(f"Ticket opened: {ch.mention}", ephemeral=True)


class UberModal(discord.ui.Modal, title="Uber Eats Order"):
    link = discord.ui.TextInput(label="Uber Eats group order link",
                                placeholder="https://www.ubereats.com/group-order/...", max_length=300)
    total = discord.ui.TextInput(label="Full checkout total",
                                 placeholder="Example: 31.20 after tax and fees", max_length=30)
    method = discord.ui.TextInput(label="Payment method", placeholder="Zelle / Cash App / PayPal / Crypto", max_length=40)

    async def on_submit(self, itx: discord.Interaction):
        await itx.response.defer(ephemeral=True, thinking=True)
        ch = await create_ticket(itx.guild, itx.user, "uber", {
            "link": self.link.value, "price": self.total.value, "method": self.method.value,
        })
        await itx.followup.send(f"Ticket opened: {ch.mention}", ephemeral=True)


class GroceryModal(discord.ui.Modal):
    def __init__(self, mode: str):
        super().__init__(title=f"Groceries · {mode.title()}")
        self.mode = mode
        self.store = discord.ui.TextInput(label="Store", placeholder="Kroger / ALDI / Publix…", max_length=80)
        self.total = discord.ui.TextInput(label="Estimated cart total",
                                          placeholder="Example: 84.30 after tax", max_length=20)
        self.notes = discord.ui.TextInput(label="Items / notes", style=discord.TextStyle.paragraph,
                                          placeholder="List the items, brands, quantities", required=False,
                                          max_length=400)
        self.add_item(self.store)
        if mode == "delivery":
            self.address = discord.ui.TextInput(label="Delivery address", style=discord.TextStyle.paragraph,
                                                placeholder="Street, city, state, ZIP", max_length=300)
            self.add_item(self.address)
        self.add_item(self.total)
        self.add_item(self.notes)

    async def on_submit(self, itx: discord.Interaction):
        await itx.response.defer(ephemeral=True, thinking=True)
        addr = getattr(self, "address", None)
        ch = await create_ticket(itx.guild, itx.user, "groceries", {
            "store": self.store.value, "mode": self.mode,
            "notes": self.notes.value or "—", "price": self.total.value,
            "address": addr.value if addr else None,
        })
        await itx.followup.send(f"Ticket opened: {ch.mention}", ephemeral=True)


class PriceModal(discord.ui.Modal, title="Check Price"):
    total = discord.ui.TextInput(label="Final checkout total",
                                 placeholder="Example: 38.50 after tax and fees", max_length=30)

    async def on_submit(self, itx: discord.Interaction):
        raw = self.total.value.replace("$", "").replace(",", "").strip()
        try:
            total = float(raw)
        except ValueError:
            return await itx.response.send_message("Couldn't read that total — try `38.50`.", ephemeral=True)
        d, u = quote_direct(total), quote_uber(total)
        g = max(GROCERY_MIN, total * (1 - GROCERY_PCT / 100))
        order_ch = get_channel(itx.guild, "order")
        where = order_ch.mention if order_ch else "the order channel"
        e = card(itx.guild, "🧮 Your quote",
                 f"**Checkout:** {money(total)}\n"
                 f"**Direct:** {money(d)}  `{DIRECT_PCT}% off, ${DIRECT_MIN:.0f}–${DIRECT_MAX:.0f} band`\n"
                 f"**Uber Eats:** {money(u)}  `{UBER_PCT}% off, ${UBER_MIN:.0f} minimum`\n"
                 f"**Groceries:** {money(g)}  `{GROCERY_PCT}% off, ${GROCERY_MIN:.0f} minimum`\n\n"
                 f"Rounding lands on the nearest $1 / 50¢. Tap a button in {where} to lock it in.",
                 discord.Color.blurple(), "QUOTE ONLY · FINAL BILL COMES FROM YOUR CHEF")
        await itx.response.send_message(embed=e, ephemeral=True)


class VouchModal(discord.ui.Modal):
    """Rating, note and an optional photo drop."""

    def __init__(self, with_upload=True):
        super().__init__(title="Leave a vouch")
        self.rating = discord.ui.TextInput(label="Rating 1-5", placeholder="5", max_length=1)
        self.note = discord.ui.TextInput(label="Short note", placeholder="Fast, hot, no issues…", max_length=120)
        self.add_item(self.rating)
        self.add_item(self.note)

        self.photo = None
        if with_upload and HAS_UPLOAD:
            with contextlib.suppress(Exception):
                self.photo = FileUpload(label="Photo of the food", required=False, max_values=1)
                self.add_item(self.photo)

    async def on_submit(self, itx: discord.Interaction):
        await itx.response.defer(ephemeral=True, thinking=True)
        ch = get_channel(itx.guild, "vouches")
        if not ch:
            return await itx.followup.send("Vouch channel missing — run `!updateserver`.", ephemeral=True)

        attachment = None
        if self.photo is not None:
            with contextlib.suppress(Exception):
                if self.photo.values:
                    attachment = self.photo.values[0]

        if attachment is None:
            async for m in ch.history(limit=60):
                if m.author.id == itx.user.id and m.attachments:
                    attachment = m.attachments[0]
                    break

        bot.db["vouch_seq"] += 1
        count = bump("vouches", itx.user.id)
        bot.db["vouch_total"] += 1
        save_db()

        e = discord.Embed(title=f"VOUCH #{bot.db['vouch_seq']} · {itx.user.display_name}",
                          description=f"⭐ **{self.rating.value}/5**\n> {self.note.value}",
                          colour=discord.Color.gold())
        e.add_field(name="VOUCHES", value=f"✅ {min(count, 10)}/10 · !account")
        e.set_thumbnail(url=emblem(itx.guild))
        e.set_footer(text=f"VOUCHED · {datetime.datetime.now(datetime.timezone.utc):%b %d %Y}")

        file = None
        if attachment is not None:
            with contextlib.suppress(Exception):
                file = await attachment.to_file()
            if file is None:
                e.set_image(url=attachment.url)

        try:
            if file is not None:
                await ch.send(embed=e, file=file)
            else:
                await ch.send(embed=e)
        except discord.HTTPException as exc:
            return await itx.followup.send(f"Couldn't post the vouch: `{exc}`", ephemeral=True)

        if count == 10:
            with contextlib.suppress(discord.HTTPException):
                await ch.send(f"🎉 {itx.user.mention} hit **10 vouches** — free order up to $35 unlocked.")
        await itx.followup.send("Vouch posted. Thank you.", ephemeral=True)


# ----------------------------------------------------------------------------
# views
# ----------------------------------------------------------------------------

class GroceryView(discord.ui.View):
    def __init__(self, botref):
        super().__init__(timeout=None)
        self.bot = botref

    @discord.ui.button(label="Delivery", emoji="🚚", style=discord.ButtonStyle.success,
                       custom_id="grub:groc_del", row=0)
    async def delivery(self, itx: discord.Interaction, _):
        if not order_open():
            return await deny_order(itx)
        await itx.response.send_modal(GroceryModal("delivery"))

    @discord.ui.button(label="Pickup", emoji="🛍", style=discord.ButtonStyle.primary,
                       custom_id="grub:groc_pick", row=0)
    async def pickup(self, itx: discord.Interaction, _):
        if not order_open():
            return await deny_order(itx)
        await itx.response.send_modal(GroceryModal("pickup"))


def grocery_view(guild):
    view = GroceryView(bot)
    allowed = order_open()
    for item in view.children:
        item.disabled = not allowed
    return view


class OrderView(discord.ui.View):
    def __init__(self, botref):
        super().__init__(timeout=None)
        self.bot = botref

    @discord.ui.button(label="Direct Order", emoji="🛒", style=discord.ButtonStyle.success,
                       custom_id="grub:direct", row=0)
    async def direct(self, itx: discord.Interaction, _):
        if not order_open():
            return await deny_order(itx)
        await itx.response.send_modal(DirectModal())

    @discord.ui.button(label="Uber Eats", emoji="🛵", style=discord.ButtonStyle.success,
                       custom_id="grub:uber", row=0)
    async def uber(self, itx: discord.Interaction, _):
        if not order_open():
            return await deny_order(itx)
        await itx.response.send_modal(UberModal())

    @discord.ui.button(label="Groceries", emoji="🛍", style=discord.ButtonStyle.success,
                       custom_id="grub:grocery", row=0)
    async def grocery(self, itx: discord.Interaction, _):
        if not order_open():
            return await deny_order(itx)
        await itx.response.send_message(embed=grocery_embed(itx.guild),
                                        view=grocery_view(itx.guild), ephemeral=True)

    @discord.ui.button(label="Check Price", emoji="🧮", style=discord.ButtonStyle.primary,
                       custom_id="grub:price", row=1)
    async def price(self, itx: discord.Interaction, _):
        await itx.response.send_modal(PriceModal())

    @discord.ui.button(label="Restaurants", emoji="📋", style=discord.ButtonStyle.secondary,
                       custom_id="grub:rest", row=1)
    async def rest(self, itx: discord.Interaction, _):
        body = "**Direct**\n" + "\n".join(f"• {r}" for r in RESTAURANTS)
        body += "\n\n**Uber Eats (group link required)**\n" + "\n".join(f"• {r}" for r in UBER_ONLY)
        body += "\n\n**~50% chance of working**\n" + "\n".join(f"• {r}" for r in MAYBE)
        body += "\n\n**Groceries (delivery or pickup)**\n" + "\n".join(f"• {s}" for s in GROCERY_STORES)
        await itx.response.send_message(embed=card(itx.guild, "📋 Available restaurants", body,
                                                   footer="MENU · SUBJECT TO STOCK"), ephemeral=True)

    @discord.ui.button(label="Pricing", emoji="💲", style=discord.ButtonStyle.secondary,
                       custom_id="grub:pricing", row=1)
    async def pricing(self, itx: discord.Interaction, _):
        body = (f"**Direct:** ${DIRECT_MIN:.0f}.00 up to ${DIRECT_MAX:.0f}.00 — {DIRECT_PCT}% off above\n"
                f"**Uber Eats:** {UBER_PCT}% off · ${UBER_MIN:.0f}.00 minimum\n"
                f"**Groceries:** {GROCERY_PCT}% off · ${GROCERY_MIN:.0f}.00 minimum\n"
                "**Full checkout · nearest $1 / 50¢ rounds up**\n\n"
                "**Payment**\nPayPal · Zelle · Apple Pay · Venmo · Cash App · Crypto\n\n"
                "**⚠ Pay after bill**\nWait for your chef's bill in your private ticket.\n"
                "Payment note: **DONATION**")
        await itx.response.send_message(embed=card(itx.guild, "💲 Simple pricing", body,
                                                   footer="NO HIDDEN FEES · QUOTED UP FRONT"), ephemeral=True)


class StorePicker(discord.ui.Select):
    def __init__(self, ticket_user):
        self.ticket_user = ticket_user
        opts = [discord.SelectOption(label=r, value=r) for r in RESTAURANTS[:23]]
        opts.append(discord.SelectOption(label="Other — type it", value="__other__"))
        super().__init__(placeholder="Which store was this order for?", options=opts, min_values=1, max_values=1)

    async def interaction_check(self, itx: discord.Interaction):
        if is_staff(itx.user):
            return True
        await itx.response.send_message("Chefs only — a chef has to close this out.", ephemeral=True)
        return False

    async def callback(self, itx: discord.Interaction):
        if self.values[0] == "__other__":
            return await itx.response.send_modal(StoreModal(self.ticket_user))
        await itx.response.defer()
        await finish_done(itx, self.ticket_user, self.values[0])


class StoreModal(discord.ui.Modal, title="Store name"):
    store = discord.ui.TextInput(label="Store / restaurant", max_length=100, placeholder="Example: Domino's")

    def __init__(self, ticket_user):
        super().__init__()
        self.ticket_user = ticket_user

    async def on_submit(self, itx: discord.Interaction):
        if not is_staff(itx.user):
            return await itx.response.send_message("Chefs only — a chef has to close this out.",
                                                   ephemeral=True)
        await itx.response.defer()
        await finish_done(itx, self.ticket_user, self.store.value)


class StoreView(discord.ui.View):
    def __init__(self, ticket_user):
        super().__init__(timeout=600)
        self.add_item(StorePicker(ticket_user))


class TicketView(discord.ui.View):
    def __init__(self, botref):
        super().__init__(timeout=None)
        self.bot = botref

    @discord.ui.button(label="Claim", emoji="🙋", style=discord.ButtonStyle.success,
                       custom_id="grub:claim", row=0)
    async def claim(self, itx: discord.Interaction, _):
        if not is_staff(itx.user):
            return await itx.response.send_message("Chefs only.", ephemeral=True)
        with contextlib.suppress(discord.HTTPException):
            await itx.channel.edit(name=f"🔧・{itx.channel.name.lstrip('🧾🔧・')}"[:100])
        await itx.response.send_message(embed=card(itx.guild, "🙋 Claimed",
                                                   f"{itx.user.mention} has this order. Send the bill when ready.",
                                                   discord.Color.green(), "CLAIMED"))

    @discord.ui.button(label="Close", emoji="🔒", style=discord.ButtonStyle.danger,
                       custom_id="grub:close", row=0)
    async def close(self, itx: discord.Interaction, _):
        if itx.user.id != ticket_owner(itx.channel) and not is_staff(itx.user):
            return await itx.response.send_message("Owner, chef or staff only.", ephemeral=True)
        await itx.response.send_message("Closing in 5s…")
        await asyncio.sleep(5)
        with contextlib.suppress(discord.HTTPException):
            await itx.channel.delete(reason=f"closed by {itx.user}")


class VouchView(discord.ui.View):
    def __init__(self, botref):
        super().__init__(timeout=None)
        self.bot = botref

    @discord.ui.button(label="Vouch", emoji="⭐", style=discord.ButtonStyle.success,
                       custom_id="grub:vouch")
    async def vouch(self, itx: discord.Interaction, _):
        try:
            await itx.response.send_modal(VouchModal(with_upload=True))
        except Exception:
            if not itx.response.is_done():
                with contextlib.suppress(Exception):
                    await itx.response.send_modal(VouchModal(with_upload=False))

# ----------------------------------------------------------------------------
# tickets
# ----------------------------------------------------------------------------

async def create_ticket(guild, user, kind, data):
    cat = await get_ticket_category(guild)
    chef = get_role(guild, "chef")
    staff = get_role(guild, "staff")
    ro = discord.PermissionOverwrite

    ow = {
        guild.default_role: ro(view_channel=False),
        user: ro(view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True, embed_links=True, add_reactions=True),
        guild.me: ro(view_channel=True, send_messages=True, read_message_history=True,
                     manage_channels=True, attach_files=True, embed_links=True),
    }
    for r in (chef, staff):
        if r:
            ow[r] = ro(view_channel=True, send_messages=True, read_message_history=True,
                       attach_files=True, embed_links=True, add_reactions=True)

    slug = {"direct": "direct", "uber": "uber", "groceries": "groc"}.get(kind, kind)
    name = f"🧾・{user.name}-{slug}"[:95]
    ch = await guild.create_text_channel(name, category=cat, overwrites=ow,
                                         topic=f"ticket|{user.id}|{kind}|open",
                                         reason=f"{kind} ticket for {user}")

    lines = [f"**Customer:** {user.mention}  ·  **Method:** {kind.upper()}"]
    if kind == "direct":
        lines += [f"**Restaurant:** {data['restaurant']}", f"**Address:** {data['address']}",
                  f"**Notes:** {data['notes']}", f"**Checkout:** {data['price']}"]
    elif kind == "uber":
        lines += [f"**Group link:** {data['link']}", f"**Checkout:** {data['price']}",
                  f"**Payment:** {data['method']}"]
    else:
        lines += [f"**Store:** {data['store']}", f"**Mode:** {data['mode'].upper()}"]
        if data.get("address"):
            lines.append(f"**Address:** {data['address']}")
        lines += [f"**Items / notes:** {data['notes']}", f"**Est. cart:** {data['price']}"]

    e = card(guild, f"🧾 {kind.upper()} TICKET", "\n".join(lines), discord.Color.gold(),
             "WAIT FOR A CLAIM · PAY AFTER BILL · NOTE: DONATION")
    ping = chef.mention if chef else ""
    await ch.send(content=f"{user.mention} {ping}".strip(), embed=e, view=TicketView(bot))
    return ch


async def finish_done(itx, customer, store):
    guild = itx.guild
    bot.db["receipt"] += 1
    receipt = f"#{bot.db['receipt']:05d}"
    save_db()

    count = bump("done", customer.id)
    bot.db["tickets"][str(customer.id)] = count
    save_db()

    buyer = get_role(guild, "buyer")
    granted = False
    if buyer and buyer not in customer.roles:
        with contextlib.suppress(discord.HTTPException):
            await customer.add_roles(buyer, reason=f"completed order {receipt}")
            granted = True

    posted = False
    ch = await get_success_channel(guild)
    if ch is not None:
        e = discord.Embed(title="Order completed", colour=discord.Color.gold())
        e.add_field(name="Store", value=store, inline=False)
        e.add_field(name="Customer", value=customer.mention, inline=True)
        e.add_field(name="Chef", value=itx.user.mention, inline=True)
        e.add_field(name="Receipt", value=receipt, inline=False)
        e.set_thumbnail(url=emblem(guild))
        e.set_footer(text="COMPLETED")
        try:
            await ch.send(embed=e)
            posted = True
            if granted:
                await ch.send(f"🧾 {customer.mention} is now a **Buyer** — they can vouch in "
                              f"<#{bot.db['channels'].get('vouches', 0)}>.")
        except discord.HTTPException as exc:
            print(f"[success post] {exc!r}")

    loyal = get_role(guild, "loyal")
    if loyal and count >= 5 and loyal not in customer.roles:
        with contextlib.suppress(discord.HTTPException):
            await customer.add_roles(loyal, reason="5 completed orders")
        if ch is not None and posted:
            with contextlib.suppress(discord.HTTPException):
                await ch.send(f"💎 {customer.mention} is now a **Loyal Customer** ({count} orders).")

    with contextlib.suppress(discord.HTTPException):
        await itx.channel.edit(topic=(itx.channel.topic or "").replace("|open", "|done"))

    note = f"{store} · {receipt}\nOrder count for {customer.mention}: **{count}**"
    if granted:
        note += "\nBuyer role granted."
    if posted:
        note += f"\nPosted to {ch.mention}."
    else:
        note += "\n⚠ Couldn't post to the success channel — check `!debug`."
    await itx.followup.send(embed=card(guild, "✅ Logged", note, discord.Color.green(), "DONE"))

# ----------------------------------------------------------------------------
# embeds
# ----------------------------------------------------------------------------

def rules_embed(guild):
    body = (
        "**Keep it clean.** Break these and you're out.\n\n"
        "⚠ **RESPECT THE ROOM**\nNo harassment, threats, slurs, spam, ads.\n\n"
        "🔒 **KEEP ORDERS PRIVATE**\nAddress, phone, email, payment stay in your ticket.\n\n"
        "🚫 **NO FAKE PROOF**\nNo fake payments, vouches, chargebacks, impersonation.\n\n"
        "📋 **CHECK YOUR INFO**\nCheck restaurant, cart and notes before ordering.\n\n"
        "🆘 **REAL PROBLEM? USE SUPPORT**\nAsk in 🎫・support. Staff fixes it.\n\n"
        "🧾 **ONE TICKET PER ORDER**\nDon't open three at once. Don't ghost — cancel in 10 minutes or eat the fee.\n\n"
        "💸 **PAY AFTER THE BILL**\nNever before. Note is always **DONATION**.\n\n"
        "🙋 **DON'T DM CHEFS FIRST**\nOpen a ticket and let a chef claim it.\n\n"
        "⭐ **VOUCHES NEED PROOF**\nPhoto of the food + 1–5 rating. No photo, no vouch.\n\n"
        "📨 **INVITE RULES**\nAlts and invite farming don't count. People must stay.\n\n"
        "🧮 **PRICING IS FINAL**\nQuote comes from the bot, bill comes from the chef. No haggling after.\n\n"
        "🏦 **CHARGEBACKS**\nInstant blacklist until settled.\n\n"
        "🍟 **NO BEGGING**\nFree food is earned through vouches and invites, not asked for.\n\n"
        "🛡 **ANTI-NUKE**\nKick or ban 3 people in one go and you're removed. Staff re-invites.\n\n"
        "📌 **CHEF'S CALL**\nA chef can refuse any order — out of stock, out of area, out of patience.\n\n"
        "**KEEP IT CLEAN · KEEP IT MOVING**"
    )
    return card(guild, "📜 SERVER RULES", body, discord.Color.gold(), "RULES · READ ONCE")


def howto_embed(guild):
    body = (
        "**Direct, Uber Eats or Groceries. One private ticket.**\n\n"
        f"🛒 **DIRECT ORDER**\n${DIRECT_MIN:.0f}.00 up to ${DIRECT_MAX:.0f}.00 · {DIRECT_PCT}% off above\n"
        "1. Tap **Direct Order**\n2. Fill the form\n3. Send your cart screenshot\n4. Chef claims, bills, serves\n\n"
        f"🛵 **UBER EATS**\n{UBER_PCT}% off · ${UBER_MIN:.0f}.00 minimum\n"
        "1. Start an unlocked group order\n2. Check the delivery address\n"
        "3. Tap **Uber Eats** and send the link + total\n4. Chef claims, bills, serves\n\n"
        f"🛍 **GROCERIES**\n{GROCERY_PCT}% off · ${GROCERY_MIN:.0f}.00 minimum\n"
        "1. Tap **Groceries**\n2. Pick **Delivery** or **Pickup**\n"
        "3. Name the store and list every item\n4. Chef claims, bills, shops\n\n"
        "⚠ Ordering only works while a chef has run `!openshop`."
    )
    return card(guild, "📖 HOW TO ORDER", body, discord.Color.gold(), "ORDER · CLAIM · PAY · SERVE")


def order_embed(guild):
    dot, label, colour, blurb = STATUS[bot.db["status"]]
    chefs = online_chefs(guild)
    body = (
        f"{dot} **{label}**\n{blurb}\n\n"
        f"💲 **PRICING**\nDirect ${DIRECT_MIN:.0f}.00 up to ${DIRECT_MAX:.0f}.00 · {DIRECT_PCT}% off above\n"
        f"Uber Eats {UBER_PCT}% off · ${UBER_MIN:.0f}.00 minimum\n"
        f"Groceries {GROCERY_PCT}% off · ${GROCERY_MIN:.0f}.00 minimum\n\n"
        "📖 **HOW IT WORKS**\n1. Tap **Direct Order**, **Uber Eats** or **Groceries**\n"
        "2. Fill the form and send your cart / link / item list\n"
        "3. Chef claims → bill → pay with note **DONATION** → served\n\n"
        f"👨‍🍳 **CHEFS ON DUTY**\n{', '.join(m.mention for m in chefs) if chefs else 'Nobody clocked in.'}"
    )
    return card(guild, "🍔 ORDER HERE", body, colour, FOOTERS["order_msg"])


def grocery_embed(guild):
    dot, label, _, _ = STATUS[bot.db["status"]]
    body = (
        f"{dot} **{label}**\n"
        "Pick **Delivery** or **Pickup**, then name the store and list every item.\n\n"
        "**Eligible stores**\n" + "\n".join(f"• {s}" for s in GROCERY_STORES) + "\n\n"
        f"💲 **{GROCERY_PCT}% off · ${GROCERY_MIN:.0f}.00 minimum**\n"
        "Send the item list, brand and quantities in the ticket notes.\n"
        "Pay after the bill. Payment note: **DONATION**."
    )
    return card(guild, "🛍 GROCERIES", body, discord.Color.green(), FOOTERS["grocery_msg"])


def status_embed(guild):
    dot, label, colour, blurb = STATUS[bot.db["status"]]
    chefs = online_chefs(guild)
    e = discord.Embed(title=f"{dot} {label}", description=blurb, colour=colour)
    e.add_field(name="👨‍🍳 AVAILABLE CHEFS",
                value="\n".join(m.mention for m in chefs) if chefs else "No chefs on duty.")
    e.add_field(name="CLOCKED IN", value=f"{len(chefs)} chef(s) available now")
    e.set_thumbnail(url=emblem(guild))
    e.set_footer(text=FOOTERS["status_msg"])
    return e


def duty_embed(guild):
    chefs = online_chefs(guild)
    if chefs:
        body = "\n".join(f"🟢 {m.mention} — `{m.display_name}`" for m in chefs)
        body += "\n\nTag one of them in your ticket if they claimed you."
    else:
        body = "🔴 **No chefs on duty.**\nOrdering opens again when someone clocks in."
    return card(guild, "👨‍🍳 CHEFS ON DUTY", body,
                discord.Color.green() if chefs else discord.Color.red(), FOOTERS["duty_msg"])


def vouches_embed(guild):
    body = (
        f"**{bot.db['vouch_total']} verified vouches.**\n\n"
        "⭐ **HOW TO VOUCH**\n"
        "1. Post a screenshot of your food here\n"
        "2. Tap **Vouch**, drop the photo and give a 1–5 rating\n"
        "3. One vouch per order, photo required\n\n"
        "🎁 **10 VOUCHES = 1 FREE ORDER UP TO $35.00**\n\n"
        "🔎 **CHECK YOUR COUNT**\nUse `!account`."
    )
    return card(guild, "CUSTOMER VOUCHES", body, discord.Color.gold(), FOOTERS["vouch_msg"])


def rewards_embed(guild):
    def bar(n, target):
        filled = min(10, round(n / target * 10))
        return "▰" * filled + "▱" * (10 - filled) + f"  {n}/{target}"

    body = (
        "🏆 **INVITE REWARD TALLY**\n"
        "Invites → what you unlock. Bars show the current leader. Rewards stack, nothing is capped.\n\n"
        f"**10 invites — 10% EXTRA OFF**\n{bar(0, 10)}\n10% extra off every order\n\n"
        f"**20 invites — 1 FREE ORDER**\n{bar(0, 20)}\n1 free order\n\n"
        f"**30 invites — 2 FREE ORDERS**\n{bar(0, 30)}\n2 free orders\n\n"
        f"**50 invites — 3 FREE + MYSTERY**\n{bar(0, 50)}\n3 free orders + mystery prize\n\n"
        f"**80 invites — 5 FREE + $25 + MYSTERY**\n{bar(0, 80)}\n5 free orders + $25 + mystery prize\n"
    )
    return card(guild, "🎁 REWARDS", body, discord.Color.gold(), "PERKS · INVITE TO EARN")


def invites_embed(guild):
    body = (
        "📨 **INVITE TRACKER**\nEvery invite gets logged here — who invited, who joined, running total.\n\n"
        "Type `!invite` to get your link. It's yours, it never expires, and every join is credited to you automatically.\n\n"
        "`!invites` — check your own tally\n"
        "`!invites @user` — check someone else's"
    )
    return card(guild, "📨 INVITES", body, discord.Color.blurple(), "INVITE · EARN · STACK")


def faq_embed(guild):
    body = (
        "Need help? Open 🎫・support.\n\n"
        "🛒 **ORDERING**\n• Order in 🍔・place-order\n• Direct: send your cart screenshot\n"
        "• Uber Eats: send your group link and checkout total\n"
        "• Groceries: pick delivery or pickup, name the store, list the items\n\n"
        "💲 **PRICING**\n"
        f"• Direct: ${DIRECT_MIN:.0f}.00 up to ${DIRECT_MAX:.0f}.00\n• Above ${DIRECT_MAX:.0f}.00: {DIRECT_PCT}% off\n"
        f"• Uber Eats: {UBER_PCT}% off · ${UBER_MIN:.0f}.00 minimum\n"
        f"• Groceries: {GROCERY_PCT}% off · ${GROCERY_MIN:.0f}.00 minimum\n\n"
        "💳 **PAYMENT**\nPayPal · Zelle · Apple Pay · Venmo · Cash App · Crypto\n"
        "• Pay only after the chef sends your bill\n• Payment stays in your private ticket\n"
        "• Payment note: **DONATION**\n\n"
        "⚠ **CANCELLATIONS**\n• First cancellation: $5 reorder fee\n• Cancelled again: no further reorder\n\n"
        "⭐ **VOUCHES**\n• Post food proof + 1–5 stars in ⭐・vouches\n• 10 vouches = one free order up to $35.00\n\n"
        "ℹ **STATUS & SUPPORT**\n• Your ticket shows your chef and place in line\n"
        "• Chef status: 👨‍🍳・chefs-on-duty\n• Need help? Open 🎫・support"
    )
    return card(guild, "❓ FAQ", body, discord.Color.gold(), "NEED HELP? ASK SUPPORT")


def welcome_embed(guild):
    body = (
        "**Here's the short version:**\n\n"
        f"🛒 Order in <#{bot.db['channels'].get('order', 0)}> when status is 🟢\n"
        f"💲 Read pricing with the **Pricing** button before you commit\n"
        f"⭐ Vouch with a photo after you eat — 10 vouches = a free order\n"
        f"📨 `!invite` for your link — 10 invites = 10% off forever\n"
        f"📜 Rules: <#{bot.db['channels'].get('rules', 0)}> — read them once\n\n"
        "You're a **Foodie** the moment you join. Order once and a chef tags you a **Buyer**."
    )
    return card(guild, "👋 WELCOME", body, discord.Color.blurple(), "READ · ORDER · VOUCH")


def support_embed(guild):
    body = (
        "**Open a line and a chef picks it up.**\n\n"
        "Use this for: wrong item, cold food, missing drink, refunds, address changes, "
        "or anything the FAQ didn't answer.\n\n"
        "Include your **ticket name** and **receipt number** so staff can pull it instantly."
    )
    return card(guild, "🎫 SUPPORT", body, discord.Color.blurple(), "REAL PROBLEM · REAL HELP")

# ----------------------------------------------------------------------------
# build / rebuild
# ----------------------------------------------------------------------------

async def build_server(guild, force=True):
    await ensure_role(guild, "bot", discord.Color.dark_grey())
    await ensure_role(guild, "staff", discord.Color.red())
    await ensure_role(guild, "chef", discord.Color.orange())
    await ensure_role(guild, "loyal", discord.Color.purple())
    await ensure_role(guild, "buyer", discord.Color.green())
    await ensure_role(guild, "foodie", discord.Color.blue(), hoist=False)

    botrole = get_role(guild, "bot")
    chef = get_role(guild, "chef")
    foodie = get_role(guild, "foodie")

    if botrole:
        with contextlib.suppress(discord.HTTPException):
            await botrole.edit(permissions=discord.Permissions(administrator=True))
            if botrole not in guild.me.roles:
                await guild.me.add_roles(botrole)
    if chef:
        with contextlib.suppress(discord.HTTPException):
            await chef.edit(permissions=discord.Permissions(
                view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True, embed_links=True, add_reactions=True,
                use_external_emojis=True, mention_everyone=True))
    if foodie:
        with contextlib.suppress(discord.HTTPException):
            await foodie.edit(permissions=discord.Permissions(
                view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True, embed_links=True, add_reactions=True))

    if force:
        for key in PANEL_KEYS:
            mid = bot.db.get(key)
            if not mid:
                continue
            if key == "grocery_msg":
                ch = guild.get_channel(bot.db.get("grocery_chan") or 0)
            elif key == "vouch_msg":
                ch = guild.get_channel(bot.db.get("vouch_chan") or 0)
            else:
                ch = get_channel(guild, key.replace("_msg", ""))
            if ch:
                with contextlib.suppress(discord.HTTPException):
                    await (await ch.fetch_message(mid)).delete()
            bot.db[key] = None
        save_db()

    cats = {}
    for catkey in ("cat_start", "cat_order", "cat_comm", "cat_support", "cat_perks", "cat_tickets", "cat_logs"):
        kind = "private" if catkey == "cat_perks" else "staff" if catkey in ("cat_tickets", "cat_logs") else None
        cat = discord.utils.get(guild.categories, name=CH[catkey])
        if cat is None:
            cat = await guild.create_category(CH[catkey], overwrites=overwrites(guild, kind) if kind else {})
        elif kind:
            with contextlib.suppress(discord.HTTPException):
                await cat.edit(overwrites=overwrites(guild, kind))
        bot.db["channels"][catkey] = cat.id
        cats[catkey] = cat
        save_db()

    made = {}
    for key, catkey, kind, topic in SPEC:
        ch = discord.utils.get(guild.text_channels, name=CH[key])
        if ch is None:
            ch = await guild.create_text_channel(CH[key], category=cats[catkey],
                                                 overwrites=overwrites(guild, kind), topic=topic)
        else:
            with contextlib.suppress(discord.HTTPException):
                await ch.edit(category=cats[catkey], overwrites=overwrites(guild, kind), topic=topic)
        bot.db["channels"][key] = ch.id
        made[key] = ch
        save_db()

    success = await get_success_channel(guild)
    await write_status(guild, bot.db.get("status", "closed"))

    posts = (
        (made["rules"], rules_embed(guild)), (made["howto"], howto_embed(guild)),
        (made["rewards"], rewards_embed(guild)), (made["invites"], invites_embed(guild)),
        (made["faq"], faq_embed(guild)), (made["welcome"], welcome_embed(guild)),
        (made["support"], support_embed(guild)),
    )
    for ch, embed in posts:
        with contextlib.suppress(discord.HTTPException):
            await ch.purge(limit=40, check=lambda m: m.author == bot.user)
            await ch.send(embed=embed)

    with contextlib.suppress(discord.HTTPException):
        await made["vouches"].purge(limit=40, check=lambda m: m.author == bot.user)
        vm = await made["vouches"].send(embed=vouches_embed(guild), view=VouchView(bot))
        bot.db["vouch_chan"] = made["vouches"].id
        bot.db["vouch_msg"] = vm.id
        save_db()

    with contextlib.suppress(discord.HTTPException):
        gm = await made["order"].send(embed=grocery_embed(guild), view=grocery_view(guild))
        bot.db["grocery_chan"] = made["order"].id
        bot.db["grocery_msg"] = gm.id
        save_db()

    bot._sig[guild.id] = panel_sig(guild)
    await refresh_all(guild)

    with contextlib.suppress(discord.HTTPException):
        mid = bot.db.get("order_msg")
        if mid:
            await (await made["order"].fetch_message(mid)).pin()

    return made, success

# ----------------------------------------------------------------------------
# events
# ----------------------------------------------------------------------------

@bot.event
async def on_ready():
    print(f"logged in as {bot.user} ({bot.user.id})")
    if not sync_loop.is_running():
        sync_loop.start()
    for guild in bot.guilds:
        await adopt_status(guild)
        await seed_receipt(guild)
        bot._sig[guild.id] = panel_sig(guild)
        await refresh_all(guild)
        print(f"[ready] {guild.name}: status={bot.db['status']} receipt={bot.db['receipt']}")

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.CheckFailure):
        with contextlib.suppress(discord.HTTPException):
            await ctx.reply("Chef or staff only.", mention_author=False)
        return
    if isinstance(error, commands.MissingPermissions):
        with contextlib.suppress(discord.HTTPException):
            await ctx.reply("You need Administrator for that.", mention_author=False)
        return
    print(f"[command error] {ctx.command}: {error!r}")
    with contextlib.suppress(discord.HTTPException):
        await ctx.reply(f"`{ctx.command}` failed: `{type(error).__name__}: {error}`", mention_author=False)

@bot.event
async def on_member_join(member):
    guild = member.guild
    foodie = get_role(guild, "foodie")
    if foodie:
        with contextlib.suppress(discord.HTTPException):
            await member.add_roles(foodie, reason="auto role")

    with contextlib.suppress(discord.HTTPException, discord.Forbidden):
        for inv in await guild.invites():
            prev = bot.db["invites"].get(str(inv.inviter.id), {}).get("uses", 0)
            if inv.uses and inv.uses > prev:
                uid = str(inv.inviter.id)
                rec = bot.db["invites"].setdefault(uid, {"count": 0, "joined": []})
                rec["count"] += 1
                rec["joined"].append(str(member.id))
                bot.db["invites"][uid] = rec
                bot.db["invite_map"][str(member.id)] = uid
                save_db()
                ch = get_channel(guild, "invites")
                if ch:
                    await ch.send(embed=card(guild, "📨 INVITE TRACKED",
                                             f"**{inv.inviter.display_name}** is now at "
                                             f"**{rec['count']} invite(s)**.\nThey invited {member.mention}.",
                                             discord.Color.blurple(), "TRACKED"))
                break

    wc = get_channel(guild, "welcome")
    if wc:
        with contextlib.suppress(discord.HTTPException):
            await wc.send(content=member.mention, embed=welcome_embed(guild))

    await refresh_duty(guild)
    await refresh_buttons(guild)

@bot.event
async def on_presence_update(before, after):
    if before.status == after.status:
        return
    chef = get_role(after.guild, "chef")
    if not chef or chef not in after.roles:
        return
    await refresh_duty(after.guild)
    await refresh_buttons(after.guild)

@bot.event
async def on_member_remove(member):
    guild = member.guild
    await refresh_duty(guild)
    await refresh_buttons(guild)
    await asyncio.sleep(1.5)
    with contextlib.suppress(discord.Forbidden):
        async for entry in guild.audit_logs(limit=6, action=discord.AuditLogAction.kick):
            if entry.target and entry.target.id == member.id:
                if (datetime.datetime.now(datetime.timezone.utc) - entry.created_at).total_seconds() < 15:
                    await note_action(guild, entry.user, "kick", member)
                break

@bot.event
async def on_member_ban(guild, user):
    await asyncio.sleep(1.0)
    with contextlib.suppress(discord.Forbidden):
        async for entry in guild.audit_logs(limit=6, action=discord.AuditLogAction.ban):
            if entry.target and entry.target.id == user.id:
                if (datetime.datetime.now(datetime.timezone.utc) - entry.created_at).total_seconds() < 15:
                    await note_action(guild, entry.user, "ban", user)
                break

@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    vch = get_channel(message.guild, "vouches")
    if vch and message.channel.id == vch.id and message.attachments:
        att = message.attachments[0]
        if (att.content_type or "").startswith("image"):
            bot.db["vouch_seq"] += 1
            bot.db["vouch_total"] += 1
            count = bump("vouches", message.author.id)
            save_db()

            e = discord.Embed(title=f"VOUCH #{bot.db['vouch_seq']} · {message.author.display_name}",
                              description="✅ proof attached", colour=discord.Color.gold())
            e.add_field(name="VOUCHES", value=f"✅ {min(count, 10)}/10 · !account")
            e.set_image(url=att.url)
            e.set_thumbnail(url=emblem(message.guild))
            e.set_footer(text="VOUCHED · REAL PROOF")

            try:
                await vch.send(embed=e)
                await asyncio.sleep(VOUCH_CLEANUP)
                with contextlib.suppress(discord.HTTPException):
                    await message.delete()
            except discord.HTTPException as exc:
                print(f"[vouch] {exc!r}")

    await bot.process_commands(message)

# ----------------------------------------------------------------------------
# commands
# ----------------------------------------------------------------------------

def staff_only():
    async def pred(ctx):
        return is_staff(ctx.author)
    return commands.check(pred)

async def quick(ctx, text):
    with contextlib.suppress(discord.HTTPException):
        m = await ctx.reply(text, mention_author=False)
        await asyncio.sleep(8)
        with contextlib.suppress(discord.HTTPException):
            await m.delete()

@bot.command(name="commands", aliases=["cmds", "help"])
@commands.guild_only()
async def commands_cmd(ctx):
    e = discord.Embed(title="📖 Commands", description=PERM_NOTE, colour=discord.Color.blurple())
    for group, items in HELP_GROUPS.items():
        e.add_field(name=group,
                    value="\n".join(f"`{cmd}` — {desc}" for cmd, desc in items),
                    inline=False)
    e.set_thumbnail(url=emblem(ctx.guild))
    e.set_footer(text="REAL ORDERS · REAL PROOF")
    await ctx.reply(embed=e, mention_author=False)

@bot.command(name="convertlink", aliases=["shorten", "shortlink"])
@commands.guild_only()
async def convertlink(ctx, url: str = None):
    if not url:
        return await ctx.reply("Usage: `!convertlink <url>`", mention_author=False)

    if not url.lower().startswith(("http://", "https://")):
        url = "https://" + url
    if not URL_RE.match(url):
        return await ctx.reply("That doesn't look like a link.", mention_author=False)

    code = new_code()
    bot.db["links"][code] = {"url": url, "by": ctx.author.id, "hits": 0, "ts": int(time.time())}
    save_db()

    e = discord.Embed(title="🔗 Link converted", colour=discord.Color.green())
    e.add_field(name="Original", value=url[:1000], inline=False)
    e.add_field(name="Short link", value=short_url(code), inline=False)
    e.add_field(name="Clicks", value="0", inline=True)
    e.set_thumbnail(url=emblem(ctx.guild))
    e.set_footer(text="munchies links" if BASE_URL else "set BASE_URL for public links")
    await ctx.reply(embed=e, mention_author=False)

@bot.command(name="links")
@commands.guild_only()
@staff_only()
async def links_cmd(ctx):
    rows = sorted(bot.db["links"].items(), key=lambda kv: kv[1].get("ts", 0), reverse=True)[:10]
    if not rows:
        return await ctx.reply("No short links yet. Use `!convertlink <url>`.", mention_author=False)
    body = "\n".join(f"`/r/{code}` — **{rec.get('hits', 0)}** click(s) — {rec['url'][:60]}"
                     for code, rec in rows)
    await ctx.reply(embed=card(ctx.guild, "🔗 Recent links", body, discord.Color.blurple(), "LINKS"),
                    mention_author=False)

@bot.command(name="setup")
@commands.has_permissions(administrator=True)
async def setup(ctx):
    note = await ctx.send("Building… hold on.")
    made, success = await build_server(ctx.guild, force=True)
    await note.edit(content=(
        "✅ Built.\n"
        f"• Vouch prompt posted in {made['vouches'].mention}\n"
        f"• Anti-nuke log: {made['logs'].mention}\n"
        f"• Success channel: {success.mention}\n"
        f"• Tickets land in `{CH['cat_tickets']}`\n"
        "Give staff the `Staff` role, chefs the `Chefs` role, then run `!openshop`."
    ))

@bot.command(name="updateserver", aliases=["rebuild", "resync"])
@commands.has_permissions(administrator=True)
async def updateserver(ctx):
    note = await ctx.send("Rebuilding everything…")
    made, success = await build_server(ctx.guild, force=True)
    await note.edit(content=(
        "✅ Rebuilt.\n"
        "• Roles, permissions and overwrites re-applied\n"
        "• All panels reposted fresh\n"
        f"• Status marker rewritten: `{bot.db['status']}`"
    ))

@bot.command(name="debug")
@commands.guild_only()
@staff_only()
async def debug(ctx):
    guild = ctx.guild
    ch_status = get_channel(guild, "status")
    ch_success = get_channel(guild, "success")
    cat = await get_ticket_category(guild, create=False)
    body = (
        f"**memory status:** `{bot.db['status']}`\n"
        f"**channel topic:** `{(ch_status.topic if ch_status else 'MISSING status channel')}`\n"
        f"**success channel:** {ch_success.mention if ch_success else 'MISSING'}\n"
        f"**ticket category:** `{cat.name if cat else 'MISSING'}`\n"
        f"**vouch panel:** `{bot.db.get('vouch_msg')}`\n"
        f"**short links:** {len(bot.db['links'])}\n"
        f"**base url:** `{BASE_URL or 'NOT SET'}`\n"
        f"**receipt counter:** `{bot.db['receipt']}`\n"
        f"**chefs online:** {len(online_chefs(guild))}\n"
        f"**db path:** `{DB_PATH}` exists={os.path.exists(DB_PATH)}"
    )
    await ctx.reply(embed=card(guild, "🔧 debug", body, discord.Color.blurple(), "DEBUG"),
                    mention_author=False)

@bot.command(name="openshop", aliases=["open", "shopopen"])
@commands.guild_only()
@staff_only()
async def openshop(ctx):
    await set_status(ctx.guild, "open")
    with contextlib.suppress(discord.HTTPException):
        await ctx.message.add_reaction("🟢")
    await quick(ctx, "🟢 Shop open — buttons are live.")

@bot.command(name="closeshop", aliases=["close_shop", "shopclose"])
@commands.guild_only()
@staff_only()
async def closeshop(ctx):
    await set_status(ctx.guild, "closed")
    with contextlib.suppress(discord.HTTPException):
        await ctx.message.add_reaction("🔴")
    await quick(ctx, "🔴 Shop closed.")

@bot.command(name="shopdown", aliases=["down", "shop_down"])
@commands.guild_only()
@staff_only()
async def shopdown(ctx):
    await set_status(ctx.guild, "down")
    with contextlib.suppress(discord.HTTPException):
        await ctx.message.add_reaction("🟠")
    await quick(ctx, "🟠 Shop marked down.")

@bot.command(name="duty")
@commands.guild_only()
@staff_only()
async def duty_cmd(ctx):
    await refresh_duty(ctx.guild)
    with contextlib.suppress(discord.HTTPException):
        await ctx.message.add_reaction("👨‍🍳")

@bot.command(name="groceries", aliases=["grocery", "groc"])
@commands.guild_only()
@staff_only()
async def groceries_cmd(ctx, channel: discord.TextChannel = None):
    target = channel or ctx.channel
    old_chan = ctx.guild.get_channel(bot.db.get("grocery_chan") or 0)
    old_mid = bot.db.get("grocery_msg")
    if old_chan and old_mid:
        with contextlib.suppress(discord.HTTPException):
            await (await old_chan.fetch_message(old_mid)).delete()
        bot.db["grocery_msg"] = None
        save_db()
    try:
        msg = await target.send(embed=grocery_embed(ctx.guild), view=grocery_view(ctx.guild))
    except discord.HTTPException as exc:
        return await ctx.reply(f"Couldn't post there: `{exc}`", mention_author=False)
    bot.db["grocery_chan"] = target.id
    bot.db["grocery_msg"] = msg.id
    save_db()
    if target != ctx.channel:
        await ctx.reply(f"Groceries panel posted in {target.mention}.", mention_author=False)
    with contextlib.suppress(discord.HTTPException):
        await ctx.message.add_reaction("🛍")

@bot.command(name="vouchprompt", aliases=["vouchpanel"])
@commands.guild_only()
@staff_only()
async def vouchprompt(ctx, channel: discord.TextChannel = None):
    target = channel or get_channel(ctx.guild, "vouches") or ctx.channel
    old_chan = ctx.guild.get_channel(bot.db.get("vouch_chan") or 0)
    old_mid = bot.db.get("vouch_msg")
    if old_chan and old_mid:
        with contextlib.suppress(discord.HTTPException):
            await (await old_chan.fetch_message(old_mid)).delete()
        bot.db["vouch_msg"] = None
        save_db()
    try:
        msg = await target.send(embed=vouches_embed(ctx.guild), view=VouchView(bot))
    except discord.HTTPException as exc:
        return await ctx.reply(f"Couldn't post there: `{exc}`", mention_author=False)
    bot.db["vouch_chan"] = target.id
    bot.db["vouch_msg"] = msg.id
    save_db()
    if target != ctx.channel:
        await ctx.reply(f"Vouch prompt posted in {target.mention}.", mention_author=False)
    with contextlib.suppress(discord.HTTPException):
        await ctx.message.add_reaction("⭐")

@bot.command(name="massdm", aliases=["dmall"])
@commands.guild_only()
@commands.has_permissions(administrator=True)
async def massdm(ctx, *, message: str = None):
    if not message:
        return await ctx.reply("Usage: `!massdm <message>`", mention_author=False)

    members = [m for m in ctx.guild.members if not m.bot]
    note = await ctx.send(f"📨 DMing **{len(members)}** member(s)…")
    sent = failed = 0

    for i, member in enumerate(members, start=1):
        try:
            await member.send(message)
            sent += 1
        except (discord.Forbidden, discord.HTTPException):
            failed += 1
        if i % 25 == 0:
            with contextlib.suppress(discord.HTTPException):
                await note.edit(content=f"📨 Progress: {i}/{len(members)} · sent {sent} · failed {failed}")
        await asyncio.sleep(DM_DELAY)

    with contextlib.suppress(discord.HTTPException):
        await note.edit(content=(
            f"✅ Mass DM done.\n**Sent:** {sent}\n**Failed:** {failed} "
            f"(closed DMs or blocked the bot)\n**Total:** {len(members)}"
        ))

@bot.command(name="done")
@commands.guild_only()
@staff_only()
async def done(ctx):
    if not (ctx.channel.topic or "").startswith("ticket|"):
        return await ctx.reply("Run this inside a ticket channel.", mention_author=False)
    customer = ctx.guild.get_member(ticket_owner(ctx.channel))
    if customer is None:
        return await ctx.reply("Ticket owner left the server.", mention_author=False)
    await ctx.reply(embed=card(ctx.guild, "✅ Closing out",
                               f"{customer.mention} — what store was this for?\n"
                               "*Chefs and staff only can pick.*",
                               discord.Color.green(), "PICK THE STORE"),
                    view=StoreView(customer), mention_author=False)

@bot.command(name="close")
@commands.guild_only()
@staff_only()
async def close_cmd(ctx):
    if not (ctx.channel.topic or "").startswith("ticket|"):
        return await ctx.reply("Not a ticket.", mention_author=False)
    await ctx.reply("Closing in 5s…")
    await asyncio.sleep(5)
    with contextlib.suppress(discord.HTTPException):
        await ctx.channel.delete(reason=f"closed by {ctx.author}")

@bot.command(name="vouch")
@commands.guild_only()
async def vouch_cmd(ctx):
    await ctx.reply("Use the ⭐ **Vouch** button in the vouches channel — post your photo, then tap it.",
                    mention_author=False)

@bot.command(name="invite")
@commands.guild_only()
async def invite_cmd(ctx):
    with contextlib.suppress(discord.HTTPException, discord.Forbidden):
        mine = [i for i in await ctx.guild.invites() if i.inviter and i.inviter.id == ctx.author.id]
        if mine:
            best = max(mine, key=lambda i: i.uses or 0)
            return await ctx.reply(f"Your link: https://discord.gg/{best.code}", mention_author=False)
        inv = await ctx.channel.create_invite(max_age=0, max_uses=0, unique=True,
                                              reason=f"invite for {ctx.author}")
        await ctx.reply(f"Your link: https://discord.gg/{inv.code}", mention_author=False)

@bot.command(name="invites")
@commands.guild_only()
async def invites_cmd(ctx, member: discord.Member = None):
    target = member or ctx.author
    rec = bot.db["invites"].get(str(target.id), {"count": 0})
    tiers = [(10, "10% extra off"), (20, "1 free order"), (30, "2 free orders"),
             (50, "3 free orders + mystery"), (80, "5 free orders + $25 + mystery")]
    nxt = next((t for t in tiers if rec["count"] < t[0]), None)
    body = f"**{target.display_name}** — **{rec['count']} invite(s)**"
    body += f"\nNext: {nxt[0] - rec['count']} more → **{nxt[1]}**" if nxt else "\nAll tiers cleared."
    await ctx.reply(embed=card(ctx.guild, "📨 INVITES", body, discord.Color.blurple(), "TALLY"),
                    mention_author=False)

@bot.command(name="account")
@commands.guild_only()
async def account_cmd(ctx, member: discord.Member = None):
    target = member or ctx.author
    v = bot.db["vouches"].get(str(target.id), 0)
    d = bot.db["done"].get(str(target.id), 0)
    inv = bot.db["invites"].get(str(target.id), {}).get("count", 0)
    body = (f"**Vouches:** {v} · {max(0, 10 - v)} to next free order\n"
            f"**Completed orders:** {d} · {max(0, 5 - d)} to Loyal Customer\n"
            f"**Invites:** {inv}")
    await ctx.reply(embed=card(ctx.guild, f"📄 {target.display_name}", body,
                               discord.Color.blurple(), "ACCOUNT"), mention_author=False)

# ----------------------------------------------------------------------------
# loop
# ----------------------------------------------------------------------------

@tasks.loop(seconds=60)
async def sync_loop():
    for guild in bot.guilds:
        with contextlib.suppress(Exception):
            await adopt_status(guild)
            await refresh_duty(guild)
            await refresh_buttons(guild)

# ----------------------------------------------------------------------------
# web
# ----------------------------------------------------------------------------

async def health(request):
    return web.Response(text=f"ok {bot.db.get('status')}")

async def redirect_handler(request):
    code = request.match_info["code"]
    rec = bot.db["links"].get(code)
    if rec is None:
        return web.Response(text="Unknown or expired link.", status=404)
    rec["hits"] = rec.get("hits", 0) + 1
    save_db()
    raise web.HTTPFound(rec["url"])

async def start_web():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/r/{code}", redirect_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()

async def main():
    if PORT:
        asyncio.create_task(start_web())
    async with bot:
        await bot.start(TOKEN)

if __name__ == "__main__":
    asyncio.run(main())
