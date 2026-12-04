"""Build data/rando/extras_story_data.json: the game facts the extras_story plugin (extras_story.py) relies on, read
from the game files (vanilla view), so the plugin can write patch plans without the romfs.

usage: python tools/rando/parity/_extras_story_build.py ROMFS [VANILLA_DIR]
       (VANILLA_DIR: the saved originals of patched files; default ./original)

What it records and checks (the build stops when a file differs from what the plugin was written against):
- hooks: every scene step the plugin puts steps in front of or copies, with its next step, every step or entry
  point leading to it (tools/progressive.predecessors), its kind and parameters
- gamedata: the save-data flags the plugin sets or reads (type, default)
- placements: the placed objects the plugin edits (level file, hash, type, current settings)
- ainb: the level-logic words the plugin rewrites (offset, current value)
- anchors: named anchors the plugin measures distances to (unique in their level)
- text: the message file the plugin adds its messages to, in every language
- intros: the area intros remake_skip_area_intros skips (INTRO_NEW_FILE, INTRO_EDITS), each checked to only show
  things, and what each skip keeps or would lose
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, os.path.join(HERE, "tools", "rando"))
from romtools import Romfs, byml_load, murmur3_32  # noqa: E402
from evfl import Evfl  # noqa: E402
from parity._story_build import flat, newest, step_info  # noqa: E402
import progressive  # noqa: E402

OUT = os.path.join(HERE, "data", "rando", "extras_story_data.json")
GAMEDATA = "GameData/GameDataList.Product.110.byml.zs"

# file -> {step: what it must be} ("action Actor.Action", "query Actor.Query", "call File:Entry", "fork")
HOOKS = {
    # story skip: the scenes it cuts, every one a transition with nothing of its own to write (STORY_SKIP below)
    "Dm_SY_BancChange_EscapeDungeon": {s: "action EventSystemActor.EventTransition" for s in (
        "Event8", "Event315", "Event245", "Event3", "Event45", "Event16", "Event211", "Event215", "Event216",
        "Event198", "Event20", "Event21", "Event97", "Event42", "Event111", "Event133")},
    "DoorOfTime": {"Event13": "action EventSystemActor.EventTransition"},
    "Goto_HyruleCastle": {s: "action EventSystemActor.EventTransition" for s in ("Event59", "Event12")},
    "Get_StoneOfWater": {"Event81": "action EventSystemActor.EventTransition"},
    "Dm_SY_BancChangeArrive": {s: "action EventSystemActor.EventTransition" for s in ("Event214", "Event209",
                                                                                       "Event211")},
    # medallion-locked trials. The doors into each trial's barrier room have their own scene: you pass the door, then
    # get the first-time look at the barrier. The Light trial's barrier door just plays the default door scene.
    "InsideGanonCastle_CommonGimmick": {
        "Event138": "call Common_Dungeon_OpenShutterMove:MoveToPlusZ",   # LookBarrierFromDoor_Forest
        "Event141": "call Common_Dungeon_OpenShutterMove:MoveToPlusZ",   # LookBarrierFromDoor_Water
        "Event144": "call Common_Dungeon_OpenShutterMove:MoveToPlusZ",   # LookBarrierFromDoor_Fire
        "Event164": "call Common_Dungeon_OpenShutterMove:MoveToPlusZ",   # LookBarrierFromDoor_Shadow
        "Event167": "call Common_Dungeon_OpenShutterMove:MoveToPlusZ",   # LookBarrierFromDoor_Spirit
    },
    # Ganon's soul: the boss-key door to Ganondorf. Its scene ends by starting the fight.
    "Common_Dungeon_OpenShutterMove": {
        "Event307": "action Player_Event.EventPlayerMove",               # UnlockGanonBossRoomMoveTo0
        "Event100": "call Defeat_Ganon:InsideGanonCastle_Dungeon_BossAppear_1",
    },
    # four Poes: the main-hall door's scene plays the cutscene on the first pass
    "ForestTemple_OpenDoor_Room01To02": {
        "Event2": "query GameDataActor.EventQueryHavePlayedEvent",       # Dm_ForestTemple_0010 played?
        "Event3": "action Player_Event.EventPlayerMove",                 # not played: walk in ...
        "Event4": "action EventSystemActor.EventTransition",             # ... then the cutscene
        "Event11": "action EventCamera.EventTriggerSendKeepStateMessageToPlayerCamera",
    },
    "Dm_ForestTemple_0010": {                                            # the cutscene's lasting effects
        "Event305": "action GameDataActor.EventTriggerSetGameDataBool",  # ForestTemple_Elevator_BeforeDm0010
        "Event2": "action ChallengeSystemActor.EventExecuteProgressChallengeStep",  # SageOfForest Step06
        "Event307": "action ChallengeSystemActor.EventTriggerShowChallengeProgressUI",
    },
    # Lake Hylia owl: the flight cutscene between the fade-out and the landing scene
    "Npc_Kaepora_LakeHylia": {
        "Event18": "action SoundSystemActor.EventTriggerStopInGameBgm",
        "Event19": "action EventSystemActor.EventTransition",            # Dm_LakeHrl_0010 (the flight)
        "Event22": "action SoundSystemActor.EventTriggerSoundBeginForbidScreenDucking",
    },
    # King Zora: C10, his 1500-frame shuffle aside
    "Dm_Zora_0010": {
        "Event3": "fork",                                                # C10: the move and its camera waits
        "Event55": "action GameDataActor.EventTriggerSetGameDataBool",   # his robe becomes walkable
        "Event195": "action Npc_Zora_007.EventAIScheduleWarpToAnchor",
        "Event177": "action EventWorldManagerController.EventTriggerResetDemoPaletteForFlowchart",
        "Event232": "call Common_Camera_Pln:CameraDoF_Default",
        "Event175": "action Npc_Zora_KingZora_child.EventTriggerChangeEmotion",
        "Event92": "action Npc_Zora_KingZora_child.EventTalk",           # "Whew..."
        "Event184": "action Npc_Zora_KingZora_child.EventTriggerChangeEmotion",  # after the move
        "Event67": "action Npc_Zora_KingZora_child.EventPlayAS",         # the move itself (AS C10)
    },
    # messages: the plugin adds its entries next to the game's system-text talks
    "GetPouchContent": {
        "Event23": "action SystemTextNPC.EventTalk",
    },
    # story skip inside the dungeons (STORY_DUNGEONS below)
    "SageOfFire": {"Event201": "query GameDataActor.EventQueryIsGameDataBool",          # Darunia's scene played?
                   "Event32": "action ChallengeSystemActor.EventExecuteProgressChallengeStep"},  # GetBossKey
    "SageOfWater": {"Event22": "action EventSystemActor.EventTransition",              # the songs that move the
                    "Event24": "action EventSystemActor.EventTransition",              # water, each a scene
                    "Event31": "action EventSystemActor.EventTransition",
                    "Event6": "action ChallengeSystemActor.EventExecuteProgressChallengeStep"},   # Ruto's Step07
    "SageOfSpirit": {"Event1": "action EventSystemActor.EventTransition",              # after the Gauntlets chest
                     "Event190": "action GameDataActor.EventTriggerSetGameDataBool",
                     "Event322": "action GameDataActor.EventTriggerSetGameDataBool",
                     "Event21": "action ChallengeSystemActor.EventExecuteProgressChallengeStep"},  # Step07
    "Defeat_Ganon": {s: "action EventSystemActor.EventTransition" for s in ("Event676", "Event105")},
}
ENTRIES = {  # entry points the plugin relies on: file -> {entry: first step}
    "InsideGanonCastle_CommonGimmick": {"InsideGanonCastle_LookBarrierFromDoor_Forest": "Event138",
                                        "InsideGanonCastle_LookBarrierFromDoor_Water": "Event141",
                                        "InsideGanonCastle_LookBarrierFromDoor_Fire": "Event144",
                                        "InsideGanonCastle_LookBarrierFromDoor_Shadow": "Event164",
                                        "InsideGanonCastle_LookBarrierFromDoor_Spirit": "Event167"},
    "Common_Dungeon_OpenShutterMove": {"UnlockGanonBossRoomMoveTo0": "Event307"},
    "Dm_Zora_0010": {"C10": "Event3"},
}
# Story skip: the dungeon endings' scenes (step -> the scene it plays). None of them has a scene file of its own that
# writes anything (Dm_Kokiri_0080 and Dm_Kokiri_0162 only talk), so their played flags are all they leave. The scenes
# that hand over a reward (Dm_Kokiri_0130, Dm_DeathMtTrail_0025, Dm_ZoraFountain_0030, Dm_Awake_*_Get) stay.
STORY_ENDINGS = {
    "Event8": "Dm_Kokiri_0080", "Event315": "Dm_Kokiri_0095", "Event245": "Dm_Kokiri_0090",  # the Deku Tree's end
    "Event3": "Dm_Kokiri_0140",                                    # Link leaving the forest
    "Event45": "Dm_DeathMtTrail_0020",                             # the Gorons celebrating
    "Event16": "Dm_ZoraFountain_0020",                             # Ruto at the fountain
    "Event211": "Dm_Awake_Forest", "Event215": "Dm_Kokiri_0158", "Event216": "Dm_Kokiri_0160",
    "Event198": "Dm_Kokiri_0162",                                  # Saria, then the forest outside
    "Event20": "Dm_Kakariko_0025", "Event21": "Dm_Awake_Fire",     # Kakariko, then Darunia
    "Event97": "Dm_Awake_Water", "Event42": "Dm_LakeHrl_0020",     # Ruto, then the lake refilling
    "Event111": "Dm_Awake_Shadow", "Event133": "Dm_Awake_Spirit"}  # Impa, Nabooru
# Story scenes elsewhere that only show something or talk. Zelda and Impa riding out of the castle (DoorOfTime_Escape:
# the Ocarina in the moat and Zelda's song keep their checks), the first field owl flying in and talking
# (Goto_HyruleCastle_Kaepora_00: its quest step, menu and amiibo writes come after), the owl at Zora's River
# (Get_StoneOfWater) and the Lost Woods owls (from Kokiri Forest, from Goron City, after Saria's Song).
STORY_SKIP = {"Dm_SY_BancChange_EscapeDungeon": STORY_ENDINGS,
              "DoorOfTime": {"Event13": "Dm_HrlField_0060"},
              "Goto_HyruleCastle": {"Event59": "Dm_HrlField_0005", "Event12": "Dm_HrlField_0010"},
              "Get_StoneOfWater": {"Event81": "Dm_ZoraRiver_0000"},
              "Dm_SY_BancChangeArrive": {"Event214": "Dm_LostWood_0000", "Event209": "Dm_LostWood_0000_GoronCity",
                                         "Event211": "Dm_LostWood_0010"},
              # Rauru's speech about the barriers, from the door into Ganon's Castle's main room and from the area
              # in front of it. It only shows things and opens the place's name (the place's LocationArea, there once
              # the speech has played, does that from then on).
              "Defeat_Ganon": {"Event676": "Dm_InsideGanonCastle_0003", "Event105": "Dm_InsideGanonCastle_0003"}}
# The long scenes around the ones that hand something over. Each is a timeline that only shows things (_show_only
# checks it), and the scene that gives right after it stays, and fades the screen back in itself or comes after a
# level change. A clock the scene sets is set again by the skip (_replays).
STORY_ITEM_SCENES = {
    "Goto_HyruleCastle": {"Event43": "Dm_Kokiri_0150"},            # Saria's farewell on the bridge (0155 gives)
    "Meet_DekuTree": {"Event3": "Dm_Kokiri_0070"},                 # the Deku Tree's speech (0075 opens his mouth)
    "DoorOfTime": {"Event94": "Dm_TimeTemple_0040",                # Ganondorf in the Sacred Realm
                   "Event95": "Dm_SageRoom_0000"},                 # Rauru's speech (0005 gives the Light Medallion)
    "Dm_SY_BancChangeArrive": {"Event70": "Dm_Kakariko_0030",      # Kakariko burning
                               "Event50": "Dm_Kakariko_0040"},     # the well's flashback (Sheik's lesson stays)
    "AllSage": {"Event9": "Dm_TimeTemple_0050",                    # waking up grown (Sheik's 0055 stays)
                "Event12": "Dm_TimeTemple_0090", "Event13": "Dm_TimeTemple_0095", "Event14": "Dm_TimeTemple_0110",
                "Event16": "Dm_TimeTemple_0115", "Event63": "Dm_TimeTemple_0125",  # Zelda's reveal (0130 gives)
                "Event42": "Dm_TimeTemple_0135",                   # Ganondorf taking Zelda
                "Event8": "Dm_SageRoom_0010"},                     # the sages gathered (a level change follows)
}
for _base, _cuts in STORY_ITEM_SCENES.items():
    STORY_SKIP.setdefault(_base, {}).update(_cuts)
    HOOKS.setdefault(_base, {}).update({s: "action EventSystemActor.EventTransition" for s in _cuts})
# what a cut timeline may do besides showing (anything else stops the build): a part of its action names. A
# "...ForTimeline" action only lasts while the timeline plays.
SHOW_ONLY = ("PlayAS", "Camera", "Fade", "DoF", "Voice", "Resolution", "Offstage", "ModelBind", "Chemical", "Effect",
             "Palette", "Light", "Sound", "Bgm", "Foliage", "Wind", "Cloth", "LipSync", "Nickname", "DoNothing",
             "Caustics", "ModelLod", "ModelAlpha", "BootsChange", "EquipmentUserRequestChangeState",
             "ParticipateEvent", "XLink", "SupportComment", "Rumble", "ForTimeline", "TerrainCalcCenter", "Shading",
             "EventTrigger_SetTime")
# The medallion scenes in the Chamber of Sages. After the give the screen goes white, the boots come back, and then a
# second's wait, the sage's parting lines and three more seconds pass on the white screen. The boots step goes
# straight to what follows those waits and lines (a flag write, or the end).
STORY_MEDALS = ("Dm_Awake_Forest_Get", "Dm_Awake_Fire_Get", "Dm_Awake_Water_Get", "Dm_Awake_Shadow_Get",
                "Dm_Awake_Spirit_Get")
# Two scenes are the only step of their boot event that waits for the load: the village after the Fire Temple, and the
# well's flashback in the burning village. Without them the next level change is reserved too early and never happens
# (Link stands frozen). Those get the load wait and a fade-in.
STORY_SKIP_LOAD_WAIT = {"Dm_SY_BancChange_EscapeDungeon": ("Event20",), "Dm_SY_BancChangeArrive": ("Event50",)}
# Owls that stop Link by themselves while their scene is unplayed (Hyrule Field near the castle, toward Gerudo
# Valley and toward Lake Hylia, Zora's River). Their scenes write nothing but the played flag.
STORY_SKIP_OWLS = ("Dm_HrlField_0030", "Dm_HrlField_0040", "Dm_HrlField_0050", "Dm_ZoraRiver_0005")
# The child Temple of Time: its first-entry scene and the sword discovery (DoorOfTime_DiscoverySword, which only fades
# out, deletes the first-time light shaft, plays the scene and moves Link back) start a new file played, with what the
# discovery leaves (the light shaft gone, its trigger area's found flag).
STORY_SKIP_TEMPLE = ("HavePlayedEvent.Dm_TimeTemple_0000", "HavePlayedEvent.Dm_TimeTemple_0020",
                     "Market_Child_TimeTemple_DeleteLightShaft_FirstTime_00", "Market_Child_FoundMasterSword")
# Talks after a gift that only explain it: the Silver Scale's lecture, Malon about her egg, Anju about hers, Talon about
# his milk. file -> ([(step, its line), ...], the step after them). The Kokiri shop's shield lesson plays while this
# flag is off, so a new file starts with it on.
STORY_TALKS = {"MiniGame_Diving": ([("Event36", "Talk_67")], "Event64"),
               "Goto_HyruleCastle": ([("Event36", "Talk_117")], "Event46"),
               "Npc_Hylia_049_Adult": ([("Event24", "Talk_57")], "Event40"),
               "Minigame_FindOutCucco": ([("Event43", "Talk_28"), ("Event44", "Talk_16")], "Event89")}
STORY_SHIELD_LESSON = "KokiriForest_Meet_DekuTree_BoughtDekuShield"
# The story scenes inside the Fire, Water and Spirit Temples. Each dungeon starts as its scene leaves it, and the event
# that played the scene keeps only its quest step, asked for only while the quest isn't past the step before it (so a
# dungeon done out of order never moves its quest back).
# - Fire Temple: Darunia (there until Dm_FireTemple_0010 has played) is gone, the smoke in front of the boss door is off
#   (his door turns it off) and the boss door is chained (his scene does that). Passing his door asks for GetBossKey.
# - Water Temple: Ruto (there until Npc_Zora_Ruto_Adult_FastTouch) and the area that starts her scenes (until
#   Dm_WaterTemple_0015 has played) are gone. Her scenes ended on Step07, so the songs that move the water ask for it
#   after their scene: nothing reads it sooner (the boss room reads Step07_1 and later).
# - Spirit Temple: child Nabooru and the area of her meeting never appear, and the crawl tunnel, which the game shuts
#   while the quest is at Step05 (from the Requiem until her meeting), is always open. Navi's talk there is heard.
#   After the Silver Gauntlets chest the kidnapping scene, Link's move to the other hand and Navi's line are cut: the
#   flow's two Navi-tip writes and Step07 stay. The scene's played flag stays off: the owl's goodbye in the child
#   Temple of Time waits for it, and the goodbye's own flags would send away the Death Mountain, Lake Hylia and Hyrule
#   Field owls.
# file -> {step: the params it must have}; the guards and what the plan does with each are in _extras_story_skip.
STORY_DUNGEONS = {
    "fire": {"file": "SageOfFire", "door": "Event201", "step": "Event32", "guard": "SageOfFire_IsAfter_MeetDarunia_Exp",
             "expect": {"Event201": {"GameDataName": "HavePlayedEvent.Dm_FireTemple_0010"},
                        "Event32": {"ChallengeName": "SageOfFire", "StepName": "GetBossKey"}}},
    "water": {"file": "SageOfWater", "songs": ["Event22", "Event24", "Event31"], "step": "Event6",
              "guard": "SageOfWater_IsAfter_Step06_Exp",
              "expect": {"Event22": {"EventName": "Dm_WaterTemple_0020"}, "Event24": {"EventName": "Dm_WaterTemple_0021"},
                         "Event31": {"EventName": "Dm_WaterTemple_0022"},
                         "Event6": {"ChallengeName": "SageOfWater", "StepName": "Step07"}}},
    "spirit": {"file": "SageOfSpirit", "scene": "Event1", "writes": ["Event190", "Event322"], "step": "Event21",
               "guard": "SageOfSpirit_IsAfter_Step06_Exp",
               "expect": {"Event1": {"EventName": "Dm_DesertColossus_0030"},
                          "Event190": {"GameDataName": "HavePlayedEvent.NaviTips_Gauntlet_01", "Value": False},
                          "Event322": {"GameDataName": "HavePlayedEvent.NaviTips_Gauntlet_03", "Value": False},
                          "Event21": {"ChallengeName": "SageOfSpirit", "StepName": "Step07"}}},
}
STORY_DUNGEON_NEW_FILE = {"HavePlayedEvent.Dm_FireTemple_0010": True, "FireTemple_Room02_CreateChain": True,
                          "Dm_FireTemple_0000_EffectFlag": False, "HavePlayedEvent.Dm_WaterTemple_0010": True,
                          "HavePlayedEvent.Dm_WaterTemple_0015": True, "Npc_Zora_Ruto_Adult_FastTouch": True,
                          "HavePlayedEvent.SageOfSpirit_Navi_CrawlTunnel": True}
STORY_DUNGEON_ALWAYS = {"SageOfSpirit_Nabooru_On": False, "SageOfSpirit_CrawlAnchor_On": True}  # expressions
# what the maps hold by those flags: (level file, actor, flag, the presence is negated)
STORY_DUNGEON_MAPS = (
    ("Banc/FireTemple/FireTemple_Dynamic.bcett.byml.zs", "Npc_Goron_Darunia_Adult", "HavePlayedEvent.Dm_FireTemple_0010",
     True),
    ("Banc/FireTemple/FireTemple_Static.bcett.byml.zs", "EftLoc_FireTemple_Door_A_01", "Dm_FireTemple_0000_EffectFlag",
     False),
    ("Banc/SpiritTemple/SpiritTemple_Static.bcett.byml.zs", "Npc_Gerudo_Nabooru_Child", "SageOfSpirit_Nabooru_On", False),
    ("Banc/SpiritTemple/SpiritTemple_Dynamic.bcett.byml.zs", "CrawlAnchor", "SageOfSpirit_CrawlAnchor_On", False))
GAMEDATA_FLAGS = tuple(f"HavePlayedEvent.{s}" for s in [x for v in STORY_SKIP.values() for x in v.values()]
                       + list(STORY_SKIP_OWLS)) + STORY_SKIP_TEMPLE + (STORY_SHIELD_LESSON,) + (
    "Zorariver_TheWaterfallsplits", "HavePlayedEvent.Dm_ForestTemple_0010", "ForestTemple_Elevator_BeforeDm0010",
    "HavePlayedEvent.Get_StoneOfWater_ArriveJabuJabuBelly", "JabJabOpenedMouth",
    "Npc_Zora_KingZora_child_EnableClothCollidable", "HavePlayedEvent.Dm_Zora_0010",
    "IsGet.Item_Medal_Forest", "IsGet.Item_Medal_Fire", "IsGet.Item_Medal_Water", "IsGet.Item_Medal_Shadow",
    "IsGet.Item_Medal_Spirit", "IsGet.Item_Medal_Light", "IsGet.Item_Stone_Forest", "IsGet.Item_Stone_Fire",
    "IsGet.Item_Stone_Water", "PouchData.Item_Token_Gold.StockNum", "PlayerStatus.MaxLife",
    "InsideGanonCastle_Dungeon_BarrierRemove_Light",
) + tuple(STORY_DUNGEON_NEW_FILE) + tuple(STORY_DUNGEON_ALWAYS) + tuple(x["guard"] for x in STORY_DUNGEONS.values())
PLACEMENTS = {  # name -> (level file, hash, Gyaml, settings that must be absent or have this value)
    # the fountain's doorway into Jabu-Jabu, at his mouth. It exists while JabJabOpenedMouth is set (prefab
    # Common_FieldDungeonEntranceSet).
    "jabu_mouth": ("Banc/ZoraFountain/ZoraFountain_Child_Static.bcett.byml.zs", "4228704915231375030",
                   "FieldAndDungeonEntranceEventRequestActor",
                   {"NextEventName": "Dm_SY_BancChangeArrive", "InitEventName": None, "InitEventFlag": None,
                    "NextStartPosName": "InsideJabuJabuBelly_FromZoraFountain"}),
    # the door into the Light trial's barrier room (room 14 -> 15), it plays the default door scene
    "light_barrier_door": ("Banc/InsideGanonCastle/InsideGanonCastle_Static.bcett.byml.zs", "18370141889105081871",
                           "Obj_InsideGanonCastle_SwitchShutter_A_01", {"NomralEvent": None}),
    # the other five barrier doors already play their own LookBarrierFromDoor scene
    "forest_barrier_door": ("Banc/InsideGanonCastle/InsideGanonCastle_Static.bcett.byml.zs", "16547757579712762477",
                            "Obj_InsideGanonCastle_SwitchShutter_A_01",
                            {"NomralEvent": "InsideGanonCastle_LookBarrierFromDoor_Forest"}),
    "water_barrier_door": ("Banc/InsideGanonCastle/InsideGanonCastle_Static.bcett.byml.zs", "9454360734666596216",
                           "Obj_InsideGanonCastle_SwitchShutter_A_01",
                           {"NomralEvent": "InsideGanonCastle_LookBarrierFromDoor_Water"}),
    "shadow_barrier_door": ("Banc/InsideGanonCastle/InsideGanonCastle_Static.bcett.byml.zs", "15970872372384393881",
                            "Obj_InsideGanonCastle_SwitchShutter_A_01",
                            {"NomralEvent": "InsideGanonCastle_LookBarrierFromDoor_Shadow"}),
    "fire_barrier_door": ("Banc/InsideGanonCastle/InsideGanonCastle_Static.bcett.byml.zs", "8540530808124215779",
                          "Obj_InsideGanonCastle_SwitchShutter_A_01",
                          {"NomralEvent": "InsideGanonCastle_LookBarrierFromDoor_Fire"}),
    "spirit_barrier_door": ("Banc/InsideGanonCastle/InsideGanonCastle_Static.bcett.byml.zs", "9280501248130802789",
                            "Obj_InsideGanonCastle_SwitchShutter_A_01",
                            {"NomralEvent": "InsideGanonCastle_LookBarrierFromDoor_Spirit"}),
    # Ganondorf's boss-key door, its scene starts the fight
    "ganondorf_door": ("Banc/InsideGanonCastle/InsideGanonCastle_Static.bcett.byml.zs", "4569037702968299446",
                       "Obj_InsideGanonCastle_SwitchShutter_A_03",
                       {"NomralEvent": "Common_Dungeon_OpenDoorChainLock_UnlockGanonBossRoomMoveTo0",
                        "OpenChainEvent": "Common_Dungeon_OpenDoorChainLock_UnlockGanonBossRoomMoveTo0"}),
}
# Jabu-Jabu. The open-mouth areas (nodes 8 and 9) only get created after Get_StoneOfWater Step08 (node 18).
# Node 6 checks Step07, and its IsEqual is what sets Step08 when the player reaches Jabu-Jabu. So their Logic_Create
# reads node 6's IsAfter instead. That's make_patch's "feed" edit, which also flags the output "Is Output": node 6
# never computes IsAfter on its own, and an input reading it would stay false forever.
AINB = {  # [(file, source node, its output, reading node, its input, the node it reads now)]
    "jabu_open_mouth": [("Logic/ZoraFountain_Child_Prefab_41c4.logic.module.ainb", 6, "IsAfter", 8, "Logic_Create", 18),
                        ("Logic/ZoraFountain_Child_Prefab_41c4.logic.module.ainb", 6, "IsAfter", 9, "Logic_Create", 18)],
}
AINB_NODES = {  # the nodes those edits read (file, node index, node type, string parameter)
    "jabu_open_mouth": [("Logic/ZoraFountain_Child_Prefab_41c4.logic.module.ainb", 6,
                         "HoldChallengeCurrentStepCheckOrder", "Step07"),
                        ("Logic/ZoraFountain_Child_Prefab_41c4.logic.module.ainb", 18,
                         "HoldChallengeCurrentStepCheckOrder", "Step08")],
}
ANCHORS = {"light_barrier_door": ("InsideGanonCastle", "room14_lookPos01")}
TEXT_FILE = "EventFlowMsg/Item_Event.msbt"

# Skip area intros: the first-visit scenes that only show a place (camera, the place's name, Navi, sound) and keep
# nothing. Each one opens its place's name (UISystemActor.EventTriggerOpenLocationUI), which is what marks the place
# visited (IsVisitLocation.<place>; Lake Hylia's owl waits for it, HyruleField_LakeHylia_Child_Prefab). The place's
# LocationArea leaves that to the intro: it opens the name only once the place is visited when the Location table
# says IsShowLocationUIFirstTimeInDemo (AI/LocationArea.root). So a skipped intro's place has that switched off and
# shows its name, and gets marked visited, when you get there, like a place without an intro; an edited arrival sets
# the visit itself.
# INTRO_NEW_FILE: nothing else hangs on what plays them, so a new file starts with them played. They play straight
# from a level doorway's InitEventName (Kakariko, Gerudo Fortress, the graveyard, the castle grounds, the Fire and
# Spirit Temples, the well, Zora's River), from an area's EventRequestActor that waits for the played flag (Gerudo
# Valley, the Water Temple), or from an arrival entry of Dm_SY_BancChangeArrive (INTRO_SITES) that does nothing
# else, or whose intro step leads on to the same steps as its plain arrival. Lake Hylia's three (0000 from the
# field, 0003 and 0005 from the valley and Zora's Domain) all wait for InitDemo_LakeHylia, which 0000 played makes
# true. Left out: Dodongo's Cavern (once its intro counts as played, Gimmick_DodongoCavern_FirstDemo deletes the
# bombable wall at the entrance) and the intros that move a quest or set something in their own scene (Temple of
# Time, the Forest and Water Temples' first rooms, Hyrule Field, Lon Lon Ranch, the Lost Woods, Zora's River's owl,
# Ganon's tower barrier, Darunia's room, Sacred Forest Meadow's Moblin).
INTRO_NEW_FILE = ("Dm_Kakariko_0000", "Dm_Gerudo_0000", "Dm_Graveyard_0000", "Dm_HrlCastle_0000", "Dm_LakeHrl_0000",
                  "Goto_FireTemple", "Goto_KakarikoWells", "Goto_SpritTemple", "Goto_ZoraRiver",
                  "Dm_GerudoValley_0000", "Goto_WaterTemple", "Dm_GanonCastle_0000", "Goto_IceCave",
                  "Goto_SacredForest", "Goto_ShadowTemple")
# INTRO_EDITS: the arrival entry that plays the intro does more after it (a quest step, Navi, a flag), and a played
# flag would skip the whole entry. So its step into the intro goes to the plain arrival instead (EventTransition to
# Dm_SY_BancChangeArrive, what every later arrival plays), then sets the intro played and the place visited.
# {intro: (entry, step)}
INTRO_EDITS = {
    "Dm_DeathMtTrail_0000": ("DeathMountainTrail_Arrive", "Event36"),          # then Get_StoneOfFire DeathMtTrailNpc
    "Dm_Goron_0000": ("GoronCity_InitDemo_Arrive", "Event30"),                 # then Get_StoneOfFire ArriveCity
    "Dm_DeathMtCrater_0000_FromTop": ("GoTo_DeathMountainCrater", "Event227"),  # then Navi on the heat, a flag
    "Dm_DeathMtCrater_0000": ("GoTo_DeathMountainCrater_FromGoronCity", "Event248"),
    "Dm_ZoraFountain_0000": ("FromZoraDomain_arriveZoraFountain", "Event300"),  # then Navi's balloon
    "Dm_HrlCastle_0005": ("Dm_SY_BancChangeArrive_Market", "Event200"),         # then Goto_HyruleCastle Step02_01
    "Dm_DesertColossus_0000": ("FromWasteland_ArriveColossus", "Event82"),      # then SageOfSpirit Step04
    "Dm_Zora_0000": ("Goto_ZoraDomain", "Event48"),                             # then Get_StoneOfWater Step03
    "Dm_Deku_0000": ("InsideTheDekuTree_Arrive", "Event9"),                     # then Navi's tutorial, MeetBoss
    "Goto_GerudoTrainingGround": ("FromGerudoFortress_ArriveTrainingGround", "Event182"),  # then SubEvent_GetIceArrow
}
# the NEW_FILE intros an arrival entry plays: {intro: its step}
INTRO_SITES = {"Dm_LakeHrl_0000": "Event142", "Dm_GanonCastle_0000": "Event98", "Goto_IceCave": "Event224",
               "Goto_SacredForest": "Event20", "Goto_ShadowTemple": "Event293"}
ARRIVE = "Dm_SY_BancChangeArrive"
EVENT_SETTING = "RSDB/EventSetting.Product.111.rstbl.byml.zs"
LOCATIONS = "RSDB/Location.Product.111.rstbl.byml.zs"
# what an intro may do: show things and move people for the camera, nothing kept
INTRO_ACTORS = ("EventCamera", "Player_Event", "Npc_", "Animal_", "UISystemActor", "SoundSystemActor",
                "PostProcessingActor", "DevelopEventSystemActor", "Dm_Locator", "CameraXLinkControl",
                "EventEffectEmitter", "TerrainSystemActor", "EventWorldManagerController")
INTRO_ACTIONS = {"EventSystemActor": ("EventWait",),
                 "GameSystemActor": ("EventWait", "EventTriggerControllerRumble",
                                     "EventTriggerAddPreComputedCullingBasePos",
                                     "EventTriggerPreComputedCullingDisableUntilEventEnd")}
INTRO_CALLS = ("Common_Camera_Pln:", "NaviEventCommon:NaviWarp_PlayerHomePos_Choice")
# what an arrival entry may do before its intro step (a played flag skips these too)
ARRIVE_LEAD = ("Player_Event.EventTriggerParticipateEvent",
               "EventCamera.EventTriggerSendReserveCameraResetMessageToPlayerCamera")


def _flags(fs):
    gd, _ = byml_load(fs.read(GAMEDATA), allow_big=True)
    index = {}
    for table, entries in gd["Data"].items():
        if table == "Bool64bitKey":
            continue
        for e in entries:
            index.setdefault(e["Hash"], (table, e))
    out = {}
    for name in GAMEDATA_FLAGS:
        hit = index.get(murmur3_32(name))
        if hit is None:
            raise SystemExit(f"no save-data flag {name}")
        table, e = hit
        out[name] = {"type": table, "default": e.get("DefaultValue")}
    return out


def _placements(fs):
    out, cache = {}, {}
    for key, (rel, h, gyaml, want) in PLACEMENTS.items():
        if rel not in cache:
            cache[rel] = byml_load(fs.read(rel))[0]
        actors = [a for a in cache[rel].get("Actors", []) if str(a.get("Hash")) == h]
        if len(actors) != 1 or actors[0].get("Gyaml") != gyaml:
            raise SystemExit(f"{key}: {rel} has no single {gyaml} {h}")
        dyn = actors[0].get("Dynamic") or {}
        for k, v in want.items():
            if dyn.get(k) != v:
                raise SystemExit(f"{key}: {k} is {dyn.get(k)!r}, expected {v!r}")
        out[key] = {"file": rel, "hash": h, "gyaml": gyaml, "dynamic": dyn,
                    "translate": [round(x, 3) for x in actors[0].get("Translate", [])]}
    return out


def _ainb(fs):
    sys.path.insert(0, os.path.join(HERE, "tools"))
    from ainb import Ainb  # the project's AINB reader (tools/ainb.py)
    out = {}
    for key, edits in AINB.items():
        rows = []
        for rel, src, output, dst, inp, old in edits:
            a = Ainb(fs.raw(rel))
            e = next((e for e in a.nodes[dst]["inputs"]["bool"] if e["name"] == inp), None)
            if e is None or e.get("node") != old:
                raise SystemExit(f"{rel}: node {dst}'s {inp} isn't read from node {old}")
            rows.append({"file": rel, "feed": {"from": src, "output": output, "to": dst, "input": inp}})
        for rel, idx, typ, sval in AINB_NODES[key]:
            a = Ainb(fs.raw(rel))
            nd = a.nodes[idx]
            if nd["name"] != typ or sval not in json.dumps(nd, default=str):
                raise SystemExit(f"{rel}: node {idx} is {nd['name']}, expected {typ} ({sval})")
        out[key] = rows
    return out


def _anchors(fs):
    out = {}
    for key, (level, name) in ANCHORS.items():
        found = []
        for side in ("Static", "Dynamic"):
            rel = f"Banc/{level}/{level}_{side}.bcett.byml.zs"
            for a in byml_load(fs.read(rel))[0].get("Actors", []):
                if a.get("Name") == name:
                    found.append((rel, a))
        if len(found) != 1 or found[0][1].get("Gyaml") != "DestinationAnchor":
            raise SystemExit(f"anchor {name}: {len(found)} placements in {level}")
        out[key] = {"name": name, "translate": [round(x, 3) for x in found[0][1]["Translate"]]}
    return out


def _reach(fc, starts):
    """Indexes of every step reachable from `starts` (next, switch cases, forks, joins)."""
    seen, todo = set(), list(starts)
    while todo:
        i = todo.pop()
        if i is None or i in seen or i >= len(fc["events"]):
            continue
        seen.add(i)
        e = fc["events"][i]
        todo += [e.get("next"), e.get("join")] + [c["next"] for c in e.get("cases", [])] + list(e.get("forks", []))
    return seen


def _call(fc, e):
    if e["type"] == "subflow":
        return f"{e.get('flowchart', '')}:{e.get('entry_point', '')}"
    if e["type"] in ("action", "switch"):
        a = fc["actors"][e["actor"]]
        return f"{a['name']}.{a['actions'][e['action']] if e['type'] == 'action' else a['queries'][e['query']]}"
    return None


def _intro_scene(fs, romfs, rows, intro):
    """(flow, places) of an intro: it must only show things (INTRO_ACTORS...), and it names at least one place."""
    from parity._story_build import flat
    row = rows.get(intro)
    if row is None:
        raise SystemExit(f"intro {intro}: not in the scenes table")
    flow = os.path.basename(str(row.get("FlowchartFileName", ""))).split(".")[0]
    rel, versions = newest(romfs, flow)
    if len(versions) != 1:
        raise SystemExit(f"intro {intro}: {versions}: one version only")
    fc = Evfl(fs.read(rel)).flowcharts[0]
    eps = fc["entry_points"]
    ep = row.get("EntryPointName") or ("EntryPoint0" if "EntryPoint0" in eps or len(eps) != 1 else next(iter(eps)))
    if ep not in eps:
        raise SystemExit(f"intro {intro}: {flow} has no entry {ep}")
    steps, todo, done = set(), [ep], set()
    while todo:
        name = todo.pop()
        if name in done:
            continue
        done.add(name)
        for i in _reach(fc, [eps[name]["main"]] + list(eps[name].get("sub_flow_events", []))):
            steps.add(i)
            e = fc["events"][i]
            if e["type"] == "subflow" and not e.get("flowchart"):
                todo.append(e["entry_point"])
    places = set()
    for i in sorted(steps):
        e, c = fc["events"][i], _call(fc, fc["events"][i])
        if c is None or e["type"] == "switch" or (e["type"] == "subflow" and not e.get("flowchart")):
            continue
        actor, _, act = c.partition(".")
        actor = actor.split("[")[0]
        ok = (c.startswith(INTRO_CALLS) if e["type"] == "subflow" else
              actor.startswith(INTRO_ACTORS) or act in INTRO_ACTIONS.get(actor, ()))
        if not ok:
            raise SystemExit(f"intro {intro}: {flow} {e['name']} {c} may keep something")
        if c == "UISystemActor.EventTriggerOpenLocationUI":
            places.add(os.path.basename(str(flat(e.get("params"), {}).get("LocationName", ""))).split(".")[0])
    if not places or "" in places:
        raise SystemExit(f"intro {intro}: {flow} names no place ({places})")
    return flow, sorted(places)


def _intros(fs, romfs):
    from parity._story_build import flat
    rows = {r["__RowId"]: r for r in byml_load(fs.read(EVENT_SETTING), allow_big=True)[0]}
    gd, _ = byml_load(fs.read(GAMEDATA), allow_big=True)
    bools = {e["Hash"]: e for e in gd["Data"]["Bool"]}

    def false_bool(name):
        if bools.get(murmur3_32(name), {}).get("DefaultValue") is not False:
            raise SystemExit(f"intros: {name} is not a Bool that starts false")
        return name

    rel, versions = newest(romfs, ARRIVE)
    if len(versions) != 1:
        raise SystemExit(f"{ARRIVE}: {versions}: one version only")
    fc = Evfl(fs.read(rel)).flowcharts[0]
    by = {e["name"]: e for e in fc["events"]}
    skipped = set(INTRO_NEW_FILE) | set(INTRO_EDITS)
    # every step of the arrival file that plays one of them is one we know
    sites = {}
    for e in fc["events"]:
        if _call(fc, e) == "EventSystemActor.EventTransition":
            name = flat(e.get("params"), {}).get("EventName")
            if name in skipped:
                sites.setdefault(name, []).append(e["name"])
    want = {k: [v] for k, v in INTRO_SITES.items()}
    want.update({k: [v[1]] for k, v in INTRO_EDITS.items()})
    if sites != want:
        raise SystemExit(f"intros: {ARRIVE} plays them at {sites}, expected {want}")

    def lost(step):
        """Steps a played intro would skip: before the intro step of an entry (when the entry is a doorway's
        InitEventName, a played flag skips all of it) or, past a switch on the played flag, the intro side's steps
        that the plain side doesn't reach."""
        e = by[step]
        preds = progressive.predecessors(fc, e)
        cases = [p for p in preds if p[0] == "case"]
        if cases:
            (_, sw, k), = cases
            other = [c["next"] for j, c in enumerate(by[sw]["cases"]) if j != k]
            return sorted(fc["events"][i]["name"] for i in _reach(fc, [e.get("next")]) - _reach(fc, other))
        out, cur = [], e
        while True:
            p = progressive.predecessors(fc, cur)
            if len(p) != 1:
                raise SystemExit(f"intros: {ARRIVE} {cur['name']} has {p}")
            if p[0][0] == "entry":
                break
            cur = by[p[0][1]]
            if _call(fc, cur) not in ARRIVE_LEAD:
                out.append(cur["name"])
        return out + sorted(fc["events"][i]["name"] for i in _reach(fc, [e.get("next")]))

    locs = {r["__RowId"]: r for r in byml_load(fs.read(LOCATIONS), allow_big=True)[0]}

    def location(place):
        row = f"Work/Location/{place}.game__location__Location.gyml"
        if locs.get(row, {}).get("IsShowLocationUIFirstTimeInDemo") is not True:
            raise SystemExit(f"intros: {LOCATIONS} {row} doesn't leave its first name to an intro")
        return row
    out = {"new_file": [], "edits": [], "flowchart": fc["name"], "arrive": ARRIVE, "locations": LOCATIONS}
    for intro in INTRO_NEW_FILE:
        flow, places = _intro_scene(fs, romfs, rows, intro)
        if intro in INTRO_SITES and lost(INTRO_SITES[intro]):
            raise SystemExit(f"intros: a played {intro} would skip {lost(INTRO_SITES[intro])} in {ARRIVE}")
        out["new_file"].append({"intro": intro, "flow": flow, "played": false_bool(f"HavePlayedEvent.{intro}"),
                                "rows": [location(p) for p in places]})
    for intro, (entry, step) in INTRO_EDITS.items():
        flow, places = _intro_scene(fs, romfs, rows, intro)
        e = by[step]
        if step not in {fc["events"][i]["name"] for i in _reach(fc, [fc["entry_points"][entry]["main"]])}:
            raise SystemExit(f"intros: {entry} doesn't reach {step}")
        keeps = lost(step)
        if not keeps:
            raise SystemExit(f"intros: nothing hangs on {intro}'s step in {entry}: make it a NEW_FILE one")
        info = step_info(fc, e)
        out["edits"].append({"intro": intro, "flow": flow, "entry": entry, "step": step, "next": info["next"],
                             "preds": info["preds"], "params": info["params"], "keeps": keeps,
                             "played": false_bool(f"HavePlayedEvent.{intro}"),
                             "visit": [false_bool(f"IsVisitLocation.{p}") for p in places]})
    return out


