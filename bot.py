import asyncio
import json
import os
import pathlib

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

BRAND = "Munchies"
COLOR = 0xB71C1C
LOGO = "munchies.png"
DATA = pathlib.Path("data.json")

STATES = {
    "open": ("🟢", "ORDERS OPEN", "Orders open.", "Tap **Uber Eats** in {order}."),
    "closed": ("🔴", "ORDERS CLOSED", "Orders are closed.", "We'll be back — watch <#{ann}>."),
    "maintenance": ("🟠", "MAINTENANCE", "Orders paused for maintenance.", "Back shortly."),
}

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


# ---------------------------------------------------------------- helpers
def logo():
    # The bot can run without the optional logo image; add munchies.png to the repo
    # root to show the branded thumbnail and attached image.
    return discord.File(LOGO, filename=LOGO) if pathlib.Path(LOGO).is_file() else None


def money(raw):
    return float(raw.replace("$", "").replace(",", "").strip())


def payout(total):
    return max(10.0, round(total * 0.5, 2))


def chef_role(guild):
    return discord.utils.get(guild.roles, name="Chefs")


def is_chef(member, guild):
    role = chef_role(guild)
    return bool(role and role in member.roles) or member.guild_permissions.administrator


def online_chefs(guild):
    role = chef_role(guild)
    if not role:
        return []
    return [m for m in role.members if m.status in
            (discord.Status.online, discord.Status.idle, discord.Status.dnd)]


def is_ticket(ctx):
    return bool(ctx.channel.category and ctx.channel.category.name == "TICKETS"
                and ticket_get(ctx.channel.id))


def base_embed(title, desc=""):
    e = discord.Embed(title=title, description=desc, color=COLOR)
    if pathlib.Path(LOGO).is_file():
        e.set_thumbnail(url=f"attachment://{LOGO}")
    return e


# ---------------------------------------------------------------- embeds
def state_of(guild):
    return gkey(guild.id, "state") or "open"


def build_status(guild):
    emoji, label, line, sub = STATES[state_of(guild)]
    order = gkey(guild.id, "order_channel") or 0
    ann = gkey(guild.id, "announce_channel") or 0
    chefs = online_chefs(guild)

    e = base_embed(f"{emoji} {BRAND.upper()}",
                   f"**ORDER HERE • {label}**\n\n{line}\n{sub.format(order=f'<#{order}>', ann=ann)}")
    e.add_field(
        name="👨‍🍳 AVAILABLE CHEFS",
        value="\n".join(f"👨‍🍳 <@{c.id}> — Fast · Uber Eats only · 1 order(s)" for c in chefs)
        or "*No chef available*",
        inline=False)
    e.add_field(name="\u200b",
                value=f"**{len(chefs)} chef{'s' if len(chefs) != 1 else ''} available now**"
                if chefs else "**No chef available**", inline=False)
    e.set_footer(text=f"{BRAND} • status")
    return e


def build_chefboard(guild):
    chefs = online_chefs(guild)
    e = base_embed("👨‍🍳 CHEFS ON DUTY")
    e.description = ("\n".join(f"👨‍🍳 <@{c.id}> — Fast · Uber Eats only · 1 order(s)" for c in chefs)
                     if chefs else "**No chef available**\nA chef appears here the moment one is on duty.")
    e.set_footer(text=f"{BRAND} • {len(chefs)} available")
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
                   "Every order is half price. No coupon, no minimum spend, no games.\n\n"
                   "• Direct order — 50% off, minimum **$10.00**\n"
                   "• Uber Eats — 50% off, minimum **$10.00**, $14.00 order minimum\n"
                   "• Anything under $20.00 is a flat **$10.00**\n\n"
                   "Use **Check Price** and the bot tells you exactly what you pay.")
    e.set_footer(text=f"{BRAND} • pricing")
    return e


