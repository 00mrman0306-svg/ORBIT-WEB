#@!/usr/bin/env python3
"""
ORBIT 2D - a top-down space survival adventure (pygame version of ORBIT 2.0).

Setup:   pip3 install pygame
Run:     python3 orbit_2d.py

Controls
  WASD / Arrows   fly your ship in space, walk on planets
  E               dock / land / launch / enter buildings / talk to people
  H / F / O       use Medkit / Fuel Cell / Oxygen Tank
  TAB (hold)      big map of the whole system
  M               admin panel (needs password)
  F11             toggle fullscreen (the game starts in fullscreen)
  N               mute / unmute music      - and =   music volume
Music: the game makes its own soundtrack on first run (saved in a 'music' folder next to
this file). To use your own songs, put title/space/earth/planet/combat/boss/ending/dead
.ogg/.mp3/.wav files in that folder.
  Earth boss      WASD move, mouse or SPACE shoot, SHIFT dash, H medkit, E at your ship to flee
  ESC             pause menu (save, quit to title)
  Mouse or 1-9,0  pick menu options, Enter / Space continues messages
Combat: click the buttons or press 1-4 (A, D, M, F also work).

Goal: collect the four planet cores (Mars, Europa, Titan, Saturn), then
face THE ANOMALY. Earth is home: free refuel, free bed, best shop prices.
"""
import json
import math
import os
import random
import struct
import subprocess
import sys
import textwrap
import asyncio

try:
    import pygame
except ImportError:
    print("This game needs pygame. Install it with:\n  pip3 install pygame")
    sys.exit(1)

W, H = 1100, 700          # screen
WW, WH = 3000, 2000       # size of the space map
FPS = 60
SAVE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "orbit2d_save.json")
MAX_STAT = 100
EARTH = "Earth"
STATION = "Orbit Station"
ANOMALY = "The Anomaly"
MISSION_LENGTH = 3
ADMIN_PASS = "404 ERROR"

# worlds that hold a planet core (needed for the Anomaly)
PLANET_ORDER = ["Mars", "Europa", "Titan", "Saturn"]
# every explorable world, roughly inner to outer
ALL_WORLDS = ["Luna", "Mercury", "Venus", "Mars", "Io", "Ganymede", "Europa", "Callisto",
              "Enceladus", "Titan", "Saturn", "Uranus", "Neptune", "Pluto"]

# ---------------------------------------------------------------- colors
WHITE = (235, 240, 250)
GREY = (140, 150, 170)
RED = (240, 90, 90)
GREEN = (110, 230, 140)
YELLOW = (250, 210, 90)
CYAN = (100, 210, 240)
MAGENTA = (220, 110, 230)
BLUE = (100, 140, 250)
PANEL = (14, 18, 32)
EDGE = (70, 90, 140)

# ------------------------------------------------------------------ data
ITEMS = {
    "Medkit": (30, "Heals 40 HP"),
    "Fuel Cell": (25, "Restores 30 fuel"),
    "Oxygen Tank": (12, "Restores 35 oxygen"),
    "LazerX100": (90, "Passive: +12 damage in combat"),
    "Shield Module": (70, "Passive: take 30% less damage"),
    "Scanner": (60, "Passive: +15% on risky choices, shows odds"),
    "Jet Boosters": (120, "Passive: ship flies 30% faster"),
    "Mining Drill": (100, "Passive: treasure sells for +25%"),
    "Plasma Rifle": (180, "Passive: +22 damage in combat"),
}
CONSUMABLES = ["Medkit", "Fuel Cell", "Oxygen Tank"]
PASSIVES = ["LazerX100", "Shield Module", "Scanner", "Jet Boosters", "Mining Drill", "Plasma Rifle"]
GEAR_SHORT = {"LazerX100": "Lazer", "Shield Module": "Shield", "Scanner": "Scanner",
              "Jet Boosters": "Boosters", "Mining Drill": "Drill", "Plasma Rifle": "Plasma"}

TREASURE = {
    "Martian Crystal": 45, "Rare Mineral": 35, "Ancient Artifact": 70,
    "Ice Crystal": 40, "Frozen Probe": 55, "Moon Rock": 30,
    "Ring Fragment": 50, "Rare Gas": 40, "Alien Relic": 80,
    "Lunar Sample": 28, "Helium Cell": 38, "Flag Fragment": 45,
    "Sun Glass": 42, "Iron Shard": 34, "Heat Crystal": 52,
    "Acid Pearl": 58, "Cloud Orchid": 48, "Sulfur Gem": 44,
    "Lava Glass": 40, "Volcanic Ruby": 66, "Magma Pearl": 60,
    "Ganymede Ore": 46, "Ice Amber": 55, "Jovian Relic": 75,
    "Crater Gem": 50, "Silent Stone": 42, "Ghost Relic": 85,
    "Geyser Crystal": 45, "Salt Pearl": 36, "Cryo Seed": 62,
    "Sideways Gem": 64, "Ice Prism": 58, "Azure Shard": 70,
    "Storm Glass": 68, "Deep Pearl": 78, "Trident Fragment": 95,
    "Heart Glacier": 88, "Edge Relic": 100, "Dwarf Crystal": 72,
}

# shop id -> prices multiplier (buy), treasure multiplier (sell), stock
SHOPS = {
    STATION: dict(name="ORBIT STATION SHOP", buy=1.0, sell=1.0, stock=list(ITEMS)),
    EARTH: dict(name="EARTH MARKET", buy=0.8, sell=1.25, stock=list(ITEMS)),
    "Mars": dict(name="ARES TRADING POST", buy=1.05, sell=1.0,
                 stock=CONSUMABLES + ["LazerX100", "Shield Module", "Scanner"]),
    "Ganymede": dict(name="PORT GANYMEDE EXCHANGE", buy=1.0, sell=1.05,
                     stock=CONSUMABLES + ["Jet Boosters", "Plasma Rifle", "Mining Drill"]),
    "Titan": dict(name="HAZE OUTPOST SUPPLY", buy=1.1, sell=1.0,
                  stock=CONSUMABLES + ["Shield Module", "Scanner"]),
    "Luna": dict(name="LUNA BASE STORE", buy=0.95, sell=1.0,
                 stock=CONSUMABLES + ["Scanner", "Jet Boosters"]),
    "Venus": dict(name="CLOUD CITY EMPORIUM", buy=1.15, sell=1.1,
                  stock=CONSUMABLES + ["Mining Drill", "Plasma Rifle"]),
    "Pluto": dict(name="LAST LIGHT GOODS", buy=1.2, sell=1.15, stock=list(ITEMS)),
}

# Space buddies you can adopt at the Pet Shop on Earth (one at a time)
PETS = {
    "pip": dict(name="Pip", species="Robo-Pup", price=70, color=(190, 200, 215), desc="+6 damage in combat"),
    "whiskers": dict(name="Whiskers", species="Space Kitty", price=90, color=(240, 170, 90),
                     desc="35% chance to double pickups"),
    "bubbles": dict(name="Bubbles", species="Oxy-Jelly", price=100, color=(120, 220, 240),
                    desc="oxygen drains 40% slower"),
    "nugget": dict(name="Nugget", species="Gold Hamster", price=110, color=(250, 210, 90),
                   desc="+25% credits from enemies"),
    "sparky": dict(name="Sparky", species="Zap Fox", price=120, color=(250, 130, 90),
                   desc="take 15% less damage"),
}
MUSIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "music")
# if a track file is missing, try this one instead
MUSIC_FALLBACK = {"finalboss": "boss", "ending": "title", "dead": "title"}
BOSS_NAME = "OVERLORD VORG"
BOSS_MAXHP = 2600
PET_PLAY = [
    "{n} does a happy little flip and chirps at you.",
    "{n} nuzzles your hand. Your suit smells like space and snacks.",
    "{n} chases a floating dust bunny in circles. Everyone watching is smiling.",
    "{n} falls asleep on your boot. You can't move now.",
    "{n} proudly brings you a rock. It is a very good rock.",
]


def E(msg, hp=0, fuel=0, oxygen=0, credits=0, item=None, loot=False):
    return dict(msg=msg, hp=hp, fuel=fuel, oxygen=oxygen, credits=credits, item=item, loot=loot)


PLANETS = {
    "Mars": {
        "blurb": "The red planet. Dust, canyons, and old machines that never quite died.",
        "loot": ["Martian Crystal", "Rare Mineral", "Ancient Artifact"],
        "drain": 1.0,
        "enemies": [
            dict(name="Rust Drone", hp=40, dmg=(6, 12), reward=25),
            dict(name="Dune Crawler", hp=55, dmg=(8, 14), reward=35),
        ],
        "events": [
            dict(text="A towering dust storm rolls across the plains.",
                 choices={
                     "Hide in a cave": (0.8, E("You wait it out. Minerals glitter in the cave walls.", loot=True),
                                        E("The cave is a dead end and loose rock rains down.", hp=-20)),
                     "Push through": (0.4, E("You thread the storm and spot a supply cache!", item="Fuel Cell"),
                                      E("A flying rock slams into your suit.", hp=-30, oxygen=-10)),
                 }),
            dict(text="A friendly alien trader waves you over, tentacles full of gadgets.",
                 choices={
                     "Trade some blood": (0.75, E("Deal! You feel dizzy, but the gadget is good.", hp=-10,
                                                  item=["Medkit", "Oxygen Tank", "Fuel Cell"]),
                                          E("It was a swindle. They vanish with your credits.", credits=-20)),
                     "Politely decline": (1.0, E("You nod and move on. No harm done."), E("")),
                 }),
            dict(text="You find a half-buried rover, still blinking.",
                 choices={
                     "Salvage parts": (0.6, E("Solid haul: fuel and sellable scrap.", fuel=15, credits=30),
                                       E("Booby trap! The hatch zaps you.", hp=-15)),
                     "Hack its logs": (0.5, E("The logs reveal a hidden stash of credits.", credits=45),
                                       E("The rover bricks itself and your oxygen line hisses.", oxygen=-10)),
                 }),
        ],
    },
    "Europa": {
        "blurb": "A moon of Jupiter. A cracked ice shell over a hidden ocean.",
        "loot": ["Ice Crystal", "Frozen Probe", "Rare Mineral"],
        "drain": 1.0,
        "enemies": [
            dict(name="Frost Sentinel", hp=60, dmg=(9, 15), reward=35),
            dict(name="Ice Spawn", hp=75, dmg=(10, 16), reward=45),
        ],
        "events": [
            dict(text="The ice beneath you groans and cracks.",
                 choices={
                     "Leap across": (0.5, E("You make it and grab a glowing crystal on landing.", loot=True),
                                     E("You crash through the ice into freezing water.", hp=-25, oxygen=-10)),
                     "Crawl slowly": (0.85, E("Slow and steady. You find a few credits frozen in the ice.", credits=10),
                                      E("The ice shifts and bruises you.", hp=-10)),
                 }),
            dict(text="A strange glow pulses from a crack in the ice.",
                 choices={
                     "Drop a probe": (0.55, E("The probe returns carrying something valuable.", credits=60),
                                      E("Something grabs the probe. Feedback burns your hand.", hp=-20, fuel=-10)),
                     "Scan from above": (0.9, E("The data sells well to the station.", credits=25),
                                         E("Noise only. Nothing gained.")),
                 }),
            dict(text="A frozen ship is wedged in the ice, hatch half open.",
                 choices={
                     "Board it": (0.6, E("The crew's stash is intact!", loot=True, item="Medkit"),
                                  E("The deck collapses under you.", hp=-25)),
                     "Leave it": (1.0, E("Wise or cowardly? Either way you're alive."), E("")),
                 }),
        ],
    },
    "Titan": {
        "blurb": "Saturn's hazy moon. Methane lakes, nasty weather, and a small outpost.",
        "loot": ["Moon Rock", "Rare Gas", "Alien Relic"],
        "drain": 1.1,
        "enemies": [
            dict(name="Methane Stalker", hp=85, dmg=(11, 17), reward=50),
            dict(name="Scavenger Brute", hp=95, dmg=(12, 18), reward=60),
        ],
        "events": [
            dict(text="Orange methane rain starts hammering your visor.",
                 choices={
                     "Take shelter": (0.85, E("You wait it out and siphon a little fuel.", fuel=5),
                                      E("The shelter leaks. You take a nasty splash.", hp=-10)),
                     "Collect methane": (0.5, E("Jackpot. Your tanks drink it up.", fuel=30),
                                         E("Corrosive splash! Your suit sizzles.", hp=-25, oxygen=-10)),
                 }),
            dict(text="Scavengers have a camp ahead, and they've spotted you.",
                 choices={
                     "Bargain": (0.6, E("They respect confidence. You leave with supplies.", item="Oxygen Tank", credits=20),
                                 E("They take a 'tax' for passing.", credits=-30)),
                     "Sneak past": (0.5, E("You slip through and lift something shiny.", loot=True),
                                    E("An alarm blares. You escape, but not unscathed.", hp=-20)),
                 }),
            dict(text="An ancient obelisk hums in the fog, covered in glyphs.",
                 choices={
                     "Touch it": (0.5, E("Light floods you. Credits appear in your account. Weird, but welcome.", credits=80),
                                  E("A shock tears through your arm.", hp=-30)),
                     "Study it": (0.8, E("You sketch the glyphs. Collectors will pay for this.", credits=30),
                                  E("You lose track of time and burn oxygen.", oxygen=-15)),
                 }),
        ],
    },
    "Saturn": {
        "blurb": "The ringed giant. Gorgeous, and eager to kill you.",
        "loot": ["Ring Fragment", "Rare Gas", "Alien Relic"],
        "drain": 1.2,
        "enemies": [
            dict(name="Ring Raider", hp=100, dmg=(13, 19), reward=65),
            dict(name="Void Wraith", hp=115, dmg=(14, 20), reward=80),
        ],
        "events": [
            dict(text="Debris swarms through the rings ahead.",
                 choices={
                     "Navigate through": (0.7, E("Beautiful flying. You scoop up a ring fragment.", loot=True),
                                          E("A chunk clips your hull.", hp=-25, fuel=-10)),
                     "Find a safer path": (0.9, E("The long way round costs a little fuel but you're safe.", fuel=-5),
                                           E("Even the safe path stings.", hp=-10)),
                 }),
            dict(text="A small moon drifts close, its surface glittering.",
                 choices={
                     "Explore it": (0.65, E("The moon is rich in salvage.", loot=True, credits=30),
                                    E("The surface is unstable and you take a hard fall.", hp=-20)),
                     "Keep going": (1.0, E("You wave goodbye to the moon."), E("")),
                 }),
            dict(text="A gravity eddy tugs at your ship.",
                 choices={
                     "Burn thrusters": (0.5, E("You break free and slingshot a bonus out of it.", fuel=10),
                                        E("The burn overheats the engines.", fuel=-20, hp=-15)),
                     "Drift with it": (0.8, E("It spits you out intact."), E("It spits you out hard.", hp=-15)),
                 }),
        ],
    },
    # ------------------------------------------------------------ new worlds
    "Luna": {
        "blurb": "Earth's quiet moon. Gray dust, long shadows, and a busy little base.",
        "loot": ["Lunar Sample", "Helium Cell", "Flag Fragment"],
        "drain": 0.8,
        "enemies": [
            dict(name="Dust Mite", hp=30, dmg=(5, 9), reward=15),
            dict(name="Regolith Beetle", hp=45, dmg=(6, 11), reward=22),
        ],
        "events": [
            dict(text="A lone rover sits by a crater rim, solar panels still twitching.",
                 choices={
                     "Salvage it": (0.7, E("Clean haul of spare parts.", credits=35, item="Fuel Cell"),
                                    E("A panel sparks and jolts you.", hp=-12)),
                     "Scan it": (0.9, E("Its log points to a stash of air.", item="Oxygen Tank"),
                                 E("Dead battery. Nothing.")),
                 }),
            dict(text="Earthrise spills blue light over the dust. Footprints lead away.",
                 choices={
                     "Follow them": (0.6, E("They lead to an abandoned cache.", loot=True, item="Medkit"),
                                     E("You lose your way and burn air.", oxygen=-12)),
                     "Rest and watch": (0.95, E("A quiet moment. You breathe easier.", oxygen=10, hp=5),
                                        E("Nothing happens.")),
                 }),
        ],
    },
    "Mercury": {
        "blurb": "A scorched rock hugging the Sun. Cheap to reach, brutal to survive.",
        "loot": ["Sun Glass", "Iron Shard", "Heat Crystal"],
        "drain": 1.4,
        "enemies": [
            dict(name="Cinder Imp", hp=50, dmg=(8, 13), reward=30),
            dict(name="Slag Golem", hp=70, dmg=(10, 15), reward=42),
        ],
        "events": [
            dict(text="A heat shimmer hides a glittering vein in the rock.",
                 choices={
                     "Mine it": (0.55, E("The vein pays off.", loot=True, credits=25),
                                 E("The rock vents and cooks you.", hp=-20, oxygen=-8)),
                     "Mark it and leave": (1.0, E("Safe and sensible. You find an air tank nearby.", item="Oxygen Tank"),
                                           E("")),
                 }),
            dict(text="A solar flare warning screams in your headset.",
                 choices={
                     "Dive for shade": (0.75, E("You wait it out in a crevice. Metal glints inside.", loot=True),
                                        E("You're singed.", hp=-18)),
                     "Outrun it": (0.4, E("You win the race and find a cooled cache.", credits=70),
                                   E("The flare scorches you.", hp=-30, oxygen=-10)),
                 }),
        ],
    },
    "Venus": {
        "blurb": "Acid clouds and crushing pressure, with a floating city above it all.",
        "loot": ["Acid Pearl", "Cloud Orchid", "Sulfur Gem"],
        "drain": 1.6,
        "enemies": [
            dict(name="Acid Wisp", hp=60, dmg=(9, 14), reward=38),
            dict(name="Cloud Lurker", hp=80, dmg=(11, 16), reward=50),
        ],
        "events": [
            dict(text="Acid mist rolls over you, hissing against your visor.",
                 choices={
                     "Run for cover": (0.8, E("A sheltered ledge hides an old supply drop.", item="Oxygen Tank", credits=20),
                                       E("The mist eats at your suit.", hp=-15)),
                     "Push on": (0.45, E("You cut through and find a pearl!", loot=True),
                                 E("Corrosion! Your suit sizzles.", hp=-28, oxygen=-12)),
                 }),
            dict(text="A cloud-skiff drifts by, the pilot waving.",
                 choices={
                     "Hitch a ride": (0.7, E("The pilot drops you at a rich ledge.", loot=True, fuel=5),
                                      E("The skiff dumps you hard.", hp=-15)),
                     "Wave and walk on": (1.0, E("Friendly folk. They toss you a free air tank.", item="Oxygen Tank"),
                                          E("")),
                 }),
        ],
    },
    "Io": {
        "blurb": "Jupiter's volcanic moon. Lava fountains and a sulfur sky.",
        "loot": ["Lava Glass", "Volcanic Ruby", "Magma Pearl"],
        "drain": 1.3,
        "enemies": [
            dict(name="Magma Slug", hp=70, dmg=(10, 15), reward=45),
            dict(name="Ember Drake", hp=90, dmg=(12, 18), reward=58),
        ],
        "events": [
            dict(text="Lava fountains ahead light the dark sky.",
                 choices={
                     "Skirt the edge": (0.65, E("You scoop volcanic glass as you pass.", loot=True),
                                        E("Heat blasts your suit.", hp=-22, oxygen=-8)),
                     "Wait for the lull": (0.85, E("The quiet moment reveals fuel crystals.", fuel=20),
                                           E("It never lulls. You lose air.", oxygen=-15)),
                 }),
            dict(text="A sulfur crust cracks under your boots.",
                 choices={
                     "Jump": (0.5, E("You clear it and find a magma pearl.", loot=True, credits=25),
                              E("You slip into hot sulfur.", hp=-25)),
                     "Step back": (0.9, E("Safe. You spot a Medkit crate.", item="Medkit"),
                                   E("Close call, bruised.", hp=-8)),
                 }),
        ],
    },
    "Ganymede": {
        "blurb": "The biggest moon in the system. Grey ice, magnetic storms, and a busy port.",
        "loot": ["Ganymede Ore", "Ice Amber", "Jovian Relic"],
        "drain": 1.0,
        "enemies": [
            dict(name="Frost Hound", hp=65, dmg=(9, 15), reward=40),
            dict(name="Tundra Hulk", hp=85, dmg=(11, 17), reward=52),
        ],
        "events": [
            dict(text="A lone prospector offers a glance at his treasure map.",
                 choices={
                     "Pay up": (0.8, E("The map is gold. You find a stash.", loot=True, credits=15),
                                E("The map was fake. He vanishes with your tip.", credits=-15)),
                     "Haggle": (0.5, E("He caves and gives you the map cheap, plus a Medkit.", item="Medkit"),
                                E("He walks off laughing.")),
                 }),
            dict(text="A magnetic storm scrambles your suit systems.",
                 choices={
                     "Switch to manual": (0.8, E("Manual control pays off. You spot a crate.", item="Fuel Cell"),
                                          E("Systems glitch and drain oxygen.", oxygen=-15)),
                     "Ride it out": (0.6, E("The storm passes. A relic is left behind.", loot=True),
                                     E("It zaps you.", hp=-20)),
                 }),
        ],
    },
    "Callisto": {
        "blurb": "Ancient, cratered and silent. Something old still watches here.",
        "loot": ["Crater Gem", "Silent Stone", "Ghost Relic"],
        "drain": 1.1,
        "enemies": [
            dict(name="Crater Ghoul", hp=80, dmg=(10, 16), reward=48),
            dict(name="Silent Warden", hp=100, dmg=(12, 18), reward=62),
        ],
        "events": [
            dict(text="Ancient craters stretch into silence. Something moves in the dark.",
                 choices={
                     "Investigate": (0.5, E("Just a stray drone with spare parts.", item="Medkit", credits=20),
                                     E("Not a drone.", hp=-25)),
                     "Stay low": (0.85, E("It passes. It left air tanks behind.", item="Oxygen Tank"),
                                  E("It sees you. You barely escape.", hp=-12)),
                 }),
            dict(text="A broken statue holds out a glowing hand.",
                 choices={
                     "Take the glow": (0.5, E("Warm light. Credits flood your account.", credits=75),
                                       E("The light burns.", hp=-22)),
                     "Leave it": (1.0, E("Respectful. You feel oddly calm.", oxygen=8), E("")),
                 }),
        ],
    },
    "Enceladus": {
        "blurb": "A small bright moon of Saturn. Geysers paint the sky with ice.",
        "loot": ["Geyser Crystal", "Salt Pearl", "Cryo Seed"],
        "drain": 1.0,
        "enemies": [
            dict(name="Geyser Sprite", hp=55, dmg=(8, 13), reward=36),
            dict(name="Ice Mimic", hp=75, dmg=(10, 16), reward=48),
        ],
        "events": [
            dict(text="A geyser erupts, spraying crystals into the sky.",
                 choices={
                     "Catch the crystals": (0.7, E("You catch a handful.", loot=True, credits=20),
                                            E("Scalding spray hits you.", hp=-15)),
                     "Climb to the vent": (0.4, E("Jackpot. The vent is lined with treasure.", loot=True, credits=60),
                                           E("The vent blasts you off the ice.", hp=-28, oxygen=-8)),
                 }),
            dict(text="A frozen shape hides beneath thin ice.",
                 choices={
                     "Chip it out": (0.6, E("A sealed crate, intact.", item="Oxygen Tank", loot=True),
                                     E("The ice shatters.", hp=-15, oxygen=-8)),
                     "Mark it and move": (1.0, E("You mark it for later and breathe easy.", oxygen=8), E("")),
                 }),
        ],
    },
    "Uranus": {
        "blurb": "A tilted ice giant. Everything here falls sideways.",
        "loot": ["Sideways Gem", "Ice Prism", "Azure Shard"],
        "drain": 1.3,
        "enemies": [
            dict(name="Azure Drifter", hp=95, dmg=(12, 18), reward=60),
            dict(name="Tilt Horror", hp=110, dmg=(13, 19), reward=72),
        ],
        "events": [
            dict(text="Methane snow falls sideways in the tilted light.",
                 choices={
                     "Chase the snow": (0.6, E("You scoop an azure shard from a drift.", loot=True),
                                        E("The wind flings you down.", hp=-18)),
                     "Hunker down": (0.85, E("You rest by a heater crate. Warm air.", oxygen=15),
                                     E("The wind sneaks in.", hp=-10, oxygen=-8)),
                 }),
            dict(text="Sideways lightning arcs along the ice plain.",
                 choices={
                     "Dodge": (0.5, E("You dodge it all and find a charged cell.", fuel=25),
                               E("A bolt clips you.", hp=-28)),
                     "Use a rod": (0.7, E("The rod soaks it. Free power and a few credits.", fuel=15, credits=30),
                                   E("The rod melts in your hand.", hp=-15)),
                 }),
        ],
    },
    "Neptune": {
        "blurb": "Dark, cold and windy. Supersonic gales sweep the deep blue plains.",
        "loot": ["Storm Glass", "Deep Pearl", "Trident Fragment"],
        "drain": 1.5,
        "enemies": [
            dict(name="Gale Reaver", hp=105, dmg=(13, 19), reward=70),
            dict(name="Abyss Walker", hp=120, dmg=(14, 20), reward=85),
        ],
        "events": [
            dict(text="Supersonic winds roar across the plain.",
                 choices={
                     "Anchor and wait": (0.8, E("You survive. A relic lies uncovered.", loot=True),
                                         E("The wind drags you.", hp=-20, oxygen=-10)),
                     "Run with it": (0.4, E("You ride the wind to a cache!", credits=90, item="Medkit"),
                                     E("You tumble through debris.", hp=-30)),
                 }),
            dict(text="A deep-blue glow pulses below the ice.",
                 choices={
                     "Dig": (0.55, E("A trove of deep pearls!", loot=True, credits=40),
                             E("It's a trap. The ice gives.", hp=-25)),
                     "Scan only": (0.9, E("Data worth credits to collectors.", credits=35),
                                   E("Only static.")),
                 }),
        ],
    },
    "Pluto": {
        "blurb": "The tiny frozen edge of the system. Quiet, lonely, with one very good bar.",
        "loot": ["Heart Glacier", "Edge Relic", "Dwarf Crystal"],
        "drain": 1.2,
        "enemies": [
            dict(name="Frozen Hermit", hp=100, dmg=(12, 18), reward=68),
            dict(name="Edge Phantom", hp=125, dmg=(14, 21), reward=90),
        ],
        "events": [
            dict(text="An old beacon blinks at the edge of everything.",
                 choices={
                     "Reset it": (0.6, E("It dumps its stored credits and a Medkit.", credits=55, item="Medkit"),
                                  E("It zaps you with leftover charge.", hp=-18)),
                     "Leave it blinking": (1.0, E("Some things keep their secrets. You find air nearby.",
                                                  item="Oxygen Tank"), E("")),
                 }),
            dict(text="The frozen heart plain cracks and sings.",
                 choices={
                     "Walk the heart": (0.55, E("A heart-shaped relic waits at the center.", loot=True, credits=35),
                                        E("You fall through thin ice.", hp=-24, oxygen=-8)),
                     "Circle around": (0.85, E("Long walk, but you find air tanks.", item="Oxygen Tank", fuel=-5),
                                       E("Long walk, nothing. You lose air.", oxygen=-12)),
                 }),
        ],
    },
}

