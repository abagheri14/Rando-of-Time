"""Honest NPC Rewards and NPCs Reveal Shuffled Rewards, for the extras_hints
plugin.

The minigame hosts and reward NPCs name their vanilla prize all over the place ("I'll give you a Piece of Heart!",
Dampé's Hookshot, the Skulltula kids explaining the wallet). Once the prize is shuffled that's a lie. With
remake_honest_npc_rewards those lines say "a mystery item" until you've earned the prize, then name what the seed put
there. remake_npcs_reveal_rewards (needs the first one) names the real prize from the start.

How a line gets rewritten: only the page (or pages) that talk about the prize get swapped for a short page of ours,
and every other page stays the game's own, in every language. Our pages are sentence frames I wrote for each language
the game ships (FRAMES below), with the item named by the game's own name in that language (extras_hints.item_name,
the same names the hints use). They put the item after a colon ("Your reward: Hookshot!") so no language has to bend
a noun to fit. If a language splits a line into a different number of pages than English does, that whole line
becomes our frame instead, so nothing ever points at the wrong page.

Rules:
- "before" lines (the pitch, before you win) say "a mystery item", or the real prize with the reveal setting.
- "after" lines (once you've won) name the real prize. If the spot still holds its own vanilla item they're left
  alone, unless that item is progressive (which tier you get depends on what you own).
- A spot the seed doesn't shuffle keeps its text.
- An Ice Trap is named as what it's dressed up as (OoTR's looks_like_item).
- Ammo is named as it is. Without its container the get turns it into a Blue Rupee
  (remake_ammo_without_container), and the get window says so.
- Another player's item (Archipelago) is named for them, like the hints do.
- Sheik's Forest Temple lines send you to Kakariko for "the tool guarded by the Sheikah" (the Hookshot from Dampé's
  race). When the race holds something else she just says you'll need a certain tool.
- Mido's sign says his chests hold rupees. It says "what's in the chests" instead, or lists them with the reveal.
Lines another setting already rewrites (remake_extra_hints, the scrub and loach hints) keep that setting's text,
since those already name the real prize. The pond owner's two prize lines are ours though, with Any Fish Wins
worked in, and so is Granny's offer when merchant prices change it: ours says her new price too.

The Goron kid who hides a Deku Stick talks about GC Lower Staircase Pot 1. The
game's own scene logic (GoronCity_Child_Prefab_c44b) sets his "pot broke" flag from that pot, the one drops.py ties to
his scene (COPIES_SCENE_ONLY). The Darunia pots aren't his: those three are in Darunia's room.
Left alone on purpose: the Kokiri training kid's "the sword that was hidden back there" lines only play while you hold
the Kokiri Sword, and Dampé's "grab the target with your Hookshot" tip is about the race course, not the prize.

The vanilla text of every line is in data/rando/prize_text.json, built by
`python tools/rando/parity/_prize_text.py ROMFS` (the game files, with ./original copies winning).
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DATA = os.path.join(HERE, "data", "rando", "prize_text.json")
PAGE = "{tag:0,4}"
SETTING = "remake_honest_npc_rewards"
REVEAL = "remake_npcs_reveal_rewards"
NOTE = "remake_honest_npc_rewards"
BEFORE, AFTER = "before", "after"


def F(frame, what=None, n=0):
    """A page of ours: frame name, the reward frame's {what} phrase (or None), which of the entry's spots it names."""
    return (frame, what, n)


# Files
TALON = "EventFlowMsg/Npc_Hylia_Talon_Child.msbt"
DAMPE = "EventFlowMsg/Npc_Hylia_Dampe_002.msbt"
TOUR = "EventFlowMsg/Npc_Hylia_Dampe_001.msbt"
BOWL = "EventFlowMsg/Npc_Hylia_067_Shop_Child.msbt"
FISHING = "EventFlowMsg/MiniGame_Fishing.msbt"
DIN = "EventFlowMsg/Dm_FairyFountain_Din.msbt"
SIGNS = "EventFlowMsg/SignboardWood.msbt"
SHEIK = "EventFlowMsg/Npc_Hylia_Sheik_Adult.msbt"
GORON_KID = "EventFlowMsg/Npc_Goron_004_Child.msbt"
MIDO_SIGN = "KokiriForest_021"
MIDO_LOCS = ("KF Midos Top Left Chest", "KF Midos Top Right Chest", "KF Midos Bottom Left Chest",
             "KF Midos Bottom Right Chest")
DAMPE_RACE = "Graveyard Dampe Race Hookshot Chest"
HOOKSHOT = ("Progressive Hookshot", "Hookshot")

# (spots, file, [(label, phase, layout[, fallback layout])]). A layout lists the message's pages in order: a number
# keeps that vanilla page (English numbering), an F(...) is a page of ours. The fallback (default: our pages alone)
# is for a language that splits the line differently.
ENTRIES = [
    (("LLR Talons Chickens",), TALON, [
        ("Talk_29", BEFORE, [F("reward", "win")]),
        ("Talk_28", BEFORE, [F("come_again")]),
        ("Talk_30", BEFORE, [F("reward", "first_win")]),
        ("Talk_09_2", AFTER, [F("given")]),
    ]),
    ((DAMPE_RACE,), DAMPE, [
        ("Talk_14", BEFORE, [F("tease")]),
        ("Talk_15", BEFORE, [F("wow")]),
        ("Talk_16", BEFORE, [F("treasure")]),
        ("Talk_17", BEFORE, [2, 3, 4], [F("treasure")]),
        ("Talk_22", BEFORE, [0, F("treasure")]),
        ("Talk_03", AFTER, [0, 1, F("given")]),
        ("Talk_10", AFTER, [F("in_chest"), 1]),
    ]),
    (("Graveyard Dampe Race Freestanding PoH",), DAMPE, [
        ("Talk_42", BEFORE, [0, F("prize")]),
        ("Talk_49", BEFORE, [0, 1, F("prize")]),
    ]),
    (("Market Bombchu Bowling Bombchus",), BOWL, [
        (lb, BEFORE, [F("prize")]) for lb in ("Talk_37", "Talk_36", "Talk_73")]),
    (("Market Bombchu Bowling First Prize",), BOWL, [
        (lb, BEFORE, [F("prize")]) for lb in ("Talk_06", "Talk_22", "Talk_31", "Talk_74")]),
    (("Market Bombchu Bowling Second Prize",), BOWL, [
        (lb, BEFORE, [F("prize")]) for lb in ("Talk_05", "Talk_30", "Talk_72")]),
    (("Market Shooting Gallery Reward",), "EventFlowMsg/Npc_Hylia_019_Shop_Child.msbt", [
        ("Talk_04", BEFORE, [F("prize")]), ("Talk_23", BEFORE, [F("prize")])]),
    (("Kak Shooting Gallery Reward",), "EventFlowMsg/Npc_Hylia_019_Shop_Adult.msbt", [
        ("Talk_04", BEFORE, [F("prize")]), ("Talk_05", BEFORE, [F("prize")])]),
    (("Market Treasure Chest Game Reward",), "EventFlowMsg/Npc_Hylia_022_Shop_Child.msbt", [
        ("Talk_04", BEFORE, [0, F("prize"), 2])]),
    (("GF HBA 1000 Points", "GF HBA 1500 Points"), "EventFlowMsg/Npc_Gerudo_008.msbt", [
        ("Talk_16", BEFORE, [F("reward", "points_750", 0), F("reward", "points_1400", 1)])]),
    (("GF HBA 1500 Points",), "EventFlowMsg/Npc_Gerudo_008.msbt", [
        ("Talk_17", BEFORE, [F("reward", "points_1400")]),
        ("Talk_07_3", BEFORE, [F("reward", "better_record"), 1])]),
    (("LH Child Fishing",), FISHING, [("Talk_153", BEFORE, [F("reward", "fish_50")])]),
    (("LH Adult Fishing",), FISHING, [("Talk_154", BEFORE, [F("reward", "fish_60")])]),
    (("ZR Frogs Bug Game",), "EventFlowMsg/MiniGame_FrogTenors.msbt", [
        ("Talk_19", BEFORE, [0, 1, F("reward", "frogs_full")])]),
    (("ZD Diving Minigame",), "EventFlowMsg/MiniGame_Diving.msbt", [
        ("Talk_67", AFTER, [F("given"), 2]),
        ("Talk_08", AFTER, [0, F("given")]),
        ("Talk_14", BEFORE, [0, 2, F("reward", "dive")]),
        ("Talk_57", BEFORE, [F("prize")]),
        ("Talk_16", BEFORE, [0, 1, 2, F("reward", "dive")]),
        ("Talk_18", BEFORE, [0, 1, F("reward", "dive")]),
        ("Talk_21", BEFORE, [0, F("prize")]),
        ("Talk_64", BEFORE, [0, F("prize"), 2]),
    ]),
    (("Market 10 Big Poes",), "EventFlowMsg/Npc_Hylia_048_BottleShop.msbt", [
        ("Talk_63", BEFORE, [F("reward", "sell_enough")])]),
    (("Kak Anju as Child",), "EventFlowMsg/Npc_Hylia_049_Child.msbt", [
        ("Talk_07", BEFORE, [F("reward", "cuccos")]),
        ("Talk_12", BEFORE, [0, 1, F("reward", "cuccos")]),
        ("Talk_21", BEFORE, [0, F("reward", "cuccos"), 2]),
    ]),
    (("GC Rolling Goron as Child",), "EventFlowMsg/Npc_Goron_006_Child.msbt", [("Talk_06", AFTER, [0, F("given")])]),
    (("GC Rolling Goron as Adult",), "EventFlowMsg/SageOfFire.msbt", [("Talk_0028_2", AFTER, [F("given")])]),
    (("GC Rolling Goron as Adult",), "EventFlowMsg/Npc_Goron_DaruniaJr_Adult.msbt", [
        (lb, AFTER, [F("given")]) for lb in ("Talk_0003", "Talk_0027", "Talk_0028", "Talk_0032")]),
    (("Graveyard Dampe Gravedigging Tour",), TOUR, [("Talk_26", AFTER, [0, F("treasure"), 2])]),
    (("Kak 10 Gold Skulltula Reward",), "EventFlowMsg/Npc_Hylia_029.msbt", [
        ("Talk_12", AFTER, [F("ask_about")]),
        ("Talk_13", AFTER, [F("given")]),
        ("Talk_17", AFTER, [F("use_well")]),
        ("Talk_18", AFTER, [F("use_well")]),
        ("Talk_19", AFTER, [F("use_well")]),
    ]),
    (("Kak 30 Gold Skulltula Reward",), "EventFlowMsg/Npc_Hylia_029.msbt", [
        ("Talk_15", AFTER, [F("given")]), ("Talk_16", AFTER, [F("ask_about")])]),
    (("Kak 20 Gold Skulltula Reward",), "EventFlowMsg/Npc_Hylia_028.msbt", [
        ("Talk_01", AFTER, [F("use_well")]),
        ("Talk_02", AFTER, [F("use_well")]),
        ("Talk_03", AFTER, [F("use_well")]),
        ("Talk_08", AFTER, [F("use_well")]),
        ("Talk_10", AFTER, [F("use_well")]),
        ("Talk_11", AFTER, [F("ask_about")]),
        ("Talk_14", AFTER, [F("given")]),
    ]),
    (("Kak 30 Gold Skulltula Reward",), "EventFlowMsg/Npc_Hylia_027.msbt", [
        ("Talk_05", AFTER, [F("given"), 1, 2]),
        ("Talk_06", AFTER, [F("ask_about")]),
        ("Talk_14", AFTER, [F("ask_about")]),
    ]),
    (("Kak 40 Gold Skulltula Reward",), "EventFlowMsg/Npc_Hylia_026.msbt", [
        ("Talk_05", AFTER, [F("use_well")]),
        ("Talk_06", AFTER, [F("use_well")]),
        ("Talk_09", AFTER, [F("ask_about")]),
        ("Talk_14", AFTER, [F("ask_about")]),
    ]),
    (("Gerudo Training Ground Maze Path Final Chest",), "EventFlowMsg/Npc_Gerudo_004.msbt", [
        ("Talk_15", AFTER, [0, F("given")]),
        ("Talk_22", AFTER, [F("given")]),
        ("Talk_24", AFTER, [0, F("given"), 2, 3, 4, 5]),
    ]),
    (("Gerudo Training Ground Maze Path Final Chest",), "EventFlowMsg/Npc_Gerudo_009.msbt", [
        ("Talk_09", AFTER, [F("given"), 2]),
        ("Talk_10", AFTER, [0, F("given")]),
        ("Talk_12", AFTER, [0], [F("given")]),
    ]),
    (("Deku Theater Skull Mask",), "EventFlowMsg/SubEvent_ForestStage.msbt", [("Talk_01", AFTER, [0, F("given")])]),
    (("Deku Theater Mask of Truth",), "EventFlowMsg/SubEvent_ForestStage.msbt", [("Talk_02", AFTER, [0, F("given")])]),
    (("KF Kokiri Sword Chest",), "EventFlowMsg/Npc_Kokiri_006_Child.msbt", [
        ("Talk_21", BEFORE, [F("hidden_here"), 1])]),
    (("KF Kokiri Sword Chest",), SIGNS, [("KokiriForest_014", BEFORE, [0, F("reward", "big_rock")])]),
    (("HF Deku Scrub Grotto",), "EventFlowMsg/Enemy_Event.msbt", [
        ("Enemy_Scrub_Business_Secret_07", AFTER, [0, F("sold_out"), 2]),
        ("Enemy_Scrub_Business_Secret_10", AFTER, [F("sold_out"), 1]),
        ("Enemy_Scrub_Business_Secret_11", AFTER, [0, 1, F("sold_out")]),
    ]),
    (("GC Darunias Joy",), "EventFlowMsg/Get_StoneOfFire.msbt", [
        ("DodongoCavernOpne_Talk_01", AFTER, [F("given"), 1])]),
    (("GC Medigoron",), "EventFlowMsg/Npc_Goron_Medigoron_Adult.msbt", [
        ("Talk_01", BEFORE, [F("for_sale")]),
        ("Talk_09", BEFORE, [F("for_sale")]),
        ("Talk_17", BEFORE, [F("for_sale")]),
        ("Talk_07", AFTER, [F("sold_all")]),
    ]),
    (("Market Potion Shop Free Bottle",), "EventFlowMsg/Npc_Hylia_020_Shop_Child.msbt", [
        ("Talk_110", BEFORE, [0, F("bottle_gift")]),
        ("Talk_113", BEFORE, [F("bottle_gift")]),
        ("Talk_103", AFTER, [F("catch_bug")]),
        ("Talk_106", AFTER, [F("catch_bug")]),
        ("Talk_115", AFTER, [F("catch_bug")]),
    ]),
    (("Market Potion Shop Red Potion",), "EventFlowMsg/Npc_Hylia_020_Shop_Child.msbt", [
        ("Talk_118", AFTER, [F("given")])]),
    (("DMT Great Fairy Reward",), DIN, [("Dm_FairyFountain_Din_0006_01", AFTER, [0, F("fairy_gift")])]),
    (("HC Great Fairy Reward",), DIN, [("Dm_FairyFountain_Din_0008", BEFORE, [F("sister")])]),
    (("ZF Great Fairy Reward",), DIN, [("Dm_FairyFountain_Din_0009", BEFORE, [F("sister")])]),
    (("DMC Great Fairy Reward",), DIN, [("Dm_FairyFountain_Din_0010", BEFORE, [F("sister")])]),
    (("Colossus Great Fairy Reward",), DIN, [("Dm_FairyFountain_Din_0011", BEFORE, [F("sister")])]),
    (("OGC Great Fairy Reward",), DIN, [
        ("Dm_FairyFountain_Din_0012", BEFORE, [F("sister")]),
        ("Dm_FairyFountain_Din_0019", BEFORE, [F("sister"), 2]),
    ]),
    (("HC Great Fairy Reward",), "EventFlowMsg/Dm_FairyFountain_Power.msbt", [
        ("Dm_FairyFountain_Power_0004", AFTER, [F("fairy_gift")])]),
    (("ZF Great Fairy Reward",), "EventFlowMsg/Dm_FairyFountain_Frore.msbt", [
        ("Dm_FairyFountain_Frore_0004_01", AFTER, [F("fairy_gift")])]),
    (("DMC Great Fairy Reward",), "EventFlowMsg/Dm_FairyFountain_Wisdom.msbt", [
        ("Dm_FairyFountain_Wisdom_0004", AFTER, [F("fairy_gift")])]),
    (("Colossus Great Fairy Reward",), "EventFlowMsg/Dm_FairyFountain_Nayru.msbt", [
        ("Dm_FairyFountain_Nayru_0004", AFTER, [0, F("fairy_gift")])]),
    (("OGC Great Fairy Reward",), "EventFlowMsg/Dm_FairyFountain_Courage.msbt", [
        ("Dm_fairyFountain_Courage_0004", AFTER, [F("fairy_gift")])]),
    (("ZD King Zora Thawed",), "EventFlowMsg/SageOfWater.msbt", [
        ("KingZora_Talk_37", AFTER, [0, F("given")]),
        ("KingZora_Talk_55", AFTER, [0, F("given")]),
    ]),
    (("Kak Granny Buy Blue Potion",), "EventFlowMsg/Npc_Hylia_053_Adult.msbt", [
        ("Talk_100", BEFORE, [0], [F("for_sale")]),
        ("Talk_101", BEFORE, [F("for_sale_price")]),
    ]),
    (("DMT Biggoron",), "EventFlowMsg/Npc_Goron_Biggoron_Adult.msbt", [
        ("Talk_11", AFTER, [F("given")]),
        ("Talk_300", BEFORE, [F("working")]),
        ("Talk_304", BEFORE, [F("working")]),
    ]),
    (("GC Lower Staircase Pot 1",), GORON_KID, [
        ("Talk_04", BEFORE, [F("stash")]),
        ("Near_03", BEFORE, [F("hiding_place")]),
        ("Talk_52", AFTER, [F("hidden")]),
    ]),
]
# Sheik's Forest Temple lines (only when Dampé's race holds something other than the Hookshot)
SHEIK_LINES = [("Talk_00", [0, F("tool"), 3]), ("Talk_01", [F("tool"), 1]), ("Talk_02", [F("tool")]),
               ("Talk_03", [0, F("tool")])]
# Mido's sign: our first page, then his signature
MIDO_LAYOUT = [F("mido"), 1]

# "a mystery item", for each language's sentence frames (_hints_extra.LANG keys)
MYSTERY = {
    "en": "a mystery item", "de": "ein geheimnisvoller Gegenstand", "fr": "un objet mystère",
    "es": "un objeto misterioso", "it": "un oggetto misterioso", "nl": "een mysterieus voorwerp",
    "pt": "um item misterioso", "pl": "tajemniczy przedmiot", "ru": "загадочный предмет", "ja": "ナゾの アイテム",
    "ko": "수수께끼의 아이템", "zh_cn": "神秘道具", "zh_tw": "神秘道具",
}
# The frames. {item} is the highlighted item name, {what} a plain phrase (WHAT), {area} a highlighted place name.
FRAMES = {
    "prize": {
        "en": "The prize: {item}!", "de": "Der Preis: {item}!", "fr": "Le prix : {item} !",
        "es": "El premio: ¡{item}!", "it": "Il premio: {item}!", "nl": "De prijs: {item}!",
        "pt": "O prêmio: {item}!", "pl": "Nagroda: {item}!", "ru": "Приз: {item}!", "ja": "賞品は {item}！",
        "ko": "상품은 {item}!", "zh_cn": "奖品是{item}！", "zh_tw": "獎品是{item}！"},
    "given": {
        "en": "Your reward: {item}!", "de": "Deine Belohnung: {item}!", "fr": "Ta récompense : {item} !",
        "es": "Tu recompensa: ¡{item}!", "it": "La tua ricompensa: {item}!", "nl": "Je beloning: {item}!",
        "pt": "Sua recompensa: {item}!", "pl": "Twoja nagroda: {item}!", "ru": "Твоя награда: {item}!",
        "ja": "ごほうびは {item}！", "ko": "보상은 {item}!", "zh_cn": "给你的奖励是{item}！",
        "zh_tw": "給你的獎勵是{item}！"},
    "treasure": {
        "en": "My finest treasure: {item}!", "de": "Mein schönster Schatz: {item}!",
        "fr": "Mon plus beau trésor : {item} !", "es": "Mi mayor tesoro: ¡{item}!",
        "it": "Il mio tesoro più prezioso: {item}!", "nl": "Mijn mooiste schat: {item}!",
        "pt": "Meu maior tesouro: {item}!", "pl": "Mój największy skarb: {item}!",
        "ru": "Моё главное сокровище: {item}!", "ja": "とっておきの お宝は {item}！", "ko": "내 최고의 보물은 {item}!",
        "zh_cn": "我最珍贵的宝物是{item}！", "zh_tw": "我最珍貴的寶物是{item}！"},
    "tease": {
        "en": "It's one of a kind...", "de": "Ein echtes Einzelstück...", "fr": "C'est une pièce unique...",
        "es": "Es único en su clase...", "it": "È un pezzo unico...", "nl": "Het is uniek in zijn soort...",
        "pt": "É uma peça única...", "pl": "Jedyny w swoim rodzaju...", "ru": "Единственный в своём роде...",
        "ja": "世界に ひとつだけの…", "ko": "세상에 하나뿐인…", "zh_cn": "世上独一无二的……", "zh_tw": "世上獨一無二的……"},
    "wow": {
        "en": "What a find!", "de": "Was für ein Fund!", "fr": "Quelle trouvaille !", "es": "¡Menudo hallazgo!",
        "it": "Che scoperta!", "nl": "Wat een vondst!", "pt": "Que achado!", "pl": "Co za znalezisko!",
        "ru": "Вот это находка!", "ja": "すごい 掘り出し物だ！", "ko": "대단한 발견이지!", "zh_cn": "真是了不起的发现！",
        "zh_tw": "真是了不起的發現！"},
    "in_chest": {
        "en": "In that treasure chest: {item}.", "de": "In der Schatztruhe da: {item}.",
        "fr": "Dans ce coffre : {item}.", "es": "En ese cofre: {item}.", "it": "In quello scrigno: {item}.",
        "nl": "In die schatkist: {item}.", "pt": "Naquele baú: {item}.", "pl": "W tamtej skrzyni: {item}.",
        "ru": "В том сундуке: {item}.", "ja": "あの 宝箱の 中身は {item}だ。", "ko": "저 보물 상자에 든 건 {item}.",
        "zh_cn": "那个宝箱里是{item}。", "zh_tw": "那個寶箱裡是{item}。"},
    "come_again": {
        "en": "Come on back for another game anytime!", "de": "Komm jederzeit wieder für noch eine Runde!",
        "fr": "Reviens faire une partie quand tu veux !", "es": "¡Vuelve a jugar cuando quieras!",
        "it": "Torna a giocare quando vuoi!", "nl": "Kom gerust nog eens spelen!",
        "pt": "Volte para jogar de novo quando quiser!", "pl": "Wpadaj na kolejną rundę, kiedy zechcesz!",
        "ru": "Заходи сыграть ещё в любое время!", "ja": "また いつでも 遊びに来な！", "ko": "언제든 또 놀러 와!",
        "zh_cn": "随时再来玩吧！", "zh_tw": "隨時再來玩吧！"},
    "ask_about": {
        "en": "Your reward: {item}!\nWant me to tell you about it?",
        "de": "Deine Belohnung: {item}!\nSoll ich dir mehr darüber erzählen?",
        "fr": "Ta récompense : {item} !\nTu veux que je t'en parle ?",
        "es": "Tu recompensa: ¡{item}!\n¿Quieres que te hable de ello?",
        "it": "La tua ricompensa: {item}!\nVuoi che te ne parli?",
        "nl": "Je beloning: {item}!\nZal ik je er meer over vertellen?",
        "pt": "Sua recompensa: {item}!\nQuer que eu te conte sobre isso?",
        "pl": "Twoja nagroda: {item}!\nOpowiedzieć ci o tym?", "ru": "Твоя награда: {item}!\nРассказать тебе о ней?",
        "ja": "ごほうびは {item}！\n説明してあげようか？", "ko": "보상은 {item}!\n설명해 줄까?",
        "zh_cn": "给你的奖励是{item}！\n要我给你讲讲吗？", "zh_tw": "給你的獎勵是{item}！\n要我跟你說說嗎？"},
    "use_well": {
        "en": "Put it to good use!", "de": "Setz es gut ein!", "fr": "Fais-en bon usage !", "es": "¡Dale un buen uso!",
        "it": "Fanne buon uso!", "nl": "Gebruik het goed!", "pt": "Faça bom uso disso!",
        "pl": "Zrób z tego dobry użytek!", "ru": "Используй это с умом!", "ja": "うまく 使ってね！", "ko": "잘 써 줘!",
        "zh_cn": "好好利用吧！", "zh_tw": "好好利用吧！"},
    "hidden_here": {
        "en": "Something's hidden around here: {item}.", "de": "Hier in der Nähe ist etwas versteckt: {item}.",
        "fr": "Quelque chose est caché par ici : {item}.", "es": "Hay algo escondido por aquí: {item}.",
        "it": "Qui intorno c'è qualcosa di nascosto: {item}.", "nl": "Hier ergens ligt iets verstopt: {item}.",
        "pt": "Tem algo escondido por aqui: {item}.", "pl": "Coś jest tu ukryte: {item}.",
        "ru": "Здесь кое-что спрятано: {item}.", "ja": "このあたりに 隠されているのは {item}。",
        "ko": "이 근처에 숨겨진 건 {item}.", "zh_cn": "这附近藏着{item}。", "zh_tw": "這附近藏著{item}。"},
    "sold_out": {
        "en": "My last sale: {item}.\nA little fairy bought it up.",
        "de": "Mein letzter Verkauf: {item}.\nEine kleine Fee hat es gekauft.",
        "fr": "Ma dernière vente : {item}.\nUne petite fée me l'a acheté.",
        "es": "Mi última venta: {item}.\nSe lo llevó un hada pequeña.",
        "it": "La mia ultima vendita: {item}.\nL'ha comprato una piccola fata.",
        "nl": "Mijn laatste verkoop: {item}.\nEen kleine fee heeft het gekocht.",
        "pt": "Minha última venda: {item}.\nUma fadinha comprou.", "pl": "Ostatnia sprzedaż: {item}.\nKupiła to mała wróżka.",
        "ru": "Последняя продажа: {item}.\nЭто купила маленькая фея.",
        "ja": "最後に 売れたのは {item}。\n小さな 妖精が 買っていったよ。", "ko": "마지막으로 팔린 건 {item}.\n작은 요정이 사 갔어.",
        "zh_cn": "最后卖掉的是{item}。\n被一个小妖精买走了。", "zh_tw": "最後賣掉的是{item}。\n被一個小妖精買走了。"},
    "sold_all": {
        "en": "That was all I had to sell!", "de": "Das war alles, was ich zu verkaufen hatte!",
        "fr": "C'était tout ce que j'avais à vendre !", "es": "¡Era todo lo que tenía para vender!",
        "it": "Era tutto ciò che avevo da vendere!", "nl": "Dat was alles wat ik te koop had!",
        "pt": "Era tudo o que eu tinha para vender!", "pl": "To było wszystko, co miałem na sprzedaż!",
        "ru": "Больше мне продать нечего!", "ja": "売り物は これで 全部だ！", "ko": "팔 물건은 그게 다였어!",
        "zh_cn": "能卖的就这些了！", "zh_tw": "能賣的就這些了！"},
    "bottle_gift": {
        "en": "Here, take this: {item}!\nNow please, catch that bug!",
        "de": "Hier, nimm das: {item}!\nUnd jetzt fang bitte den Käfer!",
        "fr": "Tiens, prends ça : {item} !\nEt maintenant, attrape cet insecte !",
        "es": "Toma, esto es para ti: ¡{item}!\n¡Ahora atrapa a ese bicho, por favor!",
        "it": "Ecco, prendi questo: {item}!\nOra, ti prego, cattura quell'insetto!",
        "nl": "Hier, neem dit: {item}!\nVang nu alsjeblieft dat insect!",
        "pt": "Tome, pegue isto: {item}!\nAgora, por favor, capture aquele inseto!",
        "pl": "Proszę, weź to: {item}!\nA teraz złap tego robaka!",
        "ru": "Вот, возьми: {item}!\nА теперь, прошу, поймай того жука!",
        "ja": "これを どうぞ: {item}！\nさあ 虫を 捕まえてください！", "ko": "이걸 받아 줘: {item}!\n자, 그 벌레를 잡아 줘!",
        "zh_cn": "请收下这个：{item}！\n现在拜托你去抓住那只虫子！", "zh_tw": "請收下這個：{item}！\n現在拜託你去抓住那隻蟲子！"},
    "catch_bug": {
        "en": "Please catch that runaway bug!", "de": "Bitte fang den entlaufenen Käfer!",
        "fr": "Attrape cet insecte fugitif, je t'en prie !", "es": "¡Atrapa a ese bicho fugitivo, por favor!",
        "it": "Ti prego, cattura quell'insetto fuggitivo!", "nl": "Vang alsjeblieft dat ontsnapte insect!",
        "pt": "Por favor, capture aquele inseto fugitivo!", "pl": "Złap proszę tego zbiegłego robaka!",
        "ru": "Прошу, поймай сбежавшего жука!", "ja": "逃げた 虫を 捕まえてください！", "ko": "도망친 벌레를 잡아 줘!",
        "zh_cn": "请抓住那只逃跑的虫子！", "zh_tw": "請抓住那隻逃跑的蟲子！"},
    "fairy_gift": {
        "en": "My gift: {item}!\nUse it well on your journey.", "de": "Mein Geschenk: {item}!\nNutze es gut auf deiner Reise.",
        "fr": "Mon présent : {item} !\nFais-en bon usage durant ta quête.",
        "es": "Mi regalo: ¡{item}!\nÚsalo bien en tu viaje.", "it": "Il mio dono: {item}!\nUsalo bene durante il tuo viaggio.",
        "nl": "Mijn geschenk: {item}!\nGebruik het goed op je reis.", "pt": "Meu presente: {item}!\nUse-o bem em sua jornada.",
        "pl": "Mój dar: {item}!\nWykorzystaj go dobrze w podróży.", "ru": "Мой дар: {item}!\nПусть он пригодится тебе в пути.",
        "ja": "わたしからの 贈り物は {item}！\n旅に 役立てるのですよ。", "ko": "나의 선물은 {item}!\n여행에 잘 쓰도록 하렴.",
        "zh_cn": "我的礼物是{item}！\n在旅途中好好利用吧。", "zh_tw": "我的禮物是{item}！\n在旅途中好好利用吧。"},
    "sister": {
        "en": "Find my sister: {area}.\nHer gift: {item}.", "de": "Finde meine Schwester: {area}.\nIhr Geschenk: {item}.",
        "fr": "Trouve ma sœur : {area}.\nSon présent : {item}.", "es": "Busca a mi hermana: {area}.\nSu regalo: {item}.",
        "it": "Trova mia sorella: {area}.\nIl suo dono: {item}.", "nl": "Zoek mijn zus: {area}.\nHaar geschenk: {item}.",
        "pt": "Encontre minha irmã: {area}.\nO presente dela: {item}.",
        "pl": "Odnajdź moją siostrę: {area}.\nJej dar: {item}.", "ru": "Найди мою сестру: {area}.\nЕё дар: {item}.",
        "ja": "わたしの 妹は {area}に います。\n妹からの 贈り物は {item}。", "ko": "내 동생은 {area}에 있단다.\n동생의 선물은 {item}.",
        "zh_cn": "我的妹妹在{area}。\n她的礼物是{item}。", "zh_tw": "我的妹妹在{area}。\n她的禮物是{item}。"},
    "working": {
        "en": "Still in the works: {item}.\nYou can't rush greatness!", "de": "Noch in Arbeit: {item}.\nGroßes braucht seine Zeit!",
        "fr": "Encore en chantier : {item}.\nOn ne presse pas un chef-d'œuvre !",
        "es": "Aún en proceso: {item}.\n¡Las obras maestras llevan su tiempo!",
        "it": "Ancora in lavorazione: {item}.\nI capolavori richiedono tempo!",
        "nl": "Nog in de maak: {item}.\nMeesterwerk kost tijd!", "pt": "Ainda em produção: {item}.\nObras-primas levam tempo!",
        "pl": "Wciąż w robocie: {item}.\nArcydzieło wymaga czasu!", "ru": "Ещё в работе: {item}.\nШедевр не терпит спешки!",
        "ja": "まだ 仕上げ中: {item}。\n傑作は あせっちゃ ダメだゴロ～！", "ko": "아직 작업 중이다: {item}.\n걸작은 서두를 수 없다고로~!",
        "zh_cn": "还在打造中：{item}。\n杰作可急不得啊！", "zh_tw": "還在打造中：{item}。\n傑作可急不得啊！"},
    "stash": {
        "en": "I've got something hidden around here: {item}!", "de": "Ich hab hier was versteckt: {item}!",
        "fr": "J'ai caché quelque chose par ici : {item} !", "es": "Tengo algo escondido por aquí: ¡{item}!",
        "it": "Ho nascosto qualcosa qui intorno: {item}!", "nl": "Ik heb hier iets verstopt: {item}!",
        "pt": "Escondi uma coisa por aqui: {item}!", "pl": "Ukryłem tu coś: {item}!", "ru": "Я тут кое-что спрятал: {item}!",
        "ja": "オラの かくしものは {item}！", "ko": "이 근처에 숨겨 둔 게 있어: {item}!",
        "zh_cn": "我在这附近藏了东西：{item}！", "zh_tw": "我在這附近藏了東西：{item}！"},
    "hiding_place": {
        "en": "My hidin' place...", "de": "Mein Versteck...", "fr": "Ma cachette...", "es": "Mi escondite...",
        "it": "Il mio nascondiglio...", "nl": "Mijn schuilplaats...", "pt": "Meu esconderijo...", "pl": "Moja kryjówka...",
        "ru": "Мой тайник...", "ja": "オラの ヒミツの かくしばしょ…", "ko": "내 비밀 장소…", "zh_cn": "我藏东西的地方……",
        "zh_tw": "我藏東西的地方……"},
    "hidden": {
        "en": "That's what I hid: {item}!", "de": "Das hatte ich versteckt: {item}!",
        "fr": "C'est ce que j'avais caché : {item} !", "es": "Eso es lo que escondí: ¡{item}!",
        "it": "È quello che avevo nascosto: {item}!", "nl": "Dat had ik verstopt: {item}!",
        "pt": "Foi isso que eu escondi: {item}!", "pl": "To właśnie ukryłem: {item}!", "ru": "Это я спрятал: {item}!",
        "ja": "オラが かくしてた {item}…！！", "ko": "내가 숨겨 둔 {item}…!!", "zh_cn": "那是我藏的{item}！",
        "zh_tw": "那是我藏的{item}！"},
    "tool": {
        "en": "You will need a certain tool...\nwhere it lies now, I cannot say.",
        "de": "Du wirst ein bestimmtes Werkzeug brauchen...\nWo es heute liegt, kann ich nicht sagen.",
        "fr": "Il te faudra un certain outil...\nOù il se trouve, je ne saurais le dire.",
        "es": "Necesitarás cierta herramienta...\nDónde está ahora, no sabría decirlo.",
        "it": "Ti servirà un certo strumento...\nDove si trovi ora, non saprei dirlo.",
        "nl": "Je hebt een bepaald werktuig nodig...\nWaar het nu ligt, kan ik niet zeggen.",
        "pt": "Você vai precisar de certa ferramenta...\nOnde ela está agora, não sei dizer.",
        "pl": "Będziesz potrzebować pewnego narzędzia...\nGdzie teraz jest, nie potrafię powiedzieć.",
        "ru": "Тебе понадобится одна вещь...\nГде она сейчас, я не знаю.",
        "ja": "ある 道具が 必要になる…\nそれが 今 どこに あるかは わからない。",
        "ko": "어떤 도구가 필요할 거야…\n그게 지금 어디 있는지는 나도 모른다.",
        "zh_cn": "你会需要某件道具……\n它如今在哪里，我也说不清。", "zh_tw": "你會需要某件道具……\n它如今在哪裡，我也說不清。"},
    "mido": {
        "en": "Help yourself to what's in the treasure chests.\nYou're welcome!",
        "de": "Bedien dich ruhig an den Schatztruhen.\nGern geschehen!",
        "fr": "Sers-toi dans les coffres au trésor.\nDe rien !", "es": "Sírvete lo que hay en los cofres.\n¡De nada!",
        "it": "Prendi pure ciò che c'è negli scrigni.\nPrego!", "nl": "Neem gerust wat er in de schatkisten zit.\nGraag gedaan!",
        "pt": "Pode pegar o que tem nos baús.\nDe nada!", "pl": "Częstuj się tym, co jest w skrzyniach.\nNie ma za co!",
        "ru": "Бери, что найдёшь в сундуках.\nНе за что!", "ja": "宝箱の 中身は 好きに 持っていけ。\n礼は いらないぜ！",
        "ko": "보물 상자 안에 든 건 마음대로 가져가.\n천만에!", "zh_cn": "宝箱里的东西随便拿吧。\n不用谢！",
        "zh_tw": "寶箱裡的東西隨便拿吧。\n不用謝！"},
    "mido_reveal": {
        "en": "In the treasure chests: {item}.\nHelp yourself!", "de": "In den Schatztruhen: {item}.\nBedien dich!",
        "fr": "Dans les coffres : {item}.\nSers-toi !", "es": "En los cofres: {item}.\n¡Sírvete!",
        "it": "Negli scrigni: {item}.\nServiti pure!", "nl": "In de schatkisten: {item}.\nNeem maar!",
        "pt": "Nos baús: {item}.\nPode pegar!", "pl": "W skrzyniach: {item}.\nCzęstuj się!",
        "ru": "В сундуках: {item}.\nБери!", "ja": "宝箱の 中身は {item}。\n好きに 持っていけ！",
        "ko": "보물 상자 안에는 {item}.\n마음대로 가져가!", "zh_cn": "宝箱里有{item}。\n随便拿吧！",
        "zh_tw": "寶箱裡有{item}。\n隨便拿吧！"},
}
# {what} phrases for the reward frame (_hints_extra.REWARD: "{what}...\nthe reward: {item}!") beyond _hints_extra.WHAT
WHAT = {
    "win": {"en": "Win my game", "de": "Gewinn mein Spiel", "fr": "Gagne à mon jeu", "es": "Gana mi juego",
            "it": "Vinci al mio gioco", "nl": "Win mijn spel", "pt": "Vença meu jogo", "pl": "Wygraj moją grę",
            "ru": "Выиграй в мою игру", "ja": "ゲームに 勝ったら", "ko": "게임에서 이기면", "zh_cn": "赢了我的游戏",
            "zh_tw": "贏了我的遊戲"},
    "first_win": {"en": "Your first win", "de": "Dein erster Sieg", "fr": "Ta première victoire",
                  "es": "Tu primera victoria", "it": "La tua prima vittoria", "nl": "Je eerste overwinning",
                  "pt": "Sua primeira vitória", "pl": "Twoje pierwsze zwycięstwo", "ru": "Твоя первая победа",
                  "ja": "はじめて 勝ったら", "ko": "처음 이기면", "zh_cn": "第一次获胜", "zh_tw": "第一次獲勝"},
    "better_record": {"en": "An even better record", "de": "Ein noch besserer Rekord",
                      "fr": "Un record encore meilleur", "es": "Un récord aún mejor",
                      "it": "Un record ancora migliore", "nl": "Een nog beter record", "pt": "Um recorde ainda melhor",
                      "pl": "Jeszcze lepszy wynik", "ru": "Ещё лучший результат", "ja": "さらに いい 記録を 出したら",
                      "ko": "더 좋은 기록을 내면", "zh_cn": "创下更好的纪录", "zh_tw": "創下更好的紀錄"},
    "fish_50": {"en": "A fish over 50 cm", "de": "Ein Fisch über 50 cm", "fr": "Un poisson de plus de 50 cm",
                "es": "Un pez de más de 50 cm", "it": "Un pesce di oltre 50 cm", "nl": "Een vis van meer dan 50 cm",
                "pt": "Um peixe com mais de 50 cm", "pl": "Ryba powyżej 50 cm", "ru": "Рыба больше 50 см",
                "ja": "50cmより 大きい 魚", "ko": "50cm보다 큰 물고기", "zh_cn": "超过50厘米的鱼", "zh_tw": "超過50公分的魚"},
    "fish_60": {"en": "A fish over 60 cm", "de": "Ein Fisch über 60 cm", "fr": "Un poisson de plus de 60 cm",
                "es": "Un pez de más de 60 cm", "it": "Un pesce di oltre 60 cm", "nl": "Een vis van meer dan 60 cm",
                "pt": "Um peixe com mais de 60 cm", "pl": "Ryba powyżej 60 cm", "ru": "Рыба больше 60 см",
                "ja": "60cmより 大きい 魚", "ko": "60cm보다 큰 물고기", "zh_cn": "超过60厘米的鱼", "zh_tw": "超過60公分的魚"},
    "any_fish": {"en": "Any fish at all", "de": "Irgendein Fisch", "fr": "N'importe quel poisson",
                 "es": "Cualquier pez", "it": "Un pesce qualsiasi", "nl": "Welke vis dan ook", "pt": "Qualquer peixe",
                 "pl": "Dowolna ryba", "ru": "Любая рыба", "ja": "どんな 魚でも", "ko": "아무 물고기나",
                 "zh_cn": "任何一条鱼", "zh_tw": "任何一條魚"},
    "frogs_full": {"en": "Once we're full", "de": "Wenn wir satt sind", "fr": "Une fois rassasiés",
                   "es": "Cuando estemos llenos", "it": "Quando saremo sazi", "nl": "Als we vol zitten",
                   "pt": "Quando estivermos cheios", "pl": "Gdy się najemy", "ru": "Когда мы наедимся",
                   "ja": "おなかが いっぱいに なったら", "ko": "배가 부르면", "zh_cn": "等我们吃饱了", "zh_tw": "等我們吃飽了"},
    "dive": {"en": "Dive all the way down", "de": "Tauch ganz nach unten", "fr": "Plonge jusqu'au fond",
             "es": "Bucea hasta el fondo", "it": "Tuffati fino in fondo", "nl": "Duik helemaal naar beneden",
             "pt": "Mergulhe até o fundo", "pl": "Zanurkuj na samo dno", "ru": "Нырни до самого дна",
             "ja": "底まで もぐれたら", "ko": "바닥까지 잠수하면", "zh_cn": "潜到最底下", "zh_tw": "潛到最底下"},
    "sell_enough": {"en": "Sell me enough of them", "de": "Verkauf mir genug davon", "fr": "Vends-m'en assez",
                    "es": "Véndeme suficientes", "it": "Vendimene abbastanza", "nl": "Verkoop me er genoeg",
                    "pt": "Me venda o bastante", "pl": "Sprzedaj mi ich dość", "ru": "Продай мне их достаточно",
                    "ja": "たくさん 売ってくれたら", "ko": "충분히 팔아 주면", "zh_cn": "卖给我足够多的话",
                    "zh_tw": "賣給我足夠多的話"},
    "big_rock": {"en": "Get past the big rock", "de": "Überwinde den großen Felsen", "fr": "Franchis le gros rocher",
                 "es": "Supera la gran roca", "it": "Supera il grande masso", "nl": "Kom voorbij het grote rotsblok",
                 "pt": "Passe pela grande pedra", "pl": "Pokonaj wielki głaz", "ru": "Преодолей большой валун",
                 "ja": "大岩を 越えたら", "ko": "큰 바위를 넘으면", "zh_cn": "越过那块大岩石", "zh_tw": "越過那塊大岩石"},
}
LIST_SEP = {"ja": "、", "zh_cn": "、", "zh_tw": "、"}  # between Mido's chest items (", " elsewhere)

_cache = {}


def _parity(name):
    """A sibling module, also when this file runs as a script (the build)."""
    import importlib
    if __package__:
        return importlib.import_module(f"{__package__}.{name}")
    for d in (os.path.join(HERE, "tools"), os.path.join(HERE, "tools", "rando")):
        if d not in sys.path:
            sys.path.insert(0, d)
    return importlib.import_module(f"parity.{name}")


def _X():
    return _parity("_hints_extra")


def _H():
    return _parity("extras_hints")


def data():
    if "d" not in _cache:
        if not os.path.exists(DATA):
            raise RuntimeError("data/rando/prize_text.json is missing: run tools/rando/parity/_prize_text.py ROMFS")
        _cache["d"] = json.load(open(DATA, encoding="utf-8"))
    return _cache["d"]


def targets():
    """Every (file, label) this module may write."""
    out = {(f, lb) for _locs, f, lines in ENTRIES for lb, *_ in lines}
    out |= {(SHEIK, lb) for lb, _ in SHEIK_LINES} | {(SIGNS, MIDO_SIGN)}
    return sorted(out)


def frame_keys(layout):
    return [x for x in layout if isinstance(x, tuple)]


# Names
def _location(world, name):
    try:
        return world.get_location(name)
    except KeyError:
        return None


def _shuffled(loc):
    """The seed decides what's there (not a vanilla lock)."""
    return loc is not None and loc.item is not None and not (loc.locked and loc.item.name == loc.vanilla_item)


