import asyncio
import os

import discord

from spicetify import SpotifyServer, TrackInfo
from spicetify.exceptions import NotConnectedError
# nicht vergessen umstellen auf wss://luckyspanel.de/spotifyws
# 
API_KEY = "spicetify-API"
DISCORD_BOT_TOKEN = "Discord-Bot Token"
NOTIFY_CHANNEL_ID = ...

intents = discord.Intents.default()
bot = discord.Bot(intents=intents, default_command_integration_types={
        discord.IntegrationType.guild_install,
        discord.IntegrationType.user_install
    })


spotify_server: SpotifyServer | None = None


def require_connection() -> SpotifyServer:
    if spotify_server is None or spotify_server.websocket is None:
        raise NotConnectedError("Spicetify isn't connected right now.")
    return spotify_server


# --- Slash commands ---------------------------------------------------------

@bot.slash_command(name="play", description="Startet die Musik")
async def play_cmd(ctx: discord.ApplicationContext, url: str = None):
    if url is not None:
        await require_connection().play_url(url)
    await require_connection().play()
    track = await require_connection().get_current_track()
    await ctx.respond(f"Spielt {track.title} von {track.artists[0].name}")


@bot.slash_command(name="pause", description="Pausiert die Musik")
async def pause_cmd(ctx: discord.ApplicationContext):
    await require_connection().pause()
    await ctx.respond("Musik pausiert")


@bot.slash_command(name="skip", description="Skipt den Song")
async def skip_cmd(ctx: discord.ApplicationContext):
    await require_connection().next_song()
    await ctx.respond("Skip.")


@bot.slash_command(name="volume", description="Setzt die Lautstärke (0-100)")
async def volume_cmd(
    ctx: discord.ApplicationContext,
    prozent: discord.Option(int, "Volume prozent, 0-100"),
):
    prozent = max(0, min(100, prozent))
    await require_connection().set_volume(prozent=prozent)
    await ctx.respond(f"🔊 Lautstärke ist nun auf {prozent}%.")


@bot.slash_command(name="nowplaying", description="Zeigt das aktuelle Lied an")
async def nowplaying_cmd(ctx: discord.ApplicationContext):
    track = await require_connection().get_player_state()
    print(track)
    
    
    if track is None:
        await ctx.respond("Es läuft gerade keine Musik.")
        return
    # PlayerState(event=GetPlayerState, is_playing=True, is_hearted=False, track=Crosses by José González from the album 'Veneer')
    Dauer = track.track.duration_ms / 60000
    embed = discord.Embed(description=f"*[{track.track.title}]({track.track.url})* von *{track.track.artists[0].name}*",)
    embed.add_field(name="Album", value=track.track.album.name, inline=False)
    embed.add_field(name="Dauer in Minuten", value=Dauer, inline=False)
    embed.add_field(name="Popularity", value=track.track.popularity, inline=False)
    embed.add_field(name="Lyrics?", value="Ja" if track.track.has_lyrics else "Nein", inline=False)
    embed.add_field(name="Lieblingssong?", value="Ja" if track.is_hearted else "Nein", inline=False)
    embed.set_thumbnail(url=track.track.image_url)
    embed.add_field(name="Status", value="pausiert" if track.is_playing == False else "spielt")
    if track.is_playing == False:
        color=discord.Color.red(),
    else:
        color=discord.Color.green(),
    await ctx.respond(embed=embed)


@bot.slash_command(name="ping", description="Zeigt die Latenz an")
async def ping_cmd(ctx: discord.ApplicationContext):
    latency = await require_connection().ping()
    await ctx.respond(f"⚡ Latency: {latency:.2f} ms")


@bot.event
async def on_application_command_error(ctx: discord.ApplicationContext, error: discord.DiscordException):
    if isinstance(error, NotConnectedError) or isinstance(getattr(error, "original", None), NotConnectedError):
        await ctx.respond(
            "⚠️ Spicetify ist nicht verbunden, Stelle sicher das du Spotify geöffnet hast.",
            ephemeral=True,
        )
        return
    raise error


# --- Wiring the Spotify server + bot together --------------------------------

async def run_spotify_server() -> None:
    global spotify_server

    # host="0.0.0.0" so it's reachable from your PC over the internet, not just
    # localhost. See the official VPS Deployment Guide for TLS via nginx:
    # https://spicetify-websocket.readthedocs.io/en/latest/guides/vps_deployment.html
    async with SpotifyServer(host="0.0.0.0", port=27001, api_key=API_KEY) as server: # Port ist hier bspw. der Allocation
        spotify_server = server
        print("Waiting for Spicetify client to connect...")

        @server.on_song_changed
        def on_song(track: TrackInfo):
            print(f"🎵 Now playing: {track.title}")
            if NOTIFY_CHANNEL_ID is None:
                return
            channel = bot.get_channel(NOTIFY_CHANNEL_ID)
            if channel is not None:
                artists = ", ".join(a.name for a in track.artists)
                asyncio.create_task(channel.send(f"🎵 Now playing: **{track.title}** — {artists}"))

        await server.wait_for_connection()
        print("Spicetify client verbunden!")

        await asyncio.Event().wait()  # keep the server running forever


@bot.event
async def on_ready():
    print(f"Discord bot logged in as {bot.user}")


async def main() -> None:
    async with asyncio.TaskGroup() as tg:
        tg.create_task(run_spotify_server())
        tg.create_task(bot.start(DISCORD_BOT_TOKEN))


if __name__ == "__main__":
    asyncio.run(main())








