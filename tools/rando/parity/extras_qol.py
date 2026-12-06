"""Parity plugin for quality-of-life and time-saver settings from Ship of Harkinian (SoH) and the 3DS randomizer
(OoT3DR) that OoTR doesn't have. Every one is a remake setting (remake_*) and off by default. With all of them
off the plugin changes nothing, no logic and no patch.

tools/rando/parity/_extras_qol_build.py reads the
game facts (scene steps, save-data rows, pack rows) from the game files into data/rando/extras_qol_data.json.
Rerun it after a game update, it stops when a fact differs. data/rando/logic/extras_qol.json describes the rule
rewrites, and this plugin applies them through OoTR's logic reader only when an option is on.

Settings (value: default first):
- remake_skip_talon False | True (SoH Shuffle Weird Egg "Skip Waking Talon"): a new file starts with Talon
  already woken and back at Lon Lon Ranch. That's Goto_HyruleCastle at Step04 plus the lasting flags of the wake-up
  scene. Malon's castle egg is skipped and stays OoTR's vanilla Weird Egg, out of logic. Needs the Weird Egg and
  Chicken unshuffled.
- remake_early_grannys_shop False | True (SoH Early Granny's Shop): with shuffle_expensive_merchants and the adult
  trade unshuffled, Granny's item is in logic from the start. The remake's merchant scene already sells it the
  first time you talk to her, but OoTR's rule waited for the Odd Mushroom.
- remake_full_wallets False | True (SoH Full Wallets): every wallet comes full and a new file starts with a full
  wallet. The pouch can't fill rupees, so a step after the shared pouch add opens the rupee counter and fills it
  (parity/_full_wallet.py).
- remake_frog_song_timer 1 | 2 | 3 | 4 (OoT3DR Frog Song Timer): the frogs' final song gives this many times the
  seconds per note.
- remake_skip_song_replays False | True (OoT3DR Skip Song Replays): after you play a song, the wait for its
  replay is cut down to a moment before the song takes effect. The tune itself still plays.
- remake_slingshot_beehives False | True (SoH Slingshot/Bow Break Beehives): the Slingshot breaks beehives (the Bow
  already does in the remake), in logic too.
- remake_damage_multiplier "normal" | "x8" | "x16" | "god" (SoH / OoT3DR Damage Multiplier x8 and x16, beyond
  OoTR's values, and God mode): everything that hurts Link, scaled the way OoTR's damage_multiplier scales it
  (player_damage_ops). Logic treats x8 and x16 as one-hit KO. God mode is every hurt at 0, and hits don't knock Link
  back (parity/_difficulty.py knockback_plan); logic stays as it is. Falling into a pit or lava still costs a heart
  (the game's code, see LIMITATIONS.md).
- remake_enemy_health 100, or a whole percent from 50 to 500 (0.5x to 5x): every enemy's and boss's health
  (MaxLife) in percent, rounded, at least 1 and at most 99. The two at 100 or more (Deku Scrubs, Morpha's tentacles)
  stay, since a scripted hit is what beats them. 25 is Insta-kill: every enemy and boss at 1 (those two
  still stay).
- remake_one_hit_bosses False | True: every boss at 1 health (BOSS_LIFE: the dungeon bosses'
  life files, not Morpha's tentacles), over Enemy Health.
- remake_sunlight_arrows False | True: a Light Arrow lights a sun switch like the Mirror
  Shield's beam (parity/_gaps_fire.py sun_ops). In logic, the Spirit Temple's Near Four
  Armos and Topmost chests and the Spirit Trial's end take Mirror_Shield or Light Arrows.
- remake_enemy_damage 100, or a whole percent from 50 to 500 (0.5x to 5x): what every enemy's,
  boss's and enemy shot's hits are worth (enemy_damage_ops). Grabs, traps, falls and the like aren't enemy hits: the
  damage multipliers cover those.
- remake_no_gossip_fairies False | True: a song played at a Gossip Stone brings no fairy.
  The stone's song steps (GossipStone:BlewOcarinaByPlayer) tell its fairy maker the ocarina wasn't played (Event21)
  and end where the fairy scene would start (Event109, the game's own "no fairy this time" end). OoTR's "Gossip Stone
  Fairy" logic events (a fairy for a bottle) are off. Not with remake_shuffle_stone_fairies, whose items come from
  that fairy. The Sun's Song and Song of Storms fairy spots are another thing and stay.
- remake_no_z_targeting False | True: enemies can't be locked on to. Each enemy's lock-on
  target (Attention/ClientParam, type LockOn, action None) becomes the type the game gives a target Link only looks
  at (LookOnly, like the Kokiri Forest stage's Deku Scrub). Talking, signs, checking and aiming are untouched.
- remake_skip_pickup_text False | True (SoH Skip Pickup Messages): no "You got a
  Green Rupee!" window the first time you pick up a rupee, a recovery heart, a magic jar, arrows, Deku Seeds, Deku
  Nuts, Deku Sticks, bombs or bombchus. A new file starts with their window already seen
  (HavePlayedGetEvent.<item>, keyed by the item the pickup gives), which is what every later pickup checks. The
  first nut and stick are also what hand out their small bags, so a new file starts with those bags, empty, unless
  the bags are shuffled (extras_items) or the starting items already give one.
- remake_faster_blocks False | True (SoH Faster Block Push): push blocks move twice as fast. Each one's move curve
  (frame -> share of one push) runs in half the frames, so a block still stops on the same spots.
- remake_dpad_gear "off" | "hold" | "wheel" | "wheel_tunics" (with the remake's own
  unfinished gear wheels):
  "hold": holding D-pad up switches to the next accessory you have (Lens of Truth, masks, amiibo masks) and D-pad down
  swaps the Hover and Iron Boots, without pausing (parity/_extras_dpad.py); a tap still puts the gear on or takes it
  off. "wheel": holding them opens the game's item wheel on your accessories or boots, with their icons, and letting
  go puts the pick on the way the Equipment menu does; a tap puts the gear on or takes it off when you let go, so a
  hold never toggles it. That one is a code patch too, so the game has to be built again in Longshot
  (parity/_extras_wheel.py), and the gear's pouch rows get their item kinds (the wheel's icons). "wheel_tunics": the
  wheels, plus holding D-pad left opens one on the adult's tunics (once you have the Goron or Zora tunic); D-pad left
  is the ocarina's, so a tap there plays it when you let go. No gear slot greys out in water. "off" reads as "hold"
  where Link can own two masks at once (_extras_dpad.owns_masks), since that's how you switch masks.
- remake_navi_return "off" | "dungeons" | "everywhere": D-pad right asks Navi for a trip back,
  the way the N64 game's save and quit did: to a dungeon's entrance, and with "everywhere" also home from the overworld
  (Kokiri Forest as a child, the Temple of Time as an adult). The details are in parity/_extras_navi.py.
- remake_skip_movies False | True: the opening movie (Dm_Kokiri_0000) and the first credits
  movie (Dm_StaffCredit_0005) can be skipped like every other cutscene. They're the only two story scenes whose
  scene settings name the game's DisableSkip component (the third is a title screen demo, left alone), so their
  lists lose that one entry.
- remake_skip_intro False | True: a new file starts in Link's house without the
  opening movie or Navi's wake-up scene. The movie's entry starts at the step after it, the scene's step is passed
  the way the game's own skip goes on (the "skipped" case), both count as played, and the field music starts as it
  does after a skip.
- remake_early_beds False | True: beds let you sleep to morning or night before you've
  met Zelda. The bed flow's three "met Zelda yet?" switches take the met-Zelda way.
- remake_fishing_any_fish False | True: the fishing pond owner gives his child and adult prizes for
  any fish, whatever its size, one caught with the sinking lure, or a loach (unless the loach's reward is shuffled,
  which keeps its own path). In English his lines say any fish wins. The details are in parity/_fishing.py.
- remake_faster_skull_kid False | True: the Skull Kids' ocarina game in the Lost Woods is
  one turn of 6 notes, and winning it gives the prize. The details are in parity/_skull_kid.py.
- remake_native_tracker "off" | "on" | "compass": the tracker in the game's own map. Every check gets an icon on its
  area's map, the pause map and the minimap, shown while it's in logic (rando/logic_map.py) and gone once you get
  it; "compass" shows a dungeon's icons once you have its compass. It's made after the seed (generate.py, from
  tracker.json) by rando/native_tracker.py, with a code patch (parity/_native_tracker_code.py), so the game has to
  be built again in Longshot.
- remake_shorter_timers "off" | "three_quarters" | "half": the dungeons' timed floor switches,
  timed eye switches and burning-out torches give 75% or 50% of their time, each kept winnable by a floor.
- remake_unbreakable_bowling_grass False | True: the bushes in the Bombchu
  Bowling lanes can't be broken, so the Bombchus go round them.
- remake_enemy_speed 100, or a whole percent from 75 to 200 (0.75x to 2x): enemies move and attack
  that much faster or slower; bosses keep their pace.
- remake_enemies_respawn False | True: ordinary enemies you beat come back once you
  leave and return, like the game's own "always respawn" ones; bosses, minibosses and puzzle enemies don't.
- remake_no_bottles_in_combat False | True: no drinking from a bottle or letting out
  what's in it while an enemy is after you (the battle music plays) or in a boss fight; Link shakes his head.
- remake_no_dupe_bottles False | True: no second bottle of the same thing. Catching, buying
  and milking a cow are refused while a bottle holds that already; things handed to you in a scene aren't checked.
- remake_limited_ammo False | True: pots, grass, rocks, crates and enemies
  drop no arrows, Deku Seeds, bombs, Deku Nuts or Deku Sticks (a green rupee instead); the game's own supplies where
  a puzzle or a fight needs ammo, and the Deku Babas' sticks and nuts, stay. The logic follows
  (data/rando/logic/extras_qol.json): OoTR's nut and stick pots only count where the remake's pots still drop them,
  and the Bombs, Bow and Slingshot helpers need a shop or scrub that sells their ammo (OoTR's bombchu way).
- remake_lose_heart_on_death False | True: each Try Again after a game over costs a heart
  container, down to 3 hearts. With a goal that wants hearts, dying too much can leave you short for good; the app
  warns about that pair instead of turning it down.
- remake_enemy_regen False | True: enemies, bosses too, slowly heal (1 every few seconds, never
  past their maximum) while they're alive.
- remake_fairy_helps_enemies False | True: a bottled fairy you let out, or one that
  saves you from a game over, heals the enemies around you to full as well.
  The details of these ten are in parity/_difficulty.py.
- remake_unequip_gear False | True: in the Equipment menu, picking the
  sword or shield you have on takes it off, and picking it again puts it back. A code patch
  (parity/_unequip_code.py), so the game has to be built again in Longshot.
- remake_no_objective_card False | True: no card pops up when a quest moves on;
  Threads of Time still follows the quests (parity/_quest_card.py).
- remake_no_low_health_warnings False | True: at low health Link doesn't hunch
  over, pull a face or pulse red (parity/_low_health.py); the beep is OoTR's sfx_low_hp.
- remake_kakariko_owl False | True: an owl just inside the Kakariko gate flies a child Link to
  Kokiri Forest whenever he asks; the logic gets that child exit (parity/_kak_owl.py).
- remake_deku_bridge_safe False | True: the wooden bridge in the Deku Tree's slingshot room
  never breaks; neither of its two falling pieces listens for Link or for the other one (parity/_deku_bridge.py).
  No logic change.
- remake_gerudo_bridge_open False | True: Gerudo Valley's bridge is mended from the start
  (parity/_gerudo_bridge.py), and the logic lets an adult cross it both ways (GV_BRIDGE).
- remake_bombchu_shop_open False | True: the Market's Bombchu Shop works from the start
  (at night), not after King Dodongo (parity/_bombchu.py), and its 8 items lose that rule in the logic.
- remake_bombchu_bowling "open" | "vanilla" | "bomb_bag" | "bombchu_bag": when Bombchu
  Bowling opens. Open is ours (OoTR's), vanilla waits for King Dodongo, bomb_bag for a Bomb Bag (or the Bombchu Bag,
  with free_bombchu_drops) and bombchu_bag for the Bombchu Bag (needs free_bombchu_drops). That's in the game
  (parity/_bombchu.py, a story gaps module) and on the alley's prizes in the logic.
- remake_start_reward "off" | "stone" | "medal" | "any": a new file starts holding one
  Spiritual Stone or Medallion, picked from the seed. Its own copy stays where the seed put it. The logic doesn't
  count the head start, so a seed never waits on it (world_settings.start_reward).
- remake_goal_messages False | True: the item get that reaches the rainbow bridge's, the Light
  Arrow cutscene's or Ganon's boss key's count says so, once (parity/_goal_messages.py).
- remake_keys_page False | True: Threads of Time shows one quest, Dungeon Keys, with
  each dungeon's Small Keys (held now, found / in this seed) and Boss Key, in place of the game's quests, which
  still move on as usual (parity/_keys_page.py).
- remake_cucco_revenge, remake_harder_talon_cuccos, remake_zora_ambush, remake_fireball_storms,
  remake_special_encounters, remake_mega_like_likes False | True, remake_more_enemies "off" | "half" | "double"
  (just for fun): one hit angers the Cuccos; Talon's game has 20 seconds, more Cuccos and
  Cuccos that don't sit still; Skulltulas in Zora's Domain's hidden hole that drop behind you; flaming rocks falling
  on three stretches of Hyrule Field and the castle garden; Dead Hands in two holes and an Iron Knuckle in the field;
  big Like Likes in the Deku Tree's meadow that eat a shield and give it back when killed; some plain pots are
  flying pots (remake_fake_pots; a pot that's a check in the seed stays a pot); both sticks held in and D-pad Down
  makes a random enemy in front of Link, Up the same again (remake_spawn_combo); a twin next to every plain enemy, or
  about every other one (parity/_chaos.py).
"""
import json
import math
import struct
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tools", "rando"))

