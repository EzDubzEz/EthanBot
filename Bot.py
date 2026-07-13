import discord
from discord.ext import commands, tasks
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
import os
import RiotAPI

APP_ID = os.getenv("APP_ID")
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
PUBLIC_KEY = os.getenv("PUBLIC_KEY")
DEBUG_MODE = os.getenv("DEBUG_MODE") == "True"

def debugPrint(text):
    if DEBUG_MODE:
        print(text)

ACCOUNT_FILE = Path("accounts.json")
PERSISTENCE_FILE = Path("persistence.json")

def save_accounts(accounts):
    with open(ACCOUNT_FILE, "w") as file:
        json.dump(list(accounts), file, indent=4)

def load_accounts():
    if ACCOUNT_FILE.exists():
        with open(ACCOUNT_FILE, "r") as file:
            data = json.load(file)
            return set(tuple(entry) for entry in data)
    return set()

def save_persistence(persistence):
    with open(PERSISTENCE_FILE, "w") as file:
        json.dump(persistence, file, indent=4)

def load_persistence():
    if PERSISTENCE_FILE.exists():
        with open(PERSISTENCE_FILE, "r") as file:
            return json.load(file)


accounts = load_accounts()
persistence = load_persistence()

# lastSoloMatch, lastFlexMatch, lastFivesMatch, lastSoloRank, lastFlexRank, lastFivesMatch, dailySoloRank, dailySoloWL, dailyFlexRank, dailyFlexWL, dailyFivesWL, dailyFivesRank, soloStreak
tempAccountData = {}
startingDay = datetime.now(ZoneInfo("America/New_York"))
debugPrint(f"Starting Day is: {startingDay}")

def initAccountData(puuid):
    soloMatch = RiotAPI.getLatestEntry(puuid, 420)
    flexMatch = RiotAPI.getLatestEntry(puuid, 440)
    fivesMatch = RiotAPI.getLatestEntry(puuid, 710)
    soloRank = RiotAPI.getRank(puuid, "RANKED_SOLO_5x5")
    flexRank = RiotAPI.getRank(puuid, "RANKED_FLEX_SR")
    fivesRank = RiotAPI.getRank(puuid, "RANKED_PREMADE_5x5")
    tempAccountData[puuid] = {"lastSoloMatch": soloMatch, "lastFlexMatch": flexMatch, "lastFivesMatch": fivesMatch, "lastSoloRank": soloRank,
        "lastFlexRank": flexRank, "lastFivesRank": fivesRank, "dailySoloRank": soloRank, "dailySoloWL": [0,0], "dailyFlexRank": flexRank, "dailyFlexWL": [0,0],
        "dailyFivesRank": fivesRank, "dailyFivesWL": [0,0], "soloStreak": 0}

for account in accounts:
    initAccountData(RiotAPI.getAccount(account[0], account[1])["puuid"])

intents = discord.Intents.none()
intents.guilds = True
intents.messages = True

bot = commands.Bot(command_prefix=commands.when_mentioned, intents=intents)


@bot.event
async def on_ready():
    debugPrint(f"Logged in as {bot.user} (ID: {bot.user.id})")
    try:
        synced = await bot.tree.sync()
        debugPrint(f"Synced {len(synced)} slash commands")
    except Exception as e:
        debugPrint(f"Failed to sync commands: {e}")
    try:
        my_repeating_task.start()
        debugPrint(f"Starting repeating tracker")
    except Exception as e:
        debugPrint(f"Failed to start loop: {e}")

@bot.tree.command(name="addaccount", description="Add an account with ign, tagline, and region.")
@discord.app_commands.choices(region=[
    discord.app_commands.Choice(name="NA", value="NA"),
    discord.app_commands.Choice(name="KR", value="KR"),
    discord.app_commands.Choice(name="EUW", value="EUW"),
    discord.app_commands.Choice(name="EUNE", value="EUNE"),
    discord.app_commands.Choice(name="OCE", value="OCE"),
    discord.app_commands.Choice(name="RU", value="RU"),
    discord.app_commands.Choice(name="LAN", value="LAN"),
    discord.app_commands.Choice(name="LAS", value="LAS")
])
async def add_account(interaction: discord.Interaction, ign: str, tagline: str, region: str):
    debugPrint(f"Attempting to add account with ign: {ign}, tagline: {tagline}, region: {region}")
    combo = (ign, tagline, region, RiotAPI.getAccount(ign, tagline)["puuid"])
    if combo not in accounts:
        accounts.add(combo)
        save_accounts(accounts)
        initAccountData(combo[3])
        await interaction.response.send_message(f"Added account: **{ign}#{tagline}** in **{region}**")
        debugPrint("Account successfully added\n")
    else:
        await interaction.response.send_message(f"Account: **{ign}#{tagline}** already tracked")
        debugPrint("Account already being tracked\n")


