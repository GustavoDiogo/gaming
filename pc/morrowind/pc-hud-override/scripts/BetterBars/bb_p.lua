types = require('openmw.types')
NPC = require('openmw.types').NPC
core = require('openmw.core')
storage = require('openmw.storage')
MODNAME = "BetterBars"
thicknessSection = storage.playerSection('Settings'..MODNAME.."Size")
local sharedSection = storage.playerSection('BetterBars_Shared')
I = require("openmw.interfaces")
self = require("openmw.self")
nearby = require('openmw.nearby')
camera = require('openmw.camera')
util = require('openmw.util')
ui = require('openmw.ui')
auxUi = require('openmw_aux.ui')
async = require('openmw.async')
vfs = require('openmw.vfs')
KEY = require('openmw.input').KEY
input = require('openmw.input')
v2 = util.vector2
v3 = util.vector3
resources = types.Actor.stats.dynamic
local activeSpells = types.Actor.activeSpells(self)
local activeEffects = types.Actor.activeEffects(self)
local statCache = {
	health = resources.health(self),
	magicka = resources.magicka(self),
	fatigue = resources.fatigue(self),
}

ALTERNATIVE_ICON_COLORS = false

local colorKeys = { health = "HEALTH_COL", magicka = "MAGICKA_COL", fatigue = "FATIGUE_COL" }
local lagColorKeys = { health = "HEALTHLAG_COL", magicka = "MAGICKALAG_COL", fatigue = "FATIGUELAG_COL" }
local flashKeys = { health = "HEALTH_FLASHING_THRESHOLD", magicka = "MAGICKA_FLASHING_THRESHOLD", fatigue = "FATIGUE_FLASHING_THRESHOLD" }

--resources = {
--	health = function(actor) return  {base = 100, current = 50,modified = 50} end ,
--	magicka = function(actor) return {base = 100, current = 50,modified = 50} end ,
--	fatigue = function(actor) return {base = 100, current = 50,modified = 50} end ,
--}

local makeBorder = require("scripts.BetterBars.bb_makeborder")
local settings = require("scripts.BetterBars.bb_settings")
local pcScaleMigrated = false
if not sharedSection:get('pcScaleV3') then
	thicknessSection:set('THICKNESS', 21)
	thicknessSection:set('SPACING', 5)
	thicknessSection:set('LENGTH_MULT', 1.6)
	thicknessSection:set('MAX_LENGTH', 340)
	thicknessSection:set('LENGTH_EQUALIZER', 0.65)
	THICKNESS = 21
	SPACING = 5
	LENGTH_MULT = 1.6
	MAX_LENGTH = 340
	LENGTH_EQUALIZER = 0.65
	sharedSection:set('pcScaleV3', true)
	pcScaleMigrated = true
end
if not sharedSection:get('pcBindingsV1') then
	local inputBindings = storage.playerSection('OMWInputBindings')
	inputBindings:set('TPA_QuickWheel_Open_Equipment', {
		device = 'keyboard',
		button = KEY.Tab,
		type = 'action',
		key = 'TPA_QuickWheel_Open_Equipment',
	})
	inputBindings:set('TPA_QuickWheel_Open_Magic', {
		device = 'mouse',
		button = 4,
		type = 'action',
		key = 'TPA_QuickWheel_Open_Magic',
	})
	inputBindings:set('NGarde_settingsParryKeyBindKey', {
		device = 'mouse',
		button = 3,
		type = 'action',
		key = 'NGarde_parryActionKey',
	})
	sharedSection:set('pcBindingsV1', true)
end
if not sharedSection:get('pcQuickLootV1') then
	storage.playerSection('SettingsPlayerOwnlysQuickLootMisc'):set('R_DEPOSIT2', 'No')
	local qlKeys = storage.playerSection('SettingsPlayerOwnlysQuickLootKeybindings')
	qlKeys:set('ALT_KEY', KEY.E)
	qlKeys:set('TAKE_KEY', KEY.F)
	qlKeys:set('TAKE_ALL_KEY', KEY.R)
	sharedSection:set('pcQuickLootV1', true)
