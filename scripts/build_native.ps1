# Build recognition and process audio DLLs into native-bin/.
# Requires CMake, Visual Studio 2022 C++ tools and a Windows SDK >= 10.0.20348.
param(
    [string]$Generator = "Visual Studio 17 2022",
    [switch]$Test
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $root "build/overlay-native"
$out = Join-Path $root "native-bin"

cmake -S (Join-Path $root "native") -B $build -G $Generator -A x64
if ($LASTEXITCODE) { exit $LASTEXITCODE }
cmake --build $build --config Release --parallel 4
if ($LASTEXITCODE) { exit $LASTEXITCODE }
if ($Test) {
    ctest --test-dir $build -C Release --output-on-failure
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
cmake --install $build --config Release --prefix $out
if ($LASTEXITCODE) { exit $LASTEXITCODE }
Get-ChildItem $out -Filter *.dll | ForEach-Object { $_.FullName }
