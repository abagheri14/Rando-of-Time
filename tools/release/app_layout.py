"""How the randomizer app lays out its settings: the tabs, their sections, the order of the rows and the one-line
summary under each name. export_schema.py builds every setting first (OoTR's and the remake's, with their values and
rules), then apply() puts each one where it goes here.

- TABS: every setting the app shows, once. The export stops if a setting is left out or named twice, so a new
  setting always gets a home.
- HIDDEN: settings that change nothing in the remake. A settings file can still have them.
- MERGED: one row for what used to be two. The extra choices come from config/setting_aliases.json's "on_values"
  (the generator turns them into the remake setting they stand for), and the remake setting behind them leaves the
  app. tools/release/resolve_settings.py folds it back when a settings file is loaded.
- LABELS, CHOICE_LABELS, TOOLTIPS, SUMMARIES: plainer words where OoTR's or ours weren't clear.
"""
import re
import sys

# (tab id, tab name, what it's for, [(section id, section name, [settings in order])])
TABS = [
    ("main_tab", "Main Rules", "The big picture: the logic, what's open from the start, what Ganon's Castle asks for "
                               "and how the world is laid out.", [
        ("logic_section", "Logic", ["logic_rules", "remake_no_logic_lockout_guard", "reachable_locations"]),
        ("open_section", "Open", [
            "open_forest", "open_kakariko", "open_door_of_time", "zora_fountain", "remake_sleeping_waterfall",
            "remake_jabu_mouth", "gerudo_fortress", "remake_gerudo_bridge_open", "remake_bombchu_shop_open",
            "remake_bombchu_bowling"]),
        ("ganon_section", "Ganon's Castle", [
            "bridge", "bridge_stones", "bridge_medallions", "bridge_rewards", "bridge_tokens", "bridge_hearts",
            "remake_triforce_bridge_count", "trials_random", "trials", "remake_medallion_trials",
            "shuffle_ganon_bosskey", "ganon_bosskey_stones", "ganon_bosskey_medallions", "ganon_bosskey_rewards",
            "ganon_bosskey_tokens", "ganon_bosskey_hearts", "lacs_condition", "lacs_stones", "lacs_medallions",
            "lacs_rewards", "lacs_tokens", "lacs_hearts", "remake_triforce_lacs_count", "remake_ganons_soul",
            "remake_ganons_soul_count"]),
        ("triforce_section", "Triforce Hunt", [
            "triforce_hunt", "triforce_count_per_world", "triforce_goal_per_world", "remake_triforce_hunt_ganon"]),
        ("world_section", "World", [
            "shuffle_dungeon_entrances", "shuffle_overworld_entrances", "shuffle_gerudo_valley_river_exit",
            "owl_drops", "remake_kakariko_owl", "warp_songs", "spawn_positions", "remake_enemizer",
            "remake_enemizer_vanilla"]),
    ]),
    ("shuffle_tab", "Shuffle", "Which places hold shuffled items (songs, gear, shops, people, Gold Skulltulas, pots, "
                               "grass, fairies, fish) and what goes in the item pool.", [
        ("songs_gear_section", "Songs and Gear", [
            "shuffle_song_items", "remake_vanilla_songs", "shuffle_kokiri_sword", "remake_shuffle_master_sword",
            "remake_progressive_swords", "remake_progressive_goron_sword", "shuffle_ocarinas", "shuffle_gerudo_card",
            "remake_shuffle_deku_stick_bag", "remake_shuffle_deku_nut_bag", "remake_shuffle_child_wallet",
            "remake_ammo_without_container", "shuffle_beans", "remake_shuffle_bean_souls"]),
        ("shops_section", "Shops and Scrubs", [
            "shopsanity", "special_deal_price_distribution", "special_deal_price_min", "special_deal_price_max",
            "remake_shop_price_fixed", "remake_shop_price_range_1", "remake_shop_price_range_2",
            "remake_shop_price_weight_none", "remake_shop_price_weight_child", "remake_shop_price_weight_adult",
            "remake_shop_price_weight_giant", "remake_shop_prices_affordable",
            "remake_shop_shields_tunics_after_found", "remake_split_potion_shops", "shuffle_scrubs",
            "remake_scrub_prices", "remake_scrub_price_fixed", "remake_scrub_price_range_1",
            "remake_scrub_price_range_2", "remake_scrub_price_weight_none", "remake_scrub_price_weight_child",
            "remake_scrub_price_weight_adult", "remake_scrub_price_weight_giant", "remake_scrub_prices_affordable"]),
        ("people_section", "People, Trades and Merchants", [
            "shuffle_child_trade", "adult_trade_shuffle", "adult_trade_start", "shuffle_expensive_merchants",
            "remake_merchant_prices", "remake_merchant_price_fixed", "remake_merchant_price_range_1",
            "remake_merchant_price_range_2", "remake_merchant_price_weight_none",
            "remake_merchant_price_weight_child", "remake_merchant_price_weight_adult",
            "remake_merchant_price_weight_giant", "remake_merchant_prices_affordable", "remake_early_grannys_shop",
            "remake_fairy_prices", "remake_fairy_price_fixed", "remake_fairy_price_range_1",
            "remake_fairy_price_range_2", "remake_fairy_price_weight_none", "remake_fairy_price_weight_child",
            "remake_fairy_price_weight_adult", "remake_fairy_price_weight_giant", "remake_fairy_prices_affordable",
            "remake_shuffle_beggar", "remake_shuffle_potion_shop", "shuffle_frog_song_rupees",
            "remake_shuffle_bowling_bombchus", "remake_shuffle_big_poes", "remake_shuffle_fire_gorons",
            "shuffle_cows"]),
        ("skulltula_section", "Gold Skulltulas", ["tokensanity", "remake_gs_positions", "shuffle_100_skulltula_rupee"]),
        ("freestanding_section", "Rupees, Hearts, Pots and Crates", [
            "shuffle_freestanding_items", "remake_vanilla_freestanding_rupees", "remake_vanilla_freestanding_hearts",
            "remake_touch_pickups", "remake_freestanding_keys", "remake_gc_pot_prize", "remake_zd_grotto_rupees",
            "shuffle_pots", "shuffle_empty_pots", "shuffle_crates", "shuffle_empty_crates",
            "remake_reset_group_objects", "remake_empty_object_contents", "shuffle_beehives"]),
        ("objects_section", "Grass, Rocks and More", [
            "remake_shuffle_grass", "remake_shuffle_rocks", "remake_shuffle_boulders", "remake_shuffle_bushes",
            "remake_shuffle_trees", "remake_shuffle_icicles", "remake_shuffle_red_ice", "remake_shuffle_misc",
            "remake_shuffle_signs", "remake_drop_contents"]),
        ("fairies_section", "Fairies", [
            "remake_shuffle_stone_fairies", "remake_shuffle_fountain_fairies", "remake_shuffle_bean_fairies",
            "remake_shuffle_song_fairies", "remake_shuffle_butterfly_fairies"]),
        ("fishing_section", "Fishing", [
            "remake_fishsanity", "remake_fishsanity_pond_count", "remake_fishsanity_age_split",
            "shuffle_loach_reward", "remake_loach_hint", "remake_shuffle_fishing_pole",
            "remake_shuffle_fishermans_hat", "remake_fishing_any_fish"]),
        ("souls_section", "Souls", ["remake_shuffle_boss_souls", "remake_shuffle_enemy_souls"]),
        ("item_pool_section", "Item Pool", [
            "item_pool_value", "one_item_per_dungeon", "remake_avoid_vanilla_spots", "remake_vanilla_items",
            "remake_remove_double_defense"]),
        ("traps_section", "Traps", [
            "junk_ice_traps", "custom_ice_trap_percent", "custom_ice_trap_count", "remake_trap_weight_ice",
            "remake_trap_weight_shock", "remake_trap_weight_fire", "remake_trap_weight_rupee",
            "ice_trap_appearance", "remake_drop_ice_traps"]),
    ]),
    ("dungeon_tab", "Dungeon Items", "Where the Spiritual Stones and Medallions, maps, compasses, keys and silver "
                                     "rupees can be.", [
        ("rewards_section", "Stones and Medallions", [
            "shuffle_dungeon_rewards", "remake_links_pocket", "remake_links_pocket_reward"]),
        ("maps_section", "Maps and Compasses", ["shuffle_map", "shuffle_compass", "remake_native_tracker"]),
        ("keys_section", "Keys", [
            "shuffle_smallkeys", "shuffle_hideoutkeys", "shuffle_tcgkeys", "key_rings_choice", "key_rings",
            "keyring_give_bk", "remake_skeleton_key", "shuffle_bosskeys"]),
        ("silver_section", "Silver Rupees", [
            "shuffle_silver_rupees", "silver_rupee_pouches_choice", "silver_rupee_pouches",
            "remake_silver_rupee_items"]),
    ]),
    ("detailed_tab", "Logic", "Spots to leave out, where the items you need may go, and the tricks and glitches the "
                              "logic may expect.", [
        ("disabled_locations_section", "Spots", ["disabled_locations", "remake_key_item_locations"]),
        ("logic_details_section", "Logic Details", [
            "logic_no_night_tokens_without_suns_song", "remake_strict_object_logic"]),
        ("allowed_tricks_section", "Tricks", ["allowed_tricks"]),
        ("remake_glitches_section", "Glitches", [
            "logic_remake_glitch_jsc", "logic_remake_glitch_actor_jump", "logic_remake_glitch_bomb_pose_clip",
            "logic_remake_glitch_child_shadow", "logic_remake_glitch_adult_deku_tree", "logic_remake_glitch_gf_skip",
            "logic_remake_glitch_infinite_hover", "logic_remake_glitch_collapse_hookshot",
            "logic_remake_glitch_kz_stick_lift", "logic_remake_glitch_dc_skip"]),
    ]),
    ("starting_tab", "Starting Inventory", "What Link starts the game with.", [
        ("starting_equipment_section", "Equipment", ["starting_equipment"]),
        ("starting_items_section", "Items", ["starting_inventory"]),
        ("starting_songs_section", "Songs", ["starting_songs"]),
        ("starting_other_section", "More", [
            "starting_hearts", "start_with_consumables", "start_with_rupees", "remake_start_reward",
            "add_random_starting_items", "random_starting_items_exclude", "random_starting_items_count",
            "starting_items"]),
    ]),
    ("other_tab", "Gameplay", "Timesavers, quality of life, item changes, hints and how items look.", [
        ("cutscenes_section", "Cutscenes", [
            "remake_skip_intro", "remake_skip_movies", "remake_skip_story", "remake_skip_area_intros",
            "remake_fast_song_lessons", "remake_skip_song_replays", "remake_skip_pickup_text", "fast_chests",
            "skip_reward_from_rauru", "no_guard_stealth", "no_escape_sequence", "remake_skip_four_poes",
            "remake_skip_lake_owl", "useful_cutscenes"]),
        ("minigames_section", "Side Quests and Minigames", [
            "no_epona_race", "remake_skip_talon", "skip_some_minigame_phases", "remake_faster_skull_kid",
            "complete_mask_quest", "chicken_count_random", "chicken_count", "big_poe_count_random", "big_poe_count",
            "remake_frog_song_timer", "tcg_requires_lens"]),
        ("world_changes_section", "World Changes", [
            "remake_early_beds", "remake_faster_blocks", "scarecrow_behavior", "plant_beans",
            "easier_fire_arrow_entry", "fae_torch_count", "ruto_already_f1_jabu", "fast_shadow_boat",
            "remake_king_zora_speed", "remake_deku_bridge_safe", "gold_skulls_ignore_daytime", "starting_tod"]),
        ("qol_section", "Quality of Life", [
            "remake_dpad_gear", "remake_navi_return", "auto_equip_masks", "fast_bunny_hood", "remake_unequip_gear",
            "remake_keys_page", "remake_goal_messages", "remake_no_objective_card", "remake_no_low_health_warnings",
            "fix_broken_drops"]),
        ("item_changes_section", "Item Changes", [
            "free_bombchu_drops", "remake_full_wallets", "blue_fire_arrows", "remake_sunlight_arrows",
            "remake_slingshot_beehives", "remake_gk_durability", "remake_gk_durability_hits", "ocarina_songs"]),
        ("hints_section", "Hints", [
            "hints", "hint_dist", "remake_hint_specificity", "remake_bonus_gossip_hints", "clearer_hints",
            "misc_hints", "remake_extra_hints", "remake_scrub_text_hint", "remake_honest_npc_rewards",
            "remake_npcs_reveal_rewards", "text_shuffle"]),
        ("looks_section", "How Items Look", [
            "correct_chest_appearances", "chest_textures_specific", "minor_items_as_major_chest", "invisible_chests",
            "correct_potcrate_appearances", "potcrate_textures_specific", "key_appearance_match_dungeon",
            "remake_item_looks"]),
        ("seed_section", "Seed and Spoiler Log", [
            "create_spoiler", "show_seed_info", "user_message", "password_lock", "remake_racing",
            "plandomized_locations"]),
    ]),
    ("difficulty_tab", "Difficulty", "Harder (or easier) fights, tougher rules and a bit of chaos.", [
        ("damage_section", "Damage and Health", [
            "damage_multiplier", "deadly_bonks", "no_collectible_hearts", "remake_lose_heart_on_death",
            "remake_no_gossip_fairies", "remake_no_bottles_in_combat", "remake_no_dupe_bottles",
            "remake_limited_ammo"]),
        ("enemies_section", "Enemies", [
            "remake_enemy_health", "remake_enemy_damage", "remake_enemy_speed", "remake_enemies_respawn",
            "remake_enemy_regen", "remake_fairy_helps_enemies", "remake_more_enemies", "remake_mega_like_likes",
            "remake_one_hit_bosses"]),
        ("challenge_section", "Challenges", [
            "remake_no_z_targeting", "remake_shorter_timers", "remake_unbreakable_bowling_grass",
            "remake_harder_talon_cuccos"]),
        ("chaos_section", "Chaos", [
            "remake_cucco_revenge", "remake_zora_ambush", "remake_fireball_storms", "remake_special_encounters",
            "remake_fake_pots", "remake_spawn_combo"]),
    ]),
]
KEEP_TABS = ("cosmetics_tab", "sfx_tab")  # laid out the way OoTR has them (the apworld skips them by these ids)
TAB_BLURBS = {"cosmetics_tab": "Colours and looks (no effect on the seed's items).",
              "sfx_tab": "Music and sound effects (no effect on the seed's items)."}