@bot.tree.command(name="removeaccount", description="Add an account with ign, tagline, and region.")
@discord.app_commands.choices(region=[
    discord.app_commands.Choice(name="NA", value="NA"),
    discord.app_commands.Choice(name="KR", value="KR"),
    discord.app_commands.Choice(name="EUW", value="EUW"),
    discord.app_commands.Choice(name="EUNE", value="EUNE"),
    discord.app_commands.Choice(name="OCE", value="OCE"),
    discord.app_commands.Choice(name="RU", value="RU"),
    discord.app_commands.Choice(name="LAN", value="LAN"),
    discord.app_commands.Choice(name="LAS", value="LAS")
])
async def remove_account(interaction: discord.Interaction, ign: str, tagline: str, region: str):
    debugPrint(f"Attempting to remove account with ign: {ign}, tagline: {tagline}, region: {region}")
    combo = (ign, tagline, region, RiotAPI.getAccount(ign, tagline)["puuid"])
    if combo in accounts:
        accounts.remove(combo)
        save_accounts(accounts)
        await interaction.response.send_message(f"Removed account: **{ign}#{tagline}** in **{region}**")
        debugPrint("Account successfully removed\n")
    else:
        await interaction.response.send_message(f"Account: **{ign}#{tagline}** was not being tracked")
        debugPrint("Account wasn't being tracked\n")


@bot.tree.command(name="listaccounts", description="Show all tracked accounts.")
async def list_accounts(interaction: discord.Interaction):
    debugPrint("Attempting to list accounts")
    message = ""
    accountList = list(accounts)
    accountList.sort()
    for i, account in enumerate(accountList, 1):
        if i != 1:
            message += "\n"
        message += f"**{i}.** {account[0]}#{account[1]} ({account[2]})"
    embed = discord.Embed(
        title="Currently Tracked Accounts",
        color=discord.Color.teal(),
        description=message
    )
    await interaction.response.send_message(embed=embed)
    debugPrint("Accounts successfully listed\n")


@bot.tree.command(name="setflexqueue", description="Enable/Disable flex queue tracking.")
async def set_flex_queue(interaction: discord.Interaction, truefalse: bool):
    debugPrint(f"Attempting to set flex queue to: {truefalse}")
    persistence["flex"] = truefalse
    save_persistence(persistence)
    if truefalse:
        await interaction.response.send_message("Flex queue enabled")
        debugPrint("Flex queue enabled")
    else:
        await interaction.response.send_message("Flex queue disabled")
        debugPrint("Flex queue disabled")


def ordinal(n):
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"

@bot.tree.command(name="leaderboard", description="Shows leaderboard of currently tracked accounts")
async def leaderboard(interaction: discord.Interaction):
    debugPrint("Attempting to show leaderboard")
    await interaction.response.defer()
    embed = discord.Embed(
        title="Leaderboard",
        color=discord.Color.gold()
    )
    ranks = []
    for account in accounts:
        rank = RiotAPI.getRank(account[3], "RANKED_SOLO_5x5")
        ranks.append((lpMath(("IRON","IV",0), rank), rank, account))
    ranks.sort(reverse=True)
    for i, rankThing in enumerate(ranks, 1):
        embed.add_field(name=f"{ordinal(i)}:", value=f"{rankThing[2][0]}#{rankThing[2][1]} ({displayRank(rankThing[1])})", inline=False)
    await interaction.followup.send(embed=embed)
    debugPrint("Leaderboard successfully sent\n")