def _text(fs, romfs):
    import msbt
    langs = []
    for lang in msbt.archives(romfs):
        files = msbt.read_archive(fs, lang)
        if TEXT_FILE not in files:
            raise SystemExit(f"{lang}: no {TEXT_FILE}")
        langs.append(lang)
    return {"file": TEXT_FILE, "languages": langs}


def _medal_cut(fs, base, rel):
    """One medallion scene version: the boots step, the waits and lines after it, and the step after those."""
    fc = Evfl(fs.read(rel)).flowcharts[0]

    def act(e):
        if e.get("actor") is None or "action" not in e:
            return ""
        a = fc["actors"][e["actor"]]
        return f"{a['name']}.{a['actions'][e['action']]}"
    boots = [e for e in fc["events"] if act(e) == "Player_Event.EventTriggerPlayerRestoreBootsChange"]
    if len(boots) != 1:
        raise SystemExit(f"{base}: {len(boots)} boots steps, expected one")
    cur, passed, talks = boots[0].get("next"), [], 0
    while cur is not None and cur < len(fc["events"]):
        e = fc["events"][cur]
        if not (act(e) == "EventSystemActor.EventWait" or act(e).endswith(".EventTalk")):
            break
        passed.append(e["name"])
        talks += act(e).endswith(".EventTalk")
        cur = e.get("next")
    if not talks:
        raise SystemExit(f"{base}: no parting line after the medallion")
    return {"flowchart": fc["name"], "boots": boots[0]["name"], "passed": passed,
            "to": fc["events"][cur]["name"] if cur is not None and cur < len(fc["events"]) else None}


