import asyncio
import datetime
import re

import discord
from discord.ext import commands

CHEF_ROLE_ID = 1576838709783961621
ADMIN_ROLE_ID = 1576840404513595534

# These ordinary/context-dependent words are not profanity and remain allowed.
ALLOWED_TERMS = {"carding", "punching", "ccs", "sites", "method"}
# Don't allow racial slurs or targeted sexual/self-harm abuse through an anti-abuse filter.
BLOCKED_TERMS = {"nigger", "wigger", "cunt", "whore", "kys", "kms"}


def chef_role(guild):
    return guild.get_role(CHEF_ROLE_ID)


def online_chefs(guild):
    role = chef_role(guild)
    if role is None:
        return []
    return [member for member in role.members
            if member.status in (discord.Status.online, discord.Status.idle)]


def has_admin_role(ctx):
    return (ctx.author.guild_permissions.administrator or
            any(role.id == ADMIN_ROLE_ID for role in ctx.author.roles))


def has_mod_access(ctx):
    return has_admin_role(ctx)


def contains_blocked_term(text):
    # Match complete terms, not substrings in unrelated words.
    return any(re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text, re.IGNORECASE)
               for term in BLOCKED_TERMS if term not in ALLOWED_TERMS)


class FixIssue(commands.Cog):
    """Role-gated server cleanup, moderation, and order-status commands."""

    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="fixissue")
    @commands.guild_only()
    @commands.check(has_admin_role)
    async def fixissue(self, ctx):
        guild = ctx.guild

        # Keep the oldest same-type, case-insensitive channel name.
        channel_groups = {}
        for channel in guild.channels:
            channel_groups.setdefault((type(channel), channel.name.casefold()), []).append(channel)
        duplicate_channels = []
        for channels in channel_groups.values():
            if len(channels) > 1:
                channels.sort(key=lambda channel: channel.id)
                duplicate_channels.extend((channels[0], duplicate) for duplicate in channels[1:])

        # Only roles with matching settings are duplicates; preserve managed and @everyone.
        role_groups = {}
        for role in guild.roles:
            if role.is_default() or role.managed:
                continue
            key = (role.name.casefold(), role.permissions.value, role.colour.value,
                   role.hoist, role.mentionable)
            role_groups.setdefault(key, []).append(role)
        duplicate_roles = []
        for roles in role_groups.values():
            if len(roles) > 1:
                roles.sort(key=lambda role: (role.position, role.id))
                duplicate_roles.extend((roles[0], duplicate) for duplicate in roles[1:])

        if not duplicate_channels and not duplicate_roles:
            return await ctx.reply("No duplicate channels or equivalent roles found.", mention_author=False)

        preview = ["This permanently deletes duplicate channels (including their message history) and roles.",
                   "Members on duplicate roles will be assigned the kept role first.", "",
                   f"Channels to delete: {len(duplicate_channels)}",
                   *(f"• #{duplicate.name} (keep #{keeper.name})" for keeper, duplicate in duplicate_channels[:10]),
                   f"Roles to delete: {len(duplicate_roles)}",
                   *(f"• @{duplicate.name} (keep @{keeper.name})" for keeper, duplicate in duplicate_roles[:10]),
                   "Reply `yes` within 30 seconds to proceed."]
        await ctx.reply("\n".join(preview), mention_author=False)

        def confirm(message):
            return (message.author.id == ctx.author.id and message.channel.id == ctx.channel.id
                    and message.content.strip().casefold() == "yes")

        try:
            await self.bot.wait_for("message", check=confirm, timeout=30)
        except asyncio.TimeoutError:
            return await ctx.send("Cancelled: confirmation timed out.")

        deleted_channels = deleted_roles = 0
        failures = []
        for keeper, duplicate in duplicate_roles:
            try:
                for member in list(duplicate.members):
                    await member.add_roles(keeper, reason="!fixissue duplicate-role cleanup")
                await duplicate.delete(reason="!fixissue duplicate-role cleanup")
                deleted_roles += 1
            except (discord.Forbidden, discord.HTTPException) as exc:
                failures.append(f"role @{duplicate.name}: {type(exc).__name__}")

        for _keeper, duplicate in duplicate_channels:
            try:
                await duplicate.delete(reason="!fixissue duplicate-channel cleanup")
                deleted_channels += 1
            except (discord.Forbidden, discord.HTTPException) as exc:
                failures.append(f"channel #{duplicate.name}: {type(exc).__name__}")

        result = f"Cleanup complete: deleted {deleted_channels} duplicate channel(s) and {deleted_roles} duplicate role(s)."
        if failures:
            result += "\nCould not remove: " + "; ".join(failures[:10])
        await ctx.send(result)

    @commands.command(name="online")
    @commands.guild_only()
    async def online(self, ctx):
        if not self._is_chef_or_admin(ctx.author, ctx.guild):
            return await ctx.reply("Only the Chef role or an administrator can use this command.", mention_author=False)
        await self._set_order_state(ctx, "open", "🟢 **Orders are online.**")

    @commands.command(name="offline")
    @commands.guild_only()
    async def offline(self, ctx):
        if not self._is_chef_or_admin(ctx.author, ctx.guild):
            return await ctx.reply("Only the Chef role or an administrator can use this command.", mention_author=False)
        await self._set_order_state(ctx, "closed", "🔴 **Orders are offline.**")

    @staticmethod
    def _is_chef_or_admin(member, guild):
        role = chef_role(guild)
        return member.guild_permissions.administrator or (role is not None and role in member.roles)

    async def _set_order_state(self, ctx, state, response):
        module = __import__(self.bot.__class__.__module__)
        module.gkey(ctx.guild.id, "state", state)
        await module.refresh_boards(ctx.guild)
        await module.sync_panel(ctx.guild)
        # Avoid creating an accumulating trail of status replies.
        try:
            await ctx.message.delete()
        except (discord.Forbidden, discord.NotFound):
            pass

    @commands.command(name="purge", aliases=["clear"])
    @commands.guild_only()
    @commands.check(has_mod_access)
    async def purge(self, ctx, amount: int):
        if not 1 <= amount <= 100:
            return await ctx.reply("Choose a number from 1 to 100.", delete_after=6, mention_author=False)
        deleted = await ctx.channel.purge(limit=amount + 1)
        await ctx.send(f"🧹 Deleted {max(0, len(deleted) - 1)} message(s).", delete_after=6)

    @commands.command(name="timeout", aliases=["mute"])
    @commands.guild_only()
    @commands.check(has_mod_access)
    async def timeout_member(self, ctx, member: discord.Member, minutes: int = 10, *, reason="No reason provided"):
        if member.guild_permissions.administrator:
            return await ctx.reply("I won't timeout an administrator.", delete_after=8, mention_author=False)
        if not 1 <= minutes <= 40320:
            return await ctx.reply("Timeout duration must be 1–40320 minutes.", delete_after=8, mention_author=False)
        await member.timeout(datetime.timedelta(minutes=minutes), reason=f"{ctx.author}: {reason}")
        await ctx.reply(f"🔇 Timed out {member.mention} for {minutes} minute(s). Reason: {reason}",
                        delete_after=10, mention_author=False)

    @commands.command(name="kick")
    @commands.guild_only()
    @commands.check(has_mod_access)
    async def kick_member(self, ctx, member: discord.Member, *, reason="No reason provided"):
        if member.guild_permissions.administrator:
            return await ctx.reply("I won't kick an administrator.", delete_after=8, mention_author=False)
        await member.kick(reason=f"{ctx.author}: {reason}")
        await ctx.reply(f"👢 Kicked {member} — {reason}", delete_after=10, mention_author=False)

    @commands.command(name="ban")
    @commands.guild_only()
    @commands.check(has_mod_access)
    async def ban_member(self, ctx, member: discord.Member, *, reason="No reason provided"):
        if member.guild_permissions.administrator:
            return await ctx.reply("I won't ban an administrator.", delete_after=8, mention_author=False)
        await member.ban(reason=f"{ctx.author}: {reason}", delete_message_seconds=0)
        await ctx.reply(f"⛔ Banned {member} — {reason}", delete_after=10, mention_author=False)

    @commands.command(name="lock")
    @commands.guild_only()
    @commands.check(has_mod_access)
    async def lock(self, ctx, *, reason="Channel locked by moderators"):
        if not isinstance(ctx.channel, discord.TextChannel):
            return await ctx.reply("Use this in a text channel.", delete_after=8, mention_author=False)
        await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False, reason=reason)
        await ctx.send(f"🔒 This channel is locked. {reason}")

    @commands.command(name="unlock")
    @commands.guild_only()
    @commands.check(has_mod_access)
    async def unlock(self, ctx):
        if not isinstance(ctx.channel, discord.TextChannel):
            return await ctx.reply("Use this in a text channel.", delete_after=8, mention_author=False)
        overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
        overwrite.send_messages = None
        await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite,
                                          reason=f"Unlocked by {ctx.author}")
        await ctx.send("🔓 This channel is unlocked.")

    @commands.command(name="lockall")
    @commands.guild_only()
    @commands.check(has_mod_access)
    async def lockall(self, ctx):
        module = __import__(self.bot.__class__.__module__)
        originals = module.gkey(ctx.guild.id, "lockall_original_overwrites") or {}
        locked = 0
        for channel in ctx.guild.text_channels:
            if str(channel.id) not in originals:
                allow, deny = channel.overwrites_for(ctx.guild.default_role).pair()
                originals[str(channel.id)] = [allow.value, deny.value]
            try:
                await channel.set_permissions(ctx.guild.default_role, send_messages=False,
                                              reason=f"Server lockdown initiated by {ctx.author}")
                locked += 1
            except (discord.Forbidden, discord.HTTPException):
                continue
        module.gkey(ctx.guild.id, "lockall_original_overwrites", originals)
        await ctx.send(f"⚠️ Server is under full lockdown initiated by {ctx.author.display_name}. "
                       f"Locked {locked} text channel(s). Use `!unlockall` to restore access.")

    @commands.command(name="unlockall")
    @commands.guild_only()
    @commands.check(has_mod_access)
    async def unlockall(self, ctx):
        module = __import__(self.bot.__class__.__module__)
        originals = module.gkey(ctx.guild.id, "lockall_original_overwrites") or {}
        restored = 0
        for channel in ctx.guild.text_channels:
            saved = originals.get(str(channel.id))
            try:
                if saved is not None:
                    allow = discord.Permissions(saved[0])
                    deny = discord.Permissions(saved[1])
                    overwrite = discord.PermissionOverwrite.from_pair(allow, deny)
                    await channel.set_permissions(ctx.guild.default_role, overwrite=overwrite,
                                                  reason=f"Server lockdown lifted by {ctx.author}")
                else:
                    overwrite = channel.overwrites_for(ctx.guild.default_role)
                    if overwrite.send_messages is False:
                        overwrite.send_messages = None
                        await channel.set_permissions(ctx.guild.default_role, overwrite=overwrite,
                                                      reason=f"Server lockdown lifted by {ctx.author}")
                restored += 1
            except (discord.Forbidden, discord.HTTPException):
                continue
        module.gkey(ctx.guild.id, "lockall_original_overwrites", {})
        await ctx.send(f"🔓 Lockdown lifted. Restored access in {restored} text channel(s).")

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or not message.guild:
            return
        if not contains_blocked_term(message.content):
            return
        try:
            await message.delete()
            await message.channel.send(
                f"{message.author.mention}, that term isn't allowed here. Please keep the server respectful.",
                delete_after=8)
        except (discord.Forbidden, discord.NotFound):
            pass

    @fixissue.error
    async def fixissue_error(self, ctx, error):
        if isinstance(error, (commands.CheckFailure, commands.NoPrivateMessage)):
            await ctx.reply("You need the admin role or Administrator to run `!fixissue`.",
                            mention_author=False, delete_after=8)
        else:
            raise error


async def setup(bot):
    module = __import__(bot.__class__.__module__)
    module.chef_role = chef_role
    module.online_chefs = online_chefs
    await bot.add_cog(FixIssue(bot))