BOSS = dict(name="The Void Titan", hp=220, dmg=(14, 22), reward=0, boss=True)

# Where things sit on the space map: (x, y, radius)
BODIES = {
    EARTH: (420, 1000, 62),
    STATION: (650, 880, 34),
    "Luna": (230, 770, 30),
    "Mercury": (760, 1520, 30),
    "Venus": (950, 1220, 46),
    "Mars": (1300, 820, 44),
    "Io": (1450, 1420, 34),
    "Ganymede": (1650, 480, 42),
    "Europa": (1950, 800, 40),
    "Callisto": (1800, 1700, 40),
    "Enceladus": (2150, 260, 28),
    "Titan": (2200, 1300, 50),
    "Saturn": (2450, 620, 60),
    "Uranus": (2550, 1650, 48),
    "Neptune": (2800, 1350, 48),
    "Pluto": (2850, 300, 26),
    ANOMALY: (2750, 1000, 42),
}
BODY_COLOR = {
    EARTH: (60, 120, 210), "Luna": (175, 175, 185), "Mercury": (160, 140, 125),
    "Venus": (225, 185, 95), "Mars": (205, 90, 55), "Io": (230, 200, 70),
    "Ganymede": (165, 160, 148), "Europa": (200, 225, 245), "Callisto": (110, 100, 95),
    "Enceladus": (230, 240, 250), "Titan": (225, 155, 65), "Saturn": (235, 205, 145),
    "Uranus": (150, 225, 235), "Neptune": (70, 110, 235), "Pluto": (205, 180, 165),
}
# ground colour, crater fill, crater edge
PLANET_STYLE = {
    "Earth": dict(bg=(62, 122, 72), a=(76, 140, 86), b=(48, 100, 60)),
    "Luna": dict(bg=(110, 110, 118), a=(130, 130, 138), b=(80, 80, 90)),
    "Mercury": dict(bg=(98, 84, 76), a=(120, 102, 92), b=(70, 58, 52)),
    "Venus": dict(bg=(150, 110, 50), a=(172, 130, 60), b=(110, 78, 34)),
    "Mars": dict(bg=(110, 48, 36), a=(128, 58, 42), b=(86, 34, 26)),
    "Io": dict(bg=(140, 120, 40), a=(168, 144, 48), b=(100, 60, 30)),
    "Ganymede": dict(bg=(96, 92, 84), a=(116, 112, 102), b=(70, 66, 60)),
    "Europa": dict(bg=(150, 185, 210), a=(172, 204, 226), b=(108, 150, 184)),
    "Callisto": dict(bg=(70, 64, 60), a=(88, 82, 76), b=(48, 44, 42)),
    "Enceladus": dict(bg=(176, 206, 226), a=(198, 224, 240), b=(130, 168, 196)),
    "Titan": dict(bg=(120, 82, 34), a=(140, 96, 40), b=(88, 58, 24)),
    "Saturn": dict(bg=(48, 42, 70), a=(70, 62, 98), b=(170, 148, 110)),
    "Uranus": dict(bg=(110, 170, 190), a=(130, 190, 208), b=(80, 134, 156)),
    "Neptune": dict(bg=(40, 70, 150), a=(54, 88, 172), b=(26, 48, 110)),
    "Pluto": dict(bg=(130, 110, 100), a=(150, 128, 118), b=(100, 82, 76)),
}
ENEMY_COLOR = {
    "Rust Drone": (190, 110, 60), "Dune Crawler": (200, 80, 60),
    "Frost Sentinel": (120, 190, 240), "Ice Spawn": (160, 220, 255),
    "Methane Stalker": (220, 150, 50), "Scavenger Brute": (180, 100, 60),
    "Ring Raider": (210, 180, 110), "Void Wraith": (160, 90, 220),
    "The Void Titan": (120, 40, 170),
}

# ------------------------------------------------------- towns and people
TOWNS = {
    EARTH: dict(
        title="Earth - Home", safe=True, fuel_price=0.0,
        buildings=[
            dict(kind="home", label="Your Home", x=170, y=140, w=150, h=100, color=(80, 130, 210)),
            dict(kind="shop", label="Earth Market", x=400, y=140, w=160, h=100, color=(90, 180, 120)),
            dict(kind="fuel", label="FREE Refuel Depot", x=630, y=140, w=170, h=100, color=(230, 180, 60)),
            dict(kind="cantina", label="Starlight Cantina", x=870, y=140, w=170, h=100, color=(200, 90, 100)),
            dict(kind="board", label="Bounty Board", x=560, y=420, w=150, h=80, color=(160, 120, 210)),
            dict(kind="pets", label="Space Buddy Pet Shop", x=150, y=400, w=180, h=90, color=(240, 140, 170)),
        ],
        npcs=[
            dict(id="e_hank", name="Old Pilot Hank", x=440, y=330, color=(200, 160, 90),
                 lines=["Kid, the void doesn't care how brave you are. Pack oxygen.",
                        "Medkits first, medals later. That's how I got this old.",
                        "Free fuel at the depot. Earth looks after her own."],
                 gift=("item", "Medkit", 2)),
            dict(id="e_mira", name="Dr. Mira Okafor", x=700, y=330, color=(120, 220, 200),
                 lines=["Wounds heal. Lungs don't forgive. Watch your oxygen.",
                        "Sleep at home. The bunk is free and the pillow is excellent.",
                        "I study the cores. They hum at forty hertz. Strange."],
                 gift=("item", "Oxygen Tank", 3)),
            dict(id="e_dee", name="Dee the Trader", x=920, y=420, color=(230, 120, 200),
                 lines=["Treasure sells best here at the Earth Market. Best rates around.",
                        "A Mining Drill pays for itself in no time.",
                        "Station prices are fair. Earth prices are better."]),
            dict(id="e_tobi", name="Tobi (age 9)", x=440, y=570, color=(250, 220, 120),
                 lines=["Are you the one who goes to space?! Bring me a moon rock!",
                        "My dad says Saturn has a ring you could skate on.",
                        "I'm gonna be a pilot. Or a dog."],
                 gift=("credits", 15)),
            dict(id="e_voss", name="Captain Voss", x=800, y=560, color=(140, 170, 240),
                 lines=["The bounty board is by the plaza. Hunters eat well.",
                        "Pirates, wraiths, titans... the work never ends.",
                        "The Anomaly has been calling for years. Four cores, they say."]),
            dict(id="e_sal", name="Old Sal", x=1000, y=560, color=(180, 180, 190),
                 lines=["I remember when Earth was the only world we knew.",
                        "Get yourself a buddy at the pet shop. Pets are good luck.",
                        "Go see Pluto. Quiet place. Good bar."],
                 gift=("item", "Fuel Cell", 2)),
        ]),
    "Mars": dict(
        title="Ares Colony", safe=False, fuel_price=0.4,
        buildings=[
            dict(kind="shop", label="Ares Trading Post", x=330, y=130, w=150, h=90, color=(90, 180, 120)),
            dict(kind="fuel", label="Refuel Depot", x=540, y=130, w=150, h=90, color=(230, 180, 60)),
            dict(kind="cantina", label="Red Dust Cantina", x=750, y=130, w=160, h=90, color=(200, 90, 100)),
        ],
        npcs=[
            dict(id="m_juno", name="Colonist Juno", x=460, y=320, color=(240, 150, 110),
                 lines=["Dust gets into everything. Everything.",
                        "We farm potatoes under the dome. Don't laugh.",
                        "The old rovers still talk to each other at night."],
                 gift=("credits", 20)),
            dict(id="m_bolt", name="Engineer Bolt", x=760, y=340, color=(160, 200, 240),
                 lines=["Fuel is cheap here, but not free. Earth is free.",
                        "Dune Crawlers drop medkits. Mean little things, though."]),
            dict(id="m_zane", name="Trader Zane", x=930, y=450, color=(220, 190, 90),
                 lines=["Mars gear is basic but solid. Need a Scanner? I got you.",
                        "Hit the red dust signals. Quick money, quick danger."]),
        ]),
    "Ganymede": dict(
        title="Port Ganymede", safe=False, fuel_price=0.4,
        buildings=[
            dict(kind="shop", label="Ganymede Exchange", x=380, y=130, w=160, h=90, color=(90, 180, 120)),
            dict(kind="fuel", label="Refuel Depot", x=620, y=130, w=150, h=90, color=(230, 180, 60)),
        ],
        npcs=[
            dict(id="g_pim", name="Dockhand Pim", x=500, y=310, color=(200, 170, 130),
                 lines=["Biggest moon in the system and I still can't find parking.",
                        "Jovian storms look lovely from the ground. Feel awful, though."]),
            dict(id="g_ray", name="Smuggler Ray", x=800, y=330, color=(150, 120, 200),
                 lines=["Never seen me. Never sold you anything.",
                        "Plasma Rifles are the real deal. I know a guy. It's this shop."],
                 gift=("credits", 30)),
        ]),
    "Titan": dict(
        title="Haze Outpost", safe=False, fuel_price=0.45,
        buildings=[
            dict(kind="shop", label="Haze Supply", x=440, y=130, w=150, h=90, color=(90, 180, 120)),
        ],
        npcs=[
            dict(id="t_ibra", name="Outpost Chief Ibra", x=600, y=310, color=(230, 150, 70),
                 lines=["Methane rain eats cheap suits. Buy a shield.",
                        "Keep an eye on the signals. The fog hides things."]),
            dict(id="t_lin", name="Surveyor Lin", x=850, y=360, color=(120, 210, 210),
                 lines=["The obelisk hums when the fog rolls in. Don't touch it. Or do.",
                        "I mapped half this moon. The other half mapped me."],
                 gift=("item", "Oxygen Tank", 2)),
        ]),
    "Luna": dict(
        title="Luna Base", safe=False, fuel_price=0.3,
        buildings=[
            dict(kind="shop", label="Luna Store", x=330, y=130, w=150, h=90, color=(90, 180, 120)),
            dict(kind="fuel", label="Refuel Depot", x=560, y=130, w=150, h=90, color=(230, 180, 60)),
        ],
        npcs=[
            dict(id="l_aoki", name="Commander Aoki", x=450, y=320, color=(240, 240, 250),
                 lines=["Welcome to Luna. Earth is right there. Say hi.",
                        "Start here if you're new. The mites are easy, the pay is fair."]),
            dict(id="l_pax", name="Rover Tech Pax", x=700, y=330, color=(210, 170, 90),
                 lines=["Flag fragments sell well. Don't ask where they come from.",
                        "Low gravity, high ambition."]),
            dict(id="l_pru", name="Astronaut Pru", x=900, y=420, color=(250, 150, 160),
                 lines=["Best view in the system. Never gets old.",
                        "Take this, you look like you need it."],
                 gift=("item", "Medkit", 1)),
        ]),
    "Venus": dict(
        title="Cloud City", safe=False, fuel_price=0.5,
        buildings=[
            dict(kind="shop", label="Cloud Emporium", x=420, y=130, w=160, h=90, color=(90, 180, 120)),
            dict(kind="cantina", label="The Floating Pearl", x=660, y=130, w=170, h=90, color=(200, 90, 100)),
        ],
        npcs=[
            dict(id="v_quill", name="Mayor Quill", x=540, y=320, color=(240, 210, 120),
                 lines=["We float. Please don't look down.",
                        "Acid pearls cost a fortune up here. Sell them well."]),
            dict(id="v_nova", name="Skiff Pilot Nova", x=830, y=350, color=(150, 220, 250),
                 lines=["The clouds taste like pennies and regret.",
                        "Here, a little fuel for the road."],
                 gift=("item", "Fuel Cell", 1)),
        ]),
    "Pluto": dict(
        title="Last Light Outpost", safe=False, fuel_price=0.5,
        buildings=[
            dict(kind="cantina", label="The Last Light Bar", x=420, y=130, w=180, h=90, color=(200, 90, 100)),
            dict(kind="shop", label="Last Light Goods", x=660, y=130, w=160, h=90, color=(90, 180, 120)),
        ],
        npcs=[
            dict(id="p_lumen", name="Barkeep Lumen", x=540, y=320, color=(250, 200, 120),
                 lines=["Last stop before nowhere. Drink up.",
                        "Everybody who comes here is running from something."]),
            dict(id="p_joss", name="Hermit Joss", x=800, y=340, color=(170, 170, 200),
                 lines=["I came for the quiet. Then the quiet came for me.",
                        "Edge Relics are worth a fortune. If you can carry them."],
                 gift=("item", "Medkit", 2)),
        ]),
}

RUMORS = [
    "Enemies drop medkits and oxygen a lot. Hunt when you're running low.",
    "Medkits are scattered all over the planets. Keep your eyes open for the red crosses.",
    "Oxygen tanks lie around everywhere. Don't panic-buy them.",
    "Floating supply crates drift between the planets. Fly right into them.",
    "Earth sells everything cheap and pays the best for treasure.",
    "Hold TAB to see the whole system. It's a big place.",
    "Each of the four core worlds hides a power source. Get all four and something answers.",
    "Venus, Mercury and Neptune drain your air fast. Pack tanks.",
    "The Void Titan hits harder every third turn. Defend, then strike.",
    "Mining Drills boost what treasure sells for. Worth it for long hauls.",
    "The bounty board pays well. Kill bounties go quick on the outer worlds.",
    "The Space Buddy Pet Shop on Earth sells loyal companions with real perks.",
]


# ------------------------------------------------------- built-in music synth
# The game writes its own soundtrack the first time it runs (in a background
# process, so it never lags). Files land in the "music" folder. Drop your own
# .ogg / .mp3 / .wav there with the same names and they replace these.
SYNTH_SR = 22050
SCALES = {
    "minor": [0, 2, 3, 5, 7, 8, 10],
    "major": [0, 2, 4, 5, 7, 9, 11],
    "dorian": [0, 2, 3, 5, 7, 9, 10],
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "lydian": [0, 2, 4, 6, 7, 9, 11],
}
MUSIC_ORDER = ["title", "space", "earth", "planet", "combat", "boss", "ending", "dead"]
MUSIC_SPECS = {
    "title": dict(bpm=76, root=45, scale="minor", prog=[0, 5, 2, 6], bars=16, pad=0.22, arp=0.09,
                  bass=0.16, lead=0.2, density=1, rev=0.5),
    "space": dict(bpm=64, root=50, scale="dorian", prog=[0, 3, 0, 4], bars=12, pad=0.28, arp=0.06,
                  arp_step=1.0, lead=0.13, density=1, rev=0.65),
    "earth": dict(bpm=100, root=48, scale="major", prog=[0, 4, 5, 3], bars=16, pad=0.16, arp=0.13,
                  bass=0.2, drums=0.18, lead=0.2, density=2, rev=0.3),
    "planet": dict(bpm=88, root=52, scale="dorian", prog=[0, 2, 3, 1], bars=16, pad=0.2, arp=0.12,
                   bass=0.15, lead=0.17, density=2, rev=0.45),
    "combat": dict(bpm=144, root=45, scale="minor", prog=[0, 5, 6, 4], bars=16, pad=0.1, arp=0.13,
                   bass=0.26, drums=0.5, lead=0.16, density=3, rev=0.2),
    "boss": dict(bpm=164, root=40, scale="phrygian", prog=[0, 1, 0, 5], bars=16, pad=0.12, arp=0.15,
                 bass=0.3, drums=0.65, stab=0.16, kick_all=True, lead=0.17, density=3, rev=0.2),
    "ending": dict(bpm=68, root=53, scale="lydian", prog=[0, 4, 1, 3], bars=12, pad=0.26, arp=0.09,
                   lead=0.18, density=1, rev=0.55),
    "dead": dict(bpm=50, root=41, scale="minor", prog=[0, 5], bars=8, pad=0.3, lead=0.1,
                 density=1, rev=0.6),
}
LEAD_RHYTHMS = {
    1: [[(0, 2), (2, 2)], [(0, 1.5), (1.5, 0.5), (2, 2)], [(0, 1), (1, 1), (2, 2)]],
    2: [[(0, 1), (1, 0.5), (1.5, 0.5), (2, 1), (3, 1)], [(0, 0.5), (0.5, 0.5), (1, 1), (2, 1.5), (3.5, 0.5)],
        [(0, 1.5), (1.5, 0.5), (2, 1), (3, 1)]],
    3: [[(0, 0.5), (0.5, 0.5), (1, 0.5), (1.5, 0.5), (2, 0.5), (2.5, 0.5), (3, 1)],
        [(0, 0.75), (0.75, 0.75), (1.5, 0.5), (2, 1), (3, 0.5), (3.5, 0.5)],
        [(0, 1), (1, 0.5), (1.5, 0.5), (2, 0.5), (2.5, 0.5), (3, 1)]],
}


