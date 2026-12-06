oi() { python3 -B "$REPO/.local/bin/openbsd/officeimport" "$@"; }

oi_fixtures() {
	command -v python3 >/dev/null 2>&1 || skip "no Python"
	python3 -B "$REPO/.local/share/vertrice/tests/fixtures/officeimport.py" "$T/fx" ||
	    fail "fixture generation"
}

# Lines of an sc file without its header comment and column formats.
oi_cells() { grep -Ev '^(#|format )' "$1"; }

t_officeimport_xlsx() {
	oi_fixtures
	cp "$T/fx/book.xlsx" "$T/original.xlsx"
	oi "$T/fx/book.xlsx" >out 2>err || fail "xlsx: $(cat err)"
	printf '%s\n' "$T/fx/book.import/1-Budget_2026.sc" "$T/fx/book.import/2-Notes.sc" >want
	cmp -s out want || fail "one sc file per sheet, first first: $(cat out)"
	cat >want <<'EOF'
leftstring A0 = "Item"
leftstring B0 = "Cost"
leftstring A1 = "Rent \"flat\""
let B1 = 1200.5
leftstring A2 = "café Ω"
let B2 = -3
leftstring A3 = "Total"
let B3 = @sum(B1:B2)
let C3 = $B$1*2+B2
let D3 = 1
leftstring A4 = "2026-01-01"
leftstring B4 = "TRUE"
leftstring C4 = "Item!"
EOF
	oi_cells "$T/fx/book.import/1-Budget_2026.sc" >got
	cmp -s want got || fail "xlsx cells: $(diff want got)"
	eq "second sheet" 'leftstring A0 = "@ not an image"' "$(oi_cells "$T/fx/book.import/2-Notes.sc")"
	cmp -s "$T/original.xlsx" "$T/fx/book.xlsx" || fail "original changed"
	if oi "$T/fx/book.xlsx" >out 2>err; then fail "overwrote an import"; fi
	has "refusal says why" 'book.import' "$(cat err)"
}

t_officeimport_ods_csv() {
	oi_fixtures
	oi "$T/fx/table.ods" >out 2>err || fail "ods: $(cat err)"
	cat >want <<'EOF'
leftstring A0 = "Name"
let B0 = 2
let C0 = 5
let D0 = 5
let E0 = B0+C0
let F0 = @sum(B0:D0)
leftstring A3 = "2026-01-02"
leftstring B3 = "a  b"
EOF
	oi_cells "$T/fx/table.import/1-Sheet1.sc" >got
	cmp -s want got || fail "ods cells: $(diff want got)"
	printf 'name;amount\n"Smith; J";3,5\nx;-2\n' >"$T/semi.csv"
	oi "$T/semi.csv" >out 2>err || fail "csv: $(cat err)"
	eq "csv sheet" "$T/semi.import/1-semi.sc" "$(cat out)"
	printf '%s\n' 'leftstring A0 = "name"' 'leftstring B0 = "amount"' 'leftstring A1 = "Smith; J"' \
	    'leftstring B1 = "3,5"' 'leftstring A2 = "x"' 'let B2 = -2' >want
	oi_cells "$T/semi.import/1-semi.sc" >got
	cmp -s want got || fail "csv cells: $(diff want got)"
}

t_officeimport_slides() {
	oi_fixtures
	oi "$T/fx/deck.pptx" >out 2>err || fail "pptx: $(cat err)"
	eq "sent file" "$T/fx/deck.import/slides.sent" "$(cat out)"
	cat >want <<'EOF'
Opening title
First body
\@home
\#tag

Second title
line one
line two

@media/1-image1.png
EOF
	cmp -s want "$T/fx/deck.import/slides.sent" || fail "pptx deck: $(diff want "$T/fx/deck.import/slides.sent")"
	python3 - "$T/fx/deck.pptx" "$T/fx/deck.import/media/1-image1.png" <<'EOF' || fail "picture bytes"
import sys, zipfile
assert zipfile.ZipFile(sys.argv[1]).read('ppt/media/image1.png') == open(sys.argv[2], 'rb').read()
EOF
	if oi "$T/fx/deck.odp" >out 2>err; then fail "odp wrote into the pptx's import"; fi
	mv "$T/fx/deck.odp" "$T/fx/talk.odp"
	oi "$T/fx/talk.odp" >out 2>err || fail "odp: $(cat err)"
	printf '%s\n' 'ODP title' 'Point one' '' '@media/1-pic.png' >want
	cmp -s want "$T/fx/talk.import/slides.sent" || fail "odp deck: $(diff want "$T/fx/talk.import/slides.sent")"
	[ -s "$T/fx/talk.import/media/1-pic.png" ] || fail "odp picture"
	hasnt "speaker notes left out" 'Speaker notes' "$(cat "$T/fx/talk.import/slides.sent")"
}

