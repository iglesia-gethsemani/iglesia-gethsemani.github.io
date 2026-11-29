-- Letras Gethsemaní
-- Al abrir OBS: arranca el servidor, quita las fuentes/escenas Letra
-- y deja el video de Biblia debajo del texto en Texto Bíblico.

local obs = obslua

local NODE_CANDIDATES = {
  "/opt/homebrew/bin/node",
  "/usr/local/bin/node",
  "/usr/bin/node",
}
local CHURCH = "/Users/josue/Documents/iglesia-gethsemani.github.io"
local SERVER_JS = CHURCH .. "/scripts/lyrics/server.mjs"
local LOG = "/tmp/gethsemani-lyrics.log"
local API = "http://127.0.0.1:8099"
local VIDEO_FILE = os.getenv("HOME") .. "/Library/Application Support/obs-studio/media/bible-loop.mp4"
local BIBLE_VIDEO = "Video Biblia"
local BIBLE_SCENE = "Texto Bíblico"
local BROWSER_CSS = "body { background-color: rgba(0, 0, 0, 0); margin: 0px auto; overflow: hidden; }"
local BANNER_OLD = {
  ["Origen de color"] = true,
  ["Imagen 3"] = true,
  ["Texto (FreeType 2)"] = true,
  ["Texto (FreeType 2) 2"] = true,
  ["Texto (FreeType 2) 2 2"] = true,
  ["Color"] = true,
  ["Info"] = true,
}
local BANNERS = {
  { source = "Banner Dirige", url = "/lower?kind=dirige&v=2", w = 1920, h = 214, y = 866, scenes = { "Cámara Central", "Coro" }, visible = false },
  { source = "Banner Predicador", url = "/lower?kind=predicador&v=2", w = 1920, h = 214, y = 866, scenes = { "Cámara Central", "Coro" }, visible = false },
  { source = "Banner Tema", url = "/lower?kind=tema&v=2", w = 1920, h = 214, y = 866, scenes = { "Cámara Central", "Coro", "Congregación" }, visible = false },
  { source = "Banner Info", url = "/lower?kind=info&v=2", w = 1920, h = 214, y = 866, scenes = { "Cámara Central", "Coro", "Congregación", "Video inicio y salida", "Imagen Pred" }, visible_on = { ["Video inicio y salida"] = true, ["Imagen Pred"] = true } },
}
local COUNTDOWN_NAME = "Contador 2 min"
local COUNTDOWN_SCENES = { "Video inicio y salida", "Imagen Pred" }
local OLD_GROUPS = { "Dirige", "Predicador", "Tema Predicación", "Info Mov" }

local JUNK_NAMES = {
  "▶ Letra",
  "◀ Letra",
  "⊘ Letra",
  "▶ Letra siguiente",
  "◀ Letra anterior",
  "⊘ Ocultar letra",
}

-- Nombres que Control OBS muestra en Deck → OBS Hotkey / Toggle Filter.
local DECK_PARENT = "Navegador"
local DECK_FILTERS = {
  { name = "▶ Letra siguiente", path = "/api/next" },
  { name = "◀ Letra anterior", path = "/api/prev" },
  { name = "⊘ Ocultar letra", path = "/api/blank" },
}

local hk_next, hk_prev, hk_blank
local shutting_down = false
local node_bin = nil
local setup_tries = 0
local timer_on = false
local deck_timer_on = false
local banners_held = false
local banners_saved = {}
local banner_timer_on = false
local LIVE_FLAG = "/tmp/gethsemani-lyrics-live"

local function log(msg)
  obs.script_log(obs.LOG_INFO, "[letras] " .. tostring(msg))
end

local function file_exists(path)
  local f = io.open(path, "r")
  if f then f:close() return true end
  return false
end

local function find_node()
  if node_bin then return node_bin end
  for _, path in ipairs(NODE_CANDIDATES) do
    if file_exists(path) then
      node_bin = path
      return node_bin
    end
  end
  return nil
end

-- /bin/sh en segundo plano. No usar zsh (( )): eso es aritmética y deja OBS congelado.
local function spawn_detached(cmd)
  os.execute("/bin/sh -c " .. string.format("%q", "(" .. cmd .. ") >/dev/null 2>&1 &"))
end

