import os
import discord
from dotenv import dotenv_values
import asyncio

env_dict = dotenv_values('config/.env')
TOKEN = env_dict.get("DISCORD_BOT_TOKEN")
GUILD_ID = env_dict.get("GUILD_ID")
CHANNEL_ID = env_dict.get("CHANNEL_ID")

class CheckClient(discord.Client):
    async def on_ready(self):
        print(f"Bot logged in as {self.user}")
        if not GUILD_ID:
            print("GUILD_ID not set")
            await self.close()
            return
            
        guild = self.get_guild(int(GUILD_ID))
        if not guild:
            print(f"Bot cannot access Guild {GUILD_ID} (Not invited or wrong ID)")
        else:
            print(f"Bot has access to Guild: {guild.name}")
            channel = guild.get_channel(int(CHANNEL_ID))
            if not channel:
                print(f"Bot cannot find Channel {CHANNEL_ID} in guild.")
            else:
                perms = channel.permissions_for(guild.me)
                print(f"View Channel: {perms.read_messages}")
                print(f"Send Messages: {perms.send_messages}")
                print(f"Embed Links: {perms.embed_links}")
                
        await self.close()

if TOKEN:
    intents = discord.Intents.default()
    client = CheckClient(intents=intents)
    client.run(TOKEN)
else:
    print("NO TOKEN")