# Settings that change nothing in the remake, so the app doesn't show them
HIDDEN = {
    "shuffle_wonderitems": "the remake has no wonderitems",
    "remake_wonderitems_area": "the remake has no wonderitems",
}
# the choices they rule out elsewhere for good (apply() checks this against their rules)
HIDDEN_CHOICES = {"remake_key_item_locations": ["wonderitems"]}

# Rows that take the choices of a remake setting: {row: [its choices in order]}. A choice that isn't the row's own
# comes from config/setting_aliases.json's on_values for the row.
MERGED = {
    "bridge": ["open", "vanilla", "stones", "medallions", "dungeons", "tokens", "hearts", "triforce", "random"],
    "lacs_condition": ["vanilla", "stones", "medallions", "dungeons", "tokens", "hearts", "triforce"],
    "remake_ganons_soul": ["off", "item", "stones", "medallions", "dungeons", "tokens", "hearts"],
    "damage_multiplier": ["god", "half", "normal", "double", "quadruple", "x8", "x16", "ohko"],
    "hint_dist": None,  # OoTR's own, then the remake's mixes
    "special_deal_price_distribution": ["vanilla", "betavariate", "uniform", "cheap_balanced", "balanced", "fixed",
                                        "range", "wallet", "affordable", "child_wallet", "adult_wallet",
                                        "giant_wallet"],
}
# Merged choices that do exactly what one of the row's own choices does. Settings files and Archipelago YAMLs can
# still use them (the apworld takes them as aliases), but the app shows the row's own. {row: {value: its equal}}
SAME_CHOICES = {"hint_dist": {"soh_useless": "useless", "3ds_useless": "useless", "3ds_balanced": "balanced"}}