DATA_PATH = os.path.join(HERE, "data", "rando", "extras_qol_data.json")
LOGIC_PATH = os.path.join(HERE, "data", "rando", "logic", "extras_qol.json")
_data = _logic = None

OWNS = {}
REMAKE_SETTINGS = {
    "remake_skip_talon": (False, True),
    "remake_early_grannys_shop": (False, True),
    "remake_full_wallets": (False, True),
    "remake_frog_song_timer": (1, 2, 3, 4),
    "remake_skip_song_replays": (False, True),
    "remake_slingshot_beehives": (False, True),
    "remake_damage_multiplier": ("normal", "x8", "x16", "god"),
    "remake_skip_pickup_text": (False, True),
    "remake_faster_blocks": (False, True),
    "remake_dpad_gear": ("off", "hold", "wheel", "wheel_tunics"),
    "remake_navi_return": ("off", "dungeons", "everywhere"),
    "remake_skip_movies": (False, True),
    "remake_skip_intro": (False, True),
    "remake_early_beds": (False, True),
    "remake_fishing_any_fish": (False, True),
    "remake_faster_skull_kid": (False, True),
    "remake_native_tracker": ("off", "on", "compass"),
    "remake_enemy_health": None,  # a whole percent, 50 to 500 (check_settings; the app steps it by 25)
    "remake_enemy_damage": None,  # the same
    "remake_one_hit_bosses": (False, True),
    "remake_sunlight_arrows": (False, True),
    "remake_no_gossip_fairies": (False, True),
    "remake_no_z_targeting": (False, True),
    "remake_shorter_timers": ("off", "three_quarters", "half"),
    "remake_unbreakable_bowling_grass": (False, True),
    "remake_enemy_speed": None,  # a whole percent, 75 to 200 (check_settings; the app steps it by 25)
    "remake_enemies_respawn": (False, True),
    "remake_no_bottles_in_combat": (False, True),
    "remake_no_dupe_bottles": (False, True),
    "remake_limited_ammo": (False, True),
    "remake_lose_heart_on_death": (False, True),
    "remake_enemy_regen": (False, True),
    "remake_fairy_helps_enemies": (False, True),
    "remake_unequip_gear": (False, True),
    "remake_no_objective_card": (False, True),
    "remake_no_low_health_warnings": (False, True),
    "remake_kakariko_owl": (False, True),
    "remake_deku_bridge_safe": (False, True),
    "remake_gerudo_bridge_open": (False, True),
    "remake_bombchu_shop_open": (False, True),
    "remake_bombchu_bowling": ("open", "vanilla", "bomb_bag", "bombchu_bag"),
    "remake_start_reward": ("off", "stone", "medal", "any"),
    "remake_goal_messages": (False, True),
    "remake_keys_page": (False, True),
    "remake_cucco_revenge": (False, True),
    "remake_harder_talon_cuccos": (False, True),
    "remake_zora_ambush": (False, True),
    "remake_fireball_storms": (False, True),
    "remake_special_encounters": (False, True),
    "remake_more_enemies": ("off", "half", "double"),
    "remake_mega_like_likes": (False, True),
    "remake_fake_pots": (False, True),
    "remake_spawn_combo": (False, True),
}
REMAKE_DEFAULTS = {"remake_skip_talon": False, "remake_early_grannys_shop": False, "remake_full_wallets": False,
                   "remake_frog_song_timer": 1, "remake_skip_song_replays": False,
                   "remake_slingshot_beehives": False, "remake_damage_multiplier": "normal",
                   "remake_skip_pickup_text": False, "remake_faster_blocks": False, "remake_dpad_gear": "off",
                   "remake_navi_return": "off", "remake_skip_movies": False,
                   "remake_skip_intro": False, "remake_early_beds": False,
                   "remake_fishing_any_fish": False, "remake_faster_skull_kid": False,
                   "remake_native_tracker": "off", "remake_enemy_health": 100, "remake_enemy_damage": 100,
                   "remake_one_hit_bosses": False, "remake_sunlight_arrows": False,
                   "remake_no_gossip_fairies": False, "remake_no_z_targeting": False,
                   "remake_shorter_timers": "off", "remake_unbreakable_bowling_grass": False,
                   "remake_enemy_speed": 100, "remake_enemies_respawn": False,
                   "remake_no_bottles_in_combat": False, "remake_no_dupe_bottles": False,
                   "remake_limited_ammo": False, "remake_lose_heart_on_death": False,
                   "remake_enemy_regen": False, "remake_fairy_helps_enemies": False, "remake_unequip_gear": False,
                   "remake_no_objective_card": False, "remake_no_low_health_warnings": False,
                   "remake_kakariko_owl": False, "remake_deku_bridge_safe": False,
                   "remake_gerudo_bridge_open": False, "remake_bombchu_shop_open": False,
                   "remake_bombchu_bowling": "open", "remake_start_reward": "off",
                   "remake_goal_messages": False, "remake_keys_page": False, "remake_cucco_revenge": False,
                   "remake_harder_talon_cuccos": False, "remake_zora_ambush": False,
                   "remake_fireball_storms": False, "remake_special_encounters": False,
                   "remake_more_enemies": "off", "remake_mega_like_likes": False,
                   "remake_fake_pots": False, "remake_spawn_combo": False}
DAMAGE = {"x8": 8.0, "x16": 16.0, "god": 0.0}
INSTA_KILL = 25  # remake_enemy_health's stop below 50: every enemy and boss at 1
BOSS_LIFE = ("Life/LifeParameters/Enemy_DungeonBoss_", "Tentacle")  # a boss's life file (prefix, but not with this)
CHAOS = ("remake_cucco_revenge", "remake_harder_talon_cuccos", "remake_zora_ambush",  # parity/_chaos.py
         "remake_fireball_storms", "remake_special_encounters", "remake_mega_like_likes",
         "remake_fake_pots", "remake_spawn_combo")
GRAB_DEFAULT = 2  # a grab's damage a tick when its file names none: the game's own (quarter hearts)
OHKO_HURT = 999   # more than any life (80 quarter hearts at most): anything that hurts takes every heart
REPLAY_FRAMES = 10  # what's left of each song's replay wait: a moment before the song takes effect
TALON_EXP = "Goto_HyruleCastle_IsAfter_Step03_02_Exp"  # Step04 or later: Talon woken
POUCH_INFO = "RSDB/PouchActorInfo.Product.111.rstbl.byml.zs"
SKIP_LOCK = "SkipSetting"  # the component naming DisableSkip.engine__event__SkipSetting.bgyml (IsDisableSkip true)
SKIP_LOCK_FILE = "Event/EventSetting/EventSettingComponent/SkipSetting/DisableSkip.engine__event__SkipSetting.bgyml"
LOCKED_MOVIES = tuple(f"Event/EventSetting/EventSettingComponentList/{m}.engine__event__EventSettingComponentList.bgyml"
                      for m in ("Dm_Kokiri_0000", "Dm_StaffCredit_0005"))
# remake_skip_intro: OpeningEvent (read from the files). The opening movie is the first step of
# Opening_LoadingKokiriForest, and Opening_Introduction plays Navi's wake-up, then asks if it was skipped (case 0 goes
# on to the skip's own steps) and later if the field music is held (case 0 starts it).
INTRO = {"file": "OpeningEvent",
         "movie": ("Opening_LoadingKokiriForest", "Event3", "Dm_Kokiri_0000", "Event18"),
         "scene": ("Event27", "Event5", "Dm_Kokiri_0030", "Event23", "Event25"),
         "bgm": ("Event17", "Event4"),
         # nothing reads the movie's, Kokiri Forest's level logic reads the wake-up's
         "played": ("HavePlayedEvent.Dm_Kokiri_0000", "HavePlayedEvent.Dm_Kokiri_0030")}
# remake_early_beds: LinkSleepInBed's three "met Zelda yet?" switches and where their case 0 (met) goes
BEDS = ("LinkSleepInBed", "HavePlayedEvent.HyruleCastle_Goto_HyruleCastle_MeetZelda",
        {"Event92": "Event61", "Event187": "Event177", "Event168": "Event181"})
GRANNY = "Kak Granny Buy Blue Potion"
GOSSIP = ("GossipStone", "Event21", "Event109")  # the stone's flow, its "ocarina played" step, its fairy gate
GOSSIP_EVENT = "Gossip Stone Fairy"  # OoTR's logic event: a fairy from a stone, for a bottle


def data():
    global _data
    if _data is None:
        _data = json.load(open(DATA_PATH, encoding="utf-8"))
    return _data


def logic():
    global _logic
    if _logic is None:
        _logic = json.load(open(LOGIC_PATH, encoding="utf-8"))["options"]
    return _logic


