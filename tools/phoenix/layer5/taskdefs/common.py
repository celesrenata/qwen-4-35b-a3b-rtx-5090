"""Task definition helper shared by the dev and final task lists.

A task is built from a good repository under src/<split>/<repo>/ plus:
  mutations  ("sub", path, old, new) exact single replacement, or ("rm", path).
             They produce the model-visible fixture; the untouched good files become
             the reference solution (kept outside the fixture).
  hidden     test files of the good repo withheld from the fixture; the harness adds them
             when it verifies a final answer (multi-turn correction family).
  answer     for tasks answered in text: regexes that must all match (`all`), files that
             must have been read or searched (`ground`), and line cites
             (file, marker, span): the cited line must fall in [line(marker), line(marker)+span].
"""

UNITTEST = "python3 -m unittest discover -s tests -q"
BUILD_AND_TEST = "python3 build.py && python3 -m unittest discover -s tests -q"

FAMILIES = ["navigation", "analysis", "multifile", "buildtest", "debugging",
            "recovery", "multiturn", "longctx"]


def sub(path, old, new):
    return ("sub", path, old, new)


def rm(path):
    return ("rm", path)


def T(id, family, repo, prompt, mutations=(), hidden=(), answer=None, ref=None,
      group=None, inject_failure=False, test_cmd=UNITTEST):
    assert family in FAMILIES, family
    return {
        "id": id, "family": family, "repo": repo, "prompt": prompt,
        "mutations": list(mutations), "hidden": list(hidden), "answer": answer, "ref": ref,
        "group": group, "inject_failure": inject_failure, "test_cmd": test_cmd,
    }


def ANS(all=(), cites=(), ground=()):
    return {"all": list(all), "cites": [list(c) for c in cites], "ground": list(ground)}