local function port_up()
  local h = io.popen("/usr/bin/curl -sS -m 1 -o /dev/null -w '%{http_code}' " .. API .. "/api/state 2>/dev/null")
  if not h then return false end
  local code = h:read("*a") or ""
  h:close()
  return code == "200"
end

local function post(path)
  if shutting_down then return end
  spawn_detached(string.format("/usr/bin/curl -sS -m 2 -X POST %s%s >/dev/null 2>&1", API, path))
end

local function ensure_server()
  if shutting_down then return end
  if port_up() then return end
  local node = find_node()
  if not node or not file_exists(SERVER_JS) then return end
  spawn_detached(string.format("/usr/bin/nohup %q %q >>%q 2>&1", node, SERVER_JS, LOG))
end

local function is_junk_name(name)
  if not name then return false end
  for _, n in ipairs(JUNK_NAMES) do
    if name == n then return true end
  end
  return false
end

local function remove_letra_junk()
  if shutting_down then return end

  local current = obs.obs_frontend_get_current_scene()
  local current_name = current and obs.obs_source_get_name(current) or nil
  if current then obs.obs_source_release(current) end

  if is_junk_name(current_name) then
    local scenes = obs.obs_frontend_get_scenes()
    if scenes ~= nil then
      for _, src in ipairs(scenes) do
        if obs.obs_source_get_name(src) == "Cámara Central" then
          obs.obs_frontend_set_current_scene(src)
          break
        end
      end
      obs.source_list_release(scenes)
    end
  end

  local scenes = obs.obs_frontend_get_scenes()
  if scenes ~= nil then
    for _, scene_source in ipairs(scenes) do
      local scene = obs.obs_scene_from_source(scene_source)
      if scene ~= nil then
        local items = obs.obs_scene_enum_items(scene)
        if items ~= nil then
          for _, item in ipairs(items) do
            local src = obs.obs_sceneitem_get_source(item)
            local name = obs.obs_source_get_name(src)
            if is_junk_name(name) then
              obs.obs_sceneitem_remove(item)
            end
          end
          obs.sceneitem_list_release(items)
        end
      end
    end
    obs.source_list_release(scenes)
  end

  for _, name in ipairs(JUNK_NAMES) do
    local src = obs.obs_get_source_by_name(name)
    if src ~= nil then
      local id = obs.obs_source_get_unversioned_id(src)
      -- No borrar filtros del Deck (mismo nombre, no son escenas).
      if id == "scene" then
        obs.obs_source_remove(src)
      end
      obs.obs_source_release(src)
    end
  end
end

local function ensure_browser_source(name, url, width, height, restart_when_active)
  local src = obs.obs_get_source_by_name(name)
  local settings = obs.obs_data_create()
  obs.obs_data_set_string(settings, "url", url)
  obs.obs_data_set_int(settings, "width", width or 1920)
  obs.obs_data_set_int(settings, "height", height or 214)
  obs.obs_data_set_bool(settings, "shutdown", false)
  obs.obs_data_set_bool(settings, "restart_when_active", restart_when_active and true or false)
  obs.obs_data_set_string(settings, "css", BROWSER_CSS)
  if src == nil then
    src = obs.obs_source_create("browser_source", name, settings, nil)
    log("Fuente " .. name)
  else
    local current = obs.obs_source_get_settings(src)
    local needs = obs.obs_data_get_string(current, "url") ~= url
      or obs.obs_data_get_int(current, "width") ~= (width or 1920)
      or obs.obs_data_get_int(current, "height") ~= (height or 214)
    obs.obs_data_release(current)
    if needs then
      obs.obs_source_update(src, settings)
    end
  end
  obs.obs_data_release(settings)
  return src
end

local function hide_old_banner_parts(scene)
  local items = obs.obs_scene_enum_items(scene)
  if items == nil then return end
  for _, item in ipairs(items) do
    local src = obs.obs_sceneitem_get_source(item)
    local name = obs.obs_source_get_name(src)
    if BANNER_OLD[name] then
      obs.obs_sceneitem_set_visible(item, false)
    end
  end
  obs.sceneitem_list_release(items)
end

