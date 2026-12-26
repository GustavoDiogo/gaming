local util = require("openmw.util")

local this = {}

this.COLORS = {
    main  = {1.0, 0.22, 0.22}, -- Red: Main Story (Morrowind / Tribunal / Bloodmoon)
    side  = {1.0, 0.85, 0.20}, -- Yellow: Side Story / Guilds / Great Houses / Daedric
    minor = {0.30, 0.68, 1.0}, -- Blue: Delivery / Escort / Errand / Bounty / Trainers
}

this.RGB = {
    main  = util.color.rgb(1.0, 0.22, 0.22),
    side  = util.color.rgb(1.0, 0.85, 0.20),
    minor = util.color.rgb(0.30, 0.68, 1.0),
}

local MAIN_EXACT_PREFIXES = {
    "a1_", "a2_",
    "b1_", "b2_", "b3_", "b4_", "b5_", "b6_", "b7_", "b8_",
    "c0_", "c2_", "c3_",
    -- Tribunal Main Quest
    "tr_dbattack", "tr_mhattack", "tr_blade", "tr_showpower", "tr_shrink",
    "tr_assassins", "tr_sothasil", "tr_barilzar", "tr_killhelseth",
    "tr_necromancer", "tr_almalexia", "tr_shrine", "tr_champalma",
    "tr_mazedband", "tr_missinghand", "tr_honor", "tr_goblin",
    -- Bloodmoon Main Quest
    "bm_rumors", "bm_cariusgone", "bm_skaalattack", "bm_stones",
    "bm_trial", "bm_bearhunt", "bm_wildhunt", "bm_frostgiant",
    "bm_trees", "bm_earth", "bm_water", "bm_wind", "bm_sun",
    "bm_beasts", "bm_wolfgiver", "bm_ceremony", "bm_frostmoth", "bm_moon",
}

local MINOR_ID_PATTERNS = {
    "^blades_.*2$",
    "deliver", "escort", "bounty", "shipment", "courier", "messenger",
    "errand", "fetch", "rumor", "alms", "richtrader", "tradermissed",
    "banditvictim", "paralyzed", "missing", "lost", "slave",
}

local MINOR_NAME_PATTERNS = {
    "deliver", "escort", "bounty", "shipment", "package", "letter",
    "message", "note", "alms", "collect", "gather", "ingredient",
    "missing", "lost", "ring", "pants", "shoes", "shirt", "drink",
    "rumor", "errand", "fetch", "courier", "messenger", "tax",
    "debt", "loan", "gift", "flower", "herb", "mushroom", "potion",
    "blades trainer", "training",
}

local MAIN_NAME_PATTERNS = {
    "caius cosades", "nerevarine", "sixth house", "dagoth", "corprus",
    "hortator", "urshilaku", "ahemmusa", "zainab", "erabenimsun",
    "dark brotherhood attack", "almalexia", "sotha sil", "clockwork city",
    "bloodmoon", "skaal", "hircine", "karstaag", "fort frostmoth",
}

local function isMainId(id)
    local low = id:lower()
    for _, p in ipairs(MAIN_EXACT_PREFIXES) do
        if low:sub(1, #p) == p then return true end
    end
    return false
end

local function isMinorId(id)
    local low = id:lower()
    for _, pat in ipairs(MINOR_ID_PATTERNS) do
        if low:find(pat) then return true end
    end
    return false
end

local function isMainName(name)
    local low = name:lower()
    for _, pat in ipairs(MAIN_NAME_PATTERNS) do
        if low:find(pat, 1, true) then return true end
    end
    return false
end

local function isMinorName(name)
    local low = name:lower()
    for _, pat in ipairs(MINOR_NAME_PATTERNS) do
        if low:find(pat, 1, true) then return true end
    end
    return false
end

local PRIORITY = { main = 3, side = 2, minor = 1 }

function this.classifyIds(diaIds, questNames)
    local best = nil
    if diaIds then
        for k, v in pairs(diaIds) do
            local diaId = type(k) == "string" and k or (type(v) == "string" and v or nil)
            if diaId then
                local cat = "side"
                if isMainId(diaId) then
                    cat = "main"
                elseif isMinorId(diaId) then
                    cat = "minor"
                end
                if not best or PRIORITY[cat] > PRIORITY[best] then
                    best = cat
                end
            end
        end
    end
    if questNames then
        for _, qName in pairs(questNames) do
            if type(qName) == "string" then
                local cat = nil
                if isMainName(qName) then
                    cat = "main"
                elseif isMinorName(qName) then
                    cat = "minor"
                elseif not best then
                    cat = "side"
                end
                if cat and (not best or PRIORITY[cat] > PRIORITY[best]) then
                    best = cat
                end
            end
        end
    end
    return best or "side"
end

function this.classifyNames(questNames)
    return this.classifyIds(nil, questNames)
end

function this.colorArray(diaIds, questNames)
    return this.COLORS[this.classifyIds(diaIds, questNames)]
end

function this.colorRgb(diaIds, questNames)
    return this.RGB[this.classifyIds(diaIds, questNames)]
end

return this