def _progressive(item_name):
    import progressive as prog
    return item_name in prog.PROGRESSIVE or item_name.startswith("Progressive ")


def _home(loc):
    """The spot holds its own vanilla item, a single one (no tiers): the vanilla text is right."""
    return loc.item.name == loc.vanilla_item and not _progressive(loc.item.name) and loc.item.world == loc.world


def _shown_item(loc):
    """The OoTR item a line names for `loc`: an Ice Trap as what it looks like."""
    item = loc.item
    if item.name == "Ice Trap":
        looks = getattr(item, "looks_like_item", None)
        name = getattr(looks, "name", looks)
        if name:
            return name
        world = loc.world  # a trap OoTR gave no look: a stable pick from the seed's major items
        major = sorted({l.item.name for l in world.get_filled_locations() if l.item.majoritem
                        and l.item.type == "Item" and l.item.name != "Ice Trap"}) or ["Piece of Heart"]
        return major[sum(map(ord, loc.name)) % len(major)]
    return item.name


def item_text(loc, lang):
    """What the line calls `loc`'s item in archive `lang`."""
    ap = sys.modules.get("parity.archipelago")  # another player's item is named for them
    theirs = ap.foreign_name(loc.name, lang) if ap is not None else None
    return theirs or _H().item_name(_shown_item(loc), lang)


