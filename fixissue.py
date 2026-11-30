import discord
from discord.ext import commands


class FixIssue(commands.Cog):
    """Admin-only cleanup for duplicate server roles and channels."""

    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="fixissue")
    @commands.guild_only()
    @commands.has_guild_permissions(administrator=True)
    async def fixissue(self, ctx):
        guild = ctx.guild

        # Group channels by type and case-insensitive name. Keep the oldest
        # (lowest ID) channel in each group; never merge different channel types.
        channel_groups = {}
        for channel in guild.channels:
            key = (type(channel), channel.name.casefold())
            channel_groups.setdefault(key, []).append(channel)

        duplicate_channels = []
        for channels in channel_groups.values():
            if len(channels) > 1:
                channels.sort(key=lambda channel: channel.id)
                duplicate_channels.extend((channels[0], channel) for channel in channels[1:])

        # Only roles with matching permissions and display properties are
        # considered safe duplicates. Roles with members are reassigned to the
        # kept role before deletion. Managed roles and @everyone are excluded.
        role_groups = {}
        for role in guild.roles:
            if role.is_default() or role.managed:
                continue
            key = (
                role.name.casefold(),
                role.permissions.value,
                role.colour.value,
                role.hoist,
                role.mentionable,
            )
            role_groups.setdefault(key, []).append(role)

        duplicate_roles = []
        for roles in role_groups.values():
            if len(roles) > 1:
                roles.sort(key=lambda role: (role.position, role.id))
                duplicate_roles.extend((roles[0], role) for role in roles[1:])

        if not duplicate_channels and not duplicate_roles:
            return await ctx.reply("No safe duplicate roles or channels found.", mention_author=False)

        channel_lines = [f"• #{duplicate.name} → keep #{keeper.name}"
                         for keeper, duplicate in duplicate_channels]
        role_lines = [f"• @{duplicate.name} → keep @{keeper.name}"
                      for keeper, duplicate in duplicate_roles]
        summary = [
            "This will permanently delete duplicate channels (including their message history) and duplicate roles.",
            "Role members will be moved to the kept role first.",
            "",
            f"Channels to delete: {len(duplicate_channels)}",
            *channel_lines[:10],
            f"Roles to delete: {len(duplicate_roles)}",
            *role_lines[:10],
            "",
            "Reply `yes` within 30 seconds to continue; anything else cancels.",
        ]
        await ctx.reply("\n".join(summary), mention_author=False)

        def confirm(message):
            return (message.author.id == ctx.author.id
                    and message.channel.id == ctx.channel.id
                    and message.content.strip().casefold() == "yes")

        try:
            await self.bot.wait_for("message", check=confirm, timeout=30)
        except TimeoutError:
            return await ctx.send("Cancelled: confirmation timed out.")

        deleted_channels = 0
        deleted_roles = 0
        failures = []

        for keeper, duplicate in duplicate_roles:
            try:
                # Add members to the kept role before deleting the duplicate.
                for member in list(duplicate.members):
                    await member.add_roles(keeper, reason="!fixissue duplicate-role cleanup")
                await duplicate.delete(reason="!fixissue duplicate-role cleanup")
                deleted_roles += 1
            except (discord.Forbidden, discord.HTTPException) as exc:
                failures.append(f"role @{duplicate.name}: {exc.__class__.__name__}")

        for keeper, duplicate in duplicate_channels:
            try:
                await duplicate.delete(reason="!fixissue duplicate-channel cleanup")
                deleted_channels += 1
            except (discord.Forbidden, discord.HTTPException) as exc:
                failures.append(f"channel #{duplicate.name}: {exc.__class__.__name__}")

        result = (f"Cleanup complete: deleted {deleted_roles} duplicate role(s) and "
                  f"{deleted_channels} duplicate channel(s).")
        if failures:
            result += "\nCould not remove: " + "; ".join(failures[:10])
        await ctx.send(result)

    @fixissue.error
    async def fixissue_error(self, ctx, error):
        if isinstance(error, commands.MissingPermissions):
            await ctx.reply("You need Administrator to run `!fixissue`.", mention_author=False)
        elif isinstance(error, commands.NoPrivateMessage):
            await ctx.reply("Run `!fixissue` in a server, not a DM.", mention_author=False)
        else:
            raise error


async def setup(bot):
    await bot.add_cog(FixIssue(bot))