def value(settings, key):
    v = (getattr(settings, "remake", None) or {}).get(key, REMAKE_DEFAULTS[key])
    if key == "remake_dpad_gear" and v == "off":
        from parity import _extras_dpad
        if _extras_dpad.owns_masks(settings):
            return "hold"  # the D-pad is how you switch masks (parity/_extras_dpad.py)
    return v


def active(settings):
    """{setting: value} of the options that are on."""
    return {k: value(settings, k) for k in REMAKE_SETTINGS if value(settings, k) != REMAKE_DEFAULTS[k]}


def pouch_chain(settings):
    """True if world_plan builds the chain of steps after the pouch add (parity/_after_add.py) for these settings:
    Full Wallets, or goal messages with a goal to tell. The story plugin's zora_fountain 'fast' letter step then joins
    it as the last segment (_gaps_story.pouch_segment) instead of hooking GetPouchContent Event0 itself, since two
    hooks on one step leave only the one applied last."""
    if not active(settings):
        return False
    if value(settings, "remake_full_wallets"):
        return True
    if value(settings, "remake_goal_messages"):
        from parity import _goal_messages
        return bool(_goal_messages.goals(settings))
    return False


def claimed_rows(world):
    """Scene IDs (config/scene_rows.json) this seed takes for itself: Navi's return scene. parity/chests.py budgets
    the rows."""
    if value(getattr(world, "settings", None), "remake_navi_return") == "off":
        return []
    from parity import _extras_navi
    return [_extras_navi.ROW]


def _child_trade(settings):
    return set(getattr(settings, "shuffle_child_trade", None) or ())


def _skip_child_zelda(settings):
    starting = getattr(settings, "starting_items", None) or {}
    return "Zeldas Letter" in starting


def talon_on(settings):
    """remake_skip_talon, unless skip child Zelda already wakes Talon (story plugin)."""
    return bool(value(settings, "remake_skip_talon")) and not _skip_child_zelda(settings)


def story_guards(settings):
    """[(file, step, expression)] the story plugin puts in front of castle-story steps for remake_skip_talon. The story
    plugin guards some of the same steps (the first Market walk), and two plans each sending a step's way in to their
    own guard leave only the last one standing. So when it's on, these go in its chain of hooks (story.world_plan),
    where every guard of a step runs. Without it we make our own (world_plan)."""
    if not talon_on(settings):
        return []
    import generate
    if "story" not in generate.enabled_plugins():
        return []
    return [("Goto_HyruleCastle", event, TALON_EXP) for event in sorted(data()["talon"]["steps"])]


def granny_on(settings):
    """remake_early_grannys_shop, only where it changes anything (Granny's item shuffled, the adult trade not)."""
    return (bool(value(settings, "remake_early_grannys_shop"))
            and bool(getattr(settings, "shuffle_expensive_merchants", False))
            and not getattr(settings, "adult_trade_shuffle", False))


# Settings
def check_settings(settings):
    out = []
    remake = getattr(settings, "remake", None) or {}
    for k, v in remake.items():
        if k in ("remake_enemy_health", "remake_enemy_damage"):
            insta = k == "remake_enemy_health" and v == INSTA_KILL
            if isinstance(v, bool) or not isinstance(v, int) or not (50 <= v <= 500 or insta):
                out.append(f"{k} = {v!r}: a whole percent from 50 to 500 (100 is normal)" +
                           (f", or {INSTA_KILL} for Insta-kill" if k == "remake_enemy_health" else ""))
            continue
        if k == "remake_enemy_speed":
            if isinstance(v, bool) or not isinstance(v, int) or not 75 <= v <= 200:
                out.append(f"{k} = {v!r}: a whole percent from 75 to 200 (100 is normal)")
            continue
        if k in REMAKE_SETTINGS:
            ok = REMAKE_SETTINGS[k]
            if v not in ok or isinstance(v, bool) != isinstance(ok[0], bool):
                out.append(f"{k} = {v!r}: extras_qol can make {', '.join(map(repr, ok))}")
            continue
    if remake.get("remake_skip_talon") is True and _child_trade(settings) & {"Weird Egg", "Chicken"}:
        out.append("remake_skip_talon with a shuffled Weird Egg or Chicken: Talon starts awake, so Malon's castle egg "
                   "(and its check) is skipped, so leave the Weird Egg and Chicken unshuffled")
    if remake.get("remake_no_gossip_fairies") is True and remake.get("remake_shuffle_stone_fairies") is True:
        out.append("remake_no_gossip_fairies with remake_shuffle_stone_fairies: the stones' items come from the fairy "
                   "that no_gossip_fairies takes away; leave one off")
    if remake.get("remake_bombchu_bowling") == "bombchu_bag" and not getattr(settings, "free_bombchu_drops", False):
        out.append("remake_bombchu_bowling bombchu_bag needs free_bombchu_drops (the Bombchu Bag): without it Bombchus "
                   "live in the bomb bag")
    if remake.get("remake_damage_multiplier", "normal") != "normal" and \
            getattr(settings, "damage_multiplier", "normal") != "normal":
        out.append(f"remake_damage_multiplier {remake['remake_damage_multiplier']} with OoTR's damage_multiplier "
                   f"{settings.damage_multiplier!r}: use one of the two (both set the player's damage rates)")
    return out


def untested(settings):
    out = []
    for k, v in active(settings).items():
        if k == "remake_skip_talon" and not talon_on(settings):
            out.append("extras_qol: remake_skip_talon has no effect (skip child Zelda already wakes Talon)")
        elif k == "remake_early_grannys_shop" and not granny_on(settings):
            out.append("extras_qol: remake_early_grannys_shop has no effect (it needs shuffle_expensive_merchants on "
                       "and adult_trade_shuffle off)")
        else:
            out.append(f"extras_qol: {k} = {v!r}")
    return out


# Logic (through OoTR's logic reader)
_state = {"talon": False, "granny": False, "sling": False, "ohko": False, "gossip": False, "ammo": False,
          "gvbridge": False, "sun": False, "chushop": False, "bowling": None, "chus": False, "hits": {}}
LOGIC_KEYS = ("talon", "granny", "sling", "ohko", "gossip", "ammo", "gvbridge", "sun", "chushop", "bowling")
# remake_gerudo_bridge_open: OoTR's two crossings of the valley's bridge (region, exit), each "or is_adult" on top
GV_BRIDGE = (("Gerudo Valley", "GV Fortress Side"), ("GV Fortress Side", "Gerudo Valley"))
RX_TALON = re.compile(r"at\('Hyrule Castle Grounds',\s*is_child and \(Weird_Egg or Chicken\)\)")
RX_OHKO = re.compile(r"damage_multiplier\s*!=\s*'ohko'")
# remake_sunlight_arrows: Light Arrows on the rules that need a sun switch lit (region, location or exit). The
# Spirit Temple's way to the boss (the statue face) isn't a sun switch and keeps the Mirror Shield.
SUN_RULES = (("Spirit Temple Beyond Anubis Room", "Spirit Temple Near Four Armos Chest"),
             ("Spirit Temple Big Mirror Room", "Spirit Temple Topmost Chest"),
             ("Ganons Castle Spirit Trial Second Room Back", "Ganons Castle Spirit Trial Ending"))
SUN_SWITCH = "(Mirror_Shield or can_use(Light_Arrows))"
RX_MIRROR = re.compile(r"\bMirror_Shield\b(?! or can_use\(Light_Arrows\))")  # once, however often it's read


def _rewrite_rule(where, name, rule):
    """One region rule string with the options' rewrites (data/rando/logic/extras_qol.json)."""
    hits = _state["hits"]
    if _state["talon"]:
        spec = logic()["remake_skip_talon=true"]
        if name in spec["set"]:
            hits[name] = True
            return spec["set"][name]
        new, n = RX_TALON.subn("True", rule)
        if n:
            hits[name] = True
            rule = new
        if rule.strip() == spec["egg_or_chicken"]:
            hits[name] = True
            rule = "True"
    if _state["granny"] and name == GRANNY and "'Odd Potion Access'" in rule:
        hits[name] = True
        rule = logic()["remake_early_grannys_shop=true"]["set"][GRANNY]
    if _state["ohko"]:
        rule, n = RX_OHKO.subn("False", rule)
        if n:
            hits[name] = True
    if _state["gossip"] and name == GOSSIP_EVENT:
        hits[f"{where}: {name}"] = True
        return "False"
    if _state["ammo"]:
        spec = logic()["remake_limited_ammo=true"]
        if name in spec["events"] and [where, name] not in spec["keep"]:
            hits[f"ammo: {where}: {name}"] = True
            return "False"
    if _state["gvbridge"] and (where, name) in GV_BRIDGE:
        hits[f"gvbridge: {where} -> {name}"] = True
        rule = f"({rule}) or is_adult"
    if _state["sun"] and (where, name) in SUN_RULES:
        rule, n = RX_MIRROR.subn(SUN_SWITCH, rule)
        if n or SUN_SWITCH in rule:
            hits[f"sun: {where}: {name}"] = True
    if _state["chushop"] or _state["bowling"]:
        from parity import _bombchu
        new = _bombchu.shop_rule(where, name, rule) if _state["chushop"] else None
        if new is not None:
            hits[f"chushop: {name}"] = True
            rule = new
        new = _bombchu.rule(_state["bowling"], where, name, rule, _state["chus"]) if _state["bowling"] else None
        if new is not None:
            hits[f"bowling: {name}"] = True
            rule = new
    return rule


def option_rule(where, name, rule):
    """A logic file's rule the way the options on leave it. audit_dungeons compares with this, so an option's
    rewrite doesn't look like a later file replacing its rule."""
    return _rewrite_rule(where, name, rule) if any(_state[k] for k in LOGIC_KEYS) else rule


def _rewrite(path, data):
    base = os.path.basename(path)
    if base == "LogicHelpers.json" and isinstance(data, dict):
        data = dict(data)
        if _state["sling"]:
            for k, extra in logic()["remake_slingshot_beehives=true"]["or_helpers"].items():
                if k not in data:
                    raise RuntimeError(f"extras_qol: no helper {k} (OoTR's or the remake's logic changed)")
                data[k] = f"({data[k]}) or {extra}"
                _state["hits"][k] = True
        if _state["ohko"]:
            for k, v in list(data.items()):
                if isinstance(v, str) and RX_OHKO.search(v):
                    data[k] = RX_OHKO.sub("False", v)
                    _state["hits"][k] = True
        if _state["ammo"]:  # a Bomb Bag, Bow or Slingshot needs a shop or scrub buy too (OoTR's bombchu way)
            from RulesCommon import escape_name
            for k, buy in logic()["remake_limited_ammo=true"]["buys"].items():
                rule = buy["rule"].format(" or ".join(escape_name(n) for n in buy["items"]))
                if data.get(k) not in (rule, buy["was"]):
                    raise RuntimeError(f"extras_qol: OoTR's {k} helper is {data.get(k)!r} now, not what this rewrites")
                data[k] = rule
                _state["hits"][f"buys: {k}"] = True
            if _state["chus"]:  # free_bombchu_drops: no Bombchu drops either, so a refill needs a buy too
                from parity import _chu_bag
                if data.get(_chu_bag.HELPER) not in (_chu_bag.HELPER_WAS, _chu_bag.STRICT_HELPER):
                    raise RuntimeError(f"extras_qol: OoTR's {_chu_bag.HELPER} helper is "
                                       f"{data.get(_chu_bag.HELPER)!r} now, not what this rewrites")
                data[_chu_bag.HELPER] = _chu_bag.STRICT_HELPER
                _state["hits"][f"buys: {_chu_bag.HELPER}"] = True
        return data
    if isinstance(data, list) and data and isinstance(data[0], dict) and "region_name" in data[0]:
        out = []
        for region in data:
            region = dict(region)
            for section in ("locations", "exits", "events"):
                if isinstance(region.get(section), dict):
                    region[section] = {n: (_rewrite_rule(region["region_name"], n, r) if isinstance(r, str) else r)
                                       for n, r in region[section].items()}
            out.append(region)
        return out
    return data


