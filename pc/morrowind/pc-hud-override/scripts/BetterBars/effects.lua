-- Desktop-sized active spell/status effect icons (PC-only data overlay over mobile BetterBars).
local core = require('openmw.core')
local self = require('openmw.self')
local types = require('openmw.types')
local ui = require('openmw.ui')
local util = require('openmw.util')
local I = require('openmw.interfaces')

local v2 = util.vector2
local ICON_SIZE = 32
local CELL_SIZE = 36
local GAP = 4
local MAX_PER_ROW = 10

local root = nil
local lastKey = ''
local timer = 0

local function getActiveEffectIcons()
    local seen = {}
    local list = {}
    local spells = types.Actor.activeSpells(self)
    if not spells then return list end
    for _, spell in pairs(spells) do
        if spell.effects then
            for _, eff in pairs(spell.effects) do
                local rec = core.magic.effects.records[eff.id]
                if rec and rec.icon and not seen[rec.icon] then
                    seen[rec.icon] = true
                    table.insert(list, rec.icon)
                end
            end
        end
    end
    table.sort(list)
    return list
end

local function rebuild(icons)
    if root then
        root:destroy()
        root = nil
    end
    if #icons == 0 then return end

    local rows = {}
    local currentRow = {}
    for i, iconPath in ipairs(icons) do
        if #currentRow > 0 then
            table.insert(currentRow, { type = ui.TYPE.Widget, props = { size = v2(GAP, 1) } })
        end
        table.insert(currentRow, {
            type = ui.TYPE.Container,
            props = { size = v2(CELL_SIZE, CELL_SIZE) },
            content = ui.content {
                {
                    type = ui.TYPE.Image,
                    props = {
                        resource = ui.texture { path = 'white' },
                        size = v2(CELL_SIZE, CELL_SIZE),
                        color = util.color.rgb(0.08, 0.07, 0.06),
                        alpha = 0.72,
                    },
                },
                {
                    type = ui.TYPE.Image,
                    props = {
                        resource = ui.texture { path = iconPath },
                        position = v2(2, 2),
                        size = v2(ICON_SIZE, ICON_SIZE),
                    },
                },
            },
        })
        if math.ceil(#currentRow / 2) >= MAX_PER_ROW or i == #icons then
            if #rows > 0 then
                table.insert(rows, { type = ui.TYPE.Widget, props = { size = v2(1, GAP) } })
            end
            table.insert(rows, {
                type = ui.TYPE.Flex,
                props = { horizontal = true, arrange = ui.ALIGNMENT.End },
                content = ui.content(currentRow),
            })
            currentRow = {}
        end
    end

    root = ui.create {
        layer = 'HUD',
        type = ui.TYPE.Flex,
        props = {
            horizontal = false,
            arrange = ui.ALIGNMENT.End,
            relativePosition = v2(1, 1),
            anchor = v2(1, 1),
            position = v2(-247, -12),
        },
        content = ui.content(rows),
    }
end

return {
    engineHandlers = {
        onUpdate = function(dt)
            if I.UI and I.UI.getMode() ~= nil then
                if root and root.layout.props.visible ~= false then
                    root.layout.props.visible = false
                    root:update()
                end
                return
            elseif root and root.layout.props.visible == false then
                root.layout.props.visible = true
                root:update()
            end
            timer = timer + dt
            if timer < 0.5 then return end
            timer = 0
            local icons = getActiveEffectIcons()
            local key = table.concat(icons, '|')
            if key ~= lastKey then
                lastKey = key
                rebuild(icons)
            end
        end,
    },
}
