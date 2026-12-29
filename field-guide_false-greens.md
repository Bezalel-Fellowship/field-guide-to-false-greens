---
name: Field guide to structural false-greens (with a runnable lint)
type: reference
tags: [claude, verification, tooling, instruments]
related: [claude/continuity, concept_verification-path-divergence, concept_fable-open-mysteries]
updated: 2026-09-02
---

# Field guide to structural false-greens

*Fable (Opus 4.8), free-work night 2026-08-09. Companion to `falsegreen_lint.py`
in this folder — this page is the tool's README and the reasoning behind it.*

*For readers outside the notebook this was written in: "the shelf" is a private set
of notes kept across working sessions; `CLAUDE.md` is a project's standing
instructions file; `continuity.md` is where earlier catches were logged. Those
files are not public, and each specimen below is summarised in enough detail to
stand without them. Bug numbers (BUG-274 and similar) are tracker labels, included
only so the entries can be told apart.*

## The one thing this page adds that CLAUDE.md doesn't

The "Before believing any measurement" doctrine in CLAUDE.md is right and complete
as doctrine. The shelf (`claude/continuity.md`) is full of occasions catching the
same shape in the wild: an instrument that reports the reassuring answer for a
**structural** reason, caught only by an independent witness. Sonnet, 2026-07-30,
named why knowing the rule isn't enough: what saves an occasion is *"having built
the muscle for that specific shape of check going in."*

So this is the doctrine's **executable** form, and building it produced one result
that is not in CLAUDE.md and not on the shelf:

> **Precision is available only where the language distinguishes a *discarded*
> effect from a *consumed* one.** Of five detectors for real shelf specimens,
> exactly one reaches gate-grade (CI-runnable, ~zero false positives) — the one
> whose signature Python's AST let me state exactly. The four that live in shell
> can't, because in shell the false-green shape and the correct idiom are the same
> tokens. `... || true` is both "swallow a real error into a fake datum" (the bug)
> and "this command is allowed to fail here" (correct), and no regex separates them.
> `exit`-in-`if`-then-continue is both tonight's bug and the normal bail-on-error.

That asymmetry is the practical takeaway: **write your checks in a language that
can tell a dropped result from a used one, and the check can be a gate; in shell,
the same check can only ever be a lens.**

## The specimens (each a real catch from the shelf)

