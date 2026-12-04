let mapleader =","

if ! filereadable(system('echo -n "${XDG_CONFIG_HOME:-$HOME/.config}/nvim/autoload/plug.vim"'))
	echo "Downloading junegunn/vim-plug to manage plugins..."
	silent !mkdir -p ${XDG_CONFIG_HOME:-$HOME/.config}/nvim/autoload/
	silent !ftp -MV -o ${XDG_CONFIG_HOME:-$HOME/.config}/nvim/autoload/plug.vim "https://raw.githubusercontent.com/junegunn/vim-plug/master/plug.vim"
	autocmd VimEnter * PlugInstall
endif

map ,, :keepp /<++><CR>ca<
imap ,, <esc>:keepp /<++><CR>ca<

call plug#begin(system('echo -n "${XDG_CONFIG_HOME:-$HOME/.config}/nvim/plugged"'))
Plug 'tpope/vim-surround'
Plug 'preservim/nerdtree'
Plug 'junegunn/goyo.vim'
Plug 'jreybert/vimagit'
Plug 'vimwiki/vimwiki'
Plug 'vim-airline/vim-airline'
Plug 'tpope/vim-commentary'
Plug 'ap/vim-css-color'
call plug#end()

set notermguicolors
set title
set nofixendofline
set bg=light
set mouse=a
set nohlsearch
set clipboard+=unnamedplus
set noshowmode
set noruler
set laststatus=0
set noshowcmd
colorscheme vim

" Some basics:
	nnoremap c "_c
	filetype plugin on
	syntax on
	set encoding=utf-8
	set number relativenumber
" Enable autocompletion:
	set wildmode=longest,list,full
" Disables automatic commenting on newline:
	autocmd FileType * setlocal formatoptions-=c formatoptions-=r formatoptions-=o
" Perform dot commands over visual blocks:
	vnoremap . :normal .<CR>
" Goyo plugin makes text more readable when writing prose:
	map <leader>f :Goyo \| set bg=light \| set linebreak<CR>