end
if not sharedSection:get('pcMapGiversV1') then
	local qglTrack = storage.playerSection('Settings:QGL:Tracking')
	qglTrack:set('tracking.questGivers', true)
	qglTrack:set('tracking.hudMarkers.enabled', true)
	qglTrack:set('tracking.hudMarkers.details', { givers = true, markers = true })
	qglTrack:set('tracking.advWMapMarkers.enabled', true)
	qglTrack:set('tracking.advWMapMarkers.details', { givers = true, markers = true })
	qglTrack:set('tracking.advWMapMarkers.size', 18)
	qglTrack:set('tracking.advWMapMarkers.wSize', 24)
	sharedSection:set('pcMapGiversV1', true)
end
local helpers = require("scripts.BetterBars.bb_helpers")
rgbToHsv,hsvToRgb = unpack(helpers)
local foreground = ui.texture { path = "textures/BetterBars_Bar.dds" }
local flashing = ui.texture { path = "textures/BetterBars_lowWarning.dds" }
local background = ui.texture { path = 'black' }
-- icon textures, one per resource
local iconTextures = {
	health  = ui.texture { path = "textures/BetterBars/health.png" },
	magicka = ui.texture { path = "textures/BetterBars/magicka.png" },
	fatigue = ui.texture { path = "textures/BetterBars/fatigue.png" },
}
local iconContainer = nil
local screenres = ui.screenSize()
local layerId = ui.layers.indexOf("Modal")
local uiSize = ui.layers[layerId].size
local uiScale = screenres.x / uiSize.x

local averageLength = 0
local containerAlpha = 1
widgets = {"magicka","fatigue", "health"}
local hudVisible = I.UI.isHudVisible()
local iterateWidgets = nil

function calculateBarPositions()
	verticalOffset = THICKNESS + (SPACING or 6)
	barThickness = THICKNESS
	startOffset = 12
	if POSITION == "Top Left" then
		startOffset = math.floor(verticalOffset/2)
	end
end
calculateBarPositions()

local function broadcastPosition()
	if not container then return end
	local pos = container.layout.props.position
	sharedSection:set("layout", {posX = pos.x, posY = pos.y})
end

