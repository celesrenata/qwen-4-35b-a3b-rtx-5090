let base = (builtins.getFlake (toString ../../..)).packages.x86_64-linux.basalt-phx-fp8h;
in assert base.outPath == builtins.getEnv "B";
base.overrideAttrs (old: { pname = "basalt-foxfire63"; patches = old.patches ++ [ ./window.patch ]; })
