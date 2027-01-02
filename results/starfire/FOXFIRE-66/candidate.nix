let ff64 = import ../FOXFIRE-63/build.nix;
in assert ff64.outPath == "/nix/store/bxllf9vdjb673svdjkgk0l67cv1w6j4z-basalt-foxfire63-0.7.2";
ff64.overrideAttrs (old: { pname = "basalt-foxfire66"; patches = old.patches ++ [ ./performance.patch ]; })