t_officeimport_refusals() {
	command -v python3 >/dev/null 2>&1 || skip "no Python"
	printf 'not a zip\n' >bad.xlsx
	if oi bad.xlsx >out 2>err; then fail "accepted a broken xlsx"; fi
	[ -s err ] || fail "failure hidden"
	[ ! -e bad.import ] || fail "partial import kept"
	eq "original kept" 'not a zip' "$(cat bad.xlsx)"
	for args in '' 'a.pdf' 'a.xlsx b.xlsx' '--help'; do
		if oi $args >out 2>err; then fail "accepted: $args"; fi
	done
}

# LF's open on OpenBSD: office files open as their import, made once.
oi_lf() {
	sed -n '/^cmd open \${{$/,/^}}$/p' "$REPO/.config/lf/lfrc" | sed '1d;$d' >"$T/lf-open.sh"
	"$VT_KSH" -n "$T/lf-open.sh" || fail "LF open syntax"
	printf '#!/bin/sh\nprintf "OpenBSD\\n"\n' >"$T/bin/uname"
	for c in lf sc detach ed; do
		printf '#!/bin/sh\n{ pwd; printf "%%s\\n" "$@"; } >"$T/%s"\n' "$c" >"$T/bin/$c"
	done
	printf '#!/bin/sh\nexec python3 -B "%s" "$@"\n' "$REPO/.local/bin/openbsd/officeimport" >"$T/bin/officeimport"
	cat >"$T/bin/docimport" <<'EOF'
#!/bin/sh
printf '%s\n' "$@" >>"$T/imported"
mkdir "${1%.*}.import" && : >"${1%.*}.import/document.md"
EOF
	chmod +x "$T/bin/"*
	export id=1234 EDITOR=ed OPENER=generic-opener
}

oi_open() {
	export f="$1" fx="$1"
	rm -f "$T/lf" "$T/sc" "$T/detach" "$T/ed"
	"$VT_SH" -eu "$T/lf-open.sh" >"$T/open.out" 2>&1 || fail "LF open $1: $(cat "$T/open.out")"
}

t_officeimport_lf() {
	oi_fixtures
	oi_lf
	dir="$T/a '\" [x]*"
	mkdir "$dir"
	cp "$T/fx/book.xlsx" "$dir/Book.XLSX"
	oi_open "$dir/Book.XLSX"
	printf '%s\n' "$dir/Book.import" 1-Budget_2026.sc >want
	cmp -s want "$T/sc" || fail "xlsx opens its first sheet in sc: $(cat "$T/sc" 2>&1)"
	printf 'changed\n' >"$dir/Book.import/1-Budget_2026.sc"
	oi_open "$dir/Book.XLSX"
	cmp -s want "$T/sc" || fail "second open"
	eq "edits kept on reopen" changed "$(cat "$dir/Book.import/1-Budget_2026.sc")"
	cp "$T/fx/deck.pptx" "$dir/deck.pptx"
	oi_open "$dir/deck.pptx"
	printf '%s\n' "$dir/deck.import" sent slides.sent >want
	cmp -s want "$T/detach" || fail "pptx opens in sent: $(cat "$T/detach" 2>&1)"
	printf 'a,b\n1,2\n' >"$dir/data.csv"
	oi_open "$dir/data.csv"	# text: the editor, as in voidrice; no import
	[ -e "$dir/data.import" ] && fail "csv imported on open"
	oi "$dir/data.csv" >/dev/null || fail "csv import by hand"
	oi_open "$dir/data.import/1-data.sc"
	eq "sc file opens in sc" "$dir/data.import/1-data.sc" "$(sed -n 2p "$T/sc")"
	printf 'odt\n' >"$dir/letter.ODT"
	oi_open "$dir/letter.ODT"
	eq "odt imported once" "$dir/letter.ODT" "$(cat "$T/imported")"
	printf '%s\n' "$dir/letter.import" document.md >want
	cmp -s want "$T/ed" || fail "odt opens in the editor"
	oi_open "$dir/letter.ODT"
	eq "no second import" "$dir/letter.ODT" "$(cat "$T/imported")"
	printf 'not a zip\n' >"$dir/broken.pptx"
	oi_open "$dir/broken.pptx"
	has "failure shown in lf" 'echoerr' "$(cat "$T/lf")"
	[ ! -e "$T/detach" ] || fail "launched sent after a failed import"
	cp "$T/fx/table.ods" "$dir/letter.ods"
	oi_open "$dir/letter.ods"
	has "foreign import named" 'holds another import' "$(cat "$T/lf")"
	[ ! -e "$T/sc" ] || fail "opened sc on another import"
}