LABELS = {
    "bridge": "Rainbow Bridge",
    "trials": "Ganon's Trials",
    "shuffle_ganon_bosskey": "Ganon's Boss Key",
    "triforce_count_per_world": "Triforce Pieces in the World",
    "triforce_goal_per_world": "Triforce Pieces Needed",
    "remake_triforce_hunt_ganon": "Also Beat Ganon",
    "remake_triforce_bridge_count": "Triforce Pieces Required for Bridge",
    "remake_triforce_lacs_count": "Triforce Pieces Required for the Light Arrow Cutscene",
    "remake_ganons_soul_count": "Ganon's Soul: How Many",
    "bridge_tokens": "Gold Skulltula Tokens Required for Bridge",
    "special_deal_price_distribution": "Shop Prices",
    "special_deal_price_min": "Shop Prices: Lowest",
    "special_deal_price_max": "Shop Prices: Highest",
    "shuffle_scrubs": "Shuffle Scrubs",
    "shuffle_child_trade": "Shuffle Child Trade Items",
    "adult_trade_start": "Shuffle Adult Trade Items",
    "adult_trade_shuffle": "Shuffle Every Ticked Adult Trade Item",
    "key_rings_choice": "Key Rings",
    "key_rings": "Dungeons with Key Rings",
    "silver_rupee_pouches_choice": "Silver Rupee Pouches",
    "silver_rupee_pouches": "Puzzles with Pouches",
    "disabled_locations": "Spots That Only Hold Junk",
    "allowed_tricks": "Tricks",
    "auto_equip_masks": "Masks Stay On",
    "useful_cutscenes": "Keep Glitch-Useful Cutscenes",
    "misc_hints": "Other Hints",
    "remake_extra_hints": "People Who Name Their Reward",
    "starting_items": "Other Starting Items",
    "user_message": "Your Own Message",
    "hints": "Gossip Stones",
    "hint_dist": "Hint Distribution",
}
CHOICE_LABELS = {
    "bridge": {"triforce": "Triforce Pieces"},
    "lacs_condition": {"triforce": "Triforce Pieces"},
    "remake_ganons_soul": {"item": "An item to find"},
    "damage_multiplier": {"god": "None (God Mode)", "x8": "x8", "x16": "x16", "ohko": "One-Hit KO"},
    "special_deal_price_distribution": {"betavariate": "Weighted, Lowest to Highest",
                                        "uniform": "Even, Lowest to Highest (steps of 5)"},
}
TOOLTIPS = {  # added to the end of the tooltip ("+") or in its place
    "bridge": "+ 'Triforce Pieces': once you have a set number of Triforce Pieces (Triforce Hunt only).",
    "lacs_condition": "+ Triforce Pieces: once you have a set number of Triforce Pieces (Triforce Hunt only). Ganon's "
                      "Boss Key still comes with the hunt's goal then.",
    "remake_ganons_soul": "The door to Ganondorf at the top of Ganon's Tower only opens once you have Ganon's Soul. An "
                          "item to find: Ganon's Soul is somewhere in the world, like any other item. The others: "
                          "you get it once you hold enough Spiritual Stones, Medallions, dungeon rewards, Gold "
                          "Skulltula Tokens or hearts (the number below; 0 means all of that kind).",
    "damage_multiplier": "How much damage you take. The logic treats x8 and x16 like One-Hit KO. None (God Mode): nothing that hurts Link takes a "
                         "heart and hits don't knock him back, though wind still pushes him and falling into a pit or "
                         "lava still costs a heart. Logic stays as it is.",
    "hint_dist": "+ Balanced, Strong and Very Strong, No Entrance Hints: never hint where an entrance leads. "
                 "The two Strong ones without entrance hints also give more hints about items, songs and areas, "
                 "and so does Strong, More Item Hints. Very Strong, Fewer Song Hints: a little less "
                 "about songs and areas. Playthrough: every item on the way to the end gets one hint, on a "
                 "stone you can reach without it, and every other stone is junk. It has two more options below.",
    "special_deal_price_distribution": "What the shuffled items on shop shelves cost. Vanilla: the price of the item "
                                       "that's there in the original game. Weighted: mostly around the middle of "
                                       "Lowest to Highest, rarely very cheap or very dear. Even: any price from "
                                       "Lowest to Highest, in steps of 5. Cheap (0-95) and Balanced (0-295) favour "
                                       "cheap prices, Fixed is one price, Range is any price between two, By wallet "
                                       "weights draws how often a price needs no wallet, the child's, the adult's "
                                       "or the giant's, and Up to 99/200/500 stay under that. Every price is 0-500.",
}
# The line under a setting's name. Without one here it's the tooltip's first sentence, minus any note in brackets
# about where a setting comes from.
SUMMARIES = {
    "remake_no_logic_lockout_guard": "With No Logic, never hides an item behind itself.",
    "reachable_locations": "Which spots the logic makes sure you can reach: all, what the goals need, or just "
                           "enough to win.",
    "open_forest": "Whether the Kokiri block the way to the Deku Tree and out of the forest.",
    "open_kakariko": "Whether a child needs Zelda's Letter to get through Kakariko's gate to Death Mountain.",
    "open_door_of_time": "What opens the Door of Time.",
    "zora_fountain": "Whether King Zora is in the way of Zora's Fountain.",
    "remake_sleeping_waterfall": "Whether the waterfall to Zora's Domain needs Zelda's Lullaby.",
    "remake_jabu_mouth": "Whether Jabu-Jabu wants a fish before he lets you in.",
    "gerudo_fortress": "How many carpenters you have to free in Gerudo's Fortress.",
    "bridge": "What the Rainbow Bridge to Ganon's Castle needs.",
    "trials_random": "A random number of Ganon's Trials instead of a set one.",
    "trials": "How many of Ganon's six trials you have to clear (the rest are done for you).",
    "shuffle_ganon_bosskey": "Where Ganon's Boss Key is, or what gets it for you.",
    "lacs_condition": "When Zelda shows up in the Temple of Time with the Light Arrows.",
    "remake_ganons_soul": "What opens the door to Ganondorf at the top of the tower.",
    "remake_ganons_soul_count": "How many it takes (0: all of that kind).",
    "triforce_hunt": "Find Triforce Pieces around the world to win.",
    "triforce_count_per_world": "How many Triforce Pieces are out there.",
    "triforce_goal_per_world": "How many of them you need.",
    "plandomized_locations": "Put items of your choice in spots of your choice.",
    "shuffle_song_items": "Where songs can be: on the song spots, in dungeons, or anywhere.",
    "shopsanity": "Shop shelves sell shuffled items.",
    "special_deal_price_distribution": "What the shuffled items on shop shelves cost.",
    "special_deal_price_min": "The cheapest a shuffled shop item can be.",
    "special_deal_price_max": "The dearest a shuffled shop item can be.",
    "tokensanity": "Gold Skulltulas give shuffled items instead of tokens.",
    "shuffle_scrubs": "Business Scrubs sell shuffled items, and what they ask for them.",
    "shuffle_child_trade": "Which of the child's trade items (Weird Egg, Zelda's Letter, the masks) are shuffled.",
    "adult_trade_shuffle": "Shuffle every adult trade item you tick, not just one of them.",
    "adult_trade_start": "Which adult trade items (Pocket Egg to Claim Check) are shuffled.",
    "shuffle_freestanding_items": "Rupees and recovery hearts lying around hold shuffled items.",
    "shuffle_pots": "Pots hold shuffled items.",
    "shuffle_empty_pots": "Pots that are empty in the original game hold items too.",
    "shuffle_crates": "Crates hold shuffled items.",
    "shuffle_empty_crates": "Crates that are empty in the original game hold items too.",
    "remake_empty_object_contents": "What a shuffled pot or crate gives when it's left empty.",
    "shuffle_cows": "Playing Epona's Song to a cow gives a shuffled item.",
    "shuffle_beehives": "Beehives hold shuffled items.",
    "remake_drop_contents": "What a shuffled pot, crate, rock, grass tuft or other object can hold.",
    "remake_shuffle_stone_fairies": "Playing a song at a Gossip Stone gives an item along with its fairy.",
    "remake_shuffle_fountain_fairies": "The fairy fountains, fairy grottos and the Graveyard's fairy grave give "
                                       "items.",
    "shuffle_kokiri_sword": "The Kokiri Sword is somewhere in the world, not in its chest.",
    "remake_progressive_swords": "Swords come in order: Kokiri Sword, Master Sword, Giant's Knife, Biggoron Sword.",
    "remake_progressive_goron_sword": "The Giant's Knife always comes before the Biggoron Sword.",
    "shuffle_ocarinas": "The Fairy Ocarina and the Ocarina of Time are shuffled.",
    "shuffle_gerudo_card": "The Gerudo Membership Card is shuffled.",
    "shuffle_beans": "The Magic Beans are shuffled, and the bean seller sells a shuffled item.",
    "shuffle_expensive_merchants": "Medigoron, Granny's shop and the Wasteland carpet seller sell shuffled items.",
    "remake_early_grannys_shop": "Granny's item is in logic from the start, no Odd Mushroom needed.",
    "shuffle_frog_song_rupees": "The frogs' song rewards in Zora's River are shuffled.",
    "shuffle_100_skulltula_rupee": "The 100-token reward at the Skulltula House is shuffled.",
    "shuffle_loach_reward": "Catching the Hyrule Loach at the fishing pond gives a shuffled item.",
    "shuffle_dungeon_rewards": "Where the Spiritual Stones and Medallions can be.",
    "shuffle_map": "Where the dungeon maps can be.",
    "shuffle_compass": "Where the compasses can be.",
    "shuffle_smallkeys": "Where the dungeons' small keys can be.",
    "shuffle_hideoutkeys": "Where the Thieves' Hideout keys can be.",
    "shuffle_tcgkeys": "Where the Treasure Chest Game keys can be.",
    "key_rings_choice": "A dungeon's small keys come all at once, on one ring.",
    "key_rings": "Which dungeons get a key ring.",
    "shuffle_bosskeys": "Where the boss keys can be.",
    "shuffle_silver_rupees": "Where the silver rupees can be.",
    "silver_rupee_pouches_choice": "A puzzle's silver rupees come all at once, in a pouch.",
    "silver_rupee_pouches": "Which puzzles get a pouch.",
    "remake_native_tracker": "Your checks show on the game's own maps, and go away once you get them.",
    "logic_no_night_tokens_without_suns_song": "Night-only Gold Skulltulas expect you to have the Sun's Song.",
    "remake_strict_object_logic": "Shuffled objects wait for their area's other spots before they hold anything "
                                  "you need. You don't need this.",
    "disabled_locations": "Spots that never hold anything you need to win, only junk.",
    "allowed_tricks": "Tricks the logic may expect you to do. A seed never needs one you leave off.",
    "random_starting_items_exclude": "Kinds of items the random starting items leave out.",
    "random_starting_items_count": "How many random items you start with.",
    "skip_reward_from_rauru": "Start with Rauru's reward instead of getting it beyond the Door of Time.",
    "no_escape_sequence": "Skip the tower collapse between Ganondorf and Ganon.",
    "skip_some_minigame_phases": "Dampé's race and horseback archery give every prize on the first go.",
    "complete_mask_quest": "Every mask can be borrowed as soon as the Happy Mask Shop opens.",
    "useful_cutscenes": "Keeps two cutscenes some glitches use: the Forest Temple's Poes and Darunia in the Fire "
                        "Temple.",
    "scarecrow_behavior": "How you get Pierre the scarecrow to show up.",
    "auto_equip_masks": "A mask stays on through loading zones and reloads.",
    "plant_beans": "All ten bean plants start planted, so they're there as an adult.",
    "easier_fire_arrow_entry": "Fire Arrows can open the Shadow Temple with fewer torches lit.",
    "fae_torch_count": "How many torches open the Shadow Temple.",
    "ruto_already_f1_jabu": "Ruto starts on the top floor of Jabu-Jabu's Belly.",
    "remake_king_zora_speed": "King Zora moves out of the way quickly.",
    "clearer_hints": "Gossip Stone hints say things plainly instead of in riddles.",
    "hints": "Whether Gossip Stones give hints, and what you need to hear them.",
    "hint_dist": "What kinds of hints the Gossip Stones give.",
    "remake_hint_specificity": "Whether Playthrough hints name an item's area or its exact spot.",
    "remake_bonus_gossip_hints": "With the Playthrough mix, the Sun's Song and warp songs get hints too.",
    "misc_hints": "Hints outside the Gossip Stones: the Temple of Time altar, Ganondorf, the Skulltula House and "
                  "more.",
    "remake_extra_hints": "People who tell you what their reward is before you earn it.",
    "correct_chest_appearances": "Chests look like what's inside them.",
    "chest_textures_specific": "Which kinds of items get their own chest look.",
    "correct_potcrate_appearances": "Pots, crates and beehives look like what's inside them.",
    "potcrate_textures_specific": "Which kinds of items get their own pot and crate look.",
    "ocarina_songs": "Songs get new melodies you'll have to learn.",
    "text_shuffle": "Shuffles the game's text, for laughs.",
    "damage_multiplier": "How much damage you take.",
    "deadly_bonks": "Rolling into a wall or object hurts.",
    "starting_tod": "What time of day a new file starts at.",
    "blue_fire_arrows": "Ice Arrows melt red ice and break mud walls, like Blue Fire.",
    "gold_skulls_ignore_daytime": "Night-only Gold Skulltulas are there in the day too.",
    "item_pool_value": "How many useful items are out there, from loads to the bare minimum.",
    "remake_avoid_vanilla_spots": "No item ends up back in its own spot by chance.",
    "junk_ice_traps": "How many junk items become traps.",
    "ice_trap_appearance": "What traps can look like.",
    "create_spoiler": "Writes the spoiler log (the tracker uses it too).",
    "password_lock": "The seed asks for a password from the spoiler log before you can play.",
    "show_seed_info": "A new file's first text box shows the seed's number and hash, so you know it's the right "
                      "seed.",
    "remake_gerudo_bridge_open": "The bridge over Gerudo Valley is already fixed, so an adult can walk across.",
    "custom_ice_trap_percent": "How many junk items become traps, in percent.",
    "custom_ice_trap_count": "How many junk items become traps.",
    "starting_items": "Any other items to start with, by name and count.",
    "remake_skip_four_poes": "Skips the scene of the four Poes the first time you walk into the Forest Temple's "
                             "main hall.",
    "remake_unequip_gear": "Pick the sword or shield you have on in the Equipment menu to take it off.",
    "remake_keys_page": "The Threads of Time menu lists each dungeon's keys instead of the story's quests.",
    "remake_goal_messages": "A message tells you when you have enough for the bridge, the Light Arrow Cutscene or "
                            "Ganon's Boss Key.",
    "minor_items_as_major_chest": "Shields, Deku upgrades and Bombchus get big or gold chests too.",
    "remake_no_bottles_in_combat": "No using bottles while an enemy is after you, or in a boss fight.",
    "remake_enemies_respawn": "Enemies you beat come back when you leave and return.",
    "remake_more_enemies": "Extra enemies next to the usual ones, for about half of them or all of them.",
    "remake_harder_talon_cuccos": "Talon's Cucco game is shorter, with more Cuccos that wander off.",
    "remake_zora_ambush": "Skulltulas wait in Zora's Domain's hidden side caves.",
    "remake_special_encounters": "Dead Hands in two dark holes and an Iron Knuckle in Hyrule Field.",
    "remake_fake_pots": "Some pots are flying pots in disguise.",
    "remake_spawn_combo": "Hold both sticks in and press D-pad Down to bring out a random enemy.",
    "background_music": "What background music plays.",
    "fanfares": "What fanfares play.",
}
# the bridge's and Ganon's Boss Key's counts: (kind, its name, in a sentence)
_KINDS = (("stones", "Spiritual Stones", "Spiritual Stones"), ("medallions", "Medallions", "medallions"),
          ("rewards", "Dungeon Rewards", "dungeon rewards (stones and medallions)"),
          ("tokens", "Gold Skulltula Tokens", "Gold Skulltula Tokens"), ("hearts", "Hearts", "hearts"))
