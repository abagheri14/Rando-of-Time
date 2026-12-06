"""How the randomizer app shows the remake's own settings (the plugins' REMAKE_SETTINGS and REMAKE_KEYS): where
they go, their label, explanation and value names. tools/release/export_schema.py reads this. A remake setting
missing here still shows up, in the remake-only section with its raw name, and the export names it so it gets a
line here.

Each setting goes in the OoTR tab and section where OoTR or Ship of Harkinian puts the same kind of setting (for SoH
that's settings.cpp's menus). It sits right after the OoTR setting it's listed with,
the anchor, which is the first field of its line. Several after one anchor show in this file's order. If the export
doesn't offer the anchor, the setting goes at the end of that anchor's OoTR section, and an anchor written as
"tab/section" means the end of that section.
Labels follow OoTR's style (title case, "Shuffle X" for a shuffle) since they sit among OoTR's own.
"""

import os
import sys

_HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _p in (os.path.join(_HERE, "vendor", "ootr"), os.path.join(_HERE, "tools", "rando")):  # OoTR's colour list, parity
    if _p not in sys.path:
        sys.path.append(_p)
from parity import _cosmetics_parts  # noqa: E402
from parity import _pool_key_items  # noqa: E402
from parity import extras_pool  # noqa: E402

LEVELS = {"off": "Off", "dungeons": "Dungeons only", "overworld": "Overworld only", "all": "Everywhere"}

# Settings with no OoTR or Ship of Harkinian counterpart show here, at the end of OoTR's "Other" tab. That's only
# remake_racing and any remake setting without a line in UI below. remake_racing is OoT3D Randomizer's Racing, and it
# locks options from several tabs (cosmetics, sounds and timesavers), so no single OoTR section owns it.
REMAKE_HOME = "other_tab/remake_section"
# Settings that are only there so another randomizer's settings play the same here: a workaround ours doesn't need,
# or something the remake doesn't have. They get their own section at the end of the "Other" tab, so they don't sit
# among the ones that matter. COMPAT_OOTR are OoTR's own settings that move there too.
COMPAT_HOME = "other_tab/compat_section"
COMPAT_OOTR = ("shuffle_wonderitems",)
SECTION_TEXT = {"remake_section": "Remake Only", "compat_section": "Compatibility"}

PRICE_MODES = {"ootr": "OoTR's prices", "vanilla": "Vanilla", "cheap_balanced": "Cheap (0-95)",
               "balanced": "Balanced (0-295)", "fixed": "Fixed", "range": "Range", "wallet": "By wallet weights",
               "affordable": "10 rupees each", "child_wallet": "Up to 99", "adult_wallet": "Up to 200",
               "giant_wallet": "Up to 500"}


def _prices(kind, what, anchor, who):
    """A price mode and its numbers (parity/extras_prices.py), placed right after the OoTR shuffle they price. Ship of
    Harkinian lists its shop, scrub and merchant prices after each shuffle the same way."""
    out = {f"remake_{kind}_prices": (
        anchor, f"{what} Prices", PRICE_MODES,
        f"What {who} ask for their shuffled items. Balanced and the \"up to\" modes favour cheap prices; by wallet "
        "weights draws how often a price needs no wallet, the child's, the adult's or the giant's wallet. Every "
        "price is 0-500 (Ship of Harkinian's and OoT3D Randomizer's price modes).")}
    out[f"remake_{kind}_price_fixed"] = (anchor, f"{what} Prices: Fixed", None, "The one price, 0-500 rupees.")
    out[f"remake_{kind}_price_range_1"] = (anchor, f"{what} Prices: From", None, "The cheapest price, 0-500 rupees.")
    out[f"remake_{kind}_price_range_2"] = (anchor, f"{what} Prices: To", None, "The dearest price, 0-500 rupees.")
    for w, label, plain in (("none", "Free", "free"), ("child", "Child's Wallet", "within the child's wallet"),
                            ("adult", "Adult's Wallet", "within the adult's wallet"),
                            ("giant", "Giant's Wallet", "within the giant's wallet")):
        out[f"remake_{kind}_price_weight_{w}"] = (anchor, f"{what} Prices: Weight, {label}", None,
                                                  f"How often a price is {plain}, against the other weights "
                                                  f"(0-100).")
    out[f"remake_{kind}_prices_affordable"] = (
        anchor, f"{what} Prices: Affordable", None,
        "Each price drops to the cheapest of its wallet tier: 5, 100 or 205 rupees (Ship of Harkinian; not with "
        "a fixed price).")
    return out