# Text
def _frame_text(frame, what, key, item, area=None, price=100):
    X = _X()
    if frame == "reward":
        w = WHAT[what][key] if what in WHAT else X.WHAT[what][key]
        return X.REWARD[key].format(what=w, item=f"\x01{item}\x02")
    if frame == "for_sale":
        return X.SPECIAL[key].format(item=f"\x01{item}\x02")
    if frame == "for_sale_price":  # Granny's offer, with what her sale takes
        return X.SPECIAL_PRICE[key].format(item=f"\x01{item}\x02", price=price)
    t = FRAMES[frame][key]
    return t.format(item=f"\x01{item}\x02" if item is not None else "", area=f"\x01{area}\x02" if area else "")


def _page(text, lang):
    X = _X()
    mk = X.page_markup(text, X.LANG[lang])
    if lang == "USfr":  # Canadian French writes no space before ! ? : (the game's own USfr text)
        mk = re.sub(r" ([!?:])", r"\1", mk)
    return mk


def compose(vanilla, en_pages, layout, fallback, pages_for):
    """One language's message: its `vanilla` markup, the English line's page count, the English page `layout`, and
    pages_for(frame tuple) -> markup. A language that splits the line into another number of pages gets `fallback`
    (our pages only)."""
    X = _X()
    old = vanilla.split(PAGE)
    use = layout if len(old) == en_pages else fallback
    out, last = [], -1
    for x in use:
        if isinstance(x, int):
            out.append(old[x])
            last = x
        else:
            j = min(last + 1, len(old) - 1)  # our page speaks like the page it replaces
            out.append(X._lead(old[j]) + pages_for(x))
    return PAGE.join(out)