@bot.tree.command(name="initialize", description="Sets the channel to provide status updates.")
async def initialize(interaction: discord.Interaction):
    debugPrint("Attempting to initalize to channel")
    persistence["channelId"] = interaction.channel_id
    save_persistence(persistence)
    await interaction.response.send_message(f"Initialized Ethan for channel: **{interaction.channel}**")
    debugPrint("Successfully initalized\n")


@bot.tree.command(name="help", description="Displays list of commands.")
async def help(interaction: discord.Interaction):
    debugPrint("Attempting to list commands")
    message = "/addaccount [ign] [tagline] [region]\n" \
                     "/removeaccount [ign] [tagline] [region]\n" \
                     "/listaccounts\n" \
                     "/initialize\n" \
                     "/leaderboard\n" \
                     "/setflexqueue\n" \
                     "/help"

    embed = discord.Embed(
        title="Commands",
        color=discord.Color.dark_gray(),
        description=message
    )
    await interaction.response.send_message(embed=embed)
    debugPrint("Successfully sent command list\n")

def lpMath(rankOne, rankTwo):
    if rankOne == None or rankTwo == None:
        return 0
    metalToNumber = {"IRON": 0, "BRONZE": 400, "SILVER": 800, "GOLD": 1200, "PLATINUM": 1600, "EMERALD": 2000, "DIAMOND": 2400, "MASTER": 2500, "GRANDMASTER": 2500, "CHALLENGER": 2500}
    numberToNumber = {"IV": 0, "III": 100, "II": 200, "I": 300}
    return (metalToNumber[rankTwo[0]] + numberToNumber[rankTwo[1]] + rankTwo[2]) - (metalToNumber[rankOne[0]] + numberToNumber[rankOne[1]] + rankOne[2])

def displayRank(rank):
    if rank == None:
        return "UNRANKED"
    rankNum = "" if rank[0] in ["MASTER", "GRANDMASTER", "CHALLENGER"] else " " + rank[1]
    return f"{rank[0]+rankNum} {rank[2]} LP"

def champName(champ):
    match champ:
        case "AurelionSol":
            return "Aurelion Sol"
        case "BelVeth":
            return "Bel'Veth"
        case "ChoGath":
            return "Cho'Gath"
        case "DrMundo":
            return "Dr. Mundo"
        case "JarvanIV":
            return "Jarvan IV"
        case "KSante":
            return "K'Sante"
        case "KaiSa":
            return "Kai'Sa"
        case "KhaZix":
            return "Kha'Zix"
        case "KogMaw":
            return "Kog'Maw"
        case "LeeSin":
            return "Lee Sin"
        case "MasterYi":
            return "Master Yi"
        case "MissFortune":
            return "Miss Fortune"
        case "MonkeyKing":
            return "Wukong"
        case "Nunu":
            return "Nunu & Willump"
        case "RekSai":
            return "Rek'Sai"
        case "Renata":
            return "Renata Glasc"
        case "TahmKench":
            return "Tahm Kench"
        case "TwistedFate":
            return "Twisted Fate"
        case "VelKoz":
            return "Vel'Koz"
        case "XinZhao":
            return "Xin Zhao"
        case _:
            return champ