UI = {
    # Main Rules > Open (SoH: Area Access)
    "remake_sleeping_waterfall": ("zora_fountain", "Zora's River Waterfall",
                                  {"closed": "Needs Zelda's Lullaby", "open": "Open"},
                                  "'Open': the waterfall to Zora's Domain is parted from the start, so getting in "
                                  "needs no Zelda's Lullaby (Ship of Harkinian's Sleeping Waterfall)."),
    "remake_jabu_mouth": ("zora_fountain", "Jabu-Jabu's Mouth", {"closed": "Needs a fish", "open": "Open"},
                          "Ship of Harkinian's / OoT3D Randomizer's open Jabu."),
    "remake_medallion_trials": ("trials", "Medallion-Locked Trials", None,
                                "Each trial's barrier room opens only with its medallion (Ship of Harkinian)."),
    # Main Rules > World: the Triforce Hunt extras, right under the hunt's own counts
    "remake_triforce_hunt_ganon": ("triforce_goal_per_world", "Triforce Hunt: Also Beat Ganon", None,
                                   "Finding the pieces you need doesn't end the game: it opens the lock at the top "
                                   "of Ganon's Tower, and you win by beating Ganon."),
    "remake_triforce_bridge": ("triforce_goal_per_world", "Rainbow Bridge on Triforce Pieces", None,
                               "The rainbow bridge appears once you have a set number of Triforce Pieces, in place "
                               "of the Rainbow Bridge Requirement above."),
    "remake_triforce_bridge_count": ("triforce_goal_per_world", "Triforce Pieces for the Bridge", None,
                                     "How many pieces make the bridge appear. Up to the number in the pool."),
    "remake_triforce_lacs": ("triforce_goal_per_world", "Light Arrow Cutscene on Triforce Pieces", None,
                             "The Light Arrow cutscene in the Temple of Time plays once you have a set number of "
                             "Triforce Pieces. Ganon's Boss Key still comes with the hunt's goal, like OoTR does in "
                             "a hunt."),
    "remake_triforce_lacs_count": ("triforce_goal_per_world", "Triforce Pieces for the Light Arrow Cutscene", None,
                                   "How many pieces make the Light Arrow cutscene play. Up to the number in the "
                                   "pool."),
    # Main Rules > World (OoT3D Randomizer: World)
    "remake_enemizer": ("spawn_positions", "Enemy Randomizer", {"off": "Off", "on": "On"},
                        "Enemies swap with others their area already has, only where the logic still holds."),
    "remake_enemizer_vanilla": ("spawn_positions", "Enemies the Randomizer Leaves Alone", None,
                                "These enemies stay where they are and replace no other enemy (OoT3D Randomizer's "
                                "enemy list, \"Vanilla\")."),
    # Main Rules > Shuffle (SoH: Shuffle Items,
    # Shuffle Shops & Merchants, Additional Items)
    "remake_vanilla_songs": ("shuffle_song_items", "Songs Stay Vanilla", None,
                             "Every song is taught where the vanilla game teaches it (Ship of Harkinian's Shuffle "
                             "Songs: Off). Needs songs on song locations."),
    **_prices("shop", "Shop", "special_deal_price_max", "shops"),
    "remake_shop_shields_tunics_after_found": ("special_deal_price_max",
                                               "Shops Sell Shields and Tunics Only Once Found", None,
                                               "Shields and tunics appear in shops only after you've found one "
                                               "(Ship of Harkinian)."),
    "remake_split_potion_shops": ("special_deal_price_max", "Shuffle Both Potion Shops", None,
                                  "The Market's and Kakariko's potion shops each get their own shuffled shelves."),
    "remake_gs_positions": ("tokensanity", "Gold Skulltula Positions",
                            {"off": "Vanilla", "on": "Random", "new": "Random, never their own spot"},
                            "Gold Skulltulas that can move take another spot of their area (OoT3D Randomizer)."),
    **_prices("scrub", "Scrub", "shuffle_scrubs", "Business Scrubs"),
    # which freestanding items OoTR's "Shuffle Rupees & Hearts" takes in
    "remake_vanilla_freestanding_rupees": ("shuffle_freestanding_items", "Freestanding Rupees Stay Vanilla", None,
                                           "With freestanding items shuffled, the rupees lying around stay rupees "
                                           "(OoT3D Randomizer's Shuffle Standing Rupees: Off)."),
    "remake_vanilla_freestanding_hearts": ("shuffle_freestanding_items", "Recovery Hearts Stay Vanilla", None,
                                           "With freestanding items shuffled, the recovery hearts lying around stay "
                                           "hearts (OoT3D Randomizer's Shuffle Recovery Hearts: Off)."),
    "remake_touch_pickups": ("shuffle_freestanding_items", "Auto-Collected Rupees and Hearts",
                             {"any": "Hold any item", "own_kind": "Stay what they are"},
                             "Rupees and hearts collected by touch (Zora's Fountain, Dampe's race...) can hold any "
                             "item."),
    "remake_freestanding_keys": ("shuffle_freestanding_items", "Bottom of the Well and Shadow Temple Floor Keys",
                                 {"any": "Hold any item", "vanilla": "Stay keys"},
                                 "The small keys lying on the floor in the Bottom of the Well and the Shadow Temple. "
                                 "'Hold any item': each gives the seed's item when picked up; 'Stay keys': they stay "
                                 "their dungeon's keys."),
    "remake_gc_pot_prize": ("shuffle_freestanding_items", "Goron City Spinning Pot Prize",
                            {"any": "Any item", "vanilla": "Its heart piece"},
                            "The prize of Goron City's big spinning pot (OoTR's GC Pot Freestanding PoH). 'Any "
                            "item': it gives the seed's item, held up; 'Its heart piece': it stays the heart piece."),
    "remake_zd_grotto_rupees": ("shuffle_freestanding_items", "Zora's Domain Grotto Rupees",
                                {"gift": "Hold items", "vanilla": "Stay rupees"},
                                "The six blue rupees in the Zora's Domain Song of Storms grotto."),
    # OoTR's pots and crates
    "remake_reset_group_objects": ("shuffle_empty_crates", "Pots That Refill with the Room",
                                   {"one_time": "Hold any item (recommended)", "respawn": "Hold junk only"},
                                   "Pots and crates the game refills together (dungeons, Kakariko, the Market). "
                                   "\"Hold any item\" lets them hold anything, as OoTR's pot checks; \"Hold junk "
                                   "only\" keeps the game's refills and gives them junk."),
    "remake_empty_object_contents": ("shuffle_empty_crates", "Empty Pots and Crates Give",
                                     {"vanilla": "Their own drop", "nothing": "Nothing", "junk": "A few rupees",
                                      "ice_trap": "An ice trap"},
                                     "What a shuffled pot or crate that OoTR leaves empty (\"Nothing\") gives."),
    # after OoTR's cows and beehives come the other objects that hold items, in Ship of Harkinian's order
    "remake_shuffle_grass": ("shuffle_beehives", "Shuffle Grass", LEVELS,
                             "Grass tufts and bushes hold items (Ship of Harkinian's Shuffle Grass). A tuft keeps "
                             "growing back with its item until you take it; after that it's normal grass."),
    "remake_shuffle_rocks": ("shuffle_beehives", "Shuffle Small Rocks", LEVELS,
                             "Small rocks you can lift hold items (Ship of Harkinian's Shuffle Rocks)."),
    "remake_shuffle_boulders": ("shuffle_beehives", "Shuffle Boulders and Silver Rocks", LEVELS,
                                "Bomb boulders, bronze (hammer) boulders and silver rocks hold items. They never come "
                                "back in vanilla: one whose item you left behind is back on your next visit with it."),
    "remake_shuffle_bushes": ("shuffle_beehives", "Shuffle Bushes", None,
                              "The 13 bushes in Hyrule Field hold items (Ship of Harkinian's Shuffle Bushes). Cut one "
                              "with a sword, the Boomerang or the hammer; after its item is taken it's a normal bush."),
    "remake_strict_object_logic": (COMPAT_HOME, "Strict Object Logic", None,
                                   "A shuffled pot, crate, beehive, rock, boulder, grass tuft or bush in a dungeon "
                                   "waits until every chest and the boss of that dungeon are in reach, and one "
                                   "outside waits for what its area's grottos need (bombs, a song and so on). It only "
                                   "changes where items go. You don't need it: the logic already knows what each "
                                   "object's own spot needs. It's here so settings files that turn it on play the "
                                   "same."),
    "remake_shuffle_trees": ("shuffle_beehives", "Shuffle Trees", LEVELS,
                             "Rolling into a tree drops an item (Ship of Harkinian's Shuffle Trees)."),
    "remake_shuffle_icicles": ("shuffle_beehives", "Shuffle Icicles", LEVELS,
                               "Falling icicles hold items (Ship of Harkinian's Shuffle Icicles)."),
    "remake_shuffle_red_ice": ("shuffle_beehives", "Shuffle Red Ice", LEVELS,
                               "Red ice melted with blue fire holds items (Ship of Harkinian's Shuffle Red Ice)."),
    "remake_shuffle_misc": ("shuffle_beehives", "Shuffle Palm Fruit and Decorations", LEVELS,
                            "Gerudo Valley palm fruit, cow skulls and sign decorations hold items."),
    "remake_shuffle_signs": ("shuffle_beehives", "Shuffle Signs", LEVELS,
                             "Reading a sign, tablet or grave the first time gives an item (Ship of Harkinian's "
                             "Shuffle Signs: 35 spots)."),
    "remake_drop_contents": ("shuffle_beehives", "What Shuffled Objects May Hold",
                             {"all": "Anything (recommended)", "safe": "Junk and harmless items", "junk": "Junk only"},
                             "\"Anything\" is OoTR's and Ship of Harkinian's: an object comes back with its item "
                             "until you take it."),
    "remake_shuffle_stone_fairies": ("shuffle_beehives", "Shuffle Gossip Stone Fairies", None,
                                     "Playing a song for a Gossip Stone gives an item along with its fairy: one for "
                                     "Zelda's Lullaby, Epona's Song, the Sun's Song or the Song of Time, another for "
                                     "the Song of Storms (Ship of Harkinian's Shuffle Stone Fairies: 80 checks)."),
    "remake_shuffle_fountain_fairies": ("shuffle_beehives", "Shuffle Fairy Fountains", None,
                                        "The Desert Colossus oasis, the Hyrule Field, Sacred Forest Meadow and Zora's "
                                        "River fairy grottos and the Graveyard's fairy grave give items: the oasis "
                                        "after its Song of Storms scene, a grotto or the grave the first time you "
                                        "drop in (Ship of Harkinian's Shuffle Fountain Fairies: 39 checks)."),
    "remake_shuffle_bean_fairies": ("shuffle_beehives", "Shuffle Bean Plant Fairies", None,
                                    "Playing the Song of Storms over a planted bean (as a child) gives three items "
                                    "along with its fairy (Ship of Harkinian's Shuffle Bean Fairies: 30 checks)."),
    "remake_shuffle_song_fairies": ("shuffle_beehives", "Shuffle Fairy Note Spots", None,
                                    "Playing the Sun's Song or the Song of Storms at a Fairy Note gives an item "
                                    "along with its fairy (Ship of Harkinian's Shuffle Song Fairies: 9 checks)."),
    "remake_shuffle_butterfly_fairies": ("shuffle_beehives", "Shuffle Butterfly Fairies", None,
                                         "The butterflies that turn into a fairy at a child's Deku Stick drop an item "
                                         "instead (Ship of Harkinian's Shuffle Butterfly Fairies: 15 checks)."),
    "remake_shuffle_big_poes": ("shuffle_beehives", "Shuffle Big Poes", None,
                                "Each of Hyrule Field's ten Big Poes gives an item when its soul is bottled (OoT3D "
                                "Randomizer)."),
    "remake_shuffle_fire_gorons": ("shuffle_beehives", "Shuffle Fire Temple Gorons", None,
                                   "Each freed Goron in the Fire Temple gives an item after his thank-you (Ship of "
                                   "Harkinian)."),
    "remake_wonderitems_area": ("shuffle_wonderitems", "Wonderitems Shuffled In",
                                {"all": "Everywhere", "dungeons": "Dungeons only", "overworld": "Overworld only"},
                                "Ship of Harkinian's Shuffle Wonder Items: where wonderitems hold seed items. The "
                                "remake has no wonderitems, so this changes nothing."),
    # equipment and item shuffles (SoH: Shuffle Items, Additional Items)
    "remake_shuffle_master_sword": ("shuffle_kokiri_sword", "Shuffle the Master Sword", None,
                                    "The Master Sword is an item somewhere in the world: pulling it from the pedestal "
                                    "needs it."),
    "remake_progressive_swords": ("shuffle_kokiri_sword", "Progressive Swords", None,
                                  "Kokiri Sword, Master Sword, Giant's Knife, Biggoron Sword in that order. Needs the "
                                  "Master Sword shuffled."),
    "remake_progressive_goron_sword": ("shuffle_kokiri_sword", "Progressive Goron Sword", None,
                                       "Giant's Knife then Biggoron Sword (Ship of Harkinian / OoT3D Randomizer)."),
    "remake_shuffle_deku_stick_bag": ("shuffle_gerudo_card", "Shuffle the Deku Stick Bag", None,
                                      "You can't carry Deku Sticks until you find the bag (Ship of Harkinian)."),
    "remake_shuffle_deku_nut_bag": ("shuffle_gerudo_card", "Shuffle the Deku Nut Bag", None,
                                    "You can't carry Deku Nuts until you find the bag (Ship of Harkinian)."),
    "remake_shuffle_child_wallet": ("shuffle_gerudo_card", "Shuffle the Child's Wallet", None,
                                    "You can't carry rupees until you find the first wallet (Ship of Harkinian)."),
    "remake_ammo_without_container": ("shuffle_gerudo_card", "Ammo Without Its Bag",
                                      {"blue_rupee": "Blue Rupee (OoTR)", "nothing": "Nothing (0/0)"},
                                      "Bombs, arrows or Deku Seeds you get before their bag, quiver or seed bag. OoTR "
                                      "gives a Blue Rupee instead. Nothing adds no ammo and shows 0/0."),
    "remake_shuffle_bean_souls": ("shuffle_beans", "Shuffle Bean Souls", None,
                                  "A magic bean soil (and its Gold Skulltula and leaf platform) only appears once you "
                                  "find its soul (Ship of Harkinian's Shuffle Bean Souls: 10 souls)."),
    # merchants (SoH: Shuffle Shops & Merchants)
    **_prices("merchant", "Merchant", "shuffle_expensive_merchants", "merchants"),
    **_prices("fairy", "Great Fairy", "shuffle_expensive_merchants", "Great Fairies"),
    "remake_fairy_prices": ("shuffle_expensive_merchants", "Great Fairy Prices",
                            dict(PRICE_MODES, ootr="Their own offering"),
                            "What each Great Fairy asks as her offering. Their own offering is 25 to 500 rupees, a "
                            "different one for each fairy. She says the new price, and logic counts the wallet it "
                            "needs. Balanced and the \"up to\" modes favour cheap prices; by wallet weights draws "
                            "how often a price needs no wallet, the child's, the adult's or the giant's wallet. "
                            "Every price is 0-500."),
    "remake_early_grannys_shop": ("shuffle_expensive_merchants", "Early Granny's Shop", None,
                                  "With expensive merchants shuffled and the adult trade not, Granny's item is in "
                                  "logic from the start (Ship of Harkinian)."),
    "remake_shuffle_beggar": ("shuffle_expensive_merchants", "Shuffle the Market Beggar", None,
                              "The beggar in the Market gives an item for a bottled item (Ship of Harkinian)."),
    "remake_shuffle_potion_shop": ("shuffle_expensive_merchants", "Shuffle the Potion Shop Tutorial", None,
                                   "The empty bottle the Market Potion Shop keeper hands you and the Red Potion he "
                                   "gives you for catching his bug hold items. He waits until you have an empty "
                                   "bottle, and his shelves need one in logic."),
    "remake_shuffle_bowling_bombchus": ("shuffle_frog_song_rupees", "Shuffle Bombchu Bowling's Bombchus", None,
                                        "Bombchu Bowling's bombchu prize is shuffled too."),
    # fishing, after OoTR's loach prize (SoH: Shuffle Items' Fishsanity, Additional Items' Fishing Pole)
    "remake_fishsanity": ("shuffle_loach_reward", "Fishsanity",
                          {"off": "Off", "pond": "Fishing pond", "overworld": "Zora's Domain fish",
                           "both": "Pond and Zora's Domain"},
                          "Fish hold items: the fishing pond's fish (show one to the owner) and the fish in "
                          "Zora's Domain (net one with a bottle). Ship of Harkinian's Fishsanity."),
    "remake_fishsanity_pond_count": ("shuffle_loach_reward", "Pond Fish with Items", None,
                                     "How many of the pond's 17 fish hold items."),
    "remake_fishsanity_age_split": ("shuffle_loach_reward", "Child and Adult Pond Fish Apart", None,
                                    "The pond's fish are separate checks as a child and as an adult."),
    "remake_shuffle_fishing_pole": ("shuffle_loach_reward", "Shuffle the Fishing Pole", None,
                                    "The pond owner rents no rod until you find the Fishing Pole (Ship of Harkinian)."),
    "remake_shuffle_fishermans_hat": ("shuffle_loach_reward", "Shuffle the Fishing Pond Owner's Hat", None,
                                      "Giving the pond owner's hat back gives an item (Ship of Harkinian)."),
    # Main Rules > Shuffle Dungeon Items
    # (SoH: Shuffle Settings' Link's Pocket, Dungeon Items, Win Condition)
    "remake_links_pocket": ("shuffle_dungeon_rewards", "Link's Pocket",
                            {"ootr": "OoTR's rules", "reward": "A Spiritual Stone or Medallion",
                             "advancement": "An item you may need", "anything": "Anything", "nothing": "Junk"},
                            "What Rauru's reward in the Chamber of Sages is (with \"skip Rauru's reward\" free, you "
                            "start with it). Anything but OoTR's rules needs the rewards shuffled (Ship of "
                            "Harkinian / OoT3D Randomizer's Link's Pocket)."),
    "remake_links_pocket_reward": ("shuffle_dungeon_rewards", "Link's Pocket Reward",
                                   {"any": "Any reward", "stone": "A Spiritual Stone", "medallion": "A Medallion",
                                    "light_medallion": "The Light Medallion"},
                                   "Which reward Link's Pocket holds when it holds one (Ship of Harkinian)."),
    "remake_skeleton_key": ("keyring_give_bk", "Skeleton Key", None,
                            "One extra item that opens every small-key door in every dungeon and the Thieves' "
                            "Hideout (Ship of Harkinian's Skeleton Key)."),
    "remake_shuffle_boss_souls": ("shuffle_bosskeys", "Shuffle Boss Souls", None,
                                  "Each dungeon boss can only be fought once you find its soul (Ship of Harkinian's "
                                  "Shuffle Boss Souls). Without it, entering its arena sends you back to the "
                                  "dungeon's entrance."),
    "remake_shuffle_enemy_souls": ("shuffle_bosskeys", "Shuffle Enemy Souls",
                                   {"off": "Off", "all": "All enemies", "regional": "Regional"},
                                   "Enemies only appear once you find their soul. All enemies: one soul for each "
                                   "kind of enemy, plus every boss's soul. Regional: one soul for each area, which "
                                   "also lets you fight its dungeon's boss. A room that shuts you in until its "
                                   "enemies are beaten stays open without their soul, and the logic asks for the "
                                   "souls a dungeon's puzzles and a guarded chest need. For boss souls only, use "
                                   "Shuffle Boss Souls."),
    "remake_ganons_soul": ("ganon_bosskey_hearts", "Ganon's Soul",
                           {"off": "Off", "stones": "Spiritual Stones", "medallions": "Medallions",
                            "dungeons": "Dungeon rewards", "tokens": "Gold Skulltula tokens", "hearts": "Hearts"},
                           "The door to Ganondorf opens only once you hold enough of these (Ship of Harkinian's "
                           "Ganon's Soul)."),
    "remake_ganons_soul_count": ("ganon_bosskey_hearts", "Ganon's Soul Count", None,
                                 "How many are needed: up to 3 Spiritual Stones, 6 Medallions, 9 dungeon rewards, "
                                 "100 tokens, or 4-20 hearts. 0: all of that kind."),
    "remake_shuffle_ganons_soul": ("ganon_bosskey_hearts", "Ganon's Soul as an Item", None,
                                   "The door to Ganondorf opens only once you find Ganon's Soul somewhere in the "
                                   "world (Ship of Harkinian's Ganon's Soul, Anywhere). Not with the count version."),
    "remake_silver_rupee_items": ("silver_rupee_pouches", "Silver Rupees Give an Item Too", None,
                                  "Every silver rupee still counts for its room, and taking it also gives a seed item "
                                  "(80 new checks)."),
    # Other > Timesavers (OoT3D Randomizer's too)
    "remake_skip_talon": ("no_epona_race", "Skip Waking Talon", None,
                          "Talon starts awake at Lon Lon Ranch (Ship of Harkinian). Malon's castle egg is skipped; "
                          "needs the Weird Egg and Chicken unshuffled."),
    "remake_skip_four_poes": ("useful_cutscenes", "Skip the Forest Temple's Four Poes Cutscene", None,
                              "The first time you enter the Forest Temple's main hall, the scene of the four Poes "
                              "taking the flames is skipped; what it changes in the temple still happens (OoT3D "
                              "Randomizer)."),
    "remake_skip_story": ("useful_cutscenes", "Skip Story Cutscenes", None,
                          "Story scenes that only show something are cut, and what they leave behind still happens. "
                          "That's the scenes at the end of each dungeon (the Deku Tree's farewell, the sages waking "
                          "up, the lake refilling and so on; the reward is still handed over), the white screen and "
                          "parting words after each medallion, Zelda and Impa riding out of the castle, and the owls "
                          "that stop you in Hyrule Field, Zora's River and the Lost Woods. The long scenes around "
                          "the ones that give you something go too: Saria's farewell on the bridge, the Deku Tree's "
                          "speech, Ganondorf and Rauru after the first Master Sword draw, Kakariko burning, the "
                          "scenes around Zelda's Light Arrows and the sages gathering. The scene that hands the item "
                          "over still plays. Inside the dungeons, Darunia and Ruto have already moved on, child "
                          "Nabooru isn't there (the crawl tunnel is always open), nothing plays after the Silver "
                          "Gauntlets chest, and Rauru's speech in Ganon's Castle is skipped."),
    "remake_fast_song_lessons": ("useful_cutscenes", "Fast Song Lessons", None,
                                 "When someone teaches you a song, you watch them play it and then get it, without "
                                 "playing it back yourself (OoT Randomizer's speed learning). Works the same when "
                                 "the spot holds something other than a song."),
    "remake_skip_area_intros": ("useful_cutscenes", "Skip Area Intros", None,
                                "The short scene that shows off a place the first time you get there is skipped, for "
                                "25 villages, fields and dungeon doorways. Anything a skipped arrival moves on (a "
                                "quest step, Navi's tip) still happens, and the place counts as visited on your map. "
                                "Intros that start a quest still play."),
    "remake_skip_intro": ("useful_cutscenes", "Skip the Opening", None,
                          "A new file starts in Link's house, without the opening movie or Navi waking him up."),
    "remake_early_beds": ("useful_cutscenes", "Beds Before Zelda", None,
                          "You can sleep in a bed to skip to morning or night before you've met Zelda."),
    "remake_skip_lake_owl": ("useful_cutscenes", "Skip the Lake Hylia Owl", None,
                             "Agreeing to fly with the owl at Lake Hylia skips the flight: you go straight to the "
                             "landing, or to the owl's shuffled destination (OoT3D Randomizer)."),
    "remake_skip_song_replays": ("fast_chests", "Skip Song Replays", None,
                                 "A played song takes effect right away; its tune still plays (OoT3D Randomizer)."),
    "remake_skip_pickup_text": ("fast_chests", "Skip Pickup Messages", None,
                                "No \"You got...\" box the first time you pick up a rupee, a heart, a magic jar, "
                                "arrows, seeds, nuts, sticks, bombs or bombchus (Ship of Harkinian). You start with "
                                "an empty nut bag and stick bag, since the first nut and stick were what gave them."),
    "remake_keys_page": ("fast_chests", "Threads of Time: Dungeon Keys", None,
                         "The Threads of Time menu shows your keys instead of the story's quests: one entry per "
                         "dungeon with its Small Keys (held now, found out of this seed's total) and its Boss Key. "
                         "The quests still move on as usual; they're just not listed."),
    "remake_goal_messages": ("fast_chests", "Goal Messages", None,
                             "When an item gets you to the count the rainbow bridge, the Light Arrow cutscene or "
                             "Ganon's Boss Key waits for, a message tells you, once each. Only for goals that count "
                             "Stones, Medallions, tokens or hearts."),
    "remake_gerudo_bridge_open": ("gerudo_fortress", "Gerudo Valley Bridge Mended", None,
                                  "The bridge over Gerudo Valley's gorge is already fixed, so as an adult you can "
                                  "walk to the fortress side without Epona, the Longshot or freeing the carpenters, "
                                  "and the logic counts on it. The carpenters' tents still wait for the rescue."),
    "remake_bombchu_shop_open": ("gerudo_fortress", "Bombchu Shop Open", None,
                                 "The Market's Bombchu Shop is open from the start instead of after King Dodongo. It "
                                 "still only opens at night, and the logic counts on it."),
    "remake_bombchu_bowling": ("gerudo_fortress", "Bombchu Bowling Opens",
                               {"open": "From the start", "vanilla": "After King Dodongo",
                                "bomb_bag": "With a Bomb Bag", "bombchu_bag": "With the Bombchu Bag"},
                               "When the Bombchu Bowling Alley lets you play. From the start is OoTR's way. After "
                               "King Dodongo is the remake's own. With a Bomb Bag waits until you've had one (with "
                               "Add Bombchu Bag and Drops, the Bombchu Bag counts too). With the Bombchu Bag waits "
                               "for that bag and needs Add Bombchu Bag and Drops. The logic follows."),
    "remake_deku_bridge_safe": ("other_tab/gameplay_changes_section", "Safe Deku Tree Bridge", None,
                                "The wooden bridge in the Deku Tree's slingshot room never breaks, so a slip doesn't "
                                "drop you to the basement. A bridge that already broke in your save stays broken. "
                                "The logic doesn't change."),
    "remake_no_objective_card": ("fast_chests", "No Quest Cards", None,
                                 "No \"next objective\" card pops up when a quest moves on. Threads of Time still "
                                 "keeps track, so you can look there whenever you want."),
    "remake_start_reward": ("start_with_rupees", "Start with a Reward",
                            {"off": "Off", "stone": "A Spiritual Stone", "medal": "A Medallion", "any": "Either"},
                            "A new file starts holding one Spiritual Stone or Medallion, picked from the seed. Its "
                            "own copy is still out there where the seed put it, and the logic doesn't count on the "
                            "head start, so it only ever opens things early."),
    "remake_kakariko_owl": ("owl_drops", "Kakariko Owl", None,
                            "An owl waits just inside the Kakariko Village gate. Talk to him as a child and he flies "
                            "you to Kokiri Forest, as often as you like, and the logic counts the ride. With "
                            "Randomize Owl Drops on, this owl still goes to Kokiri Forest."),
    "remake_no_low_health_warnings": ("fast_chests", "No Low-Health Warnings", None,
                                      "When you're low on hearts, Link doesn't hunch over, pull a worried face or "
                                      "pulse red, and the hearts on screen don't flash. The beep has its own switch: "
                                      "SFX, Low HP, None."),
    "remake_faster_blocks": ("fast_chests", "Faster Block Push", None,
                             "Push blocks move twice as fast and still stop in the same spots (Ship of "
                             "Harkinian)."),
    "remake_fishing_any_fish": ("shuffle_loach_reward", "Any Fish Wins", None,
                                "The fishing pond owner gives his prizes for any fish you hand in, whatever its "
                                "size, even one caught with the sinking lure. A loach counts too, unless the loach's "
                                "reward is shuffled. In English his lines say so too."),
    "remake_faster_skull_kid": ("skip_some_minigame_phases", "Faster Skull Kid Ocarina Game", None,
                                "The Skull Kids' ocarina game in the Lost Woods is one turn of 6 notes, and winning "
                                "it gives the prize."),
    "remake_skip_movies": ("fast_chests", "Skippable Opening and Credits", None,
                           "Lets you skip the opening movie and the credits movie, like every other cutscene."),
    "remake_king_zora_speed": ("fast_shadow_boat", "King Zora Moves", {"vanilla": "Slowly", "fast": "At once"},
                               "OoT3D Randomizer's King Zora speed."),
    # Other > Hints and Information
    # (SoH: Hints, Static Hints)
    "remake_hint_distribution": ("hint_dist", "Gossip Stone Hint Mix",
                                 {"off": "OoT Randomizer's (hint_dist)", "soh_useless": "Useless (Ship of Harkinian)",
                                  "soh_balanced": "Balanced (Ship of Harkinian)",
                                  "soh_strong": "Strong (Ship of Harkinian)",
                                  "soh_very_strong": "Very Strong (Ship of Harkinian)",
                                  "3ds_useless": "Useless (OoT3D Randomizer)",
                                  "3ds_balanced": "Balanced (OoT3D Randomizer)",
                                  "3ds_strong": "Strong (OoT3D Randomizer)",
                                  "3ds_very_strong": "Very Strong (OoT3D Randomizer)",
                                  "3ds_playthrough": "Playthrough (OoT3D Randomizer)"},
                                 "Use another randomizer's Gossip Stone hint mix instead of OoT Randomizer's."),
    "remake_hint_specificity": ("hint_dist", "Playthrough Hints Name", {"area": "The area", "exact": "The exact spot"},
                                "With the Playthrough mix: hints name an item's area or its exact spot (OoT3D "
                                "Randomizer)."),
    "remake_bonus_gossip_hints": ("hint_dist", "Bonus Song Hints", None,
                                  "With the Playthrough mix: the Sun's Song and warp songs get hints too (OoT3D "
                                  "Randomizer)."),
    "remake_extra_hints": ("misc_hints", "Extra Hints", None,
                           "Hints beyond OoTR's that this seed shows."),
    "remake_scrub_text_hint": ("misc_hints", "Scrubs Name Their Item", None,
                               "Every Business Scrub with a shuffled item says what it sells (Ship of Harkinian)."),
    "remake_loach_hint": ("misc_hints", "Pond Owner Names the Loach Prize", None,
                          "The fishing pond owner tells what keeping the Hyrule loach gives (Ship of Harkinian). "
                          "Needs the loach prize shuffled."),
    "remake_honest_npc_rewards": ("misc_hints", "Honest NPC Rewards", None,
                                  "Minigame hosts and the people who hand out rewards stop naming the game's own "
                                  "prize. They say \"a mystery item\" until you've earned it, then name what this "
                                  "seed put there."),
    "remake_npcs_reveal_rewards": ("misc_hints", "NPCs Reveal Shuffled Rewards", None,
                                   "With Honest NPC Rewards: they name the real prize from the start, so you know "
                                   "what a minigame or a reward is worth before you go for it."),
    "remake_item_looks": ("potcrate_textures_specific", "Free-Standing Items Look Like",
                          {"item": "The real item", "heart": "A heart piece"},
                          "How heart pieces, heart containers and keys standing in the world show the item they "
                          "hold."),
    # Other > Gameplay Changes
    # (SoH: Logic's Blue Fire Arrows group; OoT3D Randomizer: Misc)
    "remake_damage_multiplier": ("damage_multiplier", "Damage x8 / x16 / God Mode",
                                 {"normal": "OoTR's damage multiplier", "x8": "x8", "x16": "x16",
                                  "god": "God mode"},
                                 "The two damage multipliers beyond OoTR's x4 (Ship of Harkinian / OoT3D "
                                 "Randomizer); logic treats both as one-hit KO. God mode: nothing that hurts Link "
                                 "takes a heart and hits don't knock him back, though wind still pushes him and "
                                 "falling into a pit or lava still costs a heart. Logic stays as it is."),
    "remake_enemy_health": ("damage_multiplier", "Enemy Health (%)", None,
                            "Every enemy and boss has this much of its usual health, in percent: 50 to 500, 100 is "
                            "normal. Each keeps at least 1 and at most 99. The lowest stop, Insta-kill, puts every "
                            "enemy and boss at 1, so one hit beats it. Deku Scrubs and Morpha's tentacles stay as "
                            "they are, since a scripted hit beats them."),
    "remake_one_hit_bosses": ("damage_multiplier", "One-Hit Bosses", None,
                              "Every boss has 1 health, so one hit beats it (made for testing). It goes over Enemy "
                              "Health."),
    "remake_no_z_targeting": ("damage_multiplier", "No Z-Targeting", None,
                              "You can't lock on to enemies. Link may still turn his head to look. Talking, reading "
                              "signs and aiming work as usual. Some fights lean on lock-on (Big Octo, Morpha, Dark "
                              "Link, Ganondorf's energy balls) and get a lot harder."),
    "remake_no_gossip_fairies": ("damage_multiplier", "No Gossip Stone Fairies", None,
                                 "Playing a song at a Gossip Stone brings no healing fairy. Logic stops counting "
                                 "them as a way to bottle a fairy. Not with the Gossip Stone fairies shuffled. The "
                                 "Sun's Song and Song of Storms fairy spots still work."),
    "remake_enemy_damage": ("damage_multiplier", "Enemy Damage (%)", None,
                            "What every enemy's, boss's and enemy shot's hits are worth, in percent: 50 to 500, 100 "
                            "is normal. Grabs, falls, fire and the like aren't enemy hits; the damage multiplier "
                            "covers those."),
    "remake_enemy_speed": ("damage_multiplier", "Enemy Speed (%)", None,
                           "How fast enemies move and how soon they attack again, in percent: 75 to 200, 100 is "
                           "normal. Bosses keep their pace, minibosses don't. Enemies that only move by their "
                           "animations, like Octoroks and Skulltulas, stay as they are."),
    "remake_shorter_timers": ("damage_multiplier", "Shorter Timers",
                              {"off": "Off", "three_quarters": "75% of the time", "half": "50% of the time"},
                              "The dungeons' timed floor switches, timed eye switches and torches that burn out give "
                              "you less time. Each puzzle keeps enough time to be done: at least 10 seconds for a "
                              "floor switch, 6 for an eye switch, and for torches the time to walk round the room "
                              "lighting them."),
    "remake_enemies_respawn": ("damage_multiplier", "Enemies Respawn", None,
                               "Ordinary enemies you beat come back once you leave the room or area and return, the "
                               "way the game's own always-respawning Stalfos and ReDeads do. Bosses, minibosses, "
                               "Poes, scrubs, Gold Skulltulas and Jabu-Jabu's tentacles stay beaten."),
    "remake_no_bottles_in_combat": ("damage_multiplier", "No Bottles in Combat", None,
                                    "No drinking a potion or letting a fairy, fish, bugs or Blue Fire out of a "
                                    "bottle while an enemy is after you (its battle music plays) or in a boss fight: "
                                    "Link shakes his head. A fairy still saves you when you fall."),
    "remake_no_dupe_bottles": ("damage_multiplier", "No Duplicate Bottles", None,
                               "No two bottles of the same thing. You can't catch a second fairy, fish, bugs, Poe or "
                               "Blue Fire (Link shakes his head), buy a second of the same potion, or milk a cow "
                               "while a bottle holds milk. Something handed to you in a scene isn't checked."),
    "remake_limited_ammo": ("damage_multiplier", "Limited Ammo", None,
                            "Pots, grass, rocks, crates and enemies drop no arrows, Deku Seeds, bombs, Deku Nuts or "
                            "Deku Sticks: a green rupee instead. The game's own supplies stay where a puzzle or a "
                            "fight needs them (eye switches, the rooms before the bosses, the boss fights, Poe Meg, "
                            "the Poe sisters), and so do the Deku Babas' sticks and nuts. Buy the rest: the logic "
                            "only expects you to use bombs, arrows or the Slingshot once a shop or Deku Scrub that "
                            "sells their ammo is in reach."),
    "remake_lose_heart_on_death": ("damage_multiplier", "Lose a Heart on Death", None,
                                   "Each time you pick Try Again after a game over, you lose a heart container, down "
                                   "to 3 hearts. A fairy reviving you doesn't count, and neither does going back to "
                                   "the title. Careful with a Rainbow Bridge, Ganon's Boss Key, Light Arrow "
                                   "Cutscene or Ganon's Soul that wants hearts: if you die too much you might not "
                                   "have enough left for it. The app checks with you before it makes a seed like "
                                   "that."),
    "remake_enemy_regen": ("damage_multiplier", "Enemy Regeneration", None,
                           "Enemies slowly heal while they're alive, a little every few seconds and never past their "
                           "full health. Bosses too, so don't dawdle."),
    "remake_fairy_helps_enemies": ("damage_multiplier", "Fairies Help Enemies Too", None,
                                   "When a fairy heals you (one you let out of a bottle, or one that saves you from "
                                   "a game over), the enemies around you heal to full too."),
    "remake_unequip_gear": ("damage_multiplier", "Unequip Sword and Shield", None,
                            "In the Equipment menu, pick the sword or shield you have on to take it off, and pick it "
                            "again to put it back on (done with a code patch: build the game again in Longshot after "
                            "installing)."),
    "remake_unbreakable_bowling_grass": ("damage_multiplier", "Unbreakable Bowling Grass", None,
                                         "The bushes in the Bombchu Bowling lanes can't be broken, so you steer your "
                                         "Bombchus round them."),
    "remake_cucco_revenge": ("damage_multiplier", "Short-Tempered Cuccos", None,
                             "One hit on a Cucco and the whole flock comes for you, not four. Picking one up and "
                             "throwing it doesn't count, so Anju's and Talon's Cucco games still work."),
    "remake_harder_talon_cuccos": ("damage_multiplier", "Harder Cucco Game at Lon Lon Ranch", None,
                                   "Talon's Cucco game gives you 20 seconds instead of 30, there are five more "
                                   "Cuccos in the house, and a thrown Cucco walks off again right away."),
    "remake_zora_ambush": ("damage_multiplier", "Zora's Domain Ambush", None,
                           "The hidden hole in Zora's Domain isn't empty anymore: Skulltulas on the side caves' back "
                           "walls, and one drops in the doorway behind you when you walk into a side cave."),
    "remake_fireball_storms": ("damage_multiplier", "Fireball Storms", None,
                               "Burning rocks rain down on three quiet stretches of Hyrule Field and the castle's "
                               "front garden while you're there, like on Death Mountain. Dodge them."),
    "remake_special_encounters": ("damage_multiplier", "Special Encounters", None,
                                  "A Dead Hand waits in two dark holes (east Hyrule Field's ReDead hole and the Baby "
                                  "Dodongo hole at the foot of Death Mountain), and an Iron Knuckle sits in the open "
                                  "grass of Hyrule Field until you hit it or bump it."),
    "remake_more_enemies": ("damage_multiplier", "More Enemies",
                            {"off": "Off", "half": "Half again", "double": "Double"},
                            "A second Deku Baba, Keese, ReDead, Tektite and so on right next to the plain enemies of "
                            "every area, for about every other one or all of them. Rooms that open once their "
                            "enemies are beaten still open when the game's own are. More enemies cost frame rate."),
    "remake_mega_like_likes": ("damage_multiplier", "Mega Like Likes", None,
                               "Three big Like Likes in the Deku Tree's meadow, for both ages, with three times the "
                               "life and a longer grab. One that swallows you takes a shield, even the Mirror "
                               "Shield: kill one and you get it back, straight into your gear. They're back every "
                               "visit, so you can always win it back."),
    "remake_fake_pots": ("damage_multiplier", "Fake Pots", None,
                         "About one in four plain pots of the kinds the game has flying pots for (Zora's River, "
                         "Domain and Fountain, Gerudo Fortress and a few dungeons) is a flying pot that looks just "
                         "like it, and comes at you when you get close. A pot that's a check in your seed (shuffled "
                         "pots) stays a plain pot, so with every pot shuffled there are none."),
    "remake_spawn_combo": ("damage_multiplier", "Spawn Enemies (Both Sticks + D-Pad)", None,
                           "Hold both sticks in and press D-pad Down: a random enemy (Keese, Tektite, Deku Baba, "
                           "Wolfos, Stalfos, ReDead, Like Like or Moblin) shows up a few steps in front of you. "
                           "D-pad Up makes the same kind again. Just for fun."),
    "remake_sunlight_arrows": ("blue_fire_arrows", "Sunlight Arrows", None,
                               "Light Arrows light the sun switches the way the Mirror Shield's beam does. In logic, "
                               "the Spirit Temple's Near Four Armos and Topmost chests and the end of the Spirit "
                               "Trial take either one."),
    "remake_slingshot_beehives": ("blue_fire_arrows", "Slingshot Breaks Beehives", None,
                                  "The Slingshot breaks beehives as the Bow already does (Ship of Harkinian)."),
    "remake_full_wallets": ("blue_fire_arrows", "Full Wallets", None,
                            "Every wallet comes full, and a new file starts with a full wallet (Ship of Harkinian)."),
    "remake_gk_durability": ("blue_fire_arrows", "Giant's Knife Durability", None,
                             "How many hits the Giant's Knife takes before it breaks (OoT3D Randomizer's GK "
                             "Durability; one number per seed)."),
    "remake_gk_durability_hits": ("blue_fire_arrows", "Giant's Knife Hits", None,
                                  "With \"A set number of hits\": how many, 1 to 999."),
    "remake_frog_song_timer": ("blue_fire_arrows", "Frog Song Time per Note", None,
                               "1 (vanilla) to 4 times the time per note in the frogs' final song (OoT3D "
                               "Randomizer)."),
    "remake_dpad_gear": ("blue_fire_arrows", "D-pad Gear Switching",
                         {"off": "Off", "hold": "Hold to switch", "wheel": "Wheel",
                          "wheel_tunics": "Wheel + tunics on D-pad left"},
                         "Hold D-pad up for your accessories (Lens of Truth, masks) and D-pad down for the Hover and "
                         "Iron Boots, without pausing. Hold to switch: keep holding and Link switches to the next "
                         "one every second, and a tap puts the gear on or takes it off. Wheel: the game's item wheel "
                         "opens on just that gear, letting go puts your pick on, and a tap toggles the gear when you "
                         "let go, so holding never does; it changes the game's code, so build the game again in "
                         "Longshot after installing. Wheel + tunics on D-pad left: the same, and holding D-pad left "
                         "opens a wheel of your tunics once you have the Goron or Zora Tunic; a tap on D-pad left "
                         "still plays the ocarina, when you let go. With masks shuffled or a mask to start with, "
                         "Off still gets you Hold to switch, since that's how you switch masks: the pause menu only "
                         "ever shows your first one."),
    "remake_native_tracker": ("enhance_map_compass", "Tracker in the Game's Map",
                              {"off": "Off", "on": "On", "compass": "Dungeons need the compass"},
                              "Every check of the seed shows on the game's own maps, the pause map and the minimap, "
                              "as a picture of what it is, made from the game's own models and art (its pot, crate, "
                              "rock or tree, the rupee, a Gold Skulltula token, the song a spot wants...), and goes "
                              "away once you get it. Dungeons need the compass: a "
                              "dungeon's checks only show once you have its compass. Too busy? Longshot's Insert menu "
                              "has a switch for each kind (Gossip Stones, pots, grass, rupees...) in the Mods tab, "
                              "under Rando of Time: turn one on to hide those icons, any time while you play. It "
                              "changes the game's code, so build the game again in Longshot after installing. The "
                              "tracker app still works too."),
    "remake_navi_return": ("blue_fire_arrows", "Return with Navi",
                           {"off": "Off", "dungeons": "Dungeons", "everywhere": "Everywhere"},
                           "Press D-pad right and Navi offers a trip back, like the N64 game's save and quit. "
                           "Dungeons: inside a dungeon, back to its entrance. Everywhere: also home from the "
                           "overworld, Kokiri Forest as a child and the Temple of Time as an adult. Never in a boss "
                           "or miniboss fight or while a minigame timer runs. Navi's area tutorial hints are "
                           "replaced by it; her enemy hints stay."),
    # Other > Item Pool (OoT3D Randomizer's Item Pool,
    # SoH: Traps)
    "remake_avoid_vanilla_spots": ("item_pool_value", "No Item in Its Own Spot", None,
                                   "Off by default, as in OoT Randomizer, whose fill may put an item back in its own "
                                   "spot. Switch it on so that no check keeps its own vanilla item by chance."),
    "remake_vanilla_items": ("item_pool_value", "Items Stay in Their Vanilla Spots", None,
                             "Every item goes back to its own spot (OoT3D Randomizer's Vanilla logic). Needs vanilla "
                             "keys, maps and compasses, vanilla rewards and songs, and \"No item in its own spot\" off."),
    "remake_no_logic_lockout_guard": ("logic_rules", "Ensure No Locked-Out Items", None,
                                      "No Logic only. Once the items are in, anything sitting behind itself under "
                                      "the real logic (the Song of Storms in a Song of Storms grotto, the last "
                                      "Strength upgrade behind the boulder it lifts) swaps with junk at a spot you "
                                      "reach without it. Copies count together, so two Hookshots that each sit "
                                      "behind the other get caught too. If a swap can't fix it, the fill goes again. "
                                      "The seed can still be impossible, it just never hides an item behind itself."),
    "remake_key_item_locations": ("disabled_locations", "Key Item Locations", None,
                                  "Items you need to beat the game only go in the ticked places, and the rest get "
                                  "junk or things you can use but never need. An item no ticked place can hold "
                                  "(Ruto's Letter with only pots ticked) goes in a random chest instead. Greyed-out "
                                  "boxes aren't shuffled with your other settings."),
    "remake_remove_double_defense": ("item_pool_value", "No Double Defense", None,
                                     "Double Defense becomes junk (OoT3D Randomizer)."),
    "remake_trap_weights": ("custom_ice_trap_count", "Trap Kinds", None,
                            "How often each trap kind replaces an ice trap, relative to the others (0: never)."),
    "remake_drop_ice_traps": ("ice_trap_appearance", "Ice Trap Appearance in Objects",
                              {"disguised": "Look like an item (recommended)", "classic": "A keese or a stand-in"},
                              "What an ice trap hidden in a pot, rock or grass looks like."),
    # Cosmetics > General Cosmetics, next to OoTR's controls
    # (D-pad display, first-person camera) and the parity/_show_models.py UI
    "remake_ocarina_controls": ("cosmetics_tab/generalcosmetics_section", "Ocarina Controls",
                                {"normal": "Normal (two-handed)", "classic": "Classic (one-handed)"},
                                "As in the game's Options. Ocarina note items show the button that plays their "
                                "note."),
    "remake_controller": ("cosmetics_tab/generalcosmetics_section", "Controller",
                          {"auto": "Auto (the controller Longshot is using)",
                           "nintendo": "Nintendo (A B X Y, L R)", "xbox": "Xbox (A B X Y, LB RB)",
                           "playstation": "PlayStation (cross circle square triangle, L1 R1)",
                           "steamdeck": "Steam Deck (A B X Y, L1 R1)"},
                          "The button labels Ocarina note items show."),
    # SFX > General (OoTR's randomize_all_sfx; OoT3D
    # Randomizer's Shuffle SFX)
    "remake_shuffle_all_sfx": ("randomize_all_sfx", "Shuffle Every Sound Effect", None,
                               "Every sound effect swaps with another of the same kind that the same actor already "
                               "has: a loop with a loop, a voice with a voice, a short sound with a short one (OoT3D "
                               "Randomizer's Shuffle SFX, categorical), footsteps and Link's voice included. The sound "
                               "settings below still choose their own sounds; music, fanfares and the ocarina keep "
                               "their settings."),
    # Cosmetics > General Cosmetics: the colour mode for the part colours below
    "remake_part_colors": ("randomize_all_cosmetics", "Part Colours",
                           {"picked": "As picked", "random": "Random for every part left alone",
                            "shades": "Shades of one random colour"},
                           "'Random' gives every part still at its default its own random "
                           "colour (the tunics, gauntlets and mirror shield too); 'Shades' picks one random colour "
                           "and gives each of those parts a shade of it. Parts you picked keep their pick."),
    # Cosmetics > Equipment Colors (and the hearts and Navi next to theirs): the part colours
    **{_cosmetics_parts.setting(p["id"]): (
        p["after"], p["label"], None,
        ("'Same as ...': takes its parent's colour. " if p["follow"] else "")
        + ("Her normal glow. Navi Idle's own colour wins when you set it. " if p["fx"] else "")
        + "'Original': the game's own colours. 'Random Choice': a colour from this list. 'Completely Random': any "
          "colour (a settings file can also give #rrggbb).")
       for p in _cosmetics_parts.PARTS},
    # Remake only (see REMAKE_HOME)
    "remake_racing": (REMAKE_HOME, "Racing", None,
                      "Every racer's seed plays the same: options that change how long scenes take (fanfares, song "
                      "playbacks) are locked to the game's own."),
}

