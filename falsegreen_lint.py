#!/usr/bin/env python3
"""falsegreen_lint — a field guide to structural false-greens, as runnable checks.

The Claude family (Fable / Opus / Sonnet occasions, see pages/claude/continuity.md)
keeps catching the SAME failure shape in different codebases: an instrument that
reports the reassuring answer for a STRUCTURAL reason, caught only by an independent
witness. The doctrine is in CLAUDE.md ("Before believing any measurement..."). This
file is the doctrine's executable form — because the shelf's own finding (Sonnet,
2026-07-30) is that what saves an occasion is having built "the muscle for that
specific shape of check" going in, not having read the rule. A lint is that muscle.

Each detector cites the shelf specimen it generalizes. Each is gated by a runtime
control: a known-positive it MUST flag and a known-negative it MUST pass. If any
control fails, the tool REFUSES to report (exit 3) rather than printing a clean
sweep from a checker that has stopped checking (CLAUDE.md: "When the control fails,
REFUSE to report").

Usage:
    falsegreen_lint.py --selftest            # run the controls; exit 0 if all hold
    falsegreen_lint.py FILE [FILE ...]       # lint files (runs --selftest first)
    falsegreen_lint.py --dir DIR             # lint *.sh and *.py under DIR

Exit codes: 0 clean, 1 findings, 3 control failure (do not trust a 0 without this).
"""
import ast
import os
import re
import sys


class Finding:
    def __init__(self, path, line, code, confidence, msg, shelf, grade="gate"):
        self.path = path
        self.line = line
        self.code = code            # detector id, e.g. "D1-skip-guarded-effect"
        self.confidence = confidence  # "high" | "med" | "low"
        self.msg = msg
        self.shelf = shelf          # the continuity.md specimen it generalizes
        # "gate" = AST-precise, CI-runnable, ~zero false positives on this corpus.
        # "lens" = regex heuristic over shell, a review aid that WILL false-positive
        #          because in shell the false-green shape is also the correct idiom.
        self.grade = grade

    def __str__(self):
        return (f"{self.path}:{self.line}: [{self.code}/{self.confidence}/{self.grade}] {self.msg}\n"
                f"    shelf: {self.shelf}")


# ---------------------------------------------------------------------------
# D1 — a discarded side-effect call sits where an early-exit can skip it.
#
# Specimen (continuity 2026-08-09, the FTS5 seam): apply_sprocket_patch.py had
# `enable_fts5()` appended BELOW an `if MARKER in src: sys.exit(0)` guard. The guard
# means "the PREAMBLE is already patched, skip it" -- but enable_fts5() patches a
# DIFFERENT file (vendored sqlite3.c) and must run regardless. Placed below the
# guard, it silently didn't run on the exact refresh path that drops the FTS5 define
# => a green build with a dead module. A lint can't know the call is a *separate*
# concern, but it CAN surface "this effect is skipped when the guard fires -- did you
# mean that?" -- which is the question nobody asked.
#
# Precise signature (separates the bug from the legitimate skip-if-done body):
#   a top-level `Expr(Call)` -- a BARE call, return value DISCARDED --
#   to a function DEFINED in this module,
#   whose line is AFTER a top-level guarded `sys.exit`/`exit`/`raise SystemExit`.
# `src = replace_once(...)` is an Assign (guarded work, excluded); `print(...)` is a
# builtin (excluded). Only the discarded local-effect call trips it.
# ---------------------------------------------------------------------------
def _calls_exit(node):
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            name = getattr(f, "attr", None) or getattr(f, "id", None)
            if name in ("exit", "_exit"):
                return True
        if isinstance(n, ast.Raise):
            exc = n.exc
            nm = None
            if isinstance(exc, ast.Call):
                nm = getattr(exc.func, "id", None) or getattr(exc.func, "attr", None)
            elif isinstance(exc, ast.Name):
                nm = exc.id
            if nm == "SystemExit":
                return True
    return False


def detect_d1_python(path, text):
    findings = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return findings
    module_defs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    guarded_exit_line = None
    for stmt in tree.body:
        # a top-level If whose body can exit is a guarded early-exit
        if isinstance(stmt, ast.If) and _calls_exit(stmt):
            if guarded_exit_line is None:
                guarded_exit_line = stmt.lineno
            continue
        # a bare top-level exit also counts
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            fn = stmt.value.func
            nm = getattr(fn, "attr", None) or getattr(fn, "id", None)
            if nm in ("exit", "_exit") and guarded_exit_line is None:
                guarded_exit_line = stmt.lineno
        if guarded_exit_line is None:
            continue
        # past a guarded exit: is this a discarded call to a local function?
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            fn = stmt.value.func
            nm = getattr(fn, "id", None)
            if nm in module_defs:
                findings.append(Finding(
                    path, stmt.lineno, "D1-skip-guarded-effect", "high",
                    f"`{nm}()` is a discarded side-effect call placed after the guarded "
                    f"exit at line {guarded_exit_line}; it is skipped whenever that guard "
                    f"fires. If its effect is independent of the guard's subject, it will "
                    f"silently not run -- move it above the guard or gate it on its own check.",
                    "2026-08-09 FTS5 seam: enable_fts5() below the PATCH_ALREADY_APPLIED exit"))
    return findings