_reader = {"installed": False}
_advancement = {}  # the vanilla progression flag of each ammo buy remake_limited_ammo turns on


def _install_reader():
    """Once per process, like the other plugins' readers: another plugin's reader on top of ours mustn't make a
    retried fill wrap ours again (its rewrites would run twice)."""
    import RuleParser
    import Utils
    import World
    if _reader["installed"]:
        return
    _reader["installed"] = True
    inner = Utils.read_logic_file

    def read(path):
        d = inner(path)
        if any(_state[k] for k in LOGIC_KEYS):
            d = _rewrite(path, d)
        return d
    read.remake = True
    read.remake_extras_qol = True
    for module in (Utils, RuleParser, World):
        module.read_logic_file = read


def before_build(settings):
    """Sets up the logic rewrites of the options that are on, applied as OoTR's logic reader reads the files. The
    reader hook is installed once and reads the state of the seed being built. With every option off nothing gets
    installed."""
    _state.update(talon=talon_on(settings), granny=granny_on(settings),
                  sling=bool(value(settings, "remake_slingshot_beehives")),
                  ohko=value(settings, "remake_damage_multiplier") in ("x8", "x16"),
                  gossip=bool(value(settings, "remake_no_gossip_fairies")),
                  ammo=bool(value(settings, "remake_limited_ammo")),
                  gvbridge=bool(value(settings, "remake_gerudo_bridge_open")),
                  sun=bool(value(settings, "remake_sunlight_arrows")),
                  chushop=bool(value(settings, "remake_bombchu_shop_open")),
                  bowling=value(settings, "remake_bombchu_bowling") if value(settings, "remake_bombchu_bowling")
                  != "open" else None, chus=bool(getattr(settings, "free_bombchu_drops", False)), hits={})
    if any(_state[k] for k in LOGIC_KEYS):
        _install_reader()
        import RuleParser
        RuleParser.rule_aliases.clear()  # helpers reload through the rewrite on the next parse
        RuleParser.nonaliases.clear()
    # remake_limited_ammo: the shops' and scrubs' ammo buys count as progression (OoTR's own way for nuts, sticks
    # and bombchus), so the Bombs, Bow and Slingshot helpers can ask for one. Put back when it's off.
    from Item import ItemInfo
    for buy in logic()["remake_limited_ammo=true"]["buys"].values():
        for name in buy["items"]:
            info = ItemInfo.items[name]
            _advancement.setdefault(name, info.advancement)
            info.advancement = True if _state["ammo"] else _advancement[name]


def before_fill(world, settings):
    """remake_kakariko_owl's ride for the logic (parity/_kak_owl.py)."""
    if value(settings, "remake_kakariko_owl"):
        from parity import _kak_owl
        _kak_owl.before_fill(world)


def keep_locations(world, settings):
    """Check that every rewrite found its rule (OoTR's or the remake's logic may have moved it)."""
    hits = _state["hits"]
    need = []
    if _state["talon"]:
        need += logic()["remake_skip_talon=true"]["must_hit"]
    if _state["granny"]:
        need.append(GRANNY)
    if _state["sling"]:
        need += list(logic()["remake_slingshot_beehives=true"]["or_helpers"])
    if _state["ohko"]:
        need.append("can_take_damage")
    if _state["gvbridge"]:
        need += [f"gvbridge: {w} -> {n}" for w, n in GV_BRIDGE]
    if _state["sun"]:
        need += [f"sun: {w}: {n}" for w, n in SUN_RULES]
    if _state["chushop"] or _state["bowling"]:
        from parity import _bombchu
        need += [f"chushop: {n}" for n in _bombchu.SHOP_ITEMS] if _state["chushop"] else []
        need += [f"bowling: {n}" for n in _bombchu.BOWL_PRIZES] if _state["bowling"] else []
    if _state["ammo"] and _state["chus"]:
        need.append("buys: has_bombchus")
    missing = [n for n in need if n not in hits]
    if _state["ammo"]:
        off = sum(1 for k in hits if k.startswith("ammo: "))
        want = logic()["remake_limited_ammo=true"]["must_turn_off"]
        if off != want:
            missing.append(f"remake_limited_ammo's nut and stick pot events ({off} turned off, {want} expected)")
    if missing:
        raise RuntimeError(f"extras_qol: no rule to rewrite for {', '.join(missing)} (OoTR's or the remake's logic "
                           f"changed)")
    return set()


# Patch plan
def _guard_ops(file, flowchart, event, info):
    """Skip a castle-story step that would set Goto_HyruleCastle back before Step04 while it is at Step04 or later."""
    graph = f"Rando_Qol_{event}"
    after = f"@{info['next']}" if info["next"] else None
    ops = [{"file": file, "flowchart": flowchart, "add_graph": graph, "start": "g", "nodes": {
        "g": {"actor": "GameDataActor", "query": "EventQueryIsGameDataBoolExp", "params": {"GameDataName": TALON_EXP},
              "cases": {0: after, 1: f"@{event}"}}}}]
    for kind, where, k in info["preds"]:
        op = {"file": file, "flowchart": flowchart, "next": f"{graph}_g"}
        if kind == "entry":
            op["entry"] = where
        else:
            op["event"] = where
            if kind in ("case", "fork"):
                op[kind] = k
        ops.append(op)
    return ops


BAG_SHUFFLE = {"DekuNut": "remake_shuffle_deku_nut_bag", "DekuStick": "remake_shuffle_deku_stick_bag"}


def pickup_bag_kept(settings, world, bag):
    """Why remake_skip_pickup_text doesn't hand out this small bag at the start, or "". With the first-get window
    already seen, the first nut or stick no longer brings its bag, so a new file gets the bag empty instead. Not
    when the bag is a shuffled item of its own (extras_items), or when the starting items already give a bag of
    that kind."""
    if (getattr(settings, "remake", None) or {}).get(BAG_SHUFFLE.get(bag["kind"])):
        return f"{BAG_SHUFFLE[bag['kind']]}: the bag is an item to find"
    import world_settings
    family = bag["bag"].rsplit("_", 1)[0] + "_"
    started = sorted(a for a in world_settings.starting_actors(settings, world) if a.startswith(family))
    return f"the starting items give {', '.join(started)}" if started else ""