for _k, _name, _what in _KINDS:
    SUMMARIES[f"bridge_{_k}"] = f"How many {_what} the bridge needs."
    SUMMARIES[f"ganon_bosskey_{_k}"] = f"How many {_what} get you Ganon's Boss Key."
    LABELS[f"ganon_bosskey_{_k}"] = f"{_name} Required for Ganon's Boss Key"
CHOICE_LABELS["remake_ganons_soul"].update({"dungeons": "Dungeon Rewards", "tokens": "Gold Skulltula Tokens"})

# The remake settings behind MERGED rows, at the value that leaves their row on its own choices
MERGED_OFF = {"remake_triforce_bridge": False, "remake_triforce_lacs": False, "remake_shuffle_ganons_soul": False,
              "remake_damage_multiplier": "normal", "remake_hint_distribution": "off", "remake_shop_prices": "ootr"}
# Rows the generator wants at this value next to their remake setting (it refuses both at once). A file that has
# both stays as it is, so the app says what it left out instead of quietly picking one.
FOLD_FROM = {"damage_multiplier": "normal", "hint_dist": "balanced", "remake_ganons_soul": "off"}
# remake values that are a row's own choice: the remake's vanilla shop prices are OoTR's (unless Affordable is on
# too, which only the remake's do)
FOLD_SAME = {("remake_shop_prices", "vanilla"): ("special_deal_price_distribution", "vanilla",
                                                 "remake_shop_prices_affordable")}
