# Building cgx 2.24 on macOS

CalculiX GraphiX (`cgx`) has no macOS package on conda-forge, so it is built from Guido Dhondt's
source with the [`Makefile.macos`](Makefile.macos) in this folder. The cgx code itself is not
changed; only the Makefile is ours. It replaces the source's Linux `Makefile`: it compiles with
Apple clang, takes X11, OpenGL and GLU from Homebrew, uses the glut-3.5 bundled in the tarball
and drops `-DSEMINIT` and `-lrt`, which macOS doesn't have.

Tested on macOS 27 (Apple Silicon) with Apple clang 17 on 2026-12-01: a clean build takes about
5 seconds with `-j8`.

## Prerequisites

```sh
xcode-select --install            # Apple clang and make, if not installed yet
brew install libx11 libxext libxi libxmu libxt libsm libice mesa mesa-glu
brew install --cask xquartz       # only needed to open the cgx window
```

## Build

```sh
mkdir -p ~/src/cgx && cd ~/src/cgx
curl -LO https://www.dhondt.de/cgx_2.24.all.tar.bz2
shasum -a 256 cgx_2.24.all.tar.bz2
# e93738ea1cf3a9bc7d2f98a597d8aea694370a8b660c9a68ed13b3d026d187fd
tar xjf cgx_2.24.all.tar.bz2
cp <this repo>/docs/cgx-macos/Makefile.macos CalculiX/cgx_2.24/src/
cd CalculiX/cgx_2.24/src
make -f Makefile.macos -j8
```

The binary is `~/src/cgx/CalculiX/cgx_2.24/src/cgx`. It is not put on `PATH`; call it by its
absolute path, or pass that path to the calculix MCP server with `--cgx`.

## Check

A headless run meshes a unit square and writes `all.msh` (25 nodes, 16 elements):

```sh
cat > t.fbd <<'EOF'
pnt p1 0 0 0
pnt p2 1 0 0
pnt p3 1 1 0
pnt p4 0 1 0
line l1 p1 p2 4
line l2 p2 p3 4
line l3 p3 p4 4
line l4 p4 p1 4
gsur s1 + BLEND + l1 + l2 + l3 + l4
elty all qu4
mesh all
send all abq
quit
EOF
~/src/cgx/CalculiX/cgx_2.24/src/cgx -bg t.fbd
```

## Running with a window

The window needs XQuartz. If `DISPLAY` is empty, which it is until you log out and in again after
installing XQuartz, start XQuartz and set it by hand:

```sh
open -a XQuartz
DISPLAY=:0 ~/src/cgx/CalculiX/cgx_2.24/src/cgx -b script.fbd
```

With the window, `hcpy png <name>` writes screenshots. `movi` records animations and needs
ImageMagick (`brew install imagemagick`). Batch mode (`-b`) does not exit after `movi`; stop cgx
once the movie file exists.

## Alternative

The Homebrew tap [costerwi/homebrew-calculix](https://github.com/costerwi/homebrew-calculix)
builds cgx the same way (`brew install costerwi/calculix/calculix-cgx`). It was on cgx 2.23, not
2.24, when this was written.
