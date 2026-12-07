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
-- Prose: soft wrap at word ends, no line numbers; ,o toggles spelling and K
-- looks a word up in the dictionary (vertrice-dict-setup).
vim.o.wrap = true
vim.o.linebreak = true
vim.o.breakindent = true
vim.o.number = false
vim.o.spelllang = 'en_us'
vim.o.keywordprg = 'dict'
vim.keymap.set('n', '<leader>o', function() vim.wo.spell = not vim.wo.spell end, { desc = 'Spelling' })
require('durability').setup()
require('ipe.pi').setup()
