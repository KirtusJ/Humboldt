local what = arg[1]; local s = ''; if arg[2] then local f = io.open(arg[2], 'rb'); s = f:read('a') or f:read('*a'); f:close() end
local byte = string.byte
local function fib(k) if k < 2 then return k end return fib(k - 1) + fib(k - 2) end
local function sort(a, l, h)
  while l < h do
    local p = a[math.floor((l + h) / 2)]; local i, j = l, h
    while i <= j do while a[i] < p do i = i + 1 end while a[j] > p do j = j - 1 end if i <= j then a[i], a[j] = a[j], a[i]; i = i + 1; j = j - 1 end end
    if j - l < h - i then sort(a, l, j); l = i else sort(a, i, h); h = j end
  end
end
local next_ = (load or loadstring)(jit and 'return function(x) return tonumber((x * 1103515245LL + 12345) % 0x80000000LL) end' or 'return function(x) return (x * 1103515245 + 12345) & 0x7fffffff end')()
if what == 'words' then local k, inside = 0, false; for i = 1, #s do local w = byte(s, i) > 32; if w and not inside then k = k + 1 end inside = w end print(k) end
if what == 'crc32' then
  if jit then
    local bxor, band, shr, t = bit.bxor, bit.band, bit.rshift, {}
    for v = 0, 255 do local c = v; for _ = 1, 8 do if band(c, 1) == 1 then c = bxor(shr(c, 1), 0xedb88320) else c = shr(c, 1) end end t[v] = c end
    local x = -1; for i = 1, #s do x = bxor(shr(x, 8), t[band(bxor(x, byte(s, i)), 255)]) end print(string.format('%.0f', bit.bnot(x) % 2^32))
  else print((load [[local s = ...; local byte, t = string.byte, {}
    for v = 0, 255 do local c = v; for _ = 1, 8 do if c & 1 == 1 then c = c >> 1 ~ 0xedb88320 else c = c >> 1 end end t[v] = c end
    local x = 0xffffffff; for i = 1, #s do x = x >> 8 ~ t[(x ~ byte(s, i)) & 255] end return x ~ 0xffffffff]])(s)) end
end
if what == 'fib' then print(fib(32)) end
if what == 'sieve' then local m, k, t = 10000000, 0, {}; for i = 1, m do t[i] = false end for i = 2, m do if not t[i] then k = k + 1; for j = i * i, m, i do t[j] = true end end end print(k) end
if what == 'numbers' then local m, a, x = 1000000, {}, 12345; for i = 1, m do x = next_(x); a[i] = x end sort(a, 1, m); local h = 0; for i = 1, m do h = (h * 31 + a[i]) % 0x80000000 end print(string.format('%.0f', h)) end
if what == 'nothing' then print(0) end
