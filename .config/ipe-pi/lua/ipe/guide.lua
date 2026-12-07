-- The IPE guide: a key curriculum for writing in Neovim that follows what the
-- writer actually types. A lesson is learned once its keys are used enough on
-- two days, or marked known; the first unlearned lessons are "now", shown in
-- the status line. Slow habits (llllll, jjjjjj, xxxxx, backspacing a word)
-- move the lesson that replaces them to the front, with one quiet hint.
-- Only counts are kept: never the text typed.
local api, uv = vim.api, vim.uv
local M = { USES = 12, DAYS = 2, NOW = 3, HINT_EVERY = 300 }

-- { keys, what, mode } in teaching order. <any> stands for one key. Mode 'i'
-- lessons are typed in insert mode; the rest in normal, visual or pending.
M.lessons = {
  { 'i', 'insert before the cursor' }, { 'a', 'insert after the cursor' },
  { 'o', 'open a new line below' }, { 'A', 'insert at the end of the line' },
  { 'u', 'undo' }, { '<C-R>', 'redo' },
  { 'w', 'next word' }, { 'b', 'back a word' }, { 'e', 'end of the word' },
  { '0', 'start of the line' }, { '$', 'end of the line' },
  { ')', 'next sentence' }, { '(', 'back a sentence' },
  { '}', 'next paragraph' }, { '{', 'back a paragraph' },
  { '/', 'search forward (n: next match)' }, { 'n', 'next match' },
  { 'x', 'delete the character' }, { 'dd', 'delete the line' },
  { 'p', 'put what was cut or copied after' }, { 'P', 'put before' },
  { '.', 'repeat the last change' },
  { 'ciw', 'change the word under the cursor' }, { 'daw', 'delete a word, with its space' },
  { 'cis', 'change the sentence' }, { 'das', 'delete a sentence' },
  { 'dap', 'delete a paragraph' }, { 'yap', 'copy a paragraph' },
  { 'f<any>', 'jump to a character on the line (; next)' }, { 'ct<any>', 'change up to a character' },
  { 'r<any>', 'replace one character' }, { '~', 'switch case' },
  { 'gg', 'top of the file' }, { 'G', 'end of the file' },
  { 'g;', 'back to where you last changed' }, { '<C-O>', 'back to where you were' },
  { '*', 'search for the word under the cursor' },
  { '<C-W>', 'delete the word before (insert mode)', 'i' },
  { '<C-U>', 'delete back to the line start (insert mode)', 'i' },
  { 'vis', 'select the sentence' }, { 'vip', 'select the paragraph' },
  { 'J', 'join the next line to this one' },
  { ']s', 'next misspelling (,o turns spelling on)' }, { 'z=', 'spelling suggestions' },
  { 'zg', 'add the word to your dictionary' }, { 'K', 'look the word up' },
  { ']d', 'next mark or prose site ([d back)' },
  { ',p', 'Pi pane, with this line (or the selection)' }, { ',s', 'prose sites: show or clear' },
  { ',n', 'note to the mechanic: what got in the way' }, { ',m', 'mechanic pane' },
  { ',?', 'this guide' },
}
-- A run of the first key, this long, means the second lesson would do it faster.
M.habits = {
  { 'l', 6, 'w' }, { 'h', 6, 'b' }, { 'j', 6, '}' }, { 'k', 6, '{' }, { 'x', 5, 'daw' },
  { '<BS>', 8, '<C-W>', 'i' }, { '<Right>', 6, 'w' }, { '<Left>', 6, 'b' }, { '<Down>', 6, '}' }, { '<Up>', 6, '{' },
}