def build_restaurants():
    e = base_embed("Available Restaurants",
                   "🍔 **26 spots live**\nPick one, then use **Direct Order** or **Uber Eats**.\n\n"
                   "🍔 **RESTAURANTS • 18**\n"
                   "• Domino's\n• Jersey Mike's\n• Papa John's\n• Round Table Pizza\n• Auntie Anne's\n"
                   "• CAVA — *login required*\n• Carl's Jr.\n• Insomnia Cookies\n• Habit Burger\n"
                   "• Krak Boba\n• BurgerFi\n• Jimmy John's\n• Jamba\n"
                   "• Panda Express — *$49.99 limit per order*\n• Marco's Pizza\n• Steak 'n Shake\n"
                   "• Smoothie King\n• Yogurtland\n\n"
                   "🔗 **UBER EATS GROUP LINK REQUIRED (STILL 10/30) • 5**\n"
                   "• Five Guys\n• Raising Cane's — *pickup only*\n• Buffalo Wild Wings\n"
                   "• Zaxby's\n• Applebee's\n\n"
                   "⚠️ **50% CHANCE OF WORKING • 3**\n"
                   "• IHOP\n• Tropical Smoothie Cafe\n• Wingstop — *50% off · pickup only*")
    e.set_footer(text=f"{BRAND} • restaurants")
    return e


# ---------------------------------------------------------------- modals
class DirectModal(discord.ui.Modal, title=f"{BRAND} • Direct Order"):
    restaurant = discord.ui.TextInput(label="Restaurant", placeholder="Example: Domino's")
    address = discord.ui.TextInput(label="Full address", placeholder="Street, city, state, ZIP", style=discord.TextStyle.paragraph)
    notes = discord.ui.TextInput(label="Additional notes", placeholder="Gate code, drop-off spot, allergies...", required=False, style=discord.TextStyle.paragraph)
    total = discord.ui.TextInput(label="Full checkout price", placeholder="Example: 38.50 after tax and fees")

    async def on_submit(self, itx):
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
        if pathlib.Path(LOGO).is_file():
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


# ---------------------------------------------------------------- tickets
async def open_ticket(itx, title, fields):
    guild, member = itx.guild, itx.user
    cat = discord.utils.get(guild.categories, name="TICKETS")
    chefs = chef_role(guild)

    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        member: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                             attach_files=True, read_message_history=True),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True),
    }
    if chefs:
        overwrites[chefs] = discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                        attach_files=True, read_message_history=True,
                                                        manage_channels=True)

    ch = await guild.create_text_channel(
        name=f"{member.name}-inline"[:95], category=cat, overwrites=overwrites,
        topic=f"order for {member} ({member.id})")
    ticket_set(ch.id, {"owner": member.id, "claimer": None})

    e = base_embed(title, f"**Customer:** {member.mention}")
    for name, value in fields:
        e.add_field(name=name, value=value[:1020], inline=False)
    e.add_field(name="Files", value="Send your cart screenshot / files here.", inline=False)
    e.set_footer(text=f"{BRAND} • {title}")

    await ch.send(content=chefs.mention if chefs else None, embed=e, file=logo())
    return ch


# ---------------------------------------------------------------- views
class OrderPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Direct Order", emoji="🛵", style=discord.ButtonStyle.success, custom_id="munch:direct")
    async def direct(self, itx, button):
        await itx.response.send_modal(DirectModal())

    @discord.ui.button(label="Uber Eats", emoji="🔗", style=discord.ButtonStyle.danger, custom_id="munch:uber")
    async def uber(self, itx, button):
        await itx.response.send_modal(UberModal())

    @discord.ui.button(label="Check Price", emoji="🧾", style=discord.ButtonStyle.primary, custom_id="munch:price")
    async def price(self, itx, button):
        await itx.response.send_modal(PriceModal())

    @discord.ui.button(label="Restaurants", emoji="🍔", style=discord.ButtonStyle.secondary, custom_id="munch:restaurants")
    async def restaurants(self, itx, button):
        await itx.response.send_message(embed=build_restaurants(), file=logo(), ephemeral=True)

    @discord.ui.button(label="Pricing", emoji="✅", style=discord.ButtonStyle.secondary, custom_id="munch:pricing")
    async def pricing(self, itx, button):
        await itx.response.send_message(embed=build_pricing(), file=logo(), ephemeral=True)


