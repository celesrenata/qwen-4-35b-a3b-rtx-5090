# Prior verdict imported by W2

`w1-BO-PF-32K.verdict.json` is byte-for-byte `/var/lib/foxfire/runs/breakout-w1-r1/gates/BO-PF-32K.verdict.json` on esnixi, written by the executed plan `foxfire-breakout-w1-v1` (host plan sha256 `f01b059ea22d6432fe53f4ebb4a32ee941fdc6f28b827a279bbcfad45aeac87c`, manifest `cec5ae1e7c39b83fe9abde3b30c53e32aa46f56a103efbda9200d1ae700e3773`).
sha256 `cf953ad55e7082986c265a1f217fb651fd6121e6320da132202e233d2e58c919` (equal on esnixi and in the local copy `.agents/tasks/foxfire-breakout/exec/w1/run/gates/`).
Verdict `recorded`, no problems, engine U7 `8ca94396...`, cell BO-PF-32K completed rc 0 (guard wall 105.7 s for its first run).
W2's CPU step `import-BO-PF-32K` (`breakout_validate.py import-prior`) checks all of that and writes the verdict into W2's own run root with an `imported_from` record, so the guard of BO-PF-128K can read it. Nothing is re-run and nothing is invented.