-- builds a standalone UI root on the HUD layer, one icon per bar, mirroring the main container's layout
-- called fresh on makeUI and on every drag delta (simple + robust)
function makeIcons()
	if iconContainer then
		iconContainer:destroy()
		iconContainer = nil
	end
	if not SHOW_ICONS then return end
	if not container then return end

	local baseProps = container.layout.props
	local iconSize = barThickness
	local gap = 2 -- px between icon and bar left edge
	local offsetX = iconSize + gap -- how far left of the bar container the icons live

	-- one icon per bar, stacked the same way bars are stacked
	local content = {}
	local pos = POSITION == "Bottom Left" and 0 or (4-#widgets) * verticalOffset - barThickness
	for _, resource in pairs(widgets) do
		-- icon sits inside iconContainer bounds at x=0, bottom-aligned like bars
		table.insert(content, {
			type = ui.TYPE.Image,
			props = {
				resource = iconTextures[resource],
				color = ALTERNATIVE_ICON_COLORS and  _G[colorKeys[resource]] or _G[colorKeys[resource]],
				size = v2(iconSize, iconSize),
				anchor = v2(0, 1),
				relativePosition = v2(0, 1),
				position = v2(0, -pos),
				alpha = 1,
			},
		})
		pos = pos + verticalOffset
	end

	-- iconContainer has its own bounds: shifted left of bars, iconSize wide, same height as bars
	iconContainer = ui.create({
		type = ui.TYPE.Widget,
		layer = 'HUD',
		props = {
			position = baseProps.position - v2(offsetX, 0),
			size = v2(iconSize, baseProps.size.y),
			anchor = baseProps.anchor,
			relativePosition = baseProps.relativePosition,
			alpha = containerAlpha,
			visible = hudVisible,
		},
		content = ui.content(content),
	})
end

function makeUI()
	--print("make")
	borderFile = "thin"
	if BORDER_STYLE == "verythick" or BORDER_STYLE == "thick" then
		borderFile = "thick"
	end
	borderOffset = BORDER_STYLE == "verythick" and 4 or BORDER_STYLE == "thick" and 3 or BORDER_STYLE == "normal" and 2 or (BORDER_STYLE == "thin" or BORDER_STYLE == "max performance") and 1 or 0
	borderTemplate =  makeBorder(borderFile, borderColor or nil, borderOffset).borders
	local iconShift = SHOW_ICONS and (barThickness + 2) or 0
	container = ui.create({	--root
		type = ui.TYPE.Widget,
		layer = LOCKED and 'HUD' or 'Modal',
		props = {
			position = POSITION == "Bottom Left" and v2(194 + iconShift,-startOffset) or v2(startOffset + iconShift,startOffset),
			size = v2(-startOffset,3*verticalOffset),
			anchor = POSITION == "Bottom Left" and v2(0,1) or v2(0,0),
			relativePosition = POSITION == "Bottom Left" and v2(0,1) or v2(0,0),
			relativeSize = v2(1,0),
			alpha = containerAlpha,
		},
		content = ui.content {
			
		},
		userData = {
			windowStartPosition =saveData.pcWindowPos,
		},
		events = {
			mousePress = async:callback(function(data, elem)
				if data.button == 1 then
					if not container.layout.userData then
						container.layout.userData = {}
					end
					container.layout.userData.isDragging = true
					container.layout.userData.lastMousePos = data.position
				end
				container:update()
			end),
			
			mouseRelease = async:callback(function(data, elem)
				if container.layout.userData then
					container.layout.userData.isDragging = false
				end
				container:update()
			end),
			
			mouseMove = async:callback(function(data, elem)
				if container.layout.userData and container.layout.userData.isDragging then
					local delta = data.position - container.layout.userData.lastMousePos
					container.layout.userData.lastMousePos = data.position
					local newPosition = (container.layout.props.position or v2(0, 0)) + delta
					saveData.pcWindowPos = newPosition
					container.layout.props.position = newPosition
					container:update()
					makeIcons()
					broadcastPosition()
				end
			end),
		}
	})
	if saveData.pcWindowPos and not pcScaleMigrated then
		container.layout.props.position = saveData.pcWindowPos
	else
		saveData.pcWindowPos = container.layout.props.position
		pcScaleMigrated = false
	end
	
	local pos =  POSITION == "Bottom Left" and 0 or (4-#widgets) * verticalOffset - barThickness
	
	local totalLength = 0
	for _,resource in pairs(widgets) do
		totalLength = totalLength + statCache[resource].base
	end
	averageLength = totalLength /3
	

	for _,resource in pairs(widgets) do
		local current = statCache[resource].current
		local max = statCache[resource].base
		local newMax = max * (1-LENGTH_EQUALIZER) + averageLength * LENGTH_EQUALIZER
		local LENGTH_MULT = _G[resource] and _G[resource].LENGTH_MULT or newMax / math.max(1,max) * LENGTH_MULT
		if max <= 0 then
			LENGTH_MULT = 0
		end
		local backgroundStuff = ui.create({ --r.1
			type = ui.TYPE.Widget,
			props = {
				relativeSize  = v2(0,1),
				size = v2(max*LENGTH_MULT,0),
			},
			content = ui.content ({
				{
					type = ui.TYPE.Image,
					props = {
						resource = background,
						tileH = false,
						tileV = false,
						relativeSize  = v2(1,1),
						alpha = 0.5,
					},
				},
				BORDER_STYLE~="none" and 
				{ -- Border
					template = borderTemplate,
					props = {
						relativeSize  = v2(1,1),
						alpha = 0.5,
					}
				} or {},
			})
		})
		table.insert(container.layout.content, ui.create({ --r.1
				type = ui.TYPE.Widget,
				props = {
					size = v2(0,barThickness),
					anchor = v2(0,1),
					relativePosition = v2(0,1),
					relativeSize = v2(1,0),
					position = v2(0,-pos),
					},
				content = ui.content {
					backgroundStuff,
					ui.create({ --r.2
						type = ui.TYPE.Widget,
						props = {
							relativeSize  = v2(1,1)
						},
						content = ui.content ({
							LAGBAR and { -- Damage Bar r.2.lag
								name = "lag",
								type = ui.TYPE.Image,
								props = {
									resource = foreground,
									--relativePosition= v2(0,0.5),
									tileH = true,
									tileV = false,
									color =  _G[lagColorKeys[resource]],
									position = v2(borderOffset,borderOffset),
									--size = v2(-2,-3),
									size = v2(current*LENGTH_MULT-borderOffset*2,-borderOffset*2),
									relativeSize  = v2(0,1),
									alpha = 0.85,
								}
							} or {},
							{ -- HP Bar r.2.main
								name = "main",
								type = ui.TYPE.Image,
								props = {
									resource = foreground,
									tileH = false,
									tileV = false,
									color =  _G[colorKeys[resource]],
									--position = v2(1, 1),
									position = v2(borderOffset,borderOffset),
									size = v2(math.min(max,current)*LENGTH_MULT-borderOffset*2,-borderOffset*2),
									relativeSize  = v2(0,1),
								},
							},
							resource == "health" and HEALBAR and { -- Healing r.2.healing
								name = "healing",
								type = ui.TYPE.Image,
								props = {
									resource = foreground,
									tileH = true,
									tileV = false,
									color =  HEALING_COL,
									alpha = 0.45,
									size = v2(0,0),
									position = v2(-borderOffset,0),
									relativeSize  = v2(0,1),
								}
							} or {},
							TEXT ~= "hidden" and {
								name = 'text',
								type = ui.TYPE.Text,
								props = {
									text = TEXT == "current" and ""..math.floor(current) or math.floor(current).."/".. math.floor(max),
									textColor = util.color.rgba(1, 1, 1, 0.85),
									position = v2(2, -math.floor(barThickness/12)),
									textShadow = true,
									anchor = v2(0, 0.5),
									relativePosition = v2(0, 0.5),
									textSize = barThickness+math.floor(barThickness/6),
									textShadowColor = util.color.rgba(0,0,0,0.75)
								}
							} or {},
						})
					}),
					_G[flashKeys[resource]] >0 and ui.create{ -- r.3
						type = ui.TYPE.Image,
						props = {
							resource = flashing,
							tileH = false,
							tileV = false,
							color =  _G[lagColorKeys[resource]],
							--position = v2(1, 1),
							--position = v2(borderOffset,borderOffset),
							--size = v2(math.min(max,current)*LENGTH_MULT-borderOffset*2,-borderOffset*2),
							relativeSize  = v2(0,1),
							size = v2(max*LENGTH_MULT,0),
							alpha = 0,
						},
					} or {},
				}
			})
		)
		
		pos = pos+verticalOffset
		local barContainer = container.layout.content[#container.layout.content]
		local barContent = barContainer.layout.content
		local bgElement = barContent[1]
		local contentElement = barContent[2]
		local flashElement = barContent[3]
		
		local bgProps = bgElement.layout.props
		local mainProps = contentElement.layout.content["main"].props
		local lagProps = LAGBAR and contentElement.layout.content["lag"].props or nil
		local healingProps = (resource == "health" and HEALBAR) and contentElement.layout.content["healing"].props or nil
		local textProps = (TEXT ~= "hidden") and contentElement.layout.content["text"].props or nil
		local flashProps = (_G[flashKeys[resource]] > 0) and flashElement.layout.props or nil
		
		_G[resource] = { -- magicka, fatigue, health =
			barContainer = barContainer,
			bgElement = bgElement,
			contentElement = contentElement,
			flashElement = flashElement,
			bgProps = bgProps,
			mainProps = mainProps,
			lagProps = lagProps,
			healingProps = healingProps,
			textProps = textProps,
			flashProps = flashProps,
			max = max*LENGTH_MULT,
			current = current,
			cached = current,
			paused = current,
			lag = current,
			lagCached = current,
			timer = 0,
			lerp = current,
			LENGTH_MULT = LENGTH_MULT,
			flashing = false,
			lastMax = -1,
			lastLag = -1,
			lastLerp = -1,
			lastHealPos = -1,
			lastHealSize = -1,
			lastUpdate = core.getRealTime(),
		}
		if textProps then
			if TEXT_POS == "right" then
				textProps.position = v2(math.floor(max*LENGTH_MULT)-2,-1)
				textProps.anchor = v2(1,0.5)
			elseif TEXT_POS == "right outside" then
				textProps.position = v2(math.floor(max*LENGTH_MULT)+2,-1)
			end
		end
	end
	-- build icon column after bars so geometry (verticalOffset, barThickness, pos) is settled
	makeIcons()
	broadcastPosition()
end



local function lerpValues(old, new, dt)
	local mult = LERPSPEED
	
	if new > old then
		old = math.min(new,old*(1-dt*mult) + new*dt*mult)
	else
		old = math.max(new,old*(1-dt*mult) + new*dt*mult)
	end
	if math.abs(new-old) <1 then
		old = new
	end
	return old
end

local function ownlysLag(current, lerped, cached, paused, lag, timer, dt, drainSpeed, timerLength, treshold, max)
	lerped = lerpValues(lerped, current, dt)
	--lerped = math.max(current,lerped - dt * drainSpeed)
	if current > max then     -- fortify health workaround
		paused = current      -- fortify health workaround
	elseif paused > max then  -- fortify health workaround
		paused = max          -- fortify health workaround
	end                       -- fortify health workaround ctrl+f: math.min(max
	if current > paused then
		paused = current
	end
	if current > lag then
		lag = math.min(lerped, lag+0.2+(lerped-lag)/15) -- lerp to fix script-based magicka cost reductions
	end
	if current < cached -treshold then 
		timer = 0
	else
		timer = timer + dt 
	end
	if timer > timerLength then
		paused = current
	end
	if lag > paused  then 
		lag = math.max(paused,lag - dt * drainSpeed - (lag-paused)/1500)
		if  math.abs(lag - lerped) < 1 then
			lag = lerped
		end
	end
	--print(current,cached,paused,lag,timer,lerped)
	return paused, lag, timer, lerped
end

local spellsWithRestoreHealth = {}
local potionConsumed = false
local function hasRestoreHealth(spell)
	local id = spell.id
	if spellsWithRestoreHealth[id] ~= nil then
		return spellsWithRestoreHealth[id]
	end
	local source = core.magic.spells.records[id] or types.Potion.records[id] or types.Ingredient.records[id]
	-- Enchanted item (equipped)
	if not source and spell.item then
		local enchantId = spell.item.type.record(spell.item).enchant or ""
		source = core.magic.enchantments.records[enchantId]
	end
	-- Scroll (item may already be consumed)
	if not source then
		local bookRecord = types.Book.records[id]
		if bookRecord then
			local enchantId = bookRecord.enchant or ""
			source = core.magic.enchantments.records[enchantId]
		end
	end
	local result = false
	if source then
		for _, eff in pairs(source.effects) do
			if eff.id == "restorehealth" then
				result = true
				break
			end
		end
	else
		result = true
	end
	spellsWithRestoreHealth[id] = result
	return result
end

function calculateHealing(actor)
	local magnitude = activeEffects:getEffect("restorehealth").magnitude
	--print(magnitude) -- is 0 when having just consumed a potion in the inventory
	if (not magnitude or magnitude <= 0.3) and not potionConsumed then return 0 end
	local timeBand = 3
	local incomingHealing = 0
	for a, b in pairs(activeSpells) do
		if hasRestoreHealth(b) then
			for c, d in pairs(b.effects) do
				if d.id == "restorehealth" then
					local duration = math.max(0, math.min(timeBand, d.durationLeft or timeBand))
					incomingHealing = incomingHealing + (d.maxMagnitude + d.minMagnitude) / 2 * duration
				end
			end
		end
	end
	return incomingHealing
end

local function onConsume(item)
	if not HEALBAR then return end
	if not core.isWorldPaused() then return end
	local record = types.Potion.records[item.recordId]
	if not record then return end
	for _, eff in pairs(record.effects) do
		if eff.id == "restorehealth" then
			potionConsumed = true
			async:newUnsavableSimulationTimer(0.05, function() potionConsumed = false end)
			return
		end
	end
end

function update(bar, resource, dt, treshold)
	local shouldUpdate = false
	local current = statCache[resource].current
	local max = statCache[resource].base
	local healing = 0
	local drainSpeed =  LERPSPEED
	local timerLength = LAGDURATION

	
	bar.paused, bar.lag, bar.timer, bar.lerp = ownlysLag(current, bar.lerp, bar.cached, bar.paused, bar.lag, bar.timer, dt, drainSpeed, timerLength, treshold, max)
	local refreshLayering = 0
	local bench = nil
	
	bar.max = lerpValues(bar.max, max*bar.LENGTH_MULT, dt)
	if math.abs(math.floor(bar.lastMax) - math.floor(bar.max)) >= 1 or updateAll then
		bar.bgProps.size = v2( math.floor(bar.max),0)
		bar.bgElement:update()
		--print("up")
		refreshLayering = 2
		if bar.textProps and TEXT_POS ~= "left" then
			if TEXT_POS == "right" then
				bar.textProps.position = v2(math.floor(bar.max)-2,0)
				bar.textProps.anchor = v2(1,0.5)
			elseif TEXT_POS == "right outside" then
				bar.textProps.position = v2(math.floor(bar.max)+2,0)
			end
			shouldUpdate = true
		end
	end
	if bar.textProps and math.floor(current) ~= math.floor(bar.cached) then
		shouldUpdate = true
	end
	
	local newLag = bar.lag*bar.LENGTH_MULT-borderOffset*2
	if LAGBAR and math.abs(math.floor(newLag) - math.floor(bar.lastLag)) >= 1 then
		shouldUpdate = true
	end
	
	local newLerp = math.min(bar.max, bar.lerp* bar.LENGTH_MULT)  - borderOffset*2
	if math.abs(math.floor(newLerp) - math.floor(bar.lastLerp)) >= 1 then
		shouldUpdate = true
	end
	if math.abs(bar.lerp - max) < 1 and bar.lerp ~= max then
		shouldUpdate = true
	end
	
	local newHealPos 
	local newHealSize
	if resource == "health" and HEALBAR then
		healing = calculateHealing(self)
		local healingTarget = current + healing
		newHealPos = newLerp + borderOffset
		newHealSize = math.floor(healingTarget * bar.LENGTH_MULT-borderOffset) - math.floor(newHealPos)--healing*bar.LENGTH_MULT
		if math.abs(math.floor(newHealPos) - bar.lastHealPos) >= 1 
		or math.abs(math.floor(newHealSize) - bar.lastHealSize) >= 1 then
			shouldUpdate = true
		end
	end
	--
	local newFlashing = math.max(0,current/max) < _G[flashKeys[resource]] and (bar.flashing or 0)+dt
	local updateFlashing = false
	if bar.flashing or newFlashing then
		if not newFlashing then --turn off flashing
			bar.flashProps.alpha = 0
			updateFlashing = true
			if bar.textProps and TEXT_POS ~= "left" then
				bar.textProps.textColor = util.color.rgba(1, 1, 1, 0.85)
				shouldUpdate = true
			end
		elseif not bar.flashing or newFlashing+dt/5 > 1/60 then
			local col = _G[lagColorKeys[resource]]
			local flashBrightness = (col.r+col.g+col.b)/3
			bar.flashProps.alpha = math.min(1,math.abs(math.sin(core.getRealTime()*5))*(1.33-flashBrightness))
			bar.flashProps.size = v2(math.floor(bar.max),0)
			updateFlashing = true
			if not bar.flashing and bar.textProps and TEXT_POS ~= "left" then -- turn on colored text if right
				local h,s,v = rgbToHsv(col.r,col.g,col.b)
				local r,g,b = hsvToRgb(h,0.95,1)
				bar.textProps.textColor = util.color.rgba(r,g,b, 0.85)
				shouldUpdate = true
			end
			newFlashing = 0
		end
		bar.flashing = newFlashing
	end
	
	if shouldUpdate or updateAll then
		if LAGBAR then
			bar.lagProps.size = v2(math.floor(newLag),-borderOffset*2)
			bar.lagCached = bar.lag
		end
		bar.mainProps.size = v2(math.floor(newLerp),-borderOffset*2)
		if resource == "health" and HEALBAR then
			bar.healingProps.position = v2(math.floor(newHealPos)+0.99,borderOffset)
			bar.healingProps.size = v2(math.floor(newHealSize),-borderOffset*2)
			bar.lastHealPos = math.floor(newHealPos)
			bar.lastHealSize = math.floor(newHealSize)
		end
		if bar.textProps then
			bar.textProps.text = TEXT == "current" and ""..math.floor(current) or math.floor(current).."/".. math.floor(max)
		end
		bar.contentElement:update()
		refreshLayering = refreshLayering-1
		--print("upd")
	end
	if (updateFlashing or bar.shouldUpdateFlashing) and _G[flashKeys[resource]] > 0 then
		bar.flashElement:update()
		refreshLayering = refreshLayering-1
		bar.shouldUpdateFlashing = false
		--print("upd")
	end
	if refreshLayering > 0 then
		bar.barContainer:update()
		--print("upd")
	end
	if shouldUpdate and bar.flashing then
		bar.shouldUpdateFlashing = true --fixes some weird rare flicker
	end
	
	--print(I.UI.isHudVisible())
	bar.lastMax = bar.max
	bar.lastLag = newLag
	bar.lastLerp = newLerp
	bar.cached = current
end

local function chargenFinished()
	if saveData.chargenFinished then
		return true
	end
	if types.Player.getBirthSign(self) ~= "" then
		saveData.chargenFinished = true
		return true
	end
    if types.Player.isCharGenFinished(self) then
		saveData.chargenFinished = true
        return true
    end
	if types.Actor.inventory(self):find("chargen statssheet") then
		saveData.chargenFinished = true
		return true
	end
	return false
end


local pcQuestGiverTimer = 0
local pcQuestGiverLastCount = -1
local pcQglLoaded = false
local pcQuestBase, pcPlayerQuests, pcDataHandler, pcQuestCategory = nil, nil, nil, nil

local function updatePCQuestGiverHUDMarkers(dt)
	pcQuestGiverTimer = pcQuestGiverTimer + dt
	if pcQuestGiverTimer < 1.0 then return end
	pcQuestGiverTimer = 0
	if not I.HUDMarkers or not I.HUDMarkers.setMarkers then return end
	if not pcQglLoaded then
		local ok1, qb = pcall(require, "scripts.quest_guider_lite.questBase")
		local ok2, pq = pcall(require, "scripts.quest_guider_lite.playerQuests")
		local ok3, dh = pcall(require, "scripts.quest_guider_lite.storage.playerDataHandler")
		local ok4, qc = pcall(require, "scripts.quest_guider_lite.questCategory")
		if ok1 and ok2 and ok3 and ok4 then
			pcQuestBase, pcPlayerQuests, pcDataHandler, pcQuestCategory = qb, pq, dh, qc
			pcQglLoaded = true
		else
			return
		end
	end
	if not pcDataHandler.isReady() then return end
	local markers = {}
	for _, actor in ipairs(nearby.actors) do
		if actor ~= self and actor:isValid() and not types.Actor.isDead(actor) then
			local ok, diaIds = pcall(pcQuestBase.getGiverQuests, actor)
			if ok and diaIds and next(diaIds) then
				local qNames = {}
				for diaId in pairs(diaIds) do
					local okN, qn = pcall(pcPlayerQuests.getQuestNameByDiaId, diaId)
					if okN and qn then table.insert(qNames, qn) end
				end
				if #qNames > 0 then
					table.insert(markers, {
						object = actor,
						icon = "textures/icons/quest_guider/HUDExclamationMark.dds",
						color = pcQuestCategory.colorArray(diaIds, qNames),
						scale = 1.8,
						offsetMult = 1.0,
						offset = v3(0, 0, 22),
						range = 80,
						opacity = 1.0,
						raytracing = false,
					})
				end
			end
		end
	end
	I.HUDMarkers.setMarkers("PCQuestGivers", markers)
	if #markers ~= pcQuestGiverLastCount then
		pcQuestGiverLastCount = #markers
		print("[PCQuestGivers] active floating ! markers: " .. tostring(#markers))
	end
end

function onFrame(dt)
	dt = core.getRealFrameDuration()
	updatePCQuestGiverHUDMarkers(dt)
	
	--updateAll = false
	-- Step 1: Calculate base LENGTH_MULT for each resource (with LENGTH_EQUALIZER if enabled)
	if _G["LENGTH_EQUALIZER"] > 0 then
		local totalLength = 0
		for _,resource in pairs(widgets) do
			totalLength = totalLength + statCache[resource].base
		end
		--if math.abs(averageLength -totalLength /3) > 2 then
		--	updateAll = true
		--end
		averageLength = totalLength /3
		for a,resource in pairs(widgets) do
			local max = statCache[resource].base
			if max <= 0 then
				_G[resource].LENGTH_MULT = 0
			else
				local newMax = max * (1-LENGTH_EQUALIZER) + averageLength * LENGTH_EQUALIZER
				_G[resource].LENGTH_MULT = newMax / max * LENGTH_MULT
			end
		end
	else
		for a,resource in pairs(widgets) do
			_G[resource].LENGTH_MULT = LENGTH_MULT
		end
	end
	
	-- Step 2: Apply MAX_LENGTH cap independently (find what the longest bar would be)
	local maxLength = 0
	for a,resource in pairs(widgets) do
		local wouldBeLength = statCache[resource].base * _G[resource].LENGTH_MULT
		maxLength = math.max(maxLength, wouldBeLength)
	end
	
	-- Step 3: If longest bar exceeds MAX_LENGTH, scale everything down proportionally
	if maxLength > MAX_LENGTH then
		local cappingFactor = MAX_LENGTH / maxLength
		for a,resource in pairs(widgets) do
			_G[resource].LENGTH_MULT = _G[resource].LENGTH_MULT * cappingFactor
		end
	end
	
	local newscreenres = ui.screenSize()
	if not container then
		makeUI()
		screenres=newscreenres
	elseif newscreenres.x ~=screenres.x or newscreenres.y ~=screenres.y then
		container:destroy()
		if iconContainer then iconContainer:destroy() iconContainer = nil end
		makeUI()
		screenres=newscreenres
	end
	
	if PERFORMANCE_MODE then
		iterateWidgets = next(widgets, iterateWidgets) or next(widgets)
		local resource = widgets[iterateWidgets]
		local now = core.getRealTime()
		dt = now - _G[resource].lastUpdate
		_G[resource].lastUpdate = now
		update(_G[resource], resource, dt, resource == "fatigue" and 1 or 0)
	else
		for _,resource in pairs(widgets) do
			update(_G[resource], resource, dt, resource == "fatigue" and 1 or 0)
		end
	end
	if (I.UI.isHudVisible() and chargenFinished()) ~= hudVisible then
		hudVisible = I.UI.isHudVisible() and chargenFinished()
		container.layout.props.visible = hudVisible
		container:update()
		if iconContainer then
			iconContainer.layout.props.visible = hudVisible
			iconContainer:update()
		end
		--print("upd")
	end
end


if input.triggers["MenuMouseWheelUp"] then
	input.registerTriggerHandler("MenuMouseWheelUp", async:callback(function()
		local vertical = 1
		if container and container.layout.userData.isDragging then
			--if input.isShiftPressed() then
			--	uiSection:set("BACKGROUND_ALPHA", math.min(1, math.max(0, BACKGROUND_ALPHA + vertical/10)))
			--else
				thicknessSection:set("THICKNESS", math.max(1, THICKNESS + vertical)) -- minimum 5 to keep readable
			--end
		end
	end))
end
if input.triggers["MenuMouseWheelDown"] then
	input.registerTriggerHandler("MenuMouseWheelDown", async:callback(function()
		local vertical = -1
		if container and container.layout.userData.isDragging then
			--if input.isShiftPressed() then
			--	uiSection:set("BACKGROUND_ALPHA", math.min(1, math.max(0, BACKGROUND_ALPHA + vertical/10)))
			--else
				thicknessSection:set("THICKNESS", math.max(1, THICKNESS + vertical)) -- minimum 5 to keep readable
			--end
		end
	end))
end



local function onLoad(data)
	saveData = data or {}
	makeUI()
end

local function onSave()
	return saveData
end

local function setAlpha(alpha)
	containerAlpha = alpha
	if container then
		container.layout.props.alpha = containerAlpha
		container:update()
	end
	if iconContainer then
		iconContainer.layout.props.alpha = containerAlpha
		iconContainer:update()
	end
end

return {    
	engineHandlers = {
		onFrame = onFrame,		
		onLoad = onLoad,
		onInit = onLoad,
		onSave = onSave,
		onConsume = onConsume,
		--onKeyPress = onKey
    },
	eventHandlers = {
		BetterBars_setAlpha = setAlpha,
	}
}