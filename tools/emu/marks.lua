-- Loaded by drive.lua and playall.lua when PM_MARKS names a file. For a ROM built with `build.py --mark-leftovers`, where
-- every tile that still holds Japanese is replaced by a marker (a5 5a c3 3c, block number, tile number), it logs
--   M frame block tile row column     a marker on the visible screen (background, window or sprite), once each
--   L bank source                     every block the game unpacks (0x0ac9: C = bank, DE = source), once each
local out = assert(io.open(os.getenv("PM_MARKS"), "w"))
local bus, vram, oam = emu.memType.gameboyMemory, emu.memType.gbVideoRam, emu.memType.gbSpriteRam
local seen, frame = {}, 0
local function once(key, line) if not seen[key] then seen[key] = true; out:write(line .. "\n"); out:flush() end end
local function check(at, row, col)
  if emu.read(at, vram) == 0xa5 and emu.read(at + 1, vram) == 0x5a and emu.read(at + 2, vram) == 0xc3 and emu.read(at + 3, vram) == 0x3c then
    local b, t = emu.read(at + 4, vram), emu.read(at + 5, vram)
    once(b * 256 + t, string.format("M %d %d %02x %d %d", frame, b, t, row, col))
  end
end
local function cell(map, lcdc, row, col, sr, sc)
  local id, attr = emu.read(map + 32 * row + col, vram), emu.read(0x2000 + map + 32 * row + col, vram)
  local at = (lcdc & 0x10 ~= 0 or id >= 0x80) and 16 * id or 0x1000 + 16 * id
  check(at + ((attr & 8 ~= 0) and 0x2000 or 0), sr, sc)
end
emu.addMemoryCallback(function()
  local s = emu.getState()
  local bank, src = s["cpu.c"], s["cpu.d"] * 256 + s["cpu.e"]
  once(string.format("%02x%04x", bank, src), string.format("L %02x %04x", bank, src))
end, emu.callbackType.exec, 0x0ac9, 0x0ac9)
emu.addEventCallback(function()
  frame = frame + 1
  if frame % 20 ~= 0 then return end
  local lcdc = emu.read(0xff40, bus)
  if lcdc & 0x80 == 0 then return end
  local sy, sx = emu.read(0xff42, bus), emu.read(0xff43, bus)
  local map = (lcdc & 8 ~= 0) and 0x1c00 or 0x1800
  local wy, wx = emu.read(0xff4a, bus), emu.read(0xff4b, bus)
  local win = lcdc & 0x20 ~= 0 and wy < 144 and wx < 167
  for r = 0, 17 do for c = 0, 19 do
    if win and 8 * r >= wy and 8 * c + 7 >= wx then
      cell((lcdc & 0x40 ~= 0) and 0x1c00 or 0x1800, lcdc, (8 * r - wy) // 8, (8 * c + 7 - wx) // 8, r, c)
    else cell(map, lcdc, ((sy // 8) + r) % 32, ((sx // 8) + c) % 32, r, c) end
  end end
  local tall = lcdc & 4 ~= 0
  for i = 0, 39 do
    local y, x, t, a = emu.read(4 * i, oam), emu.read(4 * i + 1, oam), emu.read(4 * i + 2, oam), emu.read(4 * i + 3, oam)
    if y > 0 and y < 160 and x > 0 and x < 168 then
      local base = (a & 8 ~= 0) and 0x2000 or 0
      if tall then check(base + 16 * (t & 0xfe), y // 8 - 2, x // 8 - 1); check(base + 16 * (t | 1), y // 8 - 1, x // 8 - 1)
      else check(base + 16 * t, y // 8 - 2, x // 8 - 1) end
    end
  end
end, emu.eventType.endFrame)

-- On any ROM of the game it also logs the heroine's face in wrong colours, with the last blocks unpacked:
--   H frame eyes            an expression (blinking or talking eyes, a sprite over the face) in other colours than the face's
--   H frame other tile      some other sprite in the expressions' palette (it would change with it)
-- and on a `--qol heroine-hair` ROM (told by "hair" in its file name) any picture of her the patch missed:
--   H frame pink map row col   her face with its original palette
--   H frame face map row col   her face with the patch's palette number, but other colours in it
-- The palettes compared are the fade targets (c238 = BG 7, c250 = sprite 2).
do
  local hair = string.find(string.lower(emu.getRomInfo().name), "hair") ~= nil
  local recent = {}
  emu.addMemoryCallback(function()
    local s = emu.getState()
    recent[#recent + 1] = string.format("%02x:%04x", s["cpu.c"], s["cpu.d"] * 256 + s["cpu.e"])
    if #recent > 16 then table.remove(recent, 1) end
  end, emu.callbackType.exec, 0x0ac9, 0x0ac9)
  local BROWN = {0xff, 0x7f, 0x17, 0x1a, 0x0f, 0x01, 0x45, 0x00}
  local EYES = hair and {0xff, 0x7f, 0xff, 0x7f, 0x0f, 0x01, 0x45, 0x00} or {0xff, 0x7f, 0xff, 0x7f, 0xda, 0x28, 0x07, 0x00}
  local function holds(addr, want)
    for i = 1, 8 do if emu.read(addr + i - 1, bus) ~= want[i] then return false end end
    return true
  end
  local age = {}
  local function report(kind, where, wait)       -- a face must stay a while: a screen being set up is not a fault
    local key = kind .. where
    local a = age[key] or {n = 0, last = 0}
    a.n = (frame - a.last <= 4) and a.n + 1 or 1; a.last = frame; age[key] = a
    if a.n == wait then once("H" .. key .. (recent[#recent] or ""), string.format("H %d %s %s | %s", frame, kind, where, table.concat(recent, " "))) end
  end
  emu.addEventCallback(function()
    if frame % 4 ~= 0 or emu.read(0xff40, bus) & 0x80 == 0 then return end
    local lcdc = emu.read(0xff40, bus)
    if hair then
      local maps = {(lcdc & 0x08 ~= 0) and 0x1c00 or 0x1800}
      if lcdc & 0x20 ~= 0 then maps[2] = (lcdc & 0x40 ~= 0) and 0x1c00 or 0x1800 end
      for _, map in ipairs(maps) do
        for at = map, map + 0x3fb do
          if emu.read(at, vram) == 0x98 and emu.read(at + 1, vram) == 0x9a and emu.read(at + 2, vram) == 0x9c and emu.read(at + 3, vram) == 0x9e then
            local pal, where = emu.read(0x2000 + at, vram) & 7, string.format("%04x %d %d", map, (at - map) // 32, (at - map) % 32)
            if pal == 6 then report("pink", where, 8)
            elseif pal == 7 and not holds(0xc238, BROWN) then report("face", where, 8) end
          end
        end
      end
    end
    -- an expression is told by its eyebrows, sprite tile 46 in palette 2, which every one but two mouths has
    local brows, other = false, nil
    for i = 0, 39 do
      local y, t, a = emu.read(4 * i, oam), emu.read(4 * i + 2, oam), emu.read(4 * i + 3, oam) & 7
      if y > 0 and y < 160 and a == 2 then
        if t == 0x46 then brows = true elseif t < 0x20 or t > 0x46 then other = t end
      end
    end
    if brows and not holds(0xc250, EYES) then report("eyes", "", 1) end
    if other and holds(0xc250, EYES) then report("other", string.format("%02x", other), 2) end
  end, emu.eventType.endFrame)
end