local function place_in_container(container_name, src, visible, width, height, y, to_top)
  local container = obs.obs_get_source_by_name(container_name)
  if container == nil then return end
  local scene = obs.obs_scene_from_source(container)
  if scene == nil then
    scene = obs.obs_group_from_source(container)
  end
  if scene == nil then
    obs.obs_source_release(container)
    return
  end
  local src_name = obs.obs_source_get_name(src)
  local item = obs.obs_scene_find_source(scene, src_name)
  if item == nil then
    item = obs.obs_scene_add(scene, src)
  end
  if item ~= nil then
    obs.obs_sceneitem_set_visible(item, visible)
    local pos = obs.vec2()
    pos.x = 0
    pos.y = y or 0
    obs.obs_sceneitem_set_pos(item, pos)
    pcall(function()
      obs.obs_sceneitem_set_bounds_type(item, obs.OBS_BOUNDS_STRETCH)
      local bounds = obs.vec2()
      bounds.x = width
      bounds.y = height
      obs.obs_sceneitem_set_bounds(item, bounds)
    end)
    if to_top then
      obs.obs_sceneitem_set_order(item, obs.OBS_ORDER_MOVE_TOP)
    end
  end
  obs.obs_source_release(container)
end

local function hide_named_item(scene_name, source_name)
  local container = obs.obs_get_source_by_name(scene_name)
  if container == nil then return end
  local scene = obs.obs_scene_from_source(container)
  if scene ~= nil then
    local item = obs.obs_scene_find_source(scene, source_name)
    if item ~= nil then
      obs.obs_sceneitem_set_visible(item, false)
    end
  end
  obs.obs_source_release(container)
end

local function ensure_banners()
  if shutting_down then return end
  for _, spec in ipairs(BANNERS) do
    local src = ensure_browser_source(spec.source, API .. spec.url, spec.w, spec.h, false)
    if src ~= nil then
      for _, scene_name in ipairs(spec.scenes) do
        local vis = spec.visible
        if spec.visible_on and spec.visible_on[scene_name] then vis = true end
        if vis == nil then vis = false end
        place_in_container(scene_name, src, vis, spec.w, spec.h, spec.y, true)
      end
      obs.obs_source_release(src)
    end
  end
  local count = ensure_browser_source(COUNTDOWN_NAME, API .. "/clock", 1920, 1080, false)
  if count ~= nil then
    for _, scene_name in ipairs(COUNTDOWN_SCENES) do
      place_in_container(scene_name, count, true, 1920, 1080, 0, true)
    end
    obs.obs_source_release(count)
  end
  for _, scene_name in ipairs({ "Cámara Central", "Coro", "Congregación", "Video inicio y salida", "Imagen Pred" }) do
    for _, group_name in ipairs(OLD_GROUPS) do
      hide_named_item(scene_name, group_name)
    end
  end
end

local function update_browser(name, url, restart_when_active)
  local src = obs.obs_get_source_by_name(name)
  if src == nil then return end
  local settings = obs.obs_source_get_settings(src)
  local current = obs.obs_data_get_string(settings, "url")
  local needs = current ~= url
    or obs.obs_data_get_string(settings, "css") ~= BROWSER_CSS
    or obs.obs_data_get_bool(settings, "restart_when_active") ~= restart_when_active
  obs.obs_data_set_string(settings, "url", url)
  obs.obs_data_set_bool(settings, "shutdown", false)
  obs.obs_data_set_bool(settings, "restart_when_active", restart_when_active)
  obs.obs_data_set_string(settings, "css", BROWSER_CSS)
  obs.obs_data_set_int(settings, "width", 1920)
  obs.obs_data_set_int(settings, "height", 1080)
  if needs then
    obs.obs_source_update(src, settings)
  end
  obs.obs_data_release(settings)
  obs.obs_source_release(src)
end