_REFS = re.compile(r"\s*\([^()]*(?:Ship of Harkinian|OoT3D Randomizer|OoT Randomizer|OoTR|SoH)[^()]*\)")
_ABBREV = {"e.g", "i.e", "etc", "vs", "approx", "incl", "no", "st", "mr", "dr"}


def first_sentence(tip):
    """The tooltip's first sentence, the way the app cuts it: at a ". " that doesn't end an abbreviation."""
    t = re.sub(r"\s+", " ", tip or "").strip()
    start = 0
    while True:
        i = t.find(". ", start)
        if i <= 0:
            return t
        w = i
        while w > 0 and (t[w - 1].isalpha() or t[w - 1] == "."):
            w -= 1
        if t[w:i].lower() in _ABBREV:
            start = i + 2
            continue
        return t[:i + 1]


def summary(e):
    s = SUMMARIES.get(e["name"])
    if s:
        return s
    s = _REFS.sub("", first_sentence(e.get("tooltip") or "")).strip()
    if s[:1] in "'\"":  # it explains one of the choices, not the setting: the name says enough
        return ""
    return re.sub(r"\s+([.,:;])", r"\1", s)


def fold(d, aliases):
    """A resolved settings dict (generate.load_settings) the way the app shows it: each MERGED row gets the choice
    that stands for its remake setting, and that remake setting goes. One the app can't show stays, so the app says
    it left it out."""
    for name in MERGED:
        if name in FOLD_FROM and d.get(name, FOLD_FROM[name]) != FOLD_FROM[name]:
            continue
        for value, targets in (aliases.get(name, {}).get("on_values") or {}).items():
            if all(d.get(k) == v for k, v in targets.items()):
                d[name] = SAME_CHOICES.get(name, {}).get(value, value)
                for k in targets:
                    d.pop(k)
    for (key, value), (name, mine, unless) in FOLD_SAME.items():
        if d.get(key) == value and not d.get(unless):
            d[name] = mine
            d.pop(key)
    for key, off in MERGED_OFF.items():
        if key in d and d[key] == off:
            d.pop(key)
    for key, drop in HIDDEN_CHOICES.items():
        if isinstance(d.get(key), list):
            d[key] = [v for v in d[key] if v not in drop]
    return d