# Defaults for remake settings whose plugin has no REMAKE_DEFAULTS entry, meaning what the plugin reads when the
# setting isn't there. I checked shops.py, _dungeons_silver.py, no_vanilla.py, chests.py, hints.py and story.py. The
# app only writes a setting when it differs from its default. "No item in its own spot" is off by default (my call,
# for OoTR parity), and the three that used to follow it stay on by default by themselves.
DEFAULTS = {
    "remake_avoid_vanilla_spots": False,       # off, my call for OoTR parity
    "remake_shop_shields_tunics_after_found": False,
    "remake_shuffle_bowling_bombchus": True,   # on unless remake_avoid_vanilla_spots is set false explicitly
    "remake_split_potion_shops": True,         # on unless remake_avoid_vanilla_spots is set false explicitly
    "remake_silver_rupee_items": True,         # on unless remake_avoid_vanilla_spots is set false explicitly
    "remake_trap_weights": {"ice": 1},
    "remake_extra_hints": [],
    "remake_shuffle_master_sword": False,
    # the object shuffles, parity/drops.py _remake falls back to "off"
    **{f"remake_shuffle_{k}": "off" for k in ("grass", "rocks", "boulders", "trees", "icicles", "red_ice", "misc")},
}

# How the app shows remake settings whose plugin takes values that aren't a fixed list (REMAKE_SETTINGS None). Each
# entry is the schema type with its limits, like OoTR's sliders ("int" with min/max/step), or "choice"/"list" with
# [value, label] choices, where "enemies" means the enemizer's types. A "default" here is the app's, since the app
# only writes a setting when it differs.
TYPES = {}
for _kind in ("shop", "scrub", "merchant", "fairy"):
    for _p in ("fixed", "range_1", "range_2"):
        TYPES[f"remake_{_kind}_price_{_p}"] = {"type": "int", "min": 0, "max": 500, "step": 5}
    for _w in ("none", "child", "adult", "giant"):
        TYPES[f"remake_{_kind}_price_weight_{_w}"] = {"type": "int", "min": 0, "max": 100}
