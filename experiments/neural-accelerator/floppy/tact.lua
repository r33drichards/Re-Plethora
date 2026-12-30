-- Offline Lua port of the TACT authors' docs/engine/{tact,tokenizer,worker}.js.
-- See model/LICENSE. Tensor values travel as binary strings, never JSON.
local M = {}
M.__index = M

local D, HD, ENC, DEC = 512, 64, 6, 4
local BOS, EOS = 2, 3
local SPACE = string.char(226,150,129) -- UTF-8 SentencePiece space

local function read(file)
    local f = assert(fs.open(file, "rb"))
    local bytes = f.readAll()
    f.close()
    return assert(bytes)
end

function M.load(path, accelerator)
    local self = setmetatable({a=assert(accelerator), piece={}, id={}}, M)
    local blobs = {weights=read(path.."/tact.safetensors"), gains=read(path.."/gains.f32")}
    self.t = dofile(path.."/manifest.lua")
    for key, ref in pairs(self.t) do
        if type(ref) == "table" then self.t[key] = blobs[ref[1]]:sub(ref[2],ref[3]) end
    end
    local data, pos = read(path.."/tokenizer.bin"), 1
    for i=0,4095 do
        local n = data:byte(pos)
        local s = data:sub(pos+1,pos+n)
        self.piece[i], self.id[s] = s, i
        pos = pos + n + 1
    end
    assert(pos == #data + 1, "invalid vocabulary")
    return self
end

-- Hold onto the model across requests, but give CC's watchdog a chance to
-- run on slower computers. The standalone Cobalt harness needs no sleeping.
local function checkpoint(self)
    if os.epoch and sleep then
        local now = os.epoch("utc")
        if not self.last then self.last = now end
        if now-self.last >= 900 then
            sleep(0)
            self.last = os.epoch("utc")
        end
    end
end

local function bpe(self, text, skip, limit)
    assert(#text <= 8192, "input too long")
    text = SPACE .. text:gsub(" ", SPACE)
    local parts, fixed, pos = {}, {}, 1
    while pos <= #text do
        local symbol
        for i=4,7 do
            local s = self.piece[i]
            if text:sub(pos,pos+#s-1) == s then symbol = s; break end
        end
        local c = text:byte(pos)
        local n = (c < 192 and 1) or (c < 224 and 2) or (c < 240 and 3) or 4
        local part = symbol or text:sub(pos,pos+n-1)
        parts[#parts+1] = part
        fixed[#parts] = symbol ~= nil
        pos = pos + #part
    end
    -- Adjacent pair IDs only change either side of a merge. Keep the ranks
    -- cached and break ties on the left exactly like the JS tokenizer.
    local ranks = {}
    local function rank(i)
        if i > 0 then
            if i >= #parts or fixed[i] or fixed[i+1] then ranks[i] = math.huge
            else ranks[i] = self.id[parts[i]..parts[i+1]] or math.huge end
        end
    end
    for i=1,#parts do rank(i) end
    while true do
        local best, index = math.huge
        for i=1,#parts-1 do
            if ranks[i] < best then best,index = ranks[i],i end
        end
        if not index then break end
        parts[index] = self.piece[best]
        table.remove(parts,index+1)
        table.remove(fixed,index+1)
        table.remove(ranks,index+1)
        rank(index-1)
        rank(index)
        if #parts % 64 == 0 then checkpoint(self) end
    end
    local ids = {}
    for i=1+skip,#parts do
        local p = parts[i]
        if self.id[p] then ids[#ids+1] = self.id[p]
        else
            for j=1,#p do ids[#ids+1] = 8+p:byte(j) end
        end
    end
    while #ids > limit do ids[#ids] = nil end
    return ids
end

function M:tokenize(request)
    return bpe(self, "<q>\n"..request.."\n", 0, 256)
end

function M:decode(ids)
    local s = {}
    for _, i in ipairs(ids) do
        if i >= 8 and i < 264 then s[#s+1] = string.char(i-8)
        elseif i >= 4 then s[#s+1] = self.piece[i] end
    end
    return (table.concat(s):gsub(SPACE," "):gsub("^ ",""))
end

-- Split the row-independent work so no primitive exceeds 2^26 MACs or
-- 2^20 f32 elements. Every attention chunk still sees all key/value rows.
local function chunks(self, x, bytes, fn)
    if #x <= bytes then return fn(x) end
    local result = {}
    for i=1,#x,bytes do
        result[#result+1] = fn(x:sub(i,i+bytes-1))
        checkpoint(self)
    end
    return table.concat(result)
end

local function linear(self, name, x, rows, cols)
    rows, cols = rows or D, cols or D
    local key = name..".weight"
    local w, scale = self.t[key], self.t[key..".scale"]
    local a = self.a
    if #x > 16*cols*4 then checkpoint(self) end
    if #x <= 128*cols*4 then return a.linear(w,x,rows,cols,scale) end
    return chunks(self,x,128*cols*4,function(part) return a.linear(w,part,rows,cols,scale) end)
end

local function attend(self, q, k, v)
    local a = self.a
    local bytes = math.floor(65536 / (#k/(4*D))) * 4*D
    if #q <= bytes then return a.attend(q,k,v,D,HD) end
    return chunks(self,q,bytes,function(part) return a.attend(part,k,v,D,HD) end)
end

local function feedForward(self, prefix, x, gain)
    local a = self.a
    local h = linear(self,prefix..".block.ffn.0",a.norm(x,gain),2*D,D)
    return a.add(x,linear(self,prefix..".block.ffn.1",a.relu(h),D,2*D))
end

local function selfAttention(self, prefix, x, gain, pos, cache)
    local a, p = self.a, prefix..".block.self_attn."
    local h = a.norm(x,gain)
    local q = a.rotate(linear(self,p.."q",h),D,HD,pos)
    local k = a.rotate(linear(self,p.."k",h),D,HD,pos)
    local v = linear(self,p.."v",h)
    if cache then
        k,v = cache.k..k,cache.v..v
        cache.k,cache.v = k,v
    end
    return a.add(x,linear(self,p.."o",attend(self,q,k,v)))
end

function M:encode(ids)
    local t, a, parts = self.t,self.a,{}
    for i,id in ipairs(ids) do parts[i] = string.pack("<I2",id) end
    local x = a.embedding(t.emb,table.concat(parts),D,t["emb.scale"])
    for i=0,ENC-1 do
        local p = "enc.norms."..i.."."
        x = selfAttention(self,"enc",x,t[p.."0.g"],0)
        x = feedForward(self,"enc",x,t[p.."2.g"])
        checkpoint(self)
    end
    return a.norm(x,t["enc.final.g"])
end

-- Supply toolText exactly as produced by upstream functionsText, including
-- the <tools> marker. Binding once saves six encoder passes per request.
function M:bind(toolText)
    assert(toolText:sub(1,8) == "<tools>\n", "expected functionsText")
    local ids = bpe(self,toolText,1,1344)
    self.tools = self:encode(ids)
    return ids
end

function M:generate(requestMemory, maxNew)
    maxNew = maxNew or 256
    assert(maxNew >= 1 and maxNew <= 256 and maxNew%1 == 0)
    local t,a = self.t,self.a
    local memory = requestMemory .. assert(self.tools,"bind tools first")
    local p = "dec.block.cross_attn."
    local ck,cv = linear(self,p.."k",memory),linear(self,p.."v",memory)
    local cache = {}
    for i=0,DEC-1 do cache[i] = {k="",v=""} end
    local out,token = {},BOS
    for pos=0,maxNew-1 do
        local x = a.embedding(t.emb,string.pack("<I2",token),D,t["emb.scale"])
        for i=0,DEC-1 do
            local g = "dec.norms."..i.."."
            x = selfAttention(self,"dec",x,t[g.."0.g"],pos,cache[i])
            local q = linear(self,p.."q",a.norm(x,t[g.."1.g"]))
            x = a.add(x,linear(self,p.."o",attend(self,q,ck,cv)))
            x = feedForward(self,"dec",x,t[g.."2.g"])
        end
        token = a.argmax(t.emb,a.norm(x,t["dec.final.g"]),D,t["emb.scale"])
        checkpoint(self)
        if token == EOS then break end
        out[#out+1] = token
    end
    return out
end

function M:ask(request,maxNew)
    local ids = self:tokenize(request)
    local out = self:generate(self:encode(ids),maxNew)
    return self:decode(out),out,ids
end

return M
