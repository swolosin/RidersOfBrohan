# Quest narration and the quest journal (research and design, 2026-12-12)

The ask: when you open a quest, read it aloud in a good voice; when you accept it and walk off,
talk about the objective and where it sits in its chain; keep a quest history so the AI can answer
"why am I on this chain, how did we get here". No moving, targeting or other control of the character.

What shipped: `RidersOfBrohan/Modules/Narrator.lua` (journal and voice), `DB.Chain` in
`RidersOfBrohan_Data/API.lua`, `/rob voice`, `/rob story`, the "Quest story" section in the
companion window, and the MCP tools `quest_story` and `quest_history`. In-game checks: section 7c of
`docs/QA/IN_GAME_TEST_PLAN.md`. Everything marked UNCONFIRMED below needs a run in the live client.

## 1. Getting the quest text in game

Forever runs the Classic quest dialog on a modern client, so the usual API is there (the addon already
used `GetQuestID` and `GetTitleText` for auto-accept):

| Moment | Event | Text we read |
|---|---|---|
| Quest window opens | `QUEST_DETAIL` | `GetQuestID()`, `GetTitleText()`, `GetQuestText()` (the story), `GetObjectiveText()` |
| Accepted | `QUEST_ACCEPTED(questID)` (or `(logIndex, questID)` on older clients; we take the last number) | title from the journal, or `C_QuestLog.GetTitleForQuestID` |
| Window closed | `QUEST_FINISHED` | none; if it wasn't accepted, we stop reading |
| Hand-in window | `QUEST_PROGRESS` | `GetProgressText()` |
| Reward window | `QUEST_COMPLETE` | `GetRewardText()` (the completion text) |
| Handed in | `QUEST_TURNED_IN(questID, xp, money)` | none |

The game substitutes the player's name, class and race into these strings before we see them. Quest
text is the player's own game data shown to them; we keep it on their PC in SavedVariables.

## 2. What other Forever addons do