TYPES["remake_gk_durability"] = {"type": "choice", "choices": [
    ["vanilla", "Vanilla (8 hits)"], ["random_risky", "Random, risky (1-128 hits, usually few)"],
    ["random_safe", "Random, safe (10-50 hits)"], ["fixed", "A set number of hits"]]}
TYPES["remake_gk_durability_hits"] = {"type": "int", "min": 1, "max": 999}
TYPES["remake_ganons_soul_count"] = {"type": "int", "min": 0, "max": 100, "default": 0}
for _p in ("bridge", "lacs"):  # OoTR's piece counts go up to 999 too
    TYPES[f"remake_triforce_{_p}_count"] = {"type": "int", "min": 1, "max": 999, "default": 20}
TYPES["remake_enemizer_vanilla"] = {"type": "list", "choices": "enemies"}
TYPES[_pool_key_items.KEY] = {"type": "list", "choices": [[b[0], b[1]] for b in _pool_key_items.BOXES]}
TYPES["remake_enemy_health"] = {"type": "int", "min": 25, "max": 500, "step": 25, "min_label": "Insta-kill"}
TYPES["remake_enemy_damage"] = {"type": "int", "min": 50, "max": 500, "step": 25}
TYPES["remake_enemy_speed"] = {"type": "int", "min": 75, "max": 200, "step": 25}
# a fairy's own offering is her vanilla price, so "vanilla" would be the same choice twice
TYPES["remake_fairy_prices"] = {"type": "choice", "choices": [
    [k, "Their own offering" if k == "ootr" else v] for k, v in PRICE_MODES.items() if k != "vanilla"]}

