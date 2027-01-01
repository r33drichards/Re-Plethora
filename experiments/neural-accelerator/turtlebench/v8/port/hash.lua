-- RFC 7693 BLAKE2s with a four-byte output, used only for feature IDs.
local iv = {0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19}
local sigma = {
 {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15},
 {14,10,4,8,9,15,13,6,1,12,0,2,11,7,5,3},
 {11,8,12,0,5,2,15,13,10,14,3,6,7,1,9,4},
 {7,9,3,1,13,12,11,14,2,6,5,10,4,0,15,8},
 {9,0,5,7,2,4,10,15,14,1,11,12,6,8,3,13},
 {2,12,6,10,0,11,8,3,4,13,7,5,15,14,1,9},
 {12,5,1,15,14,13,4,10,0,7,6,3,9,2,8,11},
 {13,11,7,14,12,1,3,9,5,0,15,4,8,6,2,10},
 {6,15,14,9,11,3,0,8,12,2,13,7,1,4,10,5},
 {10,2,8,4,7,6,1,5,15,11,9,14,3,12,13,0}
}
local xor,rot=bit32.bxor,bit32.rrotate
local B=4294967296
local function mix(v,a,b,c,d,x,y)
  v[a]=(v[a]+v[b]+x)%B
  v[d]=rot(xor(v[d],v[a]),16)
  v[c]=(v[c]+v[d])%B
  v[b]=rot(xor(v[b],v[c]),12)
  v[a]=(v[a]+v[b]+y)%B
  v[d]=rot(xor(v[d],v[a]),8)
  v[c]=(v[c]+v[d])%B
  v[b]=rot(xor(v[b],v[c]),7)
end
return function(text)
  local h={}
  for i=1,8 do h[i]=iv[i] end
  h[1]=xor(h[1],0x01010004)
  for start=1,math.max(1,#text),64 do
    local last=math.min(start+63,#text)
    local block=text:sub(start,last)..string.rep("\0",start+63-last)
    local v,m={},{}
    for i=1,8 do v[i],v[i+8]=h[i],iv[i] end
    for i=0,15 do m[i]=string.unpack("<I4",block,1+4*i) end
    v[13]=xor(v[13],last)
    if last==#text then v[15]=bit32.bnot(v[15]) end
    for _,s in ipairs(sigma) do
      for k=1,4 do mix(v,k,k+4,k+8,k+12,m[s[k*2-1]],m[s[k*2]]) end
      for k=1,4 do mix(v,k,5+k%4,9+(k+1)%4,13+(k+2)%4,m[s[7+k*2]],m[s[8+k*2]]) end
    end
    for i=1,8 do h[i]=xor(h[i],v[i],v[i+8]) end
  end
  return {string.byte(string.pack("<I4",h[1]),1,4)}
end
