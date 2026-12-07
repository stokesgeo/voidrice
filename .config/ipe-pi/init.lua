-- An isolated IPE seat; ordinary nvim and the Mac IPE remain separate.
vim.g.mapleader = ','
vim.o.hidden = true
vim.o.autowrite = false
vim.o.autowriteall = false
vim.o.exrc = false
vim.o.modeline = false
vim.o.background = 'dark'
vim.o.termguicolors = false
vim.o.undofile = true
vim.o.swapfile = true
vim.o.fixendofline = false
-- Prose: a paragraph is one long line, soft-wrapped at word ends, and j and k
-- move by the line on screen (with a count, by real lines). ,o toggles
-- spelling, as in the ordinary nvim; K looks a word up in the dictionary
-- (vertrice-dict-setup).
vim.o.wrap = true
vim.o.linebreak = true
vim.o.breakindent = true
vim.o.number = false
vim.o.spelllang = 'en_us'
vim.o.keywordprg = 'dict'
for _, k in ipairs({ 'j', 'k' }) do
  vim.keymap.set({ 'n', 'x' }, k, function() return vim.v.count == 0 and 'g' .. k or k end, { expr = true })
end
vim.keymap.set('n', '<leader>o', function() vim.wo.spell = not vim.wo.spell end, { desc = 'Spelling' })
-- The status line: the file, then the keys being learned (,? shows the guide).
vim.o.statusline = "%<%f %h%m%r%=%{v:lua.require'ipe.guide'.status()}   %l,%c "
require('durability').setup()
require('ipe.guide').setup()
require('ipe.pi').setup()