def _hold(value, when):
    neg = when.startswith("!")
    hit = (when[1:] if neg else when) in ([str(x) for x in value] if isinstance(value, list) else [str(value)])
    return hit != neg


def apply(tabs, aliases):
    """Lays the export's tabs out as TABS says, in place."""
    by = {e["name"]: e for t in tabs for s in t["sections"] for e in s["settings"]}
    # merged rows: their extra choices, and the remake settings behind them leave the app
    gone = dict(HIDDEN)
    for name, order in MERGED.items():
        e = by[name]
        on = aliases.get(name, {}).get("on_values") or {}
        if not on:
            sys.exit(f"app_layout.py: {name} is merged but config/setting_aliases.json has no on_values for it")
        own = {k: v for k, v in e["choices"]}
        extra = {}
        for value, targets in on.items():
            for key, v in targets.items():
                if key not in by:
                    sys.exit(f"app_layout.py: {name} {value!r} stands for {key}, which the export doesn't have")
                gone[key] = f"merged into {name}"
                src = {k: lbl for k, lbl in by[key].get("choices") or []}
                extra[value] = CHOICE_LABELS.get(name, {}).get(value) or src.get(str(v)) or value
        same = SAME_CHOICES.get(name, {})
        if same:
            if not set(same) <= set(extra) or not set(same.values()) <= set(own):
                sys.exit(f"app_layout.py: SAME_CHOICES[{name!r}] names a choice {name} doesn't have")
            extra = {k: v for k, v in extra.items() if k not in same}
            e["same_as"] = dict(same)
        if order is None:
            order = list(own) + [v for v in extra if v not in own]
        missing = set(own) | set(extra)
        if set(order) != missing:
            sys.exit(f"app_layout.py: MERGED[{name!r}] lists {sorted(set(order) ^ missing)} wrong")
        e["choices"] = [[k, own.get(k) or extra[k]] for k in order]
    dropped = {}
    for name, why in HIDDEN.items():  # a hidden setting's rules hold at its default for good
        e = by.get(name)
        if e is None:
            continue
        for r in e.get("disable", []):
            if _hold(e["default"], r["when"]):
                stray = [n for n in r["settings"] if n not in gone]
                if stray:
                    sys.exit(f"app_layout.py: hiding {name} would leave {stray} greyed out for good")
        for r in e.get("disable_choices", []):
            if _hold(e["default"], r["when"]):
                target = by[r["setting"]]
                target["choices"] = [c for c in target.get("choices") or [] if c[0] not in r["choices"]]
                dropped.setdefault(r["setting"], set()).update(r["choices"])
                # a list keeps its other choices as they were, so leaving it alone still writes nothing
                if target["type"] == "list":
                    target["default"] = [v for v in target["default"] if v not in r["choices"]]
                elif str(target["default"]) in r["choices"]:
                    sys.exit(f"app_layout.py: hiding {name} rules out {r['setting']}'s default")
    if dropped != {k: set(v) for k, v in HIDDEN_CHOICES.items()}:
        sys.exit(f"app_layout.py: HIDDEN_CHOICES should be {dropped}")
    for e in by.values():
        if e["name"] in gone:
            continue
        for r in e.get("disable", []):
            r["settings"] = [n for n in r["settings"] if n not in gone]
            for n, _ in r.get("and", []):
                if n in gone:
                    sys.exit(f"app_layout.py: a rule on {e['name']} needs {n}, which leaves the app")
        e["disable"] = [r for r in e.get("disable", []) if r["settings"]]
        if not e["disable"]:
            e.pop("disable", None)
        for r in e.get("disable_choices", []):
            if r["setting"] in gone or any(n in gone for n, _ in r.get("and", [])):
                sys.exit(f"app_layout.py: a choice rule on {e['name']} needs {r['setting']}, which leaves the app")
    # every other setting, where TABS puts it
    placed, out = set(), []
    for tab_id, text, blurb, sections in TABS:
        secs = []
        for sec_id, sec_text, names in sections:
            rows = []
            for n in names:
                if n in placed:
                    sys.exit(f"app_layout.py: {n} is in TABS twice")
                if n not in by or n in gone:
                    sys.exit(f"app_layout.py: TABS names {n}, which the export doesn't show")
                placed.add(n)
                rows.append(by[n])
            secs.append({"name": sec_id, "text": sec_text, "settings": rows})
        out.append({"name": tab_id, "text": text, "blurb": blurb, "sections": secs})
    for t in tabs:
        if t["name"] in KEEP_TABS:
            placed.update(e["name"] for s in t["sections"] for e in s["settings"])
            out.append(dict(t, blurb=TAB_BLURBS.get(t["name"], ""), looks=True))  # presets leave these alone
    left = [n for n in by if n not in placed and n not in gone]
    if left:
        sys.exit(f"app_layout.py: no place in TABS for {left}")
    for e in (e for t in out for s in t["sections"] for e in s["settings"]):
        n = e["name"]
        if n in LABELS:
            e["label"] = LABELS[n]
        for k, lbl in CHOICE_LABELS.get(n, {}).items():
            for c in e.get("choices") or []:
                if c[0] == k:
                    c[1] = lbl
        tip = TOOLTIPS.get(n)
        if tip:
            e["tooltip"] = e["tooltip"].rstrip() + " " + tip[2:] if tip.startswith("+ ") else tip
        e["summary"] = summary(e)
    tabs[:] = out
    return sorted(gone)