" Prose in ~/writing: soft-wrapped at word ends, no line numbers:
	autocmd BufRead,BufNewFile ~/writing/*.md,~/writing/*.txt setlocal wrap linebreak nonumber norelativenumber textwidth=0 nospell
" K on a word in prose: its definitions and Roget headings, from dictd (vertrice-dict-setup):
	autocmd FileType markdown,text setlocal keywordprg=dict
" Spell-check set to <leader>o, 'o' for 'orthography':
	map <leader>o :setlocal spell! spelllang=en_us<CR>
" Splits open at the bottom and right, which is non-retarded, unlike vim defaults.
	set splitbelow splitright

" Nerd tree
	map <leader>n :NERDTreeToggle<CR>
	autocmd bufenter * if (winnr("$") == 1 && exists("b:NERDTree") && b:NERDTree.isTabTree()) | q | endif
	let NERDTreeBookmarksFile = stdpath('data') . '/NERDTreeBookmarks'

" vim-airline
	if !exists('g:airline_symbols')
		let g:airline_symbols = {}
	endif
	let g:airline_symbols.colnr = ' C:'
	let g:airline_symbols.linenr = ' L:'
	let g:airline_symbols.maxlinenr = '☰ '

" Shortcutting split navigation, saving a keypress:
	map <C-h> <C-w>h
	map <C-j> <C-w>j
	map <C-k> <C-w>k
	map <C-l> <C-w>l

" Replace ex mode with gq
	map Q gq

" Check file in shellcheck:
	map <leader>s :!clear && shellcheck -x %<CR>

" Open my bibliography file in split
	map <leader>b :vsp<space>$BIB<CR>
	map <leader>r :vsp<space>$REFER<CR>

" Replace all is aliased to S.
	nnoremap S :%s//g<Left><Left>

" Compile document, be it groff/LaTeX/markdown/etc.
	map <leader>c :w! \| let b:compiled = 1 \| execute '!compiler ' . shellescape(expand('%:p'), 1)<CR>

" View the exact adjacent PDF or direct HTML/sent preview (without saving).
	map <leader>p :execute '!opout ' . shellescape(expand('%:p'), 1)<CR>

" Clean out TeX build files when leaving a .tex file, as compiler built
" them. Only if compiled here: latexmk runs a project's latexmkrc, and
" merely opening a document must not run that.
	function! s:TexClear() abort
		let l:f = shellescape(expand('%:t'), 1)
		execute 'silent !cd ' . shellescape(expand('%:p:h'), 1) . ' && r=$(getcomproot ' . l:f . ' || echo ' . l:f . ') && cd "$(dirname "$r")" && latexmk -c "$(basename "$r")"'
	endfunction
	autocmd VimLeave *.tex if exists('b:compiled') | call s:TexClear() | endif

" Ensure files are read as what I want:
	let g:vimwiki_ext2syntax = {'.Rmd': 'markdown', '.rmd': 'markdown','.md': 'markdown', '.markdown': 'markdown', '.mdown': 'markdown'}
	map <leader>v :VimwikiIndex<CR>
	let g:vimwiki_list = [{'path': '~/.local/share/nvim/vimwiki', 'syntax': 'markdown', 'ext': '.md'}]
	autocmd BufRead,BufNewFile /tmp/calcurse*,~/.calcurse/notes/* set filetype=markdown
	autocmd BufRead,BufNewFile *.ms,*.me,*.mom,*.man set filetype=groff
	autocmd BufRead,BufNewFile *.tex set filetype=tex

" Save file as root with doas: w!!. doas asks for the password on a
" terminal, which :! lacks, so it runs in a small :terminal.
	function! s:DoasWrite() abort
		let l:tmp = tempname()
		let l:file = expand('%:p')
		let l:win = win_getid()
		execute 'silent write ' . fnameescape(l:tmp)
		botright 3new
		let l:term = bufnr()
		call termopen(['doas', 'cp', l:tmp, l:file], {'on_exit': {j, rc, e -> s:DoasDone(l:tmp, l:win, l:term, rc)}})
		startinsert
	endfunction
	function! s:DoasDone(tmp, win, term, rc) abort
		call delete(a:tmp)
		if a:rc != 0 | return | endif
		execute 'bwipeout!' a:term
		call win_gotoid(a:win)
		edit!
	endfunction
	cabbrev w!! call <SID>DoasWrite()

" Enable Goyo by default for mutt writing
	autocmd BufRead,BufNewFile /tmp/neomutt* :Goyo 80 | call feedkeys("jk")
	autocmd BufRead,BufNewFile /tmp/neomutt* map ZZ :Goyo!\|x!<CR>
	autocmd BufRead,BufNewFile /tmp/neomutt* map ZQ :Goyo!\|q!<CR>

" Automatically deletes all trailing whitespace and newlines at end of file on save. & reset cursor position
	autocmd BufWritePre * let currPos = getpos(".")
	autocmd BufWritePre * %s/\s\+$//e
	autocmd BufWritePre * %s/\n\+\%$//e
	autocmd BufWritePre *neomutt* %s/^--$/-- /e " dash-dash-space signature delimiter in emails
	autocmd BufWritePre * cal cursor(currPos[1], currPos[2])
" C files end in a newline (ANSI C), whatever nofixendofline says.
	autocmd BufRead,BufNewFile *.[ch] setlocal fixendofline

" When shortcut files are updated, renew shell, lf and vim configs with new material:
	autocmd BufWritePost bm-files,bm-dirs !vertrice-shortcuts
" Run xrdb whenever Xdefaults or Xresources are updated.
	autocmd BufRead,BufNewFile Xresources,Xdefaults,xresources,xdefaults set filetype=xdefaults
	autocmd BufWritePost Xresources,Xdefaults,xresources,xdefaults !xrdb -merge %

" Turns off highlighting on the bits of code that are changed, so the line that is changed is highlighted but the actual text that has changed stands out on the line and is readable.
if &diff
    highlight! link DiffText MatchParen
endif

" Function for toggling the bottom statusbar:
let s:hidden_all = 0
function! ToggleHiddenAll()
    if s:hidden_all  == 0
        let s:hidden_all = 1
        set noshowmode
        set noruler
        set laststatus=0
        set noshowcmd
    else
        let s:hidden_all = 0
        set showmode
        set ruler
        set laststatus=2
        set showcmd
    endif
endfunction
nnoremap <leader>h :call ToggleHiddenAll()<CR>
" Load command shortcuts generated by vertrice-shortcuts from the bookmark files.
" Here leader is ";".
" So ":vs ;cfx" will expand into ":vs /home/<user>/.config/x11/xresources"
" if typed fast without the timeout.
let s:shortcuts = (empty($XDG_CONFIG_HOME) ? expand('~/.config') : $XDG_CONFIG_HOME) . '/nvim/shortcuts.vim'
if filereadable(s:shortcuts)
	execute 'source ' . fnameescape(s:shortcuts)
endif
