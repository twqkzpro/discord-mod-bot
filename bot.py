
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from datetime import timedelta
import sqlite3
import os

load_dotenv()

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

# DATABASE

db = sqlite3.connect("moderation.db")

db.execute("""
CREATE TABLE IF NOT EXISTS warnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    guild_id INTEGER,
    user_id INTEGER,
    moderator_id INTEGER,
    reason TEXT
)
""")

db.commit()


# EMBEDS

def embed(title, description):
    return discord.Embed(
        title=title,
        description=description,
        color=0x5865F2
    )


# ROLE PROTECTION

def can_moderate(interaction, member):
    if member.id == interaction.user.id:
        return False

    if member.id == interaction.guild.owner_id:
        return False

    if member.bot:
        return False

    if member.top_role >= interaction.guild.me.top_role:
        return False

    if interaction.user.id == interaction.guild.owner_id:
        return True

    return member.top_role < interaction.user.top_role


# STARTUP

@bot.event
async def on_ready():
    await bot.change_presence(
        activity=discord.Activity(
            type=discord.ActivityType.watching,
            name="Server Security | /help"
        )
    )

    print(f"Logged in as {bot.user}")


@bot.event
async def setup_hook():
    await bot.tree.sync()


# PING

@bot.tree.command(name="ping", description="Check bot latency")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=embed(
            "Bot Status",
            f"Latency: {round(bot.latency * 1000)}ms"
        )
    )


# KICK

@bot.tree.command(name="kick", description="Kick a member")
@app_commands.guild_only()
@app_commands.checks.has_permissions(kick_members=True)
async def kick(
    interaction: discord.Interaction,
    member: discord.Member,
    reason: str = "No reason provided"
):
    if not can_moderate(interaction, member):
        await interaction.response.send_message(
            "You cannot moderate this member.",
            ephemeral=True
        )
        return

    await member.kick(reason=reason)

    await interaction.response.send_message(
        embed=embed("Member Kicked", f"{member}\nReason: {reason}"),
        ephemeral=True
    )


# BAN

@bot.tree.command(name="ban", description="Ban a member")
@app_commands.guild_only()
@app_commands.checks.has_permissions(ban_members=True)
async def ban(
    interaction: discord.Interaction,
    member: discord.Member,
    reason: str = "No reason provided"
):
    if not can_moderate(interaction, member):
        await interaction.response.send_message(
            "You cannot moderate this member.",
            ephemeral=True
        )
        return

    await member.ban(reason=reason, delete_message_seconds=0)

    await interaction.response.send_message(
        embed=embed("Member Banned", f"{member}\nReason: {reason}"),
        ephemeral=True
    )


# TIMEOUT

@bot.tree.command(name="timeout", description="Timeout a member")
@app_commands.guild_only()
@app_commands.checks.has_permissions(moderate_members=True)
async def timeout(
    interaction: discord.Interaction,
    member: discord.Member,
    minutes: app_commands.Range[int, 1, 1440],
    reason: str = "No reason provided"
):
    if not can_moderate(interaction, member):
        await interaction.response.send_message(
            "You cannot moderate this member.",
            ephemeral=True
        )
        return

    await member.timeout(
        timedelta(minutes=minutes),
        reason=reason
    )

    await interaction.response.send_message(
        embed=embed(
            "Member Timed Out",
            f"{member}\nDuration: {minutes} minutes\nReason: {reason}"
        ),
        ephemeral=True
    )


# WARN

@bot.tree.command(name="warn", description="Warn a member")
@app_commands.guild_only()
@app_commands.checks.has_permissions(moderate_members=True)
async def warn(
    interaction: discord.Interaction,
    member: discord.Member,
    reason: str
):
    if not can_moderate(interaction, member):
        await interaction.response.send_message(
            "You cannot moderate this member.",
            ephemeral=True
        )
        return

    db.execute(
        "INSERT INTO warnings "
        "(guild_id, user_id, moderator_id, reason) "
        "VALUES (?, ?, ?, ?)",
        (
            interaction.guild.id,
            member.id,
            interaction.user.id,
            reason
        )
    )

    db.commit()

    await interaction.response.send_message(
        embed=embed(
            "Warning Recorded",
            f"{member}\nReason: {reason}"
        ),
        ephemeral=True
    )


# WARNING HISTORY

@bot.tree.command(name="warnings", description="View member warnings")
@app_commands.guild_only()
@app_commands.checks.has_permissions(moderate_members=True)
async def warnings(
    interaction: discord.Interaction,
    member: discord.Member
):
    rows = db.execute(
        "SELECT id, reason FROM warnings "
        "WHERE guild_id = ? AND user_id = ? "
        "ORDER BY id DESC LIMIT 10",
        (interaction.guild.id, member.id)
    ).fetchall()

    description = "\n".join(
        f"#{row[0]} — {row[1][:250]}" for row in rows
    )

    await interaction.response.send_message(
        embed=embed(
            f"Warnings for {member}",
            description or "No warnings found."
        ),
        ephemeral=True
    )


# USER INFO

@bot.tree.command(name="userinfo", description="View member information")
@app_commands.guild_only()
async def userinfo(
    interaction: discord.Interaction,
    member: discord.Member
):
    result = embed(
        "User Information",
        f"Username: {member}\n"
        f"User ID: {member.id}\n"
        f"Created: {member.created_at:%Y-%m-%d}"
    )

    result.set_thumbnail(url=member.display_avatar.url)

    await interaction.response.send_message(
        embed=result,
        ephemeral=True
    )


# SERVER INFO

@bot.tree.command(name="serverinfo", description="View server information")
@app_commands.guild_only()
async def serverinfo(interaction: discord.Interaction):
    guild = interaction.guild

    await interaction.response.send_message(
        embed=embed(
            "Server Information",
            f"Name: {guild.name}\n"
            f"Members: {guild.member_count}\n"
            f"Created: {guild.created_at:%Y-%m-%d}"
        ),
        ephemeral=True
    )


# HELP

@bot.tree.command(name="help", description="View available commands")
async def help_command(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=embed(
            "Moderation Commands",
            "/ping — Check latency\n"
            "/kick — Kick a member\n"
            "/ban — Ban a member\n"
            "/timeout — Timeout a member\n"
            "/warn — Record a warning\n"
            "/warnings — View warnings\n"
            "/userinfo — View user information\n"
            "/serverinfo — View server information\n"
            "/help — Show commands"
        ),
        ephemeral=True
    )


# ERROR HANDLER

@bot.tree.error
async def on_command_error(interaction, error):
    if isinstance(error, app_commands.MissingPermissions):
        message = "You do not have permission."
    else:
        message = "Command failed. Check bot permissions."
        print(error)

    if interaction.response.is_done():
        await interaction.followup.send(
            message, ephemeral=True
        )
    else:
        await interaction.response.send_message(
            message, ephemeral=True
        )


# RUN BOT

token = os.getenv("DISCORD_TOKEN")

if not token:
    print("Missing Discord bot token in .env")
else:
    bot.run(token)