# ---------------------------------------------------------------- bot
class Munchies(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents, help_command=None)

    async def setup_hook(self):
        self.add_view(OrderPanel())

    async def on_ready(self):
        await self.change_presence(activity=discord.Activity(
            type=discord.ActivityType.watching, name="50% off every order"))
        print(f"Logged in as {self.user}")
        for guild in self.guilds:
            try:
                await self.tree.sync(guild=guild)
            except Exception as exc:
                print("sync failed", exc)
            await ensure_panels(guild)
            await refresh_boards(guild)


bot = Munchies()


async def refresh_boards(guild):
    if not guild:
        return
    for key, builder, chan_key in (("status_message", build_status, "status_channel"),
                                   ("chefs_message", build_chefboard, "chefs_channel")):
        mid, cid = gkey(guild.id, key), gkey(guild.id, chan_key)
        if not mid or not cid:
            continue
        ch = guild.get_channel(cid)
        if not ch:
            continue
        try:
            msg = await ch.fetch_message(mid)
            image = logo()
            await msg.edit(embed=builder(guild), attachments=[image] if image else [])
        except discord.NotFound:
            gkey(guild.id, key, None)
            await ensure_panels(guild)
        except Exception:
            pass


async def ensure_panels(guild):
    order_ch = guild.get_channel(gkey(guild.id, "order_channel") or 0)
    if order_ch:
        mid, ok = gkey(guild.id, "panel_message"), False
        if mid:
            try:
                await order_ch.fetch_message(mid)
                ok = True
            except Exception:
                pass
        if not ok:
            msg = await order_ch.send(embed=build_panel(guild), file=logo(), view=OrderPanel())
            gkey(guild.id, "panel_message", msg.id)

    status_ch = guild.get_channel(gkey(guild.id, "status_channel") or 0)
    if status_ch and not gkey(guild.id, "status_message"):
        gkey(guild.id, "status_message", (await status_ch.send(embed=build_status(guild), file=logo())).id)

    chefs_ch = guild.get_channel(gkey(guild.id, "chefs_channel") or 0)
    if chefs_ch and not gkey(guild.id, "chefs_message"):
        gkey(guild.id, "chefs_message", (await chefs_ch.send(embed=build_chefboard(guild), file=logo())).id)


async def repost_panel(guild):
    ch = guild.get_channel(gkey(guild.id, "order_channel") or 0)
    if not ch:
        return
    old = gkey(guild.id, "panel_message")
    if old:
        try:
            await (await ch.fetch_message(old)).delete()
        except Exception:
            pass
    gkey(guild.id, "panel_message", (await ch.send(embed=build_panel(guild), file=logo(), view=OrderPanel())).id)


@bot.event
async def on_presence_update(before, after):
    if before.status != after.status:
        await refresh_boards(after.guild)


@bot.event
async def on_member_update(before, after):
    if [r.id for r in before.roles] != [r.id for r in after.roles]:
        role = chef_role(after.guild)
        if role and (role in before.roles or role in after.roles):
            await refresh_boards(after.guild)


# ---------------------------------------------------------------- state
async def set_state(ctx, state):
    gkey(ctx.guild.id, "state", state)
    emoji, label = STATES[state][:2]
    await refresh_boards(ctx.guild)
    await repost_panel(ctx.guild)
    await ctx.reply(f"{emoji} **{label}**", mention_author=False)