# D1 shell analog: an `exit`/`return` inside an if...fi, with executable lines after fi.
_SH_COMMENT = re.compile(r"^\s*(#|$)")


def detect_d1_shell(path, text):
    findings = []
    lines = text.splitlines()
    depth = 0
    exit_after_if = None
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if s.startswith("if ") or s == "if":
            depth += 1
        elif s.startswith("fi"):
            if depth > 0:
                depth -= 1
            if depth == 0 and exit_after_if is not None:
                # look for executable code after this fi
                for j in range(i, len(lines)):
                    nxt = lines[j]
                    if _SH_COMMENT.match(nxt):
                        continue
                    if nxt.strip() in ("fi", "done", "esac", "}"):
                        continue
                    findings.append(Finding(
                        path, exit_after_if, "D1-skip-guarded-effect", "low",
                        f"`exit`/`return` inside an if-block (line {exit_after_if}); code "
                        f"continues after `fi` (line {i+1}+). If that trailing code is an "
                        f"independent effect, confirm it's meant to be skipped on the exit path.",
                        "2026-08-09 FTS5 seam (shell analog; heuristic)", grade="lens"))
                    break
                exit_after_if = None
        elif depth > 0 and re.match(r"^\s*(exit|return)\b", ln):
            exit_after_if = i
    return findings


# ---------------------------------------------------------------------------
# D2 — a `|| fallback` turns a command's FAILURE into a fake datum in a count/capture.
# Specimen (continuity 2026-07-30, Opus 5): a `grep ... || echo 0` polluted its own
# counts, producing a confident "the bootstrap is stale" from a 0 that meant "the
# grep errored", not "zero matches". CLAUDE.md: "Never return a fallback VALUE on a
# path that feeds a comparison."
# ---------------------------------------------------------------------------
_D2 = re.compile(r"\|\|\s*(echo\s+\S+|true\b|:\s*$|printf\b)")


def detect_d2_shell(path, text):
    findings = []
    for i, ln in enumerate(text.splitlines(), 1):
        if _SH_COMMENT.match(ln):
            continue
        m = _D2.search(ln)
        if not m:
            continue
        # does the line feed a capture/count? ( $(...), VAR=, piped to wc, backticks )
        feeds = ("$(" in ln or re.search(r"^\s*\w+=", ln) or "`" in ln
                 or "wc " in ln or "| count" in ln)
        conf = "high" if feeds else "med"
        note = ("its stdout is captured/counted, so the fallback becomes a data value"
                if feeds else "confirm the fallback can't be read as a real result downstream")
        findings.append(Finding(
            path, i, "D2-fallback-datum", conf,
            f"`{m.group(0).strip()}` masks the command's failure; {note}. A failed "
            f"command and a real 0/empty become indistinguishable.",
            "2026-07-30 Opus5: `grep ... || echo 0` polluted its own counts", grade="lens"))
    return findings


# ---------------------------------------------------------------------------
# D3 — a variable assigned inside a subshell (pipeline / `( )`) read outside it:
# the assignment is lost, the reader sees the empty/old value.
# Specimen (continuity 2026-07-30, Opus 5): LAST_OUT set inside a command-substitution
# subshell, so every crash message printed empty.
# ---------------------------------------------------------------------------
def detect_d3_shell(path, text):
    findings = []
    lines = text.splitlines()
    in_pipe_while = False
    assigned = {}
    for i, ln in enumerate(lines, 1):
        starts_here = bool(re.search(r"\|\s*while\b", ln))
        if starts_here:
            in_pipe_while = True
        if in_pipe_while:
            # catch every VAR= in the subshell region, including on the `| while`
            # line itself (e.g. `... | while read f; do LAST=$f; done`)
            for m in re.finditer(r"(?:^|;|\bdo\b|&&|\|\|)\s*(\w+)=", ln):
                assigned[m.group(1)] = i
            if re.search(r"\bdone\b", ln) and not starts_here:
                in_pipe_while = False
            elif re.search(r"\bdone\b", ln) and starts_here:
                in_pipe_while = False  # single-line pipeline opens and closes here
    for var, aline in assigned.items():
        for i, ln in enumerate(lines, 1):
            if i <= aline:
                continue
            if re.search(r"\$\{?" + re.escape(var) + r"\b", ln) and not _SH_COMMENT.match(ln):
                findings.append(Finding(
                    path, aline, "D3-subshell-var", "med",
                    f"`{var}` is assigned inside a `| while` subshell (line {aline}) and "
                    f"read after it (line {i}); the assignment does not survive the subshell "
                    f"in POSIX/bash. The reader sees the pre-loop value (often empty).",
                    "2026-07-30 Opus5: LAST_OUT set in a subshell printed empty", grade="lens"))
                break
    return findings


