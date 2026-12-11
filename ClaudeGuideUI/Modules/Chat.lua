-- Chat, the light way: message filters only (no clone of Blizzard's chat handler).
--   short channel names: [2. Trade - City] -> [T], [1. General - Elwynn Forest] -> [G]
--   web links become clickable; clicking one opens a box to copy it
--   flat chat background in our style
-- Protected / secret messages are passed through untouched.
local _, ns = ...
local CH = ns:NewModule("Chat", 34)
ns.Chat = CH
local Settings, Style, Safe = ns.Settings, ns.Style, ns.Safe
local D = Settings.Define

D("chat.enabled", { default = true, type = "boolean", basic = true, label = "Chat tweaks", desc = "Reload to undo", module = "Chat" })
D("chat.shortChannels", { default = true, type = "boolean", basic = true, label = "Short channel names", module = "Chat" })
D("chat.links", { default = true, type = "boolean", basic = true, label = "Clickable web links", module = "Chat" })

local SHORT = { General = "G", Trade = "T", LocalDefense = "LD", LookingForGroup = "LFG", WorldDefense = "WD", GuildRecruitment = "GR", Services = "S", World = "W" }

-- Pure parts (tested) ------------------------------------------------------------------------
function CH.ShortChannel(text)
	if type(text) ~= "string" then return text end
	return (text:gsub("|Hchannel:(.-)|h%[(%d+)%. ([^%]%-]+)[^%]]*%]|h", function(link, num, name)
		name = name:gsub("%s+$", "")
		local key = name:gsub("%s", "")
		return ("|Hchannel:%s|h[%s]|h"):format(link, SHORT[key] or num)
	end))
end

local URL_PATTERNS = { "(%a+://[%w_%-%.:/%%#%?=&~+]+)", "(www%.[%w_%-]+%.[%w_%-%.:/%%#%?=&~+]+)" }
-- "addon" links are the client's own custom link type: clicks arrive via EventRegistry
-- ("SetItemRef") without Blizzard trying to show them as items.
function CH.Linkify(text)
	if type(text) ~= "string" or text:find("|Haddon:ClaudeGuideUI:", 1, true) then return text end
	for _, p in ipairs(URL_PATTERNS) do
		local changed
		text, changed = text:gsub(p, "|cff4fc3f7|Haddon:ClaudeGuideUI:url:%1|h[%1]|h|r")
		if changed > 0 then return text end
	end
	return text
end

-- Hooks ---------------------------------------------------------------------------------------
local LINK_EVENTS = { "CHAT_MSG_SAY", "CHAT_MSG_YELL", "CHAT_MSG_WHISPER", "CHAT_MSG_WHISPER_INFORM", "CHAT_MSG_GUILD", "CHAT_MSG_OFFICER",
	"CHAT_MSG_PARTY", "CHAT_MSG_PARTY_LEADER", "CHAT_MSG_RAID", "CHAT_MSG_RAID_LEADER", "CHAT_MSG_CHANNEL", "CHAT_MSG_INSTANCE_CHAT",
	"CHAT_MSG_BN_WHISPER", "CHAT_MSG_BN_WHISPER_INFORM" }

local function LinkFilter(_, _, msg, ...)
	if not Settings.Get("chat.links") or not Safe.CanUse(msg) then return false end
	local new = CH.Linkify(msg)
	if new ~= msg then return false, new, ... end
	return false
end

local copyBox
local function ShowCopy(url)
	if not copyBox then
		copyBox = CreateFrame("EditBox", "CGUI_CopyURL", UIParent, "InputBoxTemplate")
		copyBox:SetSize(360, 24)
		copyBox:SetPoint("CENTER", 0, 120)
		copyBox:SetFrameStrata("DIALOG")
		copyBox:SetAutoFocus(true)
		copyBox:SetScript("OnEscapePressed", copyBox.Hide)
		copyBox:SetScript("OnEnterPressed", copyBox.Hide)
		copyBox:SetScript("OnEditFocusLost", copyBox.Hide)
	end
	copyBox:SetText(url)
	copyBox:Show()
	copyBox:HighlightText()
	copyBox:SetFocus()
	ns.Print("Press Ctrl+C to copy the link.")
end

local function WrapAddMessage(cf)
	if cf.cguiWrapped then return end
	cf.cguiWrapped = true
	local orig = cf.AddMessage
	cf.AddMessage = function(self, text, ...)
		if Settings.Get("chat.shortChannels") and Safe.CanUse(text) then text = CH.ShortChannel(text) end
		return orig(self, text, ...)
	end
end

local function StyleFrame(cf)
	local name = cf:GetName()
	for _, part in ipairs({ "Background", "TopLeftTexture", "TopRightTexture", "BottomLeftTexture", "BottomRightTexture", "TopTexture", "BottomTexture", "LeftTexture", "RightTexture" }) do
		local t = _G[name .. part]
		if t then t:SetAlpha(0) end
	end
	if not cf.cguiBack then
		local bg = CreateFrame("Frame", nil, cf)
		bg:SetPoint("TOPLEFT", -6, 6)
		bg:SetPoint("BOTTOMRIGHT", 6, -8)
		bg:SetFrameLevel(math.max(cf:GetFrameLevel() - 1, 0))
		Style.Panel(bg, { alpha = 0.45 })
		cf.cguiBack = bg
	end
end

function CH:Enabled() return Settings.Get("chat.enabled") end

function CH:Init()
	local addFilter = (ChatFrameUtil and ChatFrameUtil.AddMessageEventFilter) or ChatFrame_AddMessageEventFilter
	if addFilter and EventRegistry and EventRegistry.RegisterCallback then
		for _, ev in ipairs(LINK_EVENTS) do addFilter(ev, LinkFilter) end
		EventRegistry:RegisterCallback("SetItemRef", function(_, link)
			if type(link) == "string" and link:sub(1, 20) == "addon:ClaudeGuideUI:" and link:sub(21, 24) == "url:" then ShowCopy(link:sub(25)) end
		end, CH)
	end
	for i = 1, (NUM_CHAT_WINDOWS or 10) do
		local cf = _G["ChatFrame" .. i]
		if cf then WrapAddMessage(cf) StyleFrame(cf) end
	end
	if FCF_OpenTemporaryWindow then
		hooksecurefunc("FCF_OpenTemporaryWindow", function()
			for _, n in ipairs(CHAT_FRAMES or {}) do local cf = _G[n] if cf then WrapAddMessage(cf) StyleFrame(cf) end end
		end)
	end
end

function CH:Refresh() end
