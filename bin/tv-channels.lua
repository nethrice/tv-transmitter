-- Applies the per-channel user agent and referrer that some playlists ask for.
local utils = require "mp.utils"
local opts = { file = "" }
require("mp.options").read_options(opts, "tv-channels")
local by_url = {}
local f = io.open(opts.file)
if f then
    for _, c in ipairs(utils.parse_json(f:read("*a")) or {}) do by_url[c.url] = c end
    f:close()
end
-- always set both: a value from the previous channel can otherwise carry over
local defaults = {}
for _, key in ipairs { "user-agent", "referrer" } do defaults[key] = mp.get_property(key, "") end
mp.add_hook("on_load", 10, function()
    local c = by_url[mp.get_property("path", "")] or {}
    for key, default in pairs(defaults) do
        mp.set_property("file-local-options/" .. key, c[key] or default)
    end
end)
