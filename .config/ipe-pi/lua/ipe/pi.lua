-- Pi transport/presentation around the unchanged IPE transaction core and
-- locally corrected backup core. Two panes: the writing Pi (M.pane, started
-- from M.command with this sitting's seat) and the mechanic (M.mechanic),
-- which improves the setup from friction notes and the edit log.
local M = { pane = nil, selection = nil, tracked = {} }
local api, uv = vim.api, vim.uv
local ns = api.nvim_create_namespace('ipe-pi-edits')
local function refuse(s) error('IPE Pi: ' .. s, 0) end
local function canonical(p)
  local absolute = vim.fs.normalize(vim.fn.fnamemodify(p, ':p'))
  local resolved = uv.fs_realpath(absolute)
  if resolved then return resolved end
  local parent = vim.fs.dirname(absolute)
  if not parent or parent == absolute then return absolute end
  return canonical(parent):gsub('/$', '') .. '/' .. vim.fs.basename(absolute)
end
local function allowed(p)
  local path = canonical(p)
  if path ~= M.root and path:sub(1, #M.root + 1) ~= M.root .. '/' then refuse('target outside seat root') end
  if path:find('/.git/', 1, true) or path:find('/.local/share/secure/', 1, true) then refuse('excluded target') end
  return path
end
local function primary()
  if not M.win or not api.nvim_win_is_valid(M.win) then refuse('primary editor window closed') end
  local b = api.nvim_win_get_buf(M.win)
  if vim.bo[b].buftype ~= '' then refuse('primary window is not a normal buffer') end
  local name = api.nvim_buf_get_name(b)
  if name ~= '' then allowed(name) end
  return b
end
local function target(path)
  if type(path) ~= 'string' or path == '' then refuse('named buffer required') end
  local wanted, found = allowed(path), {}
  for _, b in ipairs(api.nvim_list_bufs()) do
    if api.nvim_buf_is_loaded(b) and vim.bo[b].buftype == '' and api.nvim_buf_get_name(b) ~= ''
      and canonical(api.nvim_buf_get_name(b)) == wanted then found[#found + 1] = b end
  end
  if #found ~= 1 then refuse('expected exactly one loaded named target') end
  return found[1]
end
local function revision(b)
  local lines = api.nvim_buf_get_lines(b, 0, -1, true)
  return vim.fn.sha256((vim.bo[b].endofline and 'eol' or 'noeol') .. '\0' .. #lines .. '\0' .. table.concat(lines, '\0'))
end
-- Extracted predicate from current ipe/editline.lua:190-214; no model-backed actions.
local function locked(buf, lnum)
  local lines = api.nvim_buf_get_lines(buf, 0, 400, false)
  local declared, edit_at = false, nil
  local in_fm, fm_done = false, false
  for i, l in ipairs(lines) do
    if i == 1 and l:match('^%-%-%-%s*$') then in_fm = true
    elseif in_fm and l:match('^%-%-%-%s*$') then in_fm, fm_done = false, true
    elseif in_fm and l:match('^state:%s*locked%s*$') then declared = true end
    if not edit_at and l:match('^%s*%[EDIT%]%s*$') then edit_at = i end
    if fm_done and edit_at then break end
  end
  if not declared then return false end
  if not edit_at then return true end
  return lnum < edit_at
end
function M.capture(visual)
  local b = primary()
  local row = api.nvim_win_get_cursor(M.win)[1]
  local first, last = row, row
  if visual then first = vim.fn.line('v'); last = vim.fn.line('.') end
  M.selection = { buf = b, revision = revision(b), first = math.min(first, last), last = math.max(first, last), scope = 'whole lines' }
end
local function state(b)
  local lines = api.nvim_buf_get_lines(b, 0, -1, true)
  local row = api.nvim_win_get_cursor(M.win)[1]
  local selection = M.selection and M.selection.buf == b and vim.deepcopy(M.selection) or nil
  if selection then selection.fresh = selection.revision == revision(b) end
  return { path = api.nvim_buf_get_name(b), buffer = b, revision = revision(b), modified = vim.bo[b].modified,
    lines = lines, endofline = vim.bo[b].endofline, fileformat = vim.bo[b].fileformat,
    fileencoding = vim.bo[b].fileencoding, cursor = api.nvim_win_get_cursor(M.win), selection = selection,
    head = (function() for n = row, math.max(1, row - 799), -1 do
      local h = lines[n]:match('^%[([A-Z]+)%]%s*$'); if h then return h end end end)(),
    root = M.root, identity = M.id, save = 'explicit only', unnamed_edit = false }
end
local function dispatch(q)
  if q.identity ~= M.id then refuse('editor identity mismatch') end
  local editor = primary()
  if q.action == 'read' then return state(editor) end
  if q.action == 'mark' then return M.mark(q.path and target(q.path) or editor, q.marks) end
  local b = target(q.path)
  if q.revision ~= revision(b) then refuse('revision mismatch; reread live buffer') end
  if q.action == 'diff' then
    local f = io.open(api.nvim_buf_get_name(b), 'rb')
    local disk = ''
    if f then disk = f:read('*a'); f:close()
    else
      local _, _, code = uv.fs_stat(api.nvim_buf_get_name(b))
      if code ~= 'ENOENT' then refuse('cannot read disk baseline') end
    end
    local live = table.concat(api.nvim_buf_get_lines(b, 0, -1, true), '\n') .. (vim.bo[b].endofline and '\n' or '')
    return { revision = revision(b), diff = vim.diff(disk, live, { result_type = 'unified', ctxlen = 3 }),
      ceiling = 'disk bytes versus LF editor text; not an encoding/fileformat conversion or external-disk revision check' }
  end
  if q.action == 'save' then
    if vim.bo[b].readonly or not vim.bo[b].modifiable then refuse('target not writable') end
    local ok, err = pcall(api.nvim_buf_call, b, function() vim.cmd('silent write') end)
    if not ok then refuse('save failed; live edits retained: ' .. tostring(err)) end
    return { saved = true, revision = revision(b), path = q.path }
  end
  if q.action == 'backup' then
    local d = require('durability')
    local result = d.snapshot(b, 'pi-tool')
    local snap, log = d.paths(b)
    return { result = result, snapshot = snap, log = log,
      ceiling = 'named buffers only; LF plus final newline; log failure returns an error after snapshot replacement, without rollback; no fsync' }
  end
  if q.action ~= 'apply' then refuse('unknown action') end
  if type(q.operations) ~= 'table' or #q.operations < 1 or #q.operations > 128 then refuse('1..128 operations required') end
  local fields = { vim.base64.encode(q.path), q.revision, 'no-save', tostring(#q.operations) }
  for _, op in ipairs(q.operations) do
    if type(op.start) ~= 'number' or op.start < 1 or op.start % 1 ~= 0
      or type(op.before) ~= 'string' or op.before == '' or type(op.after) ~= 'string' then refuse('invalid operation') end
    if op.before:find('\r', 1, true) or op.after:find('\r', 1, true) then refuse('CR in buffer text') end
    local count = #vim.split(op.before, '\n', { plain = true })
    if op.start + count - 1 > api.nvim_buf_line_count(b) then refuse('range past end') end
    for n = op.start, op.start + count - 1 do if locked(b, n) then refuse('locked span') end end
    fields[#fields + 1] = tostring(op.start)
    fields[#fields + 1] = vim.base64.encode(op.before)
    fields[#fields + 1] = vim.base64.encode(op.after)
  end
  -- The unchanged shared core validates every range and joins changes into one undo.
  local request = vim.fn.tempname()
  local ok, result = pcall(function()
    vim.fn.writefile(fields, request, 'b')
    if vim.fn.setfperm(request, 'rw-------') ~= 1 then refuse('private request mode failed') end
    return require('ipe.delegated_edit').apply(request)
  end)
  vim.fn.delete(request)
  if not ok then error(result, 0) end
  M.track(b, q.operations, q.model)
  return { result = result, revision = revision(b), saved = false }
end
-- Mark each applied edit where it now lies (the core applies them in line
-- order without overlap), so a later write can log what the writer kept.
function M.track(b, operations, model)
  local ordered = vim.deepcopy(operations)
  table.sort(ordered, function(x, y) return x.start < y.start end)
  local shift = 0
  for _, op in ipairs(ordered) do
    local after = op.after == '' and {} or vim.split(op.after, '\n', { plain = true })
    local row = op.start - 1 + shift
    local last = #after > 0 and after[#after] or ''
    local id = api.nvim_buf_set_extmark(b, ns, row, 0, { right_gravity = false, end_right_gravity = true,
      end_row = row + math.max(#after - 1, 0), end_col = #after > 0 and #last or 0, strict = false })
    M.tracked[b] = M.tracked[b] or {}
    table.insert(M.tracked[b], { id = id, before = op.before, proposed = op.after, model = model,
      seat = M.seat, time = os.date('!%Y-%m-%dT%H:%M:%SZ') })
    shift = shift + #after - #vim.split(op.before, '\n', { plain = true })
  end
end
function M.written(b)
  local edits = M.tracked[b]
  if not edits then return end
  M.tracked[b] = nil
  vim.fn.mkdir(vim.fs.dirname(M.log), 'p', 448)
  local f = assert(io.open(M.log, 'a'))
  for _, e in ipairs(edits) do
    local m = api.nvim_buf_get_extmark_by_id(b, ns, e.id, { details = true })
    local kept = ''
    if m[1] then  -- an undo can leave a mark past its line's end: clamp it to the text
      local er = math.min(m[3].end_row, api.nvim_buf_line_count(b) - 1)
      local ec = math.min(m[3].end_col, #api.nvim_buf_get_lines(b, er, er + 1, true)[1])
      local sr = math.min(m[1], er)
      local sc = math.min(m[2], #api.nvim_buf_get_lines(b, sr, sr + 1, true)[1])
      if sr == er then sc = math.min(sc, ec) end
      kept = table.concat(api.nvim_buf_get_text(b, sr, sc, er, ec, {}), '\n')
    end
    api.nvim_buf_del_extmark(b, ns, e.id)
    f:write(vim.json.encode({ time = e.time, written = os.date('!%Y-%m-%dT%H:%M:%SZ'), seat = e.seat,
      model = e.model, path = api.nvim_buf_get_name(b), before = e.before, proposed = e.proposed, kept = kept }) .. '\n')
  end
  f:close()
end
function M.rpc(encoded)
  local ok, result = pcall(function()
    if #encoded > 2800000 then refuse('request too large') end
    return dispatch(vim.json.decode(vim.base64.decode(encoded)))
  end)
  return vim.json.encode(ok and { ok = true, result = result } or { ok = false, error = tostring(result) })
end
local function alive(s)
  return s.pane and api.nvim_buf_is_valid(s.pane.buf) and vim.fn.jobwait({ s.pane.job }, 0)[1] == -1 or false
end
local function reveal(s)
  primary()
  if s.pane and s.pane.win and api.nvim_win_is_valid(s.pane.win) and alive(s) then
    api.nvim_set_current_win(s.pane.win); return 'shown'
  end
  if s.pane and not alive(s) then
    if api.nvim_buf_is_valid(s.pane.buf) then api.nvim_buf_delete(s.pane.buf, { force = true }) end
    s.pane = nil
  end
  api.nvim_set_current_win(M.win)
  local right = vim.o.columns / vim.o.lines > 2.8
  vim.cmd(right and 'botright vsplit' or 'topleft split')
  local w = api.nvim_get_current_win()
  if right then api.nvim_win_set_width(w, math.max(1, math.floor(vim.o.columns * 0.4)))
  else api.nvim_win_set_height(w, math.max(1, math.floor(vim.o.lines * 0.4))) end
  if s.pane then api.nvim_win_set_buf(w, s.pane.buf); s.pane.win = w; return 'shown' end
  local b = api.nvim_create_buf(false, true)
  api.nvim_win_set_buf(w, b)
  local job = vim.fn.jobstart(s.command, { term = true, cwd = s.cwd or M.root, env = s.env() })
  if job <= 0 then api.nvim_win_close(w, true); refuse('Pi process failed to start') end
  s.pane = { buf = b, job = job, win = w }
  vim.bo[b].bufhidden = 'hide'
  vim.cmd('startinsert')
  return 'opened'
end
local function toggle(s)
  if s.pane and s.pane.win and api.nvim_win_is_valid(s.pane.win) and alive(s) then
    api.nvim_win_close(s.pane.win, true); api.nvim_set_current_win(M.win); return 'hidden'
  end
  return reveal(s)
end
function M.alive() return alive(M) end
function M.reveal() return reveal(M) end
function M.toggle() return toggle(M) end
-- Seats: the project's .ipe/seats first, then the ones Vertrice ships.
function M.seat_file(name)
  if type(name) ~= 'string' or not name:match('^[%w_-]+$') then refuse('seat names are letters, digits, - and _') end
  for _, dir in ipairs({ M.root .. '/.ipe/seats', vim.fn.stdpath('config') .. '/seats' }) do
    if uv.fs_stat(dir .. '/' .. name .. '.md') then return dir .. '/' .. name .. '.md' end
  end
  refuse('no seat named ' .. name)
end
function M.seats()
  local names = {}
  for _, dir in ipairs({ M.root .. '/.ipe/seats', vim.fn.stdpath('config') .. '/seats' }) do
    for name in (uv.fs_stat(dir) and vim.fs.dir(dir) or function() end) do
      if name:match('%.md$') then names[name:gsub('%.md$', '')] = true end
    end
  end
  return vim.tbl_keys(names)
end
-- The writing Pi: Pi's tools and extensions, with no context files or coding
-- prompt; its frame is the writing brief and the seat, and its skills are the
-- IPE's and the project's (.ipe/skills) only, each a name and a line until used.
function M.use_seat(name)
  local cfg = vim.fn.stdpath('config')
  M.command = { 'pi', '--no-context-files', '--no-skills', '--system-prompt', cfg .. '/writing.md',
    '--append-system-prompt', M.seat_file(name) }
  for _, dir in ipairs({ cfg .. '/skills', M.root .. '/.ipe/skills' }) do
    if uv.fs_stat(dir) then vim.list_extend(M.command, { '--skill', dir }) end
  end
  M.seat = name
end
function M.switch_seat(name)
  M.use_seat(name)
  if alive(M) then
    vim.fn.jobstop(M.pane.job)
    vim.fn.jobwait({ M.pane.job }, 2000)
    if M.pane.win and api.nvim_win_is_valid(M.pane.win) then api.nvim_win_close(M.pane.win, true) end
  end
  return reveal(M)
end
-- Pi's marks: notes in the page's margin, which move with the text and never
-- change it. A new set replaces the last; none clears them.
local marks_ns = api.nvim_create_namespace('ipe-pi-marks')
function M.mark(b, marks)
  marks = marks or {}
  if type(marks) ~= 'table' or #marks > 200 then refuse('0..200 marks required') end
  local count, found = api.nvim_buf_line_count(b), {}
  for _, m in ipairs(marks) do
    if type(m.line) ~= 'number' or m.line < 1 or m.line > count or m.line % 1 ~= 0
      or type(m.message) ~= 'string' or not m.message:match('%S') then refuse('invalid mark') end
    found[#found + 1] = { lnum = m.line - 1, col = 0, severity = vim.diagnostic.severity.INFO, source = 'pi', message = m.message }
  end
  vim.diagnostic.reset(marks_ns, b)
  vim.diagnostic.set(marks_ns, b, found)
  return { marked = #found, revision = revision(b) }
end
-- prose's sites in the page, as hints; again to clear them.
local prose_ns = api.nvim_create_namespace('ipe-prose')
function M.prose()
  local b = api.nvim_win_get_buf(M.win)
  if #vim.diagnostic.get(b, { namespace = prose_ns }) > 0 then vim.diagnostic.reset(prose_ns, b); return 0 end
  local lines = api.nvim_buf_get_lines(b, 0, -1, true)
  local out = vim.system({ 'prose', 'sites' }, { stdin = table.concat(lines, '\n') .. '\n', text = true }):wait()
  if out.code ~= 0 then refuse('prose: ' .. (out.stderr or '')) end
  local found = {}
  for line in out.stdout:gmatch('[^\n]+') do
    local l, c, kind, what = line:match('^%-:(%d+):(%d+): ([%w-]+): (.*)$')
    if l then  -- prose counts characters; Neovim wants bytes
      l = tonumber(l)
      table.insert(found, { lnum = l - 1, col = vim.fn.byteidx(lines[l], tonumber(c) - 1),
        severity = vim.diagnostic.severity.HINT, source = 'prose', message = kind .. ': ' .. what })
    end
  end
  vim.diagnostic.set(prose_ns, b, found)
  return #found
end
function M.friction(text)
  if type(text) ~= 'string' or not text:match('%S') then return end
  vim.fn.mkdir(M.friction_dir, 'p', 448)
  local b = api.nvim_win_get_buf(M.win)
  local where = api.nvim_buf_get_name(b) .. ':' .. api.nvim_win_get_cursor(M.win)[1]
  local file = M.friction_dir .. '/' .. os.date('%Y%m%d-%H%M%S') .. '-' .. uv.hrtime() % 100000 .. '.md'
  vim.fn.writefile({ text, '', 'From: the writer', 'Seat: ' .. tostring(M.seat), 'At: ' .. where }, file)
  return file
end
function M.setup(opts)
  if M.id then return end
  opts = opts or {}
  M.root = canonical(opts.root or vim.env.IPE_PI_ROOT or uv.cwd()):gsub('/$', '')
  if M.root == '' then refuse('filesystem root is not a seat root') end
  M.id = vim.fn.sha256(uv.random(32))
  M.win = api.nvim_get_current_win()
  local data = vim.fn.stdpath('data')
  M.friction_dir, M.log = data .. '/friction', data .. '/edits.jsonl'
  M.env = function()
    return { NVIM = vim.v.servername, IPE_PI_ID = M.id, IPE_FRICTION = M.friction_dir,
      IPE_GUIDE_LESSONS = data .. '/guide-lessons' }
  end
  if opts.command then M.command = opts.command else M.use_seat(opts.seat or vim.env.IPE_PI_SEAT or 'companion') end
  -- The mechanic works on the setup from home, with no access to the page.
  M.mechanic = { cwd = vim.env.HOME, command = { 'pi', '--append-system-prompt', vim.fn.stdpath('config') .. '/mechanic.md' },
    env = function() return { IPE_FRICTION = M.friction_dir, IPE_LOG = M.log, IPE_PI_ROOT = M.root,
      IPE_GUIDE = data .. '/guide.json', IPE_GUIDE_LESSONS = data .. '/guide-lessons' } end }
  -- The log never stands in the way of a write.
  api.nvim_create_autocmd('BufWritePost', { callback = function(ev)
    local ok, err = pcall(M.written, ev.buf)
    if not ok then vim.notify('IPE edit log: ' .. tostring(err), vim.log.levels.WARN) end
  end })
  -- One command, :Ipe VERB, and one key per verb under the leader.
  local function note(text)
    if text then M.friction(text) else vim.ui.input({ prompt = 'Note to the mechanic: ' }, function(s) M.friction(s) end) end
  end
  local d = require('durability')
  M.verbs = {
    pi = function() M.capture(false); M.toggle() end,
    mechanic = function() toggle(M.mechanic) end,
    seat = function(arg) M.switch_seat(arg) end,
    sites = function() M.prose() end,
    note = function(arg) note(arg ~= '' and arg or nil) end,
    backup = function() vim.notify(('IPE: %d buffer(s) backed up under %s'):format(d.snapshot_all('command'), d.dir)) end,
    ['backup-path'] = function() local snap, log = d.paths(0); vim.notify(('IPE backup: %s\n            log: %s'):format(snap, log)) end,
    guide = function() require('ipe.guide').open() end,
  }
  api.nvim_create_user_command('Ipe', function(c)
    local verb, arg = c.args:match('^(%S*)%s*(.-)$')
    local f = M.verbs[verb ~= '' and verb or 'guide']
    if not f then refuse('no verb ' .. verb .. '; :Ipe guide lists them') end
    f(arg)
  end, { nargs = '*', desc = 'IPE: pi, mechanic, seat NAME, sites, note TEXT, backup, backup-path, guide',
    complete = function(lead, line)
      if line:match('^%S+%s+seat%s') then return M.seats() end
      return vim.tbl_filter(function(v) return v:sub(1, #lead) == lead end, vim.fn.sort(vim.tbl_keys(M.verbs)))
    end })
  -- Commands must start with a capital; typing :ipe gets :Ipe.
  vim.keymap.set('ca', 'ipe', function()
    return vim.fn.getcmdtype() == ':' and vim.fn.getcmdline() == 'ipe' and 'Ipe' or 'ipe'
  end, { expr = true })
  local key = function(lhs, verb, desc) vim.keymap.set('n', '<leader>' .. lhs, M.verbs[verb], { desc = desc }) end
  key('p', 'pi', 'Pi pane, with this line')
  key('m', 'mechanic', 'mechanic pane')
  key('s', 'sites', 'prose sites: show or clear')
  key('n', 'note', 'note to the mechanic')
  key('?', 'guide', 'IPE guide')
  key('b', 'backup', 'back up now')
  vim.keymap.set('x', '<leader>p', function()
    M.capture(true); vim.cmd('normal! ' .. string.char(27)); M.reveal()
  end, { desc = 'Pi pane, with the selected lines' })
  if vim.env.IPE_PI_AUTOSTART == '1' then
    api.nvim_create_autocmd('VimEnter', { once = true, callback = function() M.capture(false); M.reveal() end })
  end
end
return M