def _greyed(by, values):
    """The rows another setting greys out, the way the app works it out (MainWindow.ApplyDisables): a greyed row
    counts as its default for the rules of the rest."""
    def value(n, off):
        return by[n]["default"] if n in off else values.get(n, by[n]["default"])
    off = set()
    for _ in range(3):
        now = set()
        for n, e in by.items():
            if n in off:
                continue
            for r in e.get("disable", []):
                if _hold(value(n, off), r["when"]) and all(_hold(value(a, off), w) for a, w in r.get("and", [])):
                    now.update(r["settings"])
        if now == off:
            break
        off = now
    return off


def _offered(e, v):
    """Whether the app can show v for this row."""
    t = e["type"]
    if t == "bool":
        return isinstance(v, bool)
    if t == "int":
        lo, hi, step = e.get("min", 0), e.get("max", 1000), max(1, e.get("step", 1))
        return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi and (v - lo) % step == 0
    keys = {c[0] for c in e.get("choices") or []}
    if t == "choice":
        return str(v) in keys
    if t == "list":
        return isinstance(v, list) and all(str(x) in keys for x in v)
    return True


def presets(tabs, resolve, base):
    """config/presets/*.json as the app applies them: each one's values for the rows it changes from the app's
    defaults (the base file's value, else the row's own). The export stops if a preset sets something the app can't
    show, a look (presets leave Cosmetics and SFX alone), or a row its own values grey out."""
    import glob
    import json
    import os
    by = {e["name"]: e for t in tabs if not t.get("looks") for s in t["sections"] for e in s["settings"]}
    looks = {e["name"] for t in tabs if t.get("looks") for s in t["sections"] for e in s["settings"]}
    default = {n: base.get(n, e.get("default")) for n, e in by.items()}
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    plain = resolve(os.path.join(here, "config", "rando_settings.json"))
    out = []
    for path in glob.glob(os.path.join(here, "config", "presets", "*.json")):
        meta = json.load(open(path, encoding="utf-8"))
        name, about, order = meta.get("_name"), meta.get("_about"), meta.get("_order", 99)
        where = f"config/presets/{os.path.basename(path)}"
        if not name or not about:
            sys.exit(f"app_layout.py: {where} needs a _name and an _about")
        d = resolve(path)
        values, bad = {}, []
        for k, v in d.items():
            if k in by:
                if v != default[k]:
                    values[k] = v
            elif v != plain.get(k):
                bad.append(f"{k} ({'a look' if k in looks else 'not in the app'})")
        for k, v in values.items():
            if not _offered(by[k], v):
                bad.append(f"{k} = {v!r} (not one of its choices)")
        off = _greyed(by, values)
        bad += [f"{k} (greyed out by the preset's other values)" for k in values if k in off]
        if bad:
            sys.exit(f"app_layout.py: {where} sets {'; '.join(bad)}")
        out.append({"id": os.path.splitext(os.path.basename(path))[0], "name": name, "about": about,
                    "order": order, "values": dict(sorted(values.items()))})
    out.sort(key=lambda p: (p["order"], p["name"]))
    if not out or out[0]["values"]:
        sys.exit("app_layout.py: the first preset should be the defaults (config/presets/default.json)")
    return [{k: v for k, v in p.items() if k != "order"} for p in out]