async def foundMatch(puuid, matchId, type, channel):
    match = RiotAPI.getMatch(matchId)
    debugPrint(f"Match found with id: {matchId} for player: {puuid}")
    participant = match["info"]["participants"][match["metadata"]["participants"].index(puuid)]

    patch = ".".join(match["info"]["gameVersion"].split(".")[0:2]) + ".1"
    kills = participant["kills"]
    deaths = participant["deaths"]
    assists = participant["assists"]
    champ = participant["championName"]
    ign = participant["riotIdGameName"]
    tag = participant["riotIdTagline"]
    icon = participant["profileIcon"]
    win = participant["win"]
    position = participant["teamPosition"]
    position = "SUPPORT" if position == "UTILITY" else position
    creeps = participant["neutralMinionsKilled"] + participant["totalMinionsKilled"]
    duration = match["info"]["gameDuration"]
    minutes = duration / 60
    earlyFF = participant["gameEndedInEarlySurrender"]

    teamId = participant["teamId"]
    teamKills = 0
    if teamId == 100:
        for p in  match["info"]["participants"][:5]:
            teamKills += p["kills"]
    else:
        for p in  match["info"]["participants"][5:]:
            teamKills += p["kills"]

    wl = "won" if win else "lost"
    debugPrint(f"Match Info: patch: {patch}, kills: {kills}, deaths: {deaths}, assists: {assists}, champ: {champ}, ign: {ign}, tag: {tag}, icon: {icon}, win: {win}, position: {position}, creeps: {creeps}, duration: {duration}, minutes: {minutes}, teamkills: {teamKills}, earlyFF: {earlyFF}")
    streaking = False
    if type == "solo":
        tempAccountData[puuid]["lastSoloMatch"] = matchId
        newRank = RiotAPI.getRank(puuid, "RANKED_SOLO_5x5")
        lpdiff = lpMath(tempAccountData[puuid]["lastSoloRank"], newRank)
        if tempAccountData[puuid]["lastSoloRank"] != None and ((tempAccountData[puuid]["lastSoloRank"][0] != newRank[0]) or (tempAccountData[puuid]["lastSoloRank"][0] != newRank[0])):
            if lpdiff > 0 :
                wl = "**promoted** and " + wl
            else:
                wl = "**demoted** and " + wl
        tempAccountData[puuid]["lastSoloRank"] = newRank
        if not earlyFF:
            if win:
                tempAccountData[puuid]["dailySoloWL"][0] += 1
                tempAccountData[puuid]["soloStreak"] = max(1, tempAccountData[puuid]["soloStreak"]+1)
            else:
                tempAccountData[puuid]["dailySoloWL"][1] += 1
                tempAccountData[puuid]["soloStreak"] = min(-1, tempAccountData[puuid]["soloStreak"]-1)
            if abs(tempAccountData[puuid]["soloStreak"]) % 5 == 0:
                        streaking = True
        message = f"{ign} just {wl} {abs(lpdiff)} LP! ({displayRank(newRank)})"
    elif type == "flex":
        tempAccountData[puuid]["lastFlexMatch"] = matchId
        newRank = RiotAPI.getRank(puuid, "RANKED_FLEX_SR")
        lpdiff = lpMath(tempAccountData[puuid]["lastFlexRank"], newRank)
        if tempAccountData[puuid]["lastFlexRank"] != None and ((tempAccountData[puuid]["lastFlexRank"][0] != newRank[0]) or (tempAccountData[puuid]["lastFlexRank"][0] != newRank[0])):
            if lpdiff > 0 :
                wl = "**promoted** and " + wl
            else:
                wl = "**demoted** and " + wl
        tempAccountData[puuid]["lastFlexRank"] = newRank
        if not earlyFF:
            if win:
                tempAccountData[puuid]["dailyFlexWL"][0] += 1
            else:
                tempAccountData[puuid]["dailyFlexWL"][1] += 1
        message = f"{ign} just {wl} {abs(lpdiff)} LP! ({displayRank(newRank)})"
    elif type == "fives":
        tempAccountData[puuid]["lastFivesMatch"] = matchId
        newRank = RiotAPI.getRank(puuid, "RANKED_PREMADE_5x5")
        lpdiff = lpMath(tempAccountData[puuid]["lastFivesRank"], newRank)
        if tempAccountData[puuid]["lastFivesRank"] != None and ((tempAccountData[puuid]["lastFivesRank"][0] != newRank[0]) or (tempAccountData[puuid]["lastFivesRank"][0] != newRank[0])):
            if lpdiff > 0 :
                wl = "**promoted** and " + wl
            else:
                wl = "**demoted** and " + wl
        tempAccountData[puuid]["lastFivesRank"] = newRank
        if not earlyFF:
            if win:
                tempAccountData[puuid]["dailyFivesWL"][0] += 1
            else:
                tempAccountData[puuid]["dailyFivesWL"][1] += 1
        message = f"{ign} just {wl} {abs(lpdiff)} LP! ({displayRank(newRank)})"

    if (type == "solo" or persistence["flex"]) and not earlyFF:
        debugPrint("Attempting to send game message")
        embed = discord.Embed(
            title="Victory" if win else "Defeat",
            url=f"https://www.leagueofgraphs.com/match/na/{matchId[4:]}",
            description=message,
            color=discord.Color.from_rgb(106, 212, 78) if win else discord.Color.red()
        )
        embed.set_author(name=f"{ign}#{tag}", icon_url=f"https://ddragon.leagueoflegends.com/cdn/{patch}/img/profileicon/{icon}.png", url=f"https://op.gg/lol/summoners/na/{str(ign).replace(' ', '%20')}-{tag}")
        embed.set_thumbnail(url=f"https://ddragon.leagueoflegends.com/cdn/{patch}/img/champion/{champ}.png")

        embed.add_field(name="Champion", value=f"{champName(champ)}", inline=True)
        embed.add_field(name="Role", value=position.capitalize(), inline=True)
        embed.add_field(name="Queue", value="Solo/Duo" if type == "solo" else "Flex" if type == "flex" else "Fives" if type == "fives" else "", inline=True)

        embed.add_field(name="Score", value=f"{kills}/{deaths}/{assists}", inline=True)
        embed.add_field(name="CS/Min", value=f"{round(creeps / minutes, 1)}", inline=True)
        embed.add_field(name="KP", value=f"{round(((kills + assists) / teamKills) * 100, 1)}%", inline=True)

        embed.set_footer(text=f"⏱️{int(duration / 60):02}:{duration % 60:02} · Patch {patch[:-2]}")
        await channel.send(embed=embed)
        debugPrint("Game message sent!")
        if streaking:
            if tempAccountData[puuid]["soloStreak"] > 0:
                debugPrint(f"Attempting to win streak post for player: {puuid} with streak: {tempAccountData[puuid]['soloStreak']}")
                embed = discord.Embed(
                    title=f"{ign} has reached a win streak of {tempAccountData[puuid]['soloStreak']}",
                    description="The Rift isn’t ready. Keep it going!",
                    color=discord.Color.from_rgb(106, 212, 78)
                )
                embed.set_author(name=f"{ign}#{tag}", icon_url=f"https://ddragon.leagueoflegends.com/cdn/{patch}/img/profileicon/{icon}.png", url=f"https://op.gg/lol/summoners/na/{str(ign).replace(' ', '%20')}-{tag}")
                embed.set_thumbnail(url=f"https://ddragon.leagueoflegends.com/cdn/{patch}/img/profileicon/6609.png")

                await channel.send(embed=embed)
                pass
            else:
                debugPrint(f"Attempting to loss streak post for player: {puuid} with streak: {tempAccountData[puuid]['soloStreak']}")
                embed = discord.Embed(
                    title=f"{ign} has reached a loss streak of {abs(tempAccountData[puuid]['soloStreak'])}",
                    description="Legends fall. Kings crumble. You? You walked up like a boss and respawned like a minion.",
                    color=discord.Color.red()
                )
                embed.set_author(name=f"{ign}#{tag}", icon_url=f"https://ddragon.leagueoflegends.com/cdn/{patch}/img/profileicon/{icon}.png", url=f"https://op.gg/lol/summoners/na/{str(ign).replace(' ', '%20')}-{tag}")
                embed.set_thumbnail(url=f"https://ddragon.leagueoflegends.com/cdn/{patch}/img/profileicon/6611.png")

                await channel.send(embed=embed)


