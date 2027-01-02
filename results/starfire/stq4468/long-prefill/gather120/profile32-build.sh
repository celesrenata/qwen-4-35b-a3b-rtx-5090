set -eu
lib=/nix/store/1prpmrh7a578f9clqf5cgf4xjzl4bf35-cuda13.5-cuda_cupti-13.5.76-lib/lib
inc=/nix/store/gldqhs635nkahbhhl41l369hxqjr9gn2-cuda13.5-cuda_cupti-13.5.76-include/include
cuda=$(sed -n 's/^CUDAToolkit_ROOT:UNINITIALIZED=//p' ../../port/build/CMakeCache.txt)
c++ -std=c++17 -fPIC -O2 -shared profile32.cpp -I"$inc" -I"$cuda/include" -L"$lib" -Wl,-rpath,"$lib" -lcupti -o profile32.so