def quick_setup(tabs, base, ours):
    """config/quick_setup.json for the app's Quick Setup tab, checked: rows own separate settings, each choice's values
    are ones the app offers, no mix of choices greys out a value one of them sets, and every preset is one choice from
    each row (plus settings no row covers). -> the schema's "quick_setup" sections, each row with the settings it owns."""
    import itertools
    import json
    import os
    here = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    q = json.load(open(os.path.join(here, "config", "quick_setup.json"), encoding="utf-8"))
    by = {e["name"]: e for t in tabs if not t.get("looks") for s in t["sections"] for e in s["settings"]}
    default = {n: base.get(n, e.get("default")) for n, e in by.items()}
    rows = [r for s in q["sections"] for r in s["rows"]]
    owner = {}
    for r in rows:
        if not r["choices"] or r["choices"][0]["settings"]:
            sys.exit(f"app_layout.py: quick setup row {r['id']}: its first choice should be the defaults (no settings)")
        r["owns"] = sorted({k for c in r["choices"] for k in c["settings"]})
        for k in r["owns"]:
            if k not in by:
                sys.exit(f"app_layout.py: quick setup row {r['id']} sets {k}, which isn't an app setting (or is a look)")
            if owner.setdefault(k, r["id"]) != r["id"]:
                sys.exit(f"app_layout.py: quick setup rows {owner[k]} and {r['id']} both set {k}")
        for c in r["choices"]:
            for k, v in c["settings"].items():
                if v == default[k] or not _offered(by[k], v):
                    sys.exit(f"app_layout.py: quick setup {r['id']}/{c['id']}: {k} = {v!r} is its default or not offered")
    for mix in itertools.product(*[r["choices"] for r in rows]):
        values = {k: v for c in mix for k, v in c["settings"].items()}
        off = _greyed(by, values)
        if off & set(values):
            sys.exit(f"app_layout.py: quick setup {'+'.join(c['id'] for c in mix)} greys out {sorted(off & set(values))}")

    def pick(r, values):
        want = {k: values.get(k, default[k]) for k in r["owns"]}
        for c in r["choices"]:
            if all(want[k] == c["settings"].get(k, default[k]) for k in r["owns"]):
                return c["id"]
        return None
    for p in ours:
        miss = [r["id"] for r in rows if pick(r, p["values"]) is None]
        if miss:
            sys.exit(f"app_layout.py: preset {p['name']} isn't one choice of quick setup row(s) {', '.join(miss)}")
    return [{"name": s["name"], "rows": [{"id": r["id"], "name": r["name"], "about": r["about"], "owns": r["owns"],
                                          "choices": [{"id": c["id"], "name": c["name"], "about": c["about"],
                                                       "values": c["settings"]} for c in r["choices"]]}
                                         for r in s["rows"]]} for s in q["sections"]]