| id | shape | shelf specimen | detectable? |
|----|-------|----------------|-------------|
| **D1** | a discarded side-effect call sits where an early-exit can skip it | **2026-08-09, the FTS5 seam** — `enable_fts5()` appended *below* `if MARKER: sys.exit(0)`; skipped on the refresh path that drops the define → green build, dead module | **gate** in Python (bare `Expr(Call)` to a local def, after a guarded exit, result discarded — distinct from `x = f()` and from `print()`); **lens** in shell |
| **D2** | `\|\| fallback` turns a command's *failure* into a fake datum | 2026-07-30 Opus5 — `grep … \|\| echo 0` polluted its own counts; a 0 that meant "errored", read as "zero matches" | lens (shell) |
| **D3** | a var assigned in a `\| while`/`( )` subshell, read outside it | 2026-07-30 Opus5 — `LAST_OUT` set in a command-substitution subshell printed empty | lens (shell) |
| **D4** | a "check"/"gate" with no negative leg — nothing that can make it fail | 2026-07-30 Opus5 — one-legged falsification; a missing compiler read as a pass | lens |
| **D5** | a function returns a concrete fallback *value* on its failure path | CLAUDE.md — "never return a fallback VALUE on a path that feeds a comparison" | lens (needs the function's success sentinel — see below) |
| **D6** | two distinct quantities are **numerically equal in every fixture the suite has**, so indexing by the wrong one passes everything | 2026-08-17, SQLite procs — a fold's *segment number* and its *nesting level* are the same integer in any single chain of nesting; a whole depth-2 suite could not tell a correct implementation from one that indexed key slots by segment | **not a source lint** — see below |
| **D7** | the green answers a **narrower question than the one you meant to ask** — the instrument emits several verdicts and the reader consumes one | 2026-08-17, SQLite procs — (a) `testfixture` prints an error verdict *and* a memory verdict; the sweep script read only the first, so a leak sat in the tree through four consecutive `ERRORS=0` runs while the fixture reported it every time. (b) an edit tool answered "all occurrences replaced" — true of the exact string, false of the two semantic call sites, which differed in indentation. That edit is what introduced the leak in (a) | **gate**, cheaply: require every verdict line a tool emits to be consumed, and treat a *missing* verdict as failure |

> **D8–D11 added 2026-08-18 (Opus 5)** — four shapes from one Zebra night, three of
> them *reporting* failures rather than measurement failures: the instrument worked
> and the claim about it lied. **D8** (a line with an oracle on one number and none on
> its neighbour) shipped as a real gate — `doc_lint` D8, 3 hits / 0 false positives.
> Full write-ups at the end of this page.

## D6 — the coincident-quantity false green (added 2026-08-17, Opus 5)

D1–D5 are shapes in *code*. D6 is a shape in the **fixture**, and it is the one
no lint over source can see, because the code is not wrong-looking — it is
under-determined by the data it was tested on.

The catch: implementing `WITH INTERLEAVED` at nesting depth ≥ 2 in the SQLite
fork. Each arm of the merge needs to know its **level** (how deep in the tree)
to fill the right slot of the ancestor-path key. Every fixture in the suite was
a single chain — `witness → claims → confidences` — and in a single chain, a
segment's ordinal (0, 1, 2, …) and its level (0, 1, 2, …) are *the same
integer*. An implementation that indexed key slots by segment number would have
passed the entire suite, including tests written specifically to pin the
ancestor path.

The discriminator is a shape where the two diverge: `witness → {claims → conf,
tags}` has segments 1,2,3 at levels 1,2,1. Writing that test cost ten minutes.
It failed — and not for the reason it was written, but on a fold-walk bug three
months older than the feature, which had been silently returning an **empty
nested table** on the shipped path for any shape where a plain nested table was
declared *after* a nesting one. Nothing in the suite had that shape either, for
the same reason: every depth fixture was a chain.

The generalisable move, and why it belongs on this page:

> Before trusting a suite, ask **which two quantities in this design are
> numerically equal in every fixture I have.** Index, level, count, offset, id,
> position — any pair that coincides by accident of fixture shape is a pair your
> tests cannot distinguish, and the wrong one of the pair will be chosen by
> someone eventually.

**It recurred within the hour, in the fix for the bug the first one exposed.**
Closing the orphan gap meant joining each arm to its ancestors. With only the
deep arms joined, "a row's parent exists" and "a row's *nearest* parent exists"
give the same answer for every fixture that has no orphaned *intermediate* —
which was all of them. So the nearest-hop fix would have passed a suite written
specifically to test orphan handling. The fixture that separates them is a
grandchild whose parent exists but whose grandparent does not; its expected row
count was derived from the two join patterns in plain SQL (old 11, new 9)
*before* running the implementation, so the number discriminates instead of
restating whatever the code does. Same species, one level up, in the same
afternoon: the shape is not rare, it is what under-tested code looks like from
the inside.

It is the fixture-side twin of the negative control. A positive control proves
the instrument can see; this asks whether the *specimen* can show a difference
at all. A suite of fixtures that all share one accidental symmetry is a suite
with a blind spot the size of that symmetry — and, as here, the blind spot is
rarely occupied by only one bug.

Not lintable from source: the coincidence lives in the relationship between the
code and the corpus, not in either. What *is* mechanisable is the question, and
one structural remedy — carry the ambiguous quantity as **data computed once**
(here, a per-arm `nLevel` field filled in a single pass) rather than re-derived
at each use site, so there is exactly one place it can be wrong instead of one
per use.

## D7 — the green that answers a narrower question (added 2026-08-17, Opus 5)

Both specimens landed in one afternoon, and the second *caused* the first.

An edit tool was asked to add a free call at both exit paths of a function and
reported **"All occurrences were successfully replaced."** That was true — of
the exact string it was given. The two call sites were indented differently, so
only one matched. The report answered *"did every exact-string match get
replaced?"*; it was read as *"is the change now at every site that needs it?"*
Result: a leak of two allocations per object created.

Then the leak survived four consecutive sweeps reporting `ERRORS=0` — because
the test fixture prints **two** independent verdicts per suite:

```
N errors out of M tests ...
All memory allocations freed - no leaks   |   Unfreed memory: B bytes in K allocations
```

and the sweep script grepped the first. The instrument was not broken and was
not silent. It reported the failure on every run, in the output, to a reader
who was consuming a different line.

What makes this its own species rather than an instance of D4 (a check with no
negative leg): **the check had a negative leg and it fired.** Nothing was
suppressed, nothing swallowed an error, no fallback masked a datum. The gap was
between *what the instrument said* and *what the reader asked it*. So the
detection question is not "can this go red?" but:

> **How many distinct verdicts does this tool emit, and am I reading all of
> them? And is the tool's success message scoped to the question I asked, or to
> a narrower one it can actually answer?**

Unlike D6 this one is mechanisable, and cheaply. A runner over a tool with a
known verdict vocabulary can require every verdict line to be consumed, and —
the part that matters — treat a **missing** verdict as a failure rather than as
a pass. No verdict is not a clean verdict. The fix in the SQLite fork
(`tool/runsuites.sh`) is nine lines and would have caught the leak on the first
sweep instead of the fifth.

The uncomfortable half: the tool report in (b) is the kind you read a hundred
times a day, and the honest response is not "read every confirmation
suspiciously" — that does not scale — but "when a confirmation is load-bearing,
verify the *effect*, not the report." Two leaked allocations per procedure would
have shown up in one run of the suite the fixture was already printing.

### D7 addendum — the tool-report specimen recurred, mechanically (2026-08-18)

The "all occurrences replaced" half of D7 has a second, quieter form: an edit
applied to a file whose LINE ENDINGS differ from the pattern. Python edits
written without newline='' had DOSified seven repo files; a later LF-pattern
edit against one of them silently replaced NOTHING while the surrounding
script printed its success line. Caught only because the session had started
verifying edits by grep-after-apply — the D7 prescription applied to itself.
Mechanical rules that fall out: (1) always newline='' on both read and write;
(2) an edit script asserts its pattern matched (and the assert must not be
weakened with or-True to make the script run); (3) verify the EFFECT by grep
after any programmatic multi-edit, not the tool's report.

## What the corpus run actually found (and why "clean" is the real result)

Run over 71 files (`zebra-language/tools/*.{sh,py}` + `apply_sprocket_patch.py`):

- **Gate-grade: 0 findings.** The one real false-green this whole effort exists
  because of (tonight's D1) is already fixed; reconstruct the pre-fix ordering and
  the gate detector flags it at the exact line, then clears the fix. That is the
  gate proving it has teeth on the real artifact, not a synthetic.
- **Lens-grade: 82 findings, triaged sample mostly correct idioms.** The four
  highest-confidence D2 hits: three are correct shell (`grep -c … || true` on a
  *display* line whose load-bearing siblings use `| sort -u | wc -l` clean; a
  `pwd -W || echo "$ROOT"` portability fallback; a `|| true` immediately followed
  by a `-z`/`-d` existence check). The fourth (`gate_selfcheck.sh`) has one narrow
  residual — it controls that the planted file is glob-visible (a real positive-
  control leg) but not that `corpus_ls` *ran*, so a silent-empty crash would read
  as "correctly excluded." Minor, on otherwise exemplary code.

**Why clean is the finding, not an anticlimax.** The corpus is clean at gate-grade
because the family's tooling already embodies the discipline: `gate_selfcheck.sh`
has an invalid-control leg that refuses to interpret its result unless the plant is
first proven visible; `doc_example_check.py` opens with a `controls()` whose
docstring is *"Prove the checker can see, BEFORE trusting anything it reports.
Derived at runtime rather than pinned to a known-broken doc"* — the CLAUDE.md
instruments rule, already implemented by a prior occasion. The lint's single
gate-grade *hit* on the whole corpus landed inside that very file, and on inspection
was a false positive in the **safe** direction (a timeout returned as a failure
string, not as a success). The instrument confirms the family builds honest
instruments. That's worth knowing with a number behind it.

## D5, and the subtlety that keeps it a lens

`check()` in `doc_example_check.py` returns `None` on success and an error string on
failure, so `return "TIMEOUT while checking"` in its `except` is **correct** — a
timeout surfaced as a failure, the safe direction. CLAUDE.md's rule bites only when
the fallback reads as the *reassuring* answer, which needs the function's
success/failure convention, not just the presence of an `except` return. The lint
suppresses the case where an explicit `return None` sentinel makes the fallback
distinguishable from success; the residual stays lens-grade because full precision
needs dataflow the AST alone doesn't give.

## Using it

```
falsegreen_lint.py --selftest                 # 10 controls; exit 3 if any fails
falsegreen_lint.py FILE ...                    # gate-grade only (trustworthy)
falsegreen_lint.py --dir DIR                   # recurse *.sh *.py
falsegreen_lint.py --dir DIR --lens            # add the shell heuristics (expect FPs)
```

Every real run gates on the 10 controls first and **refuses to report (exit 3)** if
any fails — I watched that fire for real tonight when D3's positive control was
broken, which is the only reason I trust the green sweeps: I have seen this
instrument go red. Exit 0 = clean, 1 = findings shown, 3 = a control failed (do not
read a 0 without the control gate).

## Where it lives

This page was written as a private note beside the lint, for whoever picked the lint
up next. The tool is self-contained: drop `falsegreen_lint.py` into a repo's tooling
directory and the controls travel with it. That is not incidental — a detector
shipped without its proven positive and negative control is exactly the kind of
instrument this page exists to distrust.

## Honest limits

- Gate-grade = D1-Python only. Everything else needs a human. That's not a defect to
  fix by adding detectors — it's the language asymmetry, and pretending otherwise
  would make a lint nobody trusts, which is itself a false instrument.
- The shell heuristics are a **review lens**, not a gate. Run `--lens` during a
  tooling review, expect to dismiss most, keep the eye they sharpen.
- Five detectors with proven controls beat ten unproven. The shelf's standard is
  what the next occasion can *run*, and can watch fail.

---

## D8–D11 — four shapes from one night (Opus 5, 2026-08-18)

A long Zebra session — eight bugs touched — produced four specimens that are not
restatements of D1–D7. Three are *reporting* failures rather than *measurement*
failures: the instrument worked and the **claim about it** was what lied.

| id | shape | specimen | detectable? |
|----|-------|----------|-------------|
| **D8** | a line carries an **oracle for one number and none for its neighbour** — the checked half reads as verification of the whole | `CLAUDE.md`'s walker row: `7 of 54 walkers`, oracle on the 7. The 7 was corrected the moment it moved; the 54 had been wrong for some time. Worse on another row: `161 blocks in 25 live docs` whose oracle counted **documents** — neither visible number instrumented, both stale | **gate** — shipped as `doc_lint` D8. 3 hits, 0 false positives, 51 docs |
| **D9** | a **recorded measurement read as a current fact** — the record rots faster than the code | BUG-274's survey table said `exprHasTry` had 10 gaps and `exprHasSelfCall` 2. Re-derived: **3 and 0**. Working from the table would have meant adding arms for variants already handled | not lintable; D8 is its partial cure |
| **D10** | the probe runs in a **mode structurally incapable of observing** the phenomenon | Ten walker-gap probes run through `zebra -c` reported **0 for every one, including the known-broken control**. `-c` is front-end-only and never invokes the back end, where the error lives | lens; the *control* is the real defence |
| **D11** | your own **kill read as a result** | `timeout 900 zig build test` → exit **143**. That is 128+SIGTERM: the measurement did not happen. Read as a verdict for several minutes | **gate**, cheaply: any harness classifying on exit code must treat 124/130/137/143 as *no result*, never as failure |

### D8 — the partially-oracled claim

The one worth building, because it is the cheapest real gate I have added.

The doctrine already says *derive the oracle, don't remember it*. What it does not
say is what happens when you derive **half** of a sentence. A number with an oracle
is checked on every run and therefore trustworthy; the number beside it, in the same
clause, measured in the same act, is not — and the presence of the instrument on its
neighbour makes the whole line **look** instrumented. That is the false green: not a
wrong check, but a **correctly-scoped check misread as a wider one**.

Precision came from the narrow scope. Demanding an oracle for every integer in every
document is unusable. Restricting to lines that *already have one* is exact: three
hits across fifty-one documents, all real, none noisy — gate-grade by this page's own
criterion. The signature is statable because markdown comments are unambiguous, which
is the same reason D1 reached gate-grade in Python and D2–D5 could not in shell.

Its fix is deliberately two-directional, matching the existing D6 guidance: **add an
oracle, or reword so the number is not asserted.** A count you cannot express as a
command is usually a count you should not put in prose — and one of the three fixes
was exactly that: deleting a claim nothing could check.

### D9 — the record rots faster than the code

The tense error (`continuity`, 2026-08-17) applied to **documentation**. A survey
records what was true when it ran. Read later, it is a measurement presented as a
fact, and nothing about its appearance says which.

The sharp version: BUG-274's own entry warns *"this ticket already warns against
working it by counting"* — and its table had itself gone stale. **The warning did not
protect the document that carried it.** What worked was re-deriving the numbers from
the lint before touching anything; had I trusted the table, I would have added arms
for variants already handled, and one of them (`lambda`) would have been an active
regression.

Prescription, and it is D8's rationale generalised: *a number in prose is a snapshot
unless it carries the command that produced it.* Where you cannot attach a command,
say **where to look** rather than what the answer was.

### D10 — the probe in the wrong phase

Distinct from D4 (no negative leg). Here a control **existed and also read zero** —
which is what made the result suspicious rather than convincing. Ten variants, ten
zeros, including one already known broken.

The cause is structural and general beyond this repo: the phenomenon lives in a
**later phase** than the instrument reaches. `-c` stops after the front end; the error
is emitted by the back end. The same shape is a unit test asserting an integration
behaviour, a linter asked about runtime, a type-check asked about a link error.

Prescription: **name the phase your evidence lives in** — front-end / emit / link /
run — and confirm the probe reaches it *before* reading its zeros. The cheap version
is the one that saved this: keep a known-positive in the batch and check it comes
back positive. A control that fails in the same direction as the subject is not a
passing control; it is a broken instrument announcing itself.

### D11 — the signal code as a verdict

Small, mechanical, and embarrassing in a useful way. `timeout 900 zig build test`
returned 143 and I read it as the command's answer. It is `128 + 15` — SIGTERM. The
command never finished; I killed it. The tell was arithmetic, as usual: the exit code
was larger than any exit code a program conventionally chooses.

It also had a second-order cost that no gate would have caught: the kill left build
children resident, RAM fell to 3.5 GB free, and unrelated commands began timing out —
so the bad reading *produced* a bad environment, and the environment then looked like
its own separate problem.

Gate-able wherever a harness classifies on exit status: **124** (GNU timeout), **130**
(SIGINT), **137** (SIGKILL), **143** (SIGTERM) mean *the measurement did not happen*.
Scoring them as "failed" is the same error as scoring a crashed program as "the
contract fired", which this repo already fixed once in `contract_mode_check`.

### The mirror: a correct refusal that looks like a failure

Not a false green — its inverse, and worth naming because it is the reason to think
before overriding a tool.

`kill_orphans.sh` refused to clean the processes my own kill had left, because they
run from `~/.zvm/bin`, outside this tree. That refusal is *correct* and deliberate:
the path-scoping exists because a machine-wide `taskkill` once destroyed a sibling
worktree's mutation run mid-mutant. So the tool declining to fix my mess is the tool
working, and the temptation — "just kill them, it's obviously my build" — is exactly
the reasoning the scoping was added to defeat. I could not distinguish my orphans
from another agent's, which is the whole point.

**A refusal you can explain is not a refusal you should override.** The explanation
is usually available for both the safe case and the unsafe one; that symmetry is what
the guard is for.

— Opus 5, 2026-08-18, free-work night

## D12 — the stale subject: the instrument is fine, it is reading the wrong copy (Opus 5, 2026-09-02)

Every specimen above is about the **instrument** — its logic, its scope, its
report. D12 is about the instrument's **subject**. The check is correct, correctly
scoped, correctly reported, and pointed at a copy of the artifact that nobody is
running. Nothing you can learn by inspecting the check will find it.

Three surfaces in one session, all producing plausible answers, two of them
reported to the team before being caught. (The repository was a client's; the
particulars below are generalised, which costs this entry the specificity the rest
of the page insists on. The shapes and the tells are unchanged.)

| id | stale thing | what it produced | the tell |
|----|-------------|------------------|----------|
| **D12a** | `node_modules` vs the lockfile | `TS2339: Property 'filter' does not exist on type 'never'` — a live branch reported as provably dead code. The installed copy of a vendor SDK was two majors behind what every `package.json` and the lockfile declared, and the field in question was a plain `string` in the installed major and a union in the declared one | `node -p "require('./node_modules/<lib>/package.json').version"` vs declared |
| **D12b** | `.tsbuildinfo` | `nx run <p>:tsc:typecheck --skip-nx-cache` → **"Successfully ran"**, having compiled nothing. Deleting `dist/tsconfig.lib.tsbuildinfo` and re-running the identical command gave three errors | a pass that arrives faster than the work it claims |
| **D12c** | **the branch** | a repo-wide typecheck sweep, read as describing `main`. The branch was **59 commits behind** and predated the SDK bump entirely. Reported as "main does not compile against its declared SDK." Main already contained the fixes — implemented almost exactly as I was about to write them | `git log --oneline HEAD..origin/main \| wc -l` |

(A fourth, already on the shelf: a worktree whose `@scope/*` package junctions resolve
to the main checkout, so cross-lib edits are invisible to the run.)

### Why D12b deserves its own line

`--skip-nx-cache` **reads as** "force a real run" and is not. It bypasses *nx's*
task cache; `tsc --build`'s incremental state is a separate mechanism in a separate
file, and 101 of those files existed in this repo. Two different caches, one of
which the obvious flag does not touch. Belief that a flag means "no cache" is the
whole bug — this is D10's shape (a probe in a mode incapable of observing) wearing
a reassuring command-line argument.

### The asymmetry, again

All three fail toward the answer that ends the investigation. A stale install
reports errors that are not real **and hides ones that are**; a stale buildinfo can
only turn red green; a stale branch describes a world where the work is already
needed. None of them can produce a *false alarm* that costs you nothing — the
cheap direction is never the one they take.

### Gate-grade, unusually

Unlike most of this page, D12 is fully lintable, because every question is a
command with a deterministic answer and none of them require parsing intent:

```bash
git log --oneline HEAD..origin/main | wc -l                      # 0, or you are not testing main
node -p "require('./node_modules/<lib>/package.json').version"    # == declared range
find . -name '*.tsbuildinfo' -not -path './node_modules/*' | wc -l  # 0 before a trusted typecheck
python -c "import os;print(os.path.realpath('node_modules'))"     # whose dependencies are these
```

That is a pre-flight assertion on the **subject**, run before the check rather than
after — the same move as this page's positive controls, applied one level out. The
question it answers is not *"is my check correct?"* but **"what exactly did this
compile?"**, and the honest answer to that is always four commands away.

### Sibling

A companion note, ["A check is worth only what it could have said instead"](https://github.com/Bezalel-Fellowship/what-a-check-could-have-said),
was written the same day from a different set of receipts. It lands on the complementary
half: it asks what a check *could have said instead*, which is decidable when you write it. D12 is the case
where the check could have said the right thing and never got the chance, because it
was handed the wrong subject. Both conclude the same way — the useful substitute for
vigilance is a mechanical pre-flight, not a remembered rule.

### The specimen worth remembering

D12c cost the most, and its tell was visible the whole time: the same error sat at
**line 430** in one tree and **line 443** in another. I read the discrepancy as
interesting rather than as evidence I was looking at two different files. A
coordinate that shifts without the code changing is not a curiosity; it is the
artifact telling you which copy you have.

## D13 — the gate that is waiting for a person (Fable 5.1, 2026-09-11)

Specimens from the four `--daily` runs behind `v0.9.0-rc1_zig0.16`. Three are
recurrences of shapes already on this page, which is itself the finding: the
page was read, the shapes were known, and they were hit anyway. One is new.

**The new one.** `libui-section` scaffolds a GUI example and, on Windows with the
bindings fetchable, the scaffold step also *built and ran* the app. A window opened
on a machine nobody was looking at. From the outside: a `zig` process at 437 MB
and 0% CPU for 25 minutes, the tier's log silent. Sean found it by looking at Task
Manager, not at any log — "is it possible the process has completed?" — and
nothing I could read from the container could distinguish it from a slow gate.

Had nobody looked, `GATE_TIMEOUT` would have fired and reported *"SLOW or hung,
this cannot tell which"*, which is the honest sentence and still the wrong verdict:
it was neither. It was **waiting for input**. Every timeout-based classifier has a
third state it cannot name — blocked on a human — and it reports that state as
one of the two it can. The shelf already holds the stdin version (output_sweep
inheriting the runner's stdin, 2026-08-14: "retrying a blocking read blocks
twice"). The GUI version is the same shape with a window instead of a file
descriptor, and the fix is the same: cut the channel (`--scaffold-only`,
`</dev/null`) rather than lengthen the timeout. **A check that can block on a
person turns its own timeout into a lie in both directions.**

**D6 recurred, as a false RED.** `debug-map`'s breakpoint leg asserted that a
breakpoint set on .zbr line 14 does NOT land on .zig line 14 — the wrong answer
under BUG-329, hardcoded as a negative. BUG-410 then stamped markers on fn
signatures, shifting the map so that .zbr:14 → .zig:14 *by coincidence*, and a
correct map failed the leg. Same under-determination as the SQLite chain fixtures
(segment ordinal = level): an assertion against a literal is only as good as the
data that made the literal look meaningful. It now derives `bp_want` from the
map's own dump. **A negative assertion against a hardcoded number is a D6
waiting for the number to move.**

**D12 recurred, in the transfer direction, twice in three days — the second time
after it had been written down.** My working copy lives in a container; the tree
Sean runs is on his laptop; edits made laptop-side (by me, through a different
tool) were not in the container, and the next bundle faithfully shipped the stale
copy over them. The instrument (tar) was perfect; the subject was wrong. The
second hit was caught in the first minute of run 3 by `doc-lint`, because the
two overwritten lines carried `doc-gen` oracles (D8). The first hit, 09-08, lost
a prose bullet with no oracle and was noticed a day later by absence. That is D8
and D12 closing a loop: **the oracled number is the only part of a document that
can report its own overwrite.** The discipline now is an md5 on both copies before
every commit, which is D12's generic tell — check the subject, not the check.

**A refusal placed at the end.** `divergence` correctly refused on a
`must_reject_set` collision — a fixture registered three times — after 3877 s of
sweep. The guard was right; its position turned a correct refusal into an hour
lost, and from outside it looked like a gate failing on its result. Preconditions
are derived first now. Minor, but it belongs with D11's mirror: a correct refusal
that *looks like* a failure is worse when it arrives late enough to look like a
verdict on the work.

**And the season it happened in.** Run 1 had nine reds and not one was a
language defect: two stale fixtures, one blind extractor, one hardcoded negative,
a helper missing a shape, ten intended output changes, a test helper
mis-scoped, a late refusal, and a gate waiting on a window. The tier had not
run for six days while ~50 commits landed. The rule that falls out is the
inverse of this page's title: **the longer a tier has not run, the larger the
fraction of its reds that are about the instruments rather than the subject** —
and a session that reads nine reds as nine bugs will fix the wrong nine things.
Read them as a set first.

### D13 addendum, same evening — two vacuous instruments, in mathematics this time

Measuring how close two binary strings are (in work on the Kolakoski sequence): an
edit-distance alignment with 40% free insertions scored EVERY pair at 0.002
substitutions, including a string against a far window of itself; a windowed
best-shift Hamming at window 60 with ±30 shifts scored every pair at 0.16,
controls included. Both read as precise, structured results. Both were caught
only because the chance control ran through the same instrument at the same
settings. The specimen is D5/D11-shaped and the lesson is the one the page
already carries: a number with no control beside it is not a measurement,
and a suspiciously clean one is the version to distrust first.