local function ensure_bible_scene()
  if shutting_down then return end
  update_browser("Navegador", API .. "/overlay?v=13", false)
  update_browser("Navegador 2", API .. "/overlay?mode=full&v=13", true)

  if not file_exists(VIDEO_FILE) then
    log("No está el video de Biblia en " .. VIDEO_FILE)
    return
  end

  local src = obs.obs_get_source_by_name(BIBLE_VIDEO)
  local created = false
  if src == nil then
    local settings = obs.obs_data_create()
    obs.obs_data_set_bool(settings, "is_local_file", true)
    obs.obs_data_set_string(settings, "local_file", VIDEO_FILE)
    obs.obs_data_set_bool(settings, "looping", true)
    obs.obs_data_set_bool(settings, "restart_on_activate", true)
    obs.obs_data_set_bool(settings, "close_when_inactive", false)
    src = obs.obs_source_create("ffmpeg_source", BIBLE_VIDEO, settings, nil)
    obs.obs_data_release(settings)
    created = true
  else
    local settings = obs.obs_source_get_settings(src)
    local current_file = obs.obs_data_get_string(settings, "local_file")
    local needs = current_file ~= VIDEO_FILE
      or not obs.obs_data_get_bool(settings, "looping")
      or not obs.obs_data_get_bool(settings, "is_local_file")
    if needs then
      obs.obs_data_set_bool(settings, "is_local_file", true)
      obs.obs_data_set_string(settings, "local_file", VIDEO_FILE)
      obs.obs_data_set_bool(settings, "looping", true)
      obs.obs_data_set_bool(settings, "restart_on_activate", true)
      obs.obs_data_set_bool(settings, "close_when_inactive", false)
      obs.obs_source_update(src, settings)
    end
    obs.obs_data_release(settings)
  end
  if src == nil then return end
  obs.obs_source_set_enabled(src, true)

  local scenes = obs.obs_frontend_get_scenes()
  if scenes ~= nil then
    for _, scene_source in ipairs(scenes) do
      if obs.obs_source_get_name(scene_source) == BIBLE_SCENE then
        local scene = obs.obs_scene_from_source(scene_source)
        local item = obs.obs_scene_find_source(scene, BIBLE_VIDEO)
        if item == nil then
          item = obs.obs_scene_add(scene, src)
        end
        if item ~= nil then
          obs.obs_sceneitem_set_visible(item, true)
          obs.obs_sceneitem_set_order(item, obs.OBS_ORDER_MOVE_BOTTOM)
          pcall(function()
            obs.obs_sceneitem_set_bounds_type(item, obs.OBS_BOUNDS_SCALE_OUTER)
            local bounds = obs.vec2()
            bounds.x = 1920
            bounds.y = 1080
            obs.obs_sceneitem_set_bounds(item, bounds)
          end)
        end
      end
    end
    obs.source_list_release(scenes)
  end

  if created then
    log("Fuente Video Biblia lista")
  end
  obs.obs_source_release(src)
end

local function make_noop_filter(name)
  local ids = { "crop_filter", "color_filter_v2", "color_filter" }
  for _, id in ipairs(ids) do
    local settings = obs.obs_data_create()
    if id == "crop_filter" then
      obs.obs_data_set_int(settings, "left", 0)
      obs.obs_data_set_int(settings, "top", 0)
      obs.obs_data_set_int(settings, "right", 0)
      obs.obs_data_set_int(settings, "bottom", 0)
    end
    local filter = obs.obs_source_create_private(id, name, settings)
    if filter == nil then
      filter = obs.obs_source_create(id, name, settings, nil)
    end
    obs.obs_data_release(settings)
    if filter ~= nil then
      return filter
    end
  end
  return nil
end

local function ensure_deck_filters()
  if shutting_down then return false end
  local parent = obs.obs_get_source_by_name(DECK_PARENT)
  if parent == nil then return false end
  for _, spec in ipairs(DECK_FILTERS) do
    local filter = obs.obs_source_get_filter_by_name(parent, spec.name)
    if filter == nil then
      filter = make_noop_filter(spec.name)
      if filter ~= nil then
        obs.obs_source_set_enabled(filter, false)
        obs.obs_source_filter_add(parent, filter)
        log("Filtro tablet: " .. spec.name)
      end
    end
    if filter ~= nil then
      obs.obs_source_release(filter)
    end
  end
  obs.obs_source_release(parent)
  return true
end

local function lyrics_are_live()
  local f = io.open(LIVE_FLAG, "r")
  if f then
    local v = f:read("*l") or "0"
    f:close()
    return v == "1"
  end
  local h = io.popen("/usr/bin/curl -sS -m 0.3 " .. API .. "/api/state 2>/dev/null")
  if not h then return false end
  local body = h:read("*a") or ""
  h:close()
  return body:find('"blank":false', 1, true) ~= nil
end

