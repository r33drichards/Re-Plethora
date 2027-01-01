-- TACT emits compact JSON. Validate the entire response before tool dispatch.
-- Round-trip in schema order to reject duplicate keys, arrays in place of
-- objects, missing/unknown fields, noncanonical numbers and trailing junk.
return function(raw, schema, limit)
  assert(type(raw) == "string" and #raw < 4096, "Invalid response")
  local calls = textutils.unserializeJSON(raw, {parse_null=true})
  assert(type(calls) == "table" and #calls >= 1 and #calls <= limit, "Invalid call list")
  local canonical = {}
  for i, call in ipairs(calls) do
    assert(type(call) == "table" and type(call.arguments) == "table", "Invalid call")
    local params = assert(schema[call.name], "Unknown tool")
    local members = {}
    for _,param in ipairs(params) do
      local key = param[1]
      local value = call.arguments[key]
      if type(param[2]) == "number" then
        assert(type(value) == "number" and value % 1 == 0
          and value >= 1 and value <= param[2], "Out of range: " .. key)
      else
        assert(param[2][value] == true, "Invalid value: " .. key)
      end
      members[#members+1] = '"'..key..'":'..textutils.serializeJSON(value)
    end
    canonical[i] = '{"name":"'..call.name..'","arguments":{'..table.concat(members,",")..'}}'
  end
  assert("["..table.concat(canonical,",").."]" == raw, "Unexpected tool call format")
  return calls
end