def world_plan(settings, world):
    on = active(settings)
    if not on:
        return {}
    d = data()
    events, packs, defaults, notes = [], [], {}, []
    after_add = []  # (read-back key, segment builder) run right after the pouch add, in this order (parity/_after_add.py)
    readback = {"params": [], "graphs": [], "packs": [], "defaults": {}}

    if talon_on(settings):
        t = d["talon"]
        hosted = story_guards(settings)
        for event, info in sorted(t["steps"].items()):
            if hosted:
                readback.setdefault("story_guards", []).append(["Goto_HyruleCastle", t["flowchart"], event,
                                                                info["preds"]])
                continue
            events += _guard_ops("Goto_HyruleCastle", t["flowchart"], event, info)
            readback["graphs"].append(["Goto_HyruleCastle", t["flowchart"], f"Rando_Qol_{event}", info["preds"]])
        defaults.update({"Step_Goto_HyruleCastle": "Step04", "Talon_AfterWakeUp": True,
                         "HavePlayedEvent.Dm_HrlCastle_0020": True})
        notes.append("remake_skip_talon: Talon starts awake at the ranch (Goto_HyruleCastle Step04); HC Malon Egg "
                     "is skipped (its vanilla Weird Egg is out of logic)")

    if granny_on(settings):
        notes.append(f"remake_early_grannys_shop: {GRANNY} needs only a wallet (the merchant scene sells it from "
                     f"Granny's first talk)")

    if value(settings, "remake_full_wallets"):
        from parity import _full_wallet
        after_add.append(("full_wallet", _full_wallet.segment))
        readback["full_wallet"] = {"wallets": _full_wallet.wallets()}
        child_wallet = bool((getattr(settings, "remake", None) or {}).get("remake_shuffle_child_wallet", False))
        start = next(w["MaxNum"] for w in d["packs"]["wallets"] if w["pack"].endswith("/Pouch_Wallet_Small.pack.zs"))
        if not child_wallet and not getattr(settings, "start_with_rupees", False):
            defaults["PlayerStatus.CurrentRupee"] = start  # the starting wallet's capacity row (MaxNum)
        notes.append("remake_full_wallets: a wallet given anywhere opens the rupee counter and fills it (after "
                     "GetPouchContent Event0)" + ("" if child_wallet or getattr(settings, "start_with_rupees", False)
                                                   else f"; a new file starts with {start} rupees"))

    n = value(settings, "remake_frog_song_timer")
    if n != 1:
        f = d["frogs"]
        for event, p in sorted(f["steps"].items()):
            for k in ("PlayableSeconds", "FirstPlayableSeconds"):
                v = round(p[k] * n, 4)
                events.append({"file": "MiniGame_FrogTenors", "flowchart": f["flowchart"], "event": event,
                               "param": k, "value": v})
                readback["params"].append(["MiniGame_FrogTenors", f["flowchart"], event, k, v])
        notes.append(f"remake_frog_song_timer: the frogs' songs give {n}x the seconds per note")

    if value(settings, "remake_skip_song_replays"):
        r = d["replays"]
        for event in sorted(r["waits"], key=lambda x: int(x[5:])):
            events.append({"file": "Dm_SY_Ocarina", "flowchart": r["flowchart"], "event": event, "param": "Frames",
                           "value": REPLAY_FRAMES})
            readback["params"].append(["Dm_SY_Ocarina", r["flowchart"], event, "Frames", REPLAY_FRAMES])
        notes.append(f"remake_skip_song_replays: {len(r['waits'])} replay waits cut to {REPLAY_FRAMES} frames")

    if value(settings, "remake_slingshot_beehives"):
        b = d["packs"]["beehive"]
        key = f"ExternalDamageParameters.DamageRates.{b['key']}"
        packs.append({"pack": b["pack"], "file": b["file"], "set": {key: 1.0}, "note": "remake_slingshot_beehives"})
        readback["packs"].append([b["pack"], b["file"], key, 1.0])
        notes.append("remake_slingshot_beehives: the Slingshot breaks beehives (SlingshotBullet damage rate 1)")

    m, knockback = value(settings, "remake_damage_multiplier"), []
    if m != "normal":
        ops, rows = player_damage_ops(DAMAGE[m], False, "remake_damage_multiplier")
        packs += ops
        readback["packs"] += rows
        if m == "god":
            from parity import _difficulty
            import romtools
            knockback, readback.setdefault("difficulty", {})["knockback"] = _difficulty.knockback_plan(
                os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs())
            notes.append("remake_damage_multiplier god: nothing that hurts Link takes a heart (hits, falls, fire, ice, "
                         "lava, shocks, grabs) and hits don't knock him back")
        else:
            notes.append(f"remake_damage_multiplier {m}: everything that hurts Link x{DAMAGE[m]:g} (hits, falls, "
                         f"fire, ice, lava, shocks, grabs)")

    pct, one_hit = value(settings, "remake_enemy_health"), value(settings, "remake_one_hit_bosses")
    if pct != 100 or one_hit:
        n = 0
        for e in d["difficulty"]["life"]:
            boss = one_hit and e["file"].startswith(BOSS_LIFE[0]) and BOSS_LIFE[1] not in e["file"]
            new = min(1, e["MaxLife"]) if boss else enemy_life(e["MaxLife"], pct)
            if new != e["MaxLife"]:
                packs.append({"pack": e["packs"], "file": e["file"], "set": {"MaxLife": new},
                              "note": "remake_one_hit_bosses" if boss else "remake_enemy_health"})
                readback["packs"] += [[pk, e["file"], "MaxLife", new] for pk in e["packs"]]
                n += 1
        notes.append(f"remake_enemy_health {'Insta-kill' if pct == INSTA_KILL else f'{pct}%'}"
                     f"{', remake_one_hit_bosses' if one_hit else ''}: {n} enemies' and bosses' health changed")

    if value(settings, "remake_no_gossip_fairies"):
        file, played, gate = GOSSIP
        events.append({"file": file, "flowchart": file, "event": played, "param": "IsBlewOcarina", "value": False,
                       "note": "remake_no_gossip_fairies"})
        events.append({"file": file, "flowchart": file, "event": gate, "case": 0, "next": None,
                       "note": "remake_no_gossip_fairies"})
        readback["params"].append([file, file, played, "IsBlewOcarina", False])
        readback["ends"] = [[file, file, gate, 0]]
        notes.append("remake_no_gossip_fairies: a song at a Gossip Stone brings no fairy (GossipStone Event21 not "
                     "played, Event109 ends the song steps); OoTR's Gossip Stone Fairy events are off")

    if value(settings, "remake_no_z_targeting"):
        from romtools import murmur3_32
        look = murmur3_32("LookOnly")
        for t in d["difficulty"]["lock_on"]:
            packs.append({"pack": t["packs"], "file": t["file"], "set": {"AttentionType": look},
                          "note": "remake_no_z_targeting"})
            readback["packs"] += [[pk, t["file"], "AttentionType", look] for pk in t["packs"]]
        notes.append(f"remake_no_z_targeting: {len(d['difficulty']['lock_on'])} enemy lock-on targets are look-only")

    pct = value(settings, "remake_enemy_damage")
    if pct != 100:
        ops, rows = enemy_damage_ops(pct)
        packs += ops
        readback["packs"] += rows
        notes.append(f"remake_enemy_damage {pct}%: {len(ops)} attackers' hits changed")

    if value(settings, "remake_skip_pickup_text"):
        pt = d["pickup_text"]
        for name in pt["flags"]:
            defaults[name] = True
        notes.append(f"remake_skip_pickup_text: {len(pt['flags'])} pickup windows start already seen")
        for bag in pt["bags"]:
            why = pickup_bag_kept(settings, world, bag)
            if why:
                notes.append(f"remake_skip_pickup_text: no empty {bag['bag']} at the start ({why})")
                continue
            got, count, size, current = bag["rows"]
            defaults.update({got: True, count: 1, size: bag["max"], current: bag["bag"]})
            notes.append(f"remake_skip_pickup_text: a new file has an empty {bag['bag']} ({bag['max']}), the bag "
                         f"the first {bag['item']} would have given")

    if value(settings, "remake_faster_blocks"):
        for blk in d["blocks"]:
            speed = faster(blk["MoveSpeed"])
            packs.append({"pack": blk["packs"], "file": blk["file"], "set": {"MoveSpeed": speed},
                          "note": "remake_faster_blocks"})
            readback["packs"] += [[pk, blk["file"], "MoveSpeed", speed] for pk in blk["packs"]]
        notes.append(f"remake_faster_blocks: {len(d['blocks'])} push-block curves run in half the frames")

    gamedata, ainb, exefs, byml, text, names, cosmetics, groups, new_files = {}, [], [], [], [], [], {}, [], []
    switched = []  # code patches Longshot 4.0 switches on and off, with files of their own (make_patch "switched")
    ainb += knockback  # God mode's hit reactions (remake_damage_multiplier above)
    if value(settings, "remake_sunlight_arrows"):
        from parity import _gaps_fire
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        bad = _gaps_fire.check_sun(romfs) if os.path.isdir(romfs) else []  # the read-back checks the patch too
        if bad:
            raise RuntimeError("remake_sunlight_arrows: the game files aren't as expected: " + "; ".join(bad[:3]))
        ops, sun_packs = _gaps_fire.sun_ops()
        ainb += ops
        packs += sun_packs
        readback["sun"] = True
        notes.append("remake_sunlight_arrows: a Light Arrow lights the 14 sun switches (Life added, 2 AI nodes each)")
    if value(settings, "remake_navi_return") != "off":
        from parity import _extras_navi
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        if os.path.isdir(romfs):  # the read-back checks it again where the patch is built
            bad = _extras_navi.check_sources(romfs)
            if bad:
                raise RuntimeError("remake_navi_return: the game files aren't as expected: " + "; ".join(bad[:3]))
        sections, readback["navi"] = _extras_navi.plan(value(settings, "remake_navi_return"))
        events += sections["events"]
        byml += sections["byml"]
        ainb += sections["ainb"]
        text += sections["text"]
        defaults.update(sections["defaults"])
        notes.append(f"remake_navi_return {value(settings, 'remake_navi_return')}: D-pad right asks Navi for a trip "
                     f"back (scene {_extras_navi.FLOW}:{_extras_navi.ENTRY} on scene ID {_extras_navi.ROW}; Navi's area "
                     f"tutorial hints are replaced by it)")
    if value(settings, "remake_dpad_gear") != "off":
        from parity import _extras_dpad
        wheel = value(settings, "remake_dpad_gear") in ("wheel", "wheel_tunics")
        tunics = value(settings, "remake_dpad_gear") == "wheel_tunics"
        if wheel:
            from parity import _extras_wheel
            # the game's code here, when Longshot is on this PC (the read-back checks it again where the patch is
            # built: in_game_check runs on the player's own game)
            bad = _extras_wheel.check_here(tunics)
            if bad:
                raise RuntimeError("D-pad gear wheels: the code patch doesn't fit this game: " + "; ".join(bad[:3]))
            exefs.append({"file": _extras_wheel.PATCH_FILE, "text": _extras_wheel.pchtxt(tunics)})
            # the gear's item kinds, which the wheel draws their icons from (_extras_qol_build.gear_kinds)
            kinds = dict(d["dpad"]["kinds"], **(d["dpad"]["tunic_kinds"] if tunics else {}))
            byml.append({"file": POUCH_INFO, "set": {f"[__RowId={a}].AssignableItem": k for a, k in kinds.items()}})
            readback["kinds"] = kinds
        sections, readback["dpad"] = _extras_dpad.plan(d["dpad"], wheel=wheel, tunics=tunics)
        gamedata.update(sections["gamedata"])
        ainb += sections["ainb"]
        if wheel:
            # On Longshot 4.0 the wheels are a mod of their own you can switch off (tools/install.py CODE_MODS). It
            # carries the wheels' two graphs with their code, and the seed keeps the hold graph, so with the mod off
            # holding the D-pad switches the gear straight away, as "hold" does (and the masks stay switchable).
            off, readback["dpad_off"] = _extras_dpad.plan(d["dpad"])
            gamedata["add_boolexp"] = dict(gamedata.get("add_boolexp") or {}, **off["gamedata"]["add_boolexp"])
            switched.append({"code": _extras_wheel.PATCH_FILE, "files": [d["dpad"]["file"], d["dpad"]["wheel"]["file"]],
                             "off": off["ainb"]})
        if tunics:
            notes.append("remake_dpad_gear wheel_tunics: holding D-pad left opens the wheel on the adult's tunics; a tap "
                         "plays the ocarina when you let go")
        if wheel:
            notes.append("remake_dpad_gear wheel: holding D-pad up or down opens the item wheel on the accessories or "
                         "boots; the code patch (exefs) needs the game built again in Longshot")
        else:
            notes.append(f"remake_dpad_gear: hold D-pad up for the next of {len(d['dpad']['gear']['head'])} "
                         f"accessories, down for the next of {len(d['dpad']['gear']['boots'])} boots"
                         + ("; on for the masks you can own together"
                            if (getattr(settings, "remake", None) or {}).get("remake_dpad_gear", "off") == "off"
                            else ""))

    if value(settings, "remake_fishing_any_fish"):
        from parity import _fishing
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        if os.path.isdir(romfs):  # the read-back checks it again where the patch is built
            bad = _fishing.check_sources(romfs)
            if bad:
                raise RuntimeError("remake_fishing_any_fish: the game files aren't as expected: " + "; ".join(bad[:3]))
        loach = getattr(settings, "shuffle_loach_reward", "off") == "off"
        events += _fishing.ops(loach=loach)
        text += _fishing.texts(romfs)
        readback["fishing"] = _fishing.readback(loach=loach)
        notes.append("remake_fishing_any_fish: the pond owner's prizes for any fish, and in English he says so" +
                     ("" if loach else " (a loach keeps its own shuffled reward)"))

    if value(settings, "remake_faster_skull_kid"):
        from parity import _skull_kid
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        if os.path.isdir(romfs):
            bad = _skull_kid.check_sources(romfs)
            if bad:
                raise RuntimeError("remake_faster_skull_kid: the game files aren't as expected: " + "; ".join(bad[:3]))
        events += _skull_kid.ops()
        defaults.update(_skull_kid.defaults())
        readback["skull_kid"] = True
        notes.append("remake_faster_skull_kid: the Skull Kids' ocarina game is one 6-note turn")

    placements = []
    shorter, bowling, speed = (value(settings, "remake_shorter_timers"),
                               value(settings, "remake_unbreakable_bowling_grass"), value(settings, "remake_enemy_speed"))
    respawn, bottles = value(settings, "remake_enemies_respawn"), value(settings, "remake_no_bottles_in_combat")
    dupes, ammo = value(settings, "remake_no_dupe_bottles"), value(settings, "remake_limited_ammo")
    heart, regen = value(settings, "remake_lose_heart_on_death"), value(settings, "remake_enemy_regen")
    fairy = value(settings, "remake_fairy_helps_enemies")
    if shorter != "off" or bowling or speed != 100 or respawn or bottles or dupes or ammo or heart or regen or fairy:
        from parity import _difficulty
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        diff = readback.setdefault("difficulty", {})
        if shorter != "off":
            ops, diff["timers"] = _difficulty.timer_plan(romfs, shorter)
            placements += ops
            notes.append(f"remake_shorter_timers {shorter}: {len(ops)} dungeon timers shortened (floors kept)")
        if bowling:
            ops, pk, diff["bowling"] = _difficulty.bowling_plan(romfs)
            ainb += ops
            packs += pk
            notes.append("remake_unbreakable_bowling_grass: the Bombchu Bowling lanes' bushes can't be broken")
        if speed != 100:
            ops, rows = _difficulty.speed_plan(romfs, speed)
            packs += ops
            readback["packs"] += rows
            notes.append(f"remake_enemy_speed {speed}%: {len(ops)} enemy movement and attack timing files (bosses "
                         f"keep their pace)")
        if respawn:
            ops, diff["respawn"] = _difficulty.respawn_plan(romfs)
            byml += ops
            notes.append(f"remake_enemies_respawn: {len(ops)} enemies' death tables forget their deaths")
        if bottles:
            ops, diff["bottles"] = _difficulty.bottle_plan(romfs)
            events += ops
            notes.append(f"remake_no_bottles_in_combat: {len(diff['bottles'])} bottle flow entries refuse in a fight")
        if dupes:
            cows = not getattr(settings, "shuffle_cows", False) and not (getattr(settings, "remake", None) or {}).get("remake_songs_trade_cows")
            ops, diff["dupes"], diff["dupe_shop"] = _difficulty.dupe_plan(romfs, cows=cows)
            events += ops
            notes.append("remake_no_dupe_bottles: catching, buying or milking is refused when a bottle already holds "
                         "that")
        if ammo:
            ops, rows = _difficulty.ammo_plan(romfs, bool(getattr(settings, "no_collectible_hearts", False)))
            packs += ops
            readback["packs"] += rows
            notes.append(f"remake_limited_ammo: {len(ops)} drop tables give a green rupee for ammo (the game's own "
                         f"supplies kept)")
        if heart:
            ops, by, diff["heart"] = _difficulty.heart_plan(romfs)
            events += ops
            byml += by
            notes.append(f"remake_lose_heart_on_death: Try Again reserves scene {diff['heart']['row']}, which takes a "
                         f"heart container off after the reload (not below 3)")
        if regen:
            ops, diff["regen"] = _difficulty.regen_plan(romfs)
            ainb += ops
            notes.append(f"remake_enemy_regen: enemies heal 1 every {_difficulty.REGEN_FRAMES:g} frames "
                         f"({len(ops)} enemy graphs)")
        if fairy:
            ev, ops, gd, diff["fairy"] = _difficulty.fairy_plan(romfs)
            events += ev
            ainb += ops
            for k, v in gd.items():
                gamedata.setdefault(k, {}).update(v)
            notes.append(f"remake_fairy_helps_enemies: a used fairy heals the enemies too ({len(ops)} enemy graphs)")
        if regen or fairy:
            by, diff["hook_heap"] = _difficulty.hook_heap(romfs, int(bool(regen)) + int(bool(fairy)))
            byml += by

    if value(settings, "remake_unequip_gear"):
        from parity import _unequip_code
        bad = _unequip_code.check_here()  # (the read-back checks the patch again where it's built)
        if bad:
            raise RuntimeError("remake_unequip_gear: the code patch doesn't fit this game: " + "; ".join(bad[:3]))
        exefs.append({"file": _unequip_code.PATCH_FILE, "text": _unequip_code.pchtxt()})
        readback["unequip"] = True
        notes.append("remake_unequip_gear: the Equipment menu takes off the sword or shield you pick again (code "
                     "patch: build the game again in Longshot)")

    if value(settings, "remake_no_objective_card"):
        from parity import _quest_card
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        ops, by, readback["quest_card"] = _quest_card.plan(romfs)
        ainb += ops
        byml += by
        notes.append(f"remake_no_objective_card: no quest card ({len(readback['quest_card']['steps'])} step nodes "
                     f"skip it, the show-card step does nothing, {len(readback['quest_card']['quiet'])} steps set "
                     f"outside scenes leave the log alone)")

    if value(settings, "remake_kakariko_owl"):
        from parity import _kak_owl
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        pl, ev, tx, readback["kak_owl"] = _kak_owl.plan(romfs)
        placements += pl
        events += ev
        text += tx
        notes.append("remake_kakariko_owl: an owl inside the Kakariko gate flies a child to Kokiri Forest")

    if value(settings, "remake_deku_bridge_safe"):
        from parity import _deku_bridge
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        ops, readback["deku_bridge"] = _deku_bridge.plan(romfs)
        ainb += ops
        notes.append("remake_deku_bridge_safe: the Deku Tree's slingshot room bridge never breaks (its two falling "
                     "floor graphs ignore Link and each other)")

    if value(settings, "remake_gerudo_bridge_open"):
        from parity import _gerudo_bridge
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        pl, by, ops, readback["gerudo_bridge"] = _gerudo_bridge.plan(romfs)
        placements += pl
        byml += by
        ainb += ops
        notes.append("remake_gerudo_bridge_open: Gerudo Valley's bridge is mended from the start (the bridge picker, "
                     "the navmesh and the fortress preload read Rando_Always_Exp)")

    if value(settings, "remake_bombchu_shop_open"):
        from parity import _bombchu
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        pl, ops, ev, readback["bombchu_shop"] = _bombchu.shop_plan(romfs)
        placements += pl
        ainb += ops
        events += ev
        notes.append("remake_bombchu_shop_open: the Bombchu Shop works from the start, at night (keeper, music, sign, "
                     "door, the Bazaar keeper's talk and the delivery Goron read Rando_Always_Exp)")

    if value(settings, "remake_no_low_health_warnings"):
        from parity import _low_health
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        ops, pk, readback["low_health"] = _low_health.plan(romfs)
        names += ops
        packs += pk
        cosmetics["heart_flash"] = [True]  # the HUD hearts, in the cosmetics step (same archive as the map icons)
        notes.append(f"remake_no_low_health_warnings: {len(ops)} of Link's animation files never see low health, "
                     f"his red pulse is flat and the hearts on screen don't flash")

    if value(settings, "remake_start_reward") != "off":
        import world_settings
        reward = world_settings.start_reward(settings)
        readback["start_reward"] = [reward, world_settings.starting_actor(reward, 1)[0]]
        notes.append(f"remake_start_reward {value(settings, 'remake_start_reward')}: a new file starts with the "
                     f"{reward} (its own copy stays where the seed put it; the logic doesn't count the head start)")

    if value(settings, "remake_goal_messages"):
        from parity import _goal_messages
        build, gd, tx, rb = _goal_messages.plan(getattr(world, "settings", settings))
        if build:
            after_add.append(("goal_messages", build))
            for k, v in gd.items():
                gamedata.setdefault(k, {}).update(v)
            text += tx
            readback["goal_messages"] = rb
            notes.append("remake_goal_messages: the get that reaches a goal says so once ("
                         + ", ".join(f"{g[0]} on {g[1]}" for g in rb["goals"]) + ")")
        else:
            notes.append("remake_goal_messages: no goal waits for a count in this seed, nothing to tell")

    if value(settings, "remake_keys_page"):
        from parity import _keys_page
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        kb, kp, kg, kt, readback["keys_page"] = _keys_page.plan(romfs, world)
        byml += kb
        packs += kp
        text += kt
        defaults.update(kg.pop("defaults"))
        for k, v in kg.items():
            gamedata.setdefault(k, {}).update(v)
        notes.append("remake_keys_page: Threads of Time shows Dungeon Keys (" + ", ".join(
            f"{d} {n}" for d, n in readback["keys_page"]["totals"].items()) + " Small Keys)")

    if any(value(settings, k) for k in CHAOS) or value(settings, "remake_more_enemies") != "off":
        from parity import _chaos
        import romtools
        romfs = os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs()
        readback["chaos"] = {}
        if value(settings, "remake_cucco_revenge"):
            ops, readback["chaos"]["cucco_revenge"] = _chaos.cucco_revenge(romfs)
            ainb += ops
            notes.append("remake_cucco_revenge: one hit angers the Cuccos (their 3 interrupt graphs, every pack)")
        if value(settings, "remake_harder_talon_cuccos"):
            ev, pk, pl, tx, readback["chaos"]["harder_talon"] = _chaos.harder_talon(romfs)
            events += ev
            packs += pk
            placements += pl
            text += tx
            notes.append(f"remake_harder_talon_cuccos: 20 seconds, {len(pl)} more Cuccos, they walk off at once")
        if value(settings, "remake_zora_ambush"):
            pl, gr, readback["chaos"]["zora_ambush"] = _chaos.zora_ambush(romfs)
            placements += pl
            groups += gr
            notes.append(f"remake_zora_ambush: {len(pl)} actors and {len(gr)} logic groups in Zora's Domain's hole")
        if value(settings, "remake_fireball_storms"):
            nf, gd, pl, gr, readback["chaos"]["fireball_storms"] = _chaos.fireball_storms(romfs)
            new_files += nf
            for k, v in gd.items():
                gamedata.setdefault(k, {}).update(v)
            placements += pl
            groups += gr
            notes.append(f"remake_fireball_storms: {len(gr)} storms ({len(pl)} actors) in Hyrule Field and the castle")
        if value(settings, "remake_special_encounters"):
            pl, gr, readback["chaos"]["special_encounters"] = _chaos.special_encounters(romfs)
            placements += pl
            groups += gr
            notes.append(f"remake_special_encounters: {len(gr)} Dead Hands and the field Iron Knuckle ({len(pl)} actors)")
        if value(settings, "remake_mega_like_likes"):
            nf, pk, ai, by, gd, pl, readback["chaos"]["mega_like_likes"] = _chaos.mega_like_likes(romfs)
            new_files += nf
            packs += pk
            ainb += ai
            byml += by
            for k, v in gd.items():
                gamedata.setdefault(k, {}).update(v)
            placements += pl
            hooked = [op for op in ainb if op.get("file") == f"AI/{_chaos.LL}.utility.root.ainb"
                      and op.get("note") in ("remake_enemy_regen", "remake_fairy_helps_enemies")]
            for op in hooked:  # its own utility root runs the enemy-wide branches like the Like Like's
                mine = f"AI/{_chaos.MEGA}.utility.root.ainb"
                ainb.append(dict(op, pack=[_chaos.MEGA_PACK], file=mine))
                key = "regen" if op["note"] == "remake_enemy_regen" else "fairy"
                readback["difficulty"][key]["graphs"].append([mine, [_chaos.MEGA_PACK]])
            notes.append(f"remake_mega_like_likes: {len(pl)} shield-eating {_chaos.MEGA} in the Deku Tree's meadow")
        if value(settings, "remake_spawn_combo"):
            pk, ai, by, gd, readback["chaos"]["spawn_combo"] = _chaos.spawn_combo(romfs)
            packs += pk
            ainb += ai
            byml += by
            for k, v in gd.items():
                gamedata.setdefault(k, {}).update(v)
            notes.append(f"remake_spawn_combo: both sticks in + D-pad Down/Up makes one of {len(_chaos.SPAWN_KINDS)} "
                         f"enemies in front of Link")
        if value(settings, "remake_fake_pots"):
            dr = sys.modules.get("parity.drops")  # a pot that's a check in this seed stays a pot
            checks = dr.kept(world) if dr is not None and hasattr(dr, "kept") else set()
            pl, readback["chaos"]["fake_pots"] = _chaos.fake_pots(romfs, getattr(settings, "seed", ""), checks)
            placements += pl
            notes.append(f"remake_fake_pots: {len(pl)} plain pots are flying pots")
        if value(settings, "remake_more_enemies") != "off":
            pl, readback["chaos"]["more_enemies"] = _chaos.more_enemies(value(settings, "remake_more_enemies"),
                                                                        getattr(settings, "seed", ""))
            placements += pl
            notes.append(f"remake_more_enemies {value(settings, 'remake_more_enemies')}: {len(pl)} copies of plain "
                         f"enemies")

    ws = getattr(world, "settings", settings)
    if bool(after_add) != pouch_chain(ws):
        raise RuntimeError("extras_qol: pouch_chain doesn't match the steps after the pouch add world_plan builds")
    if after_add and getattr(ws, "zora_fountain", None) == "fast":  # Ruto's Letter empties last (pouch_chain)
        from parity import _gaps_story
        after_add.append(("zora_fast", _gaps_story.pouch_segment))
        readback["zora_fast"] = {}
    if after_add:
        from parity import _after_add
        import romtools
        ops, order = _after_add.chain(os.environ.get("REMAKE_ROMFS") or romtools.longshot_romfs(),
                                      [b for _, b in after_add])
        events += ops
        readback["after_add"] = [[key, g, st, nxt] for (key, _), (g, st, nxt) in zip(after_add, order)]
        for (key, _), (_, _, nxt) in zip(after_add, order):
            readback[key]["after"] = nxt

    if value(settings, "remake_skip_movies"):
        byml += [{"file": f, "delete_keys": [f"Components.{SKIP_LOCK}"], "note": "remake_skip_movies"}
                 for f in LOCKED_MOVIES]
        readback["movies"] = list(LOCKED_MOVIES)
        notes.append("remake_skip_movies: the opening movie and the first credits movie can be skipped")

    if value(settings, "remake_skip_intro"):
        f = INTRO["file"]
        entry, _, _, after = INTRO["movie"]
        before, _, _, _, skipped = INTRO["scene"]
        bgm, start = INTRO["bgm"]
        events += [{"file": f, "flowchart": f, "entry": entry, "next": after},
                   {"file": f, "flowchart": f, "event": before, "next": skipped},
                   {"file": f, "flowchart": f, "event": bgm, "case": 1, "next": start}]
        for flag in INTRO["played"]:
            defaults[flag] = True
        readback["intro"] = True

    if value(settings, "remake_early_beds"):
        f, _, switches = BEDS
        readback["beds"] = True  # case 1 goes where case 0 does (verify checks the targets in the vanilla file)
        events += [{"file": f, "flowchart": f, "event": sw, "case": 1, "next": met} for sw, met in switches.items()]

    plan = {}
    if events:
        plan["events"] = events
    if packs:
        plan["packs"] = packs
    if defaults:
        gamedata["defaults"] = defaults
        readback["defaults"] = defaults
    if gamedata:
        plan["gamedata"] = gamedata
    if ainb:
        plan["ainb"] = ainb
    if exefs:
        plan["exefs"] = exefs
    if switched:
        plan["switched"] = switched
    if byml:
        plan["byml"] = byml
    if text:
        plan["text"] = text
    if placements:
        plan["placements"] = placements
    if names:
        plan["names"] = names
    if cosmetics:
        plan["cosmetics"] = cosmetics
    if groups:
        plan["groups"] = groups
    if new_files:
        plan["new_files"] = new_files
    if notes:
        plan["_notes_extras_qol"] = notes
    if (events or packs or gamedata or ainb or byml or placements or exefs or names or cosmetics or readback.get("navi")
            or readback.get("fishing") or readback.get("start_reward") or readback.get("after_add")):
        plan["_extras_qol"] = readback
        plan["_verify_plugins"] = ["extras_qol"]
    return plan