def _ops_for(file, label, layout, fallback, pages_for):
    msgs = data()["messages"][f"{file}:{label}"]
    ops = []
    for lang, vanilla in sorted(msgs["langs"].items()):
        full = compose(vanilla, msgs["en_pages"], layout, fallback, lambda x, _l=lang: pages_for(x, _l))
        plain = re.sub(r"\{tag:[^}]*\}", "", full.replace(PAGE, "\n"))
        ops.append({"lang": lang, "file": file, "label": label, "markup": full, "text": plain, "note": NOTE})
    return ops


def ops(world, settings, reveal=False, any_fish=False):
    """make_patch "text" ops for this seed (every language). [] when nothing's shuffled."""
    X = _X()
    out = []
    prices = sys.modules.get("parity.extras_prices")
    price = prices.granny_price(world) if prices is not None else 100
    for locs_names, file, lines in ENTRIES:
        locs = [_location(world, n) for n in locs_names]
        if not all(_shuffled(lc) for lc in locs):
            continue
        home = all(_home(lc) for lc in locs)
        for spec in lines:
            label, phase, layout = spec[0], spec[1], spec[2]
            fallback = spec[3] if len(spec) > 3 else frame_keys(layout)
            named = reveal or phase == AFTER
            if named and home:
                continue  # the vanilla line is right
            if file == FISHING and any_fish:
                layout = fallback = [F("reward", "any_fish")]

            def pages_for(x, lang, _locs=locs, _named=named):
                frame, what, n = x
                key = X.LANG[lang]
                item = item_text(_locs[n], lang) if _named else MYSTERY[key]
                area = X.location_area(world, _locs[n].name, lang) if frame == "sister" else None
                return _page(_frame_text(frame, what, key, item, area, price), lang)
            out += _ops_for(file, label, layout, fallback, pages_for)
    race = _location(world, DAMPE_RACE)
    if _shuffled(race) and race.item.name not in HOOKSHOT:
        for label, layout in SHEIK_LINES:
            out += _ops_for(SHEIK, label, layout, frame_keys(layout),
                            lambda x, lang: _page(_frame_text(x[0], None, X.LANG[lang], None), lang))
    out += _mido_ops(world, reveal)
    return out