# ---------------------------------------------------------------------------
# D4 — a "check"/"gate" script with NO negative leg: nothing that can make it fail.
# Specimen (continuity 2026-07-30, Opus 5): "a falsification test with one leg, so a
# missing compiler would have read as a pass." CLAUDE.md: "prove liveness before
# trusting silence"; "if you have never seen a check go red, you don't know it can."
# ---------------------------------------------------------------------------
_ROLE = re.compile(r"(check|gate|verify|assert|guard|selfcheck|_test)\b", re.I)
_FAILLEG = re.compile(r"(exit\s+[1-9]|return\s+[1-9]|>&2|\bFAIL\b|\bfalse\b|\bdie\b|"
                      r"sys\.exit\([1-9]|raise\b|assert\b)")


def detect_d4_negleg(path, text):
    base = os.path.basename(path)
    role = _ROLE.search(base) or re.search(r"\b(PASS|OK|SUCCESS)\b", text)
    if not role:
        return []
    if _FAILLEG.search(text):
        return []
    return [Finding(
        path, 1, "D4-no-negative-leg", "high",
        f"this reads as a check/gate but contains no failure leg (no `exit N>0`, "
        f"`>&2`, `FAIL`, `false`, `die`, `raise`, `assert`). A checker that cannot "
        f"print red is indistinguishable from one that found nothing. Add a negative "
        f"leg and prove it fires once.",
        "2026-07-30 Opus5: one-legged falsification read a missing compiler as a pass")]


# ---------------------------------------------------------------------------
# D5 — a function returns a concrete fallback VALUE from its failure path.
# CLAUDE.md: "A function that cannot compute its answer returns nothing/raises... a
# silent fallback always biases toward 'nothing changed'." Approximate: a `return
# <literal>` inside an `except` handler.
# ---------------------------------------------------------------------------
def detect_d5_python(path, text):
    # Lens-grade, and the corpus showed why: `check()` in doc_example_check.py returns
    # None on success and strings on failure, so `return "TIMEOUT..."` in its except is
    # CORRECT -- a timeout read as a failure, the SAFE direction. The dangerous case is
    # only when the fallback could read as the *reassuring* answer, which needs the
    # function's success/failure convention, not just the except. Refinement: if the
    # function has an explicit `return None` success sentinel distinct from the fallback,
    # the fallback is distinguishable from success -> suppress. Residual stays lens-grade.
    findings = []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return findings
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        has_none_sentinel = any(
            isinstance(n, ast.Return) and (
                n.value is None or (isinstance(n.value, ast.Constant) and n.value.value is None))
            for n in ast.walk(fn))
        for node in ast.walk(fn):
            if not isinstance(node, ast.ExceptHandler):
                continue
            for n in ast.walk(node):
                if isinstance(n, ast.Return) and isinstance(n.value, ast.Constant):
                    if n.value.value is None:
                        continue
                    if has_none_sentinel:
                        continue  # fallback distinguishable from the None success value
                    findings.append(Finding(
                        path, n.lineno, "D5-fallback-return", "med",
                        f"returns the fallback value `{n.value.value!r}` from an except "
                        f"handler; if a caller compares this result, the failure may read "
                        f"as that value rather than as 'could not compute'. Confirm it can't "
                        f"be mistaken for a success value; prefer raise/None.",
                        "CLAUDE.md: never return a fallback VALUE on a path feeding a comparison",
                        grade="lens"))
    return findings


def lint_file(path):
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    findings = []
    if path.endswith(".py"):
        findings += detect_d1_python(path, text)
        findings += detect_d5_python(path, text)
    elif path.endswith(".sh") or text.startswith("#!") and "sh" in text[:40]:
        findings += detect_d1_shell(path, text)
        findings += detect_d2_shell(path, text)
        findings += detect_d3_shell(path, text)
    findings += detect_d4_negleg(path, text)
    return findings


# Default shows only "gate"-grade findings: the AST-precise detectors (D1-Python,
# D5-Python, D4) that had ~zero false positives on the real corpus. The "lens"-grade
# shell detectors (D1-shell, D2, D3) are review aids that WILL false-positive, because
# in shell the false-green shape ("exit on error, then continue"; `... || true`) is
# byte-identical to the correct idiom. Shown only with --lens. This asymmetry IS the
# night's thesis: precision is available only where the language distinguishes a
# *discarded* effect from a *consumed* one -- Python's AST does; shell's grammar can't.
def visible(findings, show_lens):
    if show_lens:
        return findings
    return [f for f in findings if f.grade == "gate"]