def enemy_life(life, pct):
    """An enemy's MaxLife at `pct` percent: rounded half up, 1 to 99 (INSTA_KILL: 1). 100 or more stays (a scripted
    hit beats it), and so does an empty 0."""
    if life >= 100 or life <= 0:
        return life
    if pct == INSTA_KILL:
        return 1
    return min(99, max(1, (life * pct + 50) // 100))


def _f32(v):
    """`v` as the 32-bit float the file stores, so the read-back compares what's really there."""
    return struct.unpack("<f", struct.pack("<f", v))[0]


def enemy_damage_ops(pct):
    """(packs ops, read-back rows): every attacker's hits at `pct` percent. A hit is its BaseAttackPower (a whole
    number) times the attack's DamageMultiplier. The base is scaled and rounded half up, at least 1, and what the
    rounding lost goes into each multiplier, so every hit is worth exactly `pct` percent. A base of 0
    (ReDead, Wallmaster, Like Like: their grab is separate) stays."""
    ops, rows = [], []
    for a in data()["difficulty"]["attacks"]:
        base = a["BaseAttackPower"]
        if not base:
            continue
        new = max(1, (base * pct + 50) // 100)
        ratio = base * pct / 100 / new
        sets = {"BaseAttackPower": new} if new != base else {}
        if abs(ratio - 1) > 1e-9:
            sets.update({f"AttackParams.{i}.DamageMultiplier": _f32(m * ratio) for i, m in enumerate(a["multipliers"])})
        if not sets:
            continue
        ops.append({"pack": a["packs"], "file": a["file"], "set": sets, "note": "remake_enemy_damage"})
        rows += [[pk, a["file"], k, v] for pk in a["packs"] for k, v in sorted(sets.items())]
    return ops, rows


def _hurt(v, factor, ohko):
    """A whole-number hurt times `factor`, rounded up so a hurt that hurt still does (OoTR's half keeps a quarter
    heart too). OHKO: every heart. Zero stays zero, and God mode (factor 0) makes every hurt 0."""
    if not v or not factor:
        return 0 if v else v
    return OHKO_HURT if ohko else max(1, math.ceil(v * factor))


def player_damage_ops(factor, ohko, note):
    """(packs ops, read-back rows) for a damage multiplier, OoTR's (damage_multiplier, from story.py) or ours. OoTR
    scales every loss of health (its multiplier sits where the game takes damage from Link's health), so this is
    the attack rates (enemies' hits and shots, bosses) times `factor`, the player's own damage (falls, fire, ice,
    lava, shocks, poison bog, heat, drowning) and every grab's damage (ReDead, Like Like, Dead Hand's hands,
    Floormaster, Bongo Bongo's hands, Morpha). The falls' per-meter values stay with OHKO, its minimum kills already.
    Falling into a pit or lava (the one-heart respawn) is the game's code, not a value, so it stays."""
    d = data()
    ops, rows = [], []
    for p in d["packs"]["player"]:
        sets = {f"ExternalDamageParameters.DamageRates.{k}": v * factor for k, v in p["rates"].items()}
        for k, v in p["internal"].items():
            if isinstance(v, int):
                if v:
                    sets[k] = _hurt(v, factor, ohko)
            elif v and not ohko:
                sets[k] = v * factor
        ops.append({"pack": p["pack"], "file": p["file"], "set": sets, "note": note})
        rows += [[p["pack"], p["file"], k, v] for k, v in sorted(sets.items())]
    for g in d["difficulty"]["grabs"]:
        if g["value"] == 0:  # Wallmaster: it carries Link off, it doesn't hurt
            continue
        v = _hurt(GRAB_DEFAULT if g["value"] is None else g["value"], factor, ohko)
        ops.append({"pack": g["packs"], "file": g["file"], "set": {"PredationDamageValue": v}, "note": note})
        rows += [[pk, g["file"], "PredationDamageValue", v] for pk in g["packs"]]
    return ops, rows


def faster(speed):
    """A push block's move curve in half the frames. The points are (frame, share of one push, slope in, slope out),
    so the frames halve and the slopes double, and the shares (where the block is) stay. Halving and doubling are exact
    in the file's 32-bit floats."""
    data = list(speed["Data"])
    for i in range(0, len(data), 4):
        data[i] /= 2
        data[i + 2] *= 2
        data[i + 3] *= 2
    return dict(speed, MaxX=speed["MaxX"] / 2, Data=data)


# Read-back (tools/rando/in_game_check.py)
def _verify_intro_beds(fs, vanilla, rb, newest, romfs):
    """[problem]: the facts INTRO and BEDS rest on, in the vanilla files, and the patched routes."""
    from evfl import Evfl
    from parity._story_build import step_info
    bad = []

    def flows(rf, base):
        rel, _ = newest(romfs, base)
        fc = next(x for x in Evfl(rf.read(rel)).flowcharts if x["name"] == base)
        return fc, {e["name"]: e for e in fc["events"]}

    def name(fc, i):
        return fc["events"][i]["name"] if i is not None and i < len(fc["events"]) else None

    def case(fc, e, v):
        return name(fc, next((c["next"] for c in e.get("cases") or [] if c["value"] == v), None))
    if rb.get("intro"):
        f = INTRO["file"]
        entry, movie, movie_name, after = INTRO["movie"]
        before, scene, scene_name, ask, skipped = INTRO["scene"]
        bgm, start = INTRO["bgm"]
        vfc, vby = flows(vanilla, f)
        pfc, pby = flows(fs, f)
        facts = [(name(vfc, vfc["entry_points"][entry]["main"]) == movie, f"{entry} starts at {movie}"),
                 (step_info(vfc, vby[movie])["params"].get("EventName") == movie_name, f"{movie} plays {movie_name}"),
                 (name(vfc, vby[movie].get("next")) == after, f"{movie} goes on to {after}"),
                 (name(vfc, vby[before].get("next")) == scene, f"{before} goes on to {scene}"),
                 (step_info(vfc, vby[scene])["params"].get("EventName") == scene_name, f"{scene} plays {scene_name}"),
                 (name(vfc, vby[scene].get("next")) == ask and
                  step_info(vfc, vby[ask])["kind"].endswith(".EventQueryIsEventSkipedMostRecent") and
                  case(vfc, vby[ask], 0) == skipped, f"{scene} asks {ask} 'skipped?', case 0 to {skipped}"),
                 (step_info(vfc, vby[bgm])["kind"].endswith(".EventQueryIsInGameBgmSuspend") and
                  case(vfc, vby[bgm], 0) == start, f"{bgm} asks 'music held?', case 0 to {start}")]
        bad += [f"remake_skip_intro: the game no longer has it that {what}" for ok, what in facts if not ok]
        got = [(name(pfc, pfc["entry_points"][entry]["main"]), after), (name(pfc, pby[before].get("next")), skipped),
               (case(pfc, pby[bgm], 1), start), (case(pfc, pby[bgm], 0), start)]
        bad += [f"remake_skip_intro: {f} goes to {g}, planned {w}" for g, w in got if g != w]
    if rb.get("beds"):
        f, flag, switches = BEDS
        vfc, vby = flows(vanilla, f)
        pfc, pby = flows(fs, f)
        for sw, met in switches.items():
            info = step_info(vfc, vby[sw])
            if not (info["kind"].endswith(".EventQueryIsGameDataBool") and info["params"].get("GameDataName") == flag
                    and case(vfc, vby[sw], 0) == met):
                bad.append(f"remake_early_beds: {f} {sw} isn't 'met Zelda?' with case 0 to {met}")
            if (case(pfc, pby[sw], 0), case(pfc, pby[sw], 1)) != (met, met):
                bad.append(f"remake_early_beds: {f} {sw} goes to {case(pfc, pby[sw], 0)} / {case(pfc, pby[sw], 1)}")
    return bad


def verify(patch, plan, romfs):
    """Reads the planned edits back from a built patch and returns [problem, ...]. It checks event parameters, the
    castle guards (each predecessor now leads into its guard, which tests the expression), pack rows and new-file
    defaults."""
    from romtools import Romfs, byml_load, murmur3_32, sarc_files
    from evfl import Evfl
    from parity._story_build import newest, flat
    rb = plan.get("_extras_qol") or {}
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    bad = []
    flows = {}

    def fc_of(file, flowchart):
        if file not in flows:
            rel, _ = newest(romfs, file)
            if not os.path.exists(os.path.join(patch, rel)):
                bad.append(f"{file}: not in the patch")
                flows[file] = None
            else:
                flows[file] = {f["name"]: f for f in Evfl(fs.read(rel)).flowcharts}
        return (flows[file] or {}).get(flowchart)

    for file, flowchart, event, param, want in rb.get("params", []):
        fc = fc_of(file, flowchart)
        e = next((x for x in (fc or {}).get("events", []) if x["name"] == event), None)
        got = flat(e.get("params"), {}).get(param) if e else None
        if got is None or (abs(got - want) > 1e-3 if isinstance(want, float) else got != want):
            bad.append(f"{file} {event} {param} = {got!r}, planned {want!r}")
    for file, flowchart, event, case in rb.get("ends", []):  # a switch case that now ends the steps (through
        from evfl_build import is_case_end                     # make_patch's do-nothing step, route_end_cases)
        fc = fc_of(file, flowchart)
        evs = (fc or {}).get("events", [])
        e = next((x for x in evs if x["name"] == event), None)
        cases = (e or {}).get("cases") or []
        nxt = cases[case]["next"] if case < len(cases) else None
        step = evs[nxt] if nxt is not None and nxt < len(evs) else None
        if not (nxt is not None and (nxt >= len(evs) or is_case_end(step))):
            bad.append(f"{file} {event} case {case} goes on to {step['name'] if step else nxt}, planned the end")
    for file, flowchart, graph, preds in rb.get("graphs", []):
        fc = fc_of(file, flowchart)
        if fc is None:
            continue
        names = {e["name"]: e for e in fc["events"]}
        start = names.get(f"{graph}_g")
        if start is None or flat(start.get("params"), {}).get("GameDataName") != TALON_EXP:
            bad.append(f"{file}: guard {graph} missing or not testing {TALON_EXP}")
            continue
        for kind, where, _ in preds:
            if kind == "entry":
                ep = fc["entry_points"].get(where)
                target = fc["events"][ep["main"]]["name"] if ep else None
            else:
                e = names.get(where)
                nx = [c["next"] for c in e.get("cases", [])] if e and "cases" in e else [e.get("next")] if e else []
                target = next((fc["events"][i]["name"] for i in nx if i is not None and i < len(fc["events"])
                               and fc["events"][i]["name"] == f"{graph}_g"), None)
            if target != f"{graph}_g":
                bad.append(f"{file}: {where} does not lead into {graph}")
    for file, flowchart, event, preds in rb.get("story_guards", []):  # in the story plugin's chain of hooks
        fc = fc_of(file, flowchart)
        if fc is None:
            continue
        evs = fc["events"]
        idx = {e["name"]: i for i, e in enumerate(evs)}
        hooks = (f"Rando_Story_{event}_", f"Rando_Extras_{event}_")

        def links(i):
            e = evs[i]
            return [c["next"] for c in e["cases"]] if "cases" in e else [e.get("next")]

        def tests_talon(i, seen):
            """Whether the hooks from step i on test TALON_EXP and that test's 'not woken yet' case reaches the step."""
            if i is None or i >= len(evs) or i in seen or not evs[i]["name"].startswith(hooks):
                return False
            seen.add(i)
            e = evs[i]
            if flat(e.get("params"), {}).get("GameDataName") == TALON_EXP and "cases" in e:
                return reaches(e["cases"][1]["next"] if len(e["cases"]) > 1 else None, set())
            return any(tests_talon(n, seen) for n in links(i))

        def reaches(i, seen):
            if i is None or i >= len(evs) or i in seen:
                return False
            if evs[i]["name"] == event:
                return True
            seen.add(i)
            return evs[i]["name"].startswith(hooks) and any(reaches(n, seen) for n in links(i))
        for kind, where, _ in preds:
            if kind == "entry":
                ep = fc["entry_points"].get(where)
                starts = [ep["main"]] if ep else []
            else:
                e = evs[idx[where]] if where in idx else None
                starts = links(idx[where]) if e else []
            if not any(tests_talon(s, set()) for s in starts):
                bad.append(f"{file}: {where} doesn't go through a hook testing {TALON_EXP} before {event}")
    by_pack = {}
    for pack, file, key, want in rb.get("packs", []):
        if (pack, file) not in by_pack:
            if not os.path.exists(os.path.join(patch, pack)):
                bad.append(f"{pack}: not in the patch")
                by_pack[(pack, file)] = None
            else:
                by_pack[(pack, file)] = byml_load(sarc_files(fs.read(pack))[file])[0]
        cur = by_pack[(pack, file)]
        if cur is None:
            continue
        for part in key.split("."):
            if isinstance(cur, dict):
                cur = cur.get(int(part)) if part.isdigit() and int(part) in cur else cur.get(part)
            elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
                cur = cur[int(part)]
            else:
                cur = None
        if cur != want:
            bad.append(f"{pack} {file} {key} = {cur!r}, planned {want!r}")
    if rb.get("defaults"):
        gd, _ = byml_load(fs.read("GameData/GameDataList.Product.110.byml.zs"), allow_big=True)
        index = {e["Hash"]: (t, e) for t, rows in gd["Data"].items() if t != "Bool64bitKey" for e in rows}
        for name, want in rb["defaults"].items():
            t, e = index.get(murmur3_32(name), (None, {}))
            w = murmur3_32(want) if t == "Enum" else want
            if e.get("DefaultValue") != w:
                bad.append(f"save data {name} default = {e.get('DefaultValue')!r}, planned {want!r}")
    if rb.get("kinds"):
        rows = {r["__RowId"]: r for r in byml_load(fs.read(POUCH_INFO), allow_big=True)[0]}
        for a, k in rb["kinds"].items():
            if (rows.get(a) or {}).get("AssignableItem") != k:
                bad.append(f"{POUCH_INFO}: {a} names {(rows.get(a) or {}).get('AssignableItem')!r}, planned {k}")
        for a, r in rows.items():
            if r.get("AssignableItem") in rb["kinds"].values() and a not in rb["kinds"]:
                bad.append(f"{POUCH_INFO}: {a} names {r['AssignableItem']} too")
    if rb.get("navi"):
        from parity import _extras_navi
        bad += _extras_navi.verify(patch, rb["navi"], romfs)
    if rb.get("dpad"):
        from parity import _extras_dpad
        bad += _extras_dpad.verify(patch, rb["dpad"], romfs, data()["dpad"])
    if rb.get("dpad_off"):  # the hold graph the seed keeps for when the wheels' mod is off (make_patch "switched")
        from parity import _extras_dpad, _extras_wheel
        off = os.path.join(os.path.dirname(os.path.abspath(patch)), "switched", _extras_wheel.PATCH_FILE[:-7], "off")
        bad += [f"with the wheels' mod off: {b}"
                for b in _extras_dpad.verify(off, rb["dpad_off"], romfs, data()["dpad"], layers=[patch])]
    if rb.get("skull_kid"):
        from parity import _skull_kid
        bad += _skull_kid.verify(patch, romfs)
    if rb.get("fishing"):
        from parity import _fishing
        bad += _fishing.verify(patch, rb["fishing"], romfs)
    if rb.get("sun"):
        from parity import _gaps_fire
        bad += _gaps_fire.verify_sun(patch, romfs)
    if rb.get("difficulty"):
        from parity import _difficulty
        bad += _difficulty.verify(patch, rb["difficulty"], romfs)
    if rb.get("unequip"):
        from parity import _unequip_code
        bad += _unequip_code.verify(patch)
    if rb.get("start_reward"):  # the opening's starting-items entry adds the picked reward
        name, actor = rb["start_reward"]
        gfc = next(f for f in Evfl(fs.read("Event/EventFlow/GetPouchContent.bfevfl.zs")).flowcharts
                   if f["name"] == "GetPouchContent")
        adds = [flat(e.get("params"), {}).get("Actor") for e in gfc["events"]
                if e["name"].startswith("Rando_StartingItems_") and e["type"] == "action"
                and gfc["actors"][e["actor"]]["actions"][e["action"]] == "EventTriggerAddOrRemovePouchContent"]
        if actor not in adds:
            bad.append(f"remake_start_reward: GetPouchContent Rando_StartingItems doesn't add {actor} ({name})")
    if rb.get("after_add"):
        from parity import _after_add
        gfc = next(f for f in Evfl(fs.read("Event/EventFlow/GetPouchContent.bfevfl.zs")).flowcharts
                   if f["name"] == "GetPouchContent")
        bad += _after_add.verify_chain(gfc, [(g, st, nxt) for _, g, st, nxt in rb["after_add"]])
    if rb.get("full_wallet"):
        from parity import _full_wallet
        bad += _full_wallet.verify(patch, rb["full_wallet"], romfs)
    if rb.get("goal_messages"):
        from parity import _goal_messages
        bad += _goal_messages.verify(patch, rb["goal_messages"], romfs, rb["goal_messages"].get("after", "Event83"))
    if rb.get("quest_card"):
        from parity import _quest_card
        bad += _quest_card.verify(patch, rb["quest_card"], romfs)
    if rb.get("low_health"):
        from parity import _low_health
        bad += _low_health.verify(patch, rb["low_health"], romfs)
    if rb.get("keys_page"):
        from parity import _keys_page
        bad += _keys_page.verify(patch, rb["keys_page"], romfs)
    if rb.get("chaos"):
        from parity import _chaos
        bad += _chaos.verify(patch, rb["chaos"], romfs)
    if rb.get("kak_owl"):
        from parity import _kak_owl
        bad += _kak_owl.verify(patch, rb["kak_owl"], romfs)
    if rb.get("deku_bridge"):
        from parity import _deku_bridge
        bad += _deku_bridge.verify(patch, rb["deku_bridge"], romfs)
    if rb.get("gerudo_bridge"):
        from parity import _gerudo_bridge
        bad += _gerudo_bridge.verify(patch, rb["gerudo_bridge"], romfs)
    if rb.get("bombchu_shop"):
        from parity import _bombchu
        bad += _bombchu.verify_shop(patch, rb["bombchu_shop"], romfs)
    if rb.get("intro") or rb.get("beds"):
        bad += _verify_intro_beds(fs, Romfs(romfs, os.path.join(HERE, "original")), rb, newest, romfs)
    for f in rb.get("movies", []):
        if not os.path.exists(os.path.join(patch, f)):
            bad.append(f"{f}: not in the patch")
        elif SKIP_LOCK in (byml_load(fs.read(f) if f.endswith(".zs") else fs.raw(f))[0].get("Components") or {}):
            bad.append(f"{f}: still names {SKIP_LOCK}")
    return bad
