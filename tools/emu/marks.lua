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