@tasks.loop(minutes=2)
async def my_repeating_task():
    try:
        debugPrint("Starting looping task")
        global startingDay
        if persistence["channelId"]: # If initialized
            channel = bot.get_channel(persistence["channelId"])
            if channel:
                for account in accounts:
                    puuid = account[3]
                    match  = RiotAPI.getLatestEntry(puuid, 420)
                    if match != tempAccountData[puuid]["lastSoloMatch"]:
                        await foundMatch(puuid, match, "solo", channel)
                    match  = RiotAPI.getLatestEntry(puuid, 440)
                    if match !=tempAccountData[puuid]["lastFlexMatch"]:
                        await foundMatch(puuid, match, "flex", channel)
                    match  = RiotAPI.getLatestEntry(puuid, 710)
                    if match !=tempAccountData[puuid]["lastFivesMatch"]:
                        await foundMatch(puuid, match, "fives", channel)
                
                time = datetime.now(ZoneInfo("America/New_York"))
                
                if time.hour >= 4 and time.date() != startingDay.date():
                    debugPrint("Starting 24 Hour LP Update")
                    solos = []
                    for account in accounts:
                        puuid = account[3]
                        newRank = RiotAPI.getRank(puuid, "RANKED_SOLO_5x5")
                        oldRank = tempAccountData[puuid]["dailySoloRank"]
                        lpDiff = lpMath(oldRank, newRank)
                        wl = tempAccountData[puuid]["dailySoloWL"]
                        if lpDiff != 0 or wl != [0,0]:
                            plusMinus = "+" if lpDiff >= 0 else "-"
                            one = f"{account[0]}#{account[1]}: {plusMinus}{abs(lpDiff)} LP"
                            two = f"{displayRank(oldRank)} -> {displayRank(newRank)} ({wl[0] + wl[1]} game(s): {wl[0]} win(s) / {wl[1]} loss(es))"
                            solos.append((one, two))
                        tempAccountData[puuid]["dailySoloRank"] = newRank
                        tempAccountData[puuid]["dailySoloWL"] = [0,0]
                    if len(solos):
                        debugPrint("Attempting to list solo diffs")
                        embed = discord.Embed(
                            title="Ranked Solo/Duo Daily Summary",
                            color=discord.Color.blue()
                        )
                        for a,b in solos:
                            embed.add_field(name=a, value=b, inline=False)
                        await channel.send(embed=embed)
                        debugPrint("Successfully listed solo diffs")
                    flexes = []
                    for account in accounts:
                        puuid = account[3]
                        newRank = RiotAPI.getRank(puuid, "RANKED_FLEX_SR")
                        oldRank = tempAccountData[puuid]["dailyFlexRank"]
                        lpDiff = lpMath(oldRank, newRank)
                        wl = tempAccountData[puuid]["dailyFlexWL"]
                        if lpDiff != 0 or wl != [0,0]:
                            plusMinus = "+" if lpDiff >= 0 else "-"
                            one = f"{account[0]}#{account[1]}: {plusMinus}{abs(lpDiff)} LP"
                            two = f"{displayRank(oldRank)} -> {displayRank(newRank)} ({wl[0] + wl[1]} game(s): {wl[0]} win(s) / {wl[1]} loss(es))"
                            flexes.append((one, two))
                        tempAccountData[puuid]["dailyFlexRank"] = newRank
                        tempAccountData[puuid]["dailyFlexWL"] = [0,0]
                    if len(flexes) and persistence["flex"]:
                        debugPrint("Attempting to list flex diffs")
                        embed = discord.Embed(
                            title="Ranked Flex Daily Summary",
                            color=discord.Color.blue()
                        )
                        for a,b in flexes:
                            embed.add_field(name=a, value=b, inline=False)
                        await channel.send(embed=embed)
                        debugPrint("Successfully listed flex diffs")
                    fiveses = []
                    for account in accounts:
                        puuid = account[3]
                        newRank = RiotAPI.getRank(puuid, "RANKED_PREMADE_5x5")
                        oldRank = tempAccountData[puuid]["dailyFivesRank"]
                        lpDiff = lpMath(oldRank, newRank)
                        wl = tempAccountData[puuid]["dailyFivesWL"]
                        if lpDiff != 0 or wl != [0,0]:
                            plusMinus = "+" if lpDiff >= 0 else "-"
                            one = f"{account[0]}#{account[1]}: {plusMinus}{abs(lpDiff)} LP"
                            two = f"{displayRank(oldRank)} -> {displayRank(newRank)} ({wl[0] + wl[1]} game(s): {wl[0]} win(s) / {wl[1]} loss(es))"
                            fiveses.append((one, two))
                        tempAccountData[puuid]["dailyFivesRank"] = newRank
                        tempAccountData[puuid]["dailyFivesWL"] = [0,0]
                    if len(fiveses) and persistence["flex"]:
                        debugPrint("Attempting to list fives diffs")
                        embed = discord.Embed(
                            title="Ranked Fives Daily Summary",
                            color=discord.Color.blue()
                        )
                        for a,b in fiveses:
                            embed.add_field(name=a, value=b, inline=False)
                        await channel.send(embed=embed)
                        debugPrint("Successfully listed flex diffs")
                    startingDay = time
        debugPrint("Successfully ended loop task")
    except Exception as e:
        debugPrint("FOUND LOOP EXCEPTION OCCURED!!!")


bot.run(DISCORD_TOKEN)
