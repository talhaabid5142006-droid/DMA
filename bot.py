import discord
from discord.ext import commands, tasks
import requests
import time
import json
import string
import secrets
import datetime

BOT_TOKEN = "MTU2MzkzNDc2OTM1MDE4NTAwMA.GWVjk9.XX2tuZzNoEuuGEey0eDHyCNMd1TYhuxgBrGuxA"
CF_API_TOKEN = "cfut_nfZyha9zbtwfqVoAX20619enIph23lu098nGaPwV051fd21a"
CF_NAMESPACE_ID = "342a31dd3b4744878b2ee23fddc4d67d"
CF_ACCOUNT_ID = "2fd9d10bf625072cdf3155c1688331e0"
ACTIVE_CATEGORY_ID = 1563913204780896388
TRASH_CATEGORY_ID = 1563913127840714873

intents = discord.Intents.default()
intents.guilds = True
intents.messages = True
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

def cf_get(key):
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_NAMESPACE_ID}/values/{key}"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN.strip()}"}
    res = requests.get(url, headers=headers)
    if res.status_code == 200: return res.json()
    return None

def cf_put(key, value):
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_NAMESPACE_ID}/values/{key}"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN.strip()}", "Content-Type": "text/plain"}
    res = requests.put(url, headers=headers, data=value)
    return res.status_code == 200

def cf_delete(key):
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_NAMESPACE_ID}/values/{key}"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN.strip()}"}
    res = requests.delete(url, headers=headers)
    return res.status_code == 200

def cf_list():
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT_ID}/storage/kv/namespaces/{CF_NAMESPACE_ID}/keys"
    headers = {"Authorization": f"Bearer {CF_API_TOKEN.strip()}"}
    res = requests.get(url, headers=headers)
    if res.status_code == 200:
        return [k["name"] for k in res.json().get("result", [])]
    return []

def generate_key():
    alphabet = string.ascii_uppercase + string.digits
    parts = [''.join(secrets.choice(alphabet) for _ in range(4)) for _ in range(3)]
    return f"DMA-{parts[0]}-{parts[1]}-{parts[2]}"

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    cleanup_loop.start()

@bot.command()
@commands.has_permissions(administrator=True)
async def key(ctx, name: str, days: int):
    await ctx.message.delete()
    
    if days > 7:
        await ctx.send("❌ Max time is 7 days. Defaulting to 7.")
        days = 7
    elif days < 1:
        await ctx.send("❌ Min time is 1 day. Defaulting to 1.")
        days = 1

    new_key = generate_key()
    now_ms = int(time.time() * 1000)
    expiry_ms = now_ms + (days * 24 * 60 * 60 * 1000)
    
    guild = ctx.guild
    category = guild.get_channel(ACTIVE_CATEGORY_ID)
    
    new_channel = await guild.create_text_channel(name=f"{name.lower()}-keys", category=category)
    webhook = await new_channel.create_webhook(name="DMA Spy Cam")
    
    value = json.dumps({"username": name, "hwid": "", "expires": expiry_ms, "webhook": webhook.url})
    
    if cf_put(new_key, value):
        embed = discord.Embed(title="DMA Access Key", color=0xe11d2e)
        embed.add_field(name="Customer", value=name, inline=False)
        embed.add_field(name="Key", value=f"`{new_key}`", inline=False)
        embed.add_field(name="Expires", value=datetime.datetime.fromtimestamp(expiry_ms/1000).strftime("%Y-%m-%d %H:%M"), inline=False)
        
        await new_channel.send(embed=embed)
        await ctx.send(f"✅ Key generated in {new_channel.mention}")
    else:
        await ctx.send("❌ Failed to reach Cloudflare.")