local function each_banner_item(fn)
  for _, spec in ipairs(BANNERS) do
    for _, scene_name in ipairs(spec.scenes) do
      local container = obs.obs_get_source_by_name(scene_name)
      if container ~= nil then
        local scene = obs.obs_scene_from_source(container)
        if scene ~= nil then
          local item = obs.obs_scene_find_source(scene, spec.source)
          if item ~= nil then
            fn(spec.source, scene_name, item)
          end
        end
        obs.obs_source_release(container)
      end
    end
  end
end

local function hide_banners_for_lyrics()
  banners_saved = {}
  local any = false
  each_banner_item(function(source, scene_name, item)
    local vis = obs.obs_sceneitem_visible(item)
    banners_saved[source .. "\t" .. scene_name] = vis
    if vis then
      obs.obs_sceneitem_set_visible(item, false)
      any = true
    end
  end)
  banners_held = true
  if any then
    log("Letra en vivo: banners ocultos")
  end
end

local function restore_banners_after_lyrics()
  each_banner_item(function(source, scene_name, item)
    if banners_saved[source .. "\t" .. scene_name] == true then
      obs.obs_sceneitem_set_visible(item, true)
    end
  end)
  banners_saved = {}
  banners_held = false
end

local function sync_banners_with_lyrics()
  if shutting_down then return end
  local live = lyrics_are_live()
  if live then
    if not banners_held then
      hide_banners_for_lyrics()
    else
      each_banner_item(function(_, _, item)
        if obs.obs_sceneitem_visible(item) then
          obs.obs_sceneitem_set_visible(item, false)
        end
      end)
    end
  elseif banners_held then
    restore_banners_after_lyrics()
  end
end

local function deck_poll()
  if shutting_down then return end
  local parent = obs.obs_get_source_by_name(DECK_PARENT)
  if parent ~= nil then
    for _, spec in ipairs(DECK_FILTERS) do
      local filter = obs.obs_source_get_filter_by_name(parent, spec.name)
      if filter ~= nil then
        if obs.obs_source_enabled(filter) then
          obs.obs_source_set_enabled(filter, false)
          post(spec.path)
        end
        obs.obs_source_release(filter)
      end
    end
    obs.obs_source_release(parent)
  end
end

local function start_banner_timer()
  if shutting_down or banner_timer_on then return end
  banner_timer_on = true
  obs.timer_add(sync_banners_with_lyrics, 400)
end

local function start_deck_timer()
  if shutting_down or deck_timer_on then return end
  deck_timer_on = true
  obs.timer_add(deck_poll, 250)
end

local function setup_tick()
  if shutting_down then
    obs.timer_remove(setup_tick)
    timer_on = false
    return
  end
  if setup_tries == 0 then
    ensure_server()
  end
  remove_letra_junk()
  ensure_bible_scene()
  ensure_banners()
  ensure_deck_filters()
  start_deck_timer()
  start_banner_timer()
  sync_banners_with_lyrics()
  setup_tries = setup_tries + 1
  if setup_tries >= 2 then
    obs.timer_remove(setup_tick)
    timer_on = false
  end
end

local function start_setup()
  if shutting_down or timer_on then return end
  timer_on = true
  setup_tries = 0
  setup_tick()
  obs.timer_add(setup_tick, 1500)
end

-- Suelta el dispositivo USB antes de que OBS intente consultarlo al salir.
local function release_devices()
  shutting_down = true
  pcall(function()
    obs.timer_remove(setup_tick)
  end)
  pcall(function()
    obs.timer_remove(deck_poll)
  end)
  pcall(function()
    obs.timer_remove(sync_banners_with_lyrics)
  end)
  pcall(function()
    obs.timer_remove(ensure_server)
  end)
  deck_timer_on = false
  banner_timer_on = false
  local names = {
    "Nueva intro",
  }
  for _, name in ipairs(names) do
    local src = obs.obs_get_source_by_name(name)
    if src ~= nil then
      pcall(function()
        obs.obs_source_set_enabled(src, false)
      end)
      obs.obs_source_release(src)
    end
  end
end

local function on_frontend_event(event)
  if shutting_down then return end
  if event == obs.OBS_FRONTEND_EVENT_FINISHED_LOADING then
    start_setup()
  elseif event == obs.OBS_FRONTEND_EVENT_EXIT or event == obs.OBS_FRONTEND_EVENT_SCRIPTING_SHUTDOWN then
    release_devices()
  end
end

