Static audit of the UP07-R0D engines, CUDA 13.3 (`basalt-up07-r0d`) against CUDA 13.5 (`basalt-up07-r0d-cuda135`). Produced by PHOENIX FEAT-003 on builder gremlin-1.
Nothing was executed on a GPU; no engine binary was started. Commands (cuobjdump 13.3.73 for the 13.3 binary, 13.5.37 for the 13.5 binary, each with its own nvdisasm):
`cuobjdump -lelf|-lptx|-res-usage|-sass BIN`, then `tools/wildfire/sass_compare.py audit` per engine and `compare`. Raw SASS text (about 2.4 GB each) stays on gremlin-1 in `~/ph-feat3/out`; its SHA-256:
sass-up07-cuda133.txt 4efb4d6def37d91f93aedee9b97330cdd9364c2d6251cfc638c253a12d6ffe4f
sass-up07-cuda135.txt 219ad2e27622b392b19491c112cb1c9cec6fb17278e2c9813f4ae0d6ecc103cc
res-up07-cuda133.txt  625613ebeb1ce3595e58e422cac9837816c3baff861dcaa49b11ec5d6ac8830a
res-up07-cuda135.txt  788784e51008be441c2bf3054851bb56ce633c052759d47599db83b3b9d77144
`compare.md` has empty "Control" and "Candidate" labels because the labels were not passed to the tool. Control is the 13.3 audit, candidate the 13.5 audit.