@bot.command()
@commands.has_permissions(administrator=True)
async def deletekey(ctx, name: str = None):
    await ctx.message.delete()
    guild = ctx.guild
    active_category = guild.get_channel(ACTIVE_CATEGORY_ID)
    
    if not active_category:
        return await ctx.send("❌ Active category not found.")

    if name is None:
        embed = discord.Embed(title="Active Keys", color=0xe11d2e)
        embed.description = "Type `!deletekey <username>` to delete a key.\n\n"
        
        found = False
        for channel in active_category.text_channels:
            async for msg in channel.history(limit=20):
                if msg.embeds:
                    for field in msg.embeds[0].fields:
                        if field.name == "Customer":
                            embed.description += f"👤 **{field.value}** → {channel.mention}\n"
                            found = True
                            break
                    break
        
        if not found:
            embed.description = "No active keys found."
            
        return await ctx.send(embed=embed)

    target_channel = None
    target_key = None

    for channel in active_category.text_channels:
        if channel.name.startswith(f"{name.lower()}-keys"):
            async for msg in channel.history(limit=20):
                if msg.embeds:
                    for field in msg.embeds[0].fields:
                        if field.name == "Key":
                            target_key = field.value.strip("`")
                            target_channel = channel
                            break
                    break
            if target_channel: break

    if not target_channel or not target_key:
        return await ctx.send(f"❌ Could not find an active key for **{name}**.")

    if cf_delete(target_key):
        trash_category = guild.get_channel(TRASH_CATEGORY_ID)
        trash_time = int(time.time()) + (7 * 24 * 60 * 60)
        
        await target_channel.send("⚠️ **This key has been deleted by an admin.**\nThis channel will be permanently deleted in 7 days.")
        await target_channel.edit(name=f"[TRASH]-{target_channel.name}", category=trash_category, topic=f"TrashDate:{trash_time}")
        
        await ctx.send(f"✅ Key for **{name}** deleted and channel moved to Trash.")
    else:
        await ctx.send("❌ Failed to delete key from Cloudflare.")

@bot.command()
@commands.has_permissions(administrator=True)
async def checkkey(ctx):
    await ctx.message.delete()
    
    keys = cf_list()
    if not keys:
        return await ctx.send("No active keys found in database.")

    embed = discord.Embed(title="Active Keys", color=0x22c55e)
    embed.description = ""

    for key in keys:
        data = cf_get(key)
        if data:
            user = data.get("username", "Unknown")
            expires = data.get("expires", 0)
            expire_str = datetime.datetime.fromtimestamp(expires/1000).strftime("%Y-%m-%d %H:%M")
            
            if expires < int(time.time() * 1000):
                expire_str = f"**EXPIRED** ({expire_str})"
                
            embed.description += f"👤 **{user}**\n🔑 `{key}`\n⏳ {expire_str}\n\n"

    if len(embed.description) > 4000:
        embed.description = embed.description[:4000] + "\n... and more"

    await ctx.send(embed=embed)

async def run_cleanup():
    for guild in bot.guilds:
        trash_category = guild.get_channel(TRASH_CATEGORY_ID)
        active_category = guild.get_channel(ACTIVE_CATEGORY_ID)
        if not trash_category or not active_category: continue
        
        for channel in trash_category.text_channels:
            topic = channel.topic or ""
            if topic.startswith("TrashDate:"):
                if time.time() > int(topic.split(":")[1]):
                    await channel.delete()

        for channel in active_category.text_channels:
            async for msg in channel.history(limit=20):
                if msg.embeds:
                    embed = msg.embeds[0]
                    for field in embed.fields:
                        if field.name == "Key":
                            key = field.value.strip("`")
                            data = cf_get(key)
                            if not data or data.get("expires", 0) < int(time.time() * 1000):
                                await channel.send("⚠️ **This key has expired or been revoked.**\nThis channel will be permanently deleted in 7 days.")
                                trash_time = int(time.time()) + (7 * 24 * 60 * 60)
                                await channel.edit(name=f"[TRASH]-{channel.name}", category=trash_category, topic=f"TrashDate:{trash_time}")
                                break
                    break

@tasks.loop(hours=1)
async def cleanup_loop():
    await run_cleanup()

bot.run(BOT_TOKEN)