| Addon | How it speaks | Notes |
|---|---|---|
| Forever TTS (CurseForge `forever-tts`, adapted from mrthinger's VoiceOver, Unlicense) | The game's built-in TTS voices | Quest description, progress, completion and gossip text. Voice, speed and volume, a queue with pause/skip/clear, replay from the quest log. Listed for Forever 1.60.1 build 69893, Windows only. Updated Sep 17 2026, about 3.1K downloads. |
| SpeakStone Forever | Pre-generated AI voice files, shipped as separate voice-pack addons | Voices made on GPU servers from quest text players share. About 17.3K downloads, updated Dec 12 2026. The acted voices the owner described exist here today. |
| ForeverDubbed | A companion app with local TTS models | Reads dialogue from a coloured pixel square the addon draws on screen and the app screen-captures. About 48 downloads. |

Folder names we look for to avoid speaking twice (`N.OTHER_VOICE_ADDONS`): VoiceOver, AI_VoiceOver,
ForeverTTS, Forever_TTS, ForeverTTSVoice, SpeakStone, SpeakStoneForever. UNCONFIRMED: test V8 asks
for the real folder name.

## 3. Audio options

### In the game client (what we use)

`C_VoiceChat.SpeakText` plays the operating system's voices through the game (the same engine as
Blizzard's chat text-to-speech). warcraft.wiki.gg (stored copy read 2026-12-10) lists it as added in
Forever 1.60.1, Classic Era 1.14.0 and retail 9.1.0. The signature changed in retail 12.0.0:

* older: `SpeakText(voiceID, text, destination, rate, volume)` with `Enum.VoiceTtsDestination`
* 12.0.0 and later: `SpeakText(voiceID, text, rate, volume [, overlap])`

The wiki doesn't say which one Forever's client takes. We try the one the client looks like first
(destination if `Enum.VoiceTtsDestination` exists), fall back to the other, keep the one that works,
and report it in `/rob selftest` ("text to speech"). Voices come from `C_VoiceChat.GetTtsVoices()`;
rate is -10 to 10 (Blizzard's TTS settings range), volume 0 to 100. The next line starts on
`VOICE_CHAT_TTS_PLAYBACK_FINISHED`, with a timer as a fallback for clients that don't send it. The
wiki warns that lines queued at the same moment can play out of order, so we hand over one line at a
time. UNCONFIRMED until V1-V3 pass.

Quality: Windows' built-in voices (David, Zira, and on newer Windows the "natural" voices if the client
can see them) and macOS voices. Clear, not acted. It works with no install and no network.

### Who speaks (added 2026-12-12, the owner: "if it's a woman, it should be voiced by a woman")

Two kinds of speaker:

* The quest giver's own words (quest text, progress text, completion text) are said in a voice that
  matches the NPC. `UnitSex("npc")` (2 male, 3 female, 1 unknown) is read while the quest window is
  open, at QUEST_DETAIL and QUEST_COMPLETE, and kept in the journal (`gs` giver, `es` ender). The
  baked data has no NPC sex, so an entry recorded before this change has none.
* Everything else (title, your task, the chain, where to hand it in, "is done", `/rob story`) is the
  narrator, a voice the player picks: `/rob voice narrator <n>` (the old `voice <n>` still works).

Which voice is male or female: `C_VoiceChat.GetTtsVoices()` gives only an id and a name, so
`N.GuessSex` reads the name against a table of the usual Windows (SAPI, OneCore, natural) and macOS
voices (David, Mark, Guy male; Zira, Hazel, Aria, Jenny female; and on a Mac Alex, Daniel male;
Samantha, Karen, Moira female; and so on). UNCONFIRMED per machine: what a client lists depends on the computer.
`/rob voice voices` marks each one (male) or (female); `/rob voice male <n>` and `female <n>` set them
by hand (0 clears). With no voice of that sex we use the game's "alternate" TTS voice
(`C_TTSSettings.GetVoiceOptionID(Enum.TtsVoiceType.Alternate)`) so the giver still sounds unlike the
narrator. `/rob voice acted off` puts everyone in the narrator's voice.

How far "acted" goes: the call takes a voice, rate and volume; there's no pitch, emotion or SSML, so
we can't make a voice sound like an orc or a ghost. Picking the right voice per speaker is the most
the built-in speech can do. Acted performances (a gruff dwarf, a hissing undead) are what SpeakStone
Forever's AI voice packs are. When SpeakStone (or Forever TTS) is loaded we leave the quest text to it
and only narrate our own lines in the narrator voice. Not using `UnitCreatureType` or `UnitRace` to
pick a "monster" voice: both return localized names, and the voice list has nothing to map them to.

### Outside the game (not built, here's why)

An addon can't send data out of the game, and the game only plays sound files that existed when it
started (`PlaySoundFile`). So a companion app would need some way to know what's on screen right now:

* The chat log (`WoWChatLog.txt`) doesn't record text an addon prints, so the addon can't "write" quest
  text there for an app to pick up.
* SavedVariables are written only on `/reload` or logout: too late for "read it as I open it".
* Screen capture of a pixel code (ForeverDubbed's approach) works but reads the screen continuously.
  We left it out to keep the addon plainly inside what the game supports.

What a companion app could still do well, later: pre-generate voice files for the quests on the
player's plan (it knows the plan before they play), with a premium voice, into a voice-pack addon
folder the next `/reload` picks up. That's what SpeakStone does at scale. Voice options for that:

| Option | Where it runs | Notes |
|---|---|---|
| Windows SAPI / OneCore voices | The player's PC, via PowerShell `System.Speech` | Free, offline, same voices as in game |
| macOS `say` | The player's Mac | Free, offline; Siri-quality voices if installed |
| Piper (open-source neural TTS) | The player's PC | Free, offline, much more natural; a model download |
| Cloud voices (ElevenLabs, OpenAI TTS and others) | The provider's servers | Best quality, costs money, needs the player's own API key (which the player enters, never us) |

Recommendation: use our in-game voice for the chain and "what to do" lines (it knows the chain and
the plan), and SpeakStone Forever if you want acted voices for the quest text itself. We detect it and
stay out of its way.

## 4. The journal

`RidersOfBrohanCharDB.journal[questID] = { t = title, x = quest text, o = objective, p = progress
text, r = completion text, g = giver, z = zone, lv = level, a = accepted, d = handed in, s = last seen }`.
At most 400 quests per character and 1,200 characters of text each (the oldest drop off). Only quests
the player opened in game have text; older steps of a chain come from our data (name, level, goal).

`DB.Chain(qid, who, completed)` builds the chain as this character plays it: back through `pre`
(and the `preAny` quest they actually did), forward through `nx` follow-ups that fit their
faction/class/race and name this quest as a prerequisite. Example: The Night Watch (57) is part 2 of 3.

The AI side: `get_character` reports `journal_quests` (a count); `quest_story(quest_id)` returns the
chain with each step's journal text; `quest_history` lists recent quests. The companion's `/rob ask`
can use both. The player's quest text stays on their machine unless their own AI reads it.

## 5. Sources (read 2026-12-12 unless noted)

* warcraft.wiki.gg, API C_VoiceChat.SpeakText (stored copy dated 2026-12-10)
* CurseForge project pages: Forever TTS, SpeakStone Forever, ForeverDubbed (download counts and dates as listed that day)
* The quest dialog functions and events in section 1 are the long-standing Classic API (the addon already used GetQuestID and GetTitleText at QUEST_DETAIL). Their exact payloads on Forever are UNCONFIRMED until V2-V5 pass.