def music_file_exists(name):
    return any(os.path.exists(os.path.join(MUSIC_DIR, name + e)) for e in (".ogg", ".mp3", ".wav"))


def synth_track(bpm, root, scale, prog, bars, pad=0.2, arp=0.0, arp_step=0.5, bass=0.0, drums=0.0,
                stab=0.0, kick_all=False, lead=0.0, density=1, rev=0.3, seed=1):
    """Renders one looping stereo track and returns 16-bit PCM bytes."""
    rnd = random.Random(seed)
    sc = SCALES[scale]
    sin, exp, pi = math.sin, math.exp, math.pi
    SR = SYNTH_SR
    beat = 60.0 / bpm
    total = int(bars * 4 * beat * SR)
    dry = [0.0] * total
    cache = {}

    def hz(m):
        return 440.0 * 2 ** ((m - 69) / 12.0)

    def deg(d):
        return root + sc[d % 7] + 12 * (d // 7)

    def mix(seg, start, vol):
        s0 = int(start * beat * SR)
        for i, v in enumerate(seg):
            dry[(s0 + i) % total] += v * vol

    def seg_pad(m, n):
        key = ("pad", m, n)
        if key not in cache:
            w = 2 * pi * hz(m) / SR
            a = max(1, int(min(n * 0.4, 0.8 * SR)))
            r = max(1, int(min(n * 0.4, 0.9 * SR)))
            out = []
            for i in range(n):
                e = i / a if i < a else (1.0 if i < n - r else (n - i) / r)
                out.append((sin(w * i) + 0.7 * sin(w * 1.004 * i) + 0.3 * sin(2 * w * i)) * e)
            cache[key] = out
        return cache[key]

    def seg_pluck(m, n):
        key = ("pl", m, n)
        if key not in cache:
            w = 2 * pi * hz(m) / SR
            cache[key] = [(sin(w * i) + 0.4 * sin(2 * w * i) + 0.15 * sin(3 * w * i))
                          * exp(-4.5 * i / n) * min(1.0, i / 100) for i in range(n)]
        return cache[key]

    def seg_bass(m, n):
        key = ("bs", m, n)
        if key not in cache:
            w = 2 * pi * hz(m) / SR
            cache[key] = [(sin(w * i) + 0.5 * sin(2 * w * i)) * exp(-2.2 * i / n) * min(1.0, i / 80)
                          for i in range(n)]
        return cache[key]

    def seg_lead(m, n):
        key = ("ld", m, n)
        if key not in cache:
            w = 2 * pi * hz(m) / SR
            a = int(0.02 * SR)
            r = max(1, int(min(0.25 * SR, n * 0.5)))
            out = []
            for i in range(n):
                ph = w * i + 0.5 * sin(2 * pi * 5.3 * i / SR) * min(1.0, i / (0.25 * SR))
                e = min(1.0, i / max(1, a)) * (1.0 if i < n - r else (n - i) / r) * exp(-0.5 * i / SR)
                out.append((sin(ph) + 0.3 * sin(2 * ph) + 0.1 * sin(3 * ph)) * e)
            cache[key] = out
        return cache[key]

    # drum samples
    kick_seg, ph = [], 0.0
    for i in range(int(0.22 * SR)):
        t = i / SR
        ph += 2 * pi * (45 + 95 * exp(-t * 30)) / SR
        kick_seg.append(sin(ph) * exp(-t * 16))
    snare_seg = [(rnd.random() * 2 - 1) * exp(-i / SR * 26) + 0.3 * sin(2 * pi * 185 * i / SR) * exp(-i / SR * 30)
                 for i in range(int(0.16 * SR))]
    raw = [rnd.random() * 2 - 1 for _ in range(int(0.045 * SR) + 1)]
    hat_seg = [(raw[i + 1] - raw[i]) * 0.5 * exp(-i / SR * 80) for i in range(len(raw) - 1)]

    phrases = []
    cur = 9
    for bar in range(bars):
        d = prog[bar % len(prog)]
        tri = [deg(d + o) for o in (0, 2, 4)]
        b0 = bar * 4
        if pad:
            for m in tri:
                mix(seg_pad(m + 12, int(4 * beat * SR)), b0, pad)
        if arp:
            pattern = [tri[0], tri[1], tri[2], tri[0] + 12, tri[2], tri[1]]
            for k in range(int(4 / arp_step)):
                if rnd.random() < 0.92:
                    mix(seg_pluck(pattern[k % len(pattern)] + 24, int(arp_step * 1.8 * beat * SR)),
                        b0 + k * arp_step, arp)
        if bass:
            for k in range(8):
                if k % 2 == 0 or rnd.random() < 0.45:
                    mix(seg_bass(tri[0] - 12, int(0.5 * beat * SR)), b0 + k * 0.5, bass)
        if stab:
            for x in (0.0, 2.5):
                for m in tri:
                    mix(seg_pluck(m + 12, int(0.5 * beat * SR)), b0 + x, stab)
        if drums:
            for bt in range(4):
                if kick_all or bt in (0, 2):
                    mix(kick_seg, b0 + bt, drums)
                if bt in (1, 3):
                    mix(snare_seg, b0 + bt, drums * 0.6)
                for h in (0.0, 0.5):
                    mix(hat_seg, b0 + bt + h, drums * 0.35)
        if lead:
            if bar % 8 >= 4 and rnd.random() < 0.85:
                ph_notes = phrases[bar - 4]
            else:
                ph_notes = []
                chord = [d, d + 2, d + 4]
                for k, (off, dur) in enumerate(rnd.choice(LEAD_RHYTHMS[density])):
                    if k == 0 or rnd.random() < 0.3:
                        cands = [c + 7 * o for c in chord for o in (0, 1, 2)]
                        cur = min(cands, key=lambda c: abs(c - cur) + rnd.random() * 2)
                    else:
                        cur += rnd.choice([-1, 1, 1, -2, 2])
                    cur = max(6, min(13, cur))
                    ph_notes.append((off, dur, cur))
            phrases.append(ph_notes)
            for off, dur, dg in ph_notes:
                mix(seg_lead(deg(dg) + 12, int(dur * 0.95 * beat * SR)), b0 + off, lead)
        else:
            phrases.append([])

    # reverb (run over two loops so the tail wraps around smoothly)
    def comb(x, delay, g):
        y = x[:]
        for i in range(delay, len(y)):
            y[i] += g * y[i - delay]
        return y

    x2 = dry + dry
    wet = [0.0] * len(x2)
    for dly, g in ((0.0297, 0.80), (0.0371, 0.78), (0.0411, 0.76), (0.0437, 0.74)):
        wet = [a + b for a, b in zip(wet, comb(x2, int(dly * SR), g))]
    wet = wet[total:]
    rms_d = math.sqrt(sum(v * v for v in dry) / total) or 1.0
    rms_w = math.sqrt(sum(v * v for v in wet) / total) or 1.0
    wk = rev * rms_d * 1.2 / rms_w
    wet = [v * wk for v in wet]

    # stereo: right channel is delayed a touch for width
    d1, d2 = int(0.022 * SR), int(0.011 * SR)
    left = [a * 0.9 + b for a, b in zip(dry, wet)]
    rd = dry[-d1:] + dry[:-d1]
    rw = wet[-d2:] + wet[:-d2]
    right = [a * 0.9 + b for a, b in zip(rd, rw)]
    peak = max(max(map(abs, left)), max(map(abs, right))) or 1.0
    k = 0.8 * 32767 / peak
    data = [0] * (total * 2)
    data[0::2] = [int(v * k) for v in left]
    data[1::2] = [int(v * k) for v in right]
    return struct.pack("<%dh" % len(data), *data)


def make_all_music():
    wave = __import__('wave')
    os.makedirs(MUSIC_DIR, exist_ok=True)
    for i, name in enumerate(MUSIC_ORDER, 1):
        if music_file_exists(name):
            continue
        data = synth_track(seed=i, **MUSIC_SPECS[name])
        tmp = os.path.join(MUSIC_DIR, name + ".tmp")
        with wave.open(tmp, "wb") as f:
            f.setnchannels(2)
            f.setsampwidth(2)
            f.setframerate(SYNTH_SR)
            f.writeframes(data)
        os.replace(tmp, os.path.join(MUSIC_DIR, name + ".wav"))



def clamp(v, lo=0, hi=MAX_STAT):
    return max(lo, min(hi, v))


def rot(points, ang, cx, cy):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in points]


def new_game(name):
    return dict(
        name=name, hp=100, fuel=100.0, oxygen=100.0, credits=60,
        location=EARTH, inv={"Medkit": 2, "Oxygen Tank": 2},
        progress={p: 0 for p in ALL_WORLDS}, artifacts=[], surveyed=[],
        turns=0, kills=0, anomaly_done=False,
        stash={}, gifts=[], bounty=None, visited=[], ground={}, picked=0, pet=None,
        earth_boss_done=False, earth_boss_hp=None,
    )


