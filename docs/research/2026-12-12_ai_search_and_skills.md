# Letting the connected AI look things up (2026-12-12)

Steve's ask: the AI helping the player should be able to search for things, with notes or skill files
so it knows where to go, how to research, and that it's for WoW Forever.

## What the AI can search now
| Need | Tool | Where it comes from |
|---|---|---|
| Anything by name (quest, NPC, item, recipe, zone) | `search_forever_db` | our baked Forever data, offline, same as the arrow |
| Spells, enchants, items no quest uses | `everlook_search` | EverlookDB `/api/v1/search` |
| Lists and filters ("rare trinkets by item level") | `everlook_query` | EverlookDB `/api/v1/query` (its query language) |
| Where NPCs, mobs and drops are | `quest_locations`, `npc_info`, `item_sources` | EverlookDB pages (`/quest/<id>.json` ...) |
| Official quest data | `blizzard_quests`, `blizzard_zone_quests` | Battle.net Game Data API |
| Pages to read or cite | `source_links` | builds Wowhead `/forever/` and EverlookDB links; fetches nothing |
| The open web | the AI app's own web search | Claude, ChatGPT / Codex, Gemini, Grok; the companion enables it for Claude and OpenAI |
| How to research | `how_to_research`, resource `rob://playbooks/research`, prompt `research` | `ai/research.md` |

Local models (Ollama, llama.cpp, LM Studio) have no web search; for `/rob ask` they now get
`search_forever_db` and `everlook_search` among their lookups.

## Sources read
- EverlookDB API page (everlookdb.com/api), OpenAPI (everlookdb.com/openapi.json) and llms.txt:
  `/api/v1/search?q=&kind=item|spell|quest|npc|enchant&limit=` ("matches with id, kind, name and page
  URLs"; not fuzzy), `/api/v1/query?q=&format=json` (columns, rows, ids, total, notes; a 400 explains the
  fix), a read-only remote MCP server at everlookdb.com/mcp, 5-10 requests a second without a key.
  The exact search response fields aren't documented, so `everlook.search` accepts a list or a wrapped
  list and keeps flat fields only. UNCONFIRMED against a live response: this machine can't reach
  everlookdb.com (proxy). A sample through a web reader showed id, kind, name, detail and a page link.
- Agent Skills folders: VS Code / Copilot reference (`~/.copilot/skills`, `~/.claude/skills`,
  `~/.agents/skills` for Codex; name must match the folder, lowercase, 64 chars; description up to 1024),
  OpenAI's Codex skills page (`$HOME/.agents/skills`, name and description required), and a DEV
  Community article on Gemini CLI (`~/.gemini/skills`) and Cursor (`~/.cursor/skills`). Grok Build and
  LM Studio: no skills folder found, so they get the server's instructions and tools only.

## Decisions
- **No Wowhead fetching in our code.** The owner decided "No Wowhead scraping" (docs/ROADMAP.md). The AI
  app reads Wowhead pages itself when it has web access; we give the links.
- **Offline first.** `search_forever_db` answers in about a second from the same data the arrow uses;
  EverlookDB and the web come after (order in `ai/research.md`).
- **One skill, every app.** `skills/wow-forever-guide/SKILL.md` is short and works without the server
  too (then it's the web rules alone). `--connect` copies it; `--disconnect` removes it; a folder of the
  same name without our mark is left alone. Claude Desktop / claude.ai: upload the zip from
  `--skill-zip` (Settings > Capabilities > Skills, menu name UNCONFIRMED).
- **The server teaches itself too**, for apps that ignore skills: INSTRUCTIONS has the research summary,
  `how_to_research` returns the playbook, and the playbook is also an MCP resource and prompt.

## Optional extra
EverlookDB's own remote MCP server (https://everlookdb.com/mcp, streamable HTTP, read-only, no sign-in)
can be added to Claude or ChatGPT as a custom connector. Not needed: our tools cover its search and
query, and keep answers next to the player's character.