def _show_only(fs, scene):
    """The clock settings of a scene that's a timeline doing nothing but show things ([] when it sets none). Stops
    the build otherwise."""
    ev = Evfl(fs.read(f"Event/EventFlow/{scene}.bfevfl.zs"))
    if ev.flowcharts or len(ev.timelines) != 1:
        raise SystemExit(f"{scene}: not a single timeline")
    t = ev.timelines[0]
    times = []
    for a in t["actors"]:
        if a["name"].startswith("Dm_"):  # the scene's own stand-ins (Dm_Locator, Dm_Npc_*): gone when it ends
            continue
        bad = [x for x in a["actions"] if not any(s in x for s in SHOW_ONLY)]
        if bad:
            raise SystemExit(f"{scene}: {a['name']} does {bad}, more than showing")
    for c in t["clips"]:
        a = t["actors"][c["actor"]]
        if a["actions"][c["action"]] == "EventTrigger_SetTime":
            p = flat(c.get("params"), {})
            times.append({"actor": a["name"], "action": "EventTrigger_SetTime",
                          "params": {"TimeHour": p["TimeHour"], "TimeMin": p["TimeMin"]}})
    if len(times) > 1:
        raise SystemExit(f"{scene}: sets the clock {len(times)} times")
    return times


def _story_skip(fs, romfs):
    """The story skip's facts: each cut step plays its scene, and a fade-in step of the endings' flow to copy."""
    for base, cuts in STORY_SKIP.items():
        rel, _ = newest(romfs, base)
        by = {e["name"]: e for e in Evfl(fs.read(rel)).flowcharts[0]["events"]}
        for step, scene in cuts.items():
            got = flat(by[step].get("params"), {}).get("EventName")
            if got != scene:
                raise SystemExit(f"{base}:{step} plays {got}, expected {scene}")
    replay = {}  # the item scenes' cuts: what each one has to do again (its clock)
    for base, cuts in STORY_ITEM_SCENES.items():
        for step, scene in cuts.items():
            nodes = _show_only(fs, scene)
            for sub in (f"{scene}_Effect", f"{scene}_Env"):
                if os.path.exists(os.path.join(romfs, "Event", "EventFlow", f"{sub}.bfevfl.zs")):
                    nodes += _show_only(fs, sub)
            if nodes:
                replay.setdefault(base, {})[step] = nodes
    fade_in = {}
    for base in STORY_SKIP_LOAD_WAIT:
        rel, _ = newest(romfs, base)
        fc = Evfl(fs.read(rel)).flowcharts[0]
        fade_in[base] = next((e["name"] for e in fc["events"] if e.get("actor") is not None and "action" in e
                              and fc["actors"][e["actor"]]["name"] == "UISystemActor"
                              and fc["actors"][e["actor"]]["actions"][e["action"]] == "EventEventFadeIn"
                              and flat(e.get("params"), {}).get("Length") == 1), None)
        if fade_in[base] is None:
            raise SystemExit(f"{base}: no one-frame fade-in to copy")
    medals = {}
    for base in STORY_MEDALS:
        _, versions = newest(romfs, base)
        found = [_medal_cut(fs, base, f"Event/EventFlow/{v}") for v in versions]
        if any(f != found[0] for f in found[1:]):
            raise SystemExit(f"{base}: the versions {versions} differ around the white screen")
        medals[base] = found[0]
    talks = {}
    for base, (steps, to) in STORY_TALKS.items():
        _, versions = newest(romfs, base)
        for v in versions:
            fc = Evfl(fs.read(f"Event/EventFlow/{v}")).flowcharts[0]
            by = {e["name"]: e for e in fc["events"]}
            for k, (step, line) in enumerate(steps):
                after = steps[k + 1][0] if k + 1 < len(steps) else to
                got = str(flat(by[step].get("params"), {}).get("MessageId")).split(":")[-1]
                nxt = fc["events"][by[step]["next"]]["name"]
                if (got, nxt) != (line, after):
                    raise SystemExit(f"{v}:{step} says {got} and leads to {nxt}, expected {line} and {after}")
        talks[base] = {"flowchart": base, "steps": [list(x) for x in steps], "to": to}
    dungeons = {}
    for key, x in STORY_DUNGEONS.items():
        rel, _ = newest(romfs, x["file"])
        fc = Evfl(fs.read(rel)).flowcharts[0]
        by = {e["name"]: e for e in fc["events"]}
        for step, want in x["expect"].items():
            got = flat(by[step].get("params"), {})
            if any(got.get(k) != v for k, v in want.items()):
                raise SystemExit(f"{x['file']}:{step} has {got}, expected {want}")
        for step in x.get("songs", []):  # the plan goes on after them
            if step_info(fc, by[step])["next"] is not None:
                raise SystemExit(f"{x['file']}:{step} goes on to another step")
        dungeons[key] = {k: v for k, v in x.items() if k != "expect"}
    for rel, actor, flag, negated in STORY_DUNGEON_MAPS:
        y, _ = byml_load(fs.read(rel), allow_big=True)
        if not any(a.get("Gyaml") == actor and (a.get("Presence") or {}).get("FlagName") == flag
                   and bool((a.get("Presence") or {}).get("IsNegation")) == negated for a in y.get("Actors") or []):
            raise SystemExit(f"{rel}: no {actor} that {flag} holds")
    return {"files": STORY_SKIP, "medals": medals, "talks": talks, "load_wait": {k: list(v) for k, v in STORY_SKIP_LOAD_WAIT.items()},
            "fade_in": fade_in, "owls": list(STORY_SKIP_OWLS),
            "new_file": list(STORY_SKIP_TEMPLE) + [STORY_SHIELD_LESSON], "replay": replay,
            "dungeons": {"steps": dungeons, "new_file": STORY_DUNGEON_NEW_FILE, "always": STORY_DUNGEON_ALWAYS}}


