-- One event from the game's own debug picker, played to its end. Environment (set by playall.py):
--   PM_STATE the picker state   PM_EVENT event number   PM_OUT log file   PM_MAX frames to give up after
--   PM_PICK  which choice to take: 0 = the first, n = n presses of right/down before each A
-- Log lines: `T frame B C cells step lines` for each string the game selects (B = group<<4|table, C = index; the window
-- it is drawn in), then `END frame reason`.
local env = function(n, d) local v = os.getenv(n); if v == nil or v == "" then return d end; return v end
local mt = emu.memType
local event, max, pick = tonumber(env("PM_EVENT", "0")), tonumber(env("PM_MAX", "9000")), tonumber(env("PM_PICK", "0"))
local log = assert(io.open(env("PM_OUT", "event.log"), "w"))
local f = assert(io.open(env("PM_STATE", ""), "rb")); local data = f:read("a"); f:close()
local rd = function(a) return emu.read(a, mt.gameboyMemory) end
local frames, since, loaded, last_text, texts, ref = 0, 0, false, 0, 0, nil
local over = false

ref = emu.addMemoryCallback(function()
  if frames >= 5 and not loaded then
    loaded = true
    emu.removeMemoryCallback(ref, emu.callbackType.exec, 0, 0xFFFF)
    emu.loadSavestate(data)
    emu.write(0xd0af, event & 255, mt.gameboyMemory); emu.write(0xd0b0, event >> 8, mt.gameboyMemory)
  end
end, emu.callbackType.exec, 0, 0xFFFF)

emu.addMemoryCallback(function()
  if not loaded then return end
  local s = emu.getState()
  -- the season and time windows of the date screen: the event is over and the ordinary day has started
  if rd(0xc54a) == 8 and texts > 0 and s["cpu.b"] == 0xe0 then over = true; return end
  texts = texts + 1; last_text = since
  log:write(string.format("T %d %02x %02x %d %d %d\n", since, s["cpu.b"], s["cpu.c"], rd(0xc54a), rd(0xc53b), rd(0xc54d)))
end, emu.callbackType.exec, 0x10e2, 0x10e2)

local function finish(why)
  log:write(string.format("END %d %s texts=%d\n", since, why, texts)); log:close(); emu.stop(0)
end

emu.addEventCallback(function()
  if not loaded or since < 10 then return end
  local p, at = {}, since % 24
  if at < 4 then p.a = true
  elseif pick > 0 and texts > 0 and at >= 10 and at < 14 then
    if since // 24 % 2 == 0 then p.right = true else p.down = true end
  end
  emu.setInput(p, 0)
end, emu.eventType.inputPolled)

emu.addEventCallback(function()
  frames = frames + 1
  if not loaded then return end
  since = since + 1
  if over then finish("DONE")
  elseif since > max then finish("LIMIT")
  elseif texts > 0 and since - last_text > 900 then finish("QUIET")
  elseif texts == 0 and since > 900 then finish("NOTEXT") end
end, emu.eventType.endFrame)
if os.getenv("PM_MARKS") and os.getenv("PM_MARKS") ~= "" then dofile(os.getenv("PM_REPO") .. "/tools/emu/marks.lua") end