for _part in _cosmetics_parts.PARTS:  # part colours: Original, follow its parent, random, OoTR's tunic list
    TYPES[_cosmetics_parts.setting(_part["id"])] = {"type": "choice", "choices": _cosmetics_parts.choices(_part)}

# Rows the app greys out while another remake setting has a value, like OoTR's GUI does ("!v" means any value but v).
RULES = {"remake_gk_durability": [{"when": "!fixed", "settings": ["remake_gk_durability_hits"]}],
         # Ganon's Soul as an item to find needs no count (the app shows remake_shuffle_ganons_soul as "item" here)
         "remake_ganons_soul": [{"when": v, "settings": ["remake_ganons_soul_count"]} for v in ("off", "item")],
         "remake_enemizer": [{"when": "off", "settings": ["remake_enemizer_vanilla"]}],
         "remake_honest_npc_rewards": [{"when": "False", "settings": ["remake_npcs_reveal_rewards"]}],
         "remake_links_pocket": [{"when": v, "settings": ["remake_links_pocket_reward"]}
                                 for v in ("advancement", "anything", "nothing")]}
# Rules added to an OoTR setting's own: the lockout guard is greyed out without No Logic, and the Triforce Hunt
# extras while the hunt is off. The app shows the bridge and the Light Arrow Cutscene on pieces as their "triforce"
# choice (remake_triforce_bridge / remake_triforce_lacs, config/setting_aliases.json), the remake's hint mixes as
# hint_dist choices and the remake's shop price modes as special_deal_price_distribution choices
# (tools/release/app_layout.py MERGED).
OOTR_RULES = {"logic_rules": [{"when": "!none", "settings": ["remake_no_logic_lockout_guard"]}],
              "triforce_hunt": [{"when": "False", "settings": [
    "remake_triforce_hunt_ganon", "remake_triforce_bridge_count", "remake_triforce_lacs_count"]}],
              "bridge": [{"when": "!triforce", "settings": ["remake_triforce_bridge_count"]}],
              "lacs_condition": [{"when": "!triforce", "settings": ["remake_triforce_lacs_count"]}],
              "hint_dist": [{"when": "!3ds_playthrough",
                             "settings": ["remake_hint_specificity", "remake_bonus_gossip_hints"]}]}