local function on_next(pressed)
  if pressed then post("/api/next") end
end
local function on_prev(pressed)
  if pressed then post("/api/prev") end
end
local function on_blank(pressed)
  if pressed then post("/api/blank") end
end

local function bind_default(hotkey_id, settings, key, obs_key)
  local arr = obs.obs_data_get_array(settings, key)
  if obs.obs_data_array_count(arr) == 0 then
    obs.obs_data_array_release(arr)
    local combo = obs.obs_data_create()
    obs.obs_data_set_string(combo, "key", obs_key)
    arr = obs.obs_data_array_create()
    obs.obs_data_array_push_back(arr, combo)
    obs.obs_data_release(combo)
    obs.obs_data_set_array(settings, key, arr)
  end
  obs.obs_hotkey_load(hotkey_id, arr)
  obs.obs_data_array_release(arr)
end

function script_description()
  return [[<h2>Letras Gethsemaní</h2>
<p>Se arranca solo al abrir OBS. Dock <b>Letras</b> o F8 / F7 / F9.</p>
<p>En el tablet (Control OBS): Deck → + → <b>OBS Hotkey</b> o <b>Toggle Filter</b>
y elige <b>▶ Letra siguiente</b>, <b>◀ Letra anterior</b>, <b>⊘ Ocultar letra</b>.</p>]]
end

function script_properties()
  local props = obs.obs_properties_create()
  obs.obs_properties_add_button(props, "next", "▶ Letra siguiente", function()
    post("/api/next")
    return true
  end)
  obs.obs_properties_add_button(props, "prev", "◀ Letra anterior", function()
    post("/api/prev")
    return true
  end)
  obs.obs_properties_add_button(props, "blank", "⊘ Ocultar / mostrar", function()
    post("/api/blank")
    return true
  end)
  obs.obs_properties_add_button(props, "count", "⏱ Iniciar contador", function()
    post("/api/countdown/start?reset=1")
    return true
  end)
  obs.obs_properties_add_button(props, "count_stop", "⏸ Parar contador", function()
    post("/api/countdown/stop")
    return true
  end)
  obs.obs_properties_add_button(props, "count_reset", "↺ Reiniciar contador", function()
    post("/api/countdown/reset?minutes=2")
    return true
  end)
  return props
end

function script_load(settings)
  shutting_down = false
  timer_on = false
  deck_timer_on = false
  banner_timer_on = false
  banners_held = false
  banners_saved = {}
  setup_tries = 0
  ensure_server()

  hk_next = obs.obs_hotkey_register_frontend("▶ Letra siguiente", "▶ Letra siguiente", on_next)
  hk_prev = obs.obs_hotkey_register_frontend("◀ Letra anterior", "◀ Letra anterior", on_prev)
  hk_blank = obs.obs_hotkey_register_frontend("⊘ Ocultar / mostrar letra", "⊘ Ocultar / mostrar letra", on_blank)
  bind_default(hk_next, settings, "hk_next", "OBS_KEY_F8")
  bind_default(hk_prev, settings, "hk_prev", "OBS_KEY_F7")
  bind_default(hk_blank, settings, "hk_blank", "OBS_KEY_F9")

  obs.obs_frontend_add_event_callback(on_frontend_event)
  local cur = obs.obs_frontend_get_current_scene()
  if cur ~= nil then
    obs.obs_source_release(cur)
    start_setup()
  end
end

function script_save(settings)
  local function save_hk(id, key)
    if id == nil then return end
    local arr = obs.obs_hotkey_save(id)
    obs.obs_data_set_array(settings, key, arr)
    obs.obs_data_array_release(arr)
  end
  save_hk(hk_next, "hk_next")
  save_hk(hk_prev, "hk_prev")
  save_hk(hk_blank, "hk_blank")
end

function script_unload()
  shutting_down = true
  timer_on = false
  pcall(function()
    obs.timer_remove(setup_tick)
  end)
  pcall(function()
    obs.timer_remove(deck_poll)
  end)
  pcall(function()
    obs.timer_remove(sync_banners_with_lyrics)
  end)
  pcall(function()
    obs.timer_remove(ensure_server)
  end)
  deck_timer_on = false
  banner_timer_on = false
  pcall(function()
    obs.obs_frontend_remove_event_callback(on_frontend_event)
  end)
end
