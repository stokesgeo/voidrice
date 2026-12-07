You are repairing Vertrice's patch to Crush so it works on Crush {tag}.
Run unattended: nobody will answer questions. Finish, then report.

The working directory is a fresh clone of Crush {tag}. Vertrice's patch
(crush.patch) was applied to it with `git apply --reject`: every hunk that
applied is in place, and each one that did not is beside its file as a
.rej file. Upstream changed code the patch touches.

What failed first: {failure} (the {step} step).

The end of that step's output:

```
{output}
```

Rejected hunks:

{rejects}

## The job

Carry every change the patch makes onto {tag}'s code, so the patched Crush
does what it did before. Read each .rej file and the upstream code it was
meant for, then make the same change by hand where upstream's code now is.
When upstream moved or reworked the code, follow it there; when upstream now
does part of the job itself, keep the patch's behaviour and say so. Never drop
a change, weaken a check, or delete, skip or loosen a test to make things pass.

Then make these pass, in this directory:

    go test -trimpath -count=1 -timeout=600s -run '{tests}' {packages}
    (cd third_party/vimbubble && go test -trimpath -count=1 ./...)
    go build -trimpath -buildvcs=false -o {binary} .

GOFLAGS is -mod=readonly; when the patch's go.mod change needs go.sum
updated, run `GOFLAGS=-mod=mod go mod tidy` once, and keep that change.
Build only to {binary}, never into this directory. Leave no other files
behind: the patch is made from everything you leave changed here (the .rej
and .orig files are removed for you).

## The report

Your last message is the report the owner reads. Keep it short:

- for each rejected hunk or failure: what upstream changed, and how you
  carried the patch's change onto it;
- anything you were unsure of, and anything you could not carry over
  (there should be none; if there is, say so plainly and stop);
- the result of the three commands above.