# Single choices of another setting the app greys out while a setting has a value (a setting left on one goes back to
# its default). The generator still refuses the pair in a settings file (extras_qol.check_settings).
CHOICE_RULES = {"free_bombchu_drops": [{"when": "False", "setting": "remake_bombchu_bowling",
                                       "choices": ["bombchu_bag"]}],
                "triforce_hunt": [{"when": "False", "setting": s, "choices": ["triforce"]}
                                  for s in ("bridge", "lacs_condition")]}
for _box, (_by, _vals) in _pool_key_items.UNSHUFFLED.items():  # Key Item Locations boxes with nothing shuffled
    for _v in _vals:
        CHOICE_RULES.setdefault(_by, []).append({"when": str(_v), "setting": _pool_key_items.KEY, "choices": [_box]})
for _kind in ("shop", "scrub", "merchant", "fairy"):
    _k = f"remake_{_kind}_price"
    # the app shows the shop modes as choices of OoTR's special_deal_price_distribution, where "ootr" is any of
    # OoTR's own three
    _own = ("vanilla", "betavariate", "uniform") if _kind == "shop" else ("ootr",)
    (OOTR_RULES if _kind == "shop" else RULES)["special_deal_price_distribution" if _kind == "shop" else f"{_k}s"] = (
        [{"when": "!fixed", "settings": [f"{_k}_fixed"]},
         {"when": "!range", "settings": [f"{_k}_range_1", f"{_k}_range_2"]},
         {"when": "!wallet", "settings": [f"{_k}_weight_{w}" for w in ("none", "child", "adult", "giant")]}]
        + [{"when": v, "settings": [f"{_k}s_affordable"]} for v in _own + ("fixed", "affordable")])