@bot.command()
async def open(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    if is_ticket(ctx):
        return await ctx.reply("You're in a ticket — use `!claim`, `!done`, `!refund` or `!close`.", mention_author=False)
    await set_state(ctx, "open")


@bot.command()
async def maintenance(ctx):
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    await set_state(ctx, "maintenance")


# ---------------------------------------------------------------- ticket cmds
def ticket_guard(ctx):
    if not is_ticket(ctx):
        return "This isn't a ticket."
    info = ticket_get(ctx.channel.id)
    if info and info.get("claimer") and info["claimer"] != ctx.author.id \
            and not ctx.author.guild_permissions.administrator:
        return f"Claimed by <@{info['claimer']}>."
    return None


@bot.command()
async def claim(ctx):
    if not is_ticket(ctx):
        return await ctx.reply("This isn't a ticket.", mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)

    info = ticket_get(ctx.channel.id) or {"owner": ctx.author.id}
    if info.get("claimer") == ctx.author.id:
        return await ctx.reply("You already claimed this one.", mention_author=False)
    if info.get("claimer"):
        return await ctx.reply(f"Already claimed by <@{info['claimer']}>.", mention_author=False)

    info["claimer"] = ctx.author.id
    ticket_set(ctx.channel.id, info)

    chefs = chef_role(ctx.guild)
    if chefs:
        await ctx.channel.set_permissions(chefs, send_messages=False, view_channel=True,
                                          read_message_history=True, attach_files=True)
    await ctx.channel.set_permissions(ctx.author, send_messages=True, view_channel=True,
                                      read_message_history=True, attach_files=True, manage_messages=True)
    await ctx.reply(f"**{ctx.author.display_name}** has claimed the ticket!", mention_author=False)


@bot.command()
async def done(ctx):
    problem = ticket_guard(ctx)
    if problem:
        return await ctx.reply(problem, mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    owner = ctx.guild.get_member(ticket_get(ctx.channel.id)["owner"])
    await ctx.channel.edit(name=f"{owner.name if owner else 'order'}-inroute"[:95])
    await ctx.reply("✅ Marked **in route**.", mention_author=False)


@bot.command()
async def refund(ctx):
    problem = ticket_guard(ctx)
    if problem:
        return await ctx.reply(problem, mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    owner = ctx.guild.get_member(ticket_get(ctx.channel.id)["owner"])
    await ctx.channel.edit(name=f"{owner.name if owner else 'order'}-refund awaiting"[:95])
    await ctx.reply("↩️ Marked **refund awaiting**.", mention_author=False)


@bot.command(name="close")
async def close_cmd(ctx):
    if not is_ticket(ctx):
        if not is_chef(ctx.author, ctx.guild):
            return await ctx.reply("Chefs only.", mention_author=False)
        return await set_state(ctx, "closed")

    problem = ticket_guard(ctx)
    if problem:
        return await ctx.reply(problem, mention_author=False)
    if not is_chef(ctx.author, ctx.guild):
        return await ctx.reply("Chefs only.", mention_author=False)
    ticket_del(ctx.channel.id)
    await ctx.reply("Closing ticket in 5 seconds…", mention_author=False)
    await asyncio.sleep(5)
    await ctx.channel.delete()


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
@bot.command()
@commands.has_permissions(administrator=True)
async def setup(ctx):
    guild = ctx.guild
    await ctx.reply("Building **Munchies**…", mention_author=False)

    role_specs = [("Chefs", 0xB71C1C, True), ("Loyal Customer", 0xE8B33A, False),
                  ("Buyers", 0x3BA55D, False), ("foodplug", 0x5865F2, False)]
    roles = {}
    for name, colour, staff in role_specs:
        r = discord.utils.get(guild.roles, name=name)
        if not r:
            r = await guild.create_role(name=name, colour=discord.Color(colour), hoist=True, mentionable=True)
        roles[name] = r
    chefs = roles["Chefs"]
    await chefs.edit(permissions=discord.Permissions(
        send_messages=True, attach_files=True, read_message_history=True, manage_messages=True,
        manage_threads=True, add_reactions=True, use_external_emojis=True))

    everyone = guild.default_role
    ro = {everyone: discord.PermissionOverwrite(view_channel=True, send_messages=False, read_message_history=True)}
    op = {everyone: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                read_message_history=True, attach_files=True)}
    staff = {chefs: discord.PermissionOverwrite(view_channel=True, send_messages=True,
                                                read_message_history=True, attach_files=True,
                                                manage_messages=True)}

    def merge(base):
        d = dict(base)
        d.update(staff)
        d[guild.me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        return d

    layout = [
        ("📌 START HERE", [("welcome", ro), ("rules", ro), ("announcements", ro)]),
        ("🍔 ORDER HERE", [("status", ro), ("order-here", ro), ("how-to-order", ro)]),
        ("💬 COMMUNITY", [("general", op), ("vouches", op)]),
        ("🎫 SUPPORT", [("chefs-on-duty", ro), ("faq", ro), ("support", op)]),
    ]

    made = {}
    for cat_name, chans in layout:
        cat = discord.utils.get(guild.categories, name=cat_name)
        if not cat:
            cat = await guild.create_category(cat_name, overwrites=merge({}))
        for ch_name, over in chans:
            ch = discord.utils.get(guild.text_channels, name=ch_name)
            if not ch:
                ch = await guild.create_text_channel(ch_name, category=cat, overwrites=merge(over))
            made[ch_name] = ch

    if not discord.utils.get(guild.categories, name="TICKETS"):
        await guild.create_category("TICKETS", overwrites=merge(
            {everyone: discord.PermissionOverwrite(view_channel=False)}))

    gkey(guild.id, "order_channel", made["order-here"].id)
    gkey(guild.id, "status_channel", made["status"].id)
    gkey(guild.id, "chefs_channel", made["chefs-on-duty"].id)
    gkey(guild.id, "announce_channel", made["announcements"].id)
    gkey(guild.id, "state", state_of(guild))

    texts = {
        "welcome": f"# Welcome to {BRAND}\n**50% off every order.** Pick a restaurant in <#{made['order-here'].id}> and a chef takes it from there.",
        "rules": "**Rules**\n1. No chargebacks.\n2. One order per ticket.\n3. Always send a cart screenshot.\n4. Pay only the amount your chef quotes.\n5. Be patient — chefs are volunteers.",
        "how-to-order": f"**How to order**\n1. Open the panel in <#{made['order-here'].id}>.\n2. Tap **Restaurants** and pick one.\n3. Tap **Direct Order** or **Uber Eats** and fill the form.\n4. Drop your cart screenshot in the ticket.\n5. Pay your chef.",
        "faq": "**FAQ**\n**Is it really 50% off?** Yes, every order, minimum $10.\n**How long?** Until a chef claims it.\n**Payment?** Zelle, Cash App or the method your chef lists.\n**Refunds?** Only if the order never lands.",
        "support": f"Open a ticket here or ask in <#{made['general'].id}>",
        "announcements": f"**{BRAND} is live.** 50% off every order, every restaurant.",
        "vouches": "⭐ **Post a vouch with `/vouch`** — +25 XP each. Drop a screenshot as proof.",
    }
    for name, body in texts.items():
        ch = made.get(name)
        if ch and not [m async for m in ch.history(limit=1)]:
            await ch.send(embed=base_embed(BRAND, body), file=logo())

    await ensure_panels(guild)
    await refresh_boards(guild)
    await ctx.send(f"Done. Roles, channels, panels and status board are live. Panel: {made['order-here'].mention}",
                   delete_after=30)


@bot.command()
@commands.has_permissions(administrator=True)
async def panel(ctx):
    await repost_panel(ctx.guild)
    await ctx.reply("Panel reposted.", mention_author=False)


@bot.command()
async def ping(ctx):
    await ctx.reply(f"`{round(bot.latency * 1000)}ms`", mention_author=False)


@setup.error
async def setup_error(ctx, error):
    if isinstance(error, commands.MissingPermissions):
        await ctx.reply("You need Administrator to run `!setup`.", mention_author=False)


if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError("DISCORD_TOKEN is not set. Add it in Render's environment variables.")
    bot.run(TOKEN)