# ------------------------------------------------------------------ game
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("ORBIT 2D")
        # fullscreen, scaled to fit your monitor (needs pygame 2; falls back to a window)
        self.fullscreen = True
        try:
            self.screen = pygame.display.set_mode((W, H), pygame.FULLSCREEN | pygame.SCALED)
        except (pygame.error, AttributeError):
            self.fullscreen = False
            self.screen = pygame.display.set_mode((W, H))
        self.cv = pygame.Surface((W, H))
        self.clock = pygame.time.Clock()
        self.f_xs = pygame.font.SysFont("arial", 14)
        self.f_s = pygame.font.SysFont("arial", 17)
        self.f_m = pygame.font.SysFont("arial", 22)
        self.f_l = pygame.font.SysFont("arial", 34, bold=True)
        self.f_xl = pygame.font.SysFont("arial", 96, bold=True)
        self.stars = [[random.random() * W, random.random() * H, random.choice([1, 1, 2, 3])]
                      for _ in range(170)]
        self.particles = []
        self.toasts = []
        self.crates = []
        self.crate_t = 0.0
        self.cam = [0.0, 0.0]
        self.shake = 0.0
        self.t = 0.0
        self.G = None
        self.mode = "title"
        self.scene = "space"
        self.menu = None
        self.pop = None
        self.cb = None
        self.pl = None
        self.eb = None
        self.near = None
        self.cause = ""
        self.end_info = None
        self.name_text = ""
        self.god = False
        self.admin_text = ""
        self.admin_err = False
        self.admin_back = "space"
        self.ship = dict(x=300, y=300, vx=0.0, vy=0.0, ang=-math.pi / 2)
        self.init_music()
        self.title_menu()

    # ------------------------------------------------------- state utils
    def has(self, item):
        return self.G["inv"].get(item, 0) > 0

    def add_item(self, item, n=1):
        self.G["inv"][item] = self.G["inv"].get(item, 0) + n

    def remove_item(self, item, n=1):
        self.G["inv"][item] = self.G["inv"].get(item, 0) - n
        if self.G["inv"][item] <= 0:
            del self.G["inv"][item]

    def toast(self, text, color=WHITE):
        self.toasts.append([text, color, 2.6])

    def take_damage(self, n, cause="your injuries"):
        if self.god:
            return 0
        if n <= 0:
            return 0
        if self.has("Shield Module"):
            n = max(1, int(n * 0.7))
        if self.G.get("pet") == "sparky":
            n = max(1, int(n * 0.85))
        self.G["hp"] -= n
        self.cause = cause
        self.shake = 0.3
        return n

    def spend_oxygen(self, n):
        G = self.G
        G["oxygen"] = clamp(G["oxygen"] - n)
        lines = []
        if G["oxygen"] <= 0:
            lines.append(("Oxygen empty! Your lungs burn.", RED))
            d = self.take_damage(15, "suffocation")
            lines.append((f"-{d} HP", RED))
        return lines

    def use_item(self, name):
        """Returns a (text, color) line, or None if you don't have it."""
        G = self.G
        if not self.has(name):
            return None
        if name == "Medkit":
            G["hp"] = clamp(G["hp"] + 40)
            line = ("You patch yourself up. +40 HP", GREEN)
        elif name == "Fuel Cell":
            G["fuel"] = clamp(G["fuel"] + 30)
            line = ("Fuel cell loaded. +30 fuel", YELLOW)
        else:
            G["oxygen"] = clamp(G["oxygen"] + 35)
            line = ("Fresh air. +35 oxygen", CYAN)
        self.remove_item(name)
        return line

    def apply_effect(self, e):
        """Applies an event result and returns display lines."""
        G = self.G
        lines = []
        if e["msg"]:
            lines.append((e["msg"], WHITE))
        if e["fuel"]:
            G["fuel"] = clamp(G["fuel"] + e["fuel"])
            lines.append((f"{e['fuel']:+d} fuel", GREEN if e["fuel"] > 0 else RED))
        if e["oxygen"]:
            G["oxygen"] = clamp(G["oxygen"] + e["oxygen"])
            lines.append((f"{e['oxygen']:+d} oxygen", GREEN if e["oxygen"] > 0 else RED))
        if e["credits"]:
            before = G["credits"]
            G["credits"] = max(0, G["credits"] + e["credits"])
            diff = G["credits"] - before
            lines.append((f"{diff:+d} credits", GREEN if diff > 0 else RED))
        if e["item"]:
            item = random.choice(e["item"]) if isinstance(e["item"], list) else e["item"]
            if item in PASSIVES and self.has(item):
                G["credits"] += ITEMS[item][0] // 2
                lines.append((f"You already own {item}; you sell the spare for {ITEMS[item][0] // 2} credits.", GREEN))
            else:
                self.add_item(item)
                lines.append((f"+ {item}", GREEN))
        if e["loot"]:
            loot = random.choice(PLANETS[G["location"]]["loot"])
            self.add_item(loot)
            lines.append((f"+ {loot} (worth ~{TREASURE[loot]} credits)", GREEN))
        if e["hp"] > 0:
            G["hp"] = clamp(G["hp"] + e["hp"])
            lines.append((f"+{e['hp']} HP", GREEN))
        elif e["hp"] < 0:
            d = self.take_damage(-e["hp"])
            lines.append((f"-{d} HP", RED))
        return lines

    # -------------------------------------------------------- save / load
    def save_game(self, quiet=False):
        if not self.G:
            return
        try:
            with open(SAVE_FILE, "w") as f:
                json.dump(self.G, f)
            if not quiet:
                self.toast("Game saved.", GREEN)
        except OSError:
            self.toast("Could not save.", RED)

    def load_game(self):
        try:
            with open(SAVE_FILE) as f:
                data = json.load(f)
            base = new_game(data.get("name", "Pilot"))
            base.update(data)
            for p in ALL_WORLDS:
                base["progress"].setdefault(p, 0)
            return base
        except (OSError, ValueError):
            return None

    def delete_save(self):
        try:
            if os.path.exists(SAVE_FILE):
                os.remove(SAVE_FILE)
        except OSError:
            pass

    # --------------------------------------------------- menu / popup api
    def set_menu(self, title, body, opts, bg=None, footer=None, panel=True):
        self.menu = dict(title=title, body=body, opts=opts, bg=bg or self.scene,
                         footer=footer or [], panel=panel)
        self.mode = "menu"

    def wrap_lines(self, lines):
        out = []
        for l in lines:
            if not l:
                continue
            text, color = (l, WHITE) if isinstance(l, str) else l
            for part in (textwrap.wrap(text, 80) or [""]):
                out.append((part, color))
        return out

    def popup(self, lines, then=None, bg=None, title=None):
        bg = bg or ("combat" if self.mode == "combat" else self.scene)
        self.pop = dict(lines=self.wrap_lines(lines), then=then, bg=bg, title=title)
        self.mode = "popup"

    def dismiss_popup(self):
        p = self.pop
        if self.G and self.G["hp"] <= 0:
            self.die()
            return
        self.mode = p["bg"] if p["bg"] in ("space", "planet", "combat") else "space"
        if p["then"]:
            p["then"]()

    def toggle_fullscreen(self):
        try:
            pygame.display.toggle_fullscreen()
            self.fullscreen = not self.fullscreen
        except pygame.error:
            try:
                flags = 0 if self.fullscreen else pygame.FULLSCREEN
                self.screen = pygame.display.set_mode((W, H), flags)
                self.fullscreen = not self.fullscreen
            except pygame.error:
                pass

    # ------------------------------------------------------------- music
    def init_music(self):
        self.music_ok = False
        self.music_muted = False
        self.music_vol = 0.5
        self.music_track = None
        self.music_pending = None
        self.music_retry = 0.0
        try:
            pygame.mixer.init()
            pygame.mixer.music.set_volume(self.music_vol)
            self.music_ok = True
        except pygame.error:
            return  # no audio device: the game just stays silent
        # make any missing tracks in a separate process so the game never lags
        if any(not music_file_exists(n) for n in MUSIC_ORDER):
            try:
                subprocess.Popen([sys.executable, os.path.abspath(__file__), "--make-music"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                pass

    def find_track(self, name):
        for ext in (".ogg", ".mp3", ".wav"):
            path = os.path.join(MUSIC_DIR, name + ext)
            if name and os.path.exists(path):
                return path
        return None

    def wanted_track(self):
        m = self.mode
        if m == "adminpw":
            m = self.admin_back
        if m in ("title", "name"):
            return "title"
        if m == "ending":
            return "ending"
        if m == "dead":
            return "dead"
        bg = m
        if m == "menu" and self.menu:
            bg = self.menu["bg"]
        elif m == "popup" and self.pop:
            bg = self.pop["bg"]
        if bg == "title":
            return "title"
        if bg == "boss":
            return "boss"
        if bg == "combat":
            return "finalboss" if (self.cb and self.cb.get("boss")) else "combat"
        if bg == "planet":
            return "earth" if (self.pl and self.pl["name"] == EARTH) else "planet"
        return "space"

    def update_music(self, dt):
        if not self.music_ok:
            return
        self.music_retry = max(0.0, self.music_retry - dt)
        want = self.wanted_track()
        if want == self.music_track:
            return
        if want != self.music_pending:
            self.music_pending = want
            self.music_retry = 0.0
        if self.music_retry > 0:
            return
        path = self.find_track(want) or self.find_track(MUSIC_FALLBACK.get(want, ""))
        if not path:
            # the generator may still be working: keep checking
            self.music_retry = 1.5
            try:
                pygame.mixer.music.stop()
            except pygame.error:
                pass
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play(-1, fade_ms=800)
        except pygame.error:
            pass
        self.music_track = want

    def music_key(self, k):
        if not self.music_ok:
            self.toast("No audio device found.", RED)
            return
        if k == pygame.K_n:
            self.music_muted = not self.music_muted
            self.toast("Music off" if self.music_muted else "Music on", GREY)
        elif k == pygame.K_MINUS:
            self.music_vol = max(0.0, round(self.music_vol - 0.1, 1))
            self.music_muted = False
            self.toast(f"Music volume {int(self.music_vol * 100)}%", GREY)
        else:
            self.music_vol = min(1.0, round(self.music_vol + 0.1, 1))
            self.music_muted = False
            self.toast(f"Music volume {int(self.music_vol * 100)}%", GREY)
        try:
            pygame.mixer.music.set_volume(0.0 if self.music_muted else self.music_vol)
        except pygame.error:
            pass

    # ------------------------------------------------------------- title
    def title_menu(self):
        opts = []
        saved = os.path.exists(SAVE_FILE)
        if saved:
            opts.append(("Continue", "", self.continue_game))
        opts.append(("New Game", "", self.start_name_entry))
        opts.append(("Quit", "", self.quit))
        self.mode = "menu"
        self.menu = dict(title="", body=[], opts=opts, bg="title", footer=[], panel=False)

    def start_session(self):
        self.crates = []
        for _ in range(14):
            self.spawn_crate()
        self.crate_t = 0.0
        self.toasts = []
        self.particles = []
        self.pl = None
        self.eb = None
        self.cb = None

    def continue_game(self):
        data = self.load_game()
        if not data:
            self.start_name_entry()
            return
        self.G = data
        if data.get("anomaly_done"):
            self.start_name_entry()
            return
        self.start_session()
        self.scene = "space"
        self.place_ship(data["location"] if data["location"] in BODIES else EARTH)
        self.mode = "space"

    def start_name_entry(self):
        self.name_text = ""
        self.mode = "name"

    def begin_new(self):
        self.G = new_game(self.name_text.strip() or "Pilot")
        self.start_session()
        self.scene = "space"
        self.place_ship(EARTH)
        self.save_game(quiet=True)
        self.popup([
            (f"Welcome aboard, {self.G['name']}.", YELLOW),
            "Earth is your home. Land there for a free bed, free fuel and the best prices.",
            "Four worlds hide ancient cores: Mars, Europa, Titan and Saturn. Ten more await exploring.",
            "Hold TAB for the map. Fly into floating crates and pick up supplies on the ground.",
            "Watch your HP, fuel and oxygen. Trade, talk to people, take bounties. Don't die.",
        ], bg="space", title="ORBIT 2D")

    def quit(self):
        if self.G and self.mode in ("space", "planet", "menu", "popup", "adminpw", "boss") and self.G["hp"] > 0 \
                and not self.G["anomaly_done"]:
            self.save_game(quiet=True)
        pygame.quit()
        sys.exit(0)

    # ------------------------------------------------------------- crates
    def spawn_crate(self):
        for _ in range(40):
            x, y = random.randint(150, WW - 150), random.randint(130, WH - 120)
            if all(math.hypot(x - bx, y - by) > r + 90 for bx, by, r in BODIES.values()):
                kind = random.choices(["Oxygen Tank", "Medkit", "Fuel Cell", "credits"], [34, 32, 20, 14])[0]
                self.crates.append([x, y, kind])
                return

    def collect(self, kind, where):
        """Gives a pickup to the player. where = 'space' or a planet name."""
        G = self.G
        G["picked"] = G.get("picked", 0) + 1
        double = G.get("pet") == "whiskers" and random.random() < 0.35
        for _ in range(2 if double else 1):
            if kind == "credits":
                amt = random.randint(8, 28)
                G["credits"] += amt
                self.toast(f"+{amt} credits", YELLOW)
            elif kind == "treasure":
                loot = random.choice(PLANETS[where]["loot"]) if where in PLANETS else random.choice(list(TREASURE))
                self.add_item(loot)
                self.toast(f"+ {loot} (~{TREASURE[loot]}cr)", MAGENTA)
            else:
                self.add_item(kind)
                col = {"Medkit": RED, "Oxygen Tank": CYAN, "Fuel Cell": YELLOW}.get(kind, WHITE)
                self.toast(f"+ {kind}", col)
        if double:
            self.toast("Whiskers found a spare!", YELLOW)
        self.check_bounty_toast()

    # ------------------------------------------------------------- bounty
    def bounty_progress(self, b):
        G = self.G
        if b["kind"] == "kill":
            v = G["kills"] - b["start"]
        elif b["kind"] == "scav":
            v = G.get("picked", 0) - b["start"]
        else:
            v = 1 if b.get("done") else 0
        return max(0, min(b["goal"], v))

    def check_bounty_toast(self):
        b = self.G.get("bounty")
        if b and not b.get("notified") and self.bounty_progress(b) >= b["goal"]:
            b["notified"] = True
            self.toast("Bounty complete! Claim it at a bounty board.", MAGENTA)

    # ------------------------------------------------------------- space
    def snap_cam(self):
        s = self.ship
        self.cam = [clamp(s["x"] - W / 2, 0, WW - W), clamp(s["y"] - H / 2, 0, WH - H)]

    def place_ship(self, loc):
        bx, by, r = BODIES[loc]
        y = by + r + 80
        if y > WH - 60:
            y = by - r - 80
        self.ship = dict(x=float(bx), y=float(y), vx=0.0, vy=0.0, ang=-math.pi / 2)
        self.snap_cam()

    def body_available(self, name):
        if name == ANOMALY:
            return len(self.G["artifacts"]) == len(PLANET_ORDER) and not self.G["anomaly_done"]
        return True

    def update_space(self, dt):
        s, G = self.ship, self.G
        keys = pygame.key.get_pressed()
        ax = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
        ay = int(keys[pygame.K_s] or keys[pygame.K_DOWN]) - int(keys[pygame.K_w] or keys[pygame.K_UP])
        boost = 1.3 if self.has("Jet Boosters") else 1.0
        top = 340 * boost
        if (ax or ay) and G["fuel"] > 0:
            l = math.hypot(ax, ay)
            ax, ay = ax / l, ay / l
            s["vx"] += ax * 560 * boost * dt
            s["vy"] += ay * 560 * boost * dt
            G["fuel"] = max(0.0, G["fuel"] - 4.0 * dt)
            for _ in range(2):
                a = s["ang"] + math.pi + random.uniform(-0.4, 0.4)
                self.particles.append([s["x"] - math.cos(s["ang"]) * 12, s["y"] - math.sin(s["ang"]) * 12,
                                       math.cos(a) * 90, math.sin(a) * 90, 0.0, 0.5,
                                       random.choice([(255, 180, 60), (255, 120, 40), (255, 230, 120)])])
        drag = max(0.0, 1 - 1.3 * dt)
        s["vx"] *= drag
        s["vy"] *= drag
        sp = math.hypot(s["vx"], s["vy"])
        if sp > top:
            s["vx"] *= top / sp
            s["vy"] *= top / sp
            sp = top
        s["x"] += s["vx"] * dt
        s["y"] += s["vy"] * dt
        if s["x"] < 20 or s["x"] > WW - 20:
            s["x"] = clamp(s["x"], 20, WW - 20)
            s["vx"] *= -0.4
        if s["y"] < 70 or s["y"] > WH - 50:
            s["y"] = clamp(s["y"], 70, WH - 50)
            s["vy"] *= -0.4
        if sp > 12:
            s["ang"] = math.atan2(s["vy"], s["vx"])
        self.snap_cam()
        # supply crates
        for c in list(self.crates):
            if math.hypot(s["x"] - c[0], s["y"] - c[1]) < 28:
                self.crates.remove(c)
                self.collect(c[2], "space")
        self.crate_t += dt
        if self.crate_t > 18:
            self.crate_t = 0.0
            if len(self.crates) < 16:
                self.spawn_crate()
        # out of fuel handling
        if G["fuel"] <= 0.01 and sp < 25:
            if self.has("Fuel Cell"):
                line = self.use_item("Fuel Cell")
                self.toast("Fuel ran dry. " + line[0], YELLOW)
            else:
                ex, ey, _ = BODIES[EARTH]
                sx, sy, _ = BODIES[STATION]
                if math.hypot(s["x"] - ex, s["y"] - ey) < 280 or math.hypot(s["x"] - sx, s["y"] - sy) < 200:
                    G["fuel"] = clamp(G["fuel"] + 15)
                    self.popup([("A dockmaster spots you drifting and tops up 15 fuel for free.", YELLOW)], bg="space")
                else:
                    fee = min(G["credits"], 40)
                    G["credits"] -= fee
                    G["fuel"] = clamp(G["fuel"] + 20)
                    G["location"] = EARTH
                    self.place_ship(EARTH)
                    self.popup([("You're out of fuel.", RED),
                                f"A passing tug hauls you home to Earth for {fee} credits.",
                                ("+20 fuel", GREEN)], bg="space")
                return
        # what is nearby
        self.near = None
        for name, (bx, by, r) in BODIES.items():
            if self.body_available(name) and math.hypot(s["x"] - bx, s["y"] - by) < r + 55:
                self.near = name
                break

    def interact_space(self):
        n = self.near
        if not n or not isinstance(n, str):
            return
        G = self.G
        if n == STATION:
            G["location"] = STATION
            self.save_game(quiet=True)
            self.station_menu()
        elif n == ANOMALY:
            self.finale_start()
        else:
            self.land(n)

    # ------------------------------------------------------------ planet
    def town_blockers(self, town):
        """Circles (x, y, r) where signals and pickups shouldn't spawn."""
        out = [(110, H - 110, 100)]
        if town:
            for b in town["buildings"]:
                out.append((b["x"] + b["w"] / 2, b["y"] + b["h"] / 2, max(b["w"], b["h"]) / 2 + 50))
            for n in town["npcs"]:
                out.append((n["x"], n["y"], 50))
        return out

    def spot_ok(self, p, blocked, extra=0):
        return all(math.hypot(p[0] - x, p[1] - y) > r + extra for x, y, r in blocked)

    def gen_ground(self, blocked):
        items = []
        for _ in range(20):
            p = (random.randint(40, W - 40), random.randint(90, H - 40))
            for _t in range(30):
                if self.spot_ok(p, blocked):
                    break
                p = (random.randint(40, W - 40), random.randint(90, H - 40))
            kind = random.choices(["Oxygen Tank", "Medkit", "Fuel Cell", "credits", "treasure"],
                                  [36, 32, 9, 12, 11])[0]
            items.append([p[0], p[1], kind])
        return items

    def to_planet(self):
        self.scene = "planet"
        self.mode = "planet"

    def land(self, name):
        G = self.G
        G["location"] = name
        G["turns"] += 1
        if name not in G["visited"]:
            G["visited"].append(name)
        b = G.get("bounty")
        if b and b["kind"] == "visit" and b["target"] == name:
            b["done"] = True
            self.check_bounty_toast()
        town = TOWNS.get(name)
        blocked = self.town_blockers(town)
        markers = []
        if name in PLANETS:
            done = G["progress"].get(name, 0)
            if done < MISSION_LENGTH:
                rng = random.Random(name + "spots")
                spots, tries = [], 0
                while len(spots) < MISSION_LENGTH and tries < 800:
                    tries += 1
                    p = (rng.randint(260, W - 80), rng.randint(130, H - 70))
                    if self.spot_ok(p, blocked) and all(math.hypot(p[0] - q[0], p[1] - q[1]) > 220 for q in spots):
                        spots.append(p)
                while len(spots) < MISSION_LENGTH:
                    spots.append((rng.randint(260, W - 80), rng.randint(300, H - 70)))
                markers = spots[done:]
            else:
                # roaming signals so you can keep hunting after the mission is done
                for _ in range(2):
                    p = (random.randint(260, W - 80), random.randint(130, H - 70))
                    for _t in range(30):
                        if self.spot_ok(p, blocked):
                            break
                        p = (random.randint(260, W - 80), random.randint(130, H - 70))
                    markers.append(p)
            gr = G["ground"].get(name)
            if not gr or G["turns"] - gr["turn"] >= 15:
                G["ground"][name] = dict(turn=G["turns"], items=self.gen_ground(blocked))
        self.pl = dict(name=name, x=130.0, y=float(H - 130), pad=(110, H - 110),
                       markers=markers, bg=self.make_planet_bg(name), o2_dmg=0.0, town=town,
                       pet_x=100.0, pet_y=float(H - 120))
        self.scene = "planet"
        self.mode = "planet"
        if name == EARTH and self.earth_boss_active():
            self.start_earth_boss()
        elif name == EARTH:
            self.popup([("Welcome home.", YELLOW),
                        "Your house, the market and the free refuel depot are right ahead.",
                        "Walk up to a building or person and press E."], bg="planet")
        else:
            lines = [(f"You land on {name}.", YELLOW), PLANETS[name]["blurb"]]
            if town:
                lines.append((f"{town['title']} has a shop and friendly faces.", CYAN))
            lines.append("Walk into the pulsing yellow signals. Grab supplies off the ground. "
                         "Return to the pad and press E to launch.")
            self.popup(lines, bg="planet")

    def make_planet_bg(self, name):
        st = PLANET_STYLE[name]
        s = pygame.Surface((W, H))
        s.fill(st["bg"])
        rng = random.Random(name)
        for _ in range(80):
            x, y, r = rng.randint(0, W), rng.randint(60, H), rng.randint(6, 36)
            pygame.draw.circle(s, st["a"], (x, y), r)
            pygame.draw.circle(s, st["b"], (x, y), r, 2)
        for _ in range(18):
            x, y = rng.randint(0, W), rng.randint(70, H)
            x2, y2 = x + rng.randint(-120, 120), y + rng.randint(-80, 80)
            pygame.draw.line(s, st["b"], (x, y), (x2, y2), 2)
        return s

    def rect_dist(self, b, px, py):
        dx = max(b["x"] - px, 0, px - (b["x"] + b["w"]))
        dy = max(b["y"] - py, 0, py - (b["y"] + b["h"]))
        return math.hypot(dx, dy)

    def update_planet(self, dt):
        p, G = self.pl, self.G
        keys = pygame.key.get_pressed()
        ax = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
        ay = int(keys[pygame.K_s] or keys[pygame.K_DOWN]) - int(keys[pygame.K_w] or keys[pygame.K_UP])
        if ax or ay:
            l = math.hypot(ax, ay)
            p["x"] = clamp(p["x"] + ax / l * 210 * dt, 25, W - 25)
            p["y"] = clamp(p["y"] + ay / l * 210 * dt, 80, H - 25)
        # your buddy trots along behind you
        p["pet_x"] += (p["x"] - 30 - p["pet_x"]) * min(1.0, 6 * dt)
        p["pet_y"] += (p["y"] + 8 - p["pet_y"]) * min(1.0, 6 * dt)
        # oxygen drain (Earth has breathable air)
        if p["name"] in PLANETS:
            slow = 0.6 if G.get("pet") == "bubbles" else 1.0
            G["oxygen"] = max(0.0, G["oxygen"] - 0.35 * PLANETS[p["name"]].get("drain", 1.0) * slow * dt)
        if G["oxygen"] <= 0:
            p["o2_dmg"] += dt
            if p["o2_dmg"] >= 2.5:
                p["o2_dmg"] = 0.0
                d = self.take_damage(6, "suffocation")
                self.toast(f"Out of oxygen! -{d} HP", RED)
        # ground pickups
        gr = G["ground"].get(p["name"])
        if gr:
            for it in list(gr["items"]):
                if math.hypot(p["x"] - it[0], p["y"] - it[1]) < 26:
                    gr["items"].remove(it)
                    self.collect(it[2], p["name"])
        # what is nearby
        self.near = None
        px, py = p["pad"]
        if math.hypot(p["x"] - px, p["y"] - py) < 70:
            self.near = ("pad", None)
        elif p["town"]:
            for b in p["town"]["buildings"]:
                if self.rect_dist(b, p["x"], p["y"]) < 45:
                    self.near = ("building", b)
                    break
            if not self.near:
                for n in p["town"]["npcs"]:
                    if math.hypot(p["x"] - n["x"], p["y"] - n["y"]) < 50:
                        self.near = ("npc", n)
                        break
        # touching a signal?
        for m in list(p["markers"]):
            if math.hypot(p["x"] - m[0], p["y"] - m[1]) < 34:
                p["markers"].remove(m)
                self.encounter(p["name"])
                return

    def interact_planet(self):
        n = self.near
        if not n or not isinstance(n, tuple):
            return
        kind, obj = n
        if kind == "pad":
            self.launch()
        elif kind == "building":
            self.enter_building(obj)
        elif kind == "npc":
            self.talk(obj)

    def launch(self):
        name = self.pl["name"]
        self.place_ship(name)
        self.scene = "space"
        self.mode = "space"
        self.near = None
        self.save_game(quiet=True)

    def encounter(self, planet):
        G = self.G
        G["turns"] += 1
        if G["progress"].get(planet, 0) < MISSION_LENGTH:
            G["progress"][planet] = G["progress"].get(planet, 0) + 1
        lines = self.spend_oxygen(8)
        if G["hp"] <= 0:
            self.popup(lines, bg="planet")
            return
        roll = random.random()
        if roll < 0.35:
            self.start_combat(random.choice(PLANETS[planet]["enemies"]), pre=lines)
        elif roll < 0.50:
            self.popup([("You spot something glinting in the dust and pick it up.", WHITE)]
                       + self.apply_effect(E("", loot=True)) + lines,
                       then=self.back_to_planet, bg="planet")
        else:
            self.run_event(planet, lines)

    def back_to_planet(self):
        self.mode = "planet"
        self.scene = "planet"
        self.check_mission()

    def check_mission(self):
        G = self.G
        p = self.pl["name"]
        if p not in PLANETS or G["progress"].get(p, 0) < MISSION_LENGTH:
            return
        if p in PLANET_ORDER and p not in G["artifacts"]:
            G["artifacts"].append(p)
            G["credits"] += 50
            lines = [(f"MISSION COMPLETE: {p}!", MAGENTA),
                     f"You recover the {p} Core. It hums with strange energy.",
                     ("+50 credits bonus", GREEN)]
            if len(G["artifacts"]) == len(PLANET_ORDER):
                lines.append(("All four cores resonate. A new signal appears on your nav: THE ANOMALY.", YELLOW))
                lines.append(("ALERT: an invader is attacking Earth! Fly home and defend it.", RED))
            self.popup(lines, bg="planet")
        elif p not in PLANET_ORDER and p not in G["surveyed"]:
            G["surveyed"].append(p)
            G["credits"] += 60
            loot = random.choice(PLANETS[p]["loot"])
            self.add_item(loot)
            self.add_item("Medkit")
            self.popup([(f"SURVEY COMPLETE: {p}!", MAGENTA),
                        "You chart the area and file your report.",
                        ("+60 credits", GREEN), (f"+ {loot}", GREEN), ("+ Medkit", GREEN)], bg="planet")

    def run_event(self, planet, pre_lines):
        ev = random.choice(PLANETS[planet]["events"])
        scan = self.has("Scanner")
        bonus = 0.15 if scan else 0.0
        opts = []
        for label, (chance, win, lose) in ev["choices"].items():
            hint = f"scanner: ~{int(min(0.95, chance + bonus) * 100)}% success" if scan and chance < 1.0 else ""

            def cb(label=label, chance=chance, win=win, lose=lose):
                c = chance if chance >= 1.0 else min(0.95, chance + bonus)
                lines = self.apply_effect(win if random.random() < c else lose)
                self.popup(lines + pre_lines, then=self.back_to_planet, bg="planet")
            opts.append((label, hint, cb))
        self.set_menu(planet.upper(), [ev["text"]], opts, bg="planet")

    # ------------------------------------------------------------ towns
    def enter_building(self, b):
        name = self.pl["name"]
        town = TOWNS[name]
        k = b["kind"]
        if k == "home":
            self.home_menu()
        elif k == "shop":
            self.shop_main(name, self.to_planet)
        elif k == "fuel":
            self.refuel_menu(town["fuel_price"], self.to_planet, town["title"])
        elif k == "cantina":
            self.cantina_menu(self.to_planet)
        elif k == "board":
            self.board_menu(self.to_planet)
        elif k == "pets":
            self.pet_menu(self.to_planet)

    def talk(self, npc):
        G = self.G
        lines = [(npc["name"], npc["color"]), random.choice(npc["lines"])]
        gift = npc.get("gift")
        if gift and npc["id"] not in G["gifts"]:
            G["gifts"].append(npc["id"])
            if gift[0] == "item":
                self.add_item(gift[1], gift[2])
                lines.append((f"They hand you {gift[2]}x {gift[1]}.", GREEN))
            else:
                G["credits"] += gift[1]
                lines.append((f"They slip you {gift[1]} credits.", GREEN))
        self.popup(lines, bg="planet")

    # --- home
    def home_menu(self, note=None):
        self.set_menu("HOME", ["Your quarters on Earth. Safe, warm, and free."],
                      [("Sleep (free, full HP and oxygen)", "", self.home_sleep),
                       ("Stash", "", self.stash_menu),
                       ("Trophy shelf", "", self.trophy),
                       ("Leave", "", self.to_planet)],
                      bg="planet", footer=[note] if note else [])

    def home_sleep(self):
        G = self.G
        G["hp"] = MAX_STAT
        G["oxygen"] = float(MAX_STAT)
        G["turns"] += 1
        self.save_game(quiet=True)
        self.home_menu(("You sleep like a log. HP and oxygen restored. Game saved.", GREEN))

    def stash_menu(self, note=None):
        G = self.G
        st = G["stash"]
        total = sum(st.values())
        body = [f"Stash holds {total} item{'s' if total != 1 else ''}."]
        if st:
            body.append(", ".join(f"{k} x{v}" for k, v in sorted(st.items())[:6]) + ("..." if len(st) > 6 else ""))
        self.set_menu("STASH", body,
                      [("Deposit all treasure", "", self.stash_treasure),
                       ("Deposit all consumables", "", self.stash_consumables),
                       ("Withdraw everything", "", self.stash_withdraw),
                       ("Back", "", self.home_menu)],
                      bg="planet", footer=[note] if note else [])

    def stash_treasure(self):
        G = self.G
        n = 0
        for i in [i for i in G["inv"] if i in TREASURE]:
            c = G["inv"][i]
            self.remove_item(i, c)
            G["stash"][i] = G["stash"].get(i, 0) + c
            n += c
        self.stash_menu((f"Stored {n} treasure." if n else "No treasure to store.", GREEN if n else GREY))

    def stash_consumables(self):
        G = self.G
        n = 0
        for i in CONSUMABLES:
            c = G["inv"].get(i, 0)
            if c:
                self.remove_item(i, c)
                G["stash"][i] = G["stash"].get(i, 0) + c
                n += c
        self.stash_menu((f"Stored {n} consumables." if n else "Nothing to store.", GREEN if n else GREY))

    def stash_withdraw(self):
        G = self.G
        n = 0
        for i, c in list(G["stash"].items()):
            self.add_item(i, c)
            n += c
        G["stash"] = {}
        self.stash_menu((f"Took back {n} items." if n else "The stash is empty.", GREEN if n else GREY))

    def trophy(self):
        G = self.G
        self.popup([("TROPHY SHELF", YELLOW),
                    f"Cores recovered: {len(G['artifacts'])}/{len(PLANET_ORDER)}",
                    f"Worlds visited: {len([v for v in G['visited'] if v in ALL_WORLDS])}/{len(ALL_WORLDS)}",
                    f"Surveys filed: {len(G['surveyed'])}",
                    ("Earth Defender: Overlord Vorg slain!", GREEN) if G.get("earth_boss_done")
                    else "Earth Defender: not yet",
                    f"Creatures defeated: {G['kills']}   Turns: {G['turns']}"],
                   then=self.home_menu, bg="planet")

    # --- fuel
    def refuel_menu(self, price, exit_cb, where, note=None):
        G = self.G
        free = price <= 0
        body = [f"Fuel {int(G['fuel'])}/100   Oxygen {int(G['oxygen'])}/100",
                "Price: FREE for everyone!" if free else f"Price: {price:.1f} credits per fuel unit   (you have {G['credits']})"]
        self.set_menu(where.upper() + " - REFUEL", body,
                      [("Fill the tank" + (" and top up oxygen" if free else ""), "",
                        lambda: self.do_refuel(price, exit_cb, where)),
                       ("Leave", "", exit_cb)],
                      footer=[note] if note else [])

    def do_refuel(self, price, exit_cb, where):
        G = self.G
        need = MAX_STAT - G["fuel"]
        if price <= 0:
            G["fuel"] = 100.0
            G["oxygen"] = 100.0
            self.refuel_menu(price, exit_cb, where, ("Tank full, oxygen topped up. On the house!", GREEN))
            return
        if need < 1:
            self.refuel_menu(price, exit_cb, where, ("Your tank is already full.", GREY))
            return
        afford = G["credits"] / price
        units = min(need, afford)
        if units < 1:
            self.refuel_menu(price, exit_cb, where, ("You can't afford any fuel.", RED))
            return
        cost = int(math.ceil(units * price))
        G["credits"] = max(0, G["credits"] - cost)
        G["fuel"] = min(100.0, G["fuel"] + units)
        self.refuel_menu(price, exit_cb, where, (f"Filled up {int(units)} fuel for {cost} credits.", GREEN))

    # --- cantina
    def cantina_menu(self, exit_cb, note=None):
        G = self.G
        self.set_menu("CANTINA", [f"Credits: {G['credits']}"],
                      [("Hot meal (+30 HP, +30 oxygen)", "15 credits", lambda: self.cantina_meal(exit_cb)),
                       ("Listen for rumors", "free", lambda: self.cantina_rumor(exit_cb)),
                       ("Leave", "", exit_cb)],
                      footer=[note] if note else [])

    def cantina_meal(self, exit_cb):
        G = self.G
        if G["credits"] < 15:
            self.cantina_menu(exit_cb, ("You can't afford a meal.", RED))
        elif G["hp"] >= MAX_STAT and G["oxygen"] >= MAX_STAT:
            self.cantina_menu(exit_cb, ("You're stuffed already.", GREY))
        else:
            G["credits"] -= 15
            G["hp"] = clamp(G["hp"] + 30)
            G["oxygen"] = clamp(G["oxygen"] + 30)
            self.cantina_menu(exit_cb, ("Delicious. +30 HP, +30 oxygen.", GREEN))

    def cantina_rumor(self, exit_cb):
        self.popup([("A patron leans over...", YELLOW), random.choice(RUMORS)],
                   then=lambda: self.cantina_menu(exit_cb))

    # --- pet shop
    def pet_menu(self, exit_cb, note=None):
        G = self.G
        cur = PETS.get(G.get("pet"))
        body = [f"Credits: {G['credits']}",
                f"Your buddy: {cur['name']} the {cur['species']}" if cur else "You don't have a buddy yet."]
        opts = []
        for pid, pet in PETS.items():
            tag = "  (yours)" if G.get("pet") == pid else ""
            opts.append((f"{pet['name']} the {pet['species']}{tag}", f"{pet['price']}cr  {pet['desc']}",
                         lambda i=pid: self.adopt_pet(exit_cb, i)))
        if cur:
            opts.append(("Play with your buddy", "free", lambda: self.play_pet(exit_cb)))
            opts.append(("Rehome your buddy", "", lambda: self.rehome_pet(exit_cb)))
        opts.append(("Leave", "", exit_cb))
        self.set_menu("SPACE BUDDY PET SHOP", body, opts, footer=[note] if note else [])

    def adopt_pet(self, exit_cb, pid):
        G = self.G
        pet = PETS[pid]
        if G.get("pet") == pid:
            self.pet_menu(exit_cb, (f"{pet['name']} is already your buddy.", GREY))
        elif G["credits"] < pet["price"]:
            self.pet_menu(exit_cb, ("Not enough credits.", RED))
        else:
            G["credits"] -= pet["price"]
            G["pet"] = pid
            self.pet_menu(exit_cb, (f"{pet['name']} the {pet['species']} is yours! They follow you everywhere.", GREEN))

    def play_pet(self, exit_cb):
        pet = PETS[self.G["pet"]]
        self.popup([(pet["name"], pet["color"]), random.choice(PET_PLAY).format(n=pet["name"])],
                   then=lambda: self.pet_menu(exit_cb))

    def rehome_pet(self, exit_cb):
        pet = PETS[self.G["pet"]]
        self.G["pet"] = None
        self.pet_menu(exit_cb, (f"{pet['name']} goes to a loving home. You can adopt again anytime.", GREY))

    # --- bounty board
    def board_menu(self, exit_cb, note=None):
        G = self.G
        b = G.get("bounty")
        opts = []
        if not b:
            body = ["No active bounty. Take one and earn some credits."]
            opts.append(("Take a new bounty", "", lambda: self.take_bounty(exit_cb)))
        else:
            prog = self.bounty_progress(b)
            body = [f"BOUNTY: {b['desc']}", f"Progress {prog}/{b['goal']}   Reward {b['reward']} credits + Medkit"]
            if prog >= b["goal"]:
                opts.append(("Claim reward", "", lambda: self.claim_bounty(exit_cb)))
            opts.append(("Abandon bounty", "", lambda: self.abandon_bounty(exit_cb)))
        opts.append(("Leave", "", exit_cb))
        self.set_menu("BOUNTY BOARD", body, opts, footer=[note] if note else [])

    def take_bounty(self, exit_cb):
        G = self.G
        kind = random.choice(["kill", "scav", "visit"])
        if kind == "kill":
            goal = random.randint(3, 6)
            b = dict(kind="kill", goal=goal, start=G["kills"], reward=60 + goal * 25,
                     desc=f"Defeat {goal} creatures on any world.")
        elif kind == "scav":
            goal = random.randint(8, 14)
            b = dict(kind="scav", goal=goal, start=G.get("picked", 0), reward=50 + goal * 8,
                     desc=f"Scavenge {goal} pickups (ground items or space crates).")
        else:
            target = random.choice([w for w in ALL_WORLDS if w != G["location"]])
            b = dict(kind="visit", goal=1, target=target, start=0, done=False,
                     reward=110 + ALL_WORLDS.index(target) * 12, desc=f"Land on {target}.")
        b["notified"] = False
        G["bounty"] = b
        self.board_menu(exit_cb, ("Bounty accepted.", GREEN))

    def claim_bounty(self, exit_cb):
        G = self.G
        b = G["bounty"]
        G["credits"] += b["reward"]
        self.add_item("Medkit")
        G["bounty"] = None
        self.board_menu(exit_cb, (f"Paid out {b['reward']} credits and a Medkit.", GREEN))

    def abandon_bounty(self, exit_cb):
        self.G["bounty"] = None
        self.board_menu(exit_cb, ("Bounty dropped.", GREY))

    # ------------------------------------------------------------ combat
    def start_combat(self, enemy, boss=False, pre=None):
        self.cb = dict(enemy=enemy, hp=enemy["hp"], turn=0, defending=False, boss=boss,
                       log=[(f"{enemy['name']} attacks!" if not boss else f"{enemy['name']} rises from the dark!", RED)]
                       + (pre or []),
                       floats=[], flash=0.0)
        self.mode = "combat"

    def cb_log(self, text, color=WHITE):
        self.cb["log"].append((text, color))
        self.cb["log"] = self.cb["log"][-6:]

    def cb_float(self, text, color, x, y):
        self.cb["floats"].append([text, color, x, y, 1.0])

    def combat_action(self, act):
        cb, G = self.cb, self.G
        e = cb["enemy"]
        cb["turn"] += 1
        if act == "Attack":
            dmg = random.randint(10, 18)
            if self.has("LazerX100"):
                dmg += 12
            if self.has("Plasma Rifle"):
                dmg += 22
            if G.get("pet") == "pip":
                dmg += 6
            if random.random() < 0.12:
                dmg *= 2
                self.cb_log("CRITICAL HIT!", YELLOW)
            cb["hp"] -= dmg
            cb["flash"] = 0.15
            self.cb_log(f"You hit for {dmg}.", GREEN)
            self.cb_float(f"-{dmg}", YELLOW, W // 2 + random.randint(-40, 40), 220)
        elif act == "Defend":
            cb["defending"] = True
            self.cb_log("You brace behind your suit and ready a counter.", CYAN)
        elif act == "Medkit":
            line = self.use_item("Medkit")
            if line:
                self.cb_log(line[0], line[1])
            else:
                self.cb_log("No medkits! The enemy gets a free swing.", RED)
        elif act == "Flee":
            if random.random() < 0.5:
                G["fuel"] = clamp(G["fuel"] - 5)
                self.popup([("You break away and escape!", GREEN), ("-5 fuel", RED)],
                           then=self.back_to_planet, bg="planet")
                return
            self.cb_log("You can't get away!", RED)
        if cb["hp"] <= 0:
            self.combat_win()
            return
        # enemy turn
        lo, hi = e["dmg"]
        dmg = random.randint(lo, hi)
        if cb["boss"] and cb["turn"] % 3 == 0:
            dmg = int(dmg * 1.7)
            self.cb_log("The Void Titan unleashes a crushing blast!", MAGENTA)
        if cb["defending"]:
            dmg //= 2
            cb["defending"] = False
            cb["hp"] -= 8
            self.cb_log("You counter for 8 damage.", GREEN)
            if cb["hp"] <= 0:
                self.combat_win()
                return
        d = self.take_damage(dmg, f"the {e['name']}")
        self.cb_log(f"{e['name']} hits you for {d}.", RED)
        self.cb_float(f"-{d}", RED, 220, 400)
        if G["hp"] <= 0:
            self.die()

    def combat_win(self):
        G, cb = self.G, self.cb
        e = cb["enemy"]
        G["kills"] += 1
        lines = [(f"{e['name']} defeated!", GREEN)]
        if e["reward"]:
            reward = int(e["reward"] * (1.25 if G.get("pet") == "nugget" else 1.0))
            G["credits"] += reward
            lines.append((f"+{reward} credits", GREEN))
            if random.random() < 0.65:
                drop = random.choices(CONSUMABLES, [34, 20, 46])[0]  # medkit, fuel cell, oxygen
                self.add_item(drop)
                lines.append((f"Dropped: {drop}", GREEN))
                if random.random() < 0.4:
                    drop2 = random.choice(["Oxygen Tank", "Medkit"])
                    self.add_item(drop2)
                    lines.append((f"Dropped: {drop2}", GREEN))
        self.check_bounty_toast()
        if cb["boss"]:
            lines += ["The Void Titan breaks apart into light.",
                      "In the silence, the cores float before you and the Anomaly opens like a door."]
            self.popup(lines, then=self.ending_choice, bg="combat")
        else:
            self.popup(lines, then=self.back_to_planet, bg="planet")

    # --------------------------------------------------------- earth boss
    def earth_boss_active(self):
        G = self.G
        return bool(G) and len(G["artifacts"]) == len(PLANET_ORDER) and not G.get("earth_boss_done")

    @staticmethod
    def eb_phase(hp):
        f = hp / BOSS_MAXHP
        return 1 if f > 0.66 else 2 if f > 0.33 else 3

    def start_earth_boss(self):
        G = self.G
        hp = float(G.get("earth_boss_hp") or BOSS_MAXHP)
        self.eb = dict(
            t=0.0, intro=2.0, cd=2.2, shoot_cd=0.0, dash_t=0.0, dash_cd=0.0, dash_dir=(1.0, 0.0),
            inv=0.0, med_cd=0.0, charge=None, bdash=None, spiral=None,
            boss=dict(x=720.0, y=300.0, hp=hp, r=64, flash=0.0, phase=self.eb_phase(hp), roar=0.0, glow=0.0),
            shots=[], bullets=[], zones=[], drones=[], drops=[], fx=[], floats=[], sched=[],
            banner=["EARTH IS UNDER ATTACK!", 3.0],
        )
        p = self.pl
        p["x"], p["y"] = 130.0, float(H - 190)
        self.near = None
        self.scene = "planet"
        self.mode = "boss"

    def eb_ring(self, x, y, maxr, color, life=0.5, width=4):
        self.eb["fx"].append([x, y, maxr, life, life, color, width])

    def eb_bullet(self, x, y, ang, speed, dmg, r=7, color=(255, 90, 90)):
        self.eb["bullets"].append([x, y, math.cos(ang) * speed, math.sin(ang) * speed, dmg, 6.0, r, color])

    def eb_ring_shot(self, n, off, speed=190, dmg=12):
        b = self.eb["boss"]
        for i in range(n):
            self.eb_bullet(b["x"], b["y"], off + 2 * math.pi * i / n, speed, dmg, 7, (255, 90, 110))

    def eb_aimed_shot(self):
        eb, p = self.eb, self.pl
        b = eb["boss"]
        ang = math.atan2(p["y"] - b["y"], p["x"] - b["x"]) + random.uniform(-0.1, 0.1)
        self.eb_bullet(b["x"], b["y"], ang, 340, 14, 7, (255, 200, 80))

    def eb_shot_damage(self):
        G = self.G
        d = 14
        if self.has("LazerX100"):
            d += 6
        if self.has("Plasma Rifle"):
            d += 10
        if G.get("pet") == "pip":
            d += 4
        return d + random.randint(-2, 3)

    def eb_hurt(self, dmg):
        eb, p = self.eb, self.pl
        if eb["inv"] > 0:
            return
        d = self.take_damage(dmg, BOSS_NAME.title())
        eb["inv"] = 0.55
        self.shake = max(self.shake, 0.25)
        eb["floats"].append([f"-{d}", RED, p["x"], p["y"] - 26, 0.9])
        if self.G["hp"] <= 0:
            self.die()

    def eb_dash(self):
        eb, p = self.eb, self.pl
        if not eb or eb["dash_cd"] > 0 or eb["dash_t"] > 0:
            return
        keys = pygame.key.get_pressed()
        ax = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
        ay = int(keys[pygame.K_s] or keys[pygame.K_DOWN]) - int(keys[pygame.K_w] or keys[pygame.K_UP])
        if not (ax or ay):
            mx, my = pygame.mouse.get_pos()
            ax, ay = mx - p["x"], my - p["y"]
        l = math.hypot(ax, ay) or 1
        eb["dash_dir"] = (ax / l, ay / l)
        eb["dash_t"] = 0.18
        eb["dash_cd"] = 1.3
        eb["inv"] = max(eb["inv"], 0.32)

    def eb_medkit(self):
        eb = self.eb
        if eb["med_cd"] > 0:
            self.toast("Medkit still cooling down...", GREY)
            return
        line = self.use_item("Medkit")
        if line:
            eb["med_cd"] = 6.0
        self.toast(line[0] if line else "You have no Medkit.", line[1] if line else RED)

    def eb_flee(self):
        self.eb = None
        self.launch()
        self.toast("You flee! The invader is still down there...", RED)

    def eb_victory(self):
        G = self.G
        G["earth_boss_done"] = True
        G["earth_boss_hp"] = 0
        G["credits"] += 500
        self.add_item("Medkit", 3)
        self.add_item("Oxygen Tank", 3)
        G["hp"] = clamp(G["hp"] + 30)
        self.eb = None
        self.near = None
        self.save_game(quiet=True)
        self.popup([(f"{BOSS_NAME} FALLS!", YELLOW),
                    "The armor cracks, the core fades, and the invader collapses into scrap.",
                    "Earth cheers. People pour back into the streets.",
                    ("+500 credits", GREEN), ("+3 Medkits, +3 Oxygen Tanks", GREEN),
                    ("Earth Defender trophy added to your shelf.", MAGENTA)],
                   then=self.to_planet, bg="planet")

    def eb_attack(self):
        eb, p = self.eb, self.pl
        b = eb["boss"]
        ph = b["phase"]
        pool = ["burst", "aimed", "slam"]
        if ph >= 2:
            pool += ["charge", "aimed", "slam"]
        if ph >= 3:
            pool += ["spiral", "burst", "charge"]
            if len(eb["drones"]) < 3:
                pool += ["summon", "summon"]
        choice = random.choice(pool)
        base = [2.4, 1.9, 1.5][ph - 1]
        S = eb["sched"]
        if choice == "burst":
            b["glow"] = 0.6
            n = 12 + ph * 4
            for when, off in [(0.6, 0.0), (1.1, math.pi / n), (1.6, 0.0)][:ph]:
                S.append([when, lambda off=off, n=n: self.eb_ring_shot(n, off)])
            eb["cd"] = base + 0.6 * ph
        elif choice == "aimed":
            b["glow"] = 0.5
            n = 3 + ph * 2
            for i in range(n):
                S.append([0.5 + i * 0.13, self.eb_aimed_shot])
            eb["cd"] = base + 0.5 + n * 0.13
        elif choice == "slam":
            k = 2 + ph
            for i in range(k):
                if i == 0:
                    x, y = p["x"], p["y"]
                else:
                    x = clamp(p["x"] + random.randint(-170, 170), 60, W - 60)
                    y = clamp(p["y"] + random.randint(-170, 170), 110, H - 50)
                t = 1.0 + i * 0.28
                eb["zones"].append(dict(x=x, y=y, r=78, t=t, max=t, dmg=30))
            b["glow"] = 0.5
            eb["cd"] = base + 1.4 + k * 0.28
        elif choice == "charge":
            dx, dy = p["x"] - b["x"], p["y"] - b["y"]
            l = math.hypot(dx, dy) or 1
            eb["charge"] = dict(t=0.85, dx=dx / l, dy=dy / l)
        elif choice == "summon":
            for _ in range(2):
                eb["drones"].append(dict(x=b["x"] + random.randint(-80, 80), y=b["y"] + random.randint(-60, 60),
                                         hp=45.0, flash=0.0))
            b["glow"] = 0.6
            eb["cd"] = base + 1.0
        else:  # spiral
            eb["spiral"] = dict(t=2.6, acc=0.0, ang=random.uniform(0, 6.28))
            b["glow"] = 0.4
            eb["cd"] = base + 2.8

    def eb_boss_ai(self, dt):
        eb, p = self.eb, self.pl
        b = eb["boss"]
        ph = self.eb_phase(b["hp"])
        if ph != b["phase"]:
            b["phase"] = ph
            b["roar"] = 1.6
            eb["bullets"].clear()
            eb["zones"].clear()
            eb["sched"].clear()
            eb["charge"] = None
            eb["bdash"] = None
            eb["spiral"] = None
            eb["cd"] = 2.0
            eb["banner"] = [f"PHASE {ph}", 1.8]
            self.shake = max(self.shake, 0.5)
            self.eb_ring(b["x"], b["y"], 320, (255, 120, 120), 0.8, 8)
        if b["roar"] > 0:
            b["roar"] -= dt
            return
        for item in list(eb["sched"]):
            item[0] -= dt
            if item[0] <= 0:
                eb["sched"].remove(item)
                item[1]()
        sp = eb["spiral"]
        if sp:
            sp["t"] -= dt
            sp["acc"] -= dt
            while sp["acc"] <= 0:
                sp["acc"] += 0.07
                sp["ang"] += 0.38
                for off in (0.0, math.pi):
                    self.eb_bullet(b["x"], b["y"], sp["ang"] + off, 215, 9, 6, (255, 140, 60))
            if sp["t"] <= 0:
                eb["spiral"] = None
        speed = [70, 90, 115][ph - 1]
        if eb["bdash"]:
            d = eb["bdash"]
            d["t"] -= dt
            b["x"] = clamp(b["x"] + d["dx"] * 780 * dt, 70, W - 70)
            b["y"] = clamp(b["y"] + d["dy"] * 780 * dt, 140, H - 70)
            if d["t"] <= 0:
                eb["bdash"] = None
                eb["cd"] = 1.2
        elif eb["charge"]:
            c = eb["charge"]
            c["t"] -= dt
            b["glow"] = 0.2
            if c["t"] <= 0:
                eb["bdash"] = dict(t=0.55, dx=c["dx"], dy=c["dy"])
                eb["charge"] = None
                self.shake = max(self.shake, 0.2)
        else:
            if not eb["spiral"]:
                dx, dy = p["x"] - b["x"], p["y"] - b["y"]
                dist = math.hypot(dx, dy) or 1
                if dist > 170:
                    b["x"] += dx / dist * speed * dt
                    b["y"] += dy / dist * speed * dt
            eb["cd"] -= dt
            if eb["cd"] <= 0:
                self.eb_attack()

    def eb_hazards(self, dt):
        eb, p = self.eb, self.pl
        b = eb["boss"]
        # slam zones
        for z in list(eb["zones"]):
            z["t"] -= dt
            if z["t"] <= 0:
                eb["zones"].remove(z)
                self.eb_ring(z["x"], z["y"], z["r"] + 20, (255, 150, 60), 0.45, 6)
                self.shake = max(self.shake, 0.18)
                if math.hypot(p["x"] - z["x"], p["y"] - z["y"]) < z["r"] + 10:
                    self.eb_hurt(z["dmg"])
                    if self.mode != "boss":
                        return
        # boss bullets
        for bl in list(eb["bullets"]):
            bl[0] += bl[2] * dt
            bl[1] += bl[3] * dt
            bl[5] -= dt
            if eb["inv"] <= 0 and math.hypot(bl[0] - p["x"], bl[1] - p["y"]) < bl[6] + 13:
                eb["bullets"].remove(bl)
                self.eb_hurt(bl[4])
                if self.mode != "boss":
                    return
            elif bl[5] <= 0 or not (-60 < bl[0] < W + 60 and -60 < bl[1] < H + 60):
                eb["bullets"].remove(bl)
        # drones
        for d in list(eb["drones"]):
            d["flash"] = max(0.0, d["flash"] - dt)
            if d["hp"] <= 0:
                eb["drones"].remove(d)
                self.eb_ring(d["x"], d["y"], 40, (255, 200, 100), 0.35, 4)
                if random.random() < 0.35:
                    eb["drops"].append([d["x"], d["y"], 8.0])
                continue
            dx, dy = p["x"] - d["x"], p["y"] - d["y"]
            l = math.hypot(dx, dy) or 1
            d["x"] += dx / l * 125 * dt
            d["y"] += dy / l * 125 * dt
            if l < 24 and eb["inv"] <= 0:
                d["hp"] = 0
                self.eb_hurt(10)
                if self.mode != "boss":
                    return
        # heal orbs dropped by drones
        for o in list(eb["drops"]):
            o[2] -= dt
            if math.hypot(p["x"] - o[0], p["y"] - o[1]) < 26:
                eb["drops"].remove(o)
                self.G["hp"] = clamp(self.G["hp"] + 14)
                self.toast("+14 HP", GREEN)
            elif o[2] <= 0:
                eb["drops"].remove(o)
        # body contact
        if eb["intro"] <= 0 and eb["inv"] <= 0 and math.hypot(p["x"] - b["x"], p["y"] - b["y"]) < b["r"] + 14:
            self.eb_hurt(32 if eb["bdash"] else 20)
            if self.mode != "boss":
                return
            dx, dy = p["x"] - b["x"], p["y"] - b["y"]
            l = math.hypot(dx, dy) or 1
            p["x"] = clamp(p["x"] + dx / l * 90, 25, W - 25)
            p["y"] = clamp(p["y"] + dy / l * 90, 80, H - 25)

    def update_boss(self, dt):
        eb, p, G = self.eb, self.pl, self.G
        b = eb["boss"]
        eb["t"] += dt
        for k in ("shoot_cd", "dash_cd", "inv", "med_cd"):
            eb[k] = max(0.0, eb[k] - dt)
        b["flash"] = max(0.0, b["flash"] - dt)
        b["glow"] = max(0.0, b["glow"] - dt)
        if eb["banner"]:
            eb["banner"][1] -= dt
            if eb["banner"][1] <= 0:
                eb["banner"] = None
        keys = pygame.key.get_pressed()
        # player movement
        ax = int(keys[pygame.K_d] or keys[pygame.K_RIGHT]) - int(keys[pygame.K_a] or keys[pygame.K_LEFT])
        ay = int(keys[pygame.K_s] or keys[pygame.K_DOWN]) - int(keys[pygame.K_w] or keys[pygame.K_UP])
        if eb["dash_t"] > 0:
            eb["dash_t"] -= dt
            dx, dy = eb["dash_dir"]
            p["x"] = clamp(p["x"] + dx * 650 * dt, 25, W - 25)
            p["y"] = clamp(p["y"] + dy * 650 * dt, 80, H - 25)
        elif ax or ay:
            l = math.hypot(ax, ay)
            p["x"] = clamp(p["x"] + ax / l * 215 * dt, 25, W - 25)
            p["y"] = clamp(p["y"] + ay / l * 215 * dt, 80, H - 25)
        p["pet_x"] += (p["x"] - 30 - p["pet_x"]) * min(1.0, 6 * dt)
        p["pet_y"] += (p["y"] + 8 - p["pet_y"]) * min(1.0, 6 * dt)
        px, py = p["pad"]
        self.near = ("pad", None) if math.hypot(p["x"] - px, p["y"] - py) < 70 else None
        # shooting
        mouse_down = pygame.mouse.get_pressed()[0]
        if (keys[pygame.K_SPACE] or mouse_down) and eb["shoot_cd"] <= 0:
            tx, ty = (b["x"], b["y"]) if keys[pygame.K_SPACE] else pygame.mouse.get_pos()
            ang = math.atan2(ty - p["y"], tx - p["x"])
            eb["shots"].append([p["x"], p["y"], math.cos(ang) * 760, math.sin(ang) * 760,
                                self.eb_shot_damage(), 1.0])
            eb["shoot_cd"] = 0.24
        # player shots
        vuln = eb["intro"] <= 0 and b["roar"] <= 0
        for s in list(eb["shots"]):
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[5] -= dt
            hit = False
            if vuln and math.hypot(s[0] - b["x"], s[1] - b["y"]) < b["r"] + 4:
                crit = random.random() < 0.1
                dmg = s[4] * (2 if crit else 1)
                b["hp"] -= dmg
                b["flash"] = 0.08
                hit = True
                eb["floats"].append([str(dmg), YELLOW if crit else WHITE, s[0], s[1] - 10, 0.6])
            else:
                for d in eb["drones"]:
                    if math.hypot(s[0] - d["x"], s[1] - d["y"]) < 16:
                        d["hp"] -= s[4]
                        d["flash"] = 0.1
                        hit = True
                        break
            if hit or s[5] <= 0 or not (-40 < s[0] < W + 40 and -40 < s[1] < H + 40):
                eb["shots"].remove(s)
        if b["hp"] <= 0:
            self.eb_victory()
            return
        G["earth_boss_hp"] = max(1, int(b["hp"]))
        # boss AI
        if eb["intro"] > 0:
            prev = eb["intro"]
            eb["intro"] -= dt
            if prev > 0.3 >= eb["intro"]:
                self.shake = max(self.shake, 0.6)
                self.eb_ring(b["x"], b["y"], 260, (255, 200, 120), 0.7, 6)
                if math.hypot(p["x"] - b["x"], p["y"] - b["y"]) < 200:
                    self.eb_hurt(18)
                    if self.mode != "boss":
                        return
        else:
            self.eb_boss_ai(dt)
        self.eb_hazards(dt)
        if self.mode != "boss":
            return
        # effects
        for f in list(eb["fx"]):
            f[3] -= dt
            if f[3] <= 0:
                eb["fx"].remove(f)
        for f in list(eb["floats"]):
            f[3] -= 45 * dt
            f[4] -= dt
            if f[4] <= 0:
                eb["floats"].remove(f)

    # ----------------------------------------------------------- shops
    def price(self, sid, item):
        return max(1, int(round(ITEMS[item][0] * SHOPS[sid]["buy"])))

    def sell_value(self, sid, item):
        v = TREASURE[item] * SHOPS[sid]["sell"]
        if self.has("Mining Drill"):
            v *= 1.25
        return int(round(v))

    def shop_main(self, sid, exit_cb, note=None):
        G = self.G
        self.set_menu(SHOPS[sid]["name"], [f"Credits: {G['credits']}"],
                      [("Buy gear", "", lambda: self.buy_menu(sid, exit_cb)),
                       ("Sell treasure", "", lambda: self.sell_menu(sid, exit_cb)),
                       ("Leave", "", exit_cb)],
                      footer=[note] if note else [])

    def buy_menu(self, sid, exit_cb, note=None):
        G = self.G
        opts = []
        for name in SHOPS[sid]["stock"]:
            price = self.price(sid, name)
            owned = G["inv"].get(name, 0)
            label = f"{name}  -  {price}cr" + (f"   (own {owned})" if owned else "")
            opts.append((label, ITEMS[name][1], lambda n=name: self.buy(sid, exit_cb, n)))
        opts.append(("Back", "", lambda: self.shop_main(sid, exit_cb)))
        self.set_menu(SHOPS[sid]["name"] + " - BUY", [f"Credits: {G['credits']}"], opts,
                      footer=[note] if note else [])

    def buy(self, sid, exit_cb, name):
        G = self.G
        price = self.price(sid, name)
        if name in PASSIVES and self.has(name):
            self.buy_menu(sid, exit_cb, ("You already own that.", GREY))
        elif G["credits"] < price:
            self.buy_menu(sid, exit_cb, ("Not enough credits.", RED))
        else:
            G["credits"] -= price
            self.add_item(name)
            self.buy_menu(sid, exit_cb, (f"Bought {name} for {price}.", GREEN))

    def sell_menu(self, sid, exit_cb, note=None):
        G = self.G
        loot = sorted([i for i in G["inv"] if i in TREASURE], key=lambda i: -TREASURE[i])
        opts = []
        if loot:
            opts.append(("Sell everything", "", lambda: self.sell(sid, exit_cb, None)))
        for i in loot[:7]:
            opts.append((f"{i}  x{G['inv'][i]}", f"{self.sell_value(sid, i)}cr each",
                         lambda n=i: self.sell(sid, exit_cb, n)))
        opts.append(("Back", "", lambda: self.shop_main(sid, exit_cb)))
        body = [f"Credits: {G['credits']}"]
        if not loot:
            body.append("You have no treasure to sell.")
        elif len(loot) > 7:
            body.append("Showing your 7 most valuable types.")
        self.set_menu(SHOPS[sid]["name"] + " - SELL", body, opts, footer=[note] if note else [])

    def sell(self, sid, exit_cb, name):
        G = self.G
        loot = [i for i in G["inv"] if i in TREASURE]
        if name is None:
            total = sum(self.sell_value(sid, i) * G["inv"][i] for i in loot)
            for i in loot:
                self.remove_item(i, G["inv"][i])
        else:
            total = self.sell_value(sid, name)
            self.remove_item(name)
        G["credits"] += total
        self.sell_menu(sid, exit_cb, (f"Sold for {total} credits.", GREEN))

    # ----------------------------------------------------------- station
    def station_menu(self, note=None):
        G = self.G
        self.scene = "space"
        self.set_menu("ORBIT STATION", [f"Credits: {G['credits']}   HP {G['hp']}   Oxygen {int(G['oxygen'])}   Fuel {int(G['fuel'])}"],
                      [("Shop", "", lambda: self.shop_main(STATION, self.station_menu)),
                       ("Bounty board", "", lambda: self.board_menu(self.station_menu)),
                       ("Rest (restores HP and oxygen)", "25 credits", self.rest),
                       ("Refuel tank", "0.5 cr per unit",
                        lambda: self.refuel_menu(0.5, self.station_menu, "Orbit Station")),
                       ("Undock", "", self.undock)],
                      bg="space", footer=[note] if note else [])

    def undock(self):
        self.place_ship(STATION)
        self.scene = "space"
        self.mode = "space"

    def rest(self):
        G = self.G
        if G["hp"] >= MAX_STAT and G["oxygen"] >= MAX_STAT:
            self.station_menu(("You're already in top shape.", GREY))
        elif G["credits"] < 25:
            self.station_menu(("A bunk and a check-up costs 25 credits. (Earth's is free.)", RED))
        else:
            G["credits"] -= 25
            G["hp"] = MAX_STAT
            G["oxygen"] = float(MAX_STAT)
            G["turns"] += 1
            self.save_game(quiet=True)
            self.station_menu(("You sleep like a rock. HP and oxygen restored.", GREEN))

    # ------------------------------------------------------------ finale
    def finale_start(self):
        G = self.G
        intro = [("THE ANOMALY", MAGENTA),
                 "Space folds. Your four planet cores spin around your ship, locking into place.",
                 "A shape unfolds from the dark. It is older than the stars around it."]
        if G["hp"] < 60:
            self.popup(intro + [("You feel weak. Turning back is possible, but the signal won't wait forever.", YELLOW)],
                       then=lambda: self.set_menu("CONTINUE?", [], [
                           ("Fight", "", self.boss_fight),
                           ("Retreat", "", self.boss_retreat)], bg="space"),
                       bg="space")
        else:
            self.popup(intro, then=self.boss_fight, bg="space")

    def boss_retreat(self):
        self.G["location"] = EARTH
        self.place_ship(EARTH)
        self.scene = "space"
        self.mode = "space"
        self.popup(["You retreat toward Earth. The Anomaly pulses, patient."], bg="space")

    def boss_fight(self):
        self.G["location"] = ANOMALY
        self.start_combat(dict(BOSS), boss=True)

    def ending_choice(self):
        self.set_menu("THE ANOMALY OPENS", ["What do you do?"],
                      [("Destroy the Anomaly", "", lambda: self.finish("destroy")),
                       ("Enter the Anomaly", "", lambda: self.finish("enter"))], bg="combat")

    def finish(self, how):
        G = self.G
        G["anomaly_done"] = True
        if how == "destroy":
            lines = ["You overload the cores. Light floods space and the Anomaly is gone.",
                     "Humanity sleeps safe tonight, and your name is carved into the station wall."]
            title = "GUARDIAN OF THE COSMOS"
        else:
            lines = ["You fly through. Stars rearrange. A thousand new worlds spread before you.",
                     "You will never be the same, and you will never be alone again."]
            title = "WANDERER BEYOND THE VEIL"
        score = (G["credits"] + G["hp"] + int(G["fuel"]) + 150 * len(G["artifacts"]) + 25 * G["kills"]
                 + 40 * len(G["surveyed"]) + (300 if G.get("earth_boss_done") else 0) - 2 * G["turns"])
        self.end_info = dict(lines=lines, title=title, score=max(score, 0))
        self.delete_save()
        self.mode = "ending"

    def die(self):
        self.mode = "dead"
        self.delete_save()

    # ------------------------------------------------------------- admin
    def open_admin_prompt(self):
        self.admin_back = self.mode
        self.admin_text = ""
        self.admin_err = False
        self.mode = "adminpw"

    def admin_key(self, ev):
        k = ev.key
        if k == pygame.K_RETURN:
            if self.admin_text.strip().upper() == ADMIN_PASS:
                self.admin_menu()
            else:
                self.admin_text = ""
                self.admin_err = True
        elif k == pygame.K_ESCAPE:
            self.mode = self.admin_back
        elif k == pygame.K_BACKSPACE:
            self.admin_text = self.admin_text[:-1]
        elif ev.unicode and ev.unicode.isprintable() and len(self.admin_text) < 20:
            self.admin_text += ev.unicode
            self.admin_err = False

    def admin_menu(self, note=None):
        G = self.G
        god = "ON" if self.god else "OFF"
        self.set_menu(
            "ADMIN PANEL",
            [f"HP {G['hp']}   Fuel {int(G['fuel'])}   O2 {int(G['oxygen'])}   Credits {G['credits']}"],
            [("Refill HP / fuel / oxygen", "", self.admin_refill),
             ("+1000 credits", "", self.admin_cash),
             ("Give all gear", "", self.admin_gear),
             (f"God mode: {god}", "", self.admin_god),
             ("Unlock all four cores", "", self.admin_cores),
             ("Teleport...", "", self.admin_teleport),
             ("Fight the Earth boss (unlocks cores)", "", self.admin_boss),
             ("Close", "", self.admin_close)],
            bg=self.admin_back, footer=[note] if note else [])

    def admin_refill(self):
        G = self.G
        G["hp"] = MAX_STAT
        G["fuel"] = 100.0
        G["oxygen"] = 100.0
        self.admin_menu(("Stats refilled.", GREEN))

    def admin_cash(self):
        self.G["credits"] += 1000
        self.admin_menu(("+1000 credits.", GREEN))

    def admin_gear(self):
        for name in ITEMS:
            if name in PASSIVES:
                if not self.has(name):
                    self.add_item(name)
            else:
                self.add_item(name, 3)
        self.admin_menu(("Got all gear (+3 of each consumable).", GREEN))

    def admin_god(self):
        self.god = not self.god
        self.admin_menu(("God mode " + ("enabled." if self.god else "disabled."), YELLOW))

    def admin_cores(self):
        G = self.G
        for p in PLANET_ORDER:
            G["progress"][p] = MISSION_LENGTH
            if p not in G["artifacts"]:
                G["artifacts"].append(p)
        if self.pl and self.pl["name"] in PLANET_ORDER:
            self.pl["markers"] = []
        self.admin_menu(("All cores unlocked. The Anomaly is open.", MAGENTA))

    def admin_teleport(self, page=0):
        names = list(BODIES)
        per = 8
        pages = (len(names) + per - 1) // per
        page %= pages
        chunk = names[page * per:(page + 1) * per]
        opts = [(n if n != ANOMALY else "The Anomaly", "", lambda n=n: self.admin_tp(n)) for n in chunk]
        opts.append((f"More places... (page {page + 1}/{pages})", "", lambda: self.admin_teleport(page + 1)))
        opts.append(("Back", "", self.admin_menu))
        self.set_menu("TELEPORT", ["Where to?"], opts, bg=self.admin_back)

    def admin_tp(self, name):
        self.place_ship(name)
        self.scene = "space"
        self.mode = "space"
        self.toast(f"Teleported to {name}.", CYAN)

    def admin_boss(self):
        G = self.G
        for pl in PLANET_ORDER:
            G["progress"][pl] = MISSION_LENGTH
            if pl not in G["artifacts"]:
                G["artifacts"].append(pl)
        G["earth_boss_done"] = False
        G["earth_boss_hp"] = None
        self.land(EARTH)

    def admin_close(self):
        self.mode = self.admin_back

    # ------------------------------------------------------------ update
    def update(self, dt):
        self.t += dt
        self.update_music(dt)
        self.shake = max(0.0, self.shake - dt)
        if self.god and self.G:
            self.G["hp"] = MAX_STAT
            self.G["fuel"] = 100.0
            self.G["oxygen"] = 100.0
        for s in self.stars:
            s[0] -= s[2] * 6 * dt
            if s[0] < 0:
                s[0] = W
                s[1] = random.random() * H
        for p in self.particles:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] += dt
        self.particles = [p for p in self.particles if p[4] < p[5]]
        for t in self.toasts:
            t[2] -= dt
        self.toasts = [t for t in self.toasts if t[2] > 0]
        if self.cb:
            self.cb["flash"] = max(0.0, self.cb["flash"] - dt)
            for f in self.cb["floats"]:
                f[3] -= 40 * dt
                f[4] -= dt
            self.cb["floats"] = [f for f in self.cb["floats"] if f[4] > 0]
        if self.G and self.mode in ("space", "planet", "boss") and self.G["hp"] <= 0:
            self.die()
            return
        if self.mode == "space":
            self.update_space(dt)
        elif self.mode == "planet":
            self.update_planet(dt)
        elif self.mode == "boss":
            self.update_boss(dt)

    # ------------------------------------------------------------- input
    def on_key(self, ev):
        k = ev.key
        m = self.mode
        if k == pygame.K_F11:
            self.toggle_fullscreen()
            return
        if k in (pygame.K_n, pygame.K_MINUS, pygame.K_EQUALS) and m not in ("name", "adminpw"):
            self.music_key(k)
            return
        if m == "adminpw":
            self.admin_key(ev)
            return
        if m == "name":
            if k == pygame.K_RETURN:
                self.begin_new()
            elif k == pygame.K_ESCAPE:
                self.title_menu()
            elif k == pygame.K_BACKSPACE:
                self.name_text = self.name_text[:-1]
            elif ev.unicode and ev.unicode.isprintable() and len(self.name_text) < 14:
                self.name_text += ev.unicode
        elif m == "menu":
            idx = 9 if k == pygame.K_0 else k - pygame.K_1
            if 0 <= idx < len(self.menu["opts"]):
                self.menu["opts"][idx][2]()
        elif m == "popup":
            if k in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE, pygame.K_e):
                self.dismiss_popup()
        elif m in ("ending", "dead"):
            if k in (pygame.K_RETURN, pygame.K_SPACE):
                self.G = None
                self.cb = None
                self.title_menu()
        elif m in ("space", "planet"):
            if k == pygame.K_ESCAPE:
                self.pause_menu()
            elif k == pygame.K_e:
                if m == "space":
                    self.interact_space()
                else:
                    self.interact_planet()
            elif k == pygame.K_m:
                self.open_admin_prompt()
            elif k in (pygame.K_h, pygame.K_f, pygame.K_o):
                name = {pygame.K_h: "Medkit", pygame.K_f: "Fuel Cell", pygame.K_o: "Oxygen Tank"}[k]
                line = self.use_item(name)
                self.toast(line[0] if line else f"You have no {name}.", line[1] if line else RED)
        elif m == "boss":
            if k == pygame.K_ESCAPE:
                self.pause_menu()
            elif k == pygame.K_e:
                if isinstance(self.near, tuple) and self.near[0] == "pad":
                    self.eb_flee()
            elif k in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                self.eb_dash()
            elif k == pygame.K_h:
                self.eb_medkit()
            elif k in (pygame.K_f, pygame.K_o):
                name = "Fuel Cell" if k == pygame.K_f else "Oxygen Tank"
                line = self.use_item(name)
                self.toast(line[0] if line else f"You have no {name}.", line[1] if line else RED)
            elif k == pygame.K_m:
                self.open_admin_prompt()
        elif m == "combat":
            acts = {pygame.K_1: "Attack", pygame.K_a: "Attack", pygame.K_2: "Defend", pygame.K_d: "Defend",
                    pygame.K_3: "Medkit", pygame.K_m: "Medkit", pygame.K_4: "Flee", pygame.K_f: "Flee"}
            if k in acts:
                if acts[k] == "Flee" and self.cb["boss"]:
                    self.cb_log("There is no escaping the Void Titan.", MAGENTA)
                else:
                    self.combat_action(acts[k])

    def on_click(self, pos):
        m = self.mode
        if m == "menu":
            _, rects = self.menu_layout(self.menu)
            for i, r in enumerate(rects):
                if r.collidepoint(pos):
                    self.menu["opts"][i][2]()
                    return
        elif m == "popup":
            self.dismiss_popup()
        elif m in ("ending", "dead"):
            self.G = None
            self.cb = None
            self.title_menu()
        elif m == "combat":
            for i, r in enumerate(self.combat_buttons()):
                if r.collidepoint(pos):
                    act = ["Attack", "Defend", "Medkit", "Flee"][i]
                    if act == "Flee" and self.cb["boss"]:
                        self.cb_log("There is no escaping the Void Titan.", MAGENTA)
                    else:
                        self.combat_action(act)
                    return

    def pause_menu(self):
        bg = self.mode

        def resume():
            self.mode = bg

        def save():
            self.save_game()
            self.mode = bg

        def save_quit():
            self.save_game(quiet=True)
            self.G = None
            self.title_menu()
        self.set_menu("PAUSED", [], [("Resume", "", resume), ("Save game", "", save),
                                     ("Save and quit to title", "", save_quit)], bg=bg)

    # ----------------------------------------------------------- drawing
    def txt(self, s, font, color, x, y, anchor="topleft"):
        img = font.render(str(s), True, color)
        r = img.get_rect(**{anchor: (x, y)})
        self.cv.blit(img, r)
        return r

    def bar(self, x, y, w, h, val, mx, col, label):
        pygame.draw.rect(self.cv, (28, 32, 48), (x, y, w, h), border_radius=4)
        fw = int(w * clamp(val, 0, mx) / mx)
        if fw > 0:
            pygame.draw.rect(self.cv, col, (x, y, fw, h), border_radius=4)
        pygame.draw.rect(self.cv, (90, 98, 125), (x, y, w, h), 1, border_radius=4)
        self.txt(f"{label} {int(val)}", self.f_xs, WHITE, x + 6, y + h // 2, "midleft")

    def dim(self, alpha=150):
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        s.fill((0, 0, 0, alpha))
        self.cv.blit(s, (0, 0))

    def draw_stars(self, cx=0.0, cy=0.0):
        for x, y, sz in self.stars:
            f = 0.12 * sz
            px = (x - cx * f) % W
            py = (y - cy * f) % H
            c = 90 + sz * 50
            pygame.draw.circle(self.cv, (c, c, min(255, c + 20)), (int(px), int(py)), 1 if sz < 3 else 2)

    def draw_hud(self):
        G = self.G
        pygame.draw.rect(self.cv, (10, 12, 22), (0, 0, W, 56))
        pygame.draw.line(self.cv, EDGE, (0, 56), (W, 56), 1)
        self.bar(12, 8, 190, 18, G["hp"], MAX_STAT, (210, 70, 80), "HP")
        self.bar(12, 30, 190, 18, G["fuel"], MAX_STAT, (230, 180, 60), "FUEL")
        self.bar(214, 8, 190, 18, G["oxygen"], MAX_STAT, (70, 170, 220), "O2")
        self.txt(f"Credits {G['credits']}", self.f_s, YELLOW, 216, 32)
        self.txt(f"Cores {len(G['artifacts'])}/{len(PLANET_ORDER)}", self.f_s, MAGENTA, 340, 32)
        inv = G["inv"]
        loot = sum(v for k, v in inv.items() if k in TREASURE)
        self.txt(f"Medkit {inv.get('Medkit', 0)}   O2 Tank {inv.get('Oxygen Tank', 0)}   "
                 f"Fuel Cell {inv.get('Fuel Cell', 0)}   Loot {loot}", self.f_xs, WHITE, 430, 10)
        gear = ", ".join(GEAR_SHORT[g] for g in PASSIVES if inv.get(g)) or "no gear"
        pet = PETS.get(G.get("pet"))
        if pet:
            gear += f"   |   Buddy: {pet['name']}"
        self.txt(gear, self.f_xs, GREY, 430, 32)
        self.txt(f"{G['location']}   turns {G['turns']}   kills {G['kills']}", self.f_xs, GREY, W - 12, 10, "topright")
        b = G.get("bounty")
        if b:
            self.txt(f"Bounty {self.bounty_progress(b)}/{b['goal']}", self.f_xs, MAGENTA, W - 12, 32, "topright")
        # toasts
        y = H - 90
        for text, color, life in self.toasts[-4:]:
            self.txt(text, self.f_s, color, W // 2, y, "midbottom")
            y -= 22

    def prompt(self, text):
        img = self.f_m.render(text, True, WHITE)
        r = img.get_rect(center=(W // 2, H - 60))
        box = r.inflate(30, 14)
        pygame.draw.rect(self.cv, PANEL, box, border_radius=8)
        pygame.draw.rect(self.cv, EDGE, box, 2, border_radius=8)
        self.cv.blit(img, r)

    def draw_pickup(self, x, y, kind):
        x, y = int(x), int(y)
        pulse = 1 + 0.12 * math.sin(self.t * 4 + x)
        col = {"Medkit": RED, "Oxygen Tank": CYAN, "Fuel Cell": YELLOW,
               "credits": (255, 200, 60), "treasure": MAGENTA}.get(kind, WHITE)
        glow = pygame.Surface((60, 60), pygame.SRCALPHA)
        pygame.draw.circle(glow, col + (60,), (30, 30), int(22 * pulse))
        self.cv.blit(glow, (x - 30, y - 30))
        if kind == "Medkit":
            pygame.draw.rect(self.cv, (245, 245, 250), (x - 10, y - 8, 20, 16), border_radius=3)
            pygame.draw.rect(self.cv, RED, (x - 2, y - 6, 4, 12))
            pygame.draw.rect(self.cv, RED, (x - 6, y - 2, 12, 4))
        elif kind == "Oxygen Tank":
            pygame.draw.ellipse(self.cv, (90, 190, 235), (x - 6, y - 11, 12, 22))
            pygame.draw.ellipse(self.cv, (210, 240, 255), (x - 3, y - 8, 4, 10))
            pygame.draw.rect(self.cv, (200, 205, 215), (x - 3, y - 13, 6, 4))
        elif kind == "Fuel Cell":
            pygame.draw.rect(self.cv, (235, 190, 60), (x - 7, y - 9, 14, 18), border_radius=3)
            pygame.draw.polygon(self.cv, (60, 40, 0), [(x + 1, y - 6), (x - 3, y + 1), (x, y + 1), (x - 1, y + 6),
                                                       (x + 4, y - 2), (x + 1, y - 2)])
        elif kind == "credits":
            pygame.draw.circle(self.cv, (255, 200, 60), (x, y), 8)
            pygame.draw.circle(self.cv, (160, 110, 20), (x, y), 8, 2)
        else:
            pygame.draw.polygon(self.cv, (230, 120, 240), [(x, y - 11), (x + 9, y), (x, y + 11), (x - 9, y)])
            pygame.draw.polygon(self.cv, (255, 210, 255), [(x, y - 11), (x + 9, y), (x, y + 11), (x - 9, y)], 2)

    def draw_body(self, name):
        bx, by, r = BODIES[name]
        sx, sy = int(bx - self.cam[0]), int(by - self.cam[1])
        if sx < -170 or sx > W + 170 or sy < -170 or sy > H + 170:
            return
        t = self.t
        if name == STATION:
            pygame.draw.circle(self.cv, (60, 80, 110), (sx, sy), r)
            pygame.draw.circle(self.cv, (130, 170, 210), (sx, sy), r, 4)
            pygame.draw.circle(self.cv, (30, 40, 60), (sx, sy), r // 2)
            for sgn in (-1, 1):
                pygame.draw.rect(self.cv, (70, 120, 200), (sx + sgn * (r + 6) - 14, sy - 8, 28, 16))
            ang = t * 0.6
            for i in range(4):
                a = ang + i * math.pi / 2
                pygame.draw.circle(self.cv, (255, 220, 120), (int(sx + math.cos(a) * r * 0.75), int(sy + math.sin(a) * r * 0.75)), 3)
        elif name == ANOMALY:
            for i in range(6):
                rr = int(r * (1.1 - i * 0.16) + math.sin(t * 3 + i) * 4)
                col = [(150, 60, 220), (90, 40, 180), (200, 100, 255), (50, 20, 110), (240, 160, 255), (10, 0, 30)][i]
                pygame.draw.circle(self.cv, col, (sx, sy), max(2, rr), 0 if i == 5 else 3)
        elif name == EARTH:
            pygame.draw.circle(self.cv, (120, 180, 255), (sx, sy), r + 5, 2)
            pygame.draw.circle(self.cv, (35, 85, 175), (sx, sy), r)
            pygame.draw.circle(self.cv, (50, 120, 215), (sx - 4, sy - 4), r - 8)
            for dx, dy, rr in [(-0.3, -0.2, 0.34), (0.28, 0.25, 0.3), (0.05, -0.5, 0.18), (-0.1, 0.55, 0.16)]:
                pygame.draw.circle(self.cv, (70, 165, 95), (int(sx + dx * r), int(sy + dy * r)), int(r * rr))
            for dx, dy, rr in [(0.1, -0.1, 0.22), (-0.45, 0.35, 0.18), (0.45, -0.4, 0.16)]:
                pygame.draw.circle(self.cv, (235, 242, 252), (int(sx + dx * r), int(sy + dy * r)), int(r * rr), 3)
        else:
            col = BODY_COLOR[name]
            dark = tuple(int(c * 0.55) for c in col)
            if name == "Saturn":
                pygame.draw.ellipse(self.cv, dark, (sx - r - 30, sy - 18, 2 * r + 60, 36), 6)
            pygame.draw.circle(self.cv, dark, (sx, sy), r)
            pygame.draw.circle(self.cv, col, (sx - 5, sy - 5), r - 8)
            pygame.draw.circle(self.cv, tuple(min(255, c + 35) for c in col), (sx - r // 3, sy - r // 3), max(2, r // 4))
            if name == "Luna":
                for dx, dy, rr in [(0.2, 0.2, 0.22), (-0.3, 0.1, 0.16), (0.1, -0.35, 0.14)]:
                    pygame.draw.circle(self.cv, (130, 130, 140), (int(sx + dx * r), int(sy + dy * r)), int(r * rr), 2)
            if name == "Saturn":
                pygame.draw.arc(self.cv, (210, 190, 150), (sx - r - 30, sy - 18, 2 * r + 60, 36), math.pi, 2 * math.pi, 6)
            if name == "Uranus":
                pygame.draw.ellipse(self.cv, (190, 235, 240), (sx - 8, sy - r - 12, 16, 2 * r + 24), 2)
            if name in TOWNS:
                for dx, dy in [(0.35, 0.3), (0.5, 0.1), (0.2, 0.5)]:
                    pygame.draw.circle(self.cv, (255, 230, 120), (int(sx + dx * r), int(sy + dy * r)), 2)
            if name in self.G["artifacts"]:
                pygame.draw.circle(self.cv, GREEN, (sx, sy), r + 8, 2)
        label = name if name != ANOMALY else "???"
        sub = ""
        subcol = GREY
        if name == EARTH:
            label, sub, subcol = "Earth (HOME)", "free fuel and bed", YELLOW
            if self.earth_boss_active():
                sub, subcol = "UNDER ATTACK!", RED
        elif name in ALL_WORLDS:
            sub = f"{self.G['progress'].get(name, 0)}/{MISSION_LENGTH}"
            if name in self.G["artifacts"]:
                sub += "  CORE"
                subcol = GREEN
            elif name in self.G["surveyed"]:
                sub += "  surveyed"
                subcol = GREEN
            if name in TOWNS:
                sub += "  town"
        self.txt(label, self.f_s, YELLOW if name == EARTH else WHITE, sx, sy + r + 12, "midtop")
        if sub:
            self.txt(sub, self.f_xs, subcol, sx, sy + r + 32, "midtop")

    def draw_minimap(self):
        mw, mh = 176, 118
        x0, y0 = W - mw - 12, H - mh - 34
        pygame.draw.rect(self.cv, (8, 10, 20), (x0, y0, mw, mh))
        pygame.draw.rect(self.cv, EDGE, (x0, y0, mw, mh), 1)
        sc = mw / WW
        for name, (bx, by, r) in BODIES.items():
            if not self.body_available(name):
                continue
            col = BODY_COLOR.get(name, (130, 170, 210) if name == STATION else (180, 90, 230))
            pygame.draw.circle(self.cv, col, (int(x0 + bx * sc), int(y0 + by * sc)), 3 if name != EARTH else 4)
        vx, vy = x0 + self.cam[0] * sc, y0 + self.cam[1] * sc
        pygame.draw.rect(self.cv, (90, 110, 160), (vx, vy, W * sc, H * sc), 1)
        s = self.ship
        pygame.draw.circle(self.cv, WHITE, (int(x0 + s["x"] * sc), int(y0 + s["y"] * sc)), 2)
        self.txt("TAB: big map", self.f_xs, GREY, x0 + mw, y0 - 2, "bottomright")

    def draw_bigmap(self):
        self.dim(200)
        mx, my, mw, mh = 55, 70, 990, 560
        pygame.draw.rect(self.cv, (8, 10, 22), (mx, my, mw, mh))
        pygame.draw.rect(self.cv, EDGE, (mx, my, mw, mh), 2)
        sx, sy = mw / WW, mh / WH
        for name, (bx, by, r) in BODIES.items():
            if not self.body_available(name):
                continue
            x, y = int(mx + bx * sx), int(my + by * sy)
            col = BODY_COLOR.get(name, (130, 170, 210) if name == STATION else (190, 100, 240))
            pygame.draw.circle(self.cv, col, (x, y), 6 if name != EARTH else 9)
            if name in self.G["artifacts"]:
                pygame.draw.circle(self.cv, GREEN, (x, y), 10, 2)
            label = "Earth (HOME)" if name == EARTH else ("???" if name == ANOMALY else name)
            self.txt(label, self.f_xs, YELLOW if name == EARTH else WHITE, x, y + 11, "midtop")
        for c in self.crates:
            pygame.draw.circle(self.cv, (255, 200, 60), (int(mx + c[0] * sx), int(my + c[1] * sy)), 2)
        s = self.ship
        px, py = int(mx + s["x"] * sx), int(my + s["y"] * sy)
        pygame.draw.circle(self.cv, CYAN, (px, py), 5, 2)
        self.txt("YOU", self.f_xs, CYAN, px, py - 8, "midbottom")
        self.txt("SYSTEM MAP  (yellow dots are supply crates)", self.f_m, WHITE, W // 2, 36, "midtop")

    def draw_space(self):
        cx, cy = self.cam
        self.cv.fill((6, 8, 18))
        self.draw_stars(cx, cy)
        for name in BODIES:
            if name != ANOMALY or self.body_available(name):
                self.draw_body(name)
        for c in self.crates:
            sx, sy = c[0] - cx, c[1] - cy
            if -40 < sx < W + 40 and -40 < sy < H + 40:
                self.draw_pickup(sx, sy, c[2])
        for x, y, vx, vy, age, life, col in self.particles:
            f = 1 - age / life
            pygame.draw.circle(self.cv, tuple(int(c * f) for c in col), (int(x - cx), int(y - cy)), max(1, int(4 * f)))
        s = self.ship
        shx, shy = s["x"] - cx, s["y"] - cy
        pts = rot([(18, 0), (-12, -11), (-6, 0), (-12, 11)], s["ang"], shx, shy)
        pygame.draw.polygon(self.cv, (200, 215, 240), pts)
        pygame.draw.polygon(self.cv, CYAN, pts, 2)
        px, py = rot([(4, 0)], s["ang"], shx, shy)[0]
        pygame.draw.circle(self.cv, (60, 120, 200), (int(px), int(py)), 4)
        self.draw_hud()
        self.draw_minimap()
        self.txt("WASD/Arrows fly   E interact   H medkit   F fuel cell   O oxygen   TAB map   ESC menu",
                 self.f_xs, GREY, W // 2, H - 14, "midbottom")
        if self.mode == "space" and isinstance(self.near, str):
            if self.near == STATION:
                self.prompt("Press E to dock at Orbit Station")
            elif self.near == ANOMALY:
                self.prompt("Press E to enter THE ANOMALY")
            elif self.near == EARTH:
                self.prompt("Press E to DEFEND EARTH!" if self.earth_boss_active()
                            else "Press E to land on Earth (home)")
            else:
                self.prompt(f"Press E to land on {self.near}")
        if self.mode == "space" and pygame.key.get_pressed()[pygame.K_TAB]:
            self.draw_bigmap()

    def draw_town(self, npcs=True):
        town = self.pl["town"]
        if not town:
            return
        for b in town["buildings"]:
            r = pygame.Rect(b["x"], b["y"], b["w"], b["h"])
            col = b["color"]
            pygame.draw.rect(self.cv, tuple(int(c * 0.45) for c in col), r, border_radius=8)
            pygame.draw.rect(self.cv, col, (r.x, r.y, r.w, 24), border_top_left_radius=8, border_top_right_radius=8)
            pygame.draw.rect(self.cv, (235, 235, 245), r, 2, border_radius=8)
            for wx in (r.x + 16, r.right - 34):
                pygame.draw.rect(self.cv, (255, 230, 140), (wx, r.y + 38, 18, 16))
            pygame.draw.rect(self.cv, (20, 24, 36), (r.centerx - 12, r.bottom - 28, 24, 28))
            self.txt(b["label"], self.f_xs, (20, 20, 30) if sum(col) > 450 else WHITE, r.centerx, r.y + 12, "center")
        for n in (town["npcs"] if npcs else []):
            x, y = int(n["x"]), int(n["y"])
            pygame.draw.ellipse(self.cv, (0, 0, 0), (x - 12, y + 8, 24, 8))
            pygame.draw.circle(self.cv, n["color"], (x, y), 13)
            pygame.draw.circle(self.cv, (235, 205, 175), (x, y - 15), 8)
            pygame.draw.circle(self.cv, (30, 30, 40), (x - 3, y - 16), 1)
            pygame.draw.circle(self.cv, (30, 30, 40), (x + 3, y - 16), 1)
            self.txt(n["name"], self.f_xs, WHITE, x, y + 18, "midtop")

    def draw_planet(self):
        p, G = self.pl, self.G
        self.cv.blit(p["bg"], (0, 0))
        gr = G["ground"].get(p["name"])
        if gr:
            for it in gr["items"]:
                self.draw_pickup(it[0], it[1], it[2])
        self.draw_town()
        # landing pad
        px, py = p["pad"]
        pygame.draw.circle(self.cv, (50, 56, 70), (px, py), 52)
        pygame.draw.circle(self.cv, YELLOW, (px, py), 52, 3)
        self.txt("H", self.f_l, YELLOW, px, py, "center")
        self.txt("your ship", self.f_xs, WHITE, px, py + 66, "midtop")
        # signals
        for mx, my in p["markers"]:
            pulse = 1 + 0.25 * math.sin(self.t * 5)
            r = int(20 * pulse)
            glow = pygame.Surface((90, 90), pygame.SRCALPHA)
            pygame.draw.circle(glow, (255, 220, 80, 70), (45, 45), int(40 * pulse))
            self.cv.blit(glow, (mx - 45, my - 45))
            pygame.draw.polygon(self.cv, YELLOW, [(mx, my - r), (mx + r, my), (mx, my + r), (mx - r, my)])
            self.txt("!", self.f_m, (40, 30, 0), mx, my, "center")
        # buddy
        pet = PETS.get(G.get("pet"))
        if pet:
            bx, by = int(p["pet_x"]), int(p["pet_y"] + math.sin(self.t * 8) * 2)
            pygame.draw.ellipse(self.cv, (0, 0, 0), (bx - 9, by + 7, 18, 6))
            pygame.draw.circle(self.cv, pet["color"], (bx, by), 9)
            pygame.draw.circle(self.cv, pet["color"], (bx - 6, by - 8), 4)
            pygame.draw.circle(self.cv, pet["color"], (bx + 6, by - 8), 4)
            pygame.draw.circle(self.cv, (20, 20, 30), (bx - 3, by - 2), 2)
            pygame.draw.circle(self.cv, (20, 20, 30), (bx + 3, by - 2), 2)
            self.txt(pet["name"], self.f_xs, WHITE, bx, by + 11, "midtop")
        # player
        x, y = int(p["x"]), int(p["y"])
        pygame.draw.ellipse(self.cv, (0, 0, 0), (x - 14, y + 10, 28, 10))
        pygame.draw.circle(self.cv, WHITE, (x, y), 15)
        pygame.draw.circle(self.cv, (50, 70, 120), (x, y), 15, 2)
        pygame.draw.ellipse(self.cv, CYAN, (x - 8, y - 9, 16, 12))
        left = len(p["markers"])
        self.draw_hud()
        if p["name"] == EARTH:
            head = "Earth - Home"
        else:
            head = (p["town"]["title"] + " (" + p["name"] + ")") if p["town"] else p["name"]
            if G["progress"].get(p["name"], 0) >= MISSION_LENGTH:
                head += f":  {left} roaming signal{'s' if left != 1 else ''}" if left else ":  area cleared"
            else:
                head += f":  {left} signal{'s' if left != 1 else ''} left"
        self.txt(head, self.f_m, WHITE, W // 2, 62, "midtop")
        self.txt("WASD/Arrows walk   E interact   H medkit   O oxygen   ESC menu",
                 self.f_xs, WHITE, W // 2, H - 14, "midbottom")
        if self.mode == "planet" and isinstance(self.near, tuple):
            kind, obj = self.near
            if kind == "pad":
                self.prompt("Press E to launch")
            elif kind == "building":
                self.prompt(f"Press E: {obj['label']}")
            elif kind == "npc":
                self.prompt(f"Press E to talk to {obj['name']}")

    def draw_buddy(self, p, G):
        pet = PETS.get(G.get("pet"))
        if not pet:
            return
        bx, by = int(p["pet_x"]), int(p["pet_y"] + math.sin(self.t * 8) * 2)
        pygame.draw.ellipse(self.cv, (0, 0, 0), (bx - 9, by + 7, 18, 6))
        pygame.draw.circle(self.cv, pet["color"], (bx, by), 9)
        pygame.draw.circle(self.cv, pet["color"], (bx - 6, by - 8), 4)
        pygame.draw.circle(self.cv, pet["color"], (bx + 6, by - 8), 4)
        pygame.draw.circle(self.cv, (20, 20, 30), (bx - 3, by - 2), 2)
        pygame.draw.circle(self.cv, (20, 20, 30), (bx + 3, by - 2), 2)

    def draw_overlord(self, b, eb):
        t = self.t
        x = int(b["x"])
        drop = max(0.0, eb["intro"] - 0.3)
        y = int(b["y"] - drop * 380)
        r = b["r"]
        ph = b["phase"]
        body = [(78, 84, 108), (104, 76, 124), (140, 56, 66)][ph - 1]
        glow = [(120, 200, 255), (225, 130, 255), (255, 90, 60)][ph - 1]
        if b["flash"] > 0:
            body = (255, 255, 255)
        sh_w = int(r * 2 * (1 - min(1.0, drop / 1.7) * 0.5))
        pygame.draw.ellipse(self.cv, (0, 0, 0), (x - sh_w // 2, int(b["y"]) + r - 8, sh_w, 26))
        for i in range(6):
            a = t * 0.5 + i * math.pi / 3
            ex, ey = x + math.cos(a) * r * 1.55, y + math.sin(a) * r * 1.55
            pygame.draw.line(self.cv, body, (x, y), (ex, ey), 10)
            tip = [(ex + math.cos(a) * 16, ey + math.sin(a) * 16),
                   (ex + math.cos(a + 1.9) * 9, ey + math.sin(a + 1.9) * 9),
                   (ex + math.cos(a - 1.9) * 9, ey + math.sin(a - 1.9) * 9)]
            pygame.draw.polygon(self.cv, glow, tip)
        pygame.draw.circle(self.cv, body, (x, y), r)
        pygame.draw.circle(self.cv, tuple(int(c * 0.55) for c in body), (x, y), r, 5)
        for k in range(3):
            pygame.draw.arc(self.cv, tuple(int(c * 0.7) for c in body),
                            (x - r + 8, y - r + 8, 2 * r - 16, 2 * r - 16), k * 2.1 + 0.3, k * 2.1 + 1.6, 5)
        pygame.draw.polygon(self.cv, glow, [(x - 34, y - r + 8), (x - 52, y - r - 34), (x - 16, y - r + 2)])
        pygame.draw.polygon(self.cv, glow, [(x + 34, y - r + 8), (x + 52, y - r - 34), (x + 16, y - r + 2)])
        pulse = 1 + 0.15 * math.sin(t * 6)
        cr = int(r * 0.3 * pulse) + int(b["glow"] * 30)
        halo = pygame.Surface((cr * 4, cr * 4), pygame.SRCALPHA)
        pygame.draw.circle(halo, glow + (90,), (cr * 2, cr * 2), cr * 2)
        self.cv.blit(halo, (x - cr * 2, y - cr * 2))
        pygame.draw.circle(self.cv, glow, (x, y), cr)
        pygame.draw.circle(self.cv, WHITE, (x, y), max(3, cr // 3))
        # eye slit that tracks you
        p = self.pl
        dx, dy = p["x"] - x, p["y"] - y
        l = math.hypot(dx, dy) or 1
        ex, ey = x, y - int(r * 0.55)
        pygame.draw.ellipse(self.cv, (15, 10, 20), (ex - 26, ey - 8, 52, 16))
        pygame.draw.circle(self.cv, glow, (int(ex + dx / l * 9), int(ey + dy / l * 3)), 5)
        if eb["intro"] > 0 or b["roar"] > 0:
            pygame.draw.circle(self.cv, (150, 220, 255), (x, y), r + 12, 3)

    def draw_boss(self):
        p, G, eb = self.pl, self.G, self.eb
        b = eb["boss"]
        self.cv.blit(p["bg"], (0, 0))
        self.draw_town(npcs=False)
        px, py = p["pad"]
        pygame.draw.circle(self.cv, (50, 56, 70), (px, py), 52)
        pygame.draw.circle(self.cv, YELLOW, (px, py), 52, 3)
        self.txt("H", self.f_l, YELLOW, px, py, "center")
        self.txt("flee", self.f_xs, WHITE, px, py + 66, "midtop")
        tint = pygame.Surface((W, H), pygame.SRCALPHA)
        tint.fill((140, 10, 10, 40 + int(14 * math.sin(self.t * 3))))
        self.cv.blit(tint, (0, 0))
        # slam warnings
        for z in eb["zones"]:
            frac = 1 - z["t"] / z["max"]
            c = int(z["r"]) + 4
            s = pygame.Surface((c * 2, c * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (255, 60, 40, 50 + int(90 * frac)), (c, c), int(z["r"]))
            pygame.draw.circle(s, (255, 190, 120, 220), (c, c), int(z["r"]), 3)
            pygame.draw.circle(s, (255, 230, 170, 200), (c, c), max(2, int(z["r"] * frac)), 2)
            self.cv.blit(s, (z["x"] - c, z["y"] - c))
        # charge telegraph
        if eb["charge"]:
            c = eb["charge"]
            pygame.draw.line(self.cv, (255, 80, 80), (b["x"], b["y"]),
                             (b["x"] + c["dx"] * 1300, b["y"] + c["dy"] * 1300), 5)
        for o in eb["drops"]:
            pygame.draw.circle(self.cv, GREEN, (int(o[0]), int(o[1])), 11)
            pygame.draw.rect(self.cv, WHITE, (int(o[0]) - 2, int(o[1]) - 7, 4, 14))
            pygame.draw.rect(self.cv, WHITE, (int(o[0]) - 7, int(o[1]) - 2, 14, 4))
        self.draw_overlord(b, eb)
        for d in eb["drones"]:
            col = (255, 255, 255) if d["flash"] > 0 else (200, 120, 90)
            pygame.draw.circle(self.cv, col, (int(d["x"]), int(d["y"])), 13)
            pygame.draw.circle(self.cv, (60, 20, 20), (int(d["x"]), int(d["y"])), 13, 2)
            pygame.draw.circle(self.cv, RED, (int(d["x"]), int(d["y"])), 4)
        for bl in eb["bullets"]:
            pygame.draw.circle(self.cv, bl[7], (int(bl[0]), int(bl[1])), bl[6])
            pygame.draw.circle(self.cv, WHITE, (int(bl[0]), int(bl[1])), max(2, bl[6] // 3))
        for s in eb["shots"]:
            pygame.draw.line(self.cv, CYAN, (s[0], s[1]), (s[0] - s[2] * 0.022, s[1] - s[3] * 0.022), 4)
            pygame.draw.circle(self.cv, WHITE, (int(s[0]), int(s[1])), 3)
        # buddy + you
        self.draw_buddy(p, G)
        x, y = int(p["x"]), int(p["y"])
        if eb["dash_t"] > 0:
            for k in range(1, 4):
                gx, gy = x - eb["dash_dir"][0] * k * 16, y - eb["dash_dir"][1] * k * 16
                pygame.draw.circle(self.cv, (140, 200, 240), (int(gx), int(gy)), 15 - k * 3, 2)
        pygame.draw.ellipse(self.cv, (0, 0, 0), (x - 14, y + 10, 28, 10))
        if not (eb["inv"] > 0 and int(self.t * 20) % 2 == 0):
            pygame.draw.circle(self.cv, WHITE, (x, y), 15)
            pygame.draw.circle(self.cv, (50, 70, 120), (x, y), 15, 2)
            pygame.draw.ellipse(self.cv, CYAN, (x - 8, y - 9, 16, 12))
        for fx, fy, maxr, life, ml, col, w in eb["fx"]:
            pygame.draw.circle(self.cv, col, (int(fx), int(fy)), max(1, int(maxr * (1 - life / ml))), w)
        for text, col, fx, fy, life in eb["floats"]:
            self.txt(text, self.f_m, col, fx, fy, "center")
        # crosshair
        mx, my = pygame.mouse.get_pos()
        pygame.draw.circle(self.cv, (255, 255, 255), (mx, my), 9, 1)
        pygame.draw.line(self.cv, (255, 255, 255), (mx - 14, my), (mx - 5, my), 1)
        pygame.draw.line(self.cv, (255, 255, 255), (mx + 5, my), (mx + 14, my), 1)
        # HUD
        self.draw_hud()
        bw = 640
        bx0 = (W - bw) // 2
        self.txt(BOSS_NAME, self.f_m, RED, W // 2, 60, "midtop")
        frac = clamp(b["hp"] / BOSS_MAXHP, 0, 1)
        pygame.draw.rect(self.cv, (28, 20, 32), (bx0, 90, bw, 18), border_radius=4)
        if frac > 0:
            pygame.draw.rect(self.cv, (210, 50, 70), (bx0, 90, int(bw * frac), 18), border_radius=4)
        pygame.draw.rect(self.cv, (130, 110, 140), (bx0, 90, bw, 18), 2, border_radius=4)
        for f in (0.33, 0.66):
            pygame.draw.line(self.cv, (130, 110, 140), (bx0 + int(bw * f), 90), (bx0 + int(bw * f), 108), 2)
        # cooldown bars
        for i, (label, val, col) in enumerate([("DASH [SHIFT]", 1 - eb["dash_cd"] / 1.3, (100, 200, 255)),
                                                ("MEDKIT [H]", 1 - eb["med_cd"] / 6.0, (230, 90, 100))]):
            by = H - 66 + i * 20
            pygame.draw.rect(self.cv, (28, 32, 48), (16, by, 150, 14), border_radius=4)
            pygame.draw.rect(self.cv, col, (16, by, int(150 * clamp(val, 0, 1)), 14), border_radius=4)
            pygame.draw.rect(self.cv, (90, 98, 125), (16, by, 150, 14), 1, border_radius=4)
            self.txt(label, self.f_xs, WHITE, 22, by + 7, "midleft")
        if eb["banner"]:
            self.txt(eb["banner"][0], self.f_l, RED, W // 2, 190, "center")
            if eb["intro"] > 0:
                self.txt("Something huge is coming down from the sky...", self.f_s, WHITE, W // 2, 225, "center")
        if isinstance(self.near, tuple) and self.near[0] == "pad":
            self.prompt("Press E to flee to your ship (the boss keeps its damage)")
        else:
            self.txt("WASD move   Mouse / SPACE shoot   SHIFT dash   H medkit   ESC pause",
                     self.f_xs, WHITE, W // 2, H - 14, "midbottom")

    def draw_enemy(self, enemy, cx, cy, boss):
        t = self.t
        r = 150 if boss else 55 + min(40, enemy["hp"] // 3)
        col = ENEMY_COLOR.get(enemy["name"])
        if not col:
            rg = random.Random(enemy["name"])
            col = (rg.randint(110, 240), rg.randint(90, 230), rg.randint(90, 240))
        if self.cb["flash"] > 0:
            col = (255, 255, 255)
        cy = cy + math.sin(t * 2) * 8
        for i in range(12 if boss else 9):
            a = i * (2 * math.pi / (12 if boss else 9)) + t * 0.5
            x2, y2 = cx + math.cos(a) * r * 1.4, cy + math.sin(a) * r * 1.4
            pygame.draw.line(self.cv, col, (cx, cy), (x2, y2), 6 if boss else 4)
            pygame.draw.circle(self.cv, col, (int(x2), int(y2)), 6 if boss else 4)
        pygame.draw.circle(self.cv, col, (int(cx), int(cy)), int(r))
        pygame.draw.circle(self.cv, tuple(int(c * 0.6) for c in col), (int(cx), int(cy)), int(r), 4)
        eyes = [(-0.45, -0.2), (0.45, -0.2), (0, -0.45), (-0.25, 0.05), (0.25, 0.05)] if boss else [(-0.35, -0.15), (0.35, -0.15)]
        for ex, ey in eyes:
            er = int(r * (0.15 if boss else 0.2))
            pygame.draw.circle(self.cv, WHITE, (int(cx + ex * r), int(cy + ey * r)), er)
            pygame.draw.circle(self.cv, (20, 0, 30), (int(cx + ex * r + math.sin(t * 2) * 3), int(cy + ey * r)), max(2, er // 2))
        pygame.draw.arc(self.cv, (30, 0, 20), (cx - r * 0.45, cy + r * 0.1, r * 0.9, r * 0.5), math.pi, 2 * math.pi, 4)

    def combat_buttons(self):
        w, gap = 220, 20
        x0 = (W - 4 * w - 3 * gap) // 2
        return [pygame.Rect(x0 + i * (w + gap), H - 78, w, 50) for i in range(4)]

    def draw_combat(self):
        cb, G = self.cb, self.G
        e = cb["enemy"]
        if cb["boss"]:
            self.cv.fill((14, 4, 26))
            self.draw_stars()
        else:
            st = PLANET_STYLE.get(G["location"], dict(bg=(30, 30, 50)))
            self.cv.fill(tuple(int(c * 0.55) for c in st["bg"]))
        self.draw_enemy(e, W // 2, 250, cb["boss"])
        self.txt(e["name"], self.f_l, WHITE, W // 2, 24, "midtop")
        self.bar(W // 2 - 220, 70, 440, 20, cb["hp"], e["hp"], (200, 60, 200), "ENEMY")
        # player
        pygame.draw.circle(self.cv, WHITE, (130, 380), 22)
        pygame.draw.ellipse(self.cv, CYAN, (118, 370, 24, 18))
        self.bar(60, 420, 220, 20, G["hp"], MAX_STAT, (210, 70, 80), "YOU")
        if cb["defending"]:
            pygame.draw.circle(self.cv, CYAN, (130, 380), 34, 3)
        # log
        box = pygame.Rect(320, 400, W - 380, 150)
        pygame.draw.rect(self.cv, PANEL, box, border_radius=8)
        pygame.draw.rect(self.cv, EDGE, box, 2, border_radius=8)
        for i, (text, color) in enumerate(cb["log"][-6:]):
            self.txt(text, self.f_s, color, box.x + 14, box.y + 10 + i * 23)
        for text, color, x, y, life in cb["floats"]:
            self.txt(text, self.f_l, color, x, y, "center")
        mouse = pygame.mouse.get_pos()
        labels = ["[1] Attack", "[2] Defend", f"[3] Medkit x{G['inv'].get('Medkit', 0)}",
                  "[4] Flee" if not cb["boss"] else "[4] No escape"]
        for r, lab in zip(self.combat_buttons(), labels):
            hover = r.collidepoint(mouse)
            pygame.draw.rect(self.cv, (36, 46, 80) if hover else (22, 28, 50), r, border_radius=8)
            pygame.draw.rect(self.cv, CYAN if hover else EDGE, r, 2, border_radius=8)
            self.txt(lab, self.f_m, WHITE, r.centerx, r.centery, "center")
        for i, (text, color, life) in enumerate(self.toasts[-2:]):
            self.txt(text, self.f_s, color, W // 2, 120 + i * 22, "midtop")

    def menu_layout(self, m):
        n = len(m["opts"])
        if not m.get("panel", True):
            bw, bh, gap = 360, 46, 10
            x = (W - bw) // 2
            return None, [pygame.Rect(x, 400 + i * (bh + gap), bw, bh) for i in range(n)]
        bh, gap, pw = 40, 6, 720
        body_h = 26 * len(m["body"])
        ph = 70 + body_h + (12 if m["body"] else 0) + n * (bh + gap) + 18 + 24 * len(m["footer"])
        px, py = (W - pw) // 2, max(10, (H - ph) // 2)
        y0 = py + 70 + body_h + (12 if m["body"] else 0)
        rects = [pygame.Rect(px + 30, y0 + i * (bh + gap), pw - 60, bh) for i in range(n)]
        return pygame.Rect(px, py, pw, ph), rects

    def draw_menu(self):
        m = self.menu
        self.draw_scene(m["bg"])
        panel, rects = self.menu_layout(m)
        if panel:
            self.dim(150)
            pygame.draw.rect(self.cv, PANEL, panel, border_radius=12)
            pygame.draw.rect(self.cv, EDGE, panel, 2, border_radius=12)
            self.txt(m["title"], self.f_l, YELLOW, panel.centerx, panel.y + 16, "midtop")
            for i, line in enumerate(m["body"]):
                self.txt(line, self.f_s, WHITE, panel.centerx, panel.y + 70 + i * 26, "midtop")
            fy = rects[-1].bottom + 10 if rects else panel.y + 80
            for i, f in enumerate(m["footer"]):
                text, color = f if isinstance(f, tuple) else (f, WHITE)
                self.txt(text, self.f_s, color, panel.centerx, fy + i * 24, "midtop")
        mouse = pygame.mouse.get_pos()
        for i, ((label, hint, _), r) in enumerate(zip(m["opts"], rects)):
            hover = r.collidepoint(mouse)
            pygame.draw.rect(self.cv, (36, 46, 80) if hover else (22, 28, 50), r, border_radius=8)
            pygame.draw.rect(self.cv, CYAN if hover else EDGE, r, 2, border_radius=8)
            num = "0" if i == 9 else str(i + 1)
            self.txt(f"[{num}] {label}", self.f_s, WHITE, r.x + 14, r.centery, "midleft")
            if hint:
                self.txt(hint, self.f_xs, GREY, r.right - 14, r.centery, "midright")

    def draw_popup(self):
        p = self.pop
        self.draw_scene(p["bg"])
        self.dim(150)
        lines = p["lines"]
        pw = 760
        ph = 80 + 28 * len(lines) + (40 if p["title"] else 0)
        r = pygame.Rect((W - pw) // 2, (H - ph) // 2, pw, ph)
        pygame.draw.rect(self.cv, PANEL, r, border_radius=12)
        pygame.draw.rect(self.cv, EDGE, r, 2, border_radius=12)
        y = r.y + 20
        if p["title"]:
            self.txt(p["title"], self.f_l, YELLOW, r.centerx, y, "midtop")
            y += 44
        for text, color in lines:
            self.txt(text, self.f_s, color, r.centerx, y, "midtop")
            y += 28
        self.txt("Press Enter or click to continue", self.f_xs, GREY, r.centerx, r.bottom - 12, "midbottom")

    def draw_title_bg(self):
        self.cv.fill((5, 7, 16))
        self.draw_stars()
        cx, cy = W // 2, 230
        for i in range(3):
            pygame.draw.ellipse(self.cv, (40 + i * 20, 60 + i * 20, 120 + i * 30),
                                (cx - 260 + i * 40, cy - 40 + i * 12, 520 - i * 80, 80 - i * 16), 2)
        pygame.draw.circle(self.cv, (200, 90, 55), (int(cx + math.cos(self.t) * 220), int(cy + math.sin(self.t) * 28)), 14)
        self.txt("ORBIT", self.f_xl, WHITE, cx, 150, "midtop")
        self.txt("2D  -  a space survival adventure", self.f_m, CYAN, cx, 270, "midtop")
        self.txt("Fly the system. Visit colonies. Collect four cores. Survive the void.", self.f_s, GREY, cx, 310, "midtop")

    def draw_scene(self, name):
        if name == "title":
            self.draw_title_bg()
        elif name == "planet" and self.pl:
            self.draw_planet()
        elif name == "combat" and self.cb:
            self.draw_combat()
        elif name == "boss" and self.eb:
            self.draw_boss()
        else:
            self.draw_space()

    def draw_end(self, dead):
        self.cv.fill((4, 5, 12))
        self.draw_stars()
        cx = W // 2
        if dead:
            self.txt("YOU DIED", self.f_xl, RED, cx, 150, "midtop")
            self.txt(f"Cause: {self.cause}", self.f_m, WHITE, cx, 270, "midtop")
            self.txt("Your progress was erased. Better luck next time.", self.f_s, GREY, cx, 310, "midtop")
        else:
            info = self.end_info
            self.txt("ENDING", self.f_m, GREY, cx, 90, "midtop")
            self.txt(info["title"], self.f_l, YELLOW, cx, 130, "midtop")
            for i, l in enumerate(info["lines"]):
                self.txt(l, self.f_s, WHITE, cx, 220 + i * 30, "midtop")
            self.txt(f"Final score: {info['score']}", self.f_l, GREEN, cx, 340, "midtop")
            self.txt(f"turns {self.G['turns']}   kills {self.G['kills']}   worlds surveyed {len(self.G['surveyed'])}",
                     self.f_s, GREY, cx, 390, "midtop")
        self.txt("Press Enter to return to the title", self.f_s, CYAN, cx, 520, "midtop")

    def draw_name(self):
        self.draw_title_bg()
        self.dim(110)
        r = pygame.Rect(W // 2 - 260, 380, 520, 130)
        pygame.draw.rect(self.cv, PANEL, r, border_radius=12)
        pygame.draw.rect(self.cv, EDGE, r, 2, border_radius=12)
        self.txt("What's your name, pilot?", self.f_m, WHITE, r.centerx, r.y + 18, "midtop")
        cursor = "_" if int(self.t * 2) % 2 == 0 else " "
        self.txt(self.name_text + cursor, self.f_l, YELLOW, r.centerx, r.y + 58, "midtop")
        self.txt("Enter to start   Esc to go back", self.f_xs, GREY, r.centerx, r.bottom - 10, "midbottom")

    def draw_adminpw(self):
        self.draw_scene(self.admin_back)
        self.dim(170)
        r = pygame.Rect(W // 2 - 260, 260, 520, 150)
        pygame.draw.rect(self.cv, PANEL, r, border_radius=12)
        pygame.draw.rect(self.cv, EDGE, r, 2, border_radius=12)
        self.txt("ADMIN ACCESS", self.f_m, YELLOW, r.centerx, r.y + 16, "midtop")
        cursor = "_" if int(self.t * 2) % 2 == 0 else " "
        self.txt("*" * len(self.admin_text) + cursor, self.f_l, WHITE, r.centerx, r.y + 52, "midtop")
        if self.admin_err:
            self.txt("Wrong password.", self.f_s, RED, r.centerx, r.y + 102, "midtop")
        self.txt("Enter to confirm   Esc to cancel", self.f_xs, GREY, r.centerx, r.bottom - 10, "midbottom")

    def draw(self):
        m = self.mode
        if m == "menu":
            self.draw_menu()
        elif m == "popup":
            self.draw_popup()
        elif m == "name":
            self.draw_name()
        elif m == "adminpw":
            self.draw_adminpw()
        elif m == "ending":
            self.draw_end(False)
        elif m == "dead":
            self.draw_end(True)
        elif m == "combat":
            self.draw_combat()
        elif m == "boss":
            self.draw_boss()
        elif m == "planet":
            self.draw_planet()
        else:
            self.draw_space()
        self.screen.fill((0, 0, 0))
        ox = oy = 0
        if self.shake > 0:
            ox = random.randint(-6, 6)
            oy = random.randint(-6, 6)
        self.screen.blit(self.cv, (ox, oy))
        pygame.display.flip()

    # -------------------------------------------------------------- loop
    async def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)

            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    self.quit()
                elif ev.type == pygame.KEYDOWN:
                    self.on_key(ev)
                elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    self.on_click(ev.pos)

            self.update(dt)
            self.draw()

            await asyncio.sleep(0)

async def main():
    game = Game()
    await game.run()

if __name__ == "__main__":
    asyncio.run(main())