# OoTR's lowest and highest shop price only go with its own Weighted and Uniform
OOTR_RULES["special_deal_price_distribution"] += [
    {"when": v, "settings": ["special_deal_price_min", "special_deal_price_max"]}
    for v in ("cheap_balanced", "balanced", "fixed", "range", "wallet", "affordable", "child_wallet", "adult_wallet",
              "giant_wallet")]


# Pairs the generator turns down (the plugins' check_settings), greyed out so the app never writes one. Whichever
# does nothing under the other is the one that greys out. A rule's "and" lists other settings that have to have their
# value too ([setting, value], "!v" works there as well). On a list setting the value is one of its choices being
# ticked. A greyed-out row doesn't grey out its own rows, so a rule that greys a row with rows under it names them
# too. In CHOICE_RULES, "keep" names the choices that stay (the export turns the rest into "choices").
def _price_rows(kind):
    k = f"remake_{kind}_price"
    return [f"{k}s", f"{k}_fixed", f"{k}_range_1", f"{k}_range_2", f"{k}s_affordable"] + [
        f"{k}_weight_{w}" for w in ("none", "child", "adult", "giant")]


def _add(table, name, *rules):
    table.setdefault(name, []).extend(rules)


# only shopsanity puts items in the shops (none on the special deal shelves with 0), and only Expensive Merchants or
# Magic Beans in a merchant's hands
_add(OOTR_RULES, "shopsanity", *[{"when": v, "settings": _price_rows("shop")[1:]} for v in ("off", "0")])
_add(OOTR_RULES, "shuffle_expensive_merchants",
     {"when": "False", "and": [["shuffle_beans", "False"]], "settings": _price_rows("merchant")})
