---
name: ipe-keys
description: Teach the writer Neovim and IPE keys, and add what they ask about to their key guide. Use when the writer asks how to do something in the editor, or does something the slow way.
---

# Keys

Answer with the keys first, then a few words: `das` deletes a sentence. Prefer
text objects and motions that fit prose: sentences `(` `)` `is` `as`,
paragraphs `{` `}` `ip` `ap`, words `w` `b` `e` `iw` `aw`, `.` to repeat.

The writer's guide (`,?` or `:Ipe guide`) counts the keys they use and moves a
lesson to "known" after enough use on two days. To teach something it lacks,
append one line to the file named by `$IPE_GUIDE_LESSONS`:

    KEYS<TAB>what it does, in a few words

Keys are written as Neovim shows them (`dap`, `<C-W>`, `,p`); `<any>` stands
for one key (`f<any>`). Added lessons come first in the guide. Add only what
the writer asked about or clearly needs; one line each.

IPE keys (leader `,`): `,p` Pi with the line or selection, `,s` prose sites,
`,n` note to the mechanic, `,m` mechanic, `,o` spelling, `,b` back up now,
`,?` guide. `:Ipe VERB` does each of them, and `:Ipe seat NAME` switches seat.