def _mido_ops(world, reveal):
    X = _X()
    locs = [_location(world, n) for n in MIDO_LOCS]
    if not any(_shuffled(lc) for lc in locs):
        return []
    if reveal and all(lc is None or _home(lc) or lc.item.name.startswith("Rupee") for lc in locs):
        return []  # his chests still hold rupees: the sign's right

    def pages_for(x, lang):
        key = X.LANG[lang]
        if not reveal:
            return _page(FRAMES["mido"][key], lang)
        names = []
        for lc in locs:
            if lc is not None and lc.item is not None:
                n = item_text(lc, lang)
                if n not in names:
                    names.append(n)
        joined = LIST_SEP.get(key, ", ").join(f"\x01{n}\x02" for n in names)
        return _page(FRAMES["mido_reveal"][key].replace("{item}", joined), lang)
    return _ops_for(SIGNS, MIDO_SIGN, MIDO_LAYOUT, frame_keys(MIDO_LAYOUT), pages_for)


def merge(plan, mine):
    """Adds `mine` to plan["text"]. A line another setting already writes keeps that text (the hints name the real
    prize too), except the English Any Fish Wins rewrite of the pond owner's two prize lines (parity/_fishing.py,
    no note) and merchant prices' copy of Granny's offer, which ours include."""
    text = plan.setdefault("text", [])
    ours = {(o["file"], o["label"]) for o in mine}
    pond = {(FISHING, "Talk_153"), (FISHING, "Talk_154")}
    text[:] = [o for o in text if not ((o["file"], o["label"]) in pond & ours and not o.get("note"))]
    # merchant prices' copy of Granny's offer (her vanilla words, new price) gives way to ours, which has the price
    text[:] = [o for o in text if not ((o["file"], o["label"]) in ours
                                       and str(o.get("note", "")).startswith("extras_prices: Granny's offer"))]
    taken = {(o["file"], o["label"], o.get("lang", "*")) for o in text}
    kept, skipped = [], set()
    for o in mine:
        k = (o["file"], o["label"])
        if (*k, "*") in taken or (*k, o["lang"]) in taken:
            skipped.add(k)
            continue
        kept.append(o)
    kept = [o for o in kept if (o["file"], o["label"]) not in skipped]  # all languages or none
    text += kept
    return sorted(skipped)