def main(romfs, vanilla=None):
    fs = Romfs(romfs, vanilla or os.path.join(HERE, "original"))
    out = {"_about": "Built by tools/rando/parity/_extras_story_build.py from the game files; read by "
                     "extras_story.py.",
           "hooks": {}, "entries": ENTRIES, "actors": {}}
    for base, steps in HOOKS.items():
        rel, versions = newest(romfs, base)
        if len(versions) != 1:
            raise SystemExit(f"{base}: {versions}: the plugin edits one version only, check the step names")
        fc = Evfl(fs.read(rel)).flowcharts[0]
        by = {e["name"]: e for e in fc["events"]}
        out["hooks"][base] = {"flowchart": fc["name"], "steps": {}}
        out["actors"][base] = [a["name"] for a in fc["actors"]]
        for name, want in steps.items():
            e = by.get(name)
            if e is None:
                raise SystemExit(f"{base}: no step {name}")
            info = step_info(fc, e)
            if not info["kind"].startswith(want):
                raise SystemExit(f"{base}:{name} is {info['kind']}, expected {want}")
            out["hooks"][base]["steps"][name] = info
        for ep, first in ENTRIES.get(base, {}).items():
            got = fc["events"][fc["entry_points"][ep]["main"]]["name"]
            if got != first:
                raise SystemExit(f"{base}: entry {ep} starts at {got}, expected {first}")
    out["gamedata"] = _flags(fs)
    out["placements"] = _placements(fs)
    out["ainb"] = _ainb(fs)
    out["anchors"] = _anchors(fs)
    out["text"] = _text(fs, romfs)
    out["intros"] = _intros(fs, romfs)
    out["story_skip"] = _story_skip(fs, romfs)
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"wrote {OUT}: {sum(len(v['steps']) for v in out['hooks'].values())} hook steps, "
          f"{len(out['gamedata'])} flags, {len(out['placements'])} placements, "
          f"{sum(len(v) for v in out['ainb'].values())} AINB edits, {len(out['text']['languages'])} languages, "
          f"{len(out['intros']['new_file'])} + {len(out['intros']['edits'])} area intros")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(*sys.argv[1:])
