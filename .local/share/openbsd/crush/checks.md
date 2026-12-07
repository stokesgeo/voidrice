## Checks

Make these pass, in this directory:

    go test -trimpath -count=1 -timeout=600s -run '{tests}' {packages}
    (cd third_party/vimbubble && go test -trimpath -count=1 ./...)
    go build -trimpath -buildvcs=false -o {scratch}/crush .

GOFLAGS is -mod=readonly; when the patch's go.mod change needs go.sum
updated, run `GOFLAGS=-mod=mod go mod tidy` once, and keep that change.
