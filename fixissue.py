import asyncio

import discord
from discord.ext import commands

CHEF_ROLE_ID = 1576838709783961621


def chef_role(guild):
    return guild.get_role(CHEF_ROLE_ID)


def online_chefs(guild):
    """Only list members of the configured chef role who are online or idle."""
    role = chef_role(guild)
    if role is None:
        return []
    return [member for member in role.members
            if member.status in (discord.Status.online, discord.Status.idle)]


class FixIssue(commands.Cog):
    """Admin cleanup and chef/order availability commands."""

    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="fixissue")
    @commands.guild_only()
    @commands.has_guild_permissions(administrator=True)
    async def fixissue(self, ctx):
        guild = ctx.guild

        # Keep the oldest channel for each same-type, case-insensitive name.
        channel_groups = {}
        for channel in guild.channels:
            channel_groups.setdefault((type(channel), channel.name.casefold()), []).append(channel)
        duplicate_channels = []
        for channels in channel_groups.values():
            if len(channels) > 1:
                channels.sort(key=lambda channel: channel.id)
                duplicate_channels.extend((channels[0], duplicate) for duplicate in channels[1:])

        # Only roles with matching settings are duplicates; preserve managed and
        # @everyone roles, and move members before removing a duplicate role.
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

        preview = ["This permanently deletes duplicate channels (and their message history) and roles.",
                   "Members on duplicate roles will first be assigned the kept role.", "",
                   f"Channels: {len(duplicate_channels)}", *[
                       f"• #{duplicate.name} (keep #{keeper.name})"
                       for keeper, duplicate in duplicate_channels[:10]],
                   f"Roles: {len(duplicate_roles)}", *[
                       f"• @{duplicate.name} (keep @{keeper.name})"
                       for keeper, duplicate in duplicate_roles[:10]],
                   "Reply `yes` within 30 seconds to continue."]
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

        message = (f"Cleanup complete: {deleted_channels} duplicate channel(s) and "
                   f"{deleted_roles} duplicate role(s) deleted.")
        if failures:
            message += "\nCould not remove: " + "; ".join(failures[:10])
        await ctx.send(message)

    @commands.command(name="online")
    @commands.guild_only()
    async def online(self, ctx):
        if not self._is_chef_or_admin(ctx.author, ctx.guild):
            return await ctx.reply("Only Chefs or administrators can use this command.", mention_author=False)
        await self._set_order_state(ctx, "open", "🟢 **Orders are online.**")

    @commands.command(name="offline")
    @commands.guild_only()
    async def offline(self, ctx):
        if not self._is_chef_or_admin(ctx.author, ctx.guild):
            return await ctx.reply("Only Chefs or administrators can use this command.", mention_author=False)
        await self._set_order_state(ctx, "closed", "🔴 **Orders are offline.**")

    @staticmethod
    def _is_chef_or_admin(member, guild):
        role = chef_role(guild)
        return member.guild_permissions.administrator or (role is not None and role in member.roles)

    async def _set_order_state(self, ctx, state, response):
        # Use the existing bot state/update helpers so boards and order panel stay in sync.
        module = __import__(self.bot.__class__.__module__)
        module.gkey(ctx.guild.id, "state", state)
        await module.refresh_boards(ctx.guild)
        await module.repost_panel(ctx.guild)
        await ctx.reply(response, mention_author=False)

    @fixissue.error
    async def fixissue_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.reply("You need Administrator to run `!fixissue`.", mention_author=False)
        elif isinstance(error, commands.NoPrivateMessage):
            await ctx.reply("Run this command in a server, not a DM.", mention_author=False)
        else:
            raise error


async def setup(bot):
    # This extension must be loaded by bot.py's setup_hook.
    module = __import__(bot.__class__.__module__)
    module.chef_role = chef_role
    module.online_chefs = online_chefs
    await bot.add_cog(FixIssue(bot))