def verify(patch, plan, romfs):
    """The built text holds every line this module planned, in every language, word for word."""
    import msbt
    from romtools import Romfs
    want = [o for o in plan.get("text", []) if o.get("note") == NOTE]
    if not want:
        return []
    bad = []
    fs = Romfs(romfs, os.path.join(HERE, "original"), [patch])
    by_lang = {}
    for o in want:
        by_lang.setdefault(o["lang"], []).append(o)
    for lang, ops_ in sorted(by_lang.items()):
        files = msbt.read_archive(fs, lang)
        cache = {}
        for o in ops_:
            if o["file"] not in cache:
                cache[o["file"]] = msbt.Msbt(files[o["file"]])
            m = cache[o["file"]]
            if o["label"] not in m.labels:
                bad.append(f"honest npc rewards: {lang} {o['file']} has no {o['label']}")
            elif m.markup(o["label"]) != o["markup"]:
                bad.append(f"honest npc rewards: {lang} {o['file']}:{o['label']} isn't the planned text")
    return bad


# Build
def build(romfs):
    sys.path.insert(0, os.path.join(HERE, "tools"))
    import msbt
    from romtools import Romfs
    X = _X()
    fs = Romfs(romfs, os.path.join(HERE, "original"))
    messages = {}
    archives = msbt.archives(romfs)
    for lang in archives:
        if lang not in X.LANG:
            raise SystemExit(f"{lang}: no sentence frames for this language")
        files = msbt.read_archive(fs, lang)
        for f, lb in targets():
            m = msbt.Msbt(files[f])
            if lb not in m.labels:
                raise SystemExit(f"{lang}: no message {f}:{lb}")
            messages.setdefault(f"{f}:{lb}", {"langs": {}})["langs"][lang] = m.markup(lb)
    for key, rec in messages.items():
        en = rec["langs"]["USen"].split(PAGE)
        rec["en_pages"] = len(en)
    # every layout's page numbers exist in English
    for _locs, f, lines in ENTRIES:
        for spec in lines:
            n = messages[f"{f}:{spec[0]}"]["en_pages"]
            for layout in spec[2:]:
                for x in layout:
                    if isinstance(x, int) and not 0 <= x < n:
                        raise SystemExit(f"{f}:{spec[0]}: page {x} of {n}")
    for lb, layout in SHEIK_LINES:
        n = messages[f"{SHEIK}:{lb}"]["en_pages"]
        if any(isinstance(x, int) and x >= n for x in layout):
            raise SystemExit(f"{SHEIK}:{lb}: page out of range ({n})")
    out = {"_about": "Vanilla text of every line remake_honest_npc_rewards may rewrite (tools/rando/parity/"
                     "_prize_text.py, built from the game files with ./original copies winning), per language, and "
                     "how many pages the English line has.",
           "messages": messages}
    json.dump(out, open(DATA, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    odd = sum(1 for r in messages.values() for l, t in r["langs"].items() if len(t.split(PAGE)) != r["en_pages"])
    print(f"{len(messages)} messages x {len(archives)} languages -> {os.path.relpath(DATA, HERE)} "
          f"({odd} split differently from English)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    build(sys.argv[1])