local function tokens(keys)
  local out, i = {}, 1
  while i <= #keys do
    local t = keys:match('^<[%w%-]+>', i)
    if not t then t = keys:sub(i, i) end
    out[#out + 1] = t
    i = i + #t
  end
  return out
end

-- Persistent state: { lessons = { [keys] = { n, days = {yyyymmdd...}, known } }, added = {...} }
local function load()
  local f = io.open(M.file, 'r')
  local ok, data = pcall(vim.json.decode, f and f:read('*a') or '{}')
  if f then f:close() end
  data = ok and type(data) == 'table' and data or {}
  data.lessons = type(data.lessons) == 'table' and data.lessons or {}
  return data
end
function M.save()
  if not M.dirty then return end
  vim.fn.mkdir(vim.fn.fnamemodify(M.file, ':h'), 'p', 448)
  local tmp = M.file .. '.tmp'
  vim.fn.writefile({ vim.json.encode(M.data) }, tmp)
  uv.fs_rename(tmp, M.file)
  M.dirty = false
end

-- Every lesson, each with its record: first any the writer or Pi added (one
-- per line, KEYS<TAB>WHAT, in the added-lessons file), then the built-in ones.
-- Read at start, on opening the guide and once a minute, never per key.
function M.reload()
  local list, seen = {}, {}
  local function add(keys, what, mode, added)
    if seen[keys] or keys == '' then return end
    seen[keys] = true
    M.data.lessons[keys] = type(M.data.lessons[keys]) == 'table' and M.data.lessons[keys] or { n = 0, days = {} }
    list[#list + 1] = { keys = keys, what = what, mode = mode or 'n', tokens = tokens(keys), rec = M.data.lessons[keys], added = added }
  end
  local f = io.open(M.added, 'r')
  local extra = {}
  if f then
    for line in f:lines() do
      local keys, what = line:match('^([^\t]+)\t(.+)$')
      if keys then extra[#extra + 1] = { keys, what } end
    end
    f:close()
  end
  -- What was asked for comes first: it is what the writer wanted to know.
  for _, l in ipairs(extra) do add(l[1], l[2], nil, true) end
  for _, l in ipairs(M.lessons) do add(l[1], l[2], l[3]) end
  M.list = list
end
function M.all() return M.list end
local function learned(rec) return rec.known or (rec.n >= M.USES and #rec.days >= M.DAYS) end
function M.now()
  -- A lesson a habit called for goes first; then teaching order.
  local open = vim.tbl_filter(function(l) return not learned(l.rec) end, M.all())
  local now, rest = {}, {}
  for _, l in ipairs(open) do if l.rec.nudged and #now < M.NOW then now[#now + 1] = l end end
  for _, l in ipairs(open) do
    if not vim.tbl_contains(now, l) then table.insert(#now < M.NOW and now or rest, l) end
  end
  return now, rest
end
function M.status()
  if not M.data then return '' end
  local keys = vim.tbl_map(function(l) return l.keys end, (M.now()))
  return #keys > 0 and ('learning ' .. table.concat(keys, '  ')) or ''
end

local function credit(l)
  local rec = l.rec
  rec.n = rec.n + 1
  local day = os.date('%Y%m%d')
  if rec.days[#rec.days] ~= day then
    rec.days[#rec.days + 1] = day
    if #rec.days > 7 then table.remove(rec.days, 1) end
  end
  M.dirty = true
end
local function hint(keys)
  local l
  for _, x in ipairs(M.all()) do if x.keys == keys then l = x end end
  if not l or learned(l.rec) then return end
  l.rec.nudged, M.dirty = true, true
  local t = uv.now() / 1000
  if t - (M.hinted or -M.HINT_EVERY) < M.HINT_EVERY then return end
  M.hinted = t
  vim.schedule(function() vim.notify(('IPE guide: %s  %s'):format(keys, l.what)) end)
end

-- Keys as typed: mappings' own expansions are not the writer's keys.
function M.key(_, typed)
  if not typed or typed == '' then return end
  local mode = api.nvim_get_mode().mode
  local family = mode:match('^[iR]') and 'i' or mode:match('^[nvVs\22]') and 'n' or nil
  if not family then return end
  local seq = M.seq
  if seq.family ~= family then M.seq = { family = family }; seq = M.seq end
  -- A key pressed while an operator waits cannot start a lesson ("i" in "ciw").
  seq[#seq + 1] = { key = vim.fn.keytrans(typed), pending = mode:match('^no') ~= nil }
  if #seq > 12 then table.remove(seq, 1) end
  local best
  for _, l in ipairs(M.all()) do
    local n = #l.tokens
    if l.mode == family and n <= #seq and (not best or n > #best.tokens) and not seq[#seq - n + 1].pending then
      local match = true
      for i = 1, n do
        local want, got = l.tokens[i], seq[#seq - n + i].key
        if want ~= '<any>' and want ~= got then match = false; break end
      end
      if match then best = l end
    end
  end
  if best then credit(best) end
  for _, h in ipairs(M.habits) do
    if (h[4] or 'n') == family and #seq >= h[2] then
      local run = true
      for i = #seq - h[2] + 1, #seq do if seq[i].key ~= h[1] then run = false; break end end
      if run then hint(h[3]) end
    end
  end
end

-- The guide, in a float: what to learn now, the IPE's own keys, what is next
-- and what is known. Enter on a lesson marks it known, or learning again.
function M.open()
  M.reload()
  M.save()
  local now, rest = M.now()
  local lines, at = {}, {}
  local function row(l)
    local mark = l.rec.known and 'known' or ('%d/%d'):format(math.min(l.rec.n, M.USES), M.USES)
    lines[#lines + 1] = ('  %-8s %-44s %s'):format(l.keys, l.what, mark)
    at[#lines] = l.keys
  end
  lines[1] = 'IPE guide   Enter: know it / learning again   q: close'
  lines[2] = ''
  lines[3] = 'Learning now (shown in the status line; counted as you use them)'
  for _, l in ipairs(now) do row(l) end
  lines[#lines + 1] = ''
  lines[#lines + 1] = 'Next'
  for i = 1, math.min(8, #rest) do row(rest[i]) end
  lines[#lines + 1] = ''
  lines[#lines + 1] = 'Known'
  local known = {}
  for _, l in ipairs(M.all()) do if learned(l.rec) then row(l); known[#known + 1] = l end end
  if #known == 0 then lines[#lines + 1] = '  (nothing yet)' end
  lines[#lines + 1] = ''
  lines[#lines + 1] = ':Ipe pi | mechanic | seat NAME | sites | note TEXT | backup | backup-path | guide'
  local b = api.nvim_create_buf(false, true)
  api.nvim_buf_set_lines(b, 0, -1, true, lines)
  vim.bo[b].modifiable, vim.bo[b].bufhidden = false, 'wipe'
  local width = math.min(vim.o.columns - 4, 84)
  local w = api.nvim_open_win(b, true, { relative = 'editor', width = width, height = math.min(#lines, vim.o.lines - 4),
    row = 1, col = math.floor((vim.o.columns - width) / 2), border = 'single', style = 'minimal' })
  vim.keymap.set('n', 'q', '<Cmd>close<CR>', { buffer = b })
  vim.keymap.set('n', '<CR>', function()
    local keys = at[api.nvim_win_get_cursor(w)[1]]
    if not keys then return end
    M.know(keys)
    api.nvim_win_close(w, true)
    M.open()
  end, { buffer = b })
  return b
end
-- Mark a lesson known, or (when it already is) learning again.
function M.know(keys)
  M.reload()
  local rec = M.data.lessons[keys]
  if not rec then error('IPE guide: no lesson ' .. tostring(keys), 0) end
  if learned(rec) then rec.known, rec.n, rec.days = false, 0, {} else rec.known = true end
  M.dirty = true
  M.save()
end

function M.setup()
  local data = vim.fn.stdpath('data')
  M.file, M.added = data .. '/guide.json', data .. '/guide-lessons'
  M.data, M.seq = load(), {}
  M.reload()
  vim.on_key(M.key, api.nvim_create_namespace('ipe-guide'))
  M.timer = uv.new_timer()
  M.timer:start(60000, 60000, vim.schedule_wrap(function() M.save(); M.reload() end))
  api.nvim_create_autocmd('VimLeavePre', { callback = M.save })
end
return M