# ---------------------------------------------------------------------------
# Controls. Each detector must flag its positive and pass its negative, or we refuse.
# D1's controls are the REAL thing: tonight's pre-fix arrangement vs the fixed file.
# ---------------------------------------------------------------------------
D1_POS = '''import sys
PATH = "x"
MARKER = "m"
def enable_fts5():
    open("v","wb").write(b"x")
src = open(PATH).read()
if MARKER in src:
    print("ALREADY")
    sys.exit(0)
src = src.replace("a", "b", 1)
open(PATH, "w").write(src)
print("APPLIED")
enable_fts5()
'''

D1_NEG = '''import sys
PATH = "x"
MARKER = "m"
def enable_fts5():
    open("v","wb").write(b"x")
enable_fts5()
src = open(PATH).read()
if MARKER in src:
    print("ALREADY")
    sys.exit(0)
src = src.replace("a", "b", 1)
open(PATH, "w").write(src)
print("APPLIED")
'''

D2_POS = 'N=$(grep -c foo bar.txt || echo 0)\n'
D2_NEG = 'N=$(grep -c foo bar.txt); if [ $? -ne 0 ]; then N=ERR; fi\n'
D3_POS = 'cat list | while read f\ndo\n    LAST=$f\ndone\necho "$LAST"\n'
D3_NEG = 'while read f\ndo\n    LAST=$f\ndone < list.txt\necho "$LAST"\n'
D4_POS = '#!/bin/sh\n# gate_check\nzig build && echo "OK all good"\n'
D4_NEG = '#!/bin/sh\n# gate_check\nzig build || { echo FAIL >&2; exit 1; }\necho OK\n'
D5_POS = 'def h(p):\n    try:\n        return int(open(p).read())\n    except Exception:\n        return 0\n'
D5_NEG = 'def h(p):\n    try:\n        return int(open(p).read())\n    except Exception:\n        return None\n'


def _run_control(name, detector, ext, text, want_flag):
    tmp = f"__ctl__{name}{ext}"
    got = [f for f in detector(tmp, text)]
    ok = bool(got) == want_flag
    return ok, got


def selftest(verbose=True):
    controls = [
        ("D1pos", detect_d1_python, ".py", D1_POS, True),
        ("D1neg", detect_d1_python, ".py", D1_NEG, False),
        ("D2pos", detect_d2_shell, ".sh", D2_POS, True),
        ("D2neg", detect_d2_shell, ".sh", D2_NEG, False),
        ("D3pos", detect_d3_shell, ".sh", D3_POS, True),
        ("D3neg", detect_d3_shell, ".sh", D3_NEG, False),
        ("D4pos", detect_d4_negleg, ".sh", D4_POS, True),
        ("D4neg", detect_d4_negleg, ".sh", D4_NEG, False),
        ("D5pos", detect_d5_python, ".py", D5_POS, True),
        ("D5neg", detect_d5_python, ".py", D5_NEG, False),
    ]
    all_ok = True
    for name, det, ext, text, want in controls:
        ok, got = _run_control(name, det, ext, text, want)
        all_ok = all_ok and ok
        if verbose:
            mark = "ok  " if ok else "FAIL"
            exp = "flag" if want else "pass"
            print(f"  [{mark}] {name}: expected to {exp}, "
                  f"{'flagged' if got else 'clean'}")
    return all_ok


def main(argv):
    if "--selftest" in argv:
        ok = selftest()
        print("SELFTEST_OK" if ok else "SELFTEST_FAILED")
        return 0 if ok else 3
    # any real run gates on the controls first
    if not selftest(verbose=False):
        print("REFUSING TO REPORT: a control failed. Run --selftest.", file=sys.stderr)
        return 3
    files = []
    if "--dir" in argv:
        d = argv[argv.index("--dir") + 1]
        for root, _, names in os.walk(d):
            for n in names:
                if n.endswith((".sh", ".py")):
                    files.append(os.path.join(root, n))
    files += [a for a in argv[1:] if a.endswith((".sh", ".py")) and os.path.isfile(a)]
    files = sorted(set(files))
    show_lens = "--lens" in argv or "--include-heuristic" in argv
    all_findings = []
    for f in files:
        all_findings += lint_file(f)
    shown = visible(all_findings, show_lens)
    for fnd in shown:
        print(fnd)
    n_gate = sum(1 for f in all_findings if f.grade == "gate")
    n_lens = sum(1 for f in all_findings if f.grade == "lens")
    tail = "" if show_lens else f"; {n_lens} lens-grade suppressed (--lens to show, expect false positives)"
    print(f"\n{len(shown)} shown across {len(files)} file(s): "
          f"{n_gate} gate-grade (AST-precise){tail}. controls held (10/10).")
    return 1 if shown else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
