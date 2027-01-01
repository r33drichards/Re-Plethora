-- Only the boot counter is saved to disk. The note lives in RAM.
local count = 0
if fs.exists("boots") then
  local file = assert(fs.open("boots", "r"))
  count = tonumber(file.readLine())
  file.close()
end
count = count + 1
local file = assert(fs.open("boots", "w"))
file.writeLine(tostring(count))
file.close()

local note = ""
local function line(y, text, color, bg)
  term.setCursorPos(1, y)
  term.setTextColor(color)
  term.setBackgroundColor(bg or colors.black)
  term.clearLine()
  term.write("  " .. text)
end
term.clear()
line(1, "NEURAL INTERFACE    /    LIVE", colors.black, colors.cyan)
line(3, "Computer ID     #" .. os.getComputerID(), colors.white)
line(5, "Boot count      " .. count, colors.yellow)
line(12, "Type a note. It lives only in RAM.", colors.lightGray)
local function draw()
  line(7, ("Uptime          %.1f s"):format(os.clock()), colors.white)
  line(9, "RAM note        " .. (note == "" and "(empty)" or note), colors.lime)
end
draw()
local timer = os.startTimer(0.1)
while true do
  local event, data = os.pullEvent()
  if event == "char" and #note < 16 then
    note = note .. data:upper()
    draw()
  elseif event == "timer" and data == timer then
    draw()
    timer = os.startTimer(0.1)
  end
end