# lf previews office files as text: Pandoc reads four, odt2txt the other OpenDocument.
t_officeimport_preview() {
	printf '#!/bin/sh\nprintf "%%s\\n" "$OI_MIME"\n' >"$T/bin/mimetype"
	printf '#!/bin/sh\nprintf "%%s\\n" "$OI_OS"\n' >"$T/bin/uname"
	cp "$T/bin/mimetype" "$T/bin/file"	# the Mac's lookup
	for c in pandoc odt2txt; do
		printf '#!/bin/sh\n{ echo %s; printf "%%s\\n" "$@"; } >"$T/args"\n' "$c" >"$T/bin/$c"
	done
	chmod +x "$T/bin/mimetype" "$T/bin/file" "$T/bin/uname" "$T/bin/pandoc" "$T/bin/odt2txt"
	export OI_OS=OpenBSD
	name="$T/- a '\" [x]*.file"
	: >"$name"
	for spec in vnd.openxmlformats-officedocument.wordprocessingml.document:docx \
	    vnd.openxmlformats-officedocument.spreadsheetml.sheet:xlsx \
	    vnd.openxmlformats-officedocument.presentationml.presentation:pptx \
	    vnd.oasis.opendocument.text:odt; do
		export OI_MIME=application/${spec%:*}
		rm -f "$T/args"
		"$VT_SH" "$REPO/.config/lf/scope" "$name" 48 20 0 0 >/dev/null || :
		printf '%s\n' pandoc --sandbox --from=${spec#*:} --to=plain --columns=48 -- "$name" >want
		cmp -s want "$T/args" || fail "${spec#*:} preview: $(cat "$T/args")"
	done
	for kind in spreadsheet presentation graphics; do
		export OI_MIME=application/vnd.oasis.opendocument.$kind
		"$VT_SH" "$REPO/.config/lf/scope" "$name" 48 20 0 0 >/dev/null || :
		printf '%s\n' odt2txt --encoding=UTF-8 --width=48 "$name" >want
		cmp -s want "$T/args" || fail "$kind preview: $(cat "$T/args")"
	done
	OI_OS=Darwin "$VT_SH" "$REPO/.config/lf/scope" "$name" 48 20 0 0 >/dev/null || :
	printf '%s\n' odt2txt "$name" >want
	cmp -s want "$T/args" || fail "Mac keeps voidrice's odt2txt"
	[ ! -e "$XDG_CACHE_HOME/lf" ] || fail "office preview made a cache"
}

t_officeimport_preview_native() {
	command -v pandoc >/dev/null 2>&1 || skip "no pandoc"
	oi_fixtures
	printf '#!/bin/sh\nprintf "%%s\\n" "$OI_MIME"\n' >"$T/bin/mimetype"
	printf '#!/bin/sh\nprintf "OpenBSD\\n"\n' >"$T/bin/uname"
	chmod +x "$T/bin/mimetype" "$T/bin/uname"
	export OI_MIME=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet
	"$VT_SH" "$REPO/.config/lf/scope" "$T/fx/book.xlsx" 60 20 0 0 >out 2>err || :
	has "sheet name" 'Budget 2026' "$(cat out)"
	has "sheet text" 'café Ω' "$(cat out)"
	export OI_MIME=application/vnd.openxmlformats-officedocument.presentationml.presentation
	"$VT_SH" "$REPO/.config/lf/scope" "$T/fx/deck.pptx" 60 20 0 0 >out 2>err || :
	has "slide title" 'Opening title' "$(cat out)"
	has "slide text" 'line two' "$(cat out)"
	[ ! -e "$T/fx/book.import" ] && [ ! -e "$T/fx/deck.import" ] || fail "preview made an import"
}