_add(OOTR_RULES, "shuffle_loach_reward", {"when": "off", "settings": ["remake_loach_hint"]})
_add(OOTR_RULES, "shuffle_song_items", {"when": "!song", "settings": ["remake_vanilla_songs"]})
# the Playthrough hint mix follows the logic's playthrough, which No Logic doesn't have
_add(CHOICE_RULES, "logic_rules", {"when": "none", "setting": "hint_dist", "choices": ["3ds_playthrough"]})
# Options that only do something under another setting's value, so the app only shows them then
_add(OOTR_RULES, "shuffle_freestanding_items", {"when": "off", "settings": [
    "remake_vanilla_freestanding_rupees", "remake_vanilla_freestanding_hearts"]})  # extras_pool._freestanding
_add(OOTR_RULES, "shuffle_empty_pots", {"when": "False", "and": [["shuffle_empty_crates", "False"]],
                                        "settings": ["remake_empty_object_contents"]})  # drops: OoTR's "Nothing"
_add(OOTR_RULES, "shopsanity", {"when": "off", "settings": ["remake_split_potion_shops"]})  # shops: the two lists
_add(OOTR_RULES, "shuffle_expensive_merchants", {"when": "False", "settings": ["remake_early_grannys_shop"]})
_add(OOTR_RULES, "adult_trade_shuffle", {"when": "True", "settings": ["remake_early_grannys_shop"]})  # granny_on
_add(RULES, "remake_fishsanity", *[{"when": v, "settings": ["remake_fishsanity_pond_count",
                                                            "remake_fishsanity_age_split"]}
                                   for v in ("off", "overworld")])  # extras_npcs: the pond's fish

# Settings you're allowed to pick, but should hear about first. A seed that's still beatable if you play it right gets
# one of these, never a grey-out. The app asks before it makes a seed with all of a warning's "when" pairs ([setting,
# value], like a rule's "and") and, if it has "any", at least one of those ([setting, value, name]). The names of the
# "any" ones that hold go where the text says {any}.
WARNINGS = [
    {"when": [["remake_lose_heart_on_death", "True"]],
     "any": [["bridge", "hearts", "the Rainbow Bridge"], ["shuffle_ganon_bosskey", "hearts", "Ganon's Boss Key"],
             ["lacs_condition", "hearts", "the Light Arrow Cutscene"], ["remake_ganons_soul", "hearts", "Ganon's Soul"]],
     "heading": "This seed could end up unbeatable",
     "text": "Lose a Heart on Death is on, and you need hearts for {any}. Every Try Again after a game over takes a "
             "heart container away for good, so if you die too much you might not have enough hearts left, and then "
             "you can't finish the seed.",
     "ok": "Make it anyway"},
]
# the Deku Tree's mouth only opens in the child's first visit
_add(CHOICE_RULES, "shuffle_dungeon_entrances", {"when": "!off", "setting": "open_forest", "choices": ["fast"]})
_add(RULES, "remake_shuffle_master_sword", {"when": "False", "settings": ["remake_progressive_swords"]})
_add(RULES, "remake_progressive_swords", {"when": "True", "settings": ["remake_progressive_goron_sword"]})
_add(RULES, "remake_shuffle_child_wallet", {"when": "True", "settings": ["start_with_rupees"]})
for _bag in ("remake_shuffle_deku_stick_bag", "remake_shuffle_deku_nut_bag"):
    _add(RULES, _bag, {"when": "True", "settings": ["start_with_consumables"]})
_add(RULES, "remake_shuffle_stone_fairies", {"when": "True", "settings": ["remake_no_gossip_fairies"]})
# Talon awake from the start skips Malon's castle egg, so a shuffled egg or chicken would never show up
_add(OOTR_RULES, "shuffle_child_trade",
     *[{"when": t, "settings": ["remake_skip_talon"]} for t in ("Weird Egg", "Chicken")])
_add(RULES, "remake_shuffle_enemy_souls", {"when": "regional", "settings": ["remake_shuffle_boss_souls"]})
# Vanilla items keeps the dungeon items, rewards and songs where OoT3DR's Vanilla logic does
_add(RULES, "remake_vanilla_items", {"when": "True", "settings": ["remake_avoid_vanilla_spots"]})
for _name, _ok in extras_pool.VANILLA_ITEM_SETTINGS.items():
    _add(CHOICE_RULES, "remake_vanilla_items", {"when": "True", "setting": _name, "keep": list(_ok)})
# Triforce Hunt makes Ganon's Boss Key the hunt's, which Vanilla items doesn't keep
_add(OOTR_RULES, "triforce_hunt", {"when": "True", "settings": ["remake_vanilla_items"]})
# Link's Pocket: OoTR keeps a reward at Rauru while the rewards stay at the bosses, and otherwise his item is the
# pocket's. A reward kind only means something while he gives a reward.
_add(OOTR_RULES, "shuffle_dungeon_rewards",
     *[{"when": v, "settings": ["remake_links_pocket_reward"]} for v in ("dungeon", "regional", "any_dungeon")])
_add(RULES, "remake_links_pocket", {"when": "ootr", "settings": ["remake_links_pocket_reward"], "and": [
    ["shuffle_dungeon_rewards", "!vanilla"], ["shuffle_dungeon_rewards", "!reward"]]})
for _v in ("vanilla", "reward"):
    _add(CHOICE_RULES, "shuffle_dungeon_rewards",
         {"when": _v, "setting": "remake_links_pocket", "choices": ["advancement", "anything", "nothing"]})
for _v in ("dungeon", "regional", "any_dungeon"):  # they keep the rewards in dungeons or their regions
    _add(CHOICE_RULES, "shuffle_dungeon_rewards", {"when": _v, "setting": "remake_links_pocket", "choices": ["reward"]})
_add(CHOICE_RULES, "shuffle_dungeon_rewards",  # vanilla rewards: Rauru's is the Light Medallion
     {"when": "vanilla", "setting": "remake_links_pocket_reward", "choices": ["stone"]})

# remake_trap_weights is the chests plugin's {kind: weight} table, and the app shows it as one number per trap kind.
# The app writes remake_trap_weight_<kind> and config/setting_aliases.json folds those back into the table. The whole
# table still works in a settings file.
# They sit under OoTR's "Ice Traps", so they're named as weights to keep the two from reading alike.
TRAP_KIND_LABELS = {"ice": "Ice Trap Weight", "shock": "Shock Trap Weight", "fire": "Fire Trap Weight",
                    "rupee": "Rupee Trap Weight"}
TRAP_KIND_TIPS = {k: f"How often a trap is {'an' if k == 'ice' else 'a'} {k} trap, against the other kinds' numbers "
                     f"(0: never{', unless they are all 0' if k == 'ice' else ''})." for k in TRAP_KIND_LABELS}